"""Per-representation success matrix, jaggedness gap, bootstrap CIs.

Scoring: every solver is attempted on every task x representation x
surface-noise variant (base + noise). Success = the returned path
validates against the canonical spec. The jaggedness gap is
best minus worst representation success for that solver.

Bootstrap: tasks are resampled with replacement (seeded), the gap is
recomputed per resample, and the 2.5 / 97.5 percentiles are reported.
Resampling whole tasks (not individual attempts) keeps a task's
variants together.
"""
import random
from pathlib import Path

from generator import generate_tasks
from renderers import (CORRUPTION_KINDS, REPRESENTATIONS, VARIANTS,
                       corrupted_spec, is_equivalent, parse, render)
from solvers import (fair_solve, fragile_solve, load_recorded,
                     score_recorded, validate_path)

BOOTSTRAP_SAMPLES = 2000
BOOTSTRAP_SEED = 1234
SAMPLE_RECORDED = Path(__file__).parent / "data" / "recorded_sample.jsonl"


def _round(x):
    return round(x, 4)


def _attempt(solver, spec, rep, variant):
    rendering = render(spec, rep, variant)
    if solver == "fair":
        path = fair_solve(parse(rep, rendering))
    elif solver == "fragile":
        path = fragile_solve(rendering)
    else:
        raise ValueError(solver)
    return int(validate_path(spec, path))


def solver_matrix(tasks, solver):
    """{rep: success rate} plus per-task per-rep fractions for bootstrap."""
    per_rep, per_task = {}, []
    for rep in REPRESENTATIONS:
        vals = []
        for t in tasks:
            frac = sum(_attempt(solver, t, rep, v) for v in VARIANTS) / len(VARIANTS)
            vals.append(frac)
        per_rep[rep] = _round(sum(vals) / len(vals))
        per_task.append(vals)
    # transpose: per_task[i][rep_index]
    task_rows = [[per_task[j][i] for j in range(len(REPRESENTATIONS))]
                 for i in range(len(tasks))]
    return per_rep, task_rows


def _gap_ci(task_rows):
    rates = [sum(col) / len(col) for col in zip(*task_rows)]
    gap = _round(max(rates) - min(rates))
    rng = random.Random(BOOTSTRAP_SEED)
    n = len(task_rows)
    gaps = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = [task_rows[rng.randrange(n)] for _ in range(n)]
        means = [sum(col) / n for col in zip(*sample)]
        gaps.append(max(means) - min(means))
    gaps.sort()
    lo = _round(gaps[int(0.025 * len(gaps))])
    hi = _round(gaps[min(len(gaps) - 1, int(0.975 * len(gaps)))])
    return gap, [lo, hi]


def equivalence_summary(tasks):
    checked = passed = 0
    for t in tasks:
        for rep in REPRESENTATIONS:
            for v in VARIANTS:
                checked += 1
                passed += int(is_equivalent(t, rep, render(t, rep, v)))
    rejected = total = 0
    for t in tasks:
        for kind in CORRUPTION_KINDS:
            bad = corrupted_spec(t, kind)
            for rep in REPRESENTATIONS:
                total += 1
                rejected += int(not is_equivalent(t, rep, render(bad, rep)))
    return {
        "round_trip_checked": checked,
        "round_trip_passed": passed,
        "round_trip_rate": _round(passed / checked) if checked else 0.0,
        "corrupted_checked": total,
        "corrupted_rejected": rejected,
        "corrupted_rejection_rate": _round(rejected / total) if total else 0.0,
    }


def full_report():
    tasks = generate_tasks()
    solvers = {}
    for name in ("fair", "fragile"):
        per_rep, task_rows = solver_matrix(tasks, name)
        gap, ci = _gap_ci(task_rows)
        solvers[name] = {
            "per_representation": per_rep,
            "jaggedness_gap": gap,
            "jaggedness_gap_ci95": ci,
            "bootstrap_samples": BOOTSTRAP_SAMPLES,
        }
    recorded = score_recorded(tasks, load_recorded(SAMPLE_RECORDED)) \
        if SAMPLE_RECORDED.exists() else {"records": 0, "errors": 0}
    return {
        "corpus": {
            "tasks": len(tasks),
            "representations": REPRESENTATIONS,
            "variants_per_representation": len(VARIANTS),
            "attempts_per_solver_per_representation":
                len(tasks) * len(VARIANTS),
        },
        "equivalence": equivalence_summary(tasks),
        "solvers": solvers,
        "recorded_solver_sample": recorded,
    }
