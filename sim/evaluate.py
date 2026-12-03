"""Evaluates policies over many seeds and writes results/eval.csv.

    python -m sim.evaluate --agents random scripted --seeds 100-129
"""

import argparse
import csv
from pathlib import Path

import numpy as np

from sim.policies import POLICIES
from sim.runner import MAX_TICKS, run_episode

METRICS = ["score", "max_score", "waves_cleared", "lives_lost", "kills", "accuracy", "ticks"]


def parse_seeds(text: str) -> list[int]:
    if "-" in text:
        a, b = map(int, text.split("-"))
        return list(range(a, b + 1))
    return [int(s) for s in text.split(",")]


def evaluate(names: list[str], seeds: list[int], max_ticks: int = MAX_TICKS) -> list[dict]:
    rows = []
    for name in names:
        policy = POLICIES[name]()
        for seed in seeds:
            rows.append({"agent": name, **run_episode(policy, seed, max_ticks)})
    return rows


def summarize(rows: list[dict]) -> None:
    agents = list(dict.fromkeys(r["agent"] for r in rows))
    print(f"{'agent':<12}" + "".join(f"{m:>22}" for m in METRICS))
    for name in agents:
        sub = [r for r in rows if r["agent"] == name]
        cells = []
        for m in METRICS:
            v = np.array([r[m] for r in sub], dtype=float)
            cells.append(f"{v.mean():9.2f} ± {v.std(ddof=1):<9.2f}")
        print(f"{name:<12}" + "".join(f"{c:>22}" for c in cells))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agents", nargs="+", default=["random", "scripted", "es"], choices=list(POLICIES))
    p.add_argument("--seeds", default="100-129", help="test seeds, e.g. 100-129 or 1,2,3")
    p.add_argument("--max-ticks", type=int, default=MAX_TICKS)
    p.add_argument("--out", default="results/eval.csv")
    args = p.parse_args()

    rows = evaluate(args.agents, parse_seeds(args.seeds), args.max_ticks)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summarize(rows)
    print(f"\n{len(rows)} episodes -> {args.out}")


if __name__ == "__main__":
    main()
