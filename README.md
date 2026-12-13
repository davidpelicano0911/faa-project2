# <img src="assets/logo.svg" alt="logo" width="128" height="128" align="middle"> Space Invaders

A Space Invaders game implementation using the `ai-game-framework` (version 1.3.0 or newer).
Template for the student groups: fork this repository and develop your agent on top of it.
Documentation: <https://detiuaveiro.github.io/ai-space-invader-template/>

## Features
- Real-time backend server.
- Web-based viewer with Canvas API.
- Dummy agent (random walker/shooter).
- Manual agent (terminal-based A/D/Space control).
- Reproducible runs with `--seed`.

## Game Rules and Difficulty
- The player moves one cell West or East per action and shoots a laser (0.5 s cooldown).
- A diving alien that touches the player costs a life and resets the score to the last checkpoint.
- A diving alien that reaches the bottom costs 10 points (never below the checkpoint).
- Clearing a wave gives 100 points, sets a checkpoint and starts a harder wave.
- Difficulty grows with the wave and the score:
  - dive speed: 8 up to 14 (+0.5 per wave, +0.01 per point);
  - time between dives: 3 s down to 1 s (-0.2 s per wave, -0.005 s per point);
  - simultaneous divers: 1, plus one every two waves, up to 3;
  - from wave 3 the squad has three rows (15 aliens).

## Setup & Running the Game

### 1. Prerequisites
- Python 3.10+ installed on your host.

### 2. Create and Activate Virtual Environment
Create a virtual environment (`venv`) to isolate dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
Install the project and its dependencies (declared in `pyproject.toml`: `ai-game-framework`, `numpy`, `websockets`):
```bash
pip install -e .
```

### 4. Run the Game Server
Start the backend server (which also serves the frontend web viewer):
```bash
python3 -m server.server
```
Options (`python3 -m server.server --help`):

| Option | Default | Meaning |
|---|---|---|
| `--host`, `-H` | `0.0.0.0` | Address to bind |
| `--port`, `-p` | `8765` | Port of the viewer and of the WebSocket (`/ws`) |
| `--seed`, `-s` | none | Seed of the numpy random generator; without it the seed comes from system entropy |
| `--fps`, `-f` | `30` | Simulation frames per second |

With a seed, every reset replays the same alien dive sequence.

### 5. Open the Viewer
Open your web browser and navigate to:
```
http://localhost:8765/
```

### 6. Run the Agents
In a separate terminal (ensure the virtual environment is activated):

- **Dummy Agent**:
  ```bash
  python3 -m agents.dummy_agent [--seed N] [--uri ws://localhost:8765/ws]
  ```

- **Manual Agent (Terminal A/D/Space control)**:
  ```bash
  python3 -m agents.manual_agent
  ```

## Development
The project structure:
- `server/`: Game logic, server implementation, and visualizer assets (inside `server/viewer/`).
- `agents/`: Autonomous and manual agent implementations.
- `tests/`: Game unit tests.

## Group Identification
Fill in before submitting.

| Number | Name | E-mail |
|---|---|---|
| | | |
| | | |
| | | |

- Group number:
- Course and academic year:

## Agent Architecture
Fill in: describe the agent your group built. Keep each answer short and concrete.

