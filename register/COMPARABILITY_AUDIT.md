# Comparability audit: the NCHLT speech corpora

Measured 12 December 2026. Every number below carries the file it came from and the method used to count it, so a reader can re-derive it without trusting this page.

## What this is, and what it is not

The authors of the NCHLT corpus documented in 2014 that prompt repetition inflated their recognition accuracies and that the numbers had not yet been validated on unrelated speech (Barnard, Davel, van Heerden, de Wet and Badenhorst, SLTU 2014, sections 5 and 7). This page is not a discovery about the corpus and does not claim to be.

It is an audit of what each public artifact called "NCHLT" can support, and whether results reported on one can be compared with results reported on another. Two findings came out of it. Within a language, the most reachable download re-splits the recordings so that most of the official held-out speakers appear in its training split. Across languages, the corpus is balanced on hours of audio and not on information, so equal-sized test sets measure very different amounts of distinct material.

## Method

Official artifacts. The archives are 4.6 to 5.0 GB each and the transcription files are under 20 MB together. Instead of downloading an archive, range-read its last 12,000,000 bytes, parse the ZIP64 central directory records to locate the transcription entries, then range-read only those local file entries and inflate them with zlib. This works from any machine with curl and Python and takes seconds per language. A companion method note records the four traps: the central directory is not always small enough for a 3 MB tail, the layout differs between languages (isiZulu at the archive root, isiXhosa and the others under their own prefix), the central directory record's last two 4-byte fields are external attributes then local header offset, and the server refuses in bursts that present as TLS resets rather than 429s.

Counts, per transcription file: speakers = distinct `<speaker id="...">` elements; recordings = `<recording ...>` elements; distinct transcripts = distinct `<orth>` text values after stripping whitespace; hours = sum of the `duration` attributes divided by 3600. Duplication is recordings divided by distinct transcripts, so 2.2 means the average transcript appears 2.2 times. The independent reproduction of three rows on 12 December 2026 used the same definitions for speakers and recordings, and for distinct transcripts it trimmed outer whitespace and collapsed internal whitespace runs to a single space, with no case folding and no punctuation changes. This lane's recorded convention says only that whitespace is stripped and does not record whether internal runs were collapsed, so the two conventions agree on the three counts but the difference was not tested for; a reader re-deriving these figures should state which convention they used.

