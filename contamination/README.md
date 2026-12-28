# Contamination check for the 800-item exam

`check.py` measures overlap between files: duplicates inside the exam, the passages the exam reuses, agreement between `holdout/MANIFEST.md` and the shipped exam, and shared text between the exam's isiZulu and isiXhosa items and the NCHLT train transcripts for those languages. It does not test any model. It cannot tell whether a model saw these items in training, and nothing it prints should be read as saying so.

It exists because rule seven of `register/SCORING-RUBRIC-v3.2-2026-12-23.md` requires every figure measured on an item set to state the measured item-level overlap between that set and any corpus the model could have trained on, with the harness and the date, and because the run manifest's `contamination_note` says no contamination check had been run on this exam.

## The command

From the repository root:

```
python3 contamination/check.py --network --flores
```

Standard library only, Python 3.9 or later, no account, no key, nothing to install. Without `--network` it runs tier A from the shipped files alone and reports tier B as `not run (network measurement)`. With `--network` it also reads the transcription members of the two official SADiLaR NCHLT archives by HTTP range request, through `scripts/nchlt_archive_counts.py`, without downloading the 4.7 GB and 5.0 GB files; the two train members are 8,830,366 and 9,137,680 bytes. On 28 December 2026 that took under a minute.

It writes `contamination/out/report.json` (sorted keys, no timestamps, the same bytes on every run over the same inputs) and prints a summary. `--out` sends the report to another path, which must be inside `contamination/`. It writes nothing anywhere else. An offline run overwrites `out/report.json` with a report in which tier B is not run, so use `--out` if you want to keep the committed network report beside it.

## Exit status

| Status | Meaning |
|---|---|
| 0 | Every check that ran produced a result. A finding is a result, not a failure. |
| 2 | An input failed its pinned sha256 or row count, or, with `--network`, an archive could not be read or its train split did not reproduce the published recording and distinct-transcript counts, or, with `--network --flores`, FLORES-200 could not be read without an account or did not return its published row counts. The affected tier is reported as not run, with the reason, and no number is given for it. |
| 3 | A check that should pass failed: a detector self test, the manifest's own arithmetic, the run manifest's pin on `exam/items-800.jsonl`, or item id uniqueness. |

## Inputs, pinned

| File | sha256 |
|---|---|
| `exam/items-800.jsonl` (800 rows) | `ca47837148434872f13b90f9dfcca04e19486f6a7dc2ad05205f6e8583f47413` |
| `exam/run-manifest-20261214.json` | `450d9e3c28bf0ff496c0ebb9d8dabcfa08def91b7a3dc78508b8dc10a9d71be3` |
| `holdout/MANIFEST.md` | `e073f50deecd0a1f1747ab3ff2cfe1cde825c05d1773f9e0bec8ce9a8028df0a` |
| `scripts/nchlt_archive_counts.py` | `a93d553f3f87199f99a221dff28cc6ace192e6c0bd387a51dcf889d7d2358cfd` |

If any of these files changes, the check exits 2 until the pin is updated on purpose. With `--network` the report also records, per language, the archive item uuid, the bitstream id, the archive size, the path of the train member inside the zip and the sha256 of the bytes read, as `scripts/nchlt_archive_counts.py` reports them.

## Normalisation

Every comparison uses the same normalisation: Unicode NFC, case folded, every punctuation and symbol character replaced by a space, whitespace collapsed. Tokens are the whitespace-separated words of the normalised text. Near-duplicate similarity is Jaccard over token sets.

## What each output means

**Self test.** Before measuring anything, every detector is fed a case it must fire on and a case it must not: a normalised exact duplicate, two questions on one passage that must not count as a duplicate, a question near duplicate, a shared passage that the combined metric must exclude, a transcript match on a passage sentence and on a question stem, a non-match, and a manifest whose language counts do not sum. A failure exits 3.

**Tier A, exact duplicates.** Items grouped on normalised question field plus normalised passage, within and across the three axes (`en_squad`, `zu_mcq`, `xh_mcq`). A group of two or more is a duplicate.

**Tier A, near duplicates.** Every pair of items within an axis, at Jaccard 0.90 or above, measured three ways and reported separately:

- on the question text alone (for Belebele, the stem and the four option texts, without the letter labels and the `Choose A, B, C or D.` line every item carries);
- on the passage text alone, between items whose passages differ;
- on question plus passage, with every pair that shares a passage excluded.

The exclusion matters. Question tokens are nearly always a subset of passage tokens, so on a shared passage the combined set measures the passage and not the item. Without the exclusion the English axis returns 49 pairs at 0.90 or above, all of them two different questions on one passage, the top pair at 1.000 being one answerable and one unanswerable SQuAD question. The report counts those excluded pairs per axis so the exclusion can be seen, and does not count them as duplicates. Each metric also reports the highest-scoring pair it compared, so that a count of zero comes with how close the nearest pair was.

