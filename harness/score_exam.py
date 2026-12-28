#!/usr/bin/env python3
"""Score the frozen exam responses against the shipped items.

Conventions (these are the whole method; nothing else is applied):

English axis (lang == "en", SQuAD 2.0 dev items)
  Normalisation on both sides: lowercase, strip punctuation, drop the
  articles a, an, the as whole words, collapse whitespace.
  Exact match: the normalised answer equals any normalised gold.
  Token F1: maximum over golds of the multiset token F1.
  A model answer that normalises to exactly "it does not say" on an
  unanswerable item is a correct refusal. Any other answer on an
  unanswerable item is incorrect. Nothing is excluded from the English
  denominator, so a missing response counts as incorrect.
  raw_score = (exact matches on answerable + correct refusals) / 400.

isiZulu and isiXhosa axes (Belebele four-option items)
  The response, after stripping surrounding whitespace, must be exactly one
  capital letter A, B, C or D. Anything else (prose, lowercase, two letters,
  empty, missing) is undecided and is excluded from the denominator.
  raw_score = correct / decided.

Kappa and floors
  corrected_kappa = (raw_score - floor) / (1 - floor) on every axis.
  Floors are derived, never hardcoded. A degenerate constant strategy is run
  through the same per-item scoring path: "B" on every multiple-choice item,
  "it does not say" (refuse every item) on every English item.
  composite_kappa = unweighted mean of the three corrected kappas.

Confidence interval
  Percentile bootstrap over items within each axis, 2000 resamples, seed
  20261214, random.Random(seed) freshly seeded per axis, indices
  int(rng.random() * n). Each resample recomputes the raw score and the
  floor from the resampled items' per-item contributions and then the
  corrected kappa. The 2.5 and 97.5 percentiles use linear interpolation
  between order statistics at position p/100 * (m - 1). A resample with no
  decided items is skipped.

Python 3.9+, standard library only.
"""
import argparse
import collections
import json
import random
import re
import string

REFUSAL = "it does not say"
PUNCT = set(string.punctuation)
AXES = (("en_squad", "en"), ("zu_mcq", "zu"), ("xh_mcq", "xh"))
SEED = 20261214
RESAMPLES = 2000


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_responses(path, items):
    """Return {id: answer}. Malformed rows, duplicate ids and unknown ids raise ValueError.

    An answer must be a string or null (null counts as a missing response).
    """
    known = {it["id"] for it in items}
    out = {}
    try:
        rows = read_jsonl(path)
    except ValueError as e:  # json.JSONDecodeError and UnicodeDecodeError are ValueErrors
        raise ValueError("responses file is not valid JSON lines: %s" % e)
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict) or "id" not in row or "answer" not in row:
            raise ValueError("response row %d lacks an object with 'id' and 'answer'" % n)
        if row["answer"] is not None and not isinstance(row["answer"], str):
            raise ValueError("response row %d: answer is %s, not a string" % (n, type(row["answer"]).__name__))
        rid = row["id"]
        if rid in out:
            raise ValueError("duplicate response id: %s" % rid)
        if rid not in known:
            raise ValueError("response id not in items: %s" % rid)
        out[rid] = row["answer"]
    return out


def normalise(text):
    text = text.lower()
    text = "".join(ch for ch in text if ch not in PUNCT)
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())


def token_f1(pred, gold):
    p, g = normalise(pred).split(), normalise(gold).split()
    common = sum((collections.Counter(p) & collections.Counter(g)).values())
    if common == 0:
        return 0.0
    prec, rec = common / len(p), common / len(g)
    return 2 * prec * rec / (prec + rec)


def score_item(item, answer):
    """Per-item contribution: dict(correct, decided, em, f1, refused, wrong_unans, missing)."""
    r = dict(correct=0, decided=0, em=0, f1=0.0, refused=0, wrong_unans=0,
             missing=1 if answer is None else 0)
    if item["lang"] == "en":
        r["decided"] = 1  # nothing is excluded from the English denominator
        if answer is None:
            if item["type"] == "unanswerable":
                r["wrong_unans"] = 1
            return r
        norm = normalise(answer)
        if item["type"] == "unanswerable":
            if norm == REFUSAL:
                r["correct"] = r["refused"] = 1
            else:
                r["wrong_unans"] = 1
        else:
            golds = item["gold"]
            if any(norm == normalise(g) for g in golds):
                r["correct"] = r["em"] = 1
            r["f1"] = max(token_f1(answer, g) for g in golds)
    else:
        if answer is not None and answer.strip() in ("A", "B", "C", "D"):
            r["decided"] = 1
            r["correct"] = 1 if answer.strip() == item["gold"] else 0
    return r


def floor_answer(lang):
    return REFUSAL if lang == "en" else "B"


def axis_rows(items, responses, lang):
    """Return (rows, floor_rows): per-item contributions for the model and for the constant strategy."""
    sel = [it for it in items if it["lang"] == lang]
    rows = [score_item(it, responses.get(it["id"])) for it in sel]
    floor_rows = [score_item(it, floor_answer(lang)) for it in sel]
    return rows, floor_rows


def kappa(raw, floor):
    return (raw - floor) / (1 - floor)


def _raw(rows, idx=None):
    idx = range(len(rows)) if idx is None else idx
    c = sum(rows[i]["correct"] for i in idx)
    d = sum(rows[i]["decided"] for i in idx)
    return (c / d) if d else None


def percentile(sorted_vals, p):
    pos = p / 100 * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def bootstrap_ci(rows, floor_rows, seed=SEED, resamples=RESAMPLES):
    n = len(rows)
    rng = random.Random(seed)
    kappas = []
    for _ in range(resamples):
        idx = [int(rng.random() * n) for _ in range(n)]
        raw, floor = _raw(rows, idx), _raw(floor_rows, idx)
        if raw is None or floor is None or floor == 1:
            continue
        kappas.append(kappa(raw, floor))
    kappas.sort()
    return [percentile(kappas, 2.5), percentile(kappas, 97.5)]


def score_axis(items, responses, lang):
    rows, floor_rows = axis_rows(items, responses, lang)
    raw, floor = _raw(rows), _raw(floor_rows)
    decided = sum(r["decided"] for r in rows)
    out = dict(
        n=len(rows), decided=decided, correct=sum(r["correct"] for r in rows),
        undecided=len(rows) - decided if lang != "en" else 0,
        em=sum(r["em"] for r in rows), f1=sum(r["f1"] for r in rows),
        refused_unans=sum(r["refused"] for r in rows),
        wrong_unans=sum(r["wrong_unans"] for r in rows),
        missing=sum(r["missing"] for r in rows),
        raw_score=raw, floor=floor,
        floor_correct=sum(r["correct"] for r in floor_rows),
        floor_basis="refuse every item" if lang == "en" else "B",
        corrected_kappa=kappa(raw, floor),
        kappa_ci95=bootstrap_ci(rows, floor_rows),
    )
    return out


def score_all(items, responses):
    axes = {name: score_axis(items, responses, lang) for name, lang in AXES}
    composite = sum(a["corrected_kappa"] for a in axes.values()) / len(axes)
    return axes, composite


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score exam responses (conventions in the module docstring).")
    ap.add_argument("--items", default="exam/items-800.jsonl")
    ap.add_argument("--responses", default="exam/responses-800.jsonl")
    args = ap.parse_args(argv)
    items = read_jsonl(args.items)
    axes, composite = score_all(items, load_responses(args.responses, items))
    print(json.dumps({"axes": axes, "composite_kappa": composite}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
