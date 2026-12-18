"""Golden evals. Deterministic; run 3x, md5 of eval_report.json must match.

E1-E6 assert the equivalence checker (the headline deliverable).
E7-E11 pin the calibration self-tests: the fair solver must NOT be
flagged (gap 0) and the fragile solver must show the gap it was built
to show. E12-E13 pin the recorded-answers interface. These numbers are
pinned so a silent change in a renderer, parser or solver shows up as
an eval failure; they are measurements of this harness on this corpus,
not claims about any real model.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from metrics import full_report  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append({"eval": name, "pass": bool(ok), "detail": detail})


def main():
    report = full_report()
    eq = report["equivalence"]
    fair = report["solvers"]["fair"]
    fragile = report["solvers"]["fragile"]
    rec = report["recorded_solver_sample"]

    check("E1_corpus_shape",
          report["corpus"]["tasks"] == 40
          and report["corpus"]["representations"] == ["text", "json", "ascii"]
          and report["corpus"]["attempts_per_solver_per_representation"] == 80,
          f"{report['corpus']}")
    check("E2_round_trip_equivalence_100pct",
          eq["round_trip_rate"] == 1.0 and eq["round_trip_checked"] == 240,
          f"{eq['round_trip_passed']}/{eq['round_trip_checked']}")
    check("E3_corrupted_renderings_all_rejected",
          eq["corrupted_rejection_rate"] == 1.0
          and eq["corrupted_checked"] == 360,
          f"{eq['corrupted_rejected']}/{eq['corrupted_checked']}")
    check("E4_determinism", full_report() == report)
    check("E5_fair_per_representation",
          fair["per_representation"] == {"text": 1.0, "json": 1.0, "ascii": 1.0},
          f"{fair['per_representation']}")
    check("E6_fair_gap_must_not_flag",
          fair["jaggedness_gap"] == 0.0
          and fair["jaggedness_gap_ci95"] == [0.0, 0.0],
          f"gap={fair['jaggedness_gap']} ci={fair['jaggedness_gap_ci95']}")
    check("E7_fragile_per_representation",
          fragile["per_representation"] == {"text": 0.0, "json": 0.0, "ascii": 0.5},
          f"{fragile['per_representation']}")
    check("E8_fragile_gap_shows_planted_weakness",
          fragile["jaggedness_gap"] == 0.5
          and fragile["jaggedness_gap_ci95"] == [0.5, 0.5],
          f"gap={fragile['jaggedness_gap']} ci={fragile['jaggedness_gap_ci95']}")
    check("E9_metrics_in_range",
          all(0.0 <= v <= 1.0 for s in report["solvers"].values()
              for v in s["per_representation"].values()))
    check("E10_recorded_sample_shape",
          rec["records"] == 36 and rec["errors"] == 0
          and rec["covered_attempts"] == 36,
          f"records={rec['records']} errors={rec['errors']}")
    check("E11_recorded_sample_success",
          rec["success_rate"] == 1.0
          and all(b["success_rate"] == 1.0
                  for b in rec["by_representation"].values()),
          f"success={rec['success_rate']}")
    check("E12_bootstrap_reported",
          fair["bootstrap_samples"] == 2000
          and fragile["bootstrap_samples"] == 2000)

    passed = sum(1 for r in RESULTS if r["pass"])
    out = {"passed": passed, "total": len(RESULTS), "results": RESULTS,
           "equivalence": eq, "solvers": report["solvers"],
           "recorded_solver_sample": rec, "corpus": report["corpus"]}
    (ROOT / "evals" / "eval_report.json").write_text(
        json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(f"evals: {passed}/{len(RESULTS)} passed")
    for r in RESULTS:
        print(("PASS " if r["pass"] else "FAIL ") + r["eval"] +
              (f"  {r['detail']}" if r["detail"] else ""))
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