**Tier A, passage reuse.** Per axis, how many distinct passages there are, how many carry more than one item, and how many items sit on those. This is how SQuAD and Belebele are built: several questions are asked of one passage. It is reported as reuse and never as duplication.

**Tier A, parallel halves.** The i-th isiZulu item is compared with the i-th isiXhosa item on gold letter and on the question number in the id. Belebele is a parallel benchmark, and agreement on every pair is consistent with the two halves being translations of the same 200 questions. Text-based duplicate checks cannot see a translation, so this is the only place that cross-language reuse shows up.

**Tier A, holdout consistency.** The table in `holdout/MANIFEST.md` is parsed and must give exactly the published counts (312 held back; isiZulu 112, isiXhosa 200; Belebele and four-option multiple choice, all 312; gold A 70, B 94, C 77, D 71), its language and gold counts must sum to 312, and the run manifest must name `exam/items-800.jsonl` at its pinned sha256. Those are checks that should pass. Separately, every place the manifest's counts differ from what the shipped exam's Belebele items imply is printed as a finding. Whether any held-back item is also in the shipped exam is reported as not run, because the manifest publishes no held-back ids or text, by design.

**Tier B, NCHLT train overlap (isiZulu, isiXhosa).** For each of the 200 items in the language, the passage is split into sentences (after `.`, `!` or `?` followed by whitespace, and on newlines) and the question stem is taken as the text before the first option line. Each is normalised and looked up among the distinct train transcripts of that language's official NCHLT archive, normalised the same way. An item counts once if any of them is present. Before any overlap is reported, the train member must reproduce its published split, 41,871 recordings and 11,686 distinct transcripts for isiZulu and 43,881 and 14,883 for isiXhosa; if it does not, tier B is not run for that language and the check exits 2. This counts whole-sentence matches only. A phrase shorter than a sentence that also appears in a transcript is not counted, and NCHLT prompts are mostly short, so a count of zero here says no whole passage sentence or question stem is an NCHLT train prompt, and says nothing about shorter shared phrases.

**Tier B2, FLORES-200 overlap (isiZulu, isiXhosa).** With `--network --flores`, the check reads every row of FLORES-200, dataset `facebook/flores`, configs `zul_Latn` and `xho_Latn`, splits `dev` and `devtest`, from the Hugging Face datasets server `/rows` endpoint with no account and no key, as `scripts/prompt_uniqueness.py` does for its mirror. Each split must return its published row count (997 and 1,012), and the hub revision read before and after the rows must agree, before any figure is given; the report records that revision and the sha256 of the response bytes read per split. It then counts the items whose normalised passage is exactly one run of 1 to 10 consecutive normalised rows of one split, joined with a space, and the passage sentences (split as in tier B) that are exactly one normalised row, per language, with counts and shares. Matching is exact string equality after the normalisation below, never fuzzy. If the server refuses without an account, which it did on 28 December 2026 because `facebook/flores` is gated, both languages are reported as not run with the server's answer, no figure is given, and the check exits 2; no mirror or successor edition is read in its place. Without `--network` it is reported as not run (network measurement); with `--network` alone, as not run (not requested). A passage that is a run of rows has been seen by any model trained on FLORES-200; a passage that is not has only been shown to differ from FLORES-200 as read, which is not evidence that it is unseen.

**Tier B, English.** No corpus is measured. SQuAD 2.0 dev is a public benchmark, so the English half's exposure to public text is 100 per cent by construction, and no corpus measurement changes that.

**Tier C.** Printed in every report: what this check cannot establish.

## What this does not prove

- It does not show that any model has or has not seen these items. That is a property of a model's training data. Finding out needs a memorisation probe run against a model, and no such probe is run here or claimed.
- It does not show the exam is uncontaminated. Every item is a public benchmark row (SQuAD 2.0 dev, Belebele test), so every score on the exam stays an upper bound on the model's ability, as the run manifest's `contamination_note` says.
- Tier B measures one corpus per language, the NCHLT speech transcripts. Belebele passages come from FLORES-200, which is public and widely redistributed; tier B2 measures overlap with it only when the datasets server serves it without an account. Overlap with Wikipedia, web crawls or any other corpus a model could have trained on is not measured.
- Zero near duplicates at 0.90 is a statement about that threshold and that token-set method. Paraphrases with different words are not detected.
- The holdout checks test the manifest's arithmetic and its agreement with the shipped files. They cannot test the held-back items themselves, which are not in this repository.
