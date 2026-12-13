"""Figure 1: the agent and its training, drawn as an SVG and rendered to PNG with Inkscape.

    python -m sim.diagram            # -> results/figures/fig1_pipeline.svg and .png

The learned values come from results/es_best.json; the board is drawn to the scale of the game (11 x 11), so the
danger zone has the real size given by danger_y and danger_dx.
"""

import argparse
import shutil
import subprocess
from pathlib import Path

from sim.policies import es_policy

W, H = 1600, 900
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, MUTED, LINE, PANEL = "#1c2330", "#4a5466", "#8a93a3", "#d5dbe4", "#f4f6f9"
FONT = "Inter, 'DejaVu Sans', sans-serif"
MONO = "'DejaVu Sans Mono', monospace"
COLLISION_Y = 0.78  # a diver touches the player when the distance is below 0.8 (player at y = 0)


class Svg:
    def __init__(self) -> None:
        self.parts: list[str] = []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def rect(self, x, y, w, h, r=0, fill="none", stroke="none", sw=1, extra=""):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}" {extra}/>')

    def text(self, x, y, s, size=17, fill=INK, weight=400, anchor="start", family=FONT, extra=""):
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')

    def line(self, x1, y1, x2, y2, stroke=INK2, sw=1.5, extra=""):
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
                 f'stroke-width="{sw}" {extra}/>')

    def path(self, d, stroke=INK2, sw=2, fill="none", head=None, extra=""):
        end = f'marker-end="url(#{head})"' if head else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" '
                 f'stroke-linejoin="round" {end} {extra}/>')

    def chip(self, x, y, s, color=ORANGE):
        w = 11 + 9.6 * len(s)
        self.rect(x, y, w, 28, 14, fill=color, stroke=color, sw=1.2, extra='fill-opacity="0.1"')
        self.text(x + w / 2, y + 19.5, s, 15, color, 600, "middle", MONO)
        return w

    def render(self) -> str:
        defs = "".join(
            f'<marker id="{name}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="{size}" markerHeight="{size}" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
            for name, color, size in (("h", INK2, 6), ("hb", INK2, 4.5), ("ho", ORANGE, 5.5))
        )
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                f'<defs>{defs}</defs><rect width="{W}" height="{H}" fill="white"/>' + "".join(self.parts) + "</svg>")


# --------------------------------------------------------------------------- glyphs
def alien(s: Svg, cx, cy, color=INK2, opacity=1.0, size=1.0):
    k = 11 * size
    s.add(f'<g transform="translate({cx:.1f},{cy:.1f}) scale({k / 11:.3f})" opacity="{opacity}">'
          f'<path d="M-11,-3 Q-11,-10 0,-10 Q11,-10 11,-3 L11,4 L7,4 L7,8 L4,8 L4,4 L-4,4 L-4,8 L-7,8 L-7,4 '
          f'L-11,4 Z" fill="{color}"/>'
          f'<circle cx="-4.5" cy="-3" r="2.2" fill="white"/><circle cx="4.5" cy="-3" r="2.2" fill="white"/></g>')


def ship(s: Svg, cx, cy):
    s.add(f'<path d="M{cx - 16},{cy + 9} L{cx - 16},{cy + 2} L{cx - 4},{cy - 2} L{cx},{cy - 12} L{cx + 4},{cy - 2} '
          f'L{cx + 16},{cy + 2} L{cx + 16},{cy + 9} Z" fill="{BLUE}"/>')


