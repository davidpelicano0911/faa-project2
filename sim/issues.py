"""Reproduces the issues found in the Space Invaders template (README §6).

    python -m sim.issues

Output: results/issues.md (one section per issue, with the numbers quoted in the README) and the same text on stdout.
Every check uses fixed seeds (train seeds 0-29 only) and the unmodified game in server/; nothing here changes the
agent or the game.
"""

import argparse
import asyncio
import math
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from server.logic import BASE_DIVE_SPEED, MAX_DIVE_SPEED, SpaceInvaders
from server.server import SpaceInvadersGameServer
from sim.policies import POLICIES, es_policy
from sim.runner import DT, apply_action

TICKS_PER_MIN = 60 * 30
EXPLOIT_SEEDS = range(30)  # train seeds
EXPLOIT_TICKS = 10 * TICKS_PER_MIN
JUMP_SEEDS = range(3)
JUMP_TICKS = 3 * TICKS_PER_MIN
FPS_LIST = [30, 15, 10, 5]
START_HEIGHTS = np.linspace(4.0, 6.0, 41)
# Fastest legal motion of a formation alien: sweep 1.5*1.2*s, figure-8 x 1.0*1.45*s, y 0.55*2*1.45*s (s <= 1.75).
MAX_SCALE = MAX_DIVE_SPEED / BASE_DIVE_SPEED
MAX_STEP = MAX_SCALE * math.hypot(1.5 * 1.2 + 1.0 * 1.45, 0.55 * 2 * 1.45) * DT


# --------------------------------------------------------------------------- 1. unlimited moves per tick
def teleport(game: SpaceInvaders, target: int) -> None:
    """What a client can do on the real server: send as many move messages as it likes before the next tick."""
    while game.player_x < target:
        game.move_player("EAST")
    while game.player_x > target:
        game.move_player("WEST")


def safest_column(game: SpaceInvaders) -> int | None:
    """Column farthest from the low divers, or None if no diver is near the player."""
    low = [a for a in game.aliens if a.active and a.is_diving and a.y < 3.0]
    if not any(abs(a.x - game.player_x) < 2.0 for a in low):
        return None
    cols = range(game.width)
    return max(cols, key=lambda c: (min(abs(c - a.x) for a in low), -abs(c - game.player_x)))


def play(args: tuple[int, bool]) -> tuple[int, int, int]:
    """10-min game of es on one seed; with exploit, it teleports away from low divers. Returns (seed, lives, score)."""
    seed, exploit = args
    policy = es_policy()
    policy.reset(seed)
    game = SpaceInvaders(seed=seed)
    for _ in range(EXPLOIT_TICKS):
        if game.game_over:
            break
        action = policy(game.get_state())
        if exploit and (col := safest_column(game)) is not None:
            teleport(game, col)
            action = None
        apply_action(game, action)
        game.update(DT)
    return seed, 3 - game.lives, game.score


def issue_teleport(pool: Pool) -> list[str]:
    game = SpaceInvaders(seed=0)
    x0 = game.player_x
    for _ in range(5):
        game.move_player("EAST")
    one_tick = game.player_x - x0
    base = pool.map(play, [(s, False) for s in EXPLOIT_SEEDS])
    expl = pool.map(play, [(s, True) for s in EXPLOIT_SEEDS])
    lb, le = np.array([r[1] for r in base]), np.array([r[1] for r in expl])
    sb, se = np.array([r[2] for r in base]), np.array([r[2] for r in expl])
    return [
        "## 1. Unlimited moves per tick (exploit)",
        (f"- Five `move EAST` messages before one tick: player_x {x0:.0f} -> {game.player_x:.0f} ({one_tick:.0f} cells "
        f"in one tick; a diver at 14 cells/s falls {14 * DT:.2f} cells per tick)."),
        ("- es on train seeds 0-29, 10-min games, without / with teleport dodge (jump to the column farthest from "
        "divers below y = 3):"),
        (f"  - lives lost: {lb.sum()} -> {le.sum()} (per game {lb.mean():.2f} ± {lb.std(ddof=1):.2f} -> "
        f"{le.mean():.2f} ± {le.std(ddof=1):.2f}); games with a death: {(lb > 0).sum()} -> {(le > 0).sum()} of 30"),
        f"  - score: {sb.mean():.0f} ± {sb.std(ddof=1):.0f} -> {se.mean():.0f} ± {se.std(ddof=1):.0f}",
    ]