Mirror artifacts. Row counts and per-column statistics were read from the Hugging Face datasets-server statistics endpoint for the dataset `dsfsi-anv/multilingual-nchlt-dataset`, pinned at revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6`, last modified 6 January 2026.

## Table 1: the eleven official archives

Every row measured from that language's own archive. "Table 4" is the total hours and speaker count printed in Barnard et al., SLTU 2014, given here as the check that the extraction worked.

| Language | Train speakers | Train recordings | Train distinct | Train hours | Train dup | Test recordings | Test distinct | Test hours | Test dup | Total speakers | Total hours | Table 4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| isiZulu | 202 | 41,871 | 11,686 | 52.23 | 3.6 | 2,802 | 2,131 | 4.02 | 1.3 | 210 | 56.25 | 56:14 |
| isiXhosa | 201 | 43,881 | 14,883 | 53.15 | 2.9 | 2,770 | 2,066 | 3.11 | 1.3 | 209 | 56.26 | 56:15 |
| isiNdebele | 140 | 39,415 | 14,470 | 51.58 | 2.7 | 3,108 | 2,922 | 4.66 | 1.1 | 148 | 56.24 | 56:14 |
| siSwati | 189 | 40,708 | 13,606 | 53.00 | 3.0 | 2,794 | 2,459 | 3.24 | 1.1 | 197 | 56.24 | 56:14 |
| Afrikaans | 202 | 63,131 | 12,295 | 53.70 | 5.1 | 3,002 | 2,513 | 2.66 | 1.2 | 210 | 56.36 | 56:22 |
| English | 202 | 74,180 | 10,020 | 54.19 | 7.4 | 3,232 | 2,904 | 2.24 | 1.1 | 210 | 56.43 | 56:25 |
| Sepedi | 202 | 56,284 | 17,028 | 53.41 | 3.3 | 2,829 | 2,321 | 2.92 | 1.2 | 210 | 56.33 | 56:19 |
| Sesotho | 202 | 54,817 | 13,383 | 53.78 | 4.1 | 2,722 | 1,889 | 2.54 | 1.4 | 210 | 56.32 | 56:19 |
| Setswana | 202 | 55,515 | 15,402 | 53.56 | 3.6 | 2,889 | 1,307 | 2.76 | 2.2 | 210 | 56.32 | 56:19 |
| Tshivenda | 200 | 46,943 | 17,967 | 53.15 | 2.6 | 2,805 | 2,768 | 3.13 | 1.0 | 208 | 56.28 | 56:16 |
| Xitsonga | 190 | 44,924 | 13,840 | 52.66 | 3.2 | 2,905 | 2,658 | 3.61 | 1.1 | 198 | 56.27 | 56:16 |

Every row reproduces Table 4 within about a minute, which sits inside the rounding of the per-file durations. A language that comes back far off those totals means the extraction is wrong, not the corpus.

All eleven rows were measured by one lane, from the eleven archives, on 12 December 2026. Four of their test splits have since been independently reproduced, by two parties working separately, from the official SADiLaR archives without using this lane's code: each range read the ZIP central directories, extracted only the test XML members, and checked each against its stored CRC32. What those parties reproduced is the test split counts, speakers, recordings and distinct transcripts, for those four rows. Nothing on the training side was re-derived by either party: every training speaker count, training recording count, distinct training transcript count and training hour figure on this page remains one lane's measurement, and so does every mirror figure. The first party reproduced isiZulu, release https://hdl.handle.net/20.500.12185/275, bitstream 5c4d5c3f-b0af-4c9a-81ed-f62601666020, member transcriptions/nchlt_zul.tst.xml, 8 test speakers, 2,802 test recordings, 2,131 distinct transcripts; isiXhosa, release https://hdl.handle.net/20.500.12185/279, bitstream 9e5423b8-1482-4e58-a588-1062bd7914e8, member nchlt_xho/transcriptions/nchlt_xho.tst.xml, 8, 2,770, 2,066; and siSwati, release https://hdl.handle.net/20.500.12185/271, bitstream 9e966e2f-42f1-41ec-8ceb-025d0d02ff45, member nchlt_ssw/transcriptions/nchlt_ssw.tst.xml, 8, 2,794, 2,459. It read revision 177365e2 of this page, which predates the eleven row version, and its counts come from its own XML reads rather than from any published row, so that reproduction is a check against the archive and not a comparison against this text. The second party, an independent QA reviewer working over the register, reproduced isiZulu, isiXhosa and Setswana from the same archives. Setswana matters most, because two findings below rest on its 1,307 distinct test transcripts, and it is no longer a single lane figure. isiZulu and isiXhosa were each reproduced twice, by both parties working separately, which is a stronger check than a fifth row would be. These handles are release citations: they identify the corpus a reader should open, and they are not verification of the bitstreams, of the train and test speaker separation, or of any figure on this page. Each handle was resolved by this lane on 12 December 2026 and lands on the item named beside it; the siSwati handle timed out when the reproducing party checked it and resolved for this lane, so a reader who finds it slow should retry rather than conclude it is dead. The remaining seven rows are still one lane only. What was reproduced is the test split counts of four rows in Table 1. Everything else here, including all of Table 2, is this lane's own measurement. Neither party makes a claim about train and test speaker overlap, and the split overlap and licence findings were not reproduced at all, so the leak described below remains unreproduced by anyone but this lane.

Every archive also states in its README that test-suite speaker identifiers are 500 to 507. All eleven test sets are therefore eight speakers.

## Table 2: the mirror

No script in this repository produces this table. It was read from the Hugging Face datasets-server on the date stated, and the steps to re-derive it by hand are under "What a reader can reproduce" below. Treat every figure here as a dated read of an external service, not as output of shipped code.

| Artifact | Speakers | Recordings | Distinct transcripts | Hours | Licence as declared | Comparable to |
|---|---|---|---|---|---|---|
| Official `zul` train, `transcriptions/nchlt_zul.trn.xml` | 202 | 41,871 | 11,686 | 52.23 | CC BY 3.0 | Baselines trained on the corpus |
| Official `zul` test, `transcriptions/nchlt_zul.tst.xml` | 8 (500-507) | 2,802 | 2,131 | 4.02 | CC BY 3.0 | The word error rate and phone accuracy the 2014 paper reports; it does not report a character error rate, so no character error rate is comparable to it |
| Mirror `zul` train | 143 | 29,847 | 9,853 (derived) | 38.20 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `zul` validation | 33 | 6,881 | 3,759 (derived) | 8.54 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `zul` test | 34 | 7,945 | 4,791 (derived) | 9.51 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `xho` train | 14 (001-021) | 4,173 | 1,012 (derived) | 3.75 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `xho` validation | 3 (002, 003, 017) | 1,167 | 619 (derived) | 1.21 (derived) | CC-BY-4.0 | Nothing published |
| Mirror `xho` test | 6 (006, 011, 013, 018, 022, 023) | 1,833 | not measured | not measured | CC-BY-4.0 | Nothing published |

"Derived" means the figure comes from the official XML restricted to that split's speakers, not from the mirror's own statistics, which do not expose distinct-text counts or total duration.

## Table 5: what the mirror actually holds, per language

No script in this repository produces this table. It was read from the Hugging Face datasets-server on the date stated, and the steps to re-derive it by hand are under "What a reader can reproduce" below. Treat every figure here as a dated read of an external service, not as output of shipped code.

Row counts read from the dataset's own size endpoint at the pinned revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6` on 12 December 2026, compared with the official recording totals in Table 1. This is the completeness check the page was missing, and it is the strongest single statement in the audit: for three of the eleven languages the mirror is not a re-split at all.

