# isiZulu / isiXhosa evaluation register and harness

An open log of the data sources, evaluation harness and runs behind Pryntor's isiZulu language-model work. Everything here is small, reproducible on free compute, and labelled with what was verified and what was not.

## Results in this repository

Three sets of artefacts, each in its own directory with a README saying what it is and what it does not prove.

- `exam/`, described in `exam/README.md` - the 800-item frozen exam (400 English from SQuAD 2.0 dev, 200 isiZulu and 200 isiXhosa from Belebele), the frozen responses, the run record with prompt hashes, and the baseline report. The item licences are CC BY-SA 4.0 and are set out in `exam/LICENCE-ITEMS.md`; they are not covered by this repository's MIT licence.
- `backtranslation/` - the mechanical back-translation audit of 184 paired-failure option sets, with its verdicts, its five raw run records, and a caveat that has to be read with them: a back-translation shows an option set still carries the same distinctions, and says nothing about whether the isiZulu reads naturally.
- `holdout/` - a manifest of the items held back, by count only. No item text and no item ids. **No difficulty band is published anywhere, because the source corpora carry no difficulty label.**
- `register/COMPARABILITY_AUDIT.md`, with its report form `register/NCHLT-COMPARABILITY-REPORT-2026-12-12.md` - the audit of the eleven official NCHLT speech corpora and the most-downloaded public mirror of them. It finds that between 65.1 and 98.5 per cent of each test split's distinct transcripts also occur in that language's training split, so a word error rate on these splits is not a measurement on unseen text; that equal hours are not equal evidence, since the Setswana and Tshivenda test sets hold 1,307 and 2,768 distinct transcripts at near-identical recording counts; and that the mirror places five of the eight official isiZulu test speakers in its training split. The report form adds the ranked figure and states plainly what the audit does and does not claim, including which rows independent parties have reproduced and which remain a single measurement.
- `register/SCORING-RUBRIC-v3.2-2026-12-23.md` - the scoring conventions the exam is scored under, in eight rules: two axes and never one number, the cross-tab as the result, no averaging across languages, the harness's own claims as testable claims, what a non-speaker can and cannot score, every figure with the sentence it came from, every figure with its corpus, and keyed orthographic variants. It is the document a second scorer is written from, which is what makes the baseline scorer reproducible by someone else.
- `register/measurements/` - the per-language measurement files behind the audit and the runs: `nchlt_split_overlap.json` (the cross-split overlap for all eleven languages), `nchlt_hours.json`, and `dg_nova3_zu96_2026-12-22.json`, the 22 December isiZulu ASR baseline scored against Deepgram nova-3 as an independent judge.

## Install and run

Nothing needs installing. Every script here uses the Python standard library only, on Python 3.9 or later, and needs no account and no key.

```
python3 scripts/nchlt_archive_counts.py --lang zul
```

That reads the official SADiLaR archive for one language by range request, without downloading the 4.7 GB file, and prints the speakers, recordings, distinct transcripts and hours for the train and test splits, with the item uuid, the bitstream id, the member path and the sha256 of the exact bytes read, plus the Table 4 check against Barnard et al., SLTU 2014. Run it for any of the eleven language codes in the script and you reproduce Table 1 of `register/COMPARABILITY_AUDIT.md`. It exits 2 rather than printing a number if the archive cannot be reached or does not reproduce its published totals.

The script fails rather than reporting a number when any of these is true: the archive cannot be reached, the server answers a range request with anything other than a 206, a split comes back with a different recording or transcript count from the published one, the two splits share a speaker id, a recording carries no usable text, or the totals do not match the paper's own Table 4 figure within three minutes. Its checker has a self test: `python3 scripts/nchlt_archive_counts.py --self-test` feeds it deliberately wrong splits and requires it to reject them, because a check that has never been shown to fail proves nothing.

The second script samples the mirror rather than the archives:

```
python3 scripts/prompt_uniqueness.py
```

That reads the dsfsi-anv NCHLT mirror through the Hugging Face datasets server and prints the unique transcript counts and the speaker counts behind the mirror duplication figures on the comparability audit page. It needs network access and nothing else. `register/METHOD-nchlt-archive.md` documents the same range read step by step for a reader who wants to do it by hand rather than run the script.

## Contents
- `data_pull/data_pull.ipynb`: card-read and load checks for the public isiZulu / isiXhosa corpora, with licences.
- `register/DATA_REGISTER.md`: data sources, counts, licences, split checks.
- `register/RUN_REGISTER.md`: every run with model revision, data, settings, numbers and caveats, including runs that were later found invalid.
- `register/CROISSANT-NOTES.md`: what the Croissant files declare, the two defects that made a valid file return nothing, and how the loader check was run.

## Earlier experiments

Kept in the repository as a record of the approach rather than as a working path.

- `eval/eval_harness.ipynb`: an MTEB-style harness for the public isiZulu news-classification task, written before the exam existed. Its MTEB call predates an API change in `mteb` and does not run on current releases, so it is not the path the register baseline used: that baseline came from a manual replica of the same encoder with the model revision pinned. The notebook is left as it was rather than patched, and the limitation is stated here rather than discovered later.

## Earlier experiments

Kept in the repository as a record of the approach rather than as a working path.

- `eval/eval_harness.ipynb`: an MTEB-style harness for the public isiZulu news-classification task, written before the exam existed. Its MTEB call predates an API change in `mteb` and does not run on current releases, so it is not the path the register baseline used: that baseline came from a manual replica of the same encoder with the model revision pinned. The notebook is left as it was rather than patched, and the limitation is stated here rather than discovered later.

## Rules these runs follow
- A number appears only with its task, model path or revision, and date.
- A failed load or a wrong task name is an unverified result, not a zero.
- Baselines are labelled as baselines. Nothing here is a claim about a finished model.
- Free compute only. Public data only. No gated-data synthesis (the Swivuriso licence forbids TTS, voice cloning and synthesis; it is not used in any listed run).

Licences of the listed datasets and base models apply to anything derived from them; attribution is given in the registers.
