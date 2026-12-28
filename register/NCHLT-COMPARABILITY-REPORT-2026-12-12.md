# The NCHLT comparability audit: report

Measured 12 December 2026. This is the report version of `register/COMPARABILITY_AUDIT.md`, which carries the full tables, the per-language records and the sources. It adds the ranked figure and a short framing, and it states plainly what the audit does and does not claim.

## What this is, and what it is not

Speech and language results in African languages are routinely reported as word error rates on the test splits of the NCHLT corpora, and those splits are described as speaker-disjoint. Speaker disjointness is true. It does not answer the question a reader has, which is whether the sentences in the test split were already seen in training.

This audit measures that directly, for all eleven official archives and for the most-downloaded public mirror of the corpus. Two findings come out of it. Within a language, between 65.1 and 98.5 per cent of each test split's distinct transcripts also occur in that language's training split. Across languages, the corpus is balanced on hours of audio and not on information, so equal-sized test sets measure very different amounts of distinct material.

The authors of the corpus documented the first of these mechanisms in 2014: prompt repetition inflated their recognition accuracies and the numbers had not been validated on unrelated speech (Barnard, Davel, van Heerden, de Wet and Badenhorst, SLTU 2014, sections 5 and 7). **This audit is not a discovery about the corpus and does not claim to be.** What it does is measure the mechanism across all eleven languages, quantify it, and check whether a public mirror of the corpus preserves it.

## Method

### Reading the archives without downloading the audio

Each archive is a ZIP64 file of 4.6 to 5.1 GB, and the transcription files inside it are under 20 MB together. Instead of downloading an archive, the method range-reads its last 12,000,000 bytes, parses the ZIP64 central directory records to locate the transcription entries, then range-reads only those local entries and inflates them with zlib. It runs from any machine with a shell and a Python interpreter, in seconds per language.

Four traps had to be handled and are recorded in a companion method note: the central directory is not always small enough for a 3 MB tail; the internal layout differs between languages, with isiZulu at the archive root and isiXhosa and the others under their own prefix; the central directory record's last two four-byte fields are external attributes followed by the local header offset; and the server refuses bursts of range requests in a way that presents as TLS resets rather than as rate limiting.

### Definitions

Speakers are distinct speaker identifiers in the transcription file. Recordings are the count of audio elements. Distinct transcripts are the distinct text values after stripping whitespace. Hours are the sum of the duration attributes divided by 3,600. Duplication is recordings divided by distinct transcripts.

The definitions are stated because the reproduction record depends on them. An independent party reproduced three rows using the same definitions for speakers and recordings and a slightly different whitespace convention for distinct transcripts: it trimmed outer whitespace and collapsed internal runs, with no case folding and no punctuation changes. The two conventions agree on the counts, but the difference was not tested for, so a reader re-deriving these figures should state which convention they used.

### Measuring cross-split overlap

For each language the method reads both splits and compares transcript strings after collapsing whitespace and case. Three quantities are reported: the share of distinct test transcripts that also occur in the training split; the share of test seconds affected, which is the figure that matters for a word error rate because a leaked hour counts as an hour whatever the words are; and the number of shared transcripts of five words or more, which separates short prompt strings from running text.

What the measure does not do is distinguish duplicate audio from the same prompt read by two speakers. Two speakers reading the same sentence produce the same text and different recordings, and this tool cannot tell those from a genuinely repeated recording. Nothing here should be read as an audio-duplicate claim.

### Self-verification

A check that shares a fault with the thing it measures is not a check. The extraction script compares every count it builds against the published split totals and exits with status 2 rather than printing a number if they do not reproduce. The overlap script verifies its own loader the same way, and its `--self-test` mode injects a duplicate into synthetic splits and requires the detector to find it, because a detector that has never been shown to fire is decoration.

### The mirror

The public mirror is `dsfsi-anv/multilingual-nchlt-dataset` on Hugging Face, compiled by a university research group to make benchmarking easier. It is the version most people reach first. Row counts and per-column statistics were read from the datasets-server statistics endpoint at revision `54a88c9a52e275e5e9d609f17ff504a3a2eb0ab6`, last modified 6 January 2026, rather than from the dataset card. Speaker identifiers in each mirror split were compared against the official test speaker range of 500 to 507. That comparison rests on identifiers alone and does not depend on the overlap measurement.

## The figure: how much of each test split the training split has already read

The same eleven measurements, ranked from the lowest overlap to the highest. "Share of test" is the share of distinct test transcripts that also occur in that language's training split; "share of hours" is the share of test audio duration they account for; the last column counts shared transcripts of five words or more, which separates short prompt strings from running text.

