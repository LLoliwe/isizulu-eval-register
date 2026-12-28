# Reproducibility harness

This directory recomputes the exam numbers from the pinned inputs in the repository, states the method for each, and says which cited numbers it cannot reproduce. Before this directory existed, no code in the repository produced the exam figures; they sat in `exam/report-20261214.json` only.

## The command

From the repository root:

```
python3 harness/run.py
```

Python 3.9 or later, standard library only, no network, no install step. The run takes a few seconds.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | every offline claim reproduces within its pinned tolerance |
| 2 | a pinned input failed verification or could not be read (sha256, row count, missing file, malformed JSON, a response row without `id` or `answer`, a non-string answer, duplicate or unknown ids, malformed `pins.json`); no numbers are printed |
| 3 | inputs verified, scoring ran, at least one check failed; the failing check ids are printed and listed in `report.json` |

As the repository stands, the exit code is 3. The failing checks are listed under "What the harness found" below.

`python3 harness/run.py --network` also runs `scripts/nchlt_archive_counts.py` and `scripts/split_overlap.py` for the eleven NCHLT languages (afr eng nbl nso sot ssw tsn tso ven xho zul) and compares them with `register/measurements/`. It needs the internet and downloads the public archives. Without `--network` those measurements are reported as "not run (network measurement)" and no figure for them is printed. They were not run when this harness was written. A language whose script fails to run is reported as "could not run" and fails the run; it is never counted as a match. Each script call has a 300 second timeout and the 22 calls share a 3600 second deadline; calls past the deadline fail. The network results appear in `report.json` under `checks` and `network`.

`python3 harness/self_test.py` corrupts copies of the inputs in a temporary directory and requires the harness to catch each one. It also requires exit 0 on a fixture whose recorded values are made consistent, exit 2 on malformed inputs, and correct `--network` comparison logic on canned script output (no network used). Its baseline check is that the exit code agrees with `failed_checks`, so it does not depend on the current findings.

## Files

| File | What it is |
|---|---|
| `pins.json` | For each input: path, sha256, row count, the recorded value to match, and the tolerance. Also the bootstrap seed (20261214) and resample count (2000). |
| `score_exam.py` | The scorer. Importable; also a CLI. The module docstring is the method. |
| `run.py` | The entry point. Verifies pins, scores, compares, writes outputs. |
| `claims.py` | The claims register. |
| `self_test.py` | The test that the harness can fail. |
| `out/report.json` | Every recomputed figure, every check with harness value, recorded value and pass or fail, `failed_checks`, and the findings. Sorted keys, no timestamps, byte-identical across runs on the same inputs. |
| `out/claims.json` | Each cited number with its state, reason and check result. Also lists R3a and R3b as not to be cited. |

`out/` is created at run time.

## Scoring conventions

English axis (SQuAD 2.0 dev items, 400):
- Normalise both sides: lowercase, strip punctuation, drop the articles a, an, the as whole words, collapse whitespace.
- Exact match if the normalised answer equals any normalised gold. Token F1 is the maximum over golds of the multiset token F1.
- On an unanswerable item, an answer that normalises to exactly "it does not say" is a correct refusal. Any other answer is incorrect.
- Nothing is excluded from the denominator. raw = (exact matches on answerable items + correct refusals) / 400. A missing response counts as incorrect.

isiZulu and isiXhosa axes (Belebele, 200 each):
- The response, stripped of surrounding whitespace, must be exactly one capital letter A, B, C or D. Anything else is undecided and leaves the denominator. raw = correct / decided.

Kappa and floor:
- corrected kappa = (raw - floor) / (1 - floor).
- The floor is derived by scoring a constant strategy through the same path: "B" on every multiple-choice item, "refuse every item" on the English axis. It is not hardcoded. The recorded floor is printed beside it.
- Composite kappa is the unweighted mean of the three kappas.

