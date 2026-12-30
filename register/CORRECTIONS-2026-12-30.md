# Corrections to the frozen report, 30 December 2026

`harness/validate_register.py` recomputes every headline figure in `exam/report-20261214.json` from `exam/responses-800.jsonl` through `harness/score_exam.py` and exits non-zero on any disagreement. Its first run against main at `3649428` found 7 defects in 98 checks. This records what was wrong and what changed.

The rule applied throughout: where a figure and the shipped scorer disagreed, the figure was corrected to what the frozen responses support. No figure was adjusted to match the checker, and no tolerance was widened.

## Provenance, fixed first

1. **Manifest `provider` said `openai` against an OpenRouter endpoint.** The label named the wire protocol rather than the provider. Now `openrouter`, with `provider_note` recording why.
2. **Manifest `runner_sha256` matched no file in the repository.** Re-recorded against the shipped `harness/run.py`. `runner_note` now states the limit plainly: the generation-time runner revision is not recoverable from the repository, so this hash identifies the shipped runner and not the exact process that produced the responses. The scoring path is reproducible from the shipped files; the generation path is not.
3. **Prompt templates were pinned only inside the manifest**, so the hash checked the manifest's own embedded strings and a coordinated edit of template and hash would have passed. The templates are now shipped as `harness/prompts.json` and the manifest pins that file's hash as well.

## The four numbers

| Figure | Was | Now | Why |
|---|---|---|---|
| `en_squad.floor` | 0.5025 | 0.5 | A refuse-every-item strategy scores 200 of 400 under the shipped scorer. The recorded 0.5025 had no derivation recorded anywhere and the scorer cannot produce it. `floor_derivation` now records how the floor is obtained. |
| `en_squad.corrected_kappa` | 0.608 | 0.61 | Follows directly from the floor: (0.805 − 0.5) / (1 − 0.5). |
| `en_squad.detail.f1` | 171.10695304695307 | 170.66389128415443 | Recomputed through the shipped scorer over the frozen responses; the recorded value was 0.44306 high with no derivation recorded. |
| `composite_kappa` | 0.7034 | 0.704051 | The unweighted mean of the three kappas as derived before rounding, so it is reproducible from the scorer rather than from the rounded per-axis figures. |

None of the four moves any conclusion. The English corrected kappa rises by 0.002, the composite by 0.0007, and the summed token F1 falls by 0.44 out of 171. The register's claims are unchanged; the difference is that every one of them now reproduces.

## What the validator could not check, and why

- That the responses came from `google/gemini-3.5-flash-lite`. The paid call cannot be repeated from the repository and the validator runs no network by design, so that provenance stays unverified.
- Exact interval reproduction: the resampling scheme is not recorded, so the check is agreement within 0.01, the harness's own convention.
- The manifest's disclosed intermediate items copy is not shipped, so only the shipped-file chain is verifiable.
- That SQuAD 2.0 dev and Belebele are CC BY-SA 4.0 at source. The validator checks the repository's internal attribution, not the upstream corpora.

These are stated as limits rather than closed, because closing them needs a network read and a paid call, not a fix.

## After the change

`python3 harness/validate_register.py` exits 0: all checks agree.
