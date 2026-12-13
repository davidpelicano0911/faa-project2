"""Results tables and failure analysis of the es agent.

    python -m sim.analyse

Inputs: results/eval.csv, results/eval_long.csv, results/es_best.json.
Outputs:
- results/summary.md: mean ± std, median and range per agent, the paired comparison, the per-seed table of the
  README (Agent Architecture §6), death rates over time and the danger_y diagnostic;
- results/deaths_es.csv: one row per life lost by es in the 30-min test games, with the diver's last heights and
  the cause (band_skip: the diver crossed the dodge band between two states; wall: the dodge was blocked by a wall);
- results/danger_y_sweep.csv: lives lost on the train seeds (10-min games) when only danger_y is changed.

The danger_y sweep is a diagnostic of the failure mode, run on the train seeds only; it does not change the agent.
"""

import argparse
import csv
from collections import deque
from itertools import pairwise
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from server.logic import SpaceInvaders
from sim.evaluate import parse_seeds
from sim.plots import col, read_csv
from sim.policies import ParamPolicy, es_policy
from sim.runner import DT, apply_action

AGENTS = ["random", "scripted", "es"]
METRICS = ["score", "max_score", "waves_cleared", "lives_lost", "kills", "accuracy", "ticks"]
TICKS_PER_S = 30
TICKS_PER_MIN = 60 * TICKS_PER_S
HISTORY = 4  # last observed heights of the fatal diver
COLLIDE_Y = 0.78  # a diver straight above the player (|dx| ~ 0.2) hits it below this height (distance < 0.8)
RATE_BINS = [0, 1, 3, 4, 10, 30]  # minutes
SWEEP = [1.3, 1.4, 1.6]  # danger_y values tried next to the learned one
SWEEP_TICKS = 10 * TICKS_PER_MIN


# --------------------------------------------------------------------------- tables
def _fmt(v: float, key: str) -> str:
    if key == "accuracy":
        return f"{v:.3f}"
    if float(v).is_integer() or abs(v) >= 100:
        return f"{v:.0f}"
    return f"{v:.2f}"


def summary_table(rows: list[dict]) -> list[str]:
    head = "| Agent | Metric | Mean ± std | Median | Range |"
    lines = [head, "|---|---|---|---|---|"]
    for a in AGENTS:
        for m in METRICS:
            v = col(rows, m, a) / (TICKS_PER_S if m == "ticks" else 1)
            name = "time survived [s]" if m == "ticks" else m
            lines.append(f"| {a} | {name} | {_fmt(v.mean(), m)} ± {_fmt(v.std(ddof=1), m)} | {_fmt(np.median(v), m)} "
                         f"| [{_fmt(v.min(), m)}, {_fmt(v.max(), m)}] |")
    return lines


def paired(rows: list[dict]) -> list[str]:
    score = {a: col(rows, "score", a) for a in AGENTS}
    n = len(score["es"])
    line = (f"- es > scripted on {int(np.sum(score['es'] > score['scripted']))}/{n} seeds; "
            f"scripted > random on {int(np.sum(score['scripted'] > score['random']))}/{n} seeds.")
    return [line]


def seed_table(rows: list[dict]) -> list[str]:
    es = [r for r in rows if r["agent"] == "es"]
    lines = ["| Seed | Waves cleared | Final score | Lives lost |", "|---|---|---|---|"]
    lines += [f"| {r['seed']} | {r['waves_cleared']} | {r['score']} | {r['lives_lost']} |" for r in es]
    w, s, lv = (col(es, k) for k in ("waves_cleared", "score", "lives_lost"))
    lines.append(f"| **mean ± std** | **{w.mean():.2f} ± {w.std(ddof=1):.2f}** | **{s.mean():.0f} ± "
                 f"{s.std(ddof=1):.0f}** | **{lv.mean():.2f} ± {lv.std(ddof=1):.2f}** |")
    return lines


# --------------------------------------------------------------------------- deaths
def skips_band(y0: float, step: float, danger_y: float) -> bool:
    """True if a diver starting at y0 and falling step per state is never seen in [COLLIDE_Y, danger_y)."""
    y = y0 - step * np.arange(int(y0 / step) + 2)
    return not np.any((y >= COLLIDE_Y) & (y < danger_y))


