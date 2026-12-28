#!/usr/bin/env python3
"""Write the flat rows the Croissant recordSets bind to.

Three source files cannot be read as rows: the two measurement files are nested by language code, and each
back-translation verdict carries its model record as a nested object. This script flattens them into arrays
of row objects, so a consumer reading records gets data rather than examples. It is the only source of
register/measurements/croissant_languages_rows.json, register/measurements/croissant_splits_rows.json and
register/measurements/croissant_backtranslation_rows.json: run it from the repository root after any of the
source files changes, and commit the result with the change that caused it.

    python3 scripts/croissant_rows.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOURS = ROOT / "register/measurements/nchlt_hours.json"
OVERLAP = ROOT / "register/measurements/nchlt_split_overlap.json"
OUT_LANGS = ROOT / "register/measurements/croissant_languages_rows.json"
OUT_SPLITS = ROOT / "register/measurements/croissant_splits_rows.json"
VERDICTS = ROOT / "backtranslation/verdicts.jsonl"
OUT_VERDICTS = ROOT / "register/measurements/croissant_backtranslation_rows.json"

MODEL_FIELDS = ("model_id", "choice_zul", "correct_zul", "choice_eng", "correct_eng", "choice_xho",
                "correct_xho")

NAMES = {
    "afr": "Afrikaans", "eng": "English", "nbl": "isiNdebele", "nso": "Sepedi", "sot": "Sesotho",
    "ssw": "siSwati", "tsn": "Setswana", "tso": "Xitsonga", "ven": "Tshivenda", "xho": "isiXhosa",
    "zul": "isiZulu",
}


def main() -> None:
    hours = json.loads(HOURS.read_text())
    overlap = json.loads(OVERLAP.read_text())
    languages = sorted(hours["languages"])
    missing = [c for c in languages if c not in overlap["languages"]]
    if missing:
        raise SystemExit(f"languages in the hours file but not the overlap file: {missing}")

    language_rows, split_rows = [], []
    for code in languages:
        h = hours["languages"][code]
        o = overlap["languages"][code]
        language_rows.append({
            "language": code,
            "language_name": NAMES.get(code, code),
            "hours": h["hours"],
            "speakers": h["speakers"],
            "paper_hours": h["paper_hours"],
            "test_transcripts": o["test_transcripts"],
            "train_transcripts": o["train_transcripts"],
            "shared_transcripts": o["shared_transcripts"],
            "test_share_pct": o["test_share_pct"],
        })
        for split in ("train", "test"):
            split_rows.append({
                "language": code,
                "split": split,
                "recordings": h[split]["recordings"],
                "distinct_transcripts": h[split]["distinct_transcripts"],
                "shared_transcripts": o["shared_transcripts"] if split == "test" else None,
            })

    # One quantity, one answer. The languages recordSet reads the transcript counts from the overlap file
    # while the splits recordSet reads the same counts from the hours file, so a single edit to one source
    # can leave the two recordSets disagreeing about the same quantity while the file still validates and
    # still loads. Checked before anything is written, because a derived artefact that can contradict itself
    # silently is worse than one that fails.
    disagreements = []
    for code in languages:
        for split, field in (("test", "test_transcripts"), ("train", "train_transcripts")):
            in_hours = hours["languages"][code][split]["distinct_transcripts"]
            in_overlap = overlap["languages"][code][field]
            if in_hours != in_overlap:
                disagreements.append(f"{code} {split}: hours says {in_hours}, overlap says {in_overlap}")
    if disagreements:
        raise SystemExit(
            "the two source files disagree about the same transcript counts, so the two recordSets would "
            "contradict each other. Nothing was written.\n  " + "\n  ".join(disagreements)
        )

    # Two files, each a root array: a recordSet reads a JSON file as a list of records, so a wrapper
    # object would leave the rows unreadable even though it validates.
    # The verdicts file stays as it is: one row per verdict, with the model record flattened into plain
    # columns, because a nested object declared as text is a cast the loader cannot make.
    verdict_rows = []
    for line in VERDICTS.read_text().splitlines():
        if not line.strip():
            continue
        verdict = json.loads(line)
        model = verdict.get("model") or {}
        missing_model = [name for name in MODEL_FIELDS if name not in model]
        if missing_model:
            raise SystemExit(f"verdict for item {verdict.get('item_index')} has no {missing_model} in model")
        row = {name: verdict[name] for name in
               ("item_index", "subject", "verdict", "min_pair_score", "mean_pair_score",
                "gold_maps_to_gold", "qc_class")}
        row.update({name: model[name] for name in MODEL_FIELDS})
        verdict_rows.append(row)

    OUT_LANGS.write_text(json.dumps(language_rows, indent=1, ensure_ascii=False) + "\n")
    OUT_SPLITS.write_text(json.dumps(split_rows, indent=1, ensure_ascii=False) + "\n")
    OUT_VERDICTS.write_text(json.dumps(verdict_rows, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {OUT_LANGS.relative_to(ROOT)}: {len(language_rows)} rows")
    print(f"wrote {OUT_SPLITS.relative_to(ROOT)}: {len(split_rows)} rows")
    print(f"wrote {OUT_VERDICTS.relative_to(ROOT)}: {len(verdict_rows)} rows")


if __name__ == "__main__":
    main()
