"""Generates every figure of the report into results/figures/.

    python -m sim.plots

Inputs: results/es_history.csv, results/es_best.json, results/eval.csv, results/eval_long.csv, and for the
failure figure results/deaths_es.csv and results/danger_y_sweep.csv (written by python -m sim.analyse).
The score-over-time curves are re-simulated from the test seeds (deterministic, about 1 min);
the script checks that each replay ends with the same score as results/eval_long.csv.
"""

import argparse
import csv
from multiprocessing import Pool
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from server.logic import SpaceInvaders
from sim.evaluate import parse_seeds
from sim.policies import ParamPolicy, ScriptedPolicy, es_policy
from sim.runner import DT, MAX_TICKS, apply_action, run_episode

AGENTS = ["random", "scripted", "es"]
# fixed categorical order (blue, orange, aqua); colour follows the entity in every figure
COLORS = {"random": "#257de0", "scripted": "#f47230", "es": "#00a888"}
RUN_COLORS = ["#257de0", "#f47230", "#00a888"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
TICKS_PER_S = 30

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "xtick.color": INK2, "ytick.color": INK2,
    "legend.frameon": False, "lines.linewidth": 2,
})


def read_csv(path: Path) -> list[dict]:
    with open(path) as fh:
        return list(csv.DictReader(fh))


def col(rows: list[dict], key: str, agent: str | None = None) -> np.ndarray:
    return np.array([float(r[key]) for r in rows if agent is None or r["agent"] == agent])


# --------------------------------------------------------------------------- 1. pipeline diagram
def _box(ax, x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.04",
                                fc=color + "22", ec=color, lw=1.5))
    ax.text(x + w / 2, y + h - 0.07, title, ha="center", va="top", fontsize=9.5, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.22, body, ha="center", va="top", fontsize=7.8, color=INK, linespacing=1.45)


def _arrow(ax, a, b, text="", rad=0.0, color=INK2, dy=0.05):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.4, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + dy, text, ha="center", va="bottom", fontsize=7.5,
                color=INK2, style="italic")


def _path(ax, pts, color, text="", text_at=None):
    """Poly-line arrow through pts (last segment carries the head)."""
    xs, ys = zip(*pts)
    ax.plot(xs[:-1], ys[:-1], color=color, lw=1.4, solid_joinstyle="round")
    _arrow(ax, pts[-2], pts[-1], color=color)
    if text:
        ax.text(*text_at, text, ha="center", va="bottom", fontsize=7.5, color=color, style="italic")


def plot_pipeline(out: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.8))
    ax.set_xlim(0, 11)
    ax.set_ylim(-0.25, 5.75)
    ax.axis("off")
    online, offline = "#257de0", "#f47230"

    ax.text(0.05, 5.72, "Online: one decision per game state (agents/policy_agent.py, sim/policies.py)",
            fontsize=9, color=online, weight="bold", va="top")
    y, h, w = 3.35, 1.6, 2.45
    _box(ax, 0.05, y, w, h, "Game state", "player_x, width\naliens: index, x, y, is_diving\n"
         "valid_actions (laser ready?)", online)
    _box(ax, 2.85, y, w, h, "Features", "alien vx from previous state\nt_hit = (y − 1) / 8\n"
         "predicted x = x + lead·vx·t_hit\nthreats: diving, y < danger_y,\n|x − player_x| < danger_dx", online)
    _box(ax, 5.65, y, w, h, "Rules (priority order)", "1. threat?  → step away\n   from the lowest diver\n"
         "2. else target = argmin\n   |pred x − px| − dive_priority·div\n   move to it; shoot if |dx| ≤ align",
         online)
    _box(ax, 8.45, y, w, h, "Action", "move WEST / EAST\nshoot\nnothing (laser cooling)", online)
    for x0 in (2.5, 5.3, 8.1):
        _arrow(ax, (x0, y + h / 2), (x0 + 0.35, y + h / 2))
    _path(ax, [(9.7, y + h), (9.7, 5.15), (1.3, 5.15), (1.3, y + h)], INK2, "server applies the action; next state "
          "after dt = 1/30 s", (5.5, 5.17))

    ax.text(0.05, 2.55, "Offline: evolution strategy tunes the 5 parameters (sim/train_es.py)",
            fontsize=9, color=offline, weight="bold", va="top")
    y2, h2 = 0.35, 1.6
    _box(ax, 0.05, y2, 3.1, h2, "(μ+λ) ES, μ = 5, λ = 15", "box [0, 1]^5, Gaussian mutation\n"
         "σ: 0.2 → 0.03 over 30 generations\nelitist selection\n3 runs (ES seeds 0, 1, 2)", offline)
    _box(ax, 3.95, y2, 3.1, h2, "Headless simulator", "sim/runner.py, same game logic\n"
         "fixed dt = 1/30 s, 3-min cap\nplays each candidate on\ntrain seeds 0–29", offline)
    _box(ax, 7.85, y2, 3.1, h2, "Fitness", "mean final score\nover the 30 train games\n\n"
         "best run → results/es_best.json", offline)
    _arrow(ax, (3.15, y2 + h2 / 2), (3.95, y2 + h2 / 2), "candidate")
    _arrow(ax, (7.05, y2 + h2 / 2), (7.85, y2 + h2 / 2), "30 games")
    _path(ax, [(9.4, y2), (9.4, 0.05), (1.6, 0.05), (1.6, y2)], INK2, "fitness of each candidate → selection",
          (5.5, -0.22))
    _path(ax, [(9.4, y2 + h2), (9.4, 2.75), (6.9, 2.75), (6.9, y)], offline,
          "learned: danger_y, danger_dx,\nalign, lead, dive_priority", (8.15, 2.78))
    fig.savefig(out)
    plt.close(fig)


