"""Build a real-data golden set from SemEval-2014 Task 4 (restaurant reviews with human-labelled aspect
categories and polarity; Pontiki et al., 2014).

    python scripts/make_semeval_golden.py [--source Restaurants_Test_Gold.xml] [--n 40]

Writes eval/semeval/reviews_input.xlsx (input for `review-intel analyze`) and eval/semeval/golden.yaml.
SemEval labels are category-level (food, service, ambience, price), so the golden entries use the
taxonomy's parent groups (Food, Service, Environment, Value); "conflict" polarity maps to Mixed.
"""

from __future__ import annotations

import argparse
import random
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import yaml

SOURCE_URL = "https://huggingface.co/datasets/alexcadillon/SemEval2014Task4/resolve/main/ABSA_Gold_TestData/Restaurants_Test_Gold.xml"
GROUPS = {"food": "Food", "service": "Service", "ambience": "Environment", "price": "Value"}  # anecdotes/miscellaneous: no attribute
POLARITY = {"positive": "Positive", "negative": "Negative", "neutral": "Neutral", "conflict": "Mixed"}
OUT_DIR = Path(__file__).resolve().parents[1] / "eval" / "semeval"


def overall(polarities: list[str]) -> str:
    kinds = set(polarities)
    if "Mixed" in kinds or {"Positive", "Negative"} <= kinds:
        return "Mixed"
    return "Positive" if "Positive" in kinds else "Negative" if "Negative" in kinds else "Neutral"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, help="local copy of Restaurants_Test_Gold.xml (downloaded when omitted)")
    parser.add_argument("--n", type=int, default=40)
    parser.add_argument("--seed", type=int, default=2014)
    args = parser.parse_args()
    xml_text = args.source.read_bytes() if args.source else urllib.request.urlopen(SOURCE_URL, timeout=60).read()  # noqa: S310

    candidates = []
    for sentence in ET.fromstring(xml_text).iter("sentence"):
        labels = {}
        for cat in sentence.iter("aspectCategory"):
            group = GROUPS.get(cat.get("category", ""))
            polarity = POLARITY[cat.get("polarity", "")]
            if group:
                labels[group] = polarity if labels.get(group, polarity) == polarity else "Mixed"
        text = (sentence.findtext("text") or "").strip()
        if labels and len(text.split()) >= 6:  # skip fragments and sentences with only 'anecdotes/miscellaneous'
            candidates.append((sentence.get("id"), text, labels))

    random.Random(args.seed).shuffle(candidates)
    multi = [c for c in candidates if len(c[2]) > 1][: args.n // 2]  # half with two or more aspects: harder, closer to real reviews
    single = [c for c in candidates if len(c[2]) == 1][: args.n - len(multi)]
    chosen = sorted(multi + single)

    rows = [{"Review ID": f"SE-{i + 1:03d}", "Brand Name": "SemEval Restaurants", "Business Name": "Restaurant (SemEval-2014 sample)",
             "Business Category": "Restaurant", "Business Description": "Restaurant review sentence from the SemEval-2014 ABSA gold test set",
             "Review Text": text, "Star Rating": "", "Language": "English", "Custom Attributes": "", "Source ID": sid}
            for i, (sid, text, _) in enumerate(chosen)]
    golden = {f"SE-{i + 1:03d}": {"sentiment": overall(list(labels.values())), "attributes": labels} for i, (_, _, labels) in enumerate(chosen)}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_excel(OUT_DIR / "reviews_input.xlsx", index=False)
    header = f"# {len(chosen)} sentences sampled (seed {args.seed}) from SemEval-2014 Task 4 restaurant gold test data; labels are human annotations.\n# Keys are taxonomy parent groups: Food, Service, Environment (ambience), Value (price). 'conflict' -> Mixed.\n"
    (OUT_DIR / "golden.yaml").write_text(header + yaml.safe_dump(golden, sort_keys=True, allow_unicode=True), encoding="utf-8")
    print(f"wrote {len(chosen)} sentences -> {OUT_DIR}")


if __name__ == "__main__":
    main()
