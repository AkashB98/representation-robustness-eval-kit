"""Solvers -- CALIBRATION SELF-TESTS of the harness, not model scores.

- fair_solve: works from the parsed canonical spec (format-blind). It is
  the must-not-flag control: whatever representation it was handed, it
  parses first, so its success must be identical across representations.
- fragile_solve: reads ONLY the raw ASCII rendering, with a planted
  weakness -- it treats every character (including the spaces in a
  padded grid) as a cell. Compact ASCII works; padded ASCII shifts every
  coordinate, and non-ASCII representations are unreadable to it.
- recorded solver: scores offline recorded answers (JSONL) against the
  canonical specs. This is the interface a real model's answers plug
  into; no network, no API calls, ever.
"""
import json
from collections import deque

from generator import canonical


def _bfs_segment(width, height, blocked, src, dst):
    if src == dst:
        return [src]
    prev = {src: None}
    dq = deque([src])
    while dq:
        cur = dq.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nxt = (cur[0] + dr, cur[1] + dc)
            if not (0 <= nxt[0] < height and 0 <= nxt[1] < width):
                continue
            if nxt in blocked or nxt in prev:
                continue
            prev[nxt] = cur
            if nxt == dst:
                path = [dst]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                return list(reversed(path))
            dq.append(nxt)
    return None


def solve_spec(spec):
    """Shortest valid path for a canonical spec, or None."""
    s = canonical(spec)
    blocked = {tuple(o) for o in s["obstacles"]}
    points = [tuple(s["start"])] + [tuple(w) for w in s["waypoints"]] \
        + [tuple(s["goal"])]
    full = []
    for a, b in zip(points, points[1:]):
        seg = _bfs_segment(s["width"], s["height"], blocked, a, b)
        if seg is None:
            return None
        full.extend(seg[1:] if full else seg)
    return [list(p) for p in full]


def validate_path(spec, path):
    """True iff path is a legal walk: starts at start, ends at goal,
    steps are unit moves, never leaves the grid or crosses an obstacle,
    and visits the waypoints in order."""
    if not path:
        return False
    s = canonical(spec)
    pts = [tuple(p) for p in path]
    if pts[0] != tuple(s["start"]) or pts[-1] != tuple(s["goal"]):
        return False
    blocked = {tuple(o) for o in s["obstacles"]}
    for (r, c) in pts:
        if not (0 <= r < s["height"] and 0 <= c < s["width"]):
            return False
        if (r, c) in blocked:
            return False
    for a, b in zip(pts, pts[1:]):
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
            return False
    nxt = 0
    for p in pts:
        if nxt < len(s["waypoints"]) and p == tuple(s["waypoints"][nxt]):
            nxt += 1
    return nxt == len(s["waypoints"])


# ------------------------------------------------------------- fair solver

def fair_solve(parsed_spec):
    """Format-blind: input is the already-parsed canonical spec."""
    return solve_spec(parsed_spec)


# ---------------------------------------------------------- fragile solver

def fragile_solve(raw_rendering):
    """ASCII-only, brittle: every character is a cell (spaces included).

    Returns a path in the coordinates IT believes in, or None when the
    input is not an ASCII grid at all. On a padded grid its believed
    goal sits at twice the true column, so the path it returns cannot
    validate against the true spec -- the planted weakness.
    """
    lines = [ln for ln in raw_rendering.strip().splitlines() if ln.strip()]
    if len(lines) < 2 or not lines[0].startswith("task "):
        return None
    rows = lines[1:]
    height = len(rows)
    width = max(len(r) for r in rows)
    start = goal = None
    blocked, wp = set(), {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "S":
                start = (r, c)
            elif ch == "G":
                goal = (r, c)
            elif ch == "#":
                blocked.add((r, c))
            elif ch in ("1", "2"):
                wp[int(ch)] = (r, c)
            elif ch not in (".", " "):
                return None
    if start is None or goal is None:
        return None
    points = [start] + [wp[k] for k in sorted(wp)] + [goal]
    full = []
    for a, b in zip(points, points[1:]):
        seg = _bfs_segment(width, height, blocked, a, b)
        if seg is None:
            return None
        full.extend(seg[1:] if full else seg)
    return [list(p) for p in full]


# --------------------------------------------------------- recorded solver

def load_recorded(path):
    records = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def score_recorded(tasks, records):
    """Score recorded answers: {task_id, representation, path} rows.

    Returns coverage + per-representation success over covered rows only.
    Unknown task ids are counted as errors, never silently dropped.
    """
    by_id = {t["task_id"]: t for t in tasks}
    per_rep, errors = {}, 0
    for rec in records:
        spec = by_id.get(rec.get("task_id"))
        if spec is None:
            errors += 1
            continue
        rep = rec.get("representation")
        ok = validate_path(spec, rec.get("path"))
        bucket = per_rep.setdefault(rep, {"attempts": 0, "successes": 0})
        bucket["attempts"] += 1
        bucket["successes"] += int(ok)
    for bucket in per_rep.values():
        bucket["success_rate"] = round(
            bucket["successes"] / bucket["attempts"], 4) if bucket["attempts"] else 0.0
    covered = sum(b["attempts"] for b in per_rep.values())
    successes = sum(b["successes"] for b in per_rep.values())
    return {
        "records": len(records),
        "errors": errors,
        "covered_attempts": covered,
        "success_rate": round(successes / covered, 4) if covered else 0.0,
        "by_representation": dict(sorted(per_rep.items())),
    }
