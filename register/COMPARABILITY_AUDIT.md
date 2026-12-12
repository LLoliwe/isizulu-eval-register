# Comparability audit: NCHLT isiZulu and isiXhosa

Measured 12 December 2026. Every number below carries the file it came from and the method used to count it, so a reader can re-derive it without trusting this page.

## What this is, and what it is not

The authors of the NCHLT corpus documented in 2014 that prompt repetition inflated their recognition accuracies and that the numbers had not yet been validated on unrelated speech (Barnard, Davel, van Heerden, de Wet and Badenhorst, SLTU 2014, sections 5 and 7). This page is not a discovery about the corpus and does not claim to be.

It is an audit of what each public artifact called "NCHLT isiZulu" or "NCHLT isiXhosa" can support, and whether results reported on one can be compared with results reported on another. The audit found that the most reachable download re-splits the recordings so that most of the official held-out speakers appear in its training split, which makes results reported on the two artifacts incomparable.

## Method

Official artifacts. The corpus archives are large (4.68 GB for isiZulu, 5.01 GB for isiXhosa) and the transcription files are small. Instead of downloading an archive, range-read its last 3,000,000 bytes (12,000,000 for isiXhosa, whose central directory is larger than 3 MB), parse the ZIP64 central directory records to locate the transcription entries, then range-read only those local file entries and inflate them with zlib. This works from any machine with curl and Python and takes seconds. The archive answered a few dozen requests and then refused connections for several minutes at a time, so requests are spaced; a refusal is retried, not worked around.

Counts, per transcription file: speakers = distinct `<speaker id="...">` elements; recordings = `<recording ...>` elements; distinct transcripts = distinct `<orth>` text values after stripping whitespace; hours = sum of the `duration` attributes divided by 3600. Duplication is recordings divided by distinct transcripts, so 3.6 means the average transcript appears 3.6 times.

