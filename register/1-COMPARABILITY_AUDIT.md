# Comparability audit: NCHLT isiZulu and isiXhosa

Measured 12 December 2026. Every number below carries the file it came from and the method used to count it, so a reader can re-derive it without trusting this page.

## What this is, and what it is not

The authors of the NCHLT corpus documented in 2014 that prompt repetition inflated their recognition accuracies and that the numbers had not yet been validated on unrelated speech (Barnard, Davel, van Heerden, de Wet and Badenhorst, SLTU 2014, sections 5 and 7). This page is not a discovery about the corpus and does not claim to be.

It is an audit of what each public artifact called "NCHLT isiZulu" or "NCHLT isiXhosa" can support, and whether results reported on one can be compared with results reported on another. The audit found that they cannot, and that the most reachable download leaks the official held-out speakers into its training split.

## Method

Official artifacts. The corpus archives are large (4.68 GB for isiZulu, 5.01 GB for isiXhosa) and the transcription files are small. Instead of downloading an archive, range-read its last 3,000,000 bytes, parse the ZIP64 central directory records to locate the transcription entries, then range-read only those local file entries and inflate them with zlib. This works from any machine with curl and Python and takes seconds.

Counts, per transcription file: speakers = distinct `<speaker id="...">` elements; recordings = `<recording ...>` elements; distinct transcripts = distinct `<orth>` text values after stripping whitespace; hours = sum of the `duration` attributes divided by 3600.

Mirror artifacts. Row counts and per-column statistics were read from the Hugging Face datasets-server statistics endpoint for the dataset `dsfsi-anv/multilingual-nchlt-dataset`, configs `zul` and `xho`, splits `train`, `validation` and `test`.

Cross-check. Per-speaker recording counts in the mirror were compared with the official XML for all 210 isiZulu speakers. There were zero mismatches, so the mirror holds the same recordings under a different split. Per-split distinct-transcript counts for the mirror rows are therefore derived from the official XML, restricted to that split's speakers.

## Table 1: isiZulu

| Artifact | Speakers | Recordings | Distinct transcripts | Hours | Licence as declared | Comparable to |
|---|---|---|---|---|---|---|
| Official `nchlt.speech.corpus.zul.zip`, `transcriptions/nchlt_zul.trn.xml` | 202 | 41,871 | 11,686 | 52.23 | CC BY 3.0 (`LICENSE.txt`) | Baselines trained on the corpus |
| Official `nchlt.speech.corpus.zul.zip`, `transcriptions/nchlt_zul.tst.xml` | 8 (IDs 500-507) | 2,802 | 2,131 | 4.02 | CC BY 3.0 (`LICENSE.txt`) | The WER/CER numbers published with the corpus in 2014 |
| Mirror `dsfsi-anv/multilingual-nchlt-dataset`, `zul` train | 143 | 29,847 | 9,853 | 38.20 | CC-BY-4.0 | Nothing published |
| Mirror `zul` validation | 33 | 6,881 | 3,759 | 8.54 | CC-BY-4.0 | Nothing published |
| Mirror `zul` test | 34 | 7,945 | 4,791 | 9.51 | CC-BY-4.0 | Nothing published |

Totals agree with the corpus paper: 210 speakers, 44,673 recordings, 56.25 hours, against 210 speakers and 56:14 in Table 4 of SLTU 2014.

## Table 2: isiXhosa

| Artifact | Speakers | Recordings | Distinct transcripts | Hours | Licence as declared | Comparable to |
|---|---|---|---|---|---|---|
| Official `nchlt.speech.corpus.xho.zip` | 209 (documented, not measured) | not measured | not measured | 56:15 (documented) | CC BY 3.0 | Baselines published with the corpus |
| Mirror `dsfsi-anv/multilingual-nchlt-dataset`, `xho` train | 14 (IDs 001-021) | 4,173 | not measured | not measured | CC-BY-4.0 | Nothing published |
| Mirror `xho` validation | 3 (IDs 002, 003, 017) | 1,167 | not measured | not measured | CC-BY-4.0 | Nothing published |
| Mirror `xho` test | 6 (IDs 006, 011, 013, 018, 022, 023) | 1,833 | not measured | not measured | CC-BY-4.0 | Nothing published |

The official isiXhosa row is documented from Table 4 of SLTU 2014, not measured here, because the archive was unreachable during the audit window (see "Not verified").

## Findings

1. The official isiZulu evaluation set is 8 speakers, 2,802 recordings, 2,131 distinct transcripts and 4.02 hours of audio. Whatever the 56-hour corpus size suggests, any number reported against the corpus's own test set rests on that. `README.txt` states the test-suite speaker identifiers are 500 to 507.

