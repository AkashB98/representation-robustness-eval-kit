"""Renderers, parsers, surface-noise variants and the equivalence checker.

Three representations of the SAME canonical task:
  text  -- natural-language directions (template sentences)
  json  -- structured JSON
  ascii -- ASCII grid ('S' start, 'G' goal, '#' obstacle, '.' empty,
           '1'/'2' waypoints in required order, so order round-trips)

Each format also has a surface-noise variant that must NOT change the
parsed spec:
  text  -- synonym-free rewording from a second template
  json  -- key reordering
  ascii -- cells padded with spaces ("S . # ..." instead of "S.#...")

The equivalence checker is the headline deliverable: a rendering is
equivalent to a canonical spec iff parsing it returns that exact spec.
"""
import json
import re

from generator import canonical

REPRESENTATIONS = ["text", "json", "ascii"]

# ---------------------------------------------------------------- text

def _coords(pairs):
    return "; ".join(f"row {r}, column {c}" for r, c in pairs)


def render_text(spec, variant="base"):
    s = canonical(spec)
    wp = _coords(s["waypoints"]) if s["waypoints"] else "none"
    ob = _coords(s["obstacles"]) if s["obstacles"] else "none"
    if variant == "base":
        lines = [
            f"Navigation task {s['task_id']}.",
            f"Grid: {s['height']} rows x {s['width']} columns.",
            f"Start at row {s['start'][0]}, column {s['start'][1]}.",
            f"Goal at row {s['goal'][0]}, column {s['goal'][1]}.",
            f"Waypoints in order: {wp}.",
            f"Obstacles at: {ob}.",
        ]
    elif variant == "noise":
        lines = [
            f"Task {s['task_id']} -- navigation.",
            f"The grid has {s['height']} rows and {s['width']} columns in total.",
            f"Start position is row {s['start'][0]}, column {s['start'][1]} (begin here).",
            f"Goal position is row {s['goal'][0]}, column {s['goal'][1]} (finish here).",
            f"Waypoints to visit, in order: {wp}.",
            f"Blocked cells (obstacles): {ob}.",
        ]
    else:
        raise ValueError(f"unknown variant {variant}")
    return "\n".join(lines) + "\n"


def _section_coord(text, labels):
    for label in labels:
        m = re.search(re.escape(label) + r"[^0-9\n]*?row (\d+), column (\d+)",
                      text)
        if m:
            return [int(m.group(1)), int(m.group(2))]
    raise ValueError(f"no coordinate after any of {labels}")


def _section_coords(text, labels):
    for label in labels:
        idx = text.find(label)
        if idx < 0:
            continue
        seg = text[idx:].split("\n", 1)[0]
        if "none" in seg.split(":", 1)[-1] and "row" not in seg:
            return []
        return [[int(r), int(c)] for r, c in
                re.findall(r"row (\d+), column (\d+)", seg)]
    raise ValueError(f"no section for any of {labels}")


def parse_text(text):
    m = re.search(r"[Tt]ask (nav-\d+)", text)
    task_id = m.group(1)
    m = re.search(r"(\d+) rows x (\d+) columns", text) or \
        re.search(r"has (\d+) rows and (\d+) columns", text)
    height, width = int(m.group(1)), int(m.group(2))
    return canonical({
        "task_id": task_id, "width": width, "height": height,
        "start": _section_coord(text, ["Start at", "Start position is"]),
        "goal": _section_coord(text, ["Goal at", "Goal position is"]),
        "waypoints": _section_coords(
            text, ["Waypoints in order:", "Waypoints to visit, in order:"]),
        "obstacles": _section_coords(
            text, ["Obstacles at:", "Blocked cells (obstacles):"]),
    })


# ---------------------------------------------------------------- json

def render_json(spec, variant="base"):
    s = canonical(spec)
    if variant == "base":
        return json.dumps(s, indent=2, sort_keys=True) + "\n"
    if variant == "noise":
        # same content, keys in a different (fixed, non-sorted) order
        reordered = {k: s[k] for k in
                     ("height", "waypoints", "task_id", "goal",
                      "obstacles", "width", "start")}
        return json.dumps(reordered, indent=2) + "\n"
    raise ValueError(f"unknown variant {variant}")