# --------------------------------------------------------------------------- 2. learning curve
def _scripted_train_fitness(seeds: list[int]) -> float:
    return float(np.mean([run_episode(ScriptedPolicy(), s)["score"] for s in seeds]))


def plot_learning(hist: list[dict], train_seeds: list[int], out: Path) -> None:
    runs = sorted({int(r["run"]) for r in hist})
    fig = plt.figure(figsize=(11, 6.2))
    gs = fig.add_gridspec(2, 5, height_ratios=[1.5, 1], hspace=0.45, wspace=0.4)
    ax = fig.add_subplot(gs[0, :])
    for run in runs:
        sub = [r for r in hist if int(r["run"]) == run]
        g = col(sub, "generation")
        c = RUN_COLORS[run % len(RUN_COLORS)]
        ax.plot(g, col(sub, "best"), color=c, label=f"run {run}: best")
        ax.plot(g, col(sub, "mean"), color=c, ls="--", lw=1.4, label=f"run {run}: population mean")
    ref = _scripted_train_fitness(train_seeds)
    ax.axhline(ref, color=INK2, lw=1.2, ls=":")
    ax.text(0.3, ref + 60, f"scripted baseline ({ref:.0f})", color=INK2, fontsize=8, va="bottom")
    ax.set_xlabel("generation")
    ax.set_ylabel("fitness: mean score on train seeds 0–29")
    ax.set_title("(a) Fitness per generation, 3 independent ES runs")
    ax.legend(ncol=3, fontsize=8, loc="lower right")
    ax.set_xlim(0, max(col(hist, "generation")))

    for i, name in enumerate(ParamPolicy.BOUNDS):
        axp = fig.add_subplot(gs[1, i])
        lo, hi = ParamPolicy.BOUNDS[name]
        for run in runs:
            sub = [r for r in hist if int(r["run"]) == run]
            axp.plot(col(sub, "generation"), col(sub, f"best_{name}"), color=RUN_COLORS[run % len(RUN_COLORS)],
                     lw=1.5)
        axp.axhline(ParamPolicy.DEFAULTS[name], color=INK2, lw=1.0, ls=":")
        axp.set_ylim(lo, hi)
        axp.set_title(name, fontsize=8.5, weight="normal", family="monospace")
        axp.set_xlabel("generation", fontsize=8)
        axp.tick_params(labelsize=7.5)
    fig.text(0.5, 0.405, "(b) Parameters of the best individual (y axis = search interval, dotted = scripted value)",
             ha="center", fontsize=10, weight="bold")
    fig.savefig(out)
    plt.close(fig)


