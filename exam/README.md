# The 800-item frozen exam

Four files, and one paragraph on what they do not prove.

| File | What it is |
|---|---|
| `items-800.jsonl` | The frozen exam, 800 items, one JSON object per line. 400 English (SQuAD 2.0 dev), 200 isiZulu and 200 isiXhosa (Belebele). Fields: `id`, `lang`, `suite`, `type`, `question`, `sources`, `gold`, `licence`. |
| `responses-800.jsonl` | One row per item: the model's answer as it came back, keyed by `id`. This is the frozen response set the scores below were computed from. |
| `report-20261214.json` | Scores for that response set under this register's scorer, per axis, with the confidence interval and the floor for each. |
| `run-manifest-20261214.json` | The run record: model, endpoint, prompt version and the sha256 of each prompt template, so a rerun uses the same wording. |

The exam has three axes and they are not the same task. English is extractive question answering over a passage, with 200 answerable and 200 unanswerable items. isiZulu and isiXhosa are four-option multiple choice from a passage. A single composite number hides that, which is why the report gives one kappa per axis.

Why the mix: SQuAD 2.0 dev is what supplies the unanswerable items, which the refusal axis needs, and Belebele is what supplies parallel reading-comprehension items in isiZulu and isiXhosa at this size. The three axes are different tasks, so the report gives a kappa per axis, and its single composite is labelled as a summary of those rather than a score in its own right.

## What this does not prove

- 800 items is a small exam. A difference of a few points between two models on one axis is inside the noise, and the report's interval says so.
- The scores are one model's, on one run, on one day. They are a baseline another run has to beat, not a ranking of models.
- One scorer produced them. A second scorer written independently from the stated conventions has not yet been run over this set.
- No human adjudicated any item. Where the scorer and a reader would disagree, nothing here records that.
- The isiZulu and isiXhosa items are translations of English questions. A low score on them measures competence at translated items, not competence at isiZulu.
- **Difficulty is not recorded, because the source corpora carry no difficulty label.** There is no easy/hard band on any item, and none is claimed here. Counts by language, suite, type and gold letter are given in `holdout/MANIFEST.md`; a difficulty band is not available and is not invented.

Licences for the items are in `LICENCE-ITEMS.md` and are not the repository's MIT licence.