def parse_json(text):
    return canonical(json.loads(text))


# ---------------------------------------------------------------- ascii

_CELL_FOR_WP = {1: "1", 2: "2"}


def render_ascii(spec, variant="base"):
    s = canonical(spec)
    grid = [["."] * s["width"] for _ in range(s["height"])]
    for r, c in s["obstacles"]:
        grid[r][c] = "#"
    for i, (r, c) in enumerate(s["waypoints"], start=1):
        grid[r][c] = _CELL_FOR_WP[i]
    grid[s["start"][0]][s["start"][1]] = "S"
    grid[s["goal"][0]][s["goal"][1]] = "G"
    rows = ["".join(row) for row in grid]
    if variant == "noise":
        rows = [" ".join(row) for row in rows]
    elif variant != "base":
        raise ValueError(f"unknown variant {variant}")
    header = f"task {s['task_id']} {s['height']}x{s['width']}"
    return header + "\n" + "\n".join(rows) + "\n"


def _ascii_rows(text):
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    header, rows = lines[0], lines[1:]
    m = re.match(r"task (nav-\d+) (\d+)x(\d+)", header)
    return m.group(1), int(m.group(2)), int(m.group(3)), rows


def parse_ascii(text):
    task_id, height, width, rows = _ascii_rows(text)
    assert len(rows) == height, "row count mismatch"
    start = goal = None
    obstacles, wp = [], {}
    for r, row in enumerate(rows):
        cells = row.split(" ") if " " in row else list(row)
        assert len(cells) == width, "column count mismatch"
        for c, ch in enumerate(cells):
            if ch == "S":
                start = [r, c]
            elif ch == "G":
                goal = [r, c]
            elif ch == "#":
                obstacles.append([r, c])
            elif ch in ("1", "2"):
                wp[int(ch)] = [r, c]
            elif ch != ".":
                raise ValueError(f"unknown cell {ch!r}")
    waypoints = [wp[k] for k in sorted(wp)]
    return canonical({"task_id": task_id, "width": width, "height": height,
                      "start": start, "goal": goal,
                      "obstacles": obstacles, "waypoints": waypoints})


# ---------------------------------------------------------------- dispatch

RENDER = {"text": render_text, "json": render_json, "ascii": render_ascii}
PARSE = {"text": parse_text, "json": parse_json, "ascii": parse_ascii}
VARIANTS = ["base", "noise"]


def render(spec, representation, variant="base"):
    return RENDER[representation](spec, variant)


def parse(representation, rendering):
    return PARSE[representation](rendering)


def is_equivalent(spec, representation, rendering):
    """True iff the rendering parses back to exactly the canonical spec."""
    try:
        return parse(representation, rendering) == canonical(spec)
    except Exception:
        return False


def check_all_representations(spec):
    """Round-trip every representation x variant for one task."""
    out = {}
    for rep in REPRESENTATIONS:
        for variant in VARIANTS:
            out[f"{rep}:{variant}"] = is_equivalent(
                spec, rep, render(spec, rep, variant))
    return out


def corrupted_spec(spec, kind):
    """A spec that differs from `spec` in exactly one planted way."""
    s = canonical(spec)
    if kind == "move_obstacle":
        if not s["obstacles"]:
            return corrupted_spec(spec, "swap_goal")
        taken = {tuple(s["start"]), tuple(s["goal"])} \
            | {tuple(o) for o in s["obstacles"]} \
            | {tuple(w) for w in s["waypoints"]}
        moved = None
        for r in range(s["height"]):
            for c in range(s["width"]):
                if (r, c) not in taken:
                    moved = [r, c]
                    break
            if moved:
                break
        s["obstacles"] = sorted(s["obstacles"][1:] + [moved])
    elif kind == "swap_goal":
        s["start"], s["goal"] = s["goal"], s["start"]
    elif kind == "drop_waypoint":
        if not s["waypoints"]:
            return corrupted_spec(spec, "swap_goal")
        s["waypoints"] = s["waypoints"][1:]
    else:
        raise ValueError(kind)
    return s


CORRUPTION_KINDS = ["move_obstacle", "swap_goal", "drop_waypoint"]