# --------------------------------------------------------------------------- 2. formation jumps
def step_after_score_change(t: float, delta: int) -> tuple[float, float]:
    """Largest step of a formation alien in one tick at time t, without and with a score change of delta points."""
    steps = []
    for d in (0, delta):
        game = SpaceInvaders(seed=0)
        game.dive_cooldown = 1e9  # no dives: only the formation moves
        game.time_elapsed = t
        game.update(DT)
        before = [(a.x, a.y) for a in game.aliens]
        game.score += d
        game.update(DT)
        steps.append(max(math.dist(p, (a.x, a.y)) for p, a in zip(before, game.aliens, strict=True)))
    return steps[0], steps[1]


def jumps_in_game(policy_name: str, seed: int) -> tuple[float, float, int]:
    """Largest formation step in a 3-min game (time [s] of it) and the number of steps above MAX_STEP."""
    policy = es_policy() if policy_name == "es" else POLICIES[policy_name]()
    policy.reset(seed)
    game = SpaceInvaders(seed=seed)
    prev: dict[int, tuple] = {}
    hist: dict[int, tuple] = {}
    worst, when, n_big = 0.0, 0.0, 0
    for _ in range(JUMP_TICKS):
        if game.game_over:
            break
        apply_action(game, policy(game.get_state()))
        game.update(DT)
        cur = {a.index: (a.x, a.y, game.wave, a.is_diving) for a in game.aliens if a.active}
        for i, (x, y, wave, diving) in cur.items():
            # skip the first tick of a wave and aliens that were diving (they return to the squad in one tick: issue 4)
            if diving or i not in prev or i not in hist or prev[i][3] or hist[i][3] or not wave == prev[i][2] == hist[i][2]:
                continue
            d = math.dist((x, y), prev[i][:2])
            n_big += d > MAX_STEP + 1e-9
            if d > worst:
                worst, when = d, game.time_elapsed
        hist, prev = prev, cur
    return worst, when, n_big


def issue_jumps() -> list[str]:
    lines = [
        "## 2. The squad jumps when the difficulty changes (bug)",
        f"- Fastest legal step of a formation alien: {MAX_STEP:.3f} cells per tick.",
        "- One tick with and without +10 points (seed 0, wave 1, no dives):",
        "",
        "| time [s] | step, score unchanged | step, +10 points |",
        "|---|---|---|",
    ]
    for t in (5.0, 20.0, 60.0, 300.0):
        a, b = step_after_score_change(t, 10)
        lines.append(f"| {t:.0f} | {a:.3f} | {b:.3f} |")
    lines += ["", "- In real 3-min games (seeds 0-2): largest formation step and ticks with a step above the bound:", "",
              "| agent | seed | largest step | at [s] | ticks above bound |", "|---|---|---|---|---|"]
    for name in ("scripted", "es"):
        for seed in JUMP_SEEDS:
            worst, when, n_big = jumps_in_game(name, seed)
            lines.append(f"| {name} | {seed} | {worst:.2f} | {when:.1f} | {n_big} |")
    return lines


# --------------------------------------------------------------------------- 3. tunnelling at low fps
def diver_misses_player(fps: int, y0: float) -> bool:
    game = SpaceInvaders(seed=0, fps=fps)
    alien = game.aliens[0]
    game.aliens = [alien]
    alien.start_dive(game.player_x, speed=MAX_DIVE_SPEED)
    alien.x, alien.y = game.player_x, y0
    while alien.is_diving and game.lives == 3:
        game.update(1.0 / fps)
    return game.lives == 3


def laser_misses_diver(fps: int, y0: float) -> bool:
    game = SpaceInvaders(seed=0, fps=fps)
    alien = game.aliens[0]
    game.aliens = [alien]
    alien.start_dive(game.player_x, speed=MAX_DIVE_SPEED)
    alien.x, alien.y = game.player_x, y0
    game.shoot_laser()
    while alien.active and alien.is_diving and game.lives == 3:
        game.update(1.0 / fps)
    return alien.active


