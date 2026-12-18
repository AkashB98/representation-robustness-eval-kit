import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generator import generate_tasks  # noqa: E402
from metrics import solver_matrix  # noqa: E402
from renderers import parse, render  # noqa: E402
from solvers import (fair_solve, fragile_solve, load_recorded,  # noqa: E402
                     score_recorded, solve_spec, validate_path)


class TestSolvers(unittest.TestCase):
    def test_fair_solver_solves_every_task_every_representation(self):
        for t in generate_tasks():
            for rep in ("text", "json", "ascii"):
                path = fair_solve(parse(rep, render(t, rep)))
                self.assertTrue(validate_path(t, path), f"{t['task_id']} {rep}")

    def test_validate_path_rejects_bad_paths(self):
        t = generate_tasks()[0]
        good = solve_spec(t)
        self.assertTrue(validate_path(t, good))
        self.assertFalse(validate_path(t, None))
        self.assertFalse(validate_path(t, good[:-1]))  # never reaches goal
        self.assertFalse(validate_path(t, list(reversed(good))))

    def test_fragile_solver_compact_ascii_only(self):
        t = generate_tasks()[0]
        self.assertTrue(validate_path(t, fragile_solve(render(t, "ascii"))))
        # planted weakness: padded grid shifts its believed coordinates
        self.assertFalse(validate_path(
            t, fragile_solve(render(t, "ascii", "noise"))))
        # it cannot read the other representations at all
        self.assertIsNone(fragile_solve(render(t, "json")))
        self.assertIsNone(fragile_solve(render(t, "text")))

    def test_solver_matrix_calibration(self):
        tasks = generate_tasks()
        fair, _ = solver_matrix(tasks, "fair")
        fragile, _ = solver_matrix(tasks, "fragile")
        self.assertEqual(fair, {"text": 1.0, "json": 1.0, "ascii": 1.0})
        self.assertEqual(fragile, {"text": 0.0, "json": 0.0, "ascii": 0.5})

    def test_recorded_sample_scores(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        records = load_recorded(os.path.join(root, "data", "recorded_sample.jsonl"))
        out = score_recorded(generate_tasks(), records)
        self.assertEqual(out["records"], 36)
        self.assertEqual(out["errors"], 0)
        self.assertEqual(out["success_rate"], 1.0)

    def test_recorded_unknown_task_is_an_error(self):
        out = score_recorded(generate_tasks(), [
            {"task_id": "nav-999", "representation": "json", "path": []}])
        self.assertEqual(out["errors"], 1)


if __name__ == "__main__":
    unittest.main()
