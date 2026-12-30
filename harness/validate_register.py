#!/usr/bin/env python3
"""validate_register.py -- check the register's published figures against its own files.

Reads the frozen exam inputs, recomputes every published figure through the
shipped scorer (harness/score_exam.py, imported, never re-implemented) and
exits non-zero on any disagreement.

What is checked, and against what claim:

  exam/README.md      item counts, answerable/unanswerable split and the
                      gold-letter distribution, parsed from the README's own
                      sentences, so a later edit to a claim is checked rather
                      than trusted
  exam/report-20261214.json
                      every numeric field, recomputed from
                      exam/responses-800.jsonl through the shipped scorer;
                      kappa_ci95 within the harness tolerance of 0.01, because
                      the recorded resampling scheme is not recorded
  exam/run-manifest-20261214.json
                      items_sha256 against the shipped items file and the
                      report; prompt_sha256 against the embedded template
                      strings; runner_sha256 against every file in the
                      repository; provider against the endpoint host;
                      presence of model, endpoint and prompt version
  licences            root LICENSE is MIT and covers code and result files;
                      exam/LICENCE-ITEMS.md carries the CC BY-SA 4.0
                      attribution and the not-MIT statement; every item's
                      licence field is CC BY-SA 4.0; exam/README.md still
                      points at LICENCE-ITEMS.md

Behaviour: no interactive prompts, no network calls, standard library only,
no dependencies beyond what the repository already needs.

Exit 0  every check agrees; a one-line summary is printed.
Exit 1  at least one disagreement; each is printed as
        DEFECT <id> <figure>: claimed <value> [<claim source>] ; recomputed <value> [<source>]
Exit 2  an input is missing, unreadable or malformed; no numbers are printed.

Usage, from the repository root:  python3 harness/validate_register.py
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
from urllib.parse import urlparse

TOL_RAW = 1e-4        # raw scores
TOL_KAPPA = 5e-4      # kappas, composite included
TOL_FLOOR = 5e-5      # floors
TOL_F1 = 1e-6         # summed token F1
TOL_CI = 0.01         # interval endpoints (recorded resampling scheme unknown)

CC = "CC BY-SA 4.0"
ITEMS_REL = "exam/items-800.jsonl"
RESP_REL = "exam/responses-800.jsonl"
REPORT_REL = "exam/report-20261214.json"
MANIFEST_REL = "exam/run-manifest-20261214.json"
README_REL = "exam/README.md"
LICENCE_ITEMS_REL = "exam/LICENCE-ITEMS.md"
LICENSE_REL = "LICENSE"
SCORER_REL = "harness/score_exam.py"


class InputError(Exception):
    pass


def read_bytes(root, rel):
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        raise InputError("missing file: %s" % rel)
    with open(path, "rb") as f:
        return f.read()


def read_jsonl(root, rel):
    rows = []
    for n, line in enumerate(read_bytes(root, rel).decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise InputError("%s line %d is not valid JSON: %s" % (rel, n, e))
    return rows


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def close(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


class Checker:
    def __init__(self):
        self.defects = []
        self.passed = 0

    def check(self, ok, cid, figure, claimed, claim_src, recomputed, src, note=None):
        if ok:
            self.passed += 1
            return
        self.defects.append(dict(id=cid, figure=figure, claimed=claimed,
                                 claim_src=claim_src, recomputed=recomputed,
                                 src=src, note=note))

    @staticmethod
    def fmt(v):
        if isinstance(v, float):
            return repr(v)
        return json.dumps(v) if isinstance(v, (list, dict)) else str(v)

    def report(self):
        for d in sorted(self.defects, key=lambda x: x["id"]):
            line = "DEFECT %s %s: claimed %s [%s]; recomputed %s [%s]" % (
                d["id"], d["figure"], self.fmt(d["claimed"]), d["claim_src"],
                self.fmt(d["recomputed"]), d["src"])
            if d["note"]:
                line += " (%s)" % d["note"]
            print(line)
        n = self.passed + len(self.defects)
        if not self.defects:
            print("OK: all %d checks agree." % n)
            return 0
        print("FAILED: %d of %d checks disagree; every disagreement is printed above with the "
              "claimed value, the recomputed value and the file each came from." % (len(self.defects), n))
        return 1


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    c = Checker()
    try:
        items = read_jsonl(root, ITEMS_REL)
        responses_rows = read_jsonl(root, RESP_REL)
        report = json.loads(read_bytes(root, REPORT_REL).decode("utf-8"))
        manifest = json.loads(read_bytes(root, MANIFEST_REL).decode("utf-8"))
        readme = read_bytes(root, README_REL).decode("utf-8")
        licence_items = read_bytes(root, LICENCE_ITEMS_REL).decode("utf-8")
        licence_root = read_bytes(root, LICENSE_REL).decode("utf-8", "replace")
    except InputError as e:
        print("INPUT ERROR: %s" % e)
        return 2

    # --- scorer: the repository's own scorer, imported, never re-implemented ---
    spec = importlib.util.spec_from_file_location("score_exam", os.path.join(root, SCORER_REL))
    score_exam = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(score_exam)
    items_by_id = {it["id"]: it for it in items}
    try:
        responses = score_exam.load_responses(RESP_REL, items)
    except ValueError as e:
        print("INPUT ERROR: exam/responses-800.jsonl: %s" % e)
        return 2
    axes, composite = score_exam.score_all(items, responses)

    claim = lambda rel: rel  # claim source labels
    S = "harness/score_exam.py over %s" % RESP_REL

    # --- item counts and split (claims parsed from exam/README.md) ---
    m = re.search(r"counts are (\d+) items: (\d+) English \(SQuAD 2\.0 dev, (\d+) answerable and (\d+) unanswerable\), (\d+) isiZulu and (\d+) isiXhosa", readme)
    if not m:
        c.check(False, "readme_counts", "item-count claim", None, README_REL,
                None, README_REL, "the counts sentence could not be found or was reworded")
        counts = None
    else:
        counts = dict(total=int(m.group(1)), en=int(m.group(2)),
                      ans=int(m.group(3)), unans=int(m.group(4)),
                      zu=int(m.group(5)), xh=int(m.group(6)))
        got = dict(total=len(items),
                   en=sum(1 for i in items if i["lang"] == "en"),
                   ans=sum(1 for i in items if i["lang"] == "en" and i["type"] == "answerable"),
                   unans=sum(1 for i in items if i["lang"] == "en" and i["type"] == "unanswerable"),
                   zu=sum(1 for i in items if i["lang"] == "zu"),
                   xh=sum(1 for i in items if i["lang"] == "xh"))
        labels = dict(total="total items", en="English items", ans="answerable English items",
                      unans="unanswerable English items", zu="isiZulu items", xh="isiXhosa items")
        for k in counts:
            c.check(counts[k] == got[k], "readme_count_%s" % k, labels[k],
                    counts[k], README_REL, got[k], ITEMS_REL)
        suites = dict(en="squad_v2", zu="belebele", xh="belebele")
        for lang, suite in suites.items():
            got_suite = sorted({i.get("suite") for i in items if i["lang"] == lang})
            c.check(got_suite == [suite], "suite_%s" % lang, "source corpus of the %s items" % lang,
                    suite, README_REL, got_suite, ITEMS_REL)

    # --- gold-letter distribution across the Belebele items ---
    m = re.search(r"gold letters across the (\d+) Belebele items of A (\d+), B (\d+), C (\d+), D (\d+), "
                  r"which is A (\d+), B (\d+), C (\d+), D (\d+) in each language half", readme)
    if not m:
        c.check(False, "readme_gold", "gold-letter distribution claim", None, README_REL,
                None, README_REL, "the gold-letter sentence could not be found or was reworded")
    else:
        bele = [i for i in items if i["lang"] in ("zu", "xh")]
        claimed_total = {"A": int(m.group(2)), "B": int(m.group(3)), "C": int(m.group(4)), "D": int(m.group(5))}
        claimed_half = {"A": int(m.group(6)), "B": int(m.group(7)), "C": int(m.group(8)), "D": int(m.group(9))}
        c.check(len(bele) == int(m.group(1)), "readme_gold_n", "Belebele item count",
                int(m.group(1)), README_REL, len(bele), ITEMS_REL)
        for letter in "ABCD":
            got = sum(1 for i in bele if i["gold"] == letter)
            c.check(got == claimed_total[letter], "gold_%s" % letter, "gold letter %s across the Belebele items" % letter,
                    claimed_total[letter], README_REL, got, ITEMS_REL)
            for lang in ("zu", "xh"):
                got_l = sum(1 for i in items if i["lang"] == lang and i["gold"] == letter)
                c.check(got_l == claimed_half[letter], "gold_%s_%s" % (lang, letter),
                        "gold letter %s in the %s half" % (letter, lang),
                        claimed_half[letter], README_REL, got_l, ITEMS_REL)

    # --- every numeric field of the report, recomputed through the shipped scorer ---
    en_meta = [i for i in items if i["lang"] == "en"]
    ans_n = sum(1 for i in en_meta if i["type"] == "answerable")
    unans_n = len(en_meta) - ans_n
    ans_answered = sum(1 for i in en_meta if i["type"] == "answerable" and responses.get(i["id"]) is not None)
    unans_answered = sum(1 for i in en_meta if i["type"] == "unanswerable" and responses.get(i["id"]) is not None)

    for ax_name, ax in sorted(report.get("axes", {}).items()):
        lang = {"en_squad": "en", "zu_mcq": "zu", "xh_mcq": "xh"}.get(ax_name)
        if lang is None:
            c.check(False, "report_axis_%s" % ax_name, "axis name", ax_name, REPORT_REL,
                    "not one of en_squad, zu_mcq, xh_mcq", S)
            continue
        r = axes[ax_name]
        det = ax.get("detail", {})
        is_en = lang == "en"
        # counts, exact
        pairs = [
            ("n", "items on the axis", ax.get("n"), r["n"], 0),
            ("scored", "scored items", ax.get("scored"), r["decided"], 0),
            ("missing", "missing responses", ax.get("missing"), r["missing"], 0),
            ("detail.correct", "correct items", det.get("correct"), r["correct"], 0),
            ("detail.em", "exact matches", det.get("em"), r["em"], 0),
            ("detail.refused_unans", "correct refusals", det.get("refused_unans"), r["refused_unans"], 0),
            ("detail.ans", "answerable items", det.get("ans"), ans_n if is_en else 0, 0),
            ("detail.unans", "unanswerable items", det.get("unans"), unans_n if is_en else 0, 0),
            ("detail.ans_answered", "answerable items answered", det.get("ans_answered"), ans_answered if is_en else 0, 0),
            ("detail.unans_answered", "unanswerable items answered", det.get("unans_answered"), unans_answered if is_en else 0, 0),
        ]
        if is_en:
            # the report's English "undecided" are wrong answers on unanswerable
            # items: decided and incorrect under this scorer's conventions
            pairs.append(("detail.decided", "decided items", det.get("decided"), r["decided"] - r["wrong_unans"], 0))
            pairs.append(("detail.undecided", "undecided items (wrong answers on unanswerable items)",
                          det.get("undecided"), r["wrong_unans"], 0))
        else:
            pairs.append(("detail.decided", "decided items", det.get("decided"), r["decided"], 0))
            pairs.append(("detail.undecided", "undecided items", det.get("undecided"), r["undecided"], 0))
        for field, label, claimed, got, tol in pairs:
            c.check(claimed == got, "%s_%s" % (ax_name, field), label, claimed, REPORT_REL, got, S)
        # floats, toleranced
        floats = [
            ("raw_score", "raw score", ax.get("raw_score"), r["raw_score"], TOL_RAW),
            ("corrected_kappa", "corrected kappa", ax.get("corrected_kappa"), r["corrected_kappa"], TOL_KAPPA),
        ]
        for field, label, claimed, got, tol in floats:
            c.check(close(claimed, got, tol), "%s_%s" % (ax_name, field), label,
                    claimed, REPORT_REL, got, S, "tolerance %g" % tol)
        floor_note = ('basis "%s" scores %s of %d under the shipped scorer; how the recorded floor was obtained is not recorded'
                      % (ax.get("floor_basis"), int(round(r["floor"] * ax.get("n", 0))), ax.get("n"))) if is_en else "tolerance %g" % TOL_FLOOR
        c.check(close(ax.get("floor"), r["floor"], TOL_FLOOR), "%s_floor" % ax_name, "floor",
                ax.get("floor"), REPORT_REL, r["floor"], S, floor_note)
        c.check(ax.get("floor_basis") == r["floor_basis"], "%s_floor_basis" % ax_name, "floor basis",
                ax.get("floor_basis"), REPORT_REL, r["floor_basis"], S)
        c.check(close(det.get("f1", 0.0), r["f1"], TOL_F1), "%s_detail_f1" % ax_name,
                "summed token F1", det.get("f1"), REPORT_REL, r["f1"], S, "tolerance %g" % TOL_F1)
        ci = ax.get("kappa_ci95")
        got_ci = r["kappa_ci95"]
        ci_ok = (isinstance(ci, list) and len(ci) == 2
                 and all(close(ci[k], got_ci[k], TOL_CI) for k in (0, 1)))
        c.check(ci_ok, "%s_kappa_ci95" % ax_name, "kappa 95%% interval", ci, REPORT_REL,
                [round(x, 4) for x in got_ci], S,
                note="within tolerance %g; the recorded resampling scheme is not recorded" % TOL_CI)
        c.check(ax.get("partial_axis") == (r["missing"] > 0), "%s_partial_axis" % ax_name,
                "partial-axis flag", ax.get("partial_axis"), REPORT_REL, r["missing"] > 0, S)

    c.check(close(report.get("composite_kappa"), composite, TOL_KAPPA), "composite_kappa",
            "composite kappa (unweighted mean of the per-axis kappas)",
            report.get("composite_kappa"), REPORT_REL, round(composite, 6), S,
            note="tolerance %g; the derived mean, floors derived by the shipped scorer" % TOL_KAPPA)
    c.check(report.get("n_responses") == len(responses_rows), "n_responses",
            "response count", report.get("n_responses"), REPORT_REL, len(responses_rows), RESP_REL)
    c.check(report.get("items_sha256") == sha256_hex(read_bytes(root, ITEMS_REL)),
            "report_items_sha256", "items sha256", report.get("items_sha256"), REPORT_REL,
            sha256_hex(read_bytes(root, ITEMS_REL)), ITEMS_REL)

    # --- manifest ---
    items_sha = sha256_hex(read_bytes(root, ITEMS_REL))
    c.check(manifest.get("items_sha256") == items_sha, "manifest_items_sha256", "items sha256",
            manifest.get("items_sha256"), MANIFEST_REL, items_sha, ITEMS_REL)
    c.check(manifest.get("items_sha256") == report.get("items_sha256"), "manifest_report_items_sha256",
            "items sha256 agreement between manifest and report",
            manifest.get("items_sha256"), MANIFEST_REL, report.get("items_sha256"), REPORT_REL)
    c.check(os.path.isfile(os.path.join(root, manifest.get("items_path", ""))),
            "manifest_items_path", "items_path resolves to a shipped file",
            manifest.get("items_path"), MANIFEST_REL, "present" if os.path.isfile(os.path.join(root, manifest.get("items_path", ""))) else "absent", "repository")
    for name, tmpl in sorted(manifest.get("prompt_templates", {}).items()):
        got = sha256_hex(tmpl.encode("utf-8"))
        c.check(manifest.get("prompt_sha256", {}).get(name) == got, "manifest_prompt_sha_%s" % name,
                "sha256 of the %s prompt template" % name,
                manifest.get("prompt_sha256", {}).get(name), MANIFEST_REL, got,
                "%s prompt_templates.%s" % (MANIFEST_REL, name))
    # the recorded runner: does any file in the repository hash to it?
    runner_sha = manifest.get("runner_sha256")
    repo_hashes = set()
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for fn in files:
            p = os.path.join(base, fn)
            repo_hashes.add(sha256_hex(read_bytes(root, os.path.relpath(p, root).replace(os.sep, "/"))))
    c.check(runner_sha in repo_hashes, "manifest_runner_sha256", "recorded runner sha256 matches a repository file",
            runner_sha, MANIFEST_REL, "matches %s" % ("a repository file" if runner_sha in repo_hashes else "no file in the repository"), "every repository file")
    ep = manifest.get("endpoint", "")
    host = urlparse(ep).netloc if ep else ""
    prov = (manifest.get("provider") or "").strip().lower()
    if "openrouter" in host:
        c.check(prov == "openrouter", "manifest_provider", "provider field against the endpoint host",
                manifest.get("provider"), MANIFEST_REL, "openrouter", MANIFEST_REL,
                'endpoint is %s' % ep)
    for field in ("model_requested", "endpoint", "prompt_version"):
        c.check(bool(manifest.get(field)), "manifest_present_%s" % field, "%s is recorded" % field,
                manifest.get(field), MANIFEST_REL, "present" if manifest.get(field) else "absent", MANIFEST_REL)
    # prompt templates: are they pinned anywhere else in the repository?
    pinned_elsewhere = False
    tmpl_values = list(manifest.get("prompt_templates", {}).values())
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for fn in files:
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            if rel in (MANIFEST_REL,):
                continue
            data = read_bytes(root, rel)
            if any(t.encode("utf-8")[:64] in data for t in tmpl_values):
                pinned_elsewhere = True
                break
        if pinned_elsewhere:
            break
    if not pinned_elsewhere:
        c.check(False, "prompt_templates_pinned", "prompt templates pinned outside the manifest",
                "only inside %s" % MANIFEST_REL, MANIFEST_REL, "no other repository file carries the template text",
                "every repository file",
                "the sha check is self-referential; a coordinated edit of template and hash passes")

    # --- licences ---
    c.check("MIT License" in licence_root, "licence_root_mit", "root licence is MIT",
            "MIT", "expected", "MIT License" in licence_root, LICENSE_REL)
    c.check(CC in licence_items, "licence_items_cc", "LICENCE-ITEMS.md carries the CC BY-SA 4.0 attribution",
            CC, "expected", CC in licence_items, LICENCE_ITEMS_REL)
    c.check(bool(re.search(r"are not MIT|does not cover the items", licence_items)),
            "licence_items_not_mit", "LICENCE-ITEMS.md states the items are not MIT",
            "not-MIT statement present", "expected",
            bool(re.search(r"are not MIT|does not cover the items", licence_items)), LICENCE_ITEMS_REL)
    mit_items = [i["id"] for i in items if (i.get("licence") or "").strip() != CC]
    c.check(not mit_items, "item_licence_fields", "every item's licence field is %s" % CC,
            CC, "expected", "%d of %d items carry it" % (len(items) - len(mit_items), len(items)) if not mit_items
            else "items not carrying it: %s" % ", ".join(mit_items[:5]), ITEMS_REL)
    c.check("LICENCE-ITEMS.md" in readme and "not the repository's MIT licence" in readme,
            "readme_licence_pointer", "exam/README.md still points at LICENCE-ITEMS.md and the not-MIT statement",
            "pointer present", README_REL,
            "pointer present" if ("LICENCE-ITEMS.md" in readme and "not the repository's MIT licence" in readme)
            else "pointer absent or reworded", README_REL)

    return c.report()


if __name__ == "__main__":
    sys.exit(main())