# --------------------------------------------------------------------------- 3. comparison with baselines
def _num(v: float) -> str:
    return f"{v:.0f}" if abs(v) >= 100 else f"{v:.2g}" if abs(v) < 1 else f"{v:.3g}"


def plot_comparison(rows: list[dict], out: Path) -> None:
    panels = [("score", "final score (log scale)", True), ("waves_cleared", "waves cleared", False),
              ("lives_lost", "lives lost", False), ("ticks", "time survived [s]", False)]
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.6))
    rng = np.random.default_rng(0)  # jitter only
    for ax, (key, label, log) in zip(axes, panels):
        data = [col(rows, key, a) / (TICKS_PER_S if key == "ticks" else 1) for a in AGENTS]
        if log:
            data = [np.maximum(d, 10) for d in data]  # one random game scores 0
        bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=False,
                        medianprops={"color": INK, "lw": 1.6}, whiskerprops={"color": INK2},
                        capprops={"color": INK2})
        for patch, a in zip(bp["boxes"], AGENTS):
            patch.set(facecolor=COLORS[a] + "40", edgecolor=COLORS[a], lw=1.4)
        for i, (d, a) in enumerate(zip(data, AGENTS), start=1):
            jit = rng.uniform(-0.17, 0.17, len(d)) if key != "lives_lost" else rng.uniform(-0.2, 0.2, len(d))
            yj = d + (rng.uniform(-0.08, 0.08, len(d)) if key in ("lives_lost", "waves_cleared") else 0)
            ax.scatter(i + jit, yj, s=12, color=COLORS[a], edgecolor="white", lw=0.5, zorder=3)
            ax.text(i, 1.0, f"{_num(d.mean())}\n± {_num(d.std(ddof=1))}", transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=7.3, color=INK)
        if log:
            ax.set_yscale("log")
        if key == "lives_lost":
            ax.set_yticks([0, 1, 2, 3])
        ax.set_xticks([1, 2, 3], AGENTS)
        ax.set_ylabel(label)
    fig.suptitle("Test seeds 100–129, 3-min games: boxes = quartiles, whiskers = 1.5 IQR, dots = games, "
                 "top = mean ± std", fontsize=9, color=INK2, y=-0.02)
    fig.tight_layout(w_pad=2)
    fig.savefig(out)
    plt.close(fig)


# --------------------------------------------------------------------------- 4. game behaviour
def timeline(seed: int, max_ticks: int) -> dict:
    """Replays one es game (same loop as sim.runner.run_episode) recording score, wave and deaths every second."""
    policy = es_policy()
    policy.reset(seed)
    game = SpaceInvaders(seed=seed)
    t, score, wave, deaths = [0], [0], [1], []
    for tick in range(max_ticks):
        state = game.get_state()
        if state["game_over"]:
            break
        apply_action(game, policy(state))
        lives = game.lives
        game.update(DT)
        if game.lives < lives:
            deaths.append((tick + 1, game.score))
        if (tick + 1) % TICKS_PER_S == 0:
            t.append(tick + 1)
            score.append(game.score)
            wave.append(game.wave)
    t.append(tick + 1)
    score.append(game.score)
    wave.append(game.wave)
    return {"seed": seed, "t": np.array(t) / TICKS_PER_S, "score": np.array(score), "wave": np.array(wave),
            "deaths": deaths, "final": game.score, "over": game.game_over}