| Language | Official recordings | Mirror rows, all splits | Share | What the mirror is |
|---|---|---|---|---|
| isiZulu | 44,673 | 44,673 | 100.0 per cent | Complete |
| isiXhosa | 46,651 | 7,173 | 15.4 per cent | A fragment |
| isiNdebele | 42,523 | 6,624 | 15.6 per cent | A fragment |
| siSwati | 43,502 | 43,502 | 100.0 per cent | Complete |
| Afrikaans | 66,133 | 66,133 | 100.0 per cent | Complete |
| English | 77,412 | no config | 0 per cent | Absent |
| Sepedi | 59,113 | 59,113 | 100.0 per cent | Complete |
| Sesotho | 57,539 | 57,539 | 100.0 per cent | Complete |
| Setswana | 58,404 | 58,404 | 100.0 per cent | Complete |
| Tshivenda | 49,748 | 49,748 | 100.0 per cent | Complete |
| Xitsonga | 47,829 | 47,829 | 100.0 per cent | Complete |

Seven languages are complete, two are fragments holding about fifteen per cent of the corpus, and English has no config at all. The isiNdebele fragment was not on this page until this check: the page reported the isiXhosa one and missed a slightly larger one beside it, which is the argument for running a completeness check across all eleven rather than looking at the languages that happened to come up.

## Table 6: how much of each test split the training split has already read

| language | test transcripts | train transcripts | in both splits | share of test | share of test hours | shared at 5+ words |
|---|---|---|---|---|---|---|
| isiZulu | 2131 | 11686 | 1754 | 82.3% | 83.5% | 0 of 9 |
| isiXhosa | 2066 | 14883 | 1444 | 69.9% | 75.7% | 0 of 4 |
| isiNdebele | 2922 | 14470 | 2199 | 75.3% | 72.7% | 249 of 351 |
| siSwati | 2459 | 13606 | 2257 | 91.8% | 92.2% | 87 of 97 |
| Afrikaans | 2513 | 12295 | 2465 | 98.1% | 98.2% | 0 of 0 |
| English | 2904 | 10020 | 2861 | 98.5% | 98.4% | 103 of 109 |
| Sepedi | 2321 | 17028 | 2053 | 88.5% | 87.0% | 2038 of 2296 |
| Sesotho | 1889 | 13383 | 1690 | 89.5% | 90.8% | 1577 of 1762 |
| Setswana | 1307 | 15402 | 851 | 65.1% | 79.9% | 765 of 1202 |
| Tshivenda | 2768 | 17967 | 2257 | 81.5% | 81.4% | 2210 of 2703 |
| Xitsonga | 2658 | 13840 | 2490 | 93.7% | 93.4% | 2254 of 2387 |

Measured on 12 December 2026 by `scripts/split_overlap.py`, which reads both splits of each official archive, collapses whitespace and case, and compares the transcript strings. The measurement is published with its per-language record in `register/measurements/nchlt_split_overlap.json`. It verifies its own loader against the published split counts before reporting, and its `--self-test` injects a duplicate and requires the detector to fire, so it is a check that has been shown to fail.

What it measures, and what it does not. It counts transcript strings that appear in both splits. It does not count duplicate audio: two speakers reading the same prompt produce the same text and different recordings, and this tool cannot tell those from a genuinely repeated recording, so nothing here should be read as an audio-duplicate claim. What it does establish is that between 65.1 and 98.5 per cent of each test split's distinct transcripts, and between 72.7 and 98.4 per cent of its test hours, also occur in that language's training split. The corpora are built on a shared prompt list, so this is a property of the corpus rather than a defect in the split, but it is still the reason a word error rate on these test sets is not a measurement on unseen text: for most languages, most of the sentences have been read before, by a different speaker. Much of that overlap is short: no Afrikaans test transcript is five words or more and only four of isiXhosa's 2,131 are, so in those languages the shared strings are four-word prompts rather than running text, which is why Table 6's last column separates the two cases.