### 1. Overview
- **Type: hybrid, a reactive rule-based controller whose parameters are learned.** The controller only reacts to the current state (plus the previous one, to estimate velocities); its five thresholds are not hand-picked but found offline by an evolution strategy (Class 02) that plays thousands of games in a headless copy of the game. A reactive agent is enough because the only danger in the game, the diving alien, can be read directly from the state, and the learned part makes it good at it. See [Approach](#3-approach).

### 2. Perception
- Fields used: `player_x`, `width`, `aliens` (`index`, `x`, `y`, `is_diving`) and `valid_actions` (to know whether the laser is ready). `lasers` are not used.
- Derived features:
  - **alien x-velocity**, from the alien's `x` in the previous state (`index` identifies it), divided by one tick (1/30 s);
  - **time for a laser to reach the alien**, `(y - 1) / 8` (lasers spawn at `y = 1` and rise at 8 cells/s);
  - **predicted x of each alien** when the laser would meet it: `x + lead · vx · t_hit`;
  - **threats**: diving aliens below `danger_y` and closer than `danger_dx` in `x`.

### 3. Decision Making
- Algorithm: two prioritised rules with learned thresholds (an evolved controller).
- Priorities: **dodge first, then attack.**
  1. If there is a threat, step away from the lowest one (towards the free side at a wall).
  2. Otherwise pick the target with the lowest cost `|predicted x - player_x| - dive_priority · is_diving`, move towards its predicted x, and shoot when it is within `align`.

### 4. Actions
- `move WEST` / `move EAST`: to dodge, or to walk under the predicted x of the target.
- `shoot`: when aligned with the target and the laser is ready (`shoot` is in `valid_actions`).
- nothing: when aligned but the laser is still cooling down. One action per state, as the server expects.

### 5. Parameters and Training (if any)
- Five parameters, tuned by a (μ+λ) evolution strategy on the train seeds 0–29 (three independent runs with ES seeds 0, 1, 2). The values and the full method are in [Approach](#3-approach) and [Methodology](#4-methodology).

### 6. Results
The `es` agent on the 30 test seeds (100–129), 3-minute games in the headless simulator (`results/eval.csv`). Full tables, with both baselines and the 30-minute games, are in [`results/summary.md`](results/summary.md) and in [Evaluation and Conclusion](#5-evaluation-and-conclusion).

| Seed | Waves cleared | Final score | Lives lost |
|---|---|---|---|
| 100 | 20 | 4800 | 0 |
| 101 | 19 | 4670 | 0 |
| 102 | 20 | 4860 | 0 |
| 103 | 19 | 4570 | 0 |
| 104 | 19 | 4660 | 0 |
| 105 | 19 | 4690 | 0 |
| 106 | 19 | 4710 | 0 |
| 107 | 19 | 4620 | 0 |
| 108 | 19 | 4680 | 0 |
| 109 | 19 | 4680 | 0 |
| 110 | 20 | 4900 | 0 |
| 111 | 19 | 4640 | 0 |
| 112 | 20 | 4850 | 0 |
| 113 | 19 | 4650 | 0 |
| 114 | 19 | 4630 | 0 |
| 115 | 20 | 4900 | 0 |
| 116 | 19 | 4600 | 0 |
| 117 | 20 | 4830 | 0 |
| 118 | 19 | 4680 | 0 |
| 119 | 19 | 4600 | 1 |
| 120 | 19 | 4550 | 0 |
| 121 | 19 | 4720 | 0 |
| 122 | 19 | 4620 | 0 |
| 123 | 19 | 4700 | 0 |
| 124 | 19 | 4490 | 2 |
| 125 | 19 | 4700 | 0 |
| 126 | 20 | 4840 | 0 |
| 127 | 18 | 4430 | 0 |
| 128 | 20 | 4820 | 0 |
| 129 | 19 | 4630 | 0 |
| **mean ± std** | **19.23 ± 0.50** | **4691 ± 117** | **0.10 ± 0.40** |

### 7. Limitations and Future Work
-

### 8. Run Instructions
```bash
python3 -m server.server --seed 1             # terminal 1, viewer on http://localhost:8765
python3 -m agents.policy_agent --policy es    # terminal 2 (also: random, scripted)
python -m sim.train_es --runs 3 --gens 30     # re-train (about 20 min on 12 cores)
python -m sim.evaluate                        # 30 test seeds -> results/eval.csv
python -m sim.evaluate --max-ticks 54000 --out results/eval_long.csv   # 30-minute games
python -m sim.analyse                         # tables and failure analysis -> results/summary.md, deaths_es.csv
python -m sim.plots                           # figures -> results/figures/ (run after sim.analyse)
python -m sim.issues                          # reproduces the template issues -> results/issues.md
```

---

# Project Report

## 1. Identification
*TODO (Pedro).*

## 2. Problem
*TODO (Pedro).*

## 3. Approach

### 3.1 From hand-written rules to a learned controller
The agent is built in three steps, each one a policy in [`sim/policies.py`](sim/policies.py) (a policy maps the state sent by the server to one action):

| Policy | What it is | Role |
|---|---|---|
| `random` | uniform choice over `valid_actions` plus "do nothing", the same as `agents/dummy_agent.py` | trivial baseline |
| `scripted` | the two rules of [Decision Making](#3-decision-making) with hand-picked thresholds and no aim-ahead | simple baseline |
| `es` | the same rules (`ParamPolicy`) with five parameters found by an evolution strategy | **our agent** |

`ParamPolicy` with its default parameters reproduces `scripted` exactly (same 531.67 mean score on the 30 test seeds), so the gain of `es` over `scripted` comes only from the learned parameters and from aim-ahead.

### 3.2 Parameters and search space

| Parameter | Meaning | `scripted` | Search interval | `es` (best run) |
|---|---|---|---|---|
| `danger_y` | a diver below this height is a threat | 4.0 | [1, 8] | 1.23 |
| `danger_dx` | ... if closer than this in `x` | 1.5 | [0.5, 3] | 1.64 |
| `align` | shoot when the predicted `x` is within this distance | 0.5 | [0.1, 1] | 0.75 |
| `lead` | fraction of the predicted alien motion to aim for | 0 | [0, 1.5] | 0.38 |
| `dive_priority` | how much closer a diving alien looks when choosing a target | 0 | [0, 6] | 5.94 |

The intervals come from the game: heights go from 0 to 10, a step is one cell, and `lead = 1` is the full linear prediction. The first version of the search used `dive_priority` in [0, 3] and the best value ended on the bound (3.0) in two of the three runs, so the interval was widened to [0, 6] and the training repeated (test score 4622 ± 76 → 4691 ± 117). The best value again ends near the bound (5.94, 4.36 and 6.0 in the three runs), but larger values no longer change the result: with the other parameters fixed, `dive_priority` = 3, 6, 10 and 20 give 4647, 4710, 4689 and 4688 on the train seeds. Beyond about 6 a diving alien is always the target, so [0, 6] already covers the useful range. The first training is kept in [`results/es_v1_narrow/`](results/es_v1_narrow/).

### 3.3 Why an evolution strategy
- **The objective is a black box.** The score of a parameter vector is only known by playing; it is not differentiable and it jumps (one death resets the score to the last checkpoint). Blind optimisation (Class 02) needs only these evaluations.
- **The search space is small.** Five continuous parameters are well within reach of an evolution strategy, while reinforcement learning on the raw state would need far more games, a reward design and a function approximator.
- **Evaluations are cheap and parallel.** The headless simulator ([`sim/runner.py`](sim/runner.py)) plays a 3-minute game in a fraction of a second, and the candidates of a generation are evaluated in parallel on all cores.
- **The result is interpretable.** The learned values can be read and explained against the rules of the game (see the evaluation).

### 3.4 The evolution strategy
[`sim/train_es.py`](sim/train_es.py) runs a **(μ+λ) evolution strategy** in the search box normalised to [0, 1]^5:

| Setting | Value |
|---|---|
| parents μ / children λ | 5 / 15 |
| generations | 30 |
| initial population | the `scripted` values + 19 uniform random points |
| mutation | Gaussian, σ decays geometrically from 0.2 to 0.03; children are clipped to the box |
| selection | the μ best of parents + children survive (elitist: the best never gets worse) |
| fitness | mean final score over the 30 train seeds (0–29), 3-minute games |
| runs | 3 independent runs (ES seeds 0, 1, 2); the agent uses the run with the best train fitness |
| cost per run | 20 + 30 × 15 = 470 candidates × 30 games = 14 100 games |

The large σ at the start explores the whole box; the small σ at the end fine-tunes around the best point. The history of every generation (best, mean and spread of the population, best parameters) is written to `results/es_history.csv` and the selected parameters to `results/es_best.json`.

## 4. Methodology

### 4.1 Headless simulator
Training and evaluation use [`sim/runner.py`](sim/runner.py), which plays `server.logic.SpaceInvaders` directly, without the WebSocket server:
- the server sends one state per tick and the agent answers with at most one action, applied before the next tick; the runner does the same, with the same action dispatch as `server.server`;
- the time step is fixed at `dt = 1/30` s, so a game is fully determined by the policy and the seed. On the real server `dt` depends on the timing of the event loop, which is why results are measured in the simulator;
- the game has no time limit, so every game is capped at **3 minutes** of game time (5400 ticks) for training and for the main evaluation. A longer evaluation (30 minutes) checks what happens after the cap.

The same policy objects drive the real agent ([`agents/policy_agent.py`](agents/policy_agent.py)), so what is evaluated is what plays.

### 4.2 Seeds and leakage
| Use | Seeds |
|---|---|
| tuning `ParamPolicy` by hand and training the ES (fitness) | **train**: 0–29 |
| final comparison of the agents | **test**: 100–129 |
| the evolution strategy itself | 0, 1, 2 (one per run) |

The test seeds are never used to choose anything: not the parameters, not the ES run (chosen by train fitness), not the design of the rules. The seed fixes which alien dives, so the test games are dive sequences the agent never saw while learning. All agents play the **same** 30 test games, so the comparison is paired.

### 4.3 Metrics
For every game ([`sim/evaluate.py`](sim/evaluate.py) → `results/eval.csv`):

| Metric | Meaning |
|---|---|
| `score` | final score (the game's own measure; a death resets it to the last checkpoint) |
| `max_score` | highest score reached during the game |
| `waves_cleared` | waves fully destroyed |
| `lives_lost` | 0 to 3 |
| `kills`, `accuracy` | aliens hit, and hits / shots fired |
| `ticks` | time survived (30 ticks = 1 s), at most the cap |

Each metric is reported as **mean ± standard deviation** over the 30 test seeds, together with the median and the range, against both baselines. The spread of the training is shown by the three independent ES runs.

### 4.4 Reproducibility
Every source of randomness has a seed: the game (`--seed` / the episode seed), the random baseline (seeded with the episode seed), and the evolution strategy (its run index). Running the evaluation twice gives identical CSV files.
```bash
pip install -e .
python -m sim.train_es --runs 3 --gens 30     # -> results/es_history.csv, results/es_best.json
python -m sim.evaluate                        # -> results/eval.csv (random, scripted, es on seeds 100-129)
```

## 5. Evaluation and Conclusion
*TODO (Pedro): results table, plots, failure analysis, limits, future work.*

## 6. Issues
We read `server/logic.py`, `server/server.py` and the game loop of the framework (`aigf/main.py`) and found six issues, ordered by impact. [`sim/issues.py`](sim/issues.py) reproduces all of them on the unmodified game, with fixed seeds (train seeds only), and writes the numbers below to [`results/issues.md`](results/issues.md):
```bash
python -m sim.issues      # about 6 s; the output is the same on every run
```
Our agent does not use any of them: it sends one action per state and every result in this report is measured at 30 fps.

### 6.1 Unlimited moves per tick (exploit)
- **What.** `process_action` applies every message as soon as it arrives, and the framework reads the socket in a loop (`async for msg in websocket`) with no limit per tick. A move is always one full cell. So the speed of the player is set by how fast the client sends messages, not by the game: five `move EAST` messages before one tick take the player from x = 5 to x = 10, while a diver at full speed falls 0.47 cells per tick.
- **Impact.** A client can teleport out of any dive. With the same `es` agent on the train seeds (10-minute games), only adding "jump to the column farthest from the divers below y = 3" takes the lives lost from 22 (16 of 30 games with a death) to **0**. All the deaths of [§5](#5-evaluation-and-conclusion) disappear without any learning.
- **Reproduce.** `python -m sim.issues` (section 1), or on the real server: `python3 -m server.server --seed 1`, then a client that answers each state with several `{"action": "move", "direction": "EAST"}` messages.
- **Fix.** Keep at most one pending action per player and apply it in `tick`, or move the player with a fixed speed in cells per second.

### 6.2 The squad jumps when the difficulty changes (bug)
- **What.** The formation motion is `sin(freq * difficulty_scale * time_elapsed + phase)` (and the sweep `sin(1.2 * difficulty_scale * time_elapsed)`), where `difficulty_scale` grows with the score. When the score changes, the phase does not move smoothly: it jumps by `freq * Δscale * time_elapsed`, a jump that grows with the time played. The fastest legal step of a formation alien is 0.21 cells per tick. After +10 points the step is 0.30 at t = 5 s, 0.71 at 20 s, 2.22 at 60 s and 2.88 at 300 s.
- **Impact.** Every kill teleports the whole squad until the dive speed reaches its maximum (14: 600 points at wave 1, fewer in later waves). In real 3-minute games (seeds 0–2) there are 92 to 161 ticks above the legal step, with jumps up to 0.82–0.96 cells (`es`) and 1.13–1.54 cells (`scripted`), in the first ~25 s. An agent that aims ahead from the last two positions (as ours does) aims at the wrong place right after each kill. A death resets the score, lowers the difficulty and makes the squad jump again.
- **Reproduce.** `python -m sim.issues` (section 2); in the viewer, watch the squad in the first 20 s of `--seed 1` with `agents.policy_agent --policy es`: it shakes after each kill.
- **Fix.** Integrate the phase each tick (`self.t += difficulty_scale * dt`, then `sin(freq * self.t + phase)`) instead of multiplying the total time by the current scale.

### 6.3 Collisions depend on `--fps` (tunnelling)
- **What.** The framework uses a fixed `dt = 1/fps`, and collisions are only tested at the end of each tick, as a distance below 0.8 (a band 1.6 cells wide). When one tick moves an object further than that, it can pass through. With one diver at full speed straight above the player (41 start heights):

| fps | diver step | diver passes through the player | laser passes through the diver |
|---|---|---|---|
| 30 | 0.47 | 0/41 | 0/41 |
| 15 | 0.93 | 0/41 | 0/41 |
| 10 | 1.40 | 0/41 | 12/41 |
| 5 | 2.80 | 17/41 | 13/41 |

- **Impact.** `python3 -m server.server --fps 10` is a different game: lasers miss divers they touch. At `--fps 5` divers also miss the player. The option looks harmless (it only sets the frame rate), but it changes the rules.
- **Reproduce.** `python -m sim.issues` (section 3).
- **Fix.** Test collisions on the segment travelled in the tick (swept test), or run the physics at a fixed internal step whatever the server fps.

### 6.4 A diver that reaches the bottom jumps back to the squad and costs nothing at a checkpoint
- **What.** `reset_dive` only clears `is_diving`. On the next tick the figure-8 formula puts the alien back in the squad: in the test, from (9.00, −0.30) to (2.60, 8.22), 10.7 cells in one tick. The −10 penalty is cut at `checkpoint_score`, so right after a wave the miss costs nothing, and the alien is not removed and can dive again.
- **Impact.** Letting divers pass is free just after a checkpoint, and the teleport is visible in the viewer. The same jump happens to all divers when the player dies.
- **Reproduce.** `python -m sim.issues` (section 4).
- **Fix.** Make the alien fly back to its place, or remove it from the wave, and apply the penalty without the floor.

### 6.5 `high_score` survives `reset_game`
- **What.** `reset_game` resets score, wave and lives but not `high_score`, and it is also what runs on `reset_sim` and when the agent disconnects. After 60 s of `es` on seed 0 and a reset: score 0, wave 1, `high_score` 1470.
- **Impact.** The `high_score` field of a new game mixes several games, so it cannot be used as the result of one game (we use `max_score` from a fresh `SpaceInvaders` per game for this reason).
- **Reproduce.** `python -m sim.issues` (section 5), or in the viewer play a game, press reset and look at the high score.
- **Fix.** Reset it in `reset_game`, or label it as the session best.

### 6.6 A second agent is never promoted to player
- **What.** `on_player_connect` only takes the first agent; a second one gets a warning. When the first one leaves, `player_id` becomes `None` and the game goes to LOBBY, but the second agent, still connected, is never made the player: its moves are ignored and the game stays stopped until a new agent connects.
- **Impact.** If an agent is restarted while its old connection is still open, the new agent is the second one: when the old connection closes, the new agent waits forever.
- **Reproduce.** `python -m sim.issues` (section 6) calls `on_player_connect(1)`, `on_player_connect(2)`, `on_player_disconnect(1)` and a move from agent 2.
- **Fix.** Keep a queue of connected agents and promote the next one on disconnect.