| Rank | Language | Share of test | Share of hours | Shared at 5+ words |
|---|---|---|---|---|
| 1 | Setswana | 65.1% | 79.9% | 765 of 1,202 |
| 2 | isiXhosa | 69.9% | 75.7% | 0 of 4 |
| 3 | isiNdebele | 75.3% | 72.7% | 249 of 351 |
| 4 | Tshivenda | 81.5% | 81.4% | 2,210 of 2,703 |
| 5 | isiZulu | 82.3% | 83.5% | 0 of 9 |
| 6 | Sepedi | 88.5% | 87.0% | 2,038 of 2,296 |
| 7 | Sesotho | 89.5% | 90.8% | 1,577 of 1,762 |
| 8 | siSwati | 91.8% | 92.2% | 87 of 97 |
| 9 | Xitsonga | 93.7% | 93.4% | 2,254 of 2,387 |
| 10 | Afrikaans | 98.1% | 98.2% | 0 of 0 |
| 11 | English | 98.5% | 98.4% | 103 of 109 |

The ranking is not the whole finding. In isiZulu and isiXhosa almost every test utterance is three or four words long and none of the few longer ones is shared, so the overlap there is short prompt strings. In Sepedi, Sesotho, Xitsonga and Tshivenda the overlap extends to the long utterances, which is where memorisation would matter most. A single aggregate figure across the eleven languages would hide that difference, which is why the last column is reported.

## Findings

1. **Equal hours are not equal evidence.** The corpus is balanced to about 56 hours per language, and on that measure the eleven are near-identical: 56.24 to 56.43 hours, a spread of 0.3 per cent. On distinct transcripts they are not close. Training pools run from 10,020 in English to 17,967 in Tshivenda, the top 79.3 per cent above the bottom. Test pools run from 1,307 in Setswana to 2,922 in isiNdebele, the top 123.6 per cent above the bottom, and test duplication runs from 1.0 to 2.2.

2. **Two papers can describe the same-sized test set and measure very different things.** Setswana has 2,889 test recordings and Tshivenda 2,805, within 3 per cent of each other. Their distinct-transcript pools are 1,307 and 2,768: the second is 111.8 per cent more than the first, a ratio of 2.12. A comparison that reports speakers or recordings and not distinct transcripts is comparing different things.

3. **Repetition is not a low-resource problem.** English, the best-resourced language in the set, has the highest training duplication at 7.4 and the fewest distinct training transcripts at 10,020. The two least repetitive training sets are Tshivenda at 2.6 and isiNdebele at 2.7.

4. **Cross-split transcript overlap is the number nobody reports, and it is larger than duplication.** Test-set duplication runs from 1.0 in Tshivenda to 2.2 in Setswana. The larger figure is how much of the test split also occurs in training: from 65.1 per cent of Setswana's distinct test transcripts to 98.5 per cent of English's, with a share of test hours between 72.7 and 98.4 per cent. A model does not have to memorise a test string to have read it: for most of these languages the training split already contains the sentence, spoken by someone else.

5. **The official evaluation sets are small.** Eight speakers in every language, between 2.24 and 4.66 hours of audio, between 1,307 and 2,922 distinct transcripts. Whatever the 56-hour corpus size suggests, a number reported against a corpus test set rests on that.

6. **The mirror is consistent with a pure re-split of the same recordings, with no counter-evidence found.** One check supports that and none settles it: per-speaker recording counts match the official XML for all 210 isiZulu speakers with zero mismatches. Filename-set equality across all 44,673 rows was never established, because the statistics endpoint rate-limited the pull at 3,200 rows, and a 7 per cent sample with nothing missing is not a set comparison. A stored-byte comparison was attempted and is not usable as evidence either way, because the endpoint serves a converted audio stream rather than the bytes held in the parquet: 20 of 20 hashes differed from the XML's `md5sum` attributes.

7. **The re-split leaks the official held-out speakers into training, and this does not depend on any of the above.** Five of the eight official isiZulu test speakers (500, 501, 502, 503, 506) sit in the mirror's train split, speaker 504 sits in its validation split, and only 505 and 507 appear in its test split, which holds 34 speakers in total. Anyone training on the mirror's train split has already seen five of the eight speakers the published baselines held out. Nothing on the dataset page states this.

8. **The licence declaration does not match the corpus.** `LICENSE.txt` and `README.txt` in the archives state CC BY 3.0. The mirror declares CC-BY-4.0. Both permit commercial use with attribution, so this is a provenance defect rather than a blocker.

9. **The mirror's name, size and contents disagree.** Its display name is "NCHLT Auxiliary Speech Corpus", and the auxiliary corpus is by definition the data left out of the clean release; for isiZulu its contents match the clean corpus exactly at speaker level. Its card declares a size category of 1M to 10M rows, while its own frontmatter's per-split counts sum to 440,738 rows across ten configs. There are eleven languages in the official corpus and ten configs here: English has no config in the mirror, so any cross-language total is over ten of the eleven.

