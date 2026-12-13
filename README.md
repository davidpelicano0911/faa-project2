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

| Number | Name | E-mail |
|---|---|---|
| 113391 | David Pelicano | davidpoetapelicano@ua.pt |
| 114208 | Pedro Melo | pedro.m.melo@ua.pt |

- Group number: TODO
- Course and academic year: MEI (David Pelicano) and MECT (Pedro Melo), course unit FAA (Fundamentos de Aprendizagem Automática), University of Aveiro, 2026/2027

## Agent Architecture

### 1. Overview
- **Type: hybrid, a reactive rule-based controller whose parameters are learned.** The controller only reacts to the current state (plus the previous one, to estimate velocities); its five thresholds are not hand-picked but found offline by an evolution strategy (Class 02) that plays thousands of games in a headless copy of the game. A reactive agent is enough because the only danger in the game, the diving alien, can be read directly from the state, and the learned part makes it good at it. See [Approach](#3-approach).

![Pipeline of the agent](results/figures/fig1_pipeline.png)

*__Figure 1.__ The agent and its training. Top: for every state the server sends, the agent (1) reads features from the state, drawn here on the real 11 × 11 board: the x-speed of a diving alien from its previous position, the aim point ahead of it (a fraction `lead` of its motion until a laser reaches it), and the danger zone around the player, to scale; (2) applies two rules in order, dodge first and attack otherwise; (3) sends one action. Bottom: the evolution strategy that found the five parameters offline. Orange marks what was learned: the five parameters, the tags that show which rule uses each one, and the danger zone they define.*

The three panels are described in [Perception](#2-perception), [Decision Making](#3-decision-making) and [Actions](#4-actions); the training band in [Approach §3.4](#34-the-evolution-strategy). Only the five parameters cross from training to the agent: the rules themselves are fixed.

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
Details and numbers in [Evaluation and Conclusion](#5-evaluation-and-conclusion).
- **The dodge band is thinner than one step of a diver.** The learned `danger_y` = 1.23 and a collision happens below y ≈ 0.78, so the agent only reacts to a diver inside a band 0.45 cells high. At full speed a diver falls 0.467 cells per state, so 2.7% of the dives are never seen inside the band and the agent stays under them. This causes 52 of the 56 lives lost in the 30-minute games.
- **The ES did not see this failure.** Its fitness is the score of 3-minute games, where this death happens about once every 14–16 minutes, so it costs almost nothing.
- **A wall can turn the dodge into a step towards the diver** (4 of the 56 lives): at x = 0 or 10 with the diver on the inner side, the rule wants to step out, the wall blocks it and the code steps the other way.
- **The agent is purely reactive.** It keeps one previous state, ignores `lasers` and has only five parameters; it cannot plan a path between several divers (all 56 deaths had one diver on screen, so this was not the limit here).
- **Future work.** Train with longer games or with a penalty per life lost; give `danger_y` a lower bound of collision height + one step (≈ 1.25); stand still at a wall instead of stepping into the diver. On the train seeds, only raising `danger_y` to 1.3 takes the lives lost in 10-minute games from 22 to 2.

### 8. Run Instructions
```bash
python3 -m server.server --seed 1             # terminal 1, viewer on http://localhost:8765
python3 -m agents.policy_agent --policy es    # terminal 2 (also: random, scripted)
python -m sim.train_es --runs 3 --gens 30     # re-train (about 20 min on 12 cores)
python -m sim.evaluate                        # 30 test seeds -> results/eval.csv
python -m sim.evaluate --max-ticks 54000 --out results/eval_long.csv   # 30-minute games
python -m sim.analyse                         # tables and failure analysis -> results/summary.md, deaths_es.csv
python -m sim.plots                           # figures -> results/figures/ (run after sim.analyse; fig1 needs inkscape)
python -m sim.issues                          # reproduces the template issues -> results/issues.md
```

---

# Project Report

## 1. Identification
- **Group:** David Pelicano (113391, MEI) and Pedro Melo (114208, MECT), see [Group Identification](#group-identification).
- **Course unit:** FAA, University of Aveiro, 2026/2027. **Date:** December 2026.
- **Topic:** 2, the Space Invaders agent. Repository: <https://github.com/davidpelicano0911/faa-project2>.
- **The project in one line:** a reactive rule-based Space Invaders agent whose five thresholds are learned by a (μ+λ) evolution strategy in a headless copy of the game.

## 2. Problem

### 2.1 The game
The game ([`server/logic.py`](server/logic.py)) is played on an 11 × 11 board. The player sits on the bottom row (y = 0) and moves one cell West or East per action, between x = 0 and x = 10. It shoots lasers that start at y = 1 and rise at 8 cells/s, with a cooldown of 0.5 s. A squad of aliens (two rows of five, three rows from wave 3) sways at the top of the board. Every few seconds an alien leaves the squad and dives towards the player. A diver that touches the player costs a life and resets the score to the last checkpoint; the game ends after 3 lives. Clearing a wave gives 100 points and a checkpoint. The game gets harder with the wave and the score: divers become faster (up to 14 cells/s), more frequent and more numerous ([Game Rules and Difficulty](#game-rules-and-difficulty)). There is no time limit.

### 2.2 Observations and actions
The server runs at 30 ticks per second and sends the full state to the agent after every tick:

| Field | Content |
|---|---|
| `player_x`, `player_y` | position of the player |
| `width`, `height` | size of the board (11 × 11) |
| `aliens` | the active aliens: `index`, `x`, `y`, `is_diving` |
| `lasers` | the lasers on the board: `x`, `y`, `speed`, `active` |
| `valid_actions` | the actions allowed now (`shoot` only when the laser is ready) |
| `score`, `lives`, `wave`, `high_score`, `game_over` | game status |

The state is complete (nothing is hidden) and compact, but it has no velocities: the agent has to estimate them from consecutive states. The agent answers each state with one action: `move WEST`, `move EAST`, `shoot`, or nothing.

### 2.3 Goal
Score as many points as possible, which means clearing waves quickly, without losing lives. We measure it with the score, the waves cleared and the lives lost per game ([Methodology §4.3](#43-metrics)), over many seeds, against a random and a scripted baseline.

### 2.4 Why this topic
- **A real control problem.** Decisions are taken 30 times per second against moving targets, and the agent must trade attacking (score) against dodging (lives).
- **A good fit for blind optimisation (Class 02).** The score of a policy is only known by playing; it is noisy across seeds and jumps when a life is lost, so it has no useful gradient.
- **A fair and reproducible evaluation.** The game is deterministic for a given seed and cheap to simulate, so every agent can be trained and tested on thousands of games, on the same seeds, on a laptop.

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
All numbers come from the CSV files in [`results/`](results/) and are recomputed by scripts: `python -m sim.analyse` writes the tables to [`results/summary.md`](results/summary.md) and `python -m sim.plots` draws the figures. The pipeline of the agent is in [Figure 1](#1-overview).

### 5.1 Learning curve

![Learning curve of the evolution strategy](results/figures/fig2_learning_curve.png)

*__Figure 2.__ Training of the evolution strategy (`results/es_history.csv`). (a) Fitness (mean score on the 30 train seeds, 3-minute games) of the best individual (solid) and the population mean (dashed), for the 3 independent runs; dotted line: the `scripted` baseline on the same seeds. (b) The five parameters of the best individual per generation; the y axis is the search interval and the dotted line the `scripted` value.*

- **The three runs reach the same fitness.** The best individual ends at 4710, 4695 and 4696 (run 0, 1, 2), eight times the `scripted` baseline (571) on the same seeds. The spread between runs (15 points) is far smaller than the spread between seeds of one agent (≈ 120 points, §5.2), so the result does not depend on the ES seed.
- **Most of the gain is found early.** The best of the initial population (19 random points plus `scripted`) is already above 4300 in every run: the rules are good, only the `scripted` thresholds are bad. By generation 10 the best is at 4647–4673 and the population mean at 3900–4100; the last 20 generations add less than 2% to the best and mostly pull the population towards it.
- **The runs agree on what matters.** `danger_y` falls from 4.0 (`scripted`) to 1.2–1.3 in all three runs: dodge only at the last moment and keep shooting the rest of the time. `lead` settles at 0.3–0.4 (aim ahead, but less than the full linear prediction) and `dive_priority` goes to the top of its interval (always shoot the diver first). `danger_dx` and `align` differ between runs (1.6–2.7 and 0.68–0.76) with the same fitness, so the score is flat in those directions.
- The agent uses run 0, the best by **train** fitness; the test seeds were never looked at to choose it.

### 5.2 Comparison with the baselines
Test seeds 100–129, 3-minute games, the same 30 games for every agent (`results/eval.csv`):

| Metric | `random` | `scripted` | `es` |
|---|---|---|---|
| score | 213 ± 102 (205, [0, 380]) | 532 ± 185 (540, [200, 950]) | **4691 ± 117** (4680, [4430, 4900]) |
| waves cleared | 1.47 ± 0.57 (1.5, [0, 2]) | 2.93 ± 0.98 (3, [1, 5]) | **19.23 ± 0.50** (19, [18, 20]) |
| lives lost | 3 ± 0 (3, [3, 3]) | 3 ± 0 (3, [3, 3]) | **0.10 ± 0.40** (0, [0, 2]) |
| kills | 21.0 ± 6.0 (20.5, [7, 33]) | 41.6 ± 14.3 (39, [18, 76]) | **284 ± 6.0** (285, [272, 296]) |
| accuracy | 0.479 ± 0.084 (0.470, [0.314, 0.667]) | 0.681 ± 0.063 (0.673, [0.581, 0.800]) | **0.850 ± 0.017** (0.853, [0.814, 0.884]) |
| time survived [s] | 27.8 ± 7.3 (26.8, [9.8, 43.7]) | 33.2 ± 10.6 (31.7, [17.1, 64.0]) | **180 ± 0** (180, [180, 180]) |

Each cell is mean ± standard deviation (median, [min, max]) over the 30 test seeds. `max_score` is in [`results/summary.md`](results/summary.md).

![Comparison with the baselines](results/figures/fig3_baselines.png)

*__Figure 3.__ The three agents on the 30 test seeds (3-minute games). Boxes: quartiles; whiskers: 1.5 IQR; dots: one game each; numbers on top: mean ± std. The score axis is logarithmic.*

- **`es` is better than both baselines on every seed.** Its score is 8.8 times that of `scripted` and its worst game (4430) is 4.7 times the best `scripted` game (950). The comparison is paired (same seeds): `es` > `scripted` on 30/30 seeds and `scripted` > `random` on 29/30.
- **The gain comes from survival.** Both baselines lose all 3 lives in every game, `random` after 28 s and `scripted` after 33 s on average. `es` plays the full 3 minutes in all 30 games and loses 3 lives in total (seed 119: 1, seed 124: 2). With the same rules as `scripted`, the learned thresholds turn a game of half a minute into one without deaths.
- **It also shoots better.** Accuracy goes from 0.681 to 0.850 thanks to aim-ahead (`lead`) and the wider `align`. With 284 kills in 3 minutes, it clears a wave every 9.4 s.
- **The spread of `es` is small** (std 117, 2.5% of the mean): the seed changes the dive sequence, but not the outcome. The two outliers in lives lost (seeds 119 and 124) are analysed in §5.4.

### 5.3 Game behaviour in long games
The game has no time limit, so 3 minutes may hide what happens later. The same 30 test seeds were played for 30 minutes (`results/eval_long.csv`). `random` and `scripted` give exactly the same results as in §5.2, since all their games end before 65 s. For `es`:

| Metric | Mean ± std | Median | Range |
|---|---|---|---|
| score | 42277 ± 8713 | 46575 | [12780, 47570] |
| waves cleared | 172 ± 35 | 190 | [53, 194] |
| lives lost | 1.87 ± 1.01 | 2 | [0, 3] |
| accuracy | 0.857 ± 0.006 | 0.856 | [0.846, 0.872] |
| time survived [min] | 27.1 ± 5.6 | 30 | [8.2, 30] |

![Game behaviour over 30 minutes](results/figures/fig4_game_behaviour.png)

*__Figure 4.__ The 30-minute games on the test seeds. (a) For each seed, when `es` loses a life (circle) and its last life (cross); green lines survived the 30 minutes. (b) Score of `es` over time, one line per seed; crosses: game over. (c) Fraction of games still running over time for the three agents (log time axis). Dotted lines: the 3-minute cap of training and of §5.2.*

- **The agent does not slow down.** Its score grows at a constant 1560 points per minute (6.4 waves per minute) for the whole 30 minutes (b). The difficulty reaches its maximum (dive speed 14 cells/s, one dive per second, 3 divers) within the first minute, so after that the game does not change.
- **Lives are lost at a low, constant rate.** 21 of the 30 games survive the 30 minutes; 9 end earlier, the first after 8 minutes (a, c). After 4 minutes the rate is 0.06–0.07 deaths per seed-minute, about one life every 14–16 minutes of play.
- **The early deaths around 3–4 minutes are chance.** In (a) six lives are lost between 3 and 4 minutes (0.20 per seed-minute, three times the later rate). All seeds play almost in step (they reach wave ≈ 22 at the same time), so similar situations happen at the same time; the train seeds show no such peak (0.10 at 3–4 min against 0.09 at 4–10 min), and the fraction of dives that cause the failure of §5.4 is the same in every interval (2.1–2.9%).
- The baselines (c) lose all their lives within the first minute: there is no long-game behaviour to compare.

### 5.4 Failure analysis
`es` lost 56 lives in the 30-minute test games ([`results/deaths_es.csv`](results/deaths_es.csv)). For each one we looked at the states before the death. All 56 happened with **a single diver** on the screen, so the agent is never overwhelmed by several divers: it fails on one diver it should dodge.

![Failure analysis](results/figures/fig5_failures.png)

*__Figure 5.__ (a) Height of the fatal diver in the last four states before each of the 56 lives lost by `es` (30-minute test games). The green band is where the agent dodges (y < `danger_y` = 1.228); the dashed line is where the diver touches the player (y ≈ 0.78). (b) Diagnostic on the train seeds 0–29 (10-minute games): lives lost when only `danger_y` is changed, split by cause.*

- **Band skip (52 of 56).** The agent dodges a diver only when it is below `danger_y` = 1.228; a collision happens below y ≈ 0.78. The dodge band is 0.45 cells high, but at full speed a diver falls 0.467 cells between two states. When the last state before the band shows the diver at y ≈ 1.23–1.26, the next one already shows it below 0.78: the agent never sees it in the band, stays under it waiting for the laser, and dies (a, green lines). 2.7% of all dives skip the band; most of them are shot down or do not fall on the player.
- **Wall (4 of 56).** The player is at x = 0 or x = 10 and the diver is on the inner side. The rule steps away from the diver, the wall blocks that step, and the code then steps the other way, into the diver (a, black lines).
- **The 3 lives lost in the 3-minute games** (seeds 119 and 124) are all band skips.
- **Why the ES chose it.** A small `danger_y` lets the agent keep shooting instead of dodging, which is worth points in every game. The band skip costs a life about once every 15 minutes, so in a 3-minute fitness it is almost invisible. The ES did what it was asked: it maximised the 3-minute score.
- **The diagnosis is confirmed (b).** Changing only `danger_y` on the train seeds (never the test seeds; this was not used to choose the agent):

| `danger_y` | Lives lost | Band skip | Wall | Games over |
|---|---|---|---|---|
| 1.228 (learned) | 22 | 18 | 4 | 2 |
| 1.3 | 2 | 0 | 2 | 0 |
| 1.4 | 4 | 0 | 4 | 0 |
| 1.6 | 5 | 0 | 5 | 0 |

  As soon as the band is taller than one step (`danger_y` ≥ 1.25), band skips disappear and only the wall cases remain. Run 2 of the ES (`danger_y` = 1.34) already had a band wider than one step. We did not change the agent: the reported results are those of the agent chosen by the protocol of [§4](#4-methodology).

### 5.5 Limits
- **The fitness only sees 3 minutes.** It rewards the score and ignores rare deaths (§5.4). The 30-minute evaluation shows the cost, but it was not part of training.
- **Results are measured in the simulator.** The simulator uses a fixed `dt` = 1/30 s. On the real server `dt` follows the event loop, and the agent depends on the step of a diver between two states, so a slower machine or a different `--fps` changes the game ([§6.3](#63-collisions-depend-on---fps-tunnelling)). The agent runs on the real server with the same code, but the numbers are from the simulator.
- **30 test seeds.** Enough for the large differences between agents (30/30 paired wins), but the death rate in long games (56 lives in total) is known only roughly.
- **A simple policy.** Two rules and five parameters, one previous state, no use of `lasers`. It works because the game has mostly one diver at a time near the player; it would not plan around several threats.
- **The game has bugs that affect the agent.** The squad jumps after each kill during the first ~25 s ([§6.2](#62-the-squad-jumps-when-the-difficulty-changes-bug)), which breaks the velocity estimate used for aim-ahead.

### 5.6 Future work
- **Train for what we measure.** Longer games in the fitness, or a penalty per life lost, so that rare deaths have a cost.
- **Constrain the search with the physics.** A lower bound on `danger_y` of collision height + one step of a diver (≈ 1.25), so the dodge band cannot be skipped. On the train seeds, `danger_y` = 1.3 alone takes the lives lost in 10-minute games from 22 to 2.
- **Fix the wall rule.** At a wall, stand still when the free side is blocked instead of stepping into the diver.
- **Learn more of the policy.** With the cheap simulator, a small neural policy trained by the same ES, or reinforcement learning (Class 13), could learn when to dodge instead of using a threshold.

### 5.7 Conclusions
- **Learning the thresholds of simple rules is enough to play this game well.** The same two rules go from 532 ± 185 points (`scripted`) to 4691 ± 117 points (`es`) in 3-minute test games, and from 3 lives lost to 0.10 ± 0.40.
- **The result is robust.** It holds on all 30 unseen test seeds, the three ES runs converge to the same fitness and to the same key parameters, and the spread between seeds is 2.5% of the mean.
- **It lasts.** In 30-minute games the agent scores 42277 ± 8713 points at a constant rate, and 21 of 30 games survive the full time.
- **Its main failure is understood.** 52 of the 56 lives lost in long games come from one parameter: a dodge band thinner than one step of a diver, chosen because the 3-minute fitness could not see it. The fix is known and cheap; the lesson is that the agent optimises exactly the objective it is given.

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
