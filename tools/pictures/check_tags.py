#!/usr/bin/env python3
"""Checks a language's scene tags: python3 tools/pictures/check_tags.py <code>. Prints problems; exits 1 if any."""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def main(code):
    problems = []
    library = {r["scene_id"] for r in rows(os.path.join(HERE, "scenes.tsv"))}
    new_path = os.path.join(HERE, "tags", f"{code}-new-scenes.tsv")
    new = rows(new_path) if os.path.exists(new_path) else []
    for r in new:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", r.get("scene_id") or ""):
            problems.append(f"new scene id not kebab-case: {r.get('scene_id')}")
        if r["scene_id"] in library:
            problems.append(f"new scene already in the library: {r['scene_id']}")
        if not (r.get("description") or "").strip():
            problems.append(f"new scene without a description: {r['scene_id']}")
        if not 2 <= len((r.get("query") or "").split()) <= 5:
            problems.append(f"new scene query not 2-5 words: {r['scene_id']}")
        if re.search(r"\boutdoors?\b", r.get("query") or "", re.I):
            problems.append(f"new scene query uses 'outdoor(s)', which the image search refuses: {r['scene_id']}")
    known = library | {r["scene_id"] for r in new}
    items = [r["item_id"] for r in rows(os.path.join(HERE, "items", f"{code}.tsv"))]
    tags = rows(os.path.join(HERE, "tags", f"{code}-scenes.tsv"))
    if [t["item_id"] for t in tags] != items:
        missing = set(items) - {t["item_id"] for t in tags}
        problems.append(f"tags must list every item once, in the items' order ({len(tags)} rows for {len(items)} items; missing e.g. {sorted(missing)[:5]})")
    for t in tags:
        if t.get("scene_id") not in known:
            problems.append(f"{t['item_id']}: unknown scene {t.get('scene_id')}")
    used = {t.get("scene_id") for t in tags}
    problems += [f"new scene never used: {r['scene_id']}" for r in new if r["scene_id"] not in used]
    for p in problems[:40]:
        print(p)
    print(f"{code}: {len(tags)} tagged, {len(new)} new scenes, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