Interval:
- Percentile bootstrap over items within each axis, 2000 resamples, seed 20261214, `random.Random(seed)` freshly seeded per axis, 2.5 and 97.5 percentiles by linear interpolation. Each resample recomputes the raw score and the floor from the resampled items, then the kappa. The run says so when the harness and recorded intervals differ by more than 0.01.

Claim states in `claims.json` follow the checks: a claim whose check mismatches is never labelled `reproduced` (it becomes `check failed`), interval claims read `reproduced within tolerance (original resampling scheme unknown)`, and the NCHLT claims read `not run` until `--network` runs. `unverified provenance` and `not reproducible` are fixed labels about provenance, not outcomes.

The `composite` check uses the derived English floor. `composite_recorded_floor` and `en_kappa_recorded_floor` are separate diagnostics under the recorded floor and cannot stand in for the derived result.

Tolerances for the match check: raw 0.0001, kappa 0.0005, floor 0.00005, F1 1e-6, interval endpoints 0.01, counts exact. NCHLT: hours 0.02, overlap percentages 0.001, counts exact.

Responses: duplicate ids, or ids not in the items file, are errors (exit 2). A missing response is undecided on the multiple-choice axes and incorrect on the English axis, and is counted in `missing`.

The report's "undecided: 27" for English is, in this harness, 27 wrong answers on unanswerable items: they are decided and incorrect.

## What the harness found

Current results, from `python3 harness/run.py`:

- English: 149 exact matches, 173 correct refusals, 322 of 400, raw 0.805. isiZulu: 153 of 194 decided, raw 0.7887, kappa 0.7023. isiXhosa: 169 of 197 decided, raw 0.8579, kappa 0.7998. The multiple-choice floor 0.29 is derived (58 of 200 gold letters are B).
- English floor: recorded 0.5025 (basis "refuse every item"). Refusing every item scores 200 of 400, which is 0.5. Kappa is 0.6100 under the derived floor and 0.6080 under the recorded floor. The cited 0.608 reproduces only under the floor that cannot be derived.
- English summed token F1: recorded 171.10695304695307, harness 170.66389128415443, a difference of 0.4431. The convention was not adjusted to close it.
- `exam/run-manifest-20261214.json` pins items_sha256 `ca478371...` for `exam/items-800.jsonl`, which is the shipped items file, so the manifest and the shipped items agree. Earlier in December the manifest pointed at an intermediate copy that was never shipped; that is fixed in the manifest itself, not worked around here.
- Composite: 0.7034 with the recorded English floor, 0.7041 with the derived floor (outside the 0.0005 tolerance).
- Failing checks: `composite`, `en_f1`, `en_floor`, `en_kappa_derived_floor`. `manifest_items_sha` passes: the manifest now names the shipped items file.

## What the harness does not prove

- That the frozen responses came from google/gemini-3.5-flash-lite. It scores the responses file as given. The manifest pins the items, so the inputs are pinned, but the responses came from a paid OpenRouter call that cannot be repeated from the repository, and that is why the model claim stays unverified provenance.
- Anything about contamination of these scores. Every item is from a public benchmark (SQuAD 2.0 dev, Belebele), so the scores are contaminated upper bounds, as the manifest says. This harness runs no contamination check. `contamination/check.py` is where that work lives: it measures item-level overlap between the exam and the corpora it can reach, and it cannot tell whether a model saw any item. A clean result there would not make these scores clean, and no figure here depends on it.
- That kappa measures more than distance above a constant strategy. The floor is the score of one constant guess, not a measure of chance on an unknown answer distribution.
- Anything about R1 (accuracy 0.3883), R2 (WER 37.91, CER 7.89) or R3c (loss 7.434 to 4.893). They need code, data or a GPU run that is not in the repository. They are listed in `claims.json` as not reproducible from public inputs. R3a and R3b are invalid and are not to be cited.
- The NCHLT figures, unless you run with `--network`. Their pins verify that the measurement files are unchanged; they do not show that the archive still gives those numbers.