# --------------------------------------------------------------------------- panels
def see_panel(s: Svg, p: dict) -> None:
    s.rect(40, 90, 620, 500, 18, fill=PANEL)
    s.text(64, 130, "1", 22, BLUE, 700)
    s.text(88, 130, "See", 22, INK, 700)
    s.text(140, 130, "the state, read as features", 17, MUTED)

    cell, x0, y0 = 34, 64, 548  # board: x, y in [-0.5, 10.5]; (x0, y0) = screen point of (-0.5, -0.5)

    def px(x):
        return x0 + (x + 0.5) * cell

    def py(y):
        return y0 - (y + 0.5) * cell

    s.rect(x0, y0 - 11 * cell, 11 * cell, 11 * cell, 8, fill="white", stroke=LINE, sw=1.2)
    for i in range(1, 11):
        s.line(x0 + i * cell, y0 - 11 * cell, x0 + i * cell, y0, "#eef1f5", 1)
        s.line(x0, y0 - i * cell, x0 + 11 * cell, y0 - i * cell, "#eef1f5", 1)

    player = 4.0
    # danger zone, to scale
    zx0, zx1 = max(-0.5, player - p["danger_dx"]), min(10.5, player + p["danger_dx"])
    s.rect(px(zx0), py(p["danger_y"]), (zx1 - zx0) * cell, (p["danger_y"] + 0.5) * cell, 0,
           fill=ORANGE, extra='fill-opacity="0.18"')
    s.line(px(zx0), py(p["danger_y"]), px(zx1), py(p["danger_y"]), ORANGE, 2, 'stroke-dasharray="6 4"')

    # squad (wave 1: two rows of five); index 7 is diving
    for row in (8.0, 9.0):
        for col in (2.0, 3.5, 5.0, 6.5, 8.0):
            if (row, col) != (8.0, 6.5):
                alien(s, px(col), py(row), MUTED)

    # the diver: previous state (ghost), now, velocity, and where to aim
    prev, now = (6.9, 5.2), (7.5, 4.5)
    alien(s, px(prev[0]), py(prev[1]), INK2, 0.25)
    alien(s, px(now[0]), py(now[1]), INK)
    vx, vy = (now[0] - prev[0]), (now[1] - prev[1])
    s.path(f"M{px(now[0]) + 6},{py(now[1]) + 14} l{vx * cell:.1f},{-vy * cell:.1f}", INK2, 2,
           head="hb")
    aim = now[0] + 1.4
    s.line(px(aim), py(now[1]) + 14, px(aim), py(0.6), BLUE, 1.8, 'stroke-dasharray="2 5" stroke-linecap="round"')
    s.add(f'<circle cx="{px(aim):.1f}" cy="{py(now[1]):.1f}" r="11" fill="none" stroke="{BLUE}" stroke-width="2"/>')
    s.line(px(aim) - 16, py(now[1]), px(aim) + 16, py(now[1]), BLUE, 2)
    s.line(px(aim), py(now[1]) - 16, px(aim), py(now[1]) + 16, BLUE, 2)

    ship(s, px(player), py(0))
    s.rect(px(player) - 1.5, py(2.3) - 10, 3, 18, 1.5, fill=BLUE)  # a laser on its way up

    # labels (right of the board)
    lx = x0 + 11 * cell + 18

    def label(y_screen, target, title, sub, color=INK):
        s.path(f"M{target[0]:.1f},{target[1]:.1f} L{lx - 6},{y_screen - 6:.1f}", LINE, 1.3)
        s.text(lx, y_screen, title, 16, color, 600)
        if sub:
            s.text(lx, y_screen + 21, sub, 15, MUTED)

    label(py(8.5) + 5, (px(8.0) + 16, py(8.5)), "squad", "sways at the top")
    label(py(6.4), (px(now[0]) + 10, py(now[1]) - 12), "diving alien", "x-speed from the last state")
    label(py(3.2) + 10, (px(aim) + 13, py(now[1]) + 9), "aim point", "ahead by lead × its motion", BLUE)
    label(py(1.0) - 2, (px(zx1), py(p["danger_y"]) + 8), "danger zone", "danger_y · ±danger_dx", ORANGE)
    label(py(0) + 30, (px(player) + 20, py(0) + 2), "player", "")


def decide_panel(s: Svg) -> None:
    x, w = 720, 500
    s.rect(x, 90, w, 500, 18, fill=PANEL)
    s.text(x + 24, 130, "2", 22, BLUE, 700)
    s.text(x + 48, 130, "Decide", 22, INK, 700)
    s.text(x + 136, 130, "two rules, in order", 17, MUTED)

    def rule(y, h, n, title, lines, chips):
        s.rect(x + 24, y, w - 48, h, 14, fill="white", stroke=LINE, sw=1.2)
        s.add(f'<circle cx="{x + 64}" cy="{y + 40}" r="18" fill="{BLUE}"/>')
        s.text(x + 64, y + 47, n, 19, "white", 700, "middle")
        s.text(x + 96, y + 48, title, 24, INK, 700)
        for i, ln in enumerate(lines):
            s.text(x + 96, y + 84 + 26 * i, ln, 17, INK2)
        cx = x + 96
        for c in chips:
            cx += s.chip(cx, y + h - 46, c) + 10

    rule(160, 176, "1", "Dodge", ["a diver is in the danger zone:", "step away from it"], ["danger_y", "danger_dx"])
    s.text(x + w / 2, 364, "otherwise", 15, MUTED, 400, "middle", extra='font-style="italic"')
    rule(384, 176, "2", "Attack", ["move under the aim point,", "divers first; shoot when aligned"],
         ["lead", "dive_priority", "align"])


