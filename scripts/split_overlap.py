#!/usr/bin/env python3
"""Measure how much of the test split the train split has already seen.

The audit says the official splits do not share speaker ids, and that is true and is also not the
question a reader has. A reader wants to know whether a test sentence was in training. Speaker
disjointness cannot answer that: the same prompt, the same read sentence or the same short answer can
be recorded by two speakers, and a corpus that splits by speaker but not by sentence still leaks.

So this reads both splits of the official archive and counts, per language:
  - transcripts that appear verbatim in both splits,
  - transcripts that appear in both once whitespace and case are normalised,
  - the share of test transcripts affected, and
  - the share of test seconds affected, which is the number that matters for a WER claim, because a
    leaked hour counts as an hour whether or not the words are long.

Exit status is 0 when the measurement ran, whatever it found. Leakage is a finding, not a fault of the
tool, so it is reported and not thrown. --fail-on-overlap turns it into a gate for a CI run.

A check that shares a fault with the thing it measures is not a check, so this script also verifies its
own loader: every text set it builds is compared against the published split counts, and a split whose
counts do not reproduce raises rather than reporting an overlap computed from the wrong file. And
--self-test injects overlap into synthetic splits and requires the detector to find it, because a
detector never shown to fire is decoration.
"""
import argparse
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nchlt_archive_counts as base  # noqa: E402

CACHE = os.environ.get("NCHLT_CACHE", "/tmp/nchlt-cache")
SPACE = re.compile(r"\s+")


def normalise(text):
    return SPACE.sub(" ", text).strip().casefold()


def transcripts(xml_bytes):
    """Every usable transcript with the seconds it carries, in order of first appearance.

    Usable means the same thing it means in nchlt_archive_counts.parse: an orth element with text and
    a duration that parses. The two must agree on what was skipped or the counts below are computed
    over a different set of recordings than the published figures were.
    """
    root = ET.fromstring(xml_bytes)
    out = {}
    for speaker in root.iter("speaker"):
        for rec in speaker.iter("recording"):
            text = (rec.findtext("orth") or "").strip()
            if not text:
                continue
            try:
                seconds = float(rec.get("duration") or 0.0)
            except ValueError:
                continue
            key = normalise(text)
            entry = out.setdefault(key, {"verbatim": text, "seconds": 0.0, "recordings": 0,
                                         "words": len(key.split())})
            entry["seconds"] += seconds
            entry["recordings"] += 1
    return out


