# Data register (checked 6 Dec 2026)

| Dataset | What | Size seen | Licence as declared, and by whom |
|---|---|---|---|
| danielshaps/nchlt_speech_zul | isiZulu read speech with transcripts | train 41,871 / test 2,802 utterances | CC-BY-3.0 (uploader's card: declaration, rights holder not established) |
| nwu-ctext/isizulu_ner_corpus | isiZulu NER sentences (government text) | 10,956 rows | CC-BY-2.5-ZA (uploader's card: declaration, rights holder not established) |
| nwu-ctext/isixhosa_ner_corpus | isiXhosa NER sentences | 6,284 rows | CC-BY-2.5-ZA (uploader's card: declaration, rights holder not established) |
| isaacchung/isizulu-news | isiZulu news headlines (benchmark card) | 752 rows | see card (unclear; not used for training) |
| dsfsi/za-isizulu-siswati-news (4 CSVs) | isiZulu and siSwati news titles | 752 / 563 / 80 / 68 rows | CC-BY-SA-4.0 (DSFSI's own dataset, declared by the maker) |
| dsfsi-anv/za-african-next-voices (Swivuriso) | gated multilingual speech | 831 GB | CC-BY-4.0 (DSFSI's own dataset, declared by the maker), no TTS / voice cloning / synthesis; not used in any run here |
| google/fleurs (xh_za test) | isiXhosa read speech, eval only | 1,041 test utterances | CC-BY-4.0 (declared by Google, the maker) |

A licence cell records who made the statement, not only what it says. Where the statement is an uploader's or a redistributor's dataset card, it proves what that party declared and does not establish that the rights holder granted the licence, and the cell says so. Where the declarer is the organisation that made the data, the cell says that too. No row here rests on this repository's MIT licence.

## Checks
- NCHLT isiZulu speakers: 202 unique in train, 8 in test, overlap 0 (speaker-independent official split). Column list: audio, age, gender, speaker_id, duration, pdp_score, utterance_id, disfluency, text, typos, split.
- **NCHLT isiZulu prompts repeat, and the corpus authors say so themselves.** Barnard, Davel, van Heerden, de Wet and Badenhorst, "The NCHLT speech corpus of the South African languages", SLTU 2014, pp. 194-200, report "the high amount of word and prompt repetition, both across speakers, but also in some cases for a particular speaker", state that this is why their own recogniser accuracies are high, and name the cause: in the first collection phase "due to a software error, the recorded prompts only represented a very limited vocabulary as the same prompts were used for a number of recording sessions instead of a unique set of prompts being generated for each session." This is their caveat, not our finding.
- **How much duplication, measured on the official release** (`nchlt.speech.corpus.zul.zip`, SADiLAR item 49959109-d0b6-4900-9292-8493d0039206, CC BY 3.0), reading the train and test XML inside the archive without downloading the 4.36 GB: the test set is 8 speakers, IDs 500 to 507, 2,802 recordings, 2,131 distinct orthographic transcripts, 4.02 hours, so duplication inside the test set is 1.3 times. The train set is 202 speakers, 41,871 recordings, 11,686 distinct transcripts, 52.23 hours, duplication 3.6 times, with individual prompts repeated up to 43 times (that maximum is this register's own count from the same train XML as the 3.6 average and has not yet been re-derived by a second reader; the 3.6 average is reproduced by the pack). Whole corpus 210 speakers, 44,673 recordings, 56.25 hours, which matches Table 4 of SLTU 2014. Measured 12 December 2026.
- So row duplication is dead as an explanation of test-set inflation, where it is 1.3 times, and alive only as a property of the training pool. Split on unique text for training work.
- A previous version of this file claimed "20,000 streamed training rows contain only 1,362 unique transcripts". That figure was withdrawn on 12 December 2026: it had no sample or script behind it, and sampling the mirror it came from did not reproduce it. See `scripts/prompt_uniqueness.py`.

## Comparability: which NCHLT is this?

There are at least two public artefacts called NCHLT isiZulu with different splits, and nothing on either download page says which published numbers it is comparable to. A result reported on one is not comparable with a result reported on the other.

| Artefact | What it is | Speakers | Recordings | Distinct transcripts | Hours | Licence | Comparable to SLTU 2014 baselines? |
|---|---|---|---|---|---|---|---|
| Official SADiLAR release, `nchlt.speech.corpus.zul.zip` | The clean corpus the published baselines were measured on; train and test XML inside the archive | 210 total; 202 train, 8 test (IDs 500-507) | 44,673 total; 41,871 train, 2,802 test | 11,686 train, 2,131 test | 56.25 total; 52.23 train, 4.02 test | CC BY 3.0 | Yes |
| Hugging Face `dsfsi-anv/multilingual-nchlt-dataset`, config `zul` | The same audio under a different, undocumented split; speaker ids are prefixed rather than bare: the column reads zul_001 and the filenames carry nchlt_zul_001m_0001.wav, so the official numbering is recoverable by stripping the prefix, and the overlap finding below depends on exactly that | Not published; a 400-row sample of the test split shows ids of the form `zul_003` | 44,673 across the three splits | Not published | Not published | Declares CC-BY-4.0 | Not stated anywhere, and the split differs, so no by default |

Verified on the mirror directly on 12 December 2026: splits are 29,847 train, 6,881 validation, 7,945 test for config `zul`, and its columns are filename, speaker, text, audio, language, language_code, gender. The speaker column carries the prefixed form zul_001 and the filename carries nchlt_zul_001m_0001.wav, so the official numbering is recoverable from either by stripping the prefix and the recording suffix.

This table is meant to grow into a full comparability audit across isiZulu and isiXhosa corpora. Until it does, the honest statement is: a number quoted without saying which artefact and which split it came from is not a comparable number.
