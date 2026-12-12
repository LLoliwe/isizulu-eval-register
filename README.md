# isiZulu / isiXhosa evaluation register and harness

An open log of the data sources, evaluation harness and runs behind Pryntor's isiZulu language-model work. Everything here is small, reproducible on free compute, and labelled with what was verified and what was not.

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

That reads the dsfsi-anv NCHLT mirror through the Hugging Face datasets server and prints the unique transcript counts and the speaker counts behind the mirror duplication figures on the comparability audit page. It needs network access and nothing else. The archive counts on that page are produced by the range read described in `register/METHOD-nchlt-archive.md`, which is a recipe rather than a shipped script.

## Contents
- `eval/eval_harness.ipynb`: MTEB-style harness for the public isiZulu news-classification task. Known issue: its MTEB call fails on current `mteb` releases (API change); the baseline in the register was produced with a manual replica of the same encoder with the model revision pinned.
- `data_pull/data_pull.ipynb`: card-read and load checks for the public isiZulu / isiXhosa corpora, with licences.
- `register/DATA_REGISTER.md`: data sources, counts, licences, split checks.
- `register/RUN_REGISTER.md`: every run with model revision, data, settings, numbers and caveats, including runs that were later found invalid.
- `register/CROISSANT-NOTES.md`: what the Croissant files declare, the two defects that made a valid file return nothing, and how the loader check was run.

## Rules these runs follow
- A number appears only with its task, model path or revision, and date.
- A failed load or a wrong task name is an unverified result, not a zero.
- Baselines are labelled as baselines. Nothing here is a claim about a finished model.
- Free compute only. Public data only. No gated-data synthesis (the Swivuriso licence forbids TTS, voice cloning and synthesis; it is not used in any listed run).

Licences of the listed datasets and base models apply to anything derived from them; attribution is given in the registers.
