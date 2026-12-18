import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generator import generate_tasks  # noqa: E402
from renderers import (CORRUPTION_KINDS, REPRESENTATIONS,  # noqa: E402
                       corrupted_spec, is_equivalent, render)


class TestEquivalence(unittest.TestCase):
    def test_clean_renderings_are_equivalent(self):
        for t in generate_tasks()[:10]:
            for rep in REPRESENTATIONS:
                self.assertTrue(is_equivalent(t, rep, render(t, rep)))

    def test_corrupted_renderings_are_rejected(self):
        for t in generate_tasks():
            for kind in CORRUPTION_KINDS:
                bad = corrupted_spec(t, kind)
                self.assertNotEqual(bad, t)
                for rep in REPRESENTATIONS:
                    self.assertFalse(
                        is_equivalent(t, rep, render(bad, rep)),
                        f"{t['task_id']} {kind} {rep} not rejected")

    def test_garbage_is_rejected_not_raised(self):
        t = generate_tasks()[0]
        for rep in REPRESENTATIONS:
            self.assertFalse(is_equivalent(t, rep, "not a rendering"))


if __name__ == "__main__":
    unittest.main()
