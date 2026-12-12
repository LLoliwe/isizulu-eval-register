# Notes on the Croissant files

What a reader of `register/croissant.json` should know, and what the next person to touch a Croissant file here will hit.

## What the file declares

Two record sets:

- `nchlt-languages`, 11 rows: one per language in the NCHLT corpus, read from `register/measurements/nchlt_hours.json`.
- `nchlt-splits`, 22 rows: one per language and split (train and test), read from `register/measurements/nchlt_split_overlap.json`.

33 rows in total. Both measurement files are committed, are named in the file's `distribution` list, and each is pinned with its sha256 and byte size. Every one of the 14 distributions is pinned the same way, so the loader reads the exact bytes the register measured rather than whatever is at a branch tip.

## The two defects that made a valid-looking file return nothing

**One: `conformsTo` pointed at the wrong namespace.** The `@context` mapped `conformsTo` to `cr:conformsTo` instead of `dct:conformsTo`. The file validated and a JSON reader could see the property, but the loader could not tell which version of the specification it was reading, so it declined to read the data at all. A property that resolves to the wrong term is not a cosmetic problem: it is the difference between a file a tool understands and a file only a human can.

**Two: rows inside a wrapper object are not rows.** A `recordSet` whose `data` points at a JSON file reads that file as a root array. Our first version wrote `{"rows": [...]}`, which validated, produced the expected row count in a plain JSON reader, and returned zero rows to the loader. The row files are now written as root arrays, and only `scripts/croissant_rows.py` writes them, so the shape cannot drift by hand.

## How this was checked

`mlcroissant` 1.1.1, reading from the pinned URLs in the file rather than from the local working tree, returns 33 rows: 11 from `nchlt-languages` and 22 from `nchlt-splits`. Rows out equals rows in. That check is the one that counts, because it is the one that uses the same path a downstream reader would use.

A validator passing is not that check. The file validated with no errors while returning nothing, twice.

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

The two recordSets read the same transcript counts from two different files: `nchlt-languages.test_transcripts` and `.train_transcripts` come from `nchlt_split_overlap.json`, while `nchlt-splits.distinct_transcripts` comes from `nchlt_hours.json`. One edit to one source could therefore produce a file whose two recordSets disagree about the same quantity, and it would still validate, still load, and still return 33 rows.

`scripts/croissant_rows.py` now checks the two files against each other before it writes anything, and exits without writing if they disagree:

    the two source files disagree about the same transcript counts, so the two recordSets would contradict each other. Nothing was written.
      zul test: hours says 2132, overlap says 2131

Verified both ways: a perturbed copy of one source stops the generator and leaves the rows files untouched, and the unperturbed sources regenerate the committed rows byte for byte.
