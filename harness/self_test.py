#!/usr/bin/env python3
"""Prove the harness can fail.

Builds corrupted copies of the inputs in a temporary directory and runs
run.py against each with --root. Each corruption is tried twice:
  (a) with the original pins: run.py must exit 2 (verification refuses it);
  (b) with the corrupted file re-pinned (sha256 and row count rewritten), so
      only scoring-level checks can catch it: run.py must exit non-zero and
      its failed_checks must contain an id absent from a clean baseline run.
Exit 0 only if the baseline behaves as expected and every corruption is caught.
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
    failed = []
    if os.path.exists(report):
        with open(report, encoding="utf-8") as f:
            failed = json.load(f)["failed_checks"]
    return p.returncode, failed


def repin(root, name):
    pj = os.path.join(root, "harness", "pins.json")
    with open(pj, encoding="utf-8") as f:
        pins = json.load(f)
    a = pins["artefacts"][name]
    path = os.path.join(root, a["path"])
    a["sha256"] = runner.sha256_file(path)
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
        code, baseline = run(clean)
        expected = code == 3 and "en_floor" in baseline
        print("%-4s baseline: clean copy exits %d, failed_checks %s" % ("ok" if expected else "FAIL", code, baseline))
        ok_all &= expected
        for i, (label, fn) in enumerate(CASES):
            a_root, b_root = os.path.join(base, "a%d" % i), os.path.join(base, "b%d" % i)
            make_tree(a_root)
            fn(a_root)
            code_a, _ = run(a_root)
            make_tree(b_root)
            name = fn(b_root)
            repin(b_root, name)
            code_b, failed_b = run(b_root)
            new = sorted(set(failed_b) - set(baseline))
            caught = code_a == 2 and code_b != 0 and bool(new)
            ok_all &= caught
            print("%-4s %s: original pins exit %d; re-pinned exit %d, new failed checks %s" % (
                "ok" if caught else "FAIL", label, code_a, code_b, new))
    print("self-test: %s" % ("every corruption was caught" if ok_all else "FAILED"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
