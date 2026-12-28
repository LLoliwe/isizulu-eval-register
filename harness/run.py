#!/usr/bin/env python3
"""Single entry point: python3 harness/run.py

Order of work: verify every pinned input (sha256, row count, existence);
score the exam; compare with the recorded report; write harness/out/report.json
and harness/out/claims.json; print the table and the findings.

Exit codes: 0 every offline claim reproduces within its pinned tolerance,
2 an input failed verification or could not be read (no numbers are printed), 3 a check failed.
--network also runs scripts/nchlt_archive_counts.py and scripts/split_overlap.py.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import claims  # noqa: E402
import score_exam as sx  # noqa: E402

LANGS = "afr eng nbl nso sot ssw tsn tso ven xho zul".split()
NOT_RUN = "not run (network measurement)"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(root, pins):
    """Return a list of problems; empty means every pin holds."""
    problems = []
    if pins["seed"] != sx.SEED or pins["bootstrap_resamples"] != sx.RESAMPLES:
        problems.append("pins seed/resamples differ from score_exam constants")
    for name, a in sorted(pins["artefacts"].items()):
        path = os.path.join(root, a["path"])
        if not os.path.isfile(path):
            problems.append("%s: file missing: %s" % (name, a["path"]))
            continue
        got = sha256_file(path)
        if got != a["sha256"]:
            problems.append("%s: sha256 mismatch for %s\n    pinned  %s\n    actual  %s" % (name, a["path"], a["sha256"], got))
        if a["rows"] is not None:
            with open(path, encoding="utf-8") as f:
                n = sum(1 for line in f if line.strip())
            if n != a["rows"]:
                problems.append("%s: row count mismatch for %s: pinned %d, actual %d" % (name, a["path"], a["rows"], n))
    return problems


def within(a, b, tol):
    return abs(a - b) <= tol


def run_checks(pins, items_sha, manifest, axes, composite_derived, composite_recorded):
    tol = pins["artefacts"]["report"]["tolerance"]
    rec = pins["artefacts"]["report"]["recorded"]
    checks, detail = {}, {}

    def put(cid, ok, harness, recorded):
        checks[cid] = bool(ok)
        detail[cid] = {"harness": harness, "recorded": recorded, "ok": bool(ok)}

    for name, lang in sx.AXES:
        a, r = axes[name], rec["axes"][name]
        p = lang
        put(p + "_raw", within(a["raw_score"], r["raw_score"], tol["raw"]), a["raw_score"], r["raw_score"])
        put(p + "_floor", within(a["floor"], r["floor"], tol["floor"]), a["floor"], r["floor"])
        if lang == "en":
            put("en_kappa_derived_floor", within(a["corrected_kappa"], r["corrected_kappa"], tol["kappa"]), a["corrected_kappa"], r["corrected_kappa"])
            k_rec = sx.kappa(a["raw_score"], r["floor"])
            put("en_kappa_recorded_floor", within(k_rec, r["corrected_kappa"], tol["kappa"]), k_rec, r["corrected_kappa"])
            put("en_em", a["em"] == r["em"], a["em"], r["em"])
            put("en_f1", within(a["f1"], r["f1"], tol["f1"]), a["f1"], r["f1"])
            put("en_refusals", a["refused_unans"] == r["refused_unans"], a["refused_unans"], r["refused_unans"])
            put("en_undecided", a["wrong_unans"] == r["undecided"], a["wrong_unans"], r["undecided"])
            put("en_correct", a["correct"] == r["correct"], a["correct"], r["correct"])
        else:
            put(p + "_kappa", within(a["corrected_kappa"], r["corrected_kappa"], tol["kappa"]), a["corrected_kappa"], r["corrected_kappa"])
            put(p + "_correct", a["correct"] == r["correct"], a["correct"], r["correct"])
            put(p + "_decided", a["decided"] == r["decided"], a["decided"], r["decided"])
            put(p + "_undecided", a["undecided"] == r["undecided"], a["undecided"], r["undecided"])
        put(p + "_missing", a["missing"] == r["missing"], a["missing"], r["missing"])
        ci_ok = all(within(h, x, tol["ci"]) for h, x in zip(a["kappa_ci95"], r["kappa_ci95"]))
        put("ci_" + p, ci_ok, a["kappa_ci95"], r["kappa_ci95"])
    # The headline check uses the derived floor, as the method states. The recorded-floor
    # composite is a separate, named diagnostic and cannot stand in for it.
    put("composite", within(composite_derived, rec["composite_kappa"], tol["kappa"]), composite_derived, rec["composite_kappa"])
    put("composite_recorded_floor", within(composite_recorded, rec["composite_kappa"], tol["kappa"]), composite_recorded, rec["composite_kappa"])
    put("items_sha_vs_report", items_sha == rec["items_sha256"], items_sha, rec["items_sha256"])
    put("manifest_items_sha", items_sha == manifest["items_sha256"], items_sha, manifest["items_sha256"])
    return checks, detail


CALL_TIMEOUT = 300      # seconds per script call
TOTAL_TIMEOUT = 3600    # seconds for all 22 calls together


def run_script(root, args, timeout=CALL_TIMEOUT):
    try:
        proc = subprocess.run([sys.executable] + args, cwd=root, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("timed out after %ss" % timeout)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()[-300:]
        try:  # split_overlap.py puts the failed languages in its JSON output
            failed = json.loads(proc.stdout).get("failed")
            if failed:
                detail = "failed languages %s; %s" % (failed, detail)
        except (ValueError, AttributeError):
            pass
        raise RuntimeError("exit %d: %s" % (proc.returncode, detail))
    return json.loads(proc.stdout)


def network_checks(root, pins, script=run_script, total_timeout=TOTAL_TIMEOUT, clock=time.monotonic):
    """Return ({check id: bool}, {check id: message}). A language that errors is a failure, never a match."""
    def load(name):
        with open(os.path.join(root, pins["artefacts"][name]["path"]), encoding="utf-8") as f:
            return json.load(f)["languages"]
    hours_rec, over_rec = load("nchlt_hours"), load("nchlt_split_overlap")
    t_hours = pins["artefacts"]["nchlt_hours"]["tolerance"]
    t_over = pins["artefacts"]["nchlt_split_overlap"]["tolerance"]
    ok, msg = {}, {}
    start = clock()

    def call(args):
        left = total_timeout - (clock() - start)
        if left <= 0:
            raise RuntimeError("overall network deadline of %ss exceeded" % total_timeout)
        return script(root, args, timeout=min(CALL_TIMEOUT, left))

    for code in LANGS:
        cid = "net_hours_" + code
        try:
            m = call(["scripts/nchlt_archive_counts.py", "--lang", code, "--json"])
            r = hours_rec[code]
            diffs = []
            if not within(m["totals"]["hours"], r["hours"], t_hours["hours"]):
                diffs.append("hours %s vs %s" % (m["totals"]["hours"], r["hours"]))
            if m["totals"]["speakers"] != r["speakers"]:
                diffs.append("speakers %s vs %s" % (m["totals"]["speakers"], r["speakers"]))
            for split in ("train", "test"):
                for key in ("recordings", "distinct_transcripts"):
                    if m[split][key] != r[split][key]:
                        diffs.append("%s %s %s vs %s" % (split, key, m[split][key], r[split][key]))
            ok[cid], msg[cid] = not diffs, "match" if not diffs else "mismatch: " + "; ".join(diffs)
        except Exception as e:  # any failure to run or parse is a failure, not a match
            ok[cid], msg[cid] = False, "could not run: %s" % e
        cid = "net_overlap_" + code
        try:
            out = call(["scripts/split_overlap.py", "--lang", code, "--json"])
            rows = [x for x in out["rows"] if x["language"] == code]
            if not rows:
                raise RuntimeError("no row for %s; failed: %s" % (code, out.get("failed")))
            m, r = rows[0], over_rec[code]
            diffs = []
            for key in ("train_transcripts", "test_transcripts", "shared_transcripts", "test_transcripts_ge5_words", "shared_transcripts_ge5_words"):
                if m[key] != r[key]:
                    diffs.append("%s %s vs %s" % (key, m[key], r[key]))
            for key in ("test_share_pct", "test_hours_share_pct"):
                if not within(m[key], r[key], t_over["overlap_pct"]):
                    diffs.append("%s %s vs %s" % (key, m[key], r[key]))
            for b, rb in r["buckets"].items():
                mb = m["buckets"][b]
                if mb["test"] != rb["test"] or mb["shared"] != rb["shared"] or not within(mb["share_pct"], rb["share_pct"], t_over["overlap_pct"]):
                    diffs.append("bucket %s differs" % b)
            ok[cid], msg[cid] = not diffs, "match" if not diffs else "mismatch: " + "; ".join(diffs)
        except Exception as e:
            ok[cid], msg[cid] = False, "could not run: %s" % e
    return ok, msg


def fmt_ci(ci):
    return "[%.4f, %.4f]" % (ci[0], ci[1])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Recompute the exam numbers from pinned inputs.")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="repository root (default: parent of harness/)")
    ap.add_argument("--out", default=None, help="output directory (default: <root>/harness/out)")
    ap.add_argument("--network", action="store_true", help="also run the NCHLT archive measurements")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    out_dir = args.out or os.path.join(root, "harness", "out")

    def refuse(lines):
        print("INPUT VERIFICATION FAILED. No numbers are printed.")
        for ln in lines:
            print("  " + ln)
        return 2

    try:
        with open(os.path.join(root, "harness", "pins.json"), encoding="utf-8") as f:
            pins = json.load(f)
        problems = verify(root, pins)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        return refuse(["pins.json unusable: %s: %s" % (type(e).__name__, e)])
    if problems:
        print("INPUT VERIFICATION FAILED. No numbers are printed.")
        for p in problems:
            print("  " + p)
        return 2

    art = pins["artefacts"]
    path = lambda n: os.path.join(root, art[n]["path"])  # noqa: E731
    try:
        items = sx.read_jsonl(path("items"))
        responses = sx.load_responses(path("responses"), items)
        with open(path("manifest"), encoding="utf-8") as f:
            manifest = json.load(f)
        items_sha = sha256_file(path("items"))
        axes, composite_derived = sx.score_all(items, responses)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError) as e:
        return refuse(["%s: %s" % (type(e).__name__, e)])
    rec = art["report"]["recorded"]
    composite_recorded = sum(
        sx.kappa(axes[n]["raw_score"], rec["axes"][n]["floor"]) if n == "en_squad" else axes[n]["corrected_kappa"]
        for n, _ in sx.AXES) / 3
    checks, detail = run_checks(pins, items_sha, manifest, axes, composite_derived, composite_recorded)

    net_ok, net_msg = (None, None)
    if args.network:
        net_ok, net_msg = network_checks(root, pins)
        for cid in net_ok:
            checks[cid] = net_ok[cid]
            detail[cid] = {"ok": net_ok[cid], "message": net_msg[cid]}

    en = axes["en_squad"]
    f1_diff = en["f1"] - rec["axes"]["en_squad"]["f1"]
    values = {
        "en_floor": en["floor"], "en_floor_correct": en["floor_correct"], "en_f1": en["f1"], "en_f1_diff": f1_diff,
        "en_kappa_derived_floor": en["corrected_kappa"],
        "en_kappa_recorded_floor": sx.kappa(en["raw_score"], rec["axes"]["en_squad"]["floor"]),
        "composite_derived_floor": composite_derived, "composite_recorded_floor": composite_recorded,
        "composite": composite_derived, "items_sha": items_sha, "manifest_items_sha": manifest["items_sha256"],
        "en_raw": en["raw_score"], "en_em": en["em"], "en_refusals": en["refused_unans"], "en_wrong_unans": en["wrong_unans"],
        "en_kappa": en["corrected_kappa"], "ci_en": en["kappa_ci95"], "lang_codes": LANGS,
    }
    for name, lang in sx.AXES:
        values["ci_gap_" + lang] = max(abs(h - x) for h, x in zip(axes[name]["kappa_ci95"], rec["axes"][name]["kappa_ci95"]))
    for ax in ("zu", "xh"):
        a = axes[ax + "_mcq"]
        values.update({ax + "_raw": a["raw_score"], ax + "_floor": a["floor"], ax + "_kappa": a["corrected_kappa"], "ci_" + ax: a["kappa_ci95"]})

    results = {"checks": checks, "values": values, "network": net_ok}
    claim_list = claims.build_claims(results)

    findings = []
    if manifest["items_sha256"] != items_sha:
        findings.append(
            "Manifest items_sha256 %s (items_path %s) differs from the shipped items file and the report: %s." % (
                manifest["items_sha256"], manifest["items_path"], items_sha))
    findings += [
        "English summed token F1: recorded %r, harness %r, difference %r (harness is lower by %.4f). The convention was not adjusted." % (
            rec["axes"]["en_squad"]["f1"], en["f1"], f1_diff, -f1_diff),
        "English floor: recorded %s (basis '%s'), derived %s (refuse-every-item scores %d of %d). Kappa is %.4f under the derived floor and %.4f under the recorded floor; recorded kappa is %s." % (
            rec["axes"]["en_squad"]["floor"], rec["axes"]["en_squad"]["floor_basis"], en["floor"], en["floor_correct"], en["n"],
            en["corrected_kappa"], values["en_kappa_recorded_floor"], rec["axes"]["en_squad"]["corrected_kappa"]),
        "Composite kappa: recorded %s; %.4f with the recorded English floor, %.4f with the derived floor." % (
            rec["composite_kappa"], composite_recorded, composite_derived),
    ]

    failed = sorted(c for c, ok in checks.items() if not ok)
    report = {
        "axes": axes, "composite_kappa_derived_floor": composite_derived, "composite_kappa_recorded_floor": composite_recorded,
        "recorded_composite_kappa": rec["composite_kappa"], "checks": detail, "failed_checks": failed, "findings": findings,
        "inputs": {n: {"path": a["path"], "sha256": a["sha256"]} for n, a in sorted(art.items())},
        "network": {"status": NOT_RUN} if net_ok is None else {"status": "run", "results": {k: net_msg[k] for k in sorted(net_msg)}},
        "seed": sx.SEED, "bootstrap_resamples": sx.RESAMPLES,
    }
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    with open(os.path.join(out_dir, "claims.json"), "w", encoding="utf-8") as f:
        json.dump({"claims": claim_list, "not_to_cite": claims.NOT_TO_CITE}, f, indent=2, sort_keys=True)
        f.write("\n")

    print("Inputs verified: %d pinned artefacts." % len(art))
    print()
    hdr = "%-8s %4s %7s %9s %8s %9s %9s %5s  %-18s %-18s" % (
        "axis", "n", "decided", "raw", "floor", "kappa", "recorded", "match", "recorded 95% CI", "harness 95% CI")
    print(hdr)
    for name, lang in sx.AXES:
        a, r = axes[name], rec["axes"][name]
        match = "yes" if checks[lang + ("_kappa_derived_floor" if lang == "en" else "_kappa")] else "no"
        print("%-8s %4d %7d %9.4f %8.4f %9.4f %9.4f %5s  %-18s %-18s" % (
            lang, a["n"], a["decided"], a["raw_score"], a["floor"], a["corrected_kappa"], r["corrected_kappa"], match,
            fmt_ci(r["kappa_ci95"]), fmt_ci(a["kappa_ci95"])))
    print("en under the recorded floor %.4f: kappa %.4f (recorded %s), match %s" % (
        rec["axes"]["en_squad"]["floor"], values["en_kappa_recorded_floor"], rec["axes"]["en_squad"]["corrected_kappa"],
        "yes" if checks["en_kappa_recorded_floor"] else "no"))
    print("composite kappa (recorded %s): %.4f with the derived floor, match %s; %.4f with the recorded English floor, match %s" % (
        rec["composite_kappa"], composite_derived, "yes" if checks["composite"] else "no",
        composite_recorded, "yes" if checks["composite_recorded_floor"] else "no"))
    print("en detail: em %d, correct refusals %d, wrong answers on unanswerable %d, correct %d of %d, F1 sum %r" % (
        en["em"], en["refused_unans"], en["wrong_unans"], en["correct"], en["n"], en["f1"]))
    for ax in ("zu", "xh"):
        a = axes[ax + "_mcq"]
        print("%s detail: correct %d, decided %d, undecided %d" % (ax, a["correct"], a["decided"], a["undecided"]))
    for name, lang in sx.AXES:
        d = max(abs(h - x) for h, x in zip(axes[name]["kappa_ci95"], rec["axes"][name]["kappa_ci95"]))
        if d > 0.01:
            print("%s: harness and recorded intervals differ by more than 0.01 (largest endpoint difference %.4f)" % (lang, d))
    print()
    print("Findings:")
    for fnd in findings:
        print("  - " + fnd)
    print()
    if net_ok is None:
        print("NCHLT hours and overlap: %s. Run with --network." % NOT_RUN)
    else:
        for cid in sorted(net_msg):
            print("  %s: %s" % (cid, net_msg[cid]))
    print()
    if failed:
        print("FAILED CHECKS: " + ", ".join(failed))
        return 3
    print("All offline checks reproduce within their pinned tolerances.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