Speaker disjointness does not see this, which is why the split is described as speaker-disjoint and not as clean. The last column separates the two phenomena: in isiZulu and isiXhosa almost every test utterance is three or four words long and none of the few longer ones is shared, while in Sepedi, Sesotho, Xitsonga and Tshivenda the overlap extends to the long utterances, where memorisation would matter most.

## Findings

1. Equal hours are not equal evidence. The corpus is balanced to about 56 hours per language, and on that measure the eleven are near-identical: 56.24 to 56.43 hours, a spread of 0.3 per cent. On distinct transcripts they are not close. Training pools run from 10,020 in English to 17,967 in Tshivenda, the top 79.3 per cent above the bottom. Test pools run from 1,307 in Setswana to 2,922 in isiNdebele, the top 123.6 per cent above the bottom, and test duplication runs from 1.0 to 2.2.

2. Two papers can describe the same-sized test set and measure very different things. Setswana has 2,889 test recordings and Tshivenda 2,805, within 3 per cent of each other. Their distinct-transcript pools are 1,307 and 2,768: the second is 111.8 per cent more than the first, a ratio of 2.12. A comparison that reports speakers or recordings and not distinct transcripts is comparing different things.

3. Repetition is not a low-resource problem. English, the best-resourced language in the set, has the highest training duplication at 7.4 and the fewest distinct training transcripts at 10,020. The two least repetitive training sets are Tshivenda at 2.6 and isiNdebele at 2.7.

4. Cross-split transcript overlap is the number nobody reports, and it is larger than duplication. Test-set duplication, the number of times a test set repeats each transcript internally, runs from 1.0 in Tshivenda to 2.2 in Setswana. The larger figure is how much of the test split also occurs in training: from 65.1 per cent of Setswana's distinct test transcripts to 98.5 per cent of English's, with a share of test hours between 72.7 and 98.4 per cent. So a model does not have to memorise a test string to have read it: for most of these languages the training split already contains the sentence, spoken by someone else. Table 6 carries the eleven rows. The two numbers answer different questions and only the second one is about unseen text.

5. The official evaluation sets are small. Eight speakers in every language, between 2.24 and 4.66 hours of audio, between 1,307 and 2,922 distinct transcripts. Whatever the 56-hour corpus size suggests, a number reported against a corpus test set rests on that.

6. The mirror is consistent with a pure re-split of the same recordings, with no counter-evidence found. One check supports that and none settles it: per-speaker recording counts match the official XML for all 210 isiZulu speakers with zero mismatches. Filename-set equality across all 44,673 rows was never established: the datasets-server rate-limited the pull at 3,200 rows, and a 7 per cent sample with nothing missing is not a set comparison, so it is not counted as support here. A stored-byte comparison was attempted and is not usable as evidence either way, because the datasets-server serves a converted audio stream rather than the bytes held in the parquet: 20 of 20 hashes differed from the XML's `md5sum` attributes.

7. The re-split leaks the official held-out speakers into training, and this does not depend on any of the above. Five of the eight official isiZulu test speakers (500, 501, 502, 503, 506) sit in the mirror's train split, speaker 504 sits in its validation split, and only 505 and 507 appear in its test split, and that test split holds 34 speakers in total. Anyone training on the mirror's train split has already seen five of the eight speakers the published baselines held out. Nothing on the dataset page states this. The finding rests on speaker identifiers alone.

8. The licence declaration does not match the corpus. `LICENSE.txt` and `README.txt` in the archives state CC BY 3.0. The mirror declares CC-BY-4.0. Both permit commercial use with attribution, so this is a provenance defect rather than a blocker.

9. The mirror's name, size and contents disagree. Its display name is "NCHLT Auxiliary Speech Corpus", and the auxiliary corpus is by definition the data left out of the clean release; for isiZulu its contents match the clean corpus exactly at speaker level. Its card declares a size category of 1M to 10M rows, while its own frontmatter's per-split counts sum to 440,738 rows across ten configs. There are eleven languages in the official corpus and ten configs here: English has no config in the mirror, so any cross language total on this page is over ten of the eleven.

