# Issues in the template (python -m sim.issues)

## 1. Unlimited moves per tick (exploit)
- Five `move EAST` messages before one tick: player_x 5 -> 10 (5 cells in one tick; a diver at 14 cells/s falls 0.47 cells per tick).
- es on train seeds 0-29, 10-min games, without / with teleport dodge (jump to the column farthest from divers below y = 3):
  - lives lost: 22 -> 0 (per game 0.73 ± 0.87 -> 0.00 ± 0.00); games with a death: 16 -> 0 of 30
  - score: 15341 ± 1518 -> 14249 ± 172

## 2. The squad jumps when the difficulty changes (bug)
- Fastest legal step of a formation alien: 0.211 cells per tick.
- One tick with and without +10 points (seed 0, wave 1, no dives):

| time [s] | step, score unchanged | step, +10 points |
|---|---|---|
| 5 | 0.102 | 0.298 |
| 20 | 0.081 | 0.707 |
| 60 | 0.110 | 2.220 |
| 300 | 0.059 | 2.883 |

- In real 3-min games (seeds 0-2): largest formation step and ticks with a step above the bound:

| agent | seed | largest step | at [s] | ticks above bound |
|---|---|---|---|---|
| scripted | 0 | 1.13 | 26.2 | 153 |
| scripted | 1 | 1.54 | 17.6 | 161 |
| scripted | 2 | 1.19 | 25.5 | 92 |
| es | 0 | 0.89 | 19.5 | 120 |
| es | 1 | 0.96 | 19.9 | 110 |
| es | 2 | 0.82 | 17.1 | 109 |

## 3. Collisions depend on --fps (tunnelling)
- One diver at 14 cells/s straight above the player, 41 start heights in [4, 6]; collision radius 0.8.

| fps | diver step | diver passes through the player | laser passes through the diver |
|---|---|---|---|
| 30 | 0.47 | 0/41 | 0/41 |
| 15 | 0.93 | 0/41 | 0/41 |
| 10 | 1.40 | 0/41 | 12/41 |
| 5 | 2.80 | 17/41 | 13/41 |

## 4. A diver that reaches the bottom jumps back to the squad and costs nothing at a checkpoint
- Seed 0, alien 0 dives at x = 9, away from the player: last position (9.00, -0.30), next tick (2.60, 8.22) -> 10.7 cells in one tick.
- Score after the miss: 0 (checkpoint 0): the -10 is cut at the checkpoint, the alien is not destroyed and can dive again.

## 5. high_score survives reset_game
- Seed 0, es for 60 s: high_score 1470. After reset_game(): score 0, wave 1, high_score 1470.

## 6. A second agent is never promoted to player
- agents 1 and 2 connected: player_id=1, state=RUNNING
- agent 1 left (agent 2 still connected): player_id=None, state=LOBBY
- agent 2 sends move EAST: player_x=5 (ignored)