def issue_fps() -> list[str]:
    n = len(START_HEIGHTS)
    lines = [
        "## 3. Collisions depend on --fps (tunnelling)",
        (f"- One diver at {MAX_DIVE_SPEED:.0f} cells/s straight above the player, {n} start heights in "
        f"[{START_HEIGHTS[0]:.0f}, {START_HEIGHTS[-1]:.0f}]; collision radius 0.8."),
        "",
        "| fps | diver step | diver passes through the player | laser passes through the diver |",
        "|---|---|---|---|",
    ]
    for fps in FPS_LIST:
        a = sum(diver_misses_player(fps, y) for y in START_HEIGHTS)
        b = sum(laser_misses_diver(fps, y) for y in START_HEIGHTS)
        lines.append(f"| {fps} | {MAX_DIVE_SPEED / fps:.2f} | {a}/{n} | {b}/{n} |")
    return lines


# --------------------------------------------------------------------------- 4. diver back to the squad
def issue_diver_reset() -> list[str]:
    game = SpaceInvaders(seed=0)
    game.dive_cooldown = 1e9
    alien = game.aliens[0]
    alien.start_dive(9.0, speed=MAX_DIVE_SPEED)  # below y = 3 the target is fixed: x = 9, away from the player
    alien.x, alien.y = 9.0, 2.5
    while alien.is_diving:
        game.update(DT)
        low = (alien.x, alien.y)
        score_at_bottom = game.score
    game.update(DT)
    return [
        "## 4. A diver that reaches the bottom jumps back to the squad and costs nothing at a checkpoint",
        (f"- Seed 0, alien 0 dives at x = 9, away from the player: last position ({low[0]:.2f}, {low[1]:.2f}), next tick "
        f"({alien.x:.2f}, {alien.y:.2f}) -> {math.dist(low, (alien.x, alien.y)):.1f} cells in one tick."),
        (f"- Score after the miss: {score_at_bottom} (checkpoint {game.checkpoint_score}): the -10 is cut at the "
        f"checkpoint, the alien is not destroyed and can dive again."),
    ]


# --------------------------------------------------------------------------- 5. high_score across games
def issue_high_score() -> list[str]:
    policy = es_policy()
    policy.reset(0)
    game = SpaceInvaders(seed=0)
    for _ in range(TICKS_PER_MIN):
        apply_action(game, policy(game.get_state()))
        game.update(DT)
    before = game.get_state()["high_score"]
    game.reset_game()  # also what on_player_disconnect and reset_sim do
    after = game.get_state()
    return [
        "## 5. high_score survives reset_game",
        (f"- Seed 0, es for 60 s: high_score {before}. After reset_game(): score {after['score']}, wave "
        f"{after['wave']}, high_score {after['high_score']}."),
    ]


# --------------------------------------------------------------------------- 6. second agent never takes over
def issue_orphan() -> list[str]:
    server = SpaceInvadersGameServer(seed=0)

    async def scenario() -> list[str]:
        out = []
        await server.on_player_connect(1)
        await server.on_player_connect(2)
        out.append(f"agents 1 and 2 connected: player_id={server.player_id}, state={server.state.name}")
        await server.on_player_disconnect(1)
        out.append(f"agent 1 left (agent 2 still connected): player_id={server.player_id}, state={server.state.name}")
        await server.process_action(2, {"action": "move", "direction": "EAST"})
        out.append(f"agent 2 sends move EAST: player_x={server.game.player_x:.0f} (ignored)")
        return out

    return ["## 6. A second agent is never promoted to player"] + [f"- {s}" for s in asyncio.run(scenario())]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("results/issues.md"))
    args = parser.parse_args()
    with Pool() as pool:
        sections = [issue_teleport(pool), issue_jumps(), issue_fps(), issue_diver_reset(), issue_high_score(),
                    issue_orphan()]
    text = "# Issues in the template (python -m sim.issues)\n\n" + "\n\n".join("\n".join(s) for s in sections) + "\n"
    args.out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
