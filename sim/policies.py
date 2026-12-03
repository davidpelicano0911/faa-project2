"""Policies: a policy maps a game state (the dict the server sends) to an action.

The same policy objects are used by the headless simulator (sim/runner.py) and
by the websocket agents in agents/, so what is evaluated is what plays.
"""

from typing import Any

import numpy as np

Action = dict[str, Any] | None

WEST: Action = {"action": "move", "direction": "WEST"}
EAST: Action = {"action": "move", "direction": "EAST"}
SHOOT: Action = {"action": "shoot"}


class RandomPolicy:
    """Trivial baseline, identical to agents/dummy_agent.py: uniform over valid actions + do nothing."""

    name = "random"

    def __init__(self, seed: int | None = None) -> None:
        self.rng = np.random.default_rng(seed)

    def reset(self, seed: int | None = None) -> None:
        self.rng = np.random.default_rng(seed)

    def __call__(self, state: dict[str, Any]) -> Action:
        if state.get("game_over"):
            return None
        choices = [*state.get("valid_actions", []), None]
        return choices[int(self.rng.integers(len(choices)))]


class ScriptedPolicy:
    """Simple hand-written baseline.

    1. If a diving alien is low and close in x, step away from it.
    2. Otherwise move under the alien closest in x and shoot when aligned.
    """

    name = "scripted"

    def __init__(self, danger_y: float = 4.0, danger_dx: float = 1.5, align: float = 0.5) -> None:
        self.danger_y = danger_y
        self.danger_dx = danger_dx
        self.align = align

    def reset(self, seed: int | None = None) -> None:  # deterministic: nothing to reset
        pass

    def __call__(self, state: dict[str, Any]) -> Action:
        if state.get("game_over"):
            return None
        px = state["player_x"]
        width = state["width"]
        aliens = state["aliens"]
        can_shoot = any(a["action"] == "shoot" for a in state["valid_actions"])

        # 1. dodge the closest dangerous diver
        threats = [a for a in aliens if a["is_diving"] and a["y"] < self.danger_y and abs(a["x"] - px) < self.danger_dx]
        if threats:
            t = min(threats, key=lambda a: a["y"])
            go_west = t["x"] >= px
            if go_west and px <= 0.0:
                go_west = False
            elif not go_west and px >= width - 1:
                go_west = True
            return WEST if go_west else EAST

        if not aliens:
            return None

        # 2. align with the alien closest in x and shoot
        target = min(aliens, key=lambda a: abs(a["x"] - px))
        dx = target["x"] - px
        if abs(dx) <= self.align:
            return SHOOT if can_shoot else None
        return EAST if dx > 0 else WEST


POLICIES = {"random": RandomPolicy, "scripted": ScriptedPolicy}