10. The isiXhosa side of the mirror is a fragment, not a corpus, and it is not even a clean re-split. It holds 23 speakers (IDs 001-023, all from the training range), 7,173 rows across the three splits, and no official test speaker at all. Its train and validation splits match the official XML exactly per speaker, but its test split holds 187 of speaker 023's 354 recordings, so one speaker is partially present and that split cannot be derived from the official XML at all. Evaluating on this config is speaker-contaminated by construction, and comparing it with the isiZulu config compares 23 speakers against 210. The official corpus has the same weakness one level down, so speaker separation is not the protection it looks like: 69.9 per cent of the official isiXhosa test transcripts already occur in the official isiXhosa training split (Table 6).

11. A previously published claim in this register is withdrawn. Earlier text said that 20,000 streamed training rows contained only 1,362 unique transcripts. Measured now, the official isiZulu training set has 41,871 recordings and 11,686 distinct transcripts, and the test set 2,802 recordings and 2,131 distinct transcripts. The 20,000/1,362 figure matches neither artifact and should not be cited.

## What a reader can reproduce, in about an hour

1. Open the SADiLaR item for a language (identifiers in Sources) and download its zip. No account is needed and the licence is CC BY 3.0.
2. Open the `.tst.xml` file in its transcriptions directory. Count `<speaker>` elements (8, IDs 500-507), `<recording>` elements, and distinct `<orth>` values. Compare with Table 1.
3. Open the `.trn.xml` file and do the same.
4. Read `README.txt` for the 500-507 test convention and `LICENSE.txt` for the licence.
5. For the mirror finding, compare the mirror's `zul` test split at the pinned revision (34 speakers, 7,945 rows) against the official test speaker range, and check which of its speaker IDs fall in 500-507.

The range-read method above reaches the same XMLs without pulling the audio.

## Not verified

- Independent reproduction. Four rows, isiZulu, isiXhosa, siSwati and Setswana, have been independently reproduced by two separate parties from the official archives, by range reads and CRC32 checks, without using our code, and they match this page. The other seven rows come from one lane's measurement only. The split-overlap and licence findings have not been reproduced at all, so the leak remains unreproduced.
- Full filename-set equality between the mirror and the official XML, and stored-byte equality of the audio. Both are bounded jobs and neither is done. The mirror claim is therefore stated as consistent with a re-split, not as established.
- Whether any individual published paper used the official 8-speaker split or a re-split. This page measures the artifacts, not the papers.
- The mirror's isiXhosa distinct-transcript and hours figures, which its statistics endpoint does not expose.

## Sources

SADiLaR item identifiers for the eleven archives. The corpus release records are dated 8 July 2014, which is the release record date and not the date of any measurement on this page; every figure here was measured on 12 December 2026. Zip bytes were read on 12 December 2026 from each item's bundle metadata and bitstream record through the repository API, not from the download.

| Language | Item uuid | Zip bytes |
|---|---|---|
| Afrikaans | 2bf723bc-7420-439e-a55d-833e10b0c776 | 4,841,810,323 |
| English | d944b028-6a86-4edf-a7d9-7f5e21544a41 | 4,801,371,331 |
| Sepedi | 711cdda3-20a9-4fa2-86f0-b5ff391e12ae | 4,606,487,018 |
| Sesotho | 2b719bf1-a1cb-4e83-a2ad-e30cf77549a2 | 5,015,044,724 |
| Setswana | c090a203-9341-4879-a77b-8dbb2851aaf9 | 5,147,538,851 |
| Siswati | 20724a9d-5fef-4aff-8ca6-824e249697bb | 4,675,934,111 |
| Tshivenda | 06a6df23-fd00-4c95-b696-c5d99b564e88 | 4,724,571,913 |
| Xitsonga | 5a6587ad-3067-49ff-bf2a-05ab171f4807 | 4,748,770,206 |
| isiNdebele | 7069f7b4-eadb-4029-b71b-5ea59f6ee825 | 4,669,151,540 |
| isiXhosa | aef88952-9682-4b3a-a4cb-f25166729179 | 5,013,413,061 |
| isiZulu | 49959109-d0b6-4900-9292-8493d0039206 | 4,683,189,802 |

- Barnard, Davel, van Heerden, de Wet and Badenhorst, "The NCHLT Speech Corpus of the South African languages", SLTU 2014. Section 4 describes the 8-speaker test set; Table 4 gives per-language totals; sections 5 and 7 report that repetition inflated the accuracies.
- Hugging Face dataset `dsfsi-anv/multilingual-nchlt-dataset`, revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6`, configs `zul` and `xho`, splits `train`, `validation`, `test`.

Maintained by Pryntor. Corrections welcome as issues; a corrected number replaces this one rather than sitting beside it.
