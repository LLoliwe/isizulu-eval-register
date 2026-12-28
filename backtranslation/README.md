# Mechanical back-translation of the 184 paired-failure option sets, 15 Dec 2026

**Status: published.** These files are in a public repository. The 184 items audited here are rows of the AfriMMLU isiZulu test split, which is Apache-2.0 and public, and `verdicts.jsonl` gives each one's `item_index` into that split, so the selection can be rebuilt from the public split. Nothing private is disclosed by publishing them.

Question: of the 184 items in `flagged-eng-right-zul-wrong.v0.jsonl`, which ones have option sets that are
actually broken, and which are faithful renderings the model simply failed?

## Method, and what it is not
1. For each item, the four isiZulu options were sent to `google/gemini-3.8-flash` alone, with no sight of the
   English options, with the instruction to translate each into English, one per line.
2. Each back-translated option was matched to the four English options by a deterministic score: 0.6 x token-set
   F1 plus 0.4 x character-trigram Jaccard. The best of the 24 possible assignments was taken.
3. An item is FAITHFUL only if every matched pair scores at least 0.35 and the gold letter's isiZulu option maps
   back to the English gold option. Otherwise it is BROKEN-OPTION-SET.
4. Every item keeps its raw back-translation, its per-pair scores and the mapping it was judged on, in
   `verdicts.jsonl`, so any verdict can be rechecked without this lane.

**A mechanical back-translation shows that an option set still carries the same distinctions. It says nothing
about whether the isiZulu reads naturally, and it is not a first-language judgement.** A "faithful" verdict here
means the model failed on an item whose options were not visibly broken, not that the item is good.

## Counts at the stated threshold (0.35)
- faithful: 138
- broken-option-set: 46
- items whose gold option does not map back to the English gold option: 2 (indices 141 and 492)

The split moves with the threshold, so the number to quote is a band:
| threshold | faithful | broken |
| --- | --- | --- |
| 0.35 | 138 | 46 |
| 0.30 | 144 | 40 |
| 0.25 | 152 | 32 |
| 0.20 | 159 | 25 |

## Two checks that can fail, and what they showed
- All 31 items whose option sets are byte-identical across the two languages come out faithful. The matcher does
  not simply pass everything: 46 items fail it.
- The lowest band mixes two kinds of failure that the score cannot separate. Index 118 is a real defect: the
  isiZulu set says "Cities" where the English says "Suburbs". Index 100 is a matcher artefact: "money" against
  "a currency" is the same meaning with no shared token. So the 46 is an upper bound on broken option sets, and
  the 20 items scoring below 0.15 are the strongest candidates for a reader to open first.

## Found broken without any translation
- Numerals that changed value: 353 (0.90% became 0%), 354 (34% became 30%), 379 (30% became 3000%),
  330 (690 million became 690 billion, and 6.9 billion lost its unit).
- Duplicated options: 150, 330, 385.
That is 7 items broken on their face before back-translation enters.

## Files
- `verdicts.jsonl` - one row per item: verdict, scores, mapping, raw back-translations, English options.
- `verdicts.csv` - the same verdicts without the text, for sorting.
- Back-translation run records, one row per request: `bt-gemini-3.8-flash.jsonl`, `bt2` to `bt5.jsonl`.
Model: google/gemini-3.8-flash, temperature 0, via OpenRouter. Spend for this job: 2.426 USD of the sprint
credit (key usage 1.942 before, 4.368 after; remaining 45.632 of 50.00). The estimate given before starting was
five to ten cents, so the actual is roughly 25 times the estimate: the retry runs that re-translated items
whose replies did not come back as four lines account for most of it.

`flagged-eng-right-zul-wrong.v0.jsonl`, the input to this audit, is not in this repository. It is rebuilt from the public AfriMMLU isiZulu test split by keeping the items a model answered correctly in English and wrongly in isiZulu; `item_index` in `verdicts.jsonl` is the row index into that split.
