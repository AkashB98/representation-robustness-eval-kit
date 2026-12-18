"""CLI: generate/report/check/demo/serve.

check gates (exit 0 pass / 1 gate failure / 2 data error):
  - round-trip equivalence rate is 1.0 on the generated corpus
  - corrupted renderings are all rejected by the equivalence checker
  - fair (format-blind) solver jaggedness gap <= 0.05 -- must-not-flag
  - fragile solver jaggedness gap >= 0.30 -- the planted weakness shows
  - every success rate is inside [0, 1]
check emits JSON: tasks, representations, round_trip_rate,
corrupted_rejection_rate, fair_gap, fragile_gap, passed, verdict.
"""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from generator import generate_tasks
from metrics import full_report

EXIT_OK, EXIT_FAIL, EXIT_ERROR = 0, 1, 2


def cmd_generate(args):
    print(json.dumps({"tasks": generate_tasks()}, indent=2, sort_keys=True))
    return 0


def cmd_report(args):
    print(json.dumps(full_report(), indent=2, sort_keys=True))
    return 0


def check_summary(report):
    eq = report["equivalence"]
    fair = report["solvers"]["fair"]
    fragile = report["solvers"]["fragile"]
    rates = [r for s in report["solvers"].values()
             for r in s["per_representation"].values()]
    ok = (eq["round_trip_rate"] == 1.0
          and eq["corrupted_rejection_rate"] == 1.0
          and fair["jaggedness_gap"] <= 0.05
          and fragile["jaggedness_gap"] >= 0.30
          and all(0.0 <= r <= 1.0 for r in rates))
    return {
        "tasks": report["corpus"]["tasks"],
        "representations": report["corpus"]["representations"],
        "round_trip_rate": eq["round_trip_rate"],
        "corrupted_rejection_rate": eq["corrupted_rejection_rate"],
        "fair_gap": fair["jaggedness_gap"],
        "fragile_gap": fragile["jaggedness_gap"],
        "passed": bool(ok),
        "verdict": "pass" if ok else "fail",
    }


def cmd_check(args):
    try:
        report = full_report()
        if report["corpus"]["tasks"] == 0:
            raise ValueError("empty corpus")
    except Exception as exc:
        print(json.dumps({"error": str(exc), "verdict": "error"}, sort_keys=True))
        return EXIT_ERROR
    s = check_summary(report)
    print(json.dumps(s, indent=2, sort_keys=True))
    return EXIT_OK if s["passed"] else EXIT_FAIL


def cmd_demo(args):
    import demo
    return demo.main()


def make_server(port):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, payload, code=200):
            body = json.dumps(payload, sort_keys=True).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send({"status": "ok"})
            elif self.path == "/report":
                self._send(full_report())
            else:
                self._send({"error": "not found"}, 404)

    return HTTPServer(("127.0.0.1", port), H)


def cmd_serve(args):
    srv = make_server(args.port)
    print(f"serving on 127.0.0.1:{args.port}")
    srv.serve_forever()
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="representation-robustness")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("generate").set_defaults(fn=cmd_generate)
    sub.add_parser("report").set_defaults(fn=cmd_report)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    sub.add_parser("demo").set_defaults(fn=cmd_demo)
    sp = sub.add_parser("serve")
    sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(fn=cmd_serve)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
