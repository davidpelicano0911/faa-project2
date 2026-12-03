"""Headless episode runner: plays server.logic.SpaceInvaders without the websocket server.

The server sends one state per tick and the agent answers with at most one action,
which is applied before the next tick. The runner reproduces that loop with a fixed
dt = 1/30 s, so an episode is fully determined by (policy, seed).
"""

from typing import Any, Callable

from server.logic import SpaceInvaders

DT = 1.0 / 30.0
MAX_TICKS = 30 * 180  # 3 minutes of game time: the game itself has no time limit


def apply_action(game: SpaceInvaders, action: dict[str, Any] | None) -> None:
    """Same dispatch as server.server.SpaceInvadersGameServer.process_action."""
    if not action:
        return
    if action.get("action") == "move" and isinstance(action.get("direction"), str):
        game.move_player(action["direction"])
    elif action.get("action") == "shoot":
        game.shoot_laser()


def run_episode(policy: Callable, seed: int, max_ticks: int = MAX_TICKS, trace: bool = False) -> dict[str, Any]:
    """Plays one game and returns its metrics (and, with trace, per-tick player x and deaths)."""
    if hasattr(policy, "reset"):
        policy.reset(seed)
    game = SpaceInvaders(seed=seed)
    kills = shots = 0
    xs: list[float] = []
    deaths: list[dict[str, float]] = []
    tick = 0
    for tick in range(max_ticks):
        state = game.get_state()
        if state["game_over"]:
            break
        action = policy(state)
        if action and action.get("action") == "shoot" and game.time_since_last_shoot >= game.shoot_cooldown:
            shots += 1
        apply_action(game, action)
        before_alive = sum(a.active for a in game.aliens)
        before_wave, before_lives, before_x = game.wave, game.lives, game.player_x
        game.update(DT)
        if game.wave > before_wave:
            kills += before_alive
        else:
            kills += before_alive - sum(a.active for a in game.aliens)
        if game.lives < before_lives:
            deaths.append({"tick": tick, "x": before_x, "wave": game.wave})
        if trace:
            xs.append(game.player_x)
    else:
        tick = max_ticks
    out = {
        "seed": seed,
        "score": game.score,
        "max_score": game.high_score,
        "waves_cleared": game.wave - 1,
        "lives_lost": 3 - game.lives,
        "kills": kills,
        "shots": shots,
        "accuracy": kills / shots if shots else 0.0,
        "ticks": tick,
        "survived": not game.game_over,
    }
    if trace:
        out["trace_x"] = xs
        out["deaths"] = deaths
    return out