Mirror artifacts. Row counts and per-column statistics were read from the Hugging Face datasets-server statistics endpoint for the dataset `dsfsi-anv/multilingual-nchlt-dataset`, pinned at revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6`, last modified 6 January 2026.

## Table 1: isiZulu

| Artifact | Speakers | Recordings | Distinct transcripts | Hours | Licence as declared | Comparable to |
|---|---|---|---|---|---|---|
| Official `nchlt.speech.corpus.zul.zip`, `transcriptions/nchlt_zul.trn.xml` | 202 | 41,871 | 11,686 | 52.23 | CC BY 3.0 (`LICENSE.txt`) | Baselines trained on the corpus |
| Official `nchlt.speech.corpus.zul.zip`, `transcriptions/nchlt_zul.tst.xml` | 8 (IDs 500-507) | 2,802 | 2,131 | 4.02 | CC BY 3.0 (`LICENSE.txt`) | The WER/CER numbers published with the corpus in 2014 |
| Mirror `zul` train | 143 | 29,847 | 9,853 (derived) | 38.20 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `zul` validation | 33 | 6,881 | 3,759 (derived) | 8.54 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `zul` test | 34 | 7,945 | 4,791 (derived) | 9.51 (derived) | CC-BY-4.0 | Nothing published |

"Derived" means the figure comes from the official XML restricted to that split's speakers, not from the mirror's own statistics, which do not expose distinct-text counts or total duration.

Totals: we measure 210 speakers, 44,673 recordings and 56.25 hours; Table 4 of SLTU 2014 gives 210 speakers and 56:14. The difference is under a minute and sits inside the rounding of the per-file durations, since our two splits are 52.23 and 4.02 hours.

## Table 2: isiXhosa

| Artifact | Speakers | Recordings | Distinct transcripts | Hours | Licence as declared | Comparable to |
|---|---|---|---|---|---|---|
| Official `nchlt.speech.corpus.xho.zip`, `nchlt_xho/transcriptions/nchlt_xho.trn.xml` | 201 | 43,881 | 14,883 | 53.15 | CC BY 3.0 (`nchlt_xho/LICENSE.txt`) | Baselines trained on the corpus |
| Official `nchlt.speech.corpus.xho.zip`, `nchlt_xho/transcriptions/nchlt_xho.tst.xml` | 8 (IDs 500-507) | 2,770 | 2,066 | 3.11 | CC BY 3.0 (`nchlt_xho/LICENSE.txt`) | The WER/CER numbers published with the corpus in 2014 |
| Mirror `xho` train | 14 (IDs 001-021) | 4,173 | not measured | not measured | CC-BY-4.0 | Nothing published |
| Mirror `xho` validation | 3 (IDs 002, 003, 017) | 1,167 | not measured | not measured | CC-BY-4.0 | Nothing published |
| Mirror `xho` test | 6 (IDs 006, 011, 013, 018, 022, 023) | 1,833 | not measured | not measured | CC-BY-4.0 | Nothing published |

Totals: 209 speakers, 46,651 recordings, 56.26 hours, against 209 speakers and 56:15 in Table 4 of SLTU 2014. The isiXhosa archive nests its files under an `nchlt_xho/` prefix, unlike the isiZulu archive, which is worth knowing before writing a script that assumes one layout.

## Findings

1. The official evaluation sets are small. isiZulu: 8 speakers, 2,802 recordings, 2,131 distinct transcripts, 4.02 hours. isiXhosa: 8 speakers, 2,770 recordings, 2,066 distinct transcripts, 3.11 hours. Both README files state that test-suite speaker identifiers are 500 to 507. Whatever the 56-hour corpus size suggests, any number reported against the corpus's own test set rests on that.

2. The mirror is consistent with a pure re-split of the same recordings, with no counter-evidence found. Three checks support that and none settles it:
   - Per-speaker recording counts match the official XML for all 210 isiZulu speakers, zero mismatches.
   - The first 3,200 mirror filenames pulled are all present in the official training XML, zero missing.
   - Full filename-set equality across all 44,673 rows was not completed: the datasets-server rate-limited at 3,200 rows. That is the check that would settle it, and it is a bounded job, not a hard one.
   - A stored-byte comparison was attempted and is not usable as evidence either way. Hashing the audio the datasets-server serves gave 20 mismatches in 20 files against the `md5sum` attributes in the XML, because that endpoint serves a converted audio stream rather than the bytes held in the parquet. Comparing stored bytes requires reading the `audio` column out of the parquet files directly.

3. The re-split leaks the official held-out speakers into training, and this does not depend on any of the above. Five of the eight official isiZulu test speakers (500, 501, 502, 503, 506) sit in the mirror's train split, speaker 504 sits in its validation split, and only 505 and 507 sit in its test split, which is 34 speakers. Anyone training on the mirror's train split has already seen five of the eight speakers the published baselines held out. Nothing on the dataset page states this. The finding rests on speaker identifiers alone.

4. The licence declaration does not match the corpus. `LICENSE.txt` and `README.txt` in both archives state CC BY 3.0. The mirror declares CC-BY-4.0. Both permit commercial use with attribution, so this is a provenance defect rather than a blocker, but it is the first thing a reviewer with legal training notices.

5. The mirror's name, size and contents disagree. Its display name is "NCHLT Auxiliary Speech Corpus", and the auxiliary corpus is by definition the data left out of the clean release; for isiZulu its contents match the clean corpus exactly at speaker level. Its card declares a size category of 1M to 10M rows, while the frontmatter's own per-split counts sum to 440,738 rows across all eleven languages. A user cannot tell from the page which corpus they have or how big it is.

6. The isiXhosa side of the mirror is a fragment, not a corpus. It holds 23 speakers (IDs 001-023, all from the training range), 7,173 rows across the three splits, and no official test speaker at all. Evaluating on it is speaker-contaminated by construction, and comparing it with the isiZulu config compares 23 speakers against 210.

7. A previously published claim in this register is withdrawn. Earlier text said that 20,000 streamed training rows contained only 1,362 unique transcripts. Measured now: the official isiZulu training set has 41,871 recordings and 11,686 distinct transcripts, and the official test set has 2,802 recordings and 2,131 distinct transcripts. The 20,000/1,362 figure matches neither artifact and should not be cited.

## What a reader can reproduce, in about an hour

1. Download `nchlt.speech.corpus.zul.zip` from the SADiLaR item "NCHLT isiZulu Speech Corpus" (public, no account, CC BY 3.0).
2. Open `transcriptions/nchlt_zul.tst.xml`. Count `<speaker>` elements: 8, IDs 500-507. Count `<recording>` elements: 2,802. Count distinct `<orth>` values: 2,131.
3. Open `transcriptions/nchlt_zul.trn.xml`. Count speakers: 202. Count recordings: 41,871. Count distinct `<orth>` values: 11,686. The most repeated transcript in this file appears 43 times.
4. Read `README.txt` for the test-suite speaker convention and `LICENSE.txt` for the licence.
5. Compare with the Hugging Face mirror's `zul` test split at the pinned revision, which reports 34 speakers and 7,945 rows, and check which of its speaker IDs fall in 500-507.

If the download is unwanted, the range-read method above reaches the same XMLs without pulling the audio.

## Not verified

- Full filename-set equality between the mirror and the official XML, and stored-byte equality of the audio. Both are bounded jobs and neither is done. The mirror claim is therefore stated as consistent with a re-split, not as established.
- Whether any individual published paper used the official 8-speaker split or a re-split. This page measures the artifacts, not the papers.
- The other nine NCHLT languages. Each is a separate archive of roughly 4.6 GB and the same server was refusing connections in bursts during the audit window. The method is identical and the audit extends one archive at a time.

## Sources

- Barnard, Davel, van Heerden, de Wet and Badenhorst, "The NCHLT Speech Corpus of the South African languages", SLTU 2014. Section 4 describes the 8-speaker test set; Table 4 gives per-language totals; sections 5 and 7 report that repetition inflated the accuracies.
- SADiLaR item "NCHLT isiZulu Speech Corpus", `nchlt.speech.corpus.zul.zip`, 4,683,189,802 bytes, bitstream `5c4d5c3f-b0af-4c9a-81ed-f62601666020`.
- SADiLaR item "NCHLT isiXhosa Speech Corpus", `nchlt.speech.corpus.xho.zip`, 5,013,413,061 bytes, bitstream `9e5423b8-1482-4e58-a588-1062bd7914e8`.
- Hugging Face dataset `dsfsi-anv/multilingual-nchlt-dataset`, revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6`, configs `zul` and `xho`, splits `train`, `validation`, `test`.

Maintained by Pryntor. Corrections welcome as issues; a corrected number replaces this one rather than sitting beside it.
