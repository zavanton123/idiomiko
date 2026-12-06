#!/usr/bin/env python3
"""
Lists what of a language needs a picture, with what it is about in English, for tagging it with scenes:
its courses (topic and description), their lessons (summary) and its book pack's books (summary).
Writes tools/pictures/items/<code>.tsv: item_id, kind (COURSE, LESSON, BOOK), summary. The ids are the ones
the app looks pictures up by: a course's and a lesson's id, and a pack book's id in its pack.

Usage: python3 tools/picture_items.py --language ja     (or --all)
"""
import argparse
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "pictures", "items")


def clean(text):
    return " ".join(str(text or "").replace("\t", " ").split())


def items(language):
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "tools", "courses", language, f"{language}-*.json"))):
        with open(path, encoding="utf-8") as f:
            course = json.load(f)
        rows.append((course["id"], "COURSE", clean(f"{course['topic']}: {course['description']}")))
        rows += [(f"{course['id']}-{i:02}", "LESSON", clean(lesson["summary"])) for i, lesson in enumerate(course["lessons"], 1)]
    books = os.path.join(ROOT, "tools", "books", language, "books.json")
    if os.path.exists(books):
        with open(books, encoding="utf-8") as f:
            rows += [(book["id"], "BOOK", clean(f"{book['title']} by {book['author']}: {book['summary']}")) for book in json.load(f)["books"]]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--language")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    languages = sorted(os.path.basename(d.rstrip("/")) for d in glob.glob(os.path.join(ROOT, "tools", "courses", "*/"))) if args.all else [args.language]
    os.makedirs(OUT, exist_ok=True)
    for language in languages:
        rows = items(language)
        if not rows:
            continue
        with open(os.path.join(OUT, f"{language}.tsv"), "w", encoding="utf-8") as f:
            f.write("item_id\tkind\tsummary\n" + "".join(f"{a}\t{b}\t{c}\n" for a, b, c in rows))
        print(f"{language}: {len(rows)}")


if __name__ == "__main__":
    main()
