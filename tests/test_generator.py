import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generator import generate_tasks, solvable  # noqa: E402


class TestGenerator(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(generate_tasks(), generate_tasks())

    def test_shape(self):
        tasks = generate_tasks()
        self.assertEqual(len(tasks), 40)
        self.assertEqual(tasks[0]["task_id"], "nav-000")
        self.assertEqual(tasks[-1]["task_id"], "nav-039")

    def test_all_tasks_solvable(self):
        for t in generate_tasks():
            self.assertTrue(solvable(t), t["task_id"])

    def test_cells_distinct_and_in_bounds(self):
        for t in generate_tasks():
            cells = [tuple(t["start"]), tuple(t["goal"])] \
                + [tuple(o) for o in t["obstacles"]] \
                + [tuple(w) for w in t["waypoints"]]
            self.assertEqual(len(cells), len(set(cells)))
            for r, c in cells:
                self.assertTrue(0 <= r < t["height"])
                self.assertTrue(0 <= c < t["width"])

    def test_waypoint_counts_balanced(self):
        counts = {}
        for t in generate_tasks():
            counts[len(t["waypoints"])] = counts.get(len(t["waypoints"]), 0) + 1
        self.assertEqual(sorted(counts), [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
