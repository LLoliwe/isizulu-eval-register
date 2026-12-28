# Notes on the Croissant files

What a reader of `register/croissant.json` should know, and what the next person to touch a Croissant file here will hit.

## What the file declares

Four record sets:

- `exam_items_800`, 800 rows: the frozen exam, one row per item, read from `exam/items-800.jsonl`.
- `backtranslation_verdicts`, 184 rows: the back-translation verdicts, one row per paired option set, read from `register/measurements/croissant_backtranslation_rows.json`, which `scripts/croissant_rows.py` flattens from `backtranslation/verdicts.jsonl`.
- `nchlt-languages`, 11 rows: one per language in the NCHLT corpus, read from `register/measurements/croissant_languages_rows.json`.
- `nchlt-splits`, 22 rows: one per language and split (train and test), read from `register/measurements/croissant_splits_rows.json`.

The first two were in the file before this branch; what this branch changes is how they are declared, not what they contain (see below). The last two are what this branch adds, together with the two derived row files they read, which `scripts/croissant_rows.py` writes from `register/measurements/nchlt_hours.json` and `register/measurements/nchlt_split_overlap.json`. Every one of the 32 distributions is pinned with its sha256 and byte size, so the loader reads the exact bytes the register measured rather than whatever is at a branch tip.

## The two defects that made a valid-looking file return nothing

**One: `conformsTo` pointed at the wrong namespace.** The `@context` mapped `conformsTo` to `cr:conformsTo` instead of `dct:conformsTo`. The file validated and a JSON reader could see the property, but the loader could not tell which version of the specification it was reading, so it declined to read the data at all. A property that resolves to the wrong term is not a cosmetic problem: it is the difference between a file a tool understands and a file only a human can.

**Two: rows inside a wrapper object are not rows.** A `recordSet` whose `data` points at a JSON file reads that file as a root array. Our first version wrote `{"rows": [...]}`, which validated, produced the expected row count in a plain JSON reader, and returned zero rows to the loader. The row files are now written as root arrays, and only `scripts/croissant_rows.py` writes them, so the shape cannot drift by hand.

## Three more defects, found by pointing the loader at the file's own URLs

**Three: `data` on a `recordSet` is the rows, not a pointer to a file.** The two older record sets declared `"data": [{"@type": "cr:DataSource", "fileObject": {"@id": "#exam-items-800-jsonl"}}]`. In Croissant 1.1 a record set's `data` holds the records themselves, so the loader read that object as the first row, found its keys were `@type` and `fileObject` rather than the declared columns, and refused the whole file with `Line #0 doesn't have the expected columns`. Rows are linked to a file through each field's `source`, which is how the two NCHLT record sets are declared, and how all four are declared now.

**Four: a `blob` URL serves a page, not a file.** `contentUrl` pointed at `github.com/LLoliwe/isizulu-eval-register/blob/main/...`, which returns GitHub's HTML page: 170,012 bytes for `exam/items-800.jsonl`, against the 948,546 bytes the pin describes. The loader downloads the URL and checks the hash before reading, so it failed on the first file it touched with a sha256 mismatch. The four record-set files now carry `raw.githubusercontent.com` URLs pinned to a commit rather than to a branch, so the bytes the loader fetches are the bytes the pins describe and a moving branch cannot change them.

**Five: a nested object declared as text is a cast the loader cannot make.** Each verdict in `backtranslation/verdicts.jsonl` carries its model record as an object (`{"model_id": ..., "choice_zul": ..., "correct_eng": ...}`), and the record set declared that key as `sc:Text`. The cast raised `TypeError` before a row was returned, so the set returned nothing. The source file is untouched: `scripts/croissant_rows.py` now writes `register/measurements/croissant_backtranslation_rows.json`, one row per verdict with the model fields flattened into plain columns, and the record set reads that file the way the NCHLT sets read theirs.

## How this was checked

`mlcroissant` 1.1.1, reading from the URLs named in the file rather than from the local working tree, loads all four record sets and returns 1,017 rows: 800 from `exam_items_800`, 184 from `backtranslation_verdicts`, 11 from `nchlt-languages` and 22 from `nchlt-splits`. Each count equals the rows declared: 800 lines in `exam/items-800.jsonl`, 184 lines in `backtranslation/verdicts.jsonl` and 184 rows in the flattened file, 11 objects in the languages row file, 22 in the splits row file. That check is the one that counts, because it is the one that uses the same path a downstream reader would use.

A validator passing is not that check. The file validated with no errors while returning nothing, twice, and it validated with every one of the defects above in place.

## What a loader sees on `main`

The `@context` on `main` carries only `@language`, `@vocab`, `conformsTo`, `cr`, `dct` and `sc`, with no `cr:` term mappings. `recordSet` therefore expands to `schema.org/recordSet`, not `cr:recordSet`, and `mlcroissant` 1.1.1 loads `main`'s file with zero record sets: no error, no warning beyond the recommended-property ones, and nothing to read. A reader who points a loader at `main` gets an empty dataset and no signal that anything is missing. The expanded context on this branch is what makes the record sets visible at all, and it is why the defects above could be found.

## Text cells come back as bytes, and that is the loader, not the dataset

Read with `mlcroissant` 1.1.1, every text cell is `bytes`: `row['nchlt-languages/language']` is `b'afr'`, not `'afr'`. Numbers are typed correctly, so the file looks half-right and a consumer filtering or joining on a language code silently matches nothing.

The cause is the library. Its own type table maps schema.org Text to bytes:

    # mlcroissant/_src/core/data_types.py
    DataType.TEXT: bytes,
    DataType.URL: bytes,

So this is a property of `mlcroissant` 1.1.1, not of this dataset. Three file-side variants were tried and all return bytes: the JSON rows file as it stands, the same file with `dataType` written as the full IRI `https://schema.org/Text`, and a CSV rows file with `encodingFormat: text/csv`. No `dataType` or `encodingFormat` in a Croissant file changes the cast, because the cast happens after the read.

The consumer fix is one line:

    language = row['nchlt-languages/language'].decode('utf-8') if isinstance(row['nchlt-languages/language'], bytes) else row['nchlt-languages/language']

Nothing in the file was changed for this. When a loader release stops mapping Text to bytes, the decode becomes a no-op rather than a break.

## One quantity, one answer

The two recordSets read the same transcript counts from two different files: `nchlt-languages.test_transcripts` and `.train_transcripts` come from `nchlt_split_overlap.json`, while `nchlt-splits.distinct_transcripts` comes from `nchlt_hours.json`. One edit to one source could therefore produce a file whose two recordSets disagree about the same quantity, and it would still validate, still load, and still return the same rows.

`scripts/croissant_rows.py` now checks the two files against each other before it writes anything, and exits without writing if they disagree:

    the two source files disagree about the same transcript counts, so the two recordSets would contradict each other. Nothing was written.
      zul test: hours says 2132, overlap says 2131

Verified both ways: a perturbed copy of one source stops the generator and leaves the rows files untouched, and the unperturbed sources regenerate the committed rows byte for byte.