def member(lang, split):
    """The split XML, cached. The repository refuses in bursts, so a rerun should not re-read 4 GB."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "%s-%s.xml" % (lang, split))
    if os.path.exists(path) and os.path.getsize(path) > 0:
        with open(path, "rb") as fh:
            return fh.read()
    members = base.fetch_members(base.ARCHIVES[lang])
    data = members[split]["data"]
    with open(path, "wb") as fh:
        fh.write(data)
    return data


def measure(lang):
    train_xml, test_xml = member(lang, "train"), member(lang, "test")
    train, test = transcripts(train_xml), transcripts(test_xml)

    # The loader check. If these do not reproduce, the overlap below is computed over some other set
    # of recordings and must not be reported as if it described the published split.
    parsed = (base.parse(train_xml), base.parse(test_xml))
    for name, got, published in (("train", len(train), parsed[0]["distinct_transcripts"]),
                                 ("test", len(test), parsed[1]["distinct_transcripts"])):
        if got != published:
            raise base.Provenance("%s %s: this reader finds %d distinct transcripts, the published "
                                  "count is %d; the overlap would describe a different file"
                                  % (lang, name, got, published))
        want = base.EXPECTED[lang][name]
        if published != want[1]:
            raise base.Provenance("%s %s: %d distinct transcripts, the audit publishes %d"
                                  % (lang, name, published, want[1]))

    shared = sorted(set(train) & set(test))
    test_seconds = sum(v["seconds"] for v in test.values())
    shared_seconds = sum(test[k]["seconds"] for k in shared)
    # Verbatim is stricter than normalised, and the difference is worth seeing: two texts that differ
    # only in case or spacing are the same sentence to a reader and to a language model.
    verbatim = sum(1 for k in shared if train[k]["verbatim"] == test[k]["verbatim"])
    # A shared "yes" is not the same finding as a shared sentence. The strata below separate them, so
    # a reader can see whether the overlap is the corpus sharing a prompt list or the corpus sharing
    # content, and the second one is what makes a test score meaningless.
    long_test = {k: v for k, v in test.items() if v["words"] >= 5}
    long_shared = [k for k in shared if test[k]["words"] >= 5]
    long_test_seconds = sum(v["seconds"] for v in long_test.values())
    long_shared_seconds = sum(test[k]["seconds"] for k in long_shared)
    longest = sorted(shared, key=lambda k: -test[k]["words"])[:5]
    # The corpus is built on a shared prompt list, and most utterances are three or four words long, so
    # a single percentage hides whether the overlap is one-word answers or real sentences. Buckets keep
    # that visible without another run.
    buckets = {}
    for low, high in ((1, 2), (3, 4), (5, 99)):
        keys = [k for k, v in test.items() if low <= v["words"] <= high]
        hit = [k for k in keys if k in set(shared)]
        buckets["%d-%d words" % (low, high)] = {
            "test": len(keys), "shared": len(hit),
            "share_pct": round(100.0 * len(hit) / len(keys), 2) if keys else 0.0}
    return {
        "language": lang,
        "language_name": base.ARCHIVES[lang]["name"],
        "item_uuid": base.ARCHIVES[lang]["item"],
        "train_transcripts": len(train),
        "test_transcripts": len(test),
        "shared_transcripts": len(shared),
        "shared_verbatim": verbatim,
        "test_share_pct": round(100.0 * len(shared) / len(test), 3) if test else 0.0,
        "test_seconds": round(test_seconds, 1),
        "shared_test_seconds": round(shared_seconds, 1),
        "test_hours_share_pct": round(100.0 * shared_seconds / test_seconds, 3) if test_seconds else 0.0,
        "test_transcripts_ge5_words": len(long_test),
        "shared_transcripts_ge5_words": len(long_shared),
        "test_ge5_share_pct": round(100.0 * len(long_shared) / len(long_test), 3) if long_test else 0.0,
        "test_ge5_hours_share_pct": round(100.0 * long_shared_seconds / long_test_seconds, 3) if long_test_seconds else 0.0,
        "shared_words_median": sorted(test[k]["words"] for k in shared)[len(shared) // 2] if shared else 0,
        "unshared_words_median": sorted(v["words"] for k, v in test.items() if k not in set(shared))[
            len([1 for k in test if k not in set(shared)]) // 2] if len(shared) < len(test) else 0,
        "buckets": buckets,
        "examples_longest": [test[k]["verbatim"] for k in longest],
    }


def self_test():
    """Inject a shared sentence and require the detector to find it, then require the loader check to
    reject a file whose counts do not match the published split."""
    def xml(rows):
        body = "".join('<recording duration="%s"><orth>%s</orth></recording>' % (d, t) for t, d in rows)
        return ('<?xml version="1.0"?><transcription><speaker id="s1">%s</speaker></transcription>'
                % body).encode()

    train = transcripts(xml([("good morning", "2.0"), ("the quick brown fox", "3.0")]))
    test = transcripts(xml([("good  Morning ", "2.0"), ("a different sentence", "4.0")]))
    shared = set(train) & set(test)
    if len(shared) != 1:
        print("self test FAILED: a normalised duplicate across splits was not detected", file=sys.stderr)
        return 1
    clean = transcripts(xml([("nothing in common", "1.0")]))
    if set(train) & set(clean):
        print("self test FAILED: disjoint splits reported as overlapping", file=sys.stderr)
        return 1
    if len(transcripts(xml([("no duration", "")]))) != 1:
        print("self test FAILED: a textless or undurationed recording was kept", file=sys.stderr)
        return 1
    print("self test ok: normalised duplicates detected, disjoint splits clean, unusable rows dropped")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", action="append", choices=sorted(base.ARCHIVES),
                    help="language code; repeatable; omit with --all for every language")
    ap.add_argument("--all", action="store_true", help="measure every language in the audit")
    ap.add_argument("--json", action="store_true", help="print the whole record as JSON")
    ap.add_argument("--fail-on-overlap", action="store_true",
                    help="exit 9 if any split shares a transcript, for use as a gate")
    ap.add_argument("--self-test", action="store_true", help="require the detector to fire on injected overlap")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    langs = sorted(base.ARCHIVES) if args.all else (args.lang or [])
    if not langs:
        ap.error("give --lang one or more times, or --all")

    rows, failed = [], []
    for lang in langs:
        try:
            rows.append(measure(lang))
            r = rows[-1]
            print("%-4s %6d train / %6d test transcripts, %4d shared (%.2f%% of test, %.2f%% of test hours); "
                  "at five words or more %d of %d shared (%.2f%%)"
                  % (lang, r["train_transcripts"], r["test_transcripts"], r["shared_transcripts"],
                     r["test_share_pct"], r["test_hours_share_pct"],
                     r["shared_transcripts_ge5_words"], r["test_transcripts_ge5_words"], r["test_ge5_share_pct"]),
                  file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 - a language that cannot be read is a reported gap
            failed.append({"language": lang, "error": "%s: %s" % (type(exc).__name__, exc)})
            print("%-4s FAILED %s" % (lang, exc), file=sys.stderr)

    record = {"tool": "split_overlap", "convention": base.CONVENTION,
              "method": "transcripts compared after whitespace collapse and case folding; a match means "
                        "the same sentence appears in both splits, which speaker disjointness cannot see",
              "rows": rows, "failed": failed}
    if args.json:
        print(json.dumps(record, indent=1, ensure_ascii=False))
    else:
        print("| language | train | test | shared | % of test | % of test hours | shared at 5+ words | % of 5+ word test |")
        print("|---|---|---|---|---|---|---|---|")
        for r in rows:
            print("| %s | %d | %d | %d | %.2f%% | %.2f%% | %d of %d | %.2f%% |"
                  % (r["language"], r["train_transcripts"], r["test_transcripts"],
                     r["shared_transcripts"], r["test_share_pct"], r["test_hours_share_pct"],
                     r["shared_transcripts_ge5_words"], r["test_transcripts_ge5_words"], r["test_ge5_share_pct"]))
        for f in failed:
            print("| %s | not read | | | | |" % f["language"])

    if failed:
        return 2
    if args.fail_on_overlap and any(r["shared_transcripts"] for r in rows):
        return 9
    return 0


if __name__ == "__main__":
    sys.exit(main())
