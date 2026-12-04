"""Policies: a policy maps a game state (the dict the server sends) to an action.

The same policy objects are used by the headless simulator (sim/runner.py) and
by the websocket agents in agents/, so what is evaluated is what plays.
"""

import json
from pathlib import Path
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


LASER_SPEED = 8.0  # server/logic.py: Laser speed
LASER_Y0 = 1.0     # lasers spawn at y = 1
TICK = 1.0 / 30.0  # one state per tick


class ParamPolicy:
    """The scripted rules with every threshold as a parameter, plus aim-ahead.

    Parameters (the defaults reproduce ScriptedPolicy exactly):
        danger_y:      a diver below this height is a threat
        danger_dx:     ... if it is closer than this in x
        align:         shoot when the predicted x of the target is within this of the player
        lead:          how much of the predicted alien motion to aim for (0 = aim at it, 1 = full prediction)
        dive_priority: x-distance bonus that makes diving aliens preferred targets
    """

    name = "param"
    DEFAULTS = {"danger_y": 4.0, "danger_dx": 1.5, "align": 0.5, "lead": 0.0, "dive_priority": 0.0}
    BOUNDS = {"danger_y": (1.0, 8.0), "danger_dx": (0.5, 3.0), "align": (0.1, 1.0),
              "lead": (0.0, 1.5), "dive_priority": (0.0, 6.0)}

    def __init__(self, **params: float) -> None:
        self.p = {**self.DEFAULTS, **params}
        self.prev_x: dict[int, float] = {}

    def reset(self, seed: int | None = None) -> None:
        self.prev_x = {}

    def __call__(self, state: dict[str, Any]) -> Action:
        if state.get("game_over"):
            return None
        p = self.p
        px = state["player_x"]
        width = state["width"]
        aliens = state["aliens"]
        can_shoot = any(a["action"] == "shoot" for a in state["valid_actions"])

        # 1. alien x-velocity from the previous state, and where a laser shot now would meet it
        future = {}
        for a in aliens:
            vx = (a["x"] - self.prev_x[a["index"]]) / TICK if a["index"] in self.prev_x else 0.0
            t_hit = max(0.0, a["y"] - LASER_Y0) / LASER_SPEED
            future[a["index"]] = a["x"] + p["lead"] * vx * t_hit
        self.prev_x = {a["index"]: a["x"] for a in aliens}

        # 2. dodge the lowest threatening diver
        threats = [a for a in aliens if a["is_diving"] and a["y"] < p["danger_y"] and abs(a["x"] - px) < p["danger_dx"]]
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

        # 3. target: closest predicted x, divers made closer by dive_priority
        def cost(a: dict[str, Any]) -> float:
            return abs(future[a["index"]] - px) - (p["dive_priority"] if a["is_diving"] else 0.0)

        target = min(aliens, key=cost)
        dx = future[target["index"]] - px
        if abs(dx) <= p["align"]:
            return SHOOT if can_shoot else None
        return EAST if dx > 0 else WEST


ES_BEST = Path(__file__).resolve().parent.parent / "results" / "es_best.json"


def es_policy(path: Path = ES_BEST) -> ParamPolicy:
    """ParamPolicy with the parameters found by sim/train_es.py."""
    with open(path) as fh:
        params = json.load(fh)["best"]["params"]
    policy = ParamPolicy(**params)
    policy.name = "es"
    return policy


POLICIES = {"random": RandomPolicy, "scripted": ScriptedPolicy, "param": ParamPolicy, "es": es_policy}
