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
