#!/usr/bin/env python3
"""Reproduce Table 1 of the comparability audit from the official archives.

    python3 scripts/nchlt_archive_counts.py --lang zul

Reads the train and test transcription members straight out of the official SADiLaR
zip with HTTP range requests, so it costs a few megabytes rather than a 4.7 GB
download, and prints the speakers, recordings, distinct transcripts and hours for
both splits, with the provenance needed to re-derive them: the item uuid, the
bitstream id, the member path inside the archive, and the sha256 of the exact bytes
read. It also prints the Table 4 check, the measured speaker and hour totals against
the totals printed in Barnard et al., SLTU 2014.

Standard library only, Python 3.9 or later, no account and no key. This is a port of
the loader in the nchlt-eval pack, kept here so the numbers on the audit page can be
reproduced from this repository alone.

It refuses rather than printing a zero: if the archive cannot be reached, holds no
transcription member, or does not reproduce its published totals, it exits 2 with
the reason on stderr.
"""
import argparse
import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

BASE_URL = "https://repo.sadilar.org"
BLOCK = 1 << 20
RETRIES = 3
HOURS_TOLERANCE = 0.05
SPEAKER_TOLERANCE = 0

ARCHIVES = {
    "zul": {"name": "isiZulu", "item": "49959109-d0b6-4900-9292-8493d0039206", "speakers": 210, "hours": 56.25, "table4": "56:14"},
    "xho": {"name": "isiXhosa", "item": "aef88952-9682-4b3a-a4cb-f25166729179", "speakers": 209, "hours": 56.26, "table4": "56:15"},
    "nbl": {"name": "isiNdebele", "item": "7069f7b4-eadb-4029-b71b-5ea59f6ee825", "speakers": 148, "hours": 56.24, "table4": "56:14"},
    "ssw": {"name": "siSwati", "item": "20724a9d-5fef-4aff-8ca6-824e249697bb", "speakers": 197, "hours": 56.24, "table4": "56:14"},
    "afr": {"name": "Afrikaans", "item": "2bf723bc-7420-439e-a55d-833e10b0c776", "speakers": 210, "hours": 56.36, "table4": "56:22"},
    "eng": {"name": "English", "item": "d944b028-6a86-4edf-a7d9-7f5e21544a41", "speakers": 210, "hours": 56.43, "table4": "56:25"},
    "nso": {"name": "Sepedi", "item": "711cdda3-20a9-4fa2-86f0-b5ff391e12ae", "speakers": 210, "hours": 56.33, "table4": "56:19"},
    "sot": {"name": "Sesotho", "item": "2b719bf1-a1cb-4e83-a2ad-e30cf77549a2", "speakers": 210, "hours": 56.32, "table4": "56:19"},
    "tsn": {"name": "Setswana", "item": "c090a203-9341-4879-a77b-8dbb2851aaf9", "speakers": 210, "hours": 56.32, "table4": "56:19"},
    "ven": {"name": "Tshivenda", "item": "06a6df23-fd00-4c95-b696-c5d99b564e88", "speakers": 208, "hours": 56.28, "table4": "56:16"},
    "tso": {"name": "Xitsonga", "item": "5a6587ad-3067-49ff-bf2a-05ab171f4807", "speakers": 198, "hours": 56.27, "table4": "56:16"},
}
SUFFIXES = {"train": ".trn.xml", "test": ".tst.xml"}
CONVENTION = (
    "speakers = distinct <speaker id> elements; recordings = <recording> elements; "
    "distinct transcripts = distinct <orth> text values after stripping surrounding "
    "whitespace; hours = sum of the duration attributes divided by 3600"
)


class Unavailable(Exception):
    """The archive could not be reached or held no transcription member."""


class Provenance(Exception):
    """The measured totals do not reproduce the published ones."""


class HttpFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests, with a block cache."""

    def __init__(self, url, size, timeout=60):
        self.url, self.size, self.timeout = url, size, timeout
        self._pos, self._blocks = 0, {}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self._pos

    def seek(self, offset, whence=io.SEEK_SET):
        if whence == io.SEEK_SET:
            self._pos = offset
        elif whence == io.SEEK_CUR:
            self._pos += offset
        else:
            self._pos = self.size + offset
        if self._pos < 0:
            raise ValueError("negative seek")
        return self._pos

    def _fetch(self, start, end):
        last = None
        for _ in range(RETRIES):
            req = urllib.request.Request(self.url, headers={"Range": "bytes=%d-%d" % (start, end)})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    # A server that ignores Range answers 200 with the whole file. Reading that as the
                    # requested slice would corrupt every count downstream, so it is a failure.
                    if r.status != 206:
                        raise Unavailable("range request answered %d, not 206: the server did not honour Range" % r.status)
                    body = r.read()
                    if len(body) != end - start + 1:
                        raise Unavailable("range request for %d-%d returned %d bytes" % (start, end, len(body)))
                    return body
            except (urllib.error.URLError, OSError, ValueError) as exc:
                last = exc
        raise Unavailable("range request failed after %d attempts: %s" % (RETRIES, last))

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self._pos
        if n == 0 or self._pos >= self.size:
            return b""
        end = min(self._pos + n, self.size) - 1
        out = bytearray()
        while self._pos <= end:
            start = (self._pos // BLOCK) * BLOCK
            block = self._blocks.get(start)
            if block is None:
                stop = min(start + BLOCK, self.size) - 1
                block = self._fetch(start, stop)
                if len(block) != stop - start + 1:
                    raise Unavailable("short range response at %d" % start)
                self._blocks[start] = block
            offset = self._pos - start
            take = min(len(block) - offset, end - self._pos + 1)
            out += block[offset:offset + take]
            self._pos += take
        return bytes(out)


def get(url, method="GET", timeout=60):
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), {k.lower(): v for k, v in r.headers.items()}
    except (urllib.error.URLError, OSError) as exc:
        raise Unavailable("could not reach %s: %s" % (url, exc))


def discover_zip(item_uuid):
    page, _ = get("%s/items/%s" % (BASE_URL, item_uuid))
    ids = sorted(set(re.findall(r"bitstreams/([a-z0-9-]{36})/content", page.decode("utf-8", "replace"))))
    if not ids:
        raise Unavailable("item %s lists no files" % item_uuid)
    for bid in ids:
        try:
            _, headers = get("%s/server/api/core/bitstreams/%s/content" % (BASE_URL, bid), method="HEAD")
        except Unavailable:
            continue
        if headers.get("content-type", "").startswith("application/zip"):
            return bid, int(headers.get("content-length", "0"))
    raise Unavailable("item %s lists no zip member" % item_uuid)


def fetch_members(meta):
    bitstream_id, size = discover_zip(meta["item"])
    if size <= 0:
        raise Unavailable("archive for %s reports no size" % meta["name"])
    url = "%s/server/api/core/bitstreams/%s/content" % (BASE_URL, bitstream_id)
    with zipfile.ZipFile(HttpFile(url, size)) as zf:
        names = zf.namelist()
        out = {}
        for kind, suffix in SUFFIXES.items():
            matches = sorted(n for n in names if n.endswith(suffix))
            if not matches:
                raise Unavailable("archive for %s holds no %s member" % (meta["name"], suffix))
            data = zf.read(matches[0])
            out[kind] = {"path": matches[0], "data": data,
                         "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    out["_archive"] = {"bitstream_id": bitstream_id, "zip_bytes": size}
    return out


def parse(xml_bytes):
    """Count one transcription XML. Seconds are summed and divided once, never per record."""
    root = ET.fromstring(xml_bytes)
    speakers, recordings, seconds, texts, textless = set(), 0, 0.0, set(), 0
    for speaker in root.iter("speaker"):
        speakers.add(speaker.get("id"))
        for rec in speaker.iter("recording"):
            recordings += 1
            orth = rec.findtext("orth")
            text = (orth or "").strip()
            if not text:
                textless += 1
                continue
            try:
                seconds += float(rec.get("duration") or 0.0)
            except ValueError:
                textless += 1
                continue
            texts.add(text)
    return {"speakers": sorted(x for x in speakers if x is not None), "recordings": recordings,
            "distinct_transcripts": len(texts), "seconds": seconds,
            "hours": round(seconds / 3600.0, 2), "recordings_without_text": textless}


# Per split expectations, from Table 1 of register/COMPARABILITY_AUDIT.md, itself read from these
# archives. Every one of them is a number this script must reproduce, not a number it may assume:
# a split that comes back different is a loader fault or a different archive, and either way the
# command must fail rather than print a figure.
EXPECTED = {
    "zul": {"train": (41871, 11686), "test": (2802, 2131)},
    "xho": {"train": (43881, 14883), "test": (2770, 2066)},
    "nbl": {"train": (39415, 14470), "test": (3108, 2922)},
    "ssw": {"train": (40708, 13606), "test": (2794, 2459)},
    "afr": {"train": (63131, 12295), "test": (3002, 2513)},
    "eng": {"train": (74180, 10020), "test": (3232, 2904)},
    "nso": {"train": (56284, 17028), "test": (2829, 2321)},
    "sot": {"train": (54817, 13383), "test": (2722, 1889)},
    "tsn": {"train": (55515, 15402), "test": (2889, 1307)},
    "ven": {"train": (46943, 17967), "test": (2805, 2768)},
    "tso": {"train": (44924, 13840), "test": (2905, 2658)},
}


def table4_hours(text):
    """The paper prints hours and minutes as hh:mm; turn it into hours so the comparison is to the
    paper's own figure rather than to a copy of our total. Reading it as mm:ss made this check fail on
    a correct archive, which is the useful kind of failure: the check was wrong, not the corpus."""
    hours, minutes = text.split(":")
    return int(hours) + int(minutes) / 60.0


def check(lang, train, test):
    """Every way this command could succeed while proving nothing, closed. Returns a list of faults."""
    meta = ARCHIVES[lang]
    faults = []
    for name, got in (("train", train), ("test", test)):
        if got["recordings_without_text"]:
            faults.append("%s holds %d recordings with no usable text; dropping them silently would change the counts"
                          % (name, got["recordings_without_text"]))
        want = EXPECTED[lang][name]
        if (got["recordings"], got["distinct_transcripts"]) != want:
            faults.append("%s gives %d recordings and %d distinct transcripts, the published split is %d and %d"
                          % (name, got["recordings"], got["distinct_transcripts"], want[0], want[1]))
    overlap = set(train["speakers"]) & set(test["speakers"])
    if overlap:
        faults.append("the train and test splits share %d speaker ids (%s); official splits do not overlap, so this is not the official split"
                      % (len(overlap), ", ".join(sorted(overlap)[:6])))
    speakers = len(set(train["speakers"]) | set(test["speakers"]))
    seconds = train["seconds"] + test["seconds"]
    hours = round(seconds / 3600.0, 2)          # summed in seconds, rounded once
    paper = table4_hours(meta["table4"])
    if speakers != meta["speakers"]:
        faults.append("%d speakers across both splits, Table 4 says %d" % (speakers, meta["speakers"]))
    if abs(hours - paper) > HOURS_TOLERANCE:
        faults.append("%.2f hours summed from seconds, the paper's Table 4 figure %s is %.4f hours" % (hours, meta["table4"], paper))
    return faults, {"speakers": speakers, "seconds": seconds, "hours": hours, "table4_hours": paper}


def counts(lang):
    meta = ARCHIVES[lang]
    members = fetch_members(meta)
    train, test = parse(members["train"]["data"]), parse(members["test"]["data"])
    faults, totals = check(lang, train, test)
    if faults:
        raise Provenance("%s does not reproduce its published figures: %s" % (lang, "; ".join(faults)))
    for got in (train, test):
        got["speakers"] = len(got["speakers"])
        got.pop("seconds", None)
    rec = {
        "language": lang, "language_name": meta["name"], "item_uuid": meta["item"],
        "bitstream_id": members["_archive"]["bitstream_id"], "zip_bytes": members["_archive"]["zip_bytes"],
        "members": {k: {kk: vv for kk, vv in members[k].items() if kk != "data"} for k in ("train", "test")},
        "train": train, "test": test,
        "totals": {"speakers": totals["speakers"], "hours": totals["hours"]},
        "convention": CONVENTION + "; totals are summed in seconds and rounded once",
        "table4_check": {"expected_speakers": meta["speakers"], "measured_speakers": totals["speakers"],
                         "expected_hours": round(totals["table4_hours"], 4), "measured_hours": totals["hours"],
                         "table4_hours": meta["table4"],
                         "speakers_ok": totals["speakers"] == meta["speakers"],
                         "hours_ok": abs(totals["hours"] - totals["table4_hours"]) <= HOURS_TOLERANCE},
    }
    return rec


def self_test():
    """Feed the checker a wrong split and require it to fail. A check never shown to fail is decoration."""
    good = {"speakers": ["500", "501"], "recordings": 10, "distinct_transcripts": 9, "seconds": 3600.0,
            "hours": 1.0, "recordings_without_text": 0}
    cases = {
        "overlapping splits": (dict(good), dict(good, speakers=["501", "502"])),
        "wrong recording count": (dict(good, recordings=11), dict(good)),
        "a recording with no text": (dict(good, recordings_without_text=1), dict(good)),
    }
    failures = []
    for name, (train, test) in cases.items():
        faults, _ = check("zul", train, test)
        if not faults:
            failures.append(name)
    if failures:
        print("self test FAILED: the checker accepted %s" % ", ".join(failures), file=sys.stderr)
        return 1
    print("self test ok: the checker rejects %s" % ", ".join(cases))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reproduce Table 1 of the comparability audit from the official archive.")
    ap.add_argument("--lang", choices=sorted(ARCHIVES), help="language code, for example zul")
    ap.add_argument("--json", action="store_true", help="print the whole record as JSON")
    ap.add_argument("--self-test", action="store_true", help="feed the checker wrong splits and require it to reject them")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.lang:
        ap.error("--lang is required unless --self-test is given")
    try:
        rec = counts(args.lang)
    except (Unavailable, Provenance) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rec, indent=2))
        return 0
    t, s = rec["train"], rec["test"]
    print("%s (%s), item %s, bitstream %s" % (rec["language_name"], rec["language"], rec["item_uuid"], rec["bitstream_id"]))
    print("  train: %d speakers, %d recordings, %d distinct transcripts, %.2f hours  [%s, sha256 %s]"
          % (t["speakers"], t["recordings"], t["distinct_transcripts"], t["hours"], rec["members"]["train"]["path"], rec["members"]["train"]["sha256"]))
    print("  test:  %d speakers, %d recordings, %d distinct transcripts, %.2f hours  [%s, sha256 %s]"
          % (s["speakers"], s["recordings"], s["distinct_transcripts"], s["hours"], rec["members"]["test"]["path"], rec["members"]["test"]["sha256"]))
    print("  total: %d speakers, %.2f hours; Table 4 says %d and %s (%s, %s)"
          % (rec["totals"]["speakers"], rec["totals"]["hours"], rec["table4_check"]["expected_speakers"],
             rec["table4_check"]["table4_hours"],
             "speakers ok" if rec["table4_check"]["speakers_ok"] else "speakers differ",
             "hours ok" if rec["table4_check"]["hours_ok"] else "hours differ"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
