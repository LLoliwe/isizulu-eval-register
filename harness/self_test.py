#!/usr/bin/env python3
"""Prove the harness can fail.

Builds corrupted copies of the inputs in a temporary directory and runs
run.py against each with --root. Each corruption is tried twice:
  (a) with the original pins: run.py must exit 2 (verification refuses it);
  (b) with the corrupted file re-pinned (sha256 and row count rewritten), so
      only scoring-level checks can catch it: run.py must exit non-zero and
      its failed_checks must contain an id absent from a clean baseline run.
Further cases:
  - the baseline exit code must agree with its failed_checks (0 iff none), so the
    test does not depend on which known findings exist today;
  - a clean-pass fixture whose recorded values are made consistent with the
    harness figures must exit 0;
  - malformed inputs (non-JSON line, missing key, non-string answer, malformed
    pins.json) must exit 2, not raise;
  - the --network comparison logic is run on canned script output (match,
    mismatch, script failure, timeout, overall deadline).
Exit 0 only if every case behaves as expected.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import score_exam as sx  # noqa: E402
import run as runner  # noqa: E402

COPY = ["exam", os.path.join("register", "measurements"), os.path.join("harness", "pins.json")]


def make_tree(dst):
    for rel in COPY:
        src, to = os.path.join(ROOT, rel), os.path.join(dst, rel)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        if os.path.isdir(src):
            shutil.copytree(src, to)
        else:
            shutil.copy(src, to)


def run(root):
    p = subprocess.run([sys.executable, os.path.join(HERE, "run.py"), "--root", root], capture_output=True, text=True)
    report = os.path.join(root, "harness", "out", "report.json")
    failed, findings = [], []
    if os.path.exists(report):
        with open(report, encoding="utf-8") as f:
            doc = json.load(f)
        failed, findings = doc["failed_checks"], doc.get("findings", [])
    return p.returncode, failed, findings


def run_findings(root):
    """Exit code, failed checks and findings; findings are what this test is about."""
    return run(root)


def repin(root, name):
    pj = os.path.join(root, "harness", "pins.json")
    with open(pj, encoding="utf-8") as f:
        pins = json.load(f)
    a = pins["artefacts"][name]
    path = os.path.join(root, a["path"])
    a["sha256"] = runner.sha256_file(path)
    if a["rows"] is not None:
        with open(path, encoding="utf-8") as f:
            a["rows"] = sum(1 for line in f if line.strip())
    with open(pj, "w", encoding="utf-8") as f:
        json.dump(pins, f, indent=2, sort_keys=True)


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().split("\n")


def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def pick_swap(items, responses):
    """One correct and one incorrect decided MCQ item in the same axis, chosen so the swap lowers the score."""
    for lang in ("zu", "xh"):
        sel = [it for it in items if it["lang"] == lang and (responses.get(it["id"]) or "").strip() in ("A", "B", "C", "D")]
        good = [it for it in sel if responses[it["id"]].strip() == it["gold"]]
        bad = [it for it in sel if responses[it["id"]].strip() != it["gold"]]
        for g in good:
            for b in bad:
                if b["gold"] != g["gold"] and responses[b["id"]].strip() != g["gold"]:
                    return g["id"], b["id"]
    raise RuntimeError("no swap candidates")


def corrupt_swap(root):
    items = sx.read_jsonl(os.path.join(root, "exam", "items-800.jsonl"))
    path = os.path.join(root, "exam", "responses-800.jsonl")
    responses = {r["id"]: r["answer"] for r in sx.read_jsonl(path)}
    good, bad = pick_swap(items, responses)
    out = []
    for line in read_lines(path):
        if line.strip():
            row = json.loads(line)
            if row["id"] == good:
                row["answer"] = responses[bad]
            elif row["id"] == bad:
                row["answer"] = responses[good]
            line = json.dumps(row, ensure_ascii=False)
        out.append(line)
    write_lines(path, out)
    return "responses"


def corrupt_gold(root):
    path = os.path.join(root, "exam", "items-800.jsonl")
    responses = {r["id"]: r["answer"] for r in sx.read_jsonl(os.path.join(root, "exam", "responses-800.jsonl"))}
    out, done = [], False
    for line in read_lines(path):
        if line.strip() and not done:
            row = json.loads(line)
            if row["lang"] == "zu" and responses.get(row["id"], "").strip() == row["gold"]:
                row["gold"] = "C" if row["gold"] != "C" else "D"
                line, done = json.dumps(row, ensure_ascii=False, sort_keys=True), True
        out.append(line)
    write_lines(path, out)
    return "items"


def corrupt_truncate(root):
    path = os.path.join(root, "exam", "responses-800.jsonl")
    write_lines(path, [l for l in read_lines(path) if l.strip()][:700])
    return "responses"


def corrupt_byte(root):
    path = os.path.join(root, "exam", "items-800.jsonl")
    out, done = [], False
    for line in read_lines(path):
        if line.strip() and not done:
            row = json.loads(line)
            q = row["question"]
            i = next(k for k, ch in enumerate(q) if ch.isalpha() and ch.isascii())
            row["question"] = q[:i] + ("e" if q[i] != "e" else "a") + q[i + 1:]
            line, done = json.dumps(row, ensure_ascii=False, sort_keys=True), True
        out.append(line)
    write_lines(path, out)
    return "items"


def corrupt_not_json(root):
    path = os.path.join(root, "exam", "responses-800.jsonl")
    write_lines(path, ["this is not json"] + read_lines(path))
    return "responses"


def corrupt_missing_key(root):
    path = os.path.join(root, "exam", "responses-800.jsonl")
    lines = read_lines(path)
    row = json.loads(lines[0])
    del row["answer"]
    lines[0] = json.dumps(row)
    write_lines(path, lines)
    return "responses"


def corrupt_numeric_answer(root):
    path = os.path.join(root, "exam", "responses-800.jsonl")
    lines = read_lines(path)
    row = json.loads(lines[0])
    row["answer"] = 7
    lines[0] = json.dumps(row)
    write_lines(path, lines)
    return "responses"


def corrupt_duplicate_id(root):
    path = os.path.join(root, "exam", "responses-800.jsonl")
    lines = [l for l in read_lines(path) if l.strip()]
    write_lines(path, lines + [lines[0]])
    return "responses"


def input_error_cases(base):
    """Malformed inputs, re-pinned so verification passes: run.py must exit 2."""
    ok_all = True
    for i, (label, fn) in enumerate([("non-JSON line in responses", corrupt_not_json),
                                     ("response row without 'answer'", corrupt_missing_key),
                                     ("numeric answer", corrupt_numeric_answer),
                                     ("duplicate response id", corrupt_duplicate_id)]):
        root = os.path.join(base, "e%d" % i)
        make_tree(root)
        repin(root, fn(root))
        code, _unused, _f = run(root)
        ok = code == 2
        ok_all &= ok
        print("%-4s input error, %s: exit %d (want 2)" % ("ok" if ok else "FAIL", label, code))
    root = os.path.join(base, "e_pins")
    make_tree(root)
    with open(os.path.join(root, "harness", "pins.json"), "w", encoding="utf-8") as f:
        f.write("{ not json")
    code, _unused, _f = run(root)
    ok = code == 2
    ok_all &= ok
    print("%-4s input error, malformed pins.json: exit %d (want 2)" % ("ok" if ok else "FAIL", code))
    return ok_all


def clean_pass_case(base, root_for_report):
    """Make the recorded values consistent with the harness figures; run.py must exit 0."""
    root = os.path.join(base, "pass")
    make_tree(root)
    with open(os.path.join(root_for_report, "harness", "out", "report.json"), encoding="utf-8") as f:
        report = json.load(f)
    pj = os.path.join(root, "harness", "pins.json")
    with open(pj, encoding="utf-8") as f:
        pins = json.load(f)
    rec = pins["artefacts"]["report"]["recorded"]
    for name, a in report["axes"].items():
        r = rec["axes"][name]
        for k in ("correct", "corrected_kappa", "decided", "em", "f1", "floor", "kappa_ci95", "missing", "raw_score", "refused_unans"):
            r[k] = a[k]
        r["undecided"] = a["wrong_unans"] if name == "en_squad" else a["undecided"]
    rec["composite_kappa"] = report["composite_kappa_derived_floor"]
    items_sha = report["inputs"]["items"]["sha256"]
    rec["items_sha256"] = items_sha
    with open(pj, "w", encoding="utf-8") as f:
        json.dump(pins, f, indent=2, sort_keys=True)
    mpath = os.path.join(root, "exam", "run-manifest-20261214.json")
    with open(mpath, encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["items_sha256"] = items_sha
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    repin(root, "manifest")
    code, failed, _findings = run(root)
    ok = code == 0 and not failed
    print("%-4s clean-pass fixture: exit %d (want 0), failed_checks %s" % ("ok" if ok else "FAIL", code, failed))
    return ok


def manifest_finding_case(base):
    """The manifest finding must fire only when the manifest's items hash differs from the shipped one.

    The exit code never depended on findings, which is how an unconditional sentence
    shipped once. So this asserts on the findings themselves, and it carries both
    directions: absent when the hashes agree, present when they do not.
    """
    ok = True
    same = os.path.join(base, "mf-same")
    make_tree(same)
    code, _failed, findings = run(same)
    quiet = [f for f in findings if f.startswith("Manifest items_sha256")]
    ok_same = not quiet
    ok &= ok_same
    print("%-4s manifest finding stays quiet when the hashes match: exit %d, manifest findings %d" % (
        "ok" if ok_same else "FAIL", code, len(quiet)))

    differ = os.path.join(base, "mf-differ")
    make_tree(differ)
    mpath = os.path.join(differ, "exam", "run-manifest-20261214.json")
    with open(mpath, encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["items_sha256"] = "0" * 64
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    repin(differ, "manifest")
    code, _failed, findings = run(differ)
    loud = [f for f in findings if f.startswith("Manifest items_sha256")]
    ok_differ = bool(loud)
    ok &= ok_differ
    print("%-4s manifest finding fires when the hashes differ: exit %d, manifest findings %d" % (
        "ok" if ok_differ else "FAIL", code, len(loud)))
    return ok


def network_cases():
    """Feed canned script output through run.network_checks."""
    with open(os.path.join(ROOT, "harness", "pins.json"), encoding="utf-8") as f:
        pins = json.load(f)
    with open(os.path.join(ROOT, "register", "measurements", "nchlt_hours.json"), encoding="utf-8") as f:
        hours = json.load(f)["languages"]
    with open(os.path.join(ROOT, "register", "measurements", "nchlt_split_overlap.json"), encoding="utf-8") as f:
        over = json.load(f)["languages"]

    def canned(mutate=None, fail_on=None, timeouts=None):
        def script(root, args, timeout=None):
            if timeouts is not None:
                timeouts.append(timeout)
            code = args[args.index("--lang") + 1]
            if fail_on == (args[0], code):
                raise RuntimeError("exit 2: simulated failure")
            if args[0].endswith("nchlt_archive_counts.py"):
                r = hours[code]
                out = {"totals": {"hours": r["hours"], "speakers": r["speakers"]}, "train": dict(r["train"]), "test": dict(r["test"])}
            else:
                out = {"rows": [dict(over[code], language=code)]}
            if mutate:
                mutate(args[0], code, out)
            return out
        return script

    def bump_hours(script, code, out):
        if script.endswith("nchlt_archive_counts.py") and code == "zul":
            out["totals"]["hours"] += 1

    results = []
    ok, _ = runner.network_checks(ROOT, pins, script=canned())
    results.append(("canned matching output: all 22 checks pass", len(ok) == 22 and all(ok.values())))
    ok, msg = runner.network_checks(ROOT, pins, script=canned(mutate=bump_hours))
    results.append(("one hours mismatch fails only net_hours_zul",
                    [k for k, v in ok.items() if not v] == ["net_hours_zul"] and msg["net_hours_zul"].startswith("mismatch")))
    ok, msg = runner.network_checks(ROOT, pins, script=canned(fail_on=("scripts/split_overlap.py", "xho")))
    results.append(("a script failure is a failed check, not a match",
                    [k for k, v in ok.items() if not v] == ["net_overlap_xho"] and "could not run" in msg["net_overlap_xho"]))
    seen = []
    runner.network_checks(ROOT, pins, script=canned(timeouts=seen))
    results.append(("every call gets a timeout", len(seen) == 22 and all(t and t > 0 for t in seen)))
    ticks = iter(range(0, 10 ** 6, 100))
    ok, msg = runner.network_checks(ROOT, pins, script=canned(), total_timeout=450, clock=lambda: next(ticks))
    results.append(("the overall deadline stops further calls",
                    any(not v for v in ok.values()) and any("deadline" in m for m in msg.values()) and ok["net_hours_afr"]))
    all_ok = True
    for label, good in results:
        all_ok &= good
        print("%-4s network logic, %s" % ("ok" if good else "FAIL", label))
    return all_ok


CASES = [
    ("swap two responses (one right, one wrong, same axis)", corrupt_swap),
    ("change one zu gold letter on an item the model got right", corrupt_gold),
    ("truncate responses to 700 lines", corrupt_truncate),
    ("alter one character inside a question string", corrupt_byte),
]


def main():
    ok_all = True
    with tempfile.TemporaryDirectory() as base:
        clean = os.path.join(base, "clean")
        make_tree(clean)
        code, baseline, _findings = run(clean)
        expected = code == (3 if baseline else 0) and code in (0, 3)
        print("%-4s baseline: clean copy exits %d, failed_checks %s" % ("ok" if expected else "FAIL", code, baseline))
        ok_all &= expected
        ok_all &= clean_pass_case(base, clean)
        ok_all &= manifest_finding_case(base)
        for i, (label, fn) in enumerate(CASES):
            a_root, b_root = os.path.join(base, "a%d" % i), os.path.join(base, "b%d" % i)
            make_tree(a_root)
            fn(a_root)
            code_a, _unused, _f = run(a_root)
            make_tree(b_root)
            name = fn(b_root)
            repin(b_root, name)
            code_b, failed_b, _f = run(b_root)
            new = sorted(set(failed_b) - set(baseline))
            caught = code_a == 2 and code_b != 0 and bool(new)
            ok_all &= caught
            print("%-4s %s: original pins exit %d; re-pinned exit %d, new failed checks %s" % (
                "ok" if caught else "FAIL", label, code_a, code_b, new))
        ok_all &= input_error_cases(base)
    ok_all &= network_cases()
    print("self-test: %s" % ("every case behaved as required" if ok_all else "FAILED"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