def deaths(params: dict, seed: int, max_ticks: int) -> tuple[list[dict], int, list[tuple[float, bool]]]:
    """Plays one game (same loop as sim.runner.run_episode) and describes every life lost.

    Also returns, for every dive, its start time [min] and whether its heights skip the dodge band.
    """
    policy = ParamPolicy(**params)
    policy.reset(seed)
    game = SpaceInvaders(seed=seed)
    past: deque[dict] = deque(maxlen=HISTORY)
    out, dives, diving = [], [], set()
    tick = 0
    for tick in range(max_ticks):
        state = game.get_state()
        if state["game_over"]:
            break
        action = policy(state)
        past.append(state)
        lives = game.lives
        apply_action(game, action)
        game.update(DT)
        for a in game.aliens:
            if a.active and a.is_diving and a.index not in diving:
                dives.append(((tick + 1) / TICKS_PER_MIN, skips_band(a.y, a.dive_speed * DT, params["danger_y"])))
        diving = {a.index for a in game.aliens if a.active and a.is_diving}
        if game.lives == lives:
            continue
        divers = [a for a in state["aliens"] if a["is_diving"]]
        low = min(divers, key=lambda a: a["y"])
        ys = [a["y"] for s in past for a in s["aliens"] if a["index"] == low["index"] and a["is_diving"]]
        px = state["player_x"]
        if low["y"] >= params["danger_y"]:
            cause = "band_skip"
        elif px in (0.0, state["width"] - 1.0):
            cause = "wall"
        else:
            cause = "other"
        out.append({
            "seed": seed, "tick": tick + 1, "minute": round((tick + 1) / TICKS_PER_MIN, 3), "wave": state["wave"],
            "lives_left": game.lives, "player_x": px, "diver_x": round(low["x"], 3), "diver_y": round(low["y"], 3),
            "last_y": " ".join(f"{y:.3f}" for y in ys), "dive_speed": round(game.dive_speed(), 2),
            "n_divers": len(divers), "action": (action or {}).get("direction") or (action or {}).get("action") or "none",
            "cause": cause,
        })
    else:
        tick = max_ticks
    return out, tick, dives


def _deaths_job(args: tuple) -> tuple[list[dict], int, list[tuple[float, bool]]]:
    return deaths(*args)


def rates(events: list[dict], ends: dict[int, int], dives: list[tuple[float, bool]],
          bins: list[int]) -> list[tuple[str, int, float, float, float]]:
    """Per time bin [a, b) minutes: deaths, seed-minutes at risk, deaths per seed-minute, % of dives skipping the band."""
    out = []
    for a, b in pairwise(bins):
        n = sum(a <= e["minute"] < b for e in events)
        exposure = sum(max(0.0, min(b, end / TICKS_PER_MIN) - a) for end in ends.values())
        skip = [s for t, s in dives if a <= t < b]
        out.append((f"{a}–{b} min", n, exposure, n / exposure if exposure else 0.0, 100 * np.mean(skip)))
    return out