def plot_behaviour(long_rows: list[dict], seeds: list[int], max_ticks: int, workers: int | None, out: Path) -> None:
    with Pool(workers) as pool:
        lines = pool.starmap(timeline, [(s, max_ticks) for s in seeds])
    expected = {int(r["seed"]): int(r["score"]) for r in long_rows if r["agent"] == "es"}
    for ln in lines:
        assert ln["final"] == expected[ln["seed"]], f"seed {ln['seed']}: replay {ln['final']} != csv"

    fig, (ax0, ax, ax2) = plt.subplots(1, 3, figsize=(12.5, 5), gridspec_kw={"width_ratios": [1.25, 1, 1]})
    c, red, cap_min = COLORS["es"], "#ec4647", MAX_TICKS / TICKS_PER_S / 60

    # (a) raster: one row per test seed, longest games on top
    order = sorted(lines, key=lambda ln: (ln["t"][-1], -len(ln["deaths"])))
    for row, ln in enumerate(order):
        end = ln["t"][-1] / 60
        ax0.plot([0, end], [row, row], color=INK2 if ln["over"] else c, lw=1.2, alpha=0.7, solid_capstyle="butt")
        for k, (tick, _) in enumerate(ln["deaths"]):
            last = ln["over"] and k == len(ln["deaths"]) - 1
            if last:
                ax0.scatter(tick / TICKS_PER_S / 60, row, s=30, marker="x", color=red, lw=1.6, zorder=3)
            else:
                ax0.scatter(tick / TICKS_PER_S / 60, row, s=18, facecolor="white", edgecolor=INK, lw=0.9, zorder=3)
    ax0.axvline(cap_min, color=INK2, lw=1, ls=":")
    ax0.set_yticks(range(len(order)), [str(ln["seed"]) for ln in order], fontsize=6)
    ax0.set_ylim(-0.8, len(order) - 0.2)
    ax0.grid(axis="y", visible=False)
    ax0.set_xlim(0, max_ticks / TICKS_PER_S / 60)
    ax0.set_xlabel("game time [min]")
    ax0.set_ylabel("test seed")
    ax0.set_title("(a) es: when lives are lost (30-min games)")
    ax0.plot([], [], color=INK2, lw=1, ls=":", label="3-min cap")
    ax0.plot([], [], color=c, lw=1.2, label="survived 30 min")
    ax0.plot([], [], color=INK2, lw=1.2, label="game over")
    ax0.scatter([], [], s=18, facecolor="white", edgecolor=INK, label="life lost")
    ax0.scatter([], [], s=30, marker="x", color=red, label="last life lost")
    ax0.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, columnspacing=1.2)

    # (b) score over time
    for ln in lines:
        ax.plot(ln["t"] / 60, ln["score"] / 1000, color=c, lw=0.9, alpha=0.45)
        if ln["over"]:
            ax.scatter(ln["t"][-1] / 60, ln["score"][-1] / 1000, s=30, marker="x", color=red, lw=1.6, zorder=3)
    rate = np.mean([ln["score"][-1] / (ln["t"][-1] / 60) for ln in lines])
    wrate = np.mean([(ln["wave"][-1] - 1) / (ln["t"][-1] / 60) for ln in lines])
    ax.text(0.04, 0.96, f"mean rate: {rate:,.0f} points / min\n({wrate:.1f} waves cleared / min)",
            transform=ax.transAxes, va="top", fontsize=8, color=INK)
    ax.axvline(cap_min, color=INK2, lw=1, ls=":")
    ax.set_xlim(0, max_ticks / TICKS_PER_S / 60)
    ax.set_xlabel("game time [min]")
    ax.set_ylabel("score [thousands]")
    ax.set_title("(b) es score over time")

    horizon = max_ticks / TICKS_PER_S
    grid = np.logspace(0, np.log10(horizon), 400)
    for a in AGENTS:
        end = col(long_rows, "ticks", a) / TICKS_PER_S
        over = np.array([r["survived"] != "True" for r in long_rows if r["agent"] == a])
        alive = [np.mean(~over | (end > g)) for g in grid]
        ax2.step(grid, alive, where="post", color=COLORS[a], label=a)
    ax2.axvline(MAX_TICKS / TICKS_PER_S, color=INK2, lw=1, ls=":")
    ax2.set_xscale("log")
    ax2.set_xticks([1, 10, 60, 180, 1800], ["1 s", "10 s", "1 min", "3 min", "30 min"])
    ax2.set_xlim(1, horizon)
    ax2.set_ylim(-0.03, 1.03)
    ax2.set_ylabel("fraction of games not over")
    ax2.set_xlabel("game time (log scale)")
    ax2.set_title("(c) Survival of the three agents")
    ax2.legend(fontsize=8, loc="lower left")
    fig.tight_layout(w_pad=2.5)
    fig.savefig(out)
    plt.close(fig)


