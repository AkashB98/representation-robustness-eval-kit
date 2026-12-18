"""Seeded, deterministic generator of canonical grid-world navigation tasks.

A canonical task spec is a plain dict:
  {task_id, width, height, start: [r, c], goal: [r, c],
   obstacles: sorted [[r, c], ...], waypoints: [[r, c], ...] in order}

Every generated task is solvable by construction: a candidate layout is
kept only when a BFS path exists that visits the waypoints in order and
then reaches the goal without crossing an obstacle. No randomness beyond
random.Random(SEED), so two calls always return identical data.
"""
import random
from collections import deque

SEED = 42
N_TASKS = 40


def _bfs_path(width, height, blocked, src, dst):
    if src == dst:
        return [src]
    prev = {src: None}
    dq = deque([src])
    while dq:
        r, c = dq.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nxt = (r + dr, c + dc)
            if not (0 <= nxt[0] < height and 0 <= nxt[1] < width):
                continue
            if nxt in blocked or nxt in prev:
                continue
            prev[nxt] = (r, c)
            if nxt == dst:
                path = [dst]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                return list(reversed(path))
            dq.append(nxt)
    return None


def solvable(spec):
    blocked = {tuple(o) for o in spec["obstacles"]}
    points = [tuple(spec["start"])] + [tuple(w) for w in spec["waypoints"]] \
        + [tuple(spec["goal"])]
    for a, b in zip(points, points[1:]):
        if _bfs_path(spec["width"], spec["height"], blocked, a, b) is None:
            return False
    return True


def _one_task(rng, idx):
    for _attempt in range(500):
        width = rng.choice([6, 7, 8])
        height = rng.choice([6, 7])
        cells = [(r, c) for r in range(height) for c in range(width)]
        rng.shuffle(cells)
        start, goal = cells[0], cells[1]
        n_wp = idx % 3  # 0, 1 or 2 waypoints, balanced across the corpus
        waypoints = cells[2:2 + n_wp]
        rest = cells[2 + n_wp:]
        n_obs = max(3, (width * height) // 6)
        obstacles = sorted(rest[:n_obs])
        spec = {
            "task_id": f"nav-{idx:03d}",
            "width": width,
            "height": height,
            "start": list(start),
            "goal": list(goal),
            "obstacles": [list(o) for o in obstacles],
            "waypoints": [list(w) for w in waypoints],
        }
        if solvable(spec):
            return spec
    raise RuntimeError("could not generate a solvable task")


def generate_tasks(n=N_TASKS, seed=SEED):
    rng = random.Random(seed)
    return [_one_task(rng, i) for i in range(n)]


def canonical(spec):
    """Normalised copy used for exact-equality comparisons."""
    return {
        "task_id": spec["task_id"],
        "width": int(spec["width"]),
        "height": int(spec["height"]),
        "start": [int(x) for x in spec["start"]],
        "goal": [int(x) for x in spec["goal"]],
        "obstacles": sorted([int(r), int(c)] for r, c in spec["obstacles"]),
        "waypoints": [[int(r), int(c)] for r, c in spec["waypoints"]],
    }