def act_panel(s: Svg) -> None:
    x, w = 1280, 280
    s.rect(x, 90, w, 500, 18, fill=PANEL)
    s.text(x + 24, 130, "3", 22, BLUE, 700)
    s.text(x + 48, 130, "Act", 22, INK, 700)
    s.text(x + 96, 130, "one action", 17, MUTED)

    def key(kx, ky, kw, glyph, glyph_size=24):
        s.rect(kx, ky + 4, kw, 62, 12, fill="#c9d1dc")
        s.rect(kx, ky, kw, 62, 12, fill="white", stroke="#c9d1dc", sw=1.2)
        s.text(kx + kw / 2, ky + 40, glyph, glyph_size, INK, 700, "middle")

    cx = x + w / 2
    key(cx - 82, 186, 74, "◀")
    key(cx + 8, 186, 74, "▶")
    s.text(cx, 284, "move WEST / EAST", 16, INK2, 400, "middle")
    key(cx - 82, 330, 164, "shoot", 19)
    s.text(cx, 428, "fire the laser", 16, INK2, 400, "middle")
    s.text(cx, 506, "or do nothing", 16, MUTED, 400, "middle", extra='font-style="italic"')
    s.text(cx, 530, "(laser cooling down)", 15, MUTED, 400, "middle", extra='font-style="italic"')


def training_band(s: Svg, p: dict) -> None:
    s.rect(40, 646, 1520, 234, 18, fill="#fafafa", stroke="#eceef2", sw=1)
    s.text(64, 684, "TRAINING", 15, MUTED, 700, extra='letter-spacing="2"')
    s.text(158, 684, "offline, done once (sim/train_es.py)", 15, MUTED)

    def pill(x, w, title, sub):
        s.rect(x, 712, w, 84, 14, fill="white", stroke=LINE, sw=1.2)
        s.text(x + w / 2, 746, title, 19, INK, 700, "middle")
        s.text(x + w / 2, 773, sub, 15, MUTED, 400, "middle")

    pill(64, 270, "Evolution strategy", "(μ+λ), 30 generations")
    pill(418, 300, "Headless simulator", "30 train seeds · 3-min games")
    pill(802, 220, "Fitness", "mean score")
    for x1, x2, lab in ((334, 418, "candidate"), (718, 802, "scores")):
        s.path(f"M{x1 + 4},754 L{x2 - 6},754", INK2, 2, head="h")
        s.text((x1 + x2) / 2, 744, lab, 14, MUTED, 400, "middle", extra='font-style="italic"')
    s.path("M912,796 L912,836 L199,836 L199,802", INK2, 2, head="h")
    s.text(556, 860, "keep the best, mutate, repeat", 14, MUTED, 400, "middle", extra='font-style="italic"')

    # learned parameters
    x, w = 1112, 424
    s.path(f"M1022,754 L{x - 6},754", INK2, 2, head="h")
    s.text(1067, 744, "best run", 14, MUTED, 400, "middle", extra='font-style="italic"')
    s.rect(x, 700, w, 160, 14, fill=ORANGE, stroke=ORANGE, sw=1.6, extra='fill-opacity="0.07"')
    s.text(x + 22, 734, "5 learned parameters", 19, ORANGE, 700)
    names = ["danger_y", "danger_dx", "align", "lead", "dive_priority"]
    for i, n in enumerate(names):
        col, row = divmod(i, 3)
        tx, ty = x + 22 + col * 206, 770 + row * 28
        s.text(tx, ty, n, 15, INK2, 400, family=MONO)
        s.text(tx + 176, ty, f"{p[n]:.2f}", 15, INK, 700, "end", MONO)

    # they feed the rules
    s.path(f"M{x + w / 2},700 L{x + w / 2},618 L970,618 L970,596", ORANGE, 2.2, head="ho",
           extra='stroke-dasharray="7 6"')
    s.text(x + w / 2 + 12, 640, "used by the rules", 15, ORANGE, 600)


def build(p: dict) -> str:
    s = Svg()
    # loop back: the server answers with the next state
    s.path("M1420,90 L1420,66 Q1420,52 1406,52 L364,52 Q350,52 350,66 L350,86", INK2, 2, head="h")
    s.rect(760, 40, 420, 24, 0, fill="white")
    s.text(970, 58, "the game server applies it · next state 1/30 s later", 15, MUTED, 400, "middle",
           extra='font-style="italic"')
    see_panel(s, p)
    decide_panel(s)
    act_panel(s)
    for x1, x2 in ((660, 720), (1220, 1280)):
        s.path(f"M{x1 + 8},340 L{x2 - 8},340", INK2, 3, head="h")
    training_band(s, p)
    return s.render()


def write_pipeline(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    svg, png = out_dir / "fig1_pipeline.svg", out_dir / "fig1_pipeline.png"
    svg.write_text(build(es_policy().p))
    inkscape = shutil.which("inkscape")
    if inkscape is None:
        print("inkscape not found: only the SVG was written")
        return svg
    subprocess.run([inkscape, str(svg), "--export-type=png", f"--export-filename={png}", "--export-dpi=144"],
                   check=True, capture_output=True)
    return png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/figures")
    print(write_pipeline(Path(ap.parse_args().out)))


if __name__ == "__main__":
    main()
