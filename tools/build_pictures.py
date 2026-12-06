#!/usr/bin/env python3
"""
Bundles the photos of a language's courses into one picture pack, a SQLite file the app downloads
with the language's course pack: course-packs/pictures-<code>.sqlite, and the same gzip-compressed
as course-packs/pictures-<code>.sqlite.gzip, the file to upload to the courses-v1 release next to
the course packs. Each course and lesson id points at a scene (tools/pictures/tags/<code>-scenes.tsv);
each scene used has its photo (tools/pictures/photos, made by tools/fetch_pictures.py) and its
credits (tools/pictures/credits.tsv). A scene without a photo leaves its courses and lessons out.

Usage: python3 tools/build_pictures.py --language pt --version 2

A device keeps the pack it downloaded until the app names a newer version, so a rebuilt pack ships under
a new version (pictures-pt-v2.sqlite.gzip) with that version set in PicturePacks.

The pack has the course packs' format and is opened like one, so its layout must match
core/data/src/commonMain/sqldelight-coursepack (PicturePack.sq) and FORMAT tools/build_courses.py's.
"""
import argparse
import csv
import gzip
import os
import shutil
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "tools", "pictures")
OUT = os.path.join(ROOT, "course-packs")
FORMAT = 2

SCHEMA = """
CREATE TABLE meta (key TEXT NOT NULL PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE pictures (
    scene TEXT NOT NULL PRIMARY KEY,
    image BLOB NOT NULL,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    license TEXT NOT NULL,
    license_url TEXT NOT NULL,
    source_url TEXT NOT NULL
);
CREATE TABLE picture_items (item_id TEXT NOT NULL PRIMARY KEY, scene TEXT NOT NULL);
"""


def read_tsv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--language", required=True)
    parser.add_argument("--version", type=int, default=1, help="the pack's version in PicturePacks; each rebuild shipped needs a new one")
    args = parser.parse_args()
    items = read_tsv(os.path.join(HERE, "tags", f"{args.language}-scenes.tsv"))
    credits = {row["scene"]: row for row in read_tsv(os.path.join(HERE, "credits.tsv"))}
    photo = lambda scene: os.path.join(HERE, "photos", f"{scene}.webp")  # noqa: E731
    present = {row["scene_id"] for row in items if row["scene_id"] in credits and os.path.exists(photo(row["scene_id"]))}
    missing = sorted({row["scene_id"] for row in items} - present)

    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, f"pictures-{args.language}" + (f"-v{args.version}" if args.version > 1 else "") + ".sqlite")
    if os.path.exists(out):
        os.remove(out)
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    for scene in sorted(present):
        c = credits[scene]
        with open(photo(scene), "rb") as f:
            db.execute("INSERT INTO pictures VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (scene, f.read(), c["title"], c["author"], c["license"], c["license_url"], c["source_url"]))
    shown = [(row["item_id"], row["scene_id"]) for row in items if row["scene_id"] in present]
    db.executemany("INSERT INTO picture_items VALUES (?, ?)", shown)
    db.executemany("INSERT INTO meta VALUES (?, ?)", [("format", str(FORMAT)), ("kind", "pictures"), ("language", args.language)])
    db.execute(f"PRAGMA user_version = {FORMAT}")
    db.commit()
    db.execute("VACUUM")
    db.close()
    with open(out, "rb") as source, gzip.open(out + ".gzip", "wb", compresslevel=9) as target:
        shutil.copyfileobj(source, target)
    print(f"{out}.gzip: {len(present)} photos for {len(shown)} of {len(items)} courses and lessons, "
          f"{os.path.getsize(out + '.gzip') / 1e6:.1f} MB compressed"
          + (f"; no photo yet for {len(missing)} scenes: {', '.join(missing[:10])}" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
