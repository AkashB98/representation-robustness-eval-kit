import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generator import canonical, generate_tasks  # noqa: E402
from renderers import (REPRESENTATIONS, VARIANTS, parse, render)  # noqa: E402


class TestRenderers(unittest.TestCase):
    def test_round_trip_all_representations_and_variants(self):
        for t in generate_tasks():
            for rep in REPRESENTATIONS:
                for v in VARIANTS:
                    self.assertEqual(parse(rep, render(t, rep, v)),
                                     canonical(t), f"{t['task_id']} {rep}:{v}")

    def test_noise_variants_actually_differ_as_strings(self):
        t = generate_tasks()[3]  # has obstacles and a waypoint
        for rep in REPRESENTATIONS:
            self.assertNotEqual(render(t, rep, "base"), render(t, rep, "noise"))

    def test_ascii_waypoint_order_round_trips(self):
        two_wp = [t for t in generate_tasks() if len(t["waypoints"]) == 2]
        self.assertTrue(two_wp)
        for t in two_wp:
            self.assertEqual(parse("ascii", render(t, "ascii"))["waypoints"],
                             t["waypoints"])

    def test_json_noise_is_key_reordering_only(self):
        import json
        t = generate_tasks()[0]
        self.assertEqual(json.loads(render(t, "json", "base")),
                         json.loads(render(t, "json", "noise")))


if __name__ == "__main__":
    unittest.main()
