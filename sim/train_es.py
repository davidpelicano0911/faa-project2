import argparse
import csv
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from sim.evaluate import parse_seeds
from sim.policies import ParamPolicy
from sim.runner import run_episode

NAMES = list(ParamPolicy.BOUNDS)
LOW = np.array([ParamPolicy.BOUNDS[n][0] for n in NAMES])
HIGH = np.array([ParamPolicy.BOUNDS[n][1] for n in NAMES])

_TRAIN_SEEDS: list[int] = []


def decode(z: np.ndarray) -> dict[str, float]:
    """[0, 1]^d -> parameter dict."""
    return {n: float(v) for n, v in zip(NAMES, LOW + np.clip(z, 0.0, 1.0) * (HIGH - LOW))}


def encode(params: dict[str, float]) -> np.ndarray:
    return np.array([(params[n] - lo) / (hi - lo) for n, lo, hi in zip(NAMES, LOW, HIGH)])


def _init_worker(seeds: list[int]) -> None:
    global _TRAIN_SEEDS
    _TRAIN_SEEDS = seeds


def fitness(z: np.ndarray) -> float:
    """Mean score of ParamPolicy(decode(z)) over the train seeds."""
    policy = ParamPolicy(**decode(z))
    return float(np.mean([run_episode(policy, s)["score"] for s in _TRAIN_SEEDS]))


def evolve(run: int, pool: Pool, mu: int, lam: int, gens: int, sigma0: float, sigma_end: float) -> tuple[list[dict], np.ndarray, float]:
    """One ES run. Returns the history rows, the best vector and its fitness."""
    rng = np.random.default_rng(run)
    d = len(NAMES)
    pop = np.vstack([encode(ParamPolicy.DEFAULTS), rng.random((mu + lam - 1, d))])
    fit = np.array(pool.map(fitness, list(pop)))
    history = []
    for g in range(gens + 1):
        order = np.argsort(-fit)
        pop, fit = pop[order], fit[order]
        history.append({"run": run, "generation": g, "best": fit[0], "mean": fit.mean(), "std": fit.std(ddof=1),
                        "evaluations": (mu + lam) + g * lam, **{f"best_{n}": v for n, v in decode(pop[0]).items()}})
        print(f"run {run} gen {g:3d}  best {fit[0]:7.1f}  mean {fit.mean():7.1f} ± {fit.std(ddof=1):6.1f}", flush=True)
        if g == gens:
            break
        # sigma decays geometrically from sigma0 to sigma_end
        sigma = sigma0 * (sigma_end / sigma0) ** (g / max(1, gens - 1))
        parents = pop[:mu]
        children = parents[rng.integers(mu, size=lam)] + rng.normal(0.0, sigma, (lam, d))
        children = np.clip(children, 0.0, 1.0)
        child_fit = np.array(pool.map(fitness, list(children)))
        pop = np.vstack([parents, children])
        fit = np.concatenate([fit[:mu], child_fit])
    return history, pop[0], float(fit[0])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", type=int, default=3, help="independent ES runs (seeds 0..runs-1)")
    p.add_argument("--gens", type=int, default=30)
    p.add_argument("--mu", type=int, default=5, help="parents kept per generation")
    p.add_argument("--lam", type=int, default=15, help="children per generation")
    p.add_argument("--sigma0", type=float, default=0.2, help="initial mutation step (box normalised to [0, 1])")
    p.add_argument("--sigma-end", type=float, default=0.03)
    p.add_argument("--train-seeds", default="0-29")
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--out", default="results")
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    seeds = parse_seeds(args.train_seeds)
    t0 = time.time()
    rows, bests = [], []
    with Pool(args.workers, initializer=_init_worker, initargs=(seeds,)) as pool:
        for run in range(args.runs):
            hist, z, f = evolve(run, pool, args.mu, args.lam, args.gens, args.sigma0, args.sigma_end)
            rows += hist
            bests.append({"run": run, "train_score": f, "params": decode(z)})

    with open(out / "es_history.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    best = max(bests, key=lambda b: b["train_score"])
    with open(out / "es_best.json", "w") as fh:
        json.dump({"best": best, "runs": bests, "train_seeds": args.train_seeds, "config": vars(args)}, fh, indent=2)
    print(f"\nbest run {best['run']}: train score {best['train_score']:.1f}  {best['params']}")
    print(f"{time.time() - t0:.0f}s -> {out / 'es_history.csv'}, {out / 'es_best.json'}")


if __name__ == "__main__":
    main()