def write_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results", default="results")
    p.add_argument("--long-ticks", type=int, default=54000, help="cap used for results/eval_long.csv")
    p.add_argument("--train-seeds", default="0-29")
    p.add_argument("--workers", type=int, default=None)
    args = p.parse_args()

    res = Path(args.results)
    rows, long_rows = read_csv(res / "eval.csv"), read_csv(res / "eval_long.csv")
    test_seeds = sorted({int(r["seed"]) for r in rows})
    train_seeds = parse_seeds(args.train_seeds)
    learned = es_policy().p
    dy = learned["danger_y"]
    sweep = [dy, *SWEEP]

    jobs = [(learned, s, args.long_ticks) for s in test_seeds]
    jobs += [({**learned, "danger_y": v}, s, SWEEP_TICKS) for v in sweep for s in train_seeds]
    with Pool(args.workers) as pool:
        out = pool.map(_deaths_job, jobs)
    test_out, sweep_out = out[:len(test_seeds)], out[len(test_seeds):]

    # test games: check against eval_long.csv
    events = [e for ev, _, _ in test_out for e in ev]
    ends = {s: end for s, (_, end, _) in zip(test_seeds, test_out)}
    dives = [d for _, _, dv in test_out for d in dv]
    lost = {int(r["seed"]): int(r["lives_lost"]) for r in long_rows if r["agent"] == "es"}
    for s, (ev, _, _) in zip(test_seeds, test_out):
        assert len(ev) == lost[s], f"seed {s}: {len(ev)} deaths replayed != {lost[s]} in eval_long.csv"
    write_csv(events, res / "deaths_es.csv")

    # train games: danger_y sweep, and death times of the learned agent
    n = len(train_seeds)
    sweep_rows, train_events, train_ends, train_dives = [], [], {}, []
    for i, v in enumerate(sweep):
        chunk = sweep_out[i * n:(i + 1) * n]
        ev = [e for e, _, _ in chunk]
        sweep_rows.append({"danger_y": round(v, 4), "learned": i == 0, "lives_lost": sum(len(e) for e in ev),
                           "band_skip": sum(e["cause"] == "band_skip" for x in ev for e in x),
                           "wall": sum(e["cause"] == "wall" for x in ev for e in x),
                           "games_over": sum(len(e) == 3 for e in ev)})
        if i == 0:
            train_events = [e for x in ev for e in x]
            train_ends = {s: end for s, (_, end, _) in zip(train_seeds, chunk)}
            train_dives = [d for _, _, dv in chunk for d in dv]
    write_csv(sweep_rows, res / "danger_y_sweep.csv")

    causes = {c: sum(e["cause"] == c for e in events) for c in ("band_skip", "wall", "other")}
    step = max(e["dive_speed"] for e in events) / TICKS_PER_S
    md = ["# Results summary", "", "Generated by `python -m sim.analyse`; do not edit by hand.", "",
          "## Test seeds 100–129, 3-minute games (`results/eval.csv`)", "", *summary_table(rows), "",
          *paired(rows), "",
          "## Test seeds 100–129, 30-minute games (`results/eval_long.csv`)", "", *summary_table(long_rows), "",
          "## es per test seed, 3-minute games (README, Agent Architecture §6)", "", *seed_table(rows), "",
          "## Lives lost by es in the 30-minute games (`results/deaths_es.csv`)", "",
          f"- {len(events)} lives lost; causes: " + ", ".join(f"{c} {k}" for c, k in causes.items()) + ".",
          f"- divers on screen at each death: {sorted({e['n_divers'] for e in events})}.",
          (f"- learned danger_y = {dy:.3f}; saturated dive speed {step * TICKS_PER_S:.0f} cells/s = {step:.3f} "
           "cells per state."),
          "- 3-minute games (`eval.csv`): " + ", ".join(
              f"seed {e['seed']} at {e['minute']:.2f} min ({e['cause']})" for e in events if e["tick"] <= 5400) + ".",
          (f"- a dive skips the band when none of its heights falls in [{COLLIDE_Y}, danger_y): "
           f"{100 * np.mean([s for _, s in dives]):.1f}% of the {len(dives)} dives in the test games."),
          "", "Test = seeds 100–129, 30-minute games; train = seeds 0–29, 10-minute games (learned agent).", "",
          ("| Time bin | Test: deaths | Test: seed-minutes at risk | Test: deaths / seed-minute | Test: % dives "
           "skipping the band | Train: deaths | Train: deaths / seed-minute |"), "|---|---|---|---|---|---|---|"]
    train_bins = [b for b in RATE_BINS if b <= SWEEP_TICKS / TICKS_PER_MIN]
    train_rates = {k: (m, r) for k, m, _, r, _ in rates(train_events, train_ends, train_dives, train_bins)}
    for k, m, exp, r, sk in rates(events, ends, dives, RATE_BINS):
        tm, tr = train_rates.get(k, ("", None))
        md.append(f"| {k} | {m} | {exp:.0f} | {r:.3f} | {sk:.1f} | {tm} | {'' if tr is None else f'{tr:.3f}'} |")
    md += ["", "## Diagnostic: danger_y on the train seeds 0–29, 10-minute games (`results/danger_y_sweep.csv`)",
           "", "Only danger_y changes; the other four parameters are the learned ones. Not used to choose the agent.",
           "", "| danger_y | Lives lost | band_skip | wall | Games over |", "|---|---|---|---|---|"]
    md += [f"| {r['danger_y']}{' (learned)' if r['learned'] else ''} | {r['lives_lost']} | {r['band_skip']} | "
           f"{r['wall']} | {r['games_over']} |" for r in sweep_rows]
    (res / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\n-> {res / 'summary.md'}, {res / 'deaths_es.csv'}, {res / 'danger_y_sweep.csv'}")


if __name__ == "__main__":
    main()
