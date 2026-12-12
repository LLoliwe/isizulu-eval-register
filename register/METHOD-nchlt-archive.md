# Method note: reading an NCHLT archive without downloading it

Written 12 December 2026 while auditing the NCHLT speech corpora. It exists because four things cost me repeated attempts and will cost them to the next person, including me in a month.

## What this is for

Each language archive is 4.6 to 5.0 GB. The files that carry every number in the comparability audit are the two transcription XMLs, under 10 MB together. This recipe reads only those.

## Recipe

1. Get the archive's bitstream id from the SADiLaR item page and its total size from a HEAD request (`content-length`).
2. Range-read the last 12,000,000 bytes.
3. Parse the ZIP64 central directory records (`PK\x01\x02`, 46 bytes each) out of that tail.
4. For the entries you want, take the compressed size, uncompressed size and local header offset from the record, reading the ZIP64 extra field (header id 1) for any field that is `0xFFFFFFFF` in the base record. In that extra field the values appear in this order, and only the ones that overflowed: uncompressed size, compressed size, local header offset, disk number.
5. Range-read the 30-byte local header at the offset, read its name and extra lengths, then range-read `offset + 30 + name_len + extra_len` for `compressed_size` bytes.
6. Inflate with `zlib.decompress(raw, -15)` when the method is 8, or use the bytes directly when it is 0.

## Four walls

**Wall 1: the central directory is not always small enough for a 3 MB tail.** The isiZulu archive's fits inside 3 MB. The isiXhosa archive's is 5,927,911 bytes, so a 3 MB tail lands in the middle of it, the entry you want is not there, and the parse returns nothing. It looks like a corrupt archive. Use 12 MB, or read the ZIP64 end-of-central-directory record at the very end (`PK\x06\x06`) for `cd_size` and `cd_offset` and fetch exactly that range.

**Wall 2: the layouts differ between languages.** isiZulu stores entries at the archive root: `transcriptions/nchlt_zul.tst.xml`, `README.txt`, `LICENSE.txt`. isiXhosa nests everything under its own prefix: `nchlt_xho/transcriptions/nchlt_xho.tst.xml`, `nchlt_xho/README.txt`. Match on the suffix (`.tst.xml`, `.trn.xml`, `README.txt`) and never on a leading directory name.

**Wall 3: the field order in the central directory record.** The 46-byte record ends with a 4-byte external attributes field and then a 4-byte local header offset. Using the wrong index returns a plausible number that points at a different file's local header; the bytes you then decompress start with `PK\x03\x04` and you conclude the archive is malformed. Unpack the whole record into named fields rather than indexing it.

**Wall 4: the server refuses in bursts.** `repo.sadilar.org` starts resetting TLS connections after a few dozen requests in a session, including 1 KB range requests and API calls, so it looks like an IP block rather than throttling. It clears after roughly a minute of quiet. Space requests 3 to 5 seconds apart, retry after 10 to 12, and expect one language per quiet spell.

## Counts, and what they mean

Per transcription file: speakers = distinct `<speaker id>` elements; recordings = `<recording>` elements; distinct transcripts = distinct `<orth>` text values after stripping whitespace; hours = the sum of the `duration` attributes divided by 3600; duplication = recordings divided by distinct transcripts.

Every archive checked so far reproduces the totals in Table 4 of Barnard et al., SLTU 2014, within a minute: isiZulu 210 speakers and 56.25 hours against 56:14, isiXhosa 209 and 56.26 against 56:15, isiNdebele 148 and 56.24 against 56:14. That agreement is the sanity check that the extraction worked; if a language comes back far off those totals, the parse is wrong, not the corpus.

Every archive also states in its README that test-suite speaker identifiers are 500 to 507, which is what makes the 8-speaker test set checkable without listening to any audio.