2. The mirror is the same recordings as the official release, re-split by speaker. This is measured, not inferred: per-speaker counts match the official XML for all 210 speakers with zero mismatches.

3. The re-split leaks the official held-out speakers into training. Five of the eight official test speakers (500, 501, 502, 503, 506) sit in the mirror's train split, speaker 504 sits in its validation split, and only 505 and 507 sit in its test split. Anyone training on the mirror's train split has already seen five of the eight speakers the published baselines held out, and anyone evaluating on the mirror's test split is scoring 34 speakers of which 2 are the official ones. Nothing on the dataset page states this.

4. The licence declaration does not match the corpus. `LICENSE.txt` and `README.txt` in the archive state CC BY 3.0. The mirror declares CC-BY-4.0. Both permit commercial use with attribution, so this is a provenance defect rather than a blocker, but it is the first thing a reviewer with legal training notices.

5. The mirror's name and contents disagree. Its display name is "NCHLT Auxiliary Speech Corpus", and the auxiliary corpus is by definition the data that was left out of the clean release. For isiZulu its contents match the clean corpus exactly, speaker by speaker and recording by recording. A user cannot tell from the page which corpus they have.

6. The isiXhosa side of the mirror is a fragment, not a corpus. It holds 23 speakers (IDs 001-023, all from the training range), 7,173 rows across the three splits, and no official test speaker at all. Evaluating on it is speaker-contaminated by construction, and comparing it with the isiZulu config compares 23 speakers against 210.

7. A previously published claim in this register is withdrawn. Earlier text said that 20,000 streamed training rows contained only 1,362 unique transcripts. Measured now: the official training set has 41,871 recordings and 11,686 distinct transcripts (duplication 3.6 times, with individual prompts repeated up to 43 times), and the official test set has 2,802 recordings and 2,131 distinct transcripts (duplication 1.3 times). The 20,000/1,362 figure matches neither artifact and should not be cited.

## What a reader can reproduce, in about an hour

1. Download `nchlt.speech.corpus.zul.zip` from the SADiLaR item "NCHLT isiZulu Speech Corpus" (public, no account, CC BY 3.0).
2. Open `transcriptions/nchlt_zul.tst.xml`. Count `<speaker>` elements: 8, IDs 500-507. Count `<recording>` elements: 2,802. Count distinct `<orth>` values: 2,131.
3. Open `transcriptions/nchlt_zul.trn.xml`. Count speakers: 202. Count recordings: 41,871. Count distinct `<orth>` values: 11,686.
4. Read `README.txt` for the test-suite speaker convention and `LICENSE.txt` for the licence.
5. Compare with the Hugging Face mirror's `zul` test split, which reports 34 speakers and 7,945 rows, and check which of its speaker IDs fall in 500-507.

If the download is unwanted, the range-read method in "Method" reaches the same XMLs without pulling the audio.

## Not verified

- The isiXhosa official XML counts. The archive at `repo.sadilar.org` (bitstream `9e5423b8-1482-4e58-a588-1062bd7914e8`, 5,013,413,061 bytes) reset TLS connections on every range request during the audit window, including from offset zero, after a number of successful requests earlier in the session. The isiXhosa row in Table 2 is therefore documented from SLTU 2014 and labelled as such.
- The other nine NCHLT languages. Each is a separate archive of roughly 4.6 GB, and the same server was refusing requests at the end of the window. The method is identical and the audit extends one archive at a time.
- Whether any individual published paper used the official 8-speaker split or a re-split. This page measures the artifacts, not the papers.

## Sources

- Barnard, Davel, van Heerden, de Wet and Badenhorst, "The NCHLT Speech Corpus of the South African languages", SLTU 2014. Section 4 describes the 8-speaker test set; Table 4 gives per-language totals; sections 5 and 7 report that repetition inflated the accuracies.
- SADiLaR item "NCHLT isiZulu Speech Corpus", `nchlt.speech.corpus.zul.zip`, 4,683,189,802 bytes, bitstream `5c4d5c3f-b0af-4c9a-81ed-f62601666020`.
- SADiLaR item "NCHLT isiXhosa Speech Corpus", `nchlt.speech.corpus.xho.zip`, 5,013,413,061 bytes, bitstream `9e5423b8-1482-4e58-a588-1062bd7914e8`.
- Hugging Face dataset `dsfsi-anv/multilingual-nchlt-dataset`, configs `zul` and `xho`, splits `train`, `validation`, `test`.

Maintained by Pryntor. Corrections welcome as issues; a corrected number replaces this one rather than sitting beside it.
