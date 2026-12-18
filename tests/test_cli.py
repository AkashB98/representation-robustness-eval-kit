import json
import os
import subprocess
import sys
import threading
import unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from cli import check_summary, make_server  # noqa: E402
from metrics import full_report  # noqa: E402


def run_cli(*argv):
    return subprocess.run([sys.executable, os.path.join(ROOT, "cli.py"), *argv],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)


class TestCLI(unittest.TestCase):
    def test_check_passes_exit_0(self):
        r = run_cli("check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        s = json.loads(r.stdout)
        self.assertTrue(s["passed"])
        self.assertEqual(s["round_trip_rate"], 1.0)
        self.assertEqual(s["fair_gap"], 0.0)

    def test_generate_is_deterministic(self):
        a, b = run_cli("generate"), run_cli("generate")
        self.assertEqual(a.stdout, b.stdout)

    def test_report_shape(self):
        report = full_report()
        self.assertEqual(report["corpus"]["tasks"], 40)
        self.assertEqual(sorted(report["solvers"]), ["fair", "fragile"])
        s = check_summary(report)
        for field in ("tasks", "representations", "round_trip_rate",
                      "corrupted_rejection_rate", "fair_gap", "fragile_gap",
                      "passed", "verdict"):
            self.assertIn(field, s)

    def test_serve_round_trip(self):
        server = make_server(0)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health",
                                        timeout=10) as r:
                self.assertEqual(json.loads(r.read()), {"status": "ok"})
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/report",
                                        timeout=10) as r:
                served = json.loads(r.read())
            self.assertEqual(served["corpus"]["tasks"], 40)
        finally:
            server.shutdown()
            server.server_close()


class TestNoNetwork(unittest.TestCase):
    def test_core_modules_do_not_import_network_or_env(self):
        for fname in ("generator.py", "renderers.py", "solvers.py", "metrics.py"):
            with open(os.path.join(ROOT, fname)) as fh:
                src = fh.read()
            for banned in ("urllib", "socket", "requests", "os.environ",
                           "openai", "http.client"):
                self.assertNotIn(banned, src, f"{fname} mentions {banned}")


if __name__ == "__main__":
    unittest.main()
