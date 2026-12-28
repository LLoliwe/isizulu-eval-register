#!/usr/bin/env python3
"""Contamination check for the 800-item exam.

    python3 contamination/check.py              # tier A only, offline
    python3 contamination/check.py --network    # tier A, plus tier B against the NCHLT train splits
    python3 contamination/check.py --network --flores   # also tier B2 against FLORES-200

Run from the repository root. Standard library only, Python 3.9 or later, deterministic.

Tier A reads only the shipped files and measures exact duplicates, near duplicates (on question text
alone and on passage text alone, never on the two combined), passage reuse, and the agreement between
holdout/MANIFEST.md and what the shipped exam implies.

Tier B, with --network, reads the train XML of the official SADiLaR NCHLT archive for isiZulu and
isiXhosa by HTTP range request, through scripts/nchlt_archive_counts.py, and counts the exam items in
that language that have any normalised passage sentence or normalised question stem present as a
distinct train transcript. The English half is stated separately: SQuAD 2.0 dev is a public benchmark,
so its exposure is total by construction and no corpus measurement changes that.

Tier B2, with --network --flores, reads the zul_Latn and xho_Latn configs of FLORES-200 (facebook/flores,
splits dev and devtest) from the Hugging Face datasets server, with no account and no key, the way
scripts/prompt_uniqueness.py reads its mirror, and counts the exam passages that are verbatim runs of
consecutive FLORES-200 rows and the passage sentences that are verbatim FLORES-200 rows, on normalised text.
If the server refuses without an account, or the row counts differ from the published ones, tier B2 is
reported as not run, with the reason, and no figure. No mirror is substituted.

Tier C is printed in every report: this check cannot tell whether any model saw these items.

Exit status
  0  every check that ran produced a result (findings are results, not failures)
  2  an input failed its sha256 or row count, or a network input could not be read, so its sha256
     and row count could not be verified; tier B or tier B2 is then reported as not run, with the reason
  3  a check that should pass failed: a detector self test, the manifest's own arithmetic, the run
     manifest's pin on the item file, or item id uniqueness

Writes contamination/out/report.json (sorted keys, no timestamps) unless --out names another path
inside contamination/. Writes nothing else.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "contamination")
DEFAULT_OUT = os.path.join(HERE, "out", "report.json")
JACCARD = 0.90

# Every input is pinned. A file whose bytes differ is a different input, and the check refuses rather
# than reporting figures about it.
INPUTS = {
    "exam/items-800.jsonl": {"sha256": "ca47837148434872f13b90f9dfcca04e19486f6a7dc2ad05205f6e8583f47413", "rows": 800},
    "exam/run-manifest-20261214.json": {"sha256": "450d9e3c28bf0ff496c0ebb9d8dabcfa08def91b7a3dc78508b8dc10a9d71be3", "rows": None},
    "holdout/MANIFEST.md": {"sha256": "e073f50deecd0a1f1747ab3ff2cfe1cde825c05d1773f9e0bec8ce9a8028df0a", "rows": None},
    "scripts/nchlt_archive_counts.py": {"sha256": "a93d553f3f87199f99a221dff28cc6ace192e6c0bd387a51dcf889d7d2358cfd", "rows": None},
}
AXES = {"en": "en_squad", "zu": "zu_mcq", "xh": "xh_mcq"}
AXIS_ROWS = {"en_squad": 400, "zu_mcq": 200, "xh_mcq": 200}
NCHLT = {"zu": "zul", "xh": "xho"}

# Tier B2. FLORES-200 as published by its authors on the Hugging Face hub. The datasets server serves the
# current revision only, so the hub revision is read before and after the rows and must not change.
FLORES = {"dataset": "facebook/flores", "configs": {"zu": "zul_Latn", "xh": "xho_Latn"},
          "splits": {"dev": 997, "devtest": 1012}}
FLORES_HUB = "https://huggingface.co/api/datasets/{dataset}"
FLORES_ROWS = "https://datasets-server.huggingface.co/rows?dataset={dataset}&config={config}&split={split}&offset={off}&length={n}"
FLORES_PAGE = 100
FLORES_MAX_RUN = 10  # a Belebele passage is a run of at most this many consecutive FLORES-200 rows
FLORES_TEXT_FIELDS = ("sentence", "text")

# The counts holdout/MANIFEST.md publishes. The parse of the file must return exactly these.
PUBLISHED_HOLDOUT = {"total": 312, "lang": {"zu": 112, "xh": 200}, "suite": {"belebele": 312},
                     "type": {"mcq4": 312}, "gold": {"A": 70, "B": 94, "C": 77, "D": 71}}

NORMALISATION = ("Unicode NFC, case folded, every character in a Unicode punctuation (P*) or symbol (S*) "
                 "category replaced by a space, whitespace collapsed to one space and trimmed")
TOKENS = "tokens are the whitespace-separated words of the normalised text; similarity is Jaccard over the token sets"
MCQ_INSTRUCTION = "Choose A, B, C or D."

TIER_C = ("What this check cannot establish. It measures overlap between files: duplicates inside the "
          "exam, shared text between the exam and the NCHLT train transcripts, and, when it can be read, "
          "shared text between the exam and FLORES-200. It cannot tell whether "
          "any model saw these items, their passages or their answers in training, because that is a "
          "property of a model's training data, which is not available here. Establishing it needs a "
          "memorisation probe run against a model, for example completion or ordering tests on the items; "
          "no such probe is run here and none is claimed. A low overlap figure below is not evidence that "
          "the exam is uncontaminated: every item comes from a public benchmark (SQuAD 2.0 dev, Belebele "
          "test), so every score on it remains an upper bound on that model's ability, as the run "
          "manifest's contamination_note says.")

ENGLISH_EXPOSURE = ("SQuAD 2.0 dev is a public benchmark, published with its questions, passages and answers "
                    "since 2018, so the exposure of the 400 English items to public text is 100 per cent by "
                    "construction: every one of them is a verbatim public benchmark row. This is a statement "
                    "about where the items come from, not a corpus measurement, and no corpus measurement "
                    "made here changes it.")


class InputFault(Exception):
    """An input failed its pin, or could not be read."""


# ---------------------------------------------------------------- normalisation


def normalise(text):
    text = unicodedata.normalize("NFC", text or "").casefold()
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        out.append(" " if cat[0] in "PS" else ch)
    return " ".join("".join(out).split())


def tokens(text):
    return frozenset(normalise(text).split())


def jaccard(a, b):
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


SENT = re.compile(r"(?<=[.!?])\s+|\n+")


def sentences(text):
    """Passage sentences: split after . ! ? followed by whitespace, and on newlines; then normalised."""
    out = []
    for part in SENT.split(text or ""):
        n = normalise(part)
        if n:
            out.append(n)
    return out


def question_stem(item):
    """The question stem. For the Belebele items the question field also carries the four options and an
    English instruction line; the stem is the text before the first option line."""
    q = item["question"]
    if item["lang"] == "en":
        return q
    return re.split(r"\n[A-D]\. ", q, maxsplit=1)[0]


def question_text(item):
    """Question text for near-duplicate similarity: for Belebele, the stem plus the four option texts, with
    the letter labels and the instruction line removed, because both are identical on every item."""
    if item["lang"] == "en":
        return item["question"]
    return " ".join([question_stem(item)] + list(item["opts"]))


def passage(item):
    return "\n".join(s["text"] for s in item["sources"])


# ---------------------------------------------------------------- inputs


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def verify_inputs():
    record, faults = {}, []
    for rel, pin in sorted(INPUTS.items()):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            faults.append("%s is missing" % rel)
            record[rel] = {"expected_sha256": pin["sha256"], "measured_sha256": "not run (file missing)"}
            continue
        got = sha256_file(path)
        entry = {"expected_sha256": pin["sha256"], "measured_sha256": got, "sha256_ok": got == pin["sha256"]}
        if got != pin["sha256"]:
            faults.append("%s has sha256 %s, pinned %s" % (rel, got, pin["sha256"]))
        if pin["rows"] is not None:
            with open(path, encoding="utf-8") as fh:
                rows = sum(1 for line in fh if line.strip())
            entry.update(expected_rows=pin["rows"], measured_rows=rows, rows_ok=rows == pin["rows"])
            if rows != pin["rows"]:
                faults.append("%s has %d rows, pinned %d" % (rel, rows, pin["rows"]))
        record[rel] = entry
    return record, faults


def load_items():
    with open(os.path.join(ROOT, "exam/items-800.jsonl"), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------- tier A


def exact_duplicates(items):
    groups = {}
    for it in items:
        key = normalise(it["question"]) + "\n" + normalise(passage(it))
        groups.setdefault(key, []).append(it)
    dups = []
    for members in groups.values():
        if len(members) > 1:
            dups.append({"ids": sorted(m["id"] for m in members),
                         "axes": sorted(set(AXES[m["lang"]] for m in members))})
    dups.sort(key=lambda d: d["ids"])
    within = [d for d in dups if len(d["axes"]) == 1]
    across = [d for d in dups if len(d["axes"]) > 1]
    return {
        "method": "items grouped on normalised question field plus normalised passage text (%s); a group "
                  "of two or more is an exact duplicate" % NORMALISATION,
        "groups_within_axis": len(within), "groups_across_axes": len(across),
        "items_in_duplicate_groups": sum(len(d["ids"]) for d in dups), "groups": dups,
    }


def near_pairs(items, text_of, exclude=None):
    """Pairs at or above the threshold, the highest pair compared, and how many pairs the exclusion removed
    that would otherwise have reached the threshold."""
    toks = [(it["id"], tokens(text_of(it))) for it in items]
    pairs, best, removed = [], None, 0
    for (ia, ta), (ib, tb) in itertools.combinations(toks, 2):
        j = jaccard(ta, tb)
        if exclude is not None and exclude(ia, ib):
            removed += j >= JACCARD
            continue
        cand = (round(j, 4), sorted([ia, ib]))
        if best is None or (-cand[0], cand[1]) < (-best[0], best[1]):
            best = cand
        if j >= JACCARD:
            pairs.append({"ids": sorted([ia, ib]), "jaccard": round(j, 4)})
    pairs.sort(key=lambda p: (-p["jaccard"], p["ids"]))
    return pairs, ({"ids": best[1], "jaccard": best[0]} if best else None), removed


def near_duplicates(items):
    by_axis = {}
    for it in items:
        by_axis.setdefault(AXES[it["lang"]], []).append(it)
    out = {
        "threshold": JACCARD,
        "method": "per axis, every pair of items compared; %s; normalisation %s" % (TOKENS, NORMALISATION),
        "question_text": {"what": "the question alone: for SQuAD the question field; for Belebele the stem "
                                  "and the four option texts, without the letter labels and without the "
                                  "instruction line '%s' that every Belebele question field carries" % MCQ_INSTRUCTION, "axes": {}},
        "passage_text": {"what": "the passage alone, compared only between items whose normalised passages "
                                 "differ; two items on the same passage are passage reuse, reported under "
                                 "passage_reuse, and are not counted here", "axes": {}},
        "combined_excluding_shared_passages": {
            "what": "question plus passage token set, with every pair that shares a normalised passage "
                    "excluded, because on a shared passage the question tokens are close to a subset of the "
                    "passage tokens and the combined set measures the passage, not the item. The excluded pairs "
                    "that would have reached the threshold are counted per axis; they are two different "
                    "questions on one passage, not duplicates", "axes": {}},
    }
    for axis, members in sorted(by_axis.items()):
        pnorm = {it["id"]: normalise(passage(it)) for it in members}
        same = lambda a, b, p=pnorm: p[a] == p[b]  # noqa: E731
        q = near_pairs(members, question_text)
        p = near_pairs(members, passage, exclude=same)
        c = near_pairs(members, lambda it: question_text(it) + " " + passage(it), exclude=same)
        for key, (pairs, best, removed) in (("question_text", q), ("passage_text", p),
                                            ("combined_excluding_shared_passages", c)):
            entry = {"pairs": len(pairs), "ids_involved": len({i for x in pairs for i in x["ids"]}),
                     "pair_list": pairs, "highest_pair_compared": best}
            if key == "combined_excluding_shared_passages":
                entry["shared_passage_pairs_excluded_that_reached_threshold"] = removed
            out[key]["axes"][axis] = entry
    return out


def passage_reuse(items):
    by_axis = {}
    for it in items:
        by_axis.setdefault(AXES[it["lang"]], {}).setdefault(normalise(passage(it)), []).append(it["id"])
    axes = {}
    for axis, groups in sorted(by_axis.items()):
        reused = sorted((sorted(ids) for ids in groups.values() if len(ids) > 1), key=lambda g: g)
        sizes = {}
        for g in reused:
            sizes[str(len(g))] = sizes.get(str(len(g)), 0) + 1
        axes[axis] = {"items": sum(len(v) for v in groups.values()), "distinct_passages": len(groups),
                      "passages_carrying_more_than_one_item": len(reused),
                      "items_on_those_passages": sum(len(g) for g in reused),
                      "passages_by_items_carried": dict(sorted(sizes.items())), "groups": reused}
    return {
        "method": "items grouped per axis on normalised passage text (%s)" % NORMALISATION,
        "note": "Passage reuse is a property of the source benchmarks, which ask more than one question of "
                "a passage. It is not duplication: the items on a shared passage ask different questions.",
        "axes": axes,
        "total_passages_carrying_more_than_one_item": sum(a["passages_carrying_more_than_one_item"] for a in axes.values()),
    }


def parallel_pairs(items):
    """The two Belebele halves, compared by position: gold letter and the question number in the id."""
    zu = [it for it in items if it["lang"] == "zu"]
    xh = [it for it in items if it["lang"] == "xh"]
    qn = lambda it: it["id"].split("-")[2]  # noqa: E731
    return {
        "method": "the i-th isiZulu item paired with the i-th isiXhosa item in file order; compared on gold "
                  "letter and on the question-number field of the id (belebele-<lang>-<n>-...)",
        "pairs": min(len(zu), len(xh)),
        "gold_letter_agrees": sum(a["gold"] == b["gold"] for a, b in zip(zu, xh)),
        "question_number_agrees": sum(qn(a) == qn(b) for a, b in zip(zu, xh)),
        "note": "Belebele is a parallel benchmark, so agreement on every pair is consistent with the two halves "
                "being translations of the same 200 questions. Exact and near-duplicate checks on normalised "
                "text cannot see a translation, so this cross-language reuse is reported here and not as "
                "duplication. Agreement on these two fields is consistent with parallelism; it does not prove it.",
    }


def parse_manifest(text):
    rows = {}
    for line in text.splitlines():
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", line)
        if m and not set(m.group(1)) <= set("-: "):
            rows[m.group(1)] = m.group(2)
    num = lambda s: int(s.replace(",", ""))  # noqa: E731
    got = {}
    try:
        got["total"] = num(rows["Items held back"])
        lang = dict(re.findall(r"(isiZulu|isiXhosa)\s+([\d,]+)", rows["By language"]))
        got["lang"] = {"zu": num(lang["isiZulu"]), "xh": num(lang["isiXhosa"])}
        s = re.match(r"Belebele, all ([\d,]+)$", rows["By suite"])
        got["suite"] = {"belebele": num(s.group(1))}
        t = re.match(r"four-option multiple choice, all ([\d,]+)$", rows["By item type"])
        got["type"] = {"mcq4": num(t.group(1))}
        got["gold"] = {k: num(v) for k, v in re.findall(r"\b([ABCD])\s+([\d,]+)", rows["By gold letter"])}
    except (KeyError, AttributeError, ValueError) as exc:
        return None, "the manifest table could not be parsed: %r" % (exc,)
    return got, None


def holdout_consistency(items, manifest_text, run_manifest):
    faults, findings = [], []
    got, err = parse_manifest(manifest_text)
    shipped = [it for it in items if it["lang"] in ("zu", "xh")]
    implied = {
        "belebele_items": len(shipped),
        "lang": {l: sum(it["lang"] == l for it in shipped) for l in ("zu", "xh")},
        "suite": {"belebele": sum(it["suite"] == "belebele" for it in shipped)},
        "type": {"mcq4": sum(it["type"] == "mcq" and len(it.get("opts", [])) == 4 for it in shipped)},
        "gold": {g: sum(it["gold"] == g for it in shipped) for g in "ABCD"},
        "gold_by_lang": {l: {g: sum(it["gold"] == g and it["lang"] == l for it in shipped) for g in "ABCD"}
                         for l in ("zu", "xh")},
    }
    checks = {}
    if err:
        faults.append(err)
        return {"parsed": "not run (%s)" % err}, faults, findings
    checks["manifest_parse_equals_published_counts"] = got == PUBLISHED_HOLDOUT
    checks["manifest_language_counts_sum_to_total"] = sum(got["lang"].values()) == got["total"]
    checks["manifest_gold_counts_sum_to_total"] = sum(got["gold"].values()) == got["total"]
    checks["manifest_suite_and_type_cover_total"] = got["suite"]["belebele"] == got["total"] == got["type"]["mcq4"]
    checks["run_manifest_items_sha256_equals_shipped_file"] = run_manifest.get("items_sha256") == INPUTS["exam/items-800.jsonl"]["sha256"]
    checks["run_manifest_items_path_is_shipped_file"] = run_manifest.get("items_path") == "exam/items-800.jsonl"
    checks["shipped_belebele_items_all_belebele_four_option"] = (
        implied["suite"]["belebele"] == implied["belebele_items"] == implied["type"]["mcq4"])
    for name, ok in sorted(checks.items()):
        if not ok:
            faults.append("holdout consistency check failed: %s" % name)

    # The shipped files describe the 400 items that were run; the manifest describes 312 that were not.
    # exam/README.md says the counts by language, suite, type and gold letter are given in the manifest,
    # so every place the two sets of counts differ is printed, as the brief asks.
    for l in ("zu", "xh"):
        if got["lang"][l] != implied["lang"][l]:
            findings.append("holdout/MANIFEST.md gives %s %d held back; exam/items-800.jsonl holds %d %s items. The "
                            "manifest describes the held-back set, not the shipped exam, so exam/README.md's sentence that the "
                            "exam's counts by language, suite, type and gold letter are given in the manifest does "
                            "not hold for this field."
                            % ({"zu": "isiZulu", "xh": "isiXhosa"}[l], got["lang"][l], implied["lang"][l],
                               {"zu": "isiZulu", "xh": "isiXhosa"}[l]))
    for g in "ABCD":
        if got["gold"][g] != implied["gold"][g]:
            findings.append("holdout/MANIFEST.md gives gold %s %d for the 312 held-back items; the 400 shipped "
                            "Belebele items in exam/items-800.jsonl carry gold %s %d (isiZulu %d, isiXhosa %d)."
                            % (g, got["gold"][g], g, implied["gold"][g], implied["gold_by_lang"]["zu"][g],
                               implied["gold_by_lang"]["xh"][g]))
    if got["suite"]["belebele"] != implied["suite"]["belebele"]:
        findings.append("holdout/MANIFEST.md gives Belebele, all %d; the shipped exam holds %d Belebele items."
                        % (got["suite"]["belebele"], implied["suite"]["belebele"]))
    if got["type"]["mcq4"] != implied["type"]["mcq4"]:
        findings.append("holdout/MANIFEST.md gives four-option multiple choice, all %d; the shipped exam holds %d "
                        "four-option items." % (got["type"]["mcq4"], implied["type"]["mcq4"]))
    if got["lang"]["zu"] != got["lang"]["xh"]:
        findings.append("The shipped isiZulu and isiXhosa halves are the same size (%d and %d) and agree pair by "
                        "pair on gold letter (see parallel_halves); the held-back set is %d isiZulu and %d "
                        "isiXhosa, so at least %d held-back items in one language have no counterpart in the other "
                        "language inside the held-back set. The held-back set is not built like the shipped exam."
                        % (implied["lang"]["zu"], implied["lang"]["xh"], got["lang"]["zu"], got["lang"]["xh"],
                           abs(got["lang"]["xh"] - got["lang"]["zu"])))
    return {
        "method": "the table in holdout/MANIFEST.md parsed and compared with the counts published for it, with its "
                  "own sums, and with the counts the shipped Belebele items in exam/items-800.jsonl imply",
        "manifest_counts": got, "shipped_exam_counts": implied, "checks": dict(sorted(checks.items())),
        "pooled_counts_if_the_sets_are_disjoint": {"zu": got["lang"]["zu"] + implied["lang"]["zu"],
                               "xh": got["lang"]["xh"] + implied["lang"]["xh"],
                               "gold": {g: got["gold"][g] + implied["gold"][g] for g in "ABCD"}},
        "disjointness_of_held_back_and_shipped_items": "not run (the manifest publishes no held-back ids or text, "
                                                       "by design, so whether any held-back item is also in the "
                                                       "shipped exam cannot be checked from this repository)",
        "findings": findings,
    }, faults, findings


# ---------------------------------------------------------------- tier B


def load_archive_module():
    sys.dont_write_bytecode = True  # importing must not write a __pycache__ into scripts/
    path = os.path.join(ROOT, "scripts", "nchlt_archive_counts.py")
    spec = importlib.util.spec_from_file_location("nchlt_archive_counts", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def train_transcripts(xml_bytes):
    """Distinct usable train transcripts, under the same skip rule as nchlt_archive_counts.parse."""
    root = ET.fromstring(xml_bytes)
    raw = set()
    for speaker in root.iter("speaker"):
        for rec in speaker.iter("recording"):
            text = (rec.findtext("orth") or "").strip()
            if not text:
                continue
            try:
                float(rec.get("duration") or 0.0)
            except ValueError:
                continue
            raw.add(text)
    norm = {}
    for t in sorted(raw):
        norm.setdefault(normalise(t), t)
    norm.pop("", None)
    return raw, norm


def overlap(items, norm_transcripts):
    hits = []
    for it in items:
        matches = []
        for s in sentences(passage(it)):
            if s in norm_transcripts:
                matches.append({"field": "passage_sentence", "normalised": s, "words": len(s.split()),
                                "transcript": norm_transcripts[s]})
        q = normalise(question_stem(it))
        if q and q in norm_transcripts:
            matches.append({"field": "question_stem", "normalised": q, "words": len(q.split()),
                            "transcript": norm_transcripts[q]})
        if matches:
            hits.append({"id": it["id"], "matches": sorted(matches, key=lambda m: (m["field"], m["normalised"]))})
    hits.sort(key=lambda h: h["id"])
    return hits


def tier_b(items, network, mod):
    method = ("each exam item in the language is split into its passage sentences (split after . ! ? and on "
              "newlines) and its question stem (the text before the first option line, without the options and "
              "without the instruction line); each is normalised (%s) and looked up among the distinct train "
              "transcripts of that language's official NCHLT archive, normalised the same way; an item counts "
              "once if any of them is present. The train XML is read by HTTP range request through "
              "scripts/nchlt_archive_counts.py, and its recording and distinct-transcript counts must reproduce "
              "the published train split before any overlap is reported" % NORMALISATION)
    out = {"method": method, "languages": {}, "english": {"exposure": ENGLISH_EXPOSURE,
                                                          "corpus_measurement": "not run (not applicable: exposure "
                                                                                "is total by construction)"}}
    faults = []
    for k, (lang, code) in enumerate(sorted(NCHLT.items())):
        members = [it for it in items if it["lang"] == lang]
        entry = {"items": len(members), "nchlt_code": code, "archive_item_uuid": mod.ARCHIVES[code]["item"]}
        if not network:
            entry["result"] = "not run (network measurement): run with --network to read the SADiLaR archive"
            out["languages"][lang] = entry
            continue
        if k:
            time.sleep(5)  # repo.sadilar.org refuses in bursts; see register/METHOD-nchlt-archive.md, wall 4
        try:
            fetched = mod.fetch_members(mod.ARCHIVES[code])
        except mod.Unavailable as exc:
            entry["result"] = "not run (network measurement): %s" % exc
            faults.append("%s train split could not be read: %s" % (code, exc))
            out["languages"][lang] = entry
            continue
        train = fetched["train"]
        counted = mod.parse(train["data"])
        want = mod.EXPECTED[code]["train"]
        entry.update(bitstream_id=fetched["_archive"]["bitstream_id"], zip_bytes=fetched["_archive"]["zip_bytes"],
                     train_member={"path": train["path"], "bytes": train["bytes"], "sha256": train["sha256"]},
                     train_recordings=counted["recordings"], train_distinct_transcripts=counted["distinct_transcripts"],
                     published_train=list(want))
        if (counted["recordings"], counted["distinct_transcripts"]) != want or counted["recordings_without_text"]:
            entry["result"] = ("not run (network measurement): the train member gives %d recordings and %d distinct "
                               "transcripts with %d recordings without text, the published split is %d and %d"
                               % (counted["recordings"], counted["distinct_transcripts"],
                                  counted["recordings_without_text"], want[0], want[1]))
            faults.append("%s train split does not reproduce its published row counts" % code)
            out["languages"][lang] = entry
            continue
        raw, norm = train_transcripts(train["data"])
        hits = overlap(members, norm)
        n_sent = sum(len(sentences(passage(it))) for it in members)
        entry.update(result="measured", train_distinct_transcripts_after_normalisation=len(norm),
                     passage_sentences_checked=n_sent, question_stems_checked=len(members),
                     items_with_overlap=len(hits), share_pct=round(100.0 * len(hits) / len(members), 3),
                     overlapping_items=hits)
        out["languages"][lang] = entry
    return out, faults


# ---------------------------------------------------------------- tier B2


class FloresUnavailable(Exception):
    """FLORES-200 could not be read, or not read whole, without an account."""


def http_get(url, tries=4):
    """The body of one GET, with backoff on 429 as in scripts/prompt_uniqueness.py. No credentials are sent."""
    req = urllib.request.Request(url, headers={"User-Agent": "isizulu-eval-register contamination/check.py"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            body = e.read()[:300].decode("utf-8", "replace")
            if e.code == 429 and attempt < tries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            raise FloresUnavailable("HTTP %d from %s: %s" % (e.code, url.split("?")[0], body.strip()))
        except (urllib.error.URLError, OSError) as e:
            raise FloresUnavailable("%s could not be reached: %s" % (url.split("?")[0], e))
    raise FloresUnavailable("HTTP 429 from %s after %d tries" % (url.split("?")[0], tries))


def flores_hub_revision():
    url = FLORES_HUB.format(dataset=FLORES["dataset"])
    try:
        meta = json.loads(http_get(url))
    except ValueError as e:
        raise FloresUnavailable("the hub API at %s did not return JSON: %s" % (url, e))
    return {"revision": meta.get("sha"), "gated": meta.get("gated"), "private": meta.get("private"),
            "last_modified": meta.get("lastModified")}


def flores_split(config, split):
    """Every row of one config and split, in row order, with the sha256 of the response bytes read."""
    digest, rows, total, field = hashlib.sha256(), [], None, None
    off = 0
    while total is None or off < total:
        url = FLORES_ROWS.format(dataset=urllib.parse.quote(FLORES["dataset"], safe=""), config=config,
                                 split=split, off=off, n=FLORES_PAGE)
        body = http_get(url)
        digest.update(body)
        try:
            page = json.loads(body)
        except ValueError as e:
            raise FloresUnavailable("the datasets server returned a page that is not JSON at offset %d: %s" % (off, e))
        total = page.get("num_rows_total") if total is None else total
        got = page.get("rows") or []
        if total is None or not got:
            raise FloresUnavailable("the datasets server returned no rows for %s/%s at offset %d" % (config, split, off))
        for r in got:
            if r.get("truncated_cells"):
                raise FloresUnavailable("row %s of %s/%s came back with truncated cells %s, so it cannot be compared "
                                        "verbatim" % (r.get("row_idx"), config, split, r["truncated_cells"]))
            cells = r.get("row") or {}
            if field is None:
                field = next((f for f in FLORES_TEXT_FIELDS if f in cells), None)
                if field is None:
                    raise FloresUnavailable("%s/%s rows carry no text field among %s; fields are %s"
                                            % (config, split, list(FLORES_TEXT_FIELDS), sorted(cells)))
            rows.append(cells.get(field) or "")
        off += len(got)
        time.sleep(1.0)  # the datasets server rate-limits bursts
    text = "\n".join(rows).encode("utf-8")
    return {"rows": rows, "num_rows_total": total, "text_field": field, "pages": -(-total // FLORES_PAGE),
            "response_bytes_sha256": digest.hexdigest(), "row_text_sha256": hashlib.sha256(text).hexdigest()}


def flores_index(splits):
    """The normalised rows, and every run of 1 to FLORES_MAX_RUN consecutive rows within a split, joined."""
    row_set, runs = set(), {}
    for split, rows in sorted(splits.items()):
        norm = [normalise(t) for t in rows]
        row_set.update(n for n in norm if n)
        for i in range(len(norm)):
            for k in range(1, FLORES_MAX_RUN + 1):
                if i + k > len(norm):
                    break
                runs.setdefault(" ".join(norm[i:i + k]), (split, i, k))
    runs.pop("", None)
    return row_set, runs


def flores_overlap(items, row_set, runs):
    passages_hit, sentences_total, sentences_hit, all_sentences, per_item = 0, 0, 0, 0, []
    distinct = {}
    for it in items:
        p = normalise(passage(it))
        run = runs.get(p)
        sents = sentences(passage(it))
        hit = [s in row_set for s in sents]
        sentences_total += len(sents)
        sentences_hit += sum(hit)
        all_sentences += bool(sents) and all(hit)
        passages_hit += run is not None
        distinct[p] = run is not None
        per_item.append({"id": it["id"], "passage_is_run_of_rows": None if run is None else
                         {"split": run[0], "first_row_idx": run[1], "rows": run[2]},
                         "sentences": len(sents), "sentences_that_are_rows": sum(hit)})
    return {"items_whose_passage_is_a_run_of_rows": passages_hit,
            "distinct_passages": len(distinct), "distinct_passages_that_are_a_run_of_rows": sum(distinct.values()),
            "passage_sentences": sentences_total, "passage_sentences_that_are_rows": sentences_hit,
            "items_whose_every_sentence_is_a_row": all_sentences, "per_item": sorted(per_item, key=lambda x: x["id"])}


FLORES_MEANING = {
    "if_rows": ("If a passage is a verbatim run of FLORES-200 rows, then any model trained on FLORES-200, "
                "or on any corpus that contains it, has seen that passage, and an isiZulu or isiXhosa figure "
                "on items carrying such passages is a figure about text the model may have seen. The questions, "
                "options and answers are Belebele's and are not in FLORES-200, so passage exposure does not by "
                "itself mean the answers were seen."),
    "if_not_rows": ("If a passage is not a verbatim run of FLORES-200 rows under this normalisation, that "
                    "establishes only that this copy of the passage differs from the FLORES-200 rows as read; it "
                    "does not establish that the passage is unseen, because Belebele is itself public, FLORES-200 "
                    "is widely redistributed, and a model may have seen either, or a near-identical version."),
}


def tier_b2(items, network, requested):
    method = ("each exam item's passage (its source texts joined) is normalised (%s) and looked up among every "
              "run of 1 to %d consecutive rows within one split of FLORES-200, each row normalised the same way "
              "and the run joined with one space; separately, each passage sentence (split after . ! ? followed "
              "by whitespace, and on newlines, as in tier B) is looked up among the normalised single rows. Both "
              "are exact string equality after normalisation; no fuzzy match is used. Source: %s, configs %s, "
              "splits %s, read from the Hugging Face datasets server /rows endpoint without an account or key; "
              "every split must return its published row count, and the hub revision read before and after the "
              "rows must agree, before any figure is reported. A sentence the splitter cuts inside a FLORES-200 "
              "row (for example after an abbreviation) is a fragment and is not a row, so the sentence count is a "
              "lower bound on sentence exposure; the passage count is not affected by the splitter"
              % (NORMALISATION, FLORES_MAX_RUN, FLORES["dataset"], sorted(FLORES["configs"].values()),
                 sorted(FLORES["splits"])))
    out = {"method": method, "dataset": FLORES["dataset"], "meaning": FLORES_MEANING, "languages": {}}
    faults = []
    if not (network and requested):
        why = ("not run (network measurement): run with --network --flores to read FLORES-200 from the Hugging "
               "Face datasets server" if not network else
               "not run (not requested): run with --network --flores to read FLORES-200")
        for lang, config in sorted(FLORES["configs"].items()):
            out["languages"][lang] = {"config": config, "items": sum(it["lang"] == lang for it in items), "result": why}
        return out, faults
    try:
        before = flores_hub_revision()
    except FloresUnavailable as exc:
        before = {"revision": "not run (%s)" % exc}
    out["hub_metadata_before"] = before
    for lang, config in sorted(FLORES["configs"].items()):
        members = [it for it in items if it["lang"] == lang]
        entry = {"config": config, "items": len(members), "splits": {}}
        out["languages"][lang] = entry
        try:
            read = {}
            for split, want in sorted(FLORES["splits"].items()):
                got = flores_split(config, split)
                if got["num_rows_total"] != want or len(got["rows"]) != want:
                    raise FloresUnavailable("%s/%s returned %s rows (%d read), the published split is %d"
                                            % (config, split, got["num_rows_total"], len(got["rows"]), want))
                read[split] = got
        except FloresUnavailable as exc:
            reason = str(exc)
            if before.get("gated"):
                reason += ("; the hub API reports %s at revision %s as gated (%r), which means it cannot be read "
                           "without a Hugging Face account that has accepted its terms, and this check uses none by "
                           "design" % (FLORES["dataset"], before.get("revision"), before.get("gated")))
            entry.pop("splits")
            entry["result"] = "not run (network measurement): " + reason
            faults.append("FLORES-200 %s could not be read: %s" % (config, exc))
            continue
        for split, got in sorted(read.items()):
            entry["splits"][split] = {k: got[k] for k in ("num_rows_total", "text_field", "pages",
                                                          "response_bytes_sha256", "row_text_sha256")}
        entry["_rows"] = {split: got["rows"] for split, got in read.items()}
    try:
        after = flores_hub_revision()
    except FloresUnavailable as exc:
        after = {"revision": "not run (%s)" % exc}
    out["hub_metadata_after"] = after
    stable = before.get("revision") == after.get("revision") and not str(before.get("revision")).startswith("not run")
    for lang, entry in sorted(out["languages"].items()):
        rows = entry.pop("_rows", None)
        if rows is None:
            continue
        if not stable:
            entry["result"] = ("not run (network measurement): the hub revision of %s was %s before the rows were "
                               "read and %s after, so the rows cannot be tied to one revision"
                               % (FLORES["dataset"], before.get("revision"), after.get("revision")))
            faults.append("FLORES-200 revision could not be pinned for %s" % entry["config"])
            continue
        members = [it for it in items if it["lang"] == lang]
        row_set, runs = flores_index(rows)
        res = flores_overlap(members, row_set, runs)
        n = len(members)
        entry.update(result="measured", revision=before["revision"], normalised_distinct_rows=len(row_set), **res)
        entry["share_items_whose_passage_is_a_run_of_rows_pct"] = round(100.0 * res["items_whose_passage_is_a_run_of_rows"] / n, 3)
        entry["share_passage_sentences_that_are_rows_pct"] = round(
            100.0 * res["passage_sentences_that_are_rows"] / max(1, res["passage_sentences"]), 3)
    return out, faults


# ---------------------------------------------------------------- self test


def self_test():
    """Every detector is fed a case it must fire on and a case it must not. A check never shown to fail
    proves nothing."""
    failures = []
    a = {"id": "t-a", "lang": "en", "question": "Who signed it?", "sources": [{"text": "Rollo signed it. Then he left."}]}
    b = {"id": "t-b", "lang": "en", "question": "WHO signed  it", "sources": [{"text": "rollo signed it, then he left"}]}
    c = {"id": "t-c", "lang": "en", "question": "When did he leave?", "sources": [{"text": "Rollo signed it. Then he left."}]}
    if exact_duplicates([a, b])["groups_within_axis"] != 1:
        failures.append("exact duplicate not detected after normalisation")
    if exact_duplicates([a, c])["groups_within_axis"] != 0:
        failures.append("two questions on one passage reported as an exact duplicate")
    nd = near_duplicates([a, b, c])
    if nd["question_text"]["axes"]["en_squad"]["pairs"] != 1:
        failures.append("question near duplicate not detected, or a different question reported")
    if nd["combined_excluding_shared_passages"]["axes"]["en_squad"]["pairs"] != 0:
        failures.append("combined metric counted a pair that shares a passage")
    e = dict(c, id="t-e", sources=[{"text": "Something else entirely happened here."}])
    if near_duplicates([a, e])["passage_text"]["axes"]["en_squad"]["pairs"] != 0:
        failures.append("passage near duplicate reported for unrelated passages")
    if passage_reuse([a, c, e])["axes"]["en_squad"]["passages_carrying_more_than_one_item"] != 1:
        failures.append("passage reuse not detected")
    zu = {"id": "t-z", "lang": "zu", "question": "Ubani?\nA. x\nB. y\nC. z\nD. w\nChoose A, B, C or D.",
          "opts": ["x", "y", "z", "w"], "sources": [{"text": "Ngiyabonga kakhulu. Umama uyapheka."}]}
    norm = {normalise("ngiyabonga kakhulu"): "ngiyabonga kakhulu"}
    if len(overlap([zu], norm)) != 1:
        failures.append("transcript overlap on a passage sentence not detected")
    if overlap([zu], {normalise("akukho lutho"): "akukho lutho"}):
        failures.append("transcript overlap reported where none exists")
    if len(overlap([zu], {"ubani": "Ubani"})) != 1:
        failures.append("transcript overlap on the question stem not detected")
    bad = "| Items held back | 312 |\n| By language | isiZulu 112, isiXhosa 199 |\n| By suite | Belebele, all 312 |\n" \
          "| By item type | four-option multiple choice, all 312 |\n| By gold letter | A 70, B 94, C 77, D 71 |\n"
    got, _ = parse_manifest(bad)
    if got is None or sum(got["lang"].values()) == got["total"]:
        failures.append("manifest arithmetic check accepted a language split that does not sum")
    rows, runs = flores_index({"dev": ["Ngiyabonga kakhulu.", "Umama uyapheka.", "Izulu liyana."]})
    r = flores_overlap([zu], rows, runs)
    if r["items_whose_passage_is_a_run_of_rows"] != 1 or r["passage_sentences_that_are_rows"] != 2:
        failures.append("FLORES-200 passage made of two consecutive rows not detected")
    rows, runs = flores_index({"dev": ["Ngiyabonga kakhulu.", "Izulu liyana.", "Umama uyapheka."]})
    r = flores_overlap([zu], rows, runs)
    if r["items_whose_passage_is_a_run_of_rows"] != 0 or r["passage_sentences_that_are_rows"] != 2:
        failures.append("FLORES-200 passage counted from rows that are not consecutive, or its sentences missed")
    rows, runs = flores_index({"dev": ["Akukho lutho lapha.", "Izulu liyana."]})
    r = flores_overlap([zu], rows, runs)
    if r["items_whose_passage_is_a_run_of_rows"] or r["passage_sentences_that_are_rows"]:
        failures.append("FLORES-200 overlap reported where none exists")
    return {"cases": 14, "failures": failures, "ok": not failures}


# ---------------------------------------------------------------- report


def build(network, flores=False):
    status = 0
    inputs, input_faults = verify_inputs()
    report = {"command": "python3 contamination/check.py" + (" --network" if network else "") + (" --flores" if flores else ""),
              "inputs": inputs, "tier_c_what_this_cannot_establish": TIER_C, "faults": []}
    selft = self_test()
    report["self_test"] = selft
    if input_faults:
        report["faults"] = input_faults
        report["tier_a"] = "not run (an input failed its sha256 or row count)"
        report["tier_b"] = report["tier_b2_flores"] = "not run (an input failed its sha256 or row count)"
        report["exit_status"] = 2
        return report
    items = load_items()
    by_axis = {}
    for it in items:
        by_axis[AXES[it["lang"]]] = by_axis.get(AXES[it["lang"]], 0) + 1
    if by_axis != AXIS_ROWS:
        report["faults"] = ["axis row counts %s, pinned %s" % (by_axis, AXIS_ROWS)]
        report["tier_a"] = report["tier_b"] = report["tier_b2_flores"] = "not run (axis row counts differ from the pinned ones)"
        report["exit_status"] = 2
        return report
    faults = []
    if not selft["ok"]:
        faults += ["self test: %s" % f for f in selft["failures"]]
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        faults.append("item ids are not unique: %d ids, %d distinct" % (len(ids), len(set(ids))))
    with open(os.path.join(ROOT, "holdout/MANIFEST.md"), encoding="utf-8") as fh:
        manifest_text = fh.read()
    with open(os.path.join(ROOT, "exam/run-manifest-20261214.json"), encoding="utf-8") as fh:
        run_manifest = json.load(fh)
    hold, hold_faults, findings = holdout_consistency(items, manifest_text, run_manifest)
    faults += hold_faults
    report["tier_a"] = {
        "items_by_axis": dict(sorted(by_axis.items())),
        "item_ids_unique": len(set(ids)) == len(ids),
        "exact_duplicates": exact_duplicates(items),
        "near_duplicates": near_duplicates(items),
        "passage_reuse": passage_reuse(items),
        "parallel_halves": parallel_pairs(items),
        "holdout_consistency": hold,
    }
    if faults:
        status = 3
    mod = load_archive_module()
    tb, tb_faults = tier_b(items, network, mod)
    report["tier_b"] = tb
    if tb_faults:
        faults += tb_faults
        status = 2 if status == 0 else status
    tb2, tb2_faults = tier_b2(items, network, flores)
    report["tier_b2_flores"] = tb2
    if tb2_faults:
        faults += tb2_faults
        status = 2 if status == 0 else status
    report["faults"] = faults
    report["findings"] = findings
    report["exit_status"] = status
    return report


def summary(r):
    lines = [r["command"], ""]
    lines.append("inputs:")
    for rel, e in sorted(r["inputs"].items()):
        lines.append("  %s sha256 %s %s" % (rel, e["measured_sha256"], "ok" if e.get("sha256_ok") else "MISMATCH"))
    lines.append("self test: %s (%d cases)" % ("ok" if r["self_test"]["ok"] else "FAILED " + "; ".join(r["self_test"]["failures"]),
                                               r["self_test"]["cases"]))
    a = r["tier_a"]
    if isinstance(a, str):
        lines.append("tier A: " + a)
    else:
        ed = a["exact_duplicates"]
        lines.append("tier A, exact duplicates: %d groups within an axis, %d across axes"
                     % (ed["groups_within_axis"], ed["groups_across_axes"]))
        nd = a["near_duplicates"]
        for key in ("question_text", "passage_text", "combined_excluding_shared_passages"):
            for axis, v in sorted(nd[key]["axes"].items()):
                hp = v["highest_pair_compared"]
                lines.append("tier A, near duplicates (%s, Jaccard >= %.2f), %s: %d pairs, %d ids%s; highest pair "
                             "compared %s at %.4f%s"
                             % (key, nd["threshold"], axis, v["pairs"], v["ids_involved"],
                                "" if not v["pairs"] else " (" + "; ".join(
                                    "%s %.4f" % (" / ".join(p["ids"]), p["jaccard"]) for p in v["pair_list"]) + ")",
                                " / ".join(hp["ids"]), hp["jaccard"],
                                "" if "shared_passage_pairs_excluded_that_reached_threshold" not in v else
                                "; %d shared-passage pairs excluded that would have reached the threshold"
                                % v["shared_passage_pairs_excluded_that_reached_threshold"]))
        pr = a["passage_reuse"]
        for axis, v in sorted(pr["axes"].items()):
            lines.append("tier A, passage reuse, %s: %d distinct passages, %d carry more than one item, %d items on them"
                         % (axis, v["distinct_passages"], v["passages_carrying_more_than_one_item"], v["items_on_those_passages"]))
        pp = a["parallel_halves"]
        lines.append("tier A, parallel halves: gold agrees on %d of %d pairs, question number on %d"
                     % (pp["gold_letter_agrees"], pp["pairs"], pp["question_number_agrees"]))
        h = a["holdout_consistency"]
        for name, ok in sorted(h.get("checks", {}).items()):
            lines.append("tier A, holdout check %s: %s" % (name, "ok" if ok else "FAILED"))
        for f in r.get("findings", []):
            lines.append("finding: " + f)
    b = r["tier_b"]
    if isinstance(b, str):
        lines.append("tier B: " + b)
    else:
        for lang, e in sorted(b["languages"].items()):
            if e.get("result") == "measured":
                lines.append("tier B, %s: %d of %d items (%.3f per cent) overlap the NCHLT %s train split; item %s, "
                             "bitstream %s, %s sha256 %s"
                             % (lang, e["items_with_overlap"], e["items"], e["share_pct"], e["nchlt_code"],
                                e["archive_item_uuid"], e["bitstream_id"], e["train_member"]["path"],
                                e["train_member"]["sha256"]))
            else:
                lines.append("tier B, %s: %s" % (lang, e["result"]))
        lines.append("tier B, en: " + b["english"]["exposure"])
    b2 = r.get("tier_b2_flores")
    if isinstance(b2, str):
        lines.append("tier B2: " + b2)
    elif b2:
        for lang, e in sorted(b2["languages"].items()):
            if e.get("result") == "measured":
                lines.append("tier B2, %s: %d of %d items (%.3f per cent) have a passage that is a verbatim run of "
                             "FLORES-200 rows (%d of %d distinct passages); %d of %d passage sentences (%.3f per cent) "
                             "are verbatim rows; %s %s at revision %s, splits %s"
                             % (lang, e["items_whose_passage_is_a_run_of_rows"], e["items"],
                                e["share_items_whose_passage_is_a_run_of_rows_pct"],
                                e["distinct_passages_that_are_a_run_of_rows"], e["distinct_passages"],
                                e["passage_sentences_that_are_rows"], e["passage_sentences"],
                                e["share_passage_sentences_that_are_rows_pct"], b2["dataset"], e["config"],
                                e["revision"], ", ".join("%s sha256 %s" % (s, v["response_bytes_sha256"])
                                                         for s, v in sorted(e["splits"].items()))))
            else:
                lines.append("tier B2, %s (%s %s): %s" % (lang, b2["dataset"], e["config"], e["result"]))
    for f in r["faults"]:
        lines.append("fault: " + f)
    lines.append("")
    lines.append("tier C: " + r["tier_c_what_this_cannot_establish"])
    lines.append("exit status %d" % r["exit_status"])
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Contamination check for the 800-item exam.")
    ap.add_argument("--network", action="store_true", help="also run tier B against the NCHLT train splits")
    ap.add_argument("--flores", action="store_true", help="with --network, also run tier B2 against FLORES-200")
    ap.add_argument("--out", default=DEFAULT_OUT, help="report path, inside contamination/ (default %(default)s)")
    args = ap.parse_args(argv)
    out = os.path.abspath(args.out)
    if os.path.commonpath([out, HERE]) != HERE:
        print("error: --out must be inside %s" % HERE, file=sys.stderr)
        return 2
    report = build(args.network, args.flores)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    print(summary(report))
    return report["exit_status"]


if __name__ == "__main__":
    raise SystemExit(main())
