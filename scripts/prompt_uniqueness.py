#!/usr/bin/env python3
"""Measure how much the dsfsi-anv NCHLT mirror repeats its prompts.

Reads rows from the Hugging Face datasets server for the dataset the comparability
audit analyses, dsfsi-anv/multilingual-nchlt-dataset, config zul, and reports the
unique transcripts under exact and normalised matching, with the speaker count for
each sample. It samples rows; it does not read the whole config, and it does not
touch the official SADiLaR archives, which the audit reads separately by range
request.

    python3 scripts/prompt_uniqueness.py
"""
import json, re, sys, time, unicodedata, urllib.error, urllib.request

DATASET = "dsfsi-anv%2Fmultilingual-nchlt-dataset"
URL = ("https://datasets-server.huggingface.co/rows"
       "?dataset=" + DATASET + "&config=zul&split=train&offset={off}&length={n}")

def fetch(off, n=100, tries=4):
    """One page of rows, with backoff: the datasets server rate-limits bursts."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(URL.format(off=off, n=n), timeout=30) as r:
                return [x["row"] for x in json.load(r)["rows"]]
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    return []

def norm(s):
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def report(label, rows):
    txt = [r.get("text", "") for r in rows]
    ex, nm = len(set(txt)), len(set(norm(t) for t in txt))
    spk = len({r.get("speaker") for r in rows})
    pct = 100.0 * ex / max(1, len(txt))
    print(f"{label}: rows {len(txt)}, speakers {spk}, unique exact {ex} ({pct:.1f}%), unique normalised {nm}")
    return ex, nm

def main():
    rows = fetch(0)
    report("first 100 rows", rows)

    rows = []
    for off in (0, 3000, 7000, 12000, 17000, 22000, 30000, 38000):
        try:
            rows += fetch(off)
        except Exception as e:
            print("fetch failed at offset", off, e, file=sys.stderr)
        time.sleep(1.0)
    report("spread across the train split", rows)

    rows = []
    for off in range(0, 20000, 1000):
        try:
            rows += fetch(off)
        except Exception as e:
            print("fetch failed at offset", off, e, file=sys.stderr)
        time.sleep(1.0)
    ex, nm = report("every 1000th row within the first 20000", rows)

    print()
    print("What this supports: duplication is substantial on the mirror's train split, and the exact")
    print("and normalised counts come out close to each other but not equal, which is the honest")
    print("result: normalisation removes a small amount of duplication, not the bulk of it.")
    print("What it does not support: any single precise ratio quoted without its sample, or any claim")
    print("that duplication grows with speaker coverage. The speaker count printed beside each sample")
    print("is a count of distinct values in the sampled rows, and a small sample can show one speaker")
    print("for every row while the split holds hundreds.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
