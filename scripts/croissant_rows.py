#!/usr/bin/env python3
"""Write the flat rows the Croissant recordSets bind to.

The two measurement files are nested by language code, which a recordSet cannot read as rows. This script
flattens them into one array of row objects, so a consumer reading records gets data rather than examples.
It is the only source of register/measurements/croissant_languages_rows.json and
register/measurements/croissant_splits_rows.json: run it from the repository root after
either measurement file changes, and commit the result with the change that caused it.

    python3 scripts/croissant_rows.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOURS = ROOT / "register/measurements/nchlt_hours.json"
OVERLAP = ROOT / "register/measurements/nchlt_split_overlap.json"
OUT_LANGS = ROOT / "register/measurements/croissant_languages_rows.json"
OUT_SPLITS = ROOT / "register/measurements/croissant_splits_rows.json"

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
    OUT_LANGS.write_text(json.dumps(language_rows, indent=1, ensure_ascii=False) + "\n")
    OUT_SPLITS.write_text(json.dumps(split_rows, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {OUT_LANGS.relative_to(ROOT)}: {len(language_rows)} rows")
    print(f"wrote {OUT_SPLITS.relative_to(ROOT)}: {len(split_rows)} rows")


if __name__ == "__main__":
    main()