10. **The isiXhosa side of the mirror is a fragment, not a corpus, and it is not even a clean re-split.** It holds 23 speakers (IDs 001-023, all from the training range), 7,173 rows across the three splits, and no official test speaker at all. Its train and validation splits match the official XML exactly per speaker, but its test split holds 187 of speaker 023's 354 recordings, so one speaker is partially present and that split cannot be derived from the official XML at all. The official corpus has the same weakness one level down, so speaker separation is not the protection it looks like: 69.9 per cent of the official isiXhosa test transcripts already occur in the official isiXhosa training split.

11. **A previously published claim in this register is withdrawn.** Earlier text said that 20,000 streamed training rows contained only 1,362 unique transcripts. Measured against the archive, the official isiZulu training set has 41,871 recordings and 11,686 distinct transcripts, and the test set 2,802 recordings and 2,131 distinct transcripts. The 20,000 and 1,362 figures match neither artifact and should not be cited.

## Related work

Two literatures meet here: work on leakage and contamination in machine learning evaluation, and work on evaluation for African languages.

Kapoor and Narayanan (2023) survey leakage across seventeen fields and find it in every one of the 294 affected papers they examine, with a taxonomy that runs from data collection through preprocessing and modelling to evaluation. Sainz et al. (2023) argue that contamination has to be measured for each benchmark rather than assumed, because a contaminated model's score overestimates its ability and the error then propagates into published conclusions. Lee et al. (2022) show that deduplicating training data reduces train-test overlap, which affects more than 4 per cent of the validation sets they examine, and that models trained on deduplicated data emit memorised text ten times less often.

All three treat the leak as text that recurs in a training corpus. The leak measured here is different in kind and invisible to those tools. In a read-speech corpus the test and training splits can share no speaker, no recording and no audio, and still contain the same sentences, because the corpus is built on a fixed prompt list and every prompt was read by several speakers. A text-level deduplication would find nothing to remove, since the strings are supposed to repeat across speakers. What is needed is a measurement of cross-split overlap reported beside the score.

On the African side, Masakhane (Orife et al., 2020) established a community model of open, participatory research that produced much of the data and many of the benchmarks now in use. IrokoBench (Adelani et al., 2025) is a recent example of the direction of travel, a benchmark for African languages evaluated on ten open and four proprietary models. Belebele (Bandarkar et al., 2024) supplies the parallel reading-comprehension items the companion exam draws on. The growth is real, and it has outpaced the audit of the corpora underneath: a benchmark is only as good as the claim that its test material was unseen, and that claim is rarely measured.

On provenance, Longpre et al. (2024) audit 1,858 text datasets and find licence omission above 70 per cent and licence error above 50 per cent on popular hosting sites. The mirror findings here are the same class of defect at a finer grain, in the structure of a split rather than in the licence field: a declared licence that differs from the archive's, a name that describes a different corpus, and a size category two orders of magnitude away from the row counts.

## What a reader can reproduce, in about an hour

1. Open the SADiLaR item for a language (identifiers in `register/COMPARABILITY_AUDIT.md`) and download its zip. No account is needed and the licence is CC BY 3.0.
2. Open the `.tst.xml` file in its transcriptions directory. Count `<speaker>` elements (8, IDs 500-507), `<recording>` elements, and distinct `<orth>` values.
3. Open the `.trn.xml` file and do the same.
4. Read `README.txt` for the 500-507 test convention and `LICENSE.txt` for the licence.
5. For the mirror finding, compare the mirror's `zul` test split at the pinned revision (34 speakers, 7,945 rows) against the official test speaker range, and check which of its speaker IDs fall in 500-507.

The range-read method reaches the same XMLs without pulling the audio, and `scripts/split_overlap.py` reproduces the overlap table with `--self-test` available to show the detector firing.

## What this does and does not claim

It claims that the eleven official test splits share between 65.1 and 98.5 per cent of their distinct transcripts with their own training splits, measured on 12 December 2026 with the method above; that the official sets are eight speakers and 2.24 to 4.66 hours each; and that the named mirror is consistent with a re-split that places five of the eight official isiZulu test speakers in its training split.

It does not claim that any published paper used the mirror, or that any particular reported result is inflated: it measures the artifacts, not the papers. It does not claim duplicate audio, since the measure counts transcript strings. It does not claim the mirror is anything other than consistent with a re-split, because filename-set and stored-byte equality were not established. It does not claim the corpus is defective: the prompt repetition is a property of how the corpus was built, documented by its authors in 2014, and the finding is that a word error rate on these splits is not a measurement on unseen text, not that the corpus should not be used.

On reproduction: the test-split counts of four rows (isiZulu, isiXhosa, siSwati, Setswana) have been independently reproduced by two parties working separately from the official archives, without this repository's code. The other seven rows, every training-side figure, every mirror figure, and the split-overlap and licence findings remain a single measurement and have not been reproduced by anyone else. That is stated here rather than left for a reader to discover.
