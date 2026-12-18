"""End-to-end demo incl. serve round-trip. Stdlib only, offline."""
import json
import os
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cli import check_summary, make_server  # noqa: E402
from generator import generate_tasks  # noqa: E402
from metrics import full_report  # noqa: E402
from renderers import render  # noqa: E402


def _get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}",
                                timeout=10) as r:
        return r.status, json.loads(r.read())


def main():
    tasks = generate_tasks()
    assert tasks == generate_tasks(), "deterministic"
    print(f"1. corpus: {len(tasks)} seeded grid-navigation tasks")
    print("2. one task, three representations of the same spec:")
    for line in render(tasks[0], "ascii").splitlines():
        print(f"   {line}")
    report = full_report()
    eq = report["equivalence"]
    print(f"3. round-trip equivalence: {eq['round_trip_passed']}/"
          f"{eq['round_trip_checked']} ({eq['round_trip_rate']:.4f}); "
          f"corrupted rejected {eq['corrupted_rejected']}/"
          f"{eq['corrupted_checked']}")
    for name in sorted(report["solvers"]):
        s = report["solvers"][name]
        per = "  ".join(f"{k}={v:.2f}" for k, v in
                        sorted(s["per_representation"].items()))
        print(f"   {name:<8} {per}  gap={s['jaggedness_gap']:.2f} "
              f"CI95={s['jaggedness_gap_ci95']}")
    s = check_summary(report)
    assert s["passed"] and s["verdict"] == "pass", s
    print("4. check gate (equivalence + fair/fragile calibration): PASS")
    server = make_server(0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        st, health = _get(port, "/health")
        assert health == {"status": "ok"}, health
        st, served = _get(port, "/report")
        assert served == json.loads(json.dumps(report, sort_keys=True)), \
            "served report differs from local report"
        print("5. serve round-trip: GET /report matches local, /health ok")
    finally:
        server.shutdown()
        server.server_close()
    print("demo: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