# --------------------------------------------------------------------------- 5. failure analysis
def plot_failures(deaths: list[dict], sweep: list[dict], danger_y: float, out: Path) -> None:
    from sim.analyse import COLLIDE_Y

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"width_ratios": [1.4, 1]})
    red, c = "#ec4647", COLORS["es"]
    step = max(float(d["dive_speed"]) for d in deaths) / TICKS_PER_S

    # (a) last observed heights of the fatal diver
    ax.axhspan(COLLIDE_Y, danger_y, color=c, alpha=0.15, lw=0)
    ax.axhline(danger_y, color=c, lw=1.2)
    ax.axhline(COLLIDE_Y, color=red, lw=1.2, ls="--")
    rng = np.random.default_rng(0)  # jitter only
    for d in deaths:
        ys = [float(y) for y in d["last_y"].split()]
        xs = np.arange(-len(ys), 0) + rng.uniform(-0.12, 0.12)
        wall = d["cause"] == "wall"
        ax.plot(xs, ys, color=INK if wall else c, lw=0.8, alpha=0.9 if wall else 0.35, marker="o", ms=3)
    ax.text(-4.35, danger_y + 0.04, f"danger_y = {danger_y:.3f}: dodge band starts", color=c, fontsize=8,
            va="bottom")
    ax.text(-4.35, COLLIDE_Y - 0.04, f"y ≈ {COLLIDE_Y}: collision (distance < 0.8)", color=red, fontsize=8,
            va="top")
    ax.text(-1.0, 2.35, f"one state = {step:.3f} cells\nband = {danger_y - COLLIDE_Y:.2f} cells", fontsize=8,
            color=INK, ha="center")
    ax.plot([], [], color=c, marker="o", ms=3, lw=0.8, label="band_skip: never seen inside the band")
    ax.plot([], [], color=INK, marker="o", ms=3, lw=0.8, label="wall: dodge blocked by the wall")
    ax.legend(fontsize=7.5, loc="upper right")
    ax.set_xticks([-4, -3, -2, -1], ["−4", "−3", "−2", "−1 (last)"])
    ax.set_xlim(-4.5, -0.5)
    ax.set_ylim(0, 3)
    ax.set_xlabel("state before the death")
    ax.set_ylabel("height y of the fatal diver")
    ax.set_title(f"(a) Fatal diver before each of the {len(deaths)} lives lost by es (test, 30 min)")

    # (b) danger_y diagnostic on the train seeds
    labels = [f"{float(r['danger_y']):.3f}\n(learned)" if r["learned"] == "True" else r["danger_y"] for r in sweep]
    x = np.arange(len(sweep))
    skip, wall = col(sweep, "band_skip"), col(sweep, "wall")
    ax2.bar(x, skip, 0.55, color=c, label="band_skip")
    ax2.bar(x, wall, 0.55, bottom=skip, color=INK2, label="wall")
    for i, tot in enumerate(skip + wall):
        ax2.text(i, tot + 0.3, f"{tot:.0f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax2.set_xticks(x, labels)
    ax2.set_xlabel("danger_y (other four parameters as learned)")
    ax2.set_ylabel("lives lost (30 games)")
    ax2.set_title("(b) Diagnostic: train seeds 0–29, 10-min games")
    ax2.legend(fontsize=8)
    fig.tight_layout(w_pad=2.5)
    fig.savefig(out)
    plt.close(fig)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results", default="results")
    p.add_argument("--out", default="results/figures")
    p.add_argument("--long-ticks", type=int, default=54000, help="cap used for results/eval_long.csv")
    p.add_argument("--workers", type=int, default=None)
    args = p.parse_args()

    res, out = Path(args.results), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, long_rows = read_csv(res / "eval.csv"), read_csv(res / "eval_long.csv")
    test_seeds = sorted({int(r["seed"]) for r in rows})
    train_seeds = parse_seeds("0-29")

    plot_pipeline(out / "fig1_pipeline.png")
    plot_learning(read_csv(res / "es_history.csv"), train_seeds, out / "fig2_learning_curve.png")
    plot_comparison(rows, out / "fig3_baselines.png")
    plot_behaviour(long_rows, test_seeds, args.long_ticks, args.workers, out / "fig4_game_behaviour.png")
    plot_failures(read_csv(res / "deaths_es.csv"), read_csv(res / "danger_y_sweep.csv"), es_policy().p["danger_y"],
                  out / "fig5_failures.png")
    for f in sorted(out.glob("*.png")):
        print(f)


if __name__ == "__main__":
    main()
