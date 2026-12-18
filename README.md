# representation-robustness-eval-kit

A **measuring tool** for a simple question: does a solver succeed at the
*same* task at different rates depending on the representation the task
is presented in — even when the representations are provably identical
in content?

Motivation (inspiration only): a Hub-spotlighted paper (arXiv:2612.28098)
reports frontier models solving the same task at very different rates
depending on the representation it is presented in. This kit does not
reproduce that paper and does not score any real model. It builds the
instrument you would need before trusting such a measurement: renderings
that are **proven equivalent by round-trip parsing**, not prompt
paraphrases that merely *look* equivalent.

## The headline deliverable: the equivalence checker

One canonical task spec (a grid-world navigation task) is rendered three
ways — natural-language text, structured JSON, and an ASCII grid. Each
rendering must parse back to the exact canonical spec, or the comparison
is meaningless. On the generated corpus:

| check | result |
|---|---|
| round-trip equivalence (40 tasks × 3 representations × 2 variants) | **240/240 = 1.0000** |
| corrupted renderings rejected (obstacle moved / goal swapped / waypoint dropped) | **360/360 = 1.0000** |

Surface-noise variants are scored separately from format itself: JSON
key reordering, ASCII spacing/padding changes, and synonym-free text
rewording from a second template must **not** change the parsed spec —
and in this run they never do. That is what separates "format matters"
from "formatting noise matters".

## Calibration self-tests (scripted solvers — NOT model scores)

The two scripted solvers exist only to calibrate the harness. They are
self-tests of the tool, framed that way here and in the code:

- **fair** — works from the parsed canonical spec (format-blind). It is
  the must-not-flag control: if the harness reported a gap for this
  solver, the harness would be broken.
- **fragile** — reads only the raw ASCII rendering, with a planted
  weakness: it treats every character, including the spaces in a padded
  grid, as a cell. Compact ASCII works; padded ASCII shifts its believed
  goal, and the other representations are unreadable to it.

Each solver is attempted on every task × representation × variant
(80 attempts per representation). Success = the returned path validates
against the canonical spec (legal walk, waypoints in order, goal
reached). The jaggedness gap is best minus worst representation,
reported with a seeded bootstrap 95% CI (2,000 resamples over tasks):

| solver | text | json | ascii | jaggedness gap (95% CI) |
|---|---|---|---|---|
| fair (control) | 1.0000 | 1.0000 | 1.0000 | **0.0000 [0.0000, 0.0000]** |
| fragile (planted weakness) | 0.0000 | 0.0000 | 0.5000 | **0.5000 [0.5000, 0.5000]** |

The fragile solver's ASCII rate is exactly 0.5 by construction of the
calibration: compact grids pass, padded grids fail, on every task — so
its bootstrap CI is degenerate. That is the point of a calibration
fixture: the harness must report the planted gap, no more and no less,
and must report zero for the control. Real solvers plugged in through
the recorded-answers interface (below) will land wherever they land.

## Scoring a real solver: recorded answers, offline

`solvers.score_recorded` scores an offline JSONL file of recorded
answers — `{"task_id", "representation", "path"}` per line — against
the canonical specs. No network, no API calls. A sample file
(`data/recorded_sample.jsonl`, 36 records covering the first 12 tasks in
all three representations, all paths valid: success 1.0000 on covered
rows) ships as a format example. Record that same interface from any
real model, drop the file in, and the same matrix + gap + CI machinery
measures *that* solver's representation effect. This kit itself makes
no claim about any real model's scores.

## POC framing

- **Question:** can representation effects be measured with the content
  confound removed — every rendering proven to encode the identical
  task before any solver is scored?
- **Success criteria:** (1) 100% round-trip equivalence on the corpus;
  (2) 100% rejection of planted corrupted renderings; (3) the
  format-blind control shows a gap near zero; (4) a solver with a known
  representation weakness shows a large, correctly located gap.
- **Gate they feed:** `python3 cli.py check` (exit 0 pass / 1 gate
  failure / 2 data error) verifies exactly those four criteria plus
  all rates inside [0, 1].

## Corpus and representations

Seeded, deterministic, synthetic: 40 grid-world navigation tasks
(6–8 wide, 6–7 tall, 0/1/2 required waypoints in order, obstacles),
each kept only when a BFS path visiting the waypoints in order exists.

- **text** — template directions ("Start at row …, column …").
  Noise variant: a second template rewording, no synonyms for content
  words, same coordinates.
- **json** — the canonical spec as JSON. Noise variant: key reordering.
- **ascii** — grid of `S` / `G` / `#` / `.` with waypoints as `1` / `2`
  so waypoint *order* round-trips too. Noise variant: cells padded
  with spaces.

## Demo (3 commands)

```bash
python3 demo.py                         # full path incl. serve round-trip
python3 -m unittest discover -s tests   # 23 hermetic tests
python3 evals/run_evals.py              # 12 evals -> evals/eval_report.json
```

CLI: `generate` (corpus JSON), `report` (full JSON: equivalence,
per-representation matrix, gaps + CIs, recorded-sample score),
`check` (gate above), `demo`, `serve` (stdlib `http.server` on
127.0.0.1, `GET /report`, `GET /health`). Python stdlib only; no
network, no API keys. `eval_report.json` is byte-stable across runs
(sorted keys, no timestamps).

## Files

| file | purpose |
|---|---|
| `generator.py` | seeded canonical navigation tasks, solvability-checked |
| `renderers.py` | 3 renderers + parsers, noise variants, equivalence checker, corruptions |
| `solvers.py` | fair + fragile calibration solvers, path validation, recorded-answers scorer |
| `metrics.py` | success matrix, jaggedness gap, seeded bootstrap CIs, equivalence summary |
| `cli.py` | generate/report/check/demo/serve |
| `demo.py` | end-to-end demo incl. serve round-trip |
| `data/recorded_sample.jsonl` | 36-record sample for the recorded-answers interface |
| `evals/run_evals.py` | 12 evals, writes `evals/eval_report.json` |
| `tests/` | 23 hermetic unit tests |

## Honest limits

- Scripted solvers are calibration self-tests for the harness; they are
  not models, and their scores say nothing about any real model's
  representation robustness. The kit *measures* representation effects
  for any solver whose answers are recorded in the input format; it
  does not itself produce a finding about frontier models.
- One task family only (grid navigation), deliberately: a single
  canonical spec is what makes exact round-trip equivalence provable.
  Extending to a second family means a second spec + renderer/parser
  set held to the same 100% round-trip bar.
- Small synthetic corpus (40 tasks). The bootstrap CIs are exact for
  the calibration fixtures (hence degenerate) and would widen
  appropriately for a real solver with task-varying outcomes.
- The fragile solver's weakness is planted and known in advance — that
  is what makes it a calibration fixture rather than a discovery.

## Why this exists

Portfolio project for forward-deployed / applied AI roles: when a
headline says "the model fails in format X", the first engineering
question is whether format X actually encoded the same task. This kit
answers that question with a proof (round-trip equivalence + corruption
rejection) before measuring anything, and calibrates the measurement
with a control that must show zero and a fixture that must show a
known gap.

MIT — see `LICENSE`.
