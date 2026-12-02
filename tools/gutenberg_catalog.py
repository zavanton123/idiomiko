#!/usr/bin/env python3
"""
Lists Project Gutenberg's texts in one language, for choosing the books of a pack (tools/books/<code>/books.json,
source "gutenberg"). Reads the catalog the pglaf mirror publishes (pg_catalog.csv.gz, cached in
tools/books/.cache/), keeps texts in that language alone, and by default only those whose every author died
before 1956, so that the text is free outside the US as well (life + 70 years). Translators are not in the
catalog: check them on the book's page before taking a translation.

Usage: python3 tools/gutenberg_catalog.py --language fr [--search "contes|fables"] [--limit 200] [--any-date]
"""
import argparse
import csv
import gzip
import io
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "books", ".cache", "pg_catalog.csv.gz")
URL = "https://gutenberg.pglaf.org/cache/epub/feeds/pg_catalog.csv.gz"
LAST_DEATH = 1955


def catalog():
    if not os.path.exists(CACHE):
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        subprocess.run(["curl", "-sS", "-L", "-m", "300", "-o", CACHE, URL], check=True)
    with gzip.open(CACHE, "rb") as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"))


def deaths(authors):
    """The death years in the authors field ("Hugo, Victor, 1802-1885; ..."); None for an author without one."""
    years = []
    for author in [a for a in authors.split(";") if a.strip()]:
        m = re.search(r"(\d{3,4})\??\s*-\s*(\d{3,4})\??", author)
        years.append(int(m.group(2)) if m else None)
    return years


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", required=True)
    parser.add_argument("--search", default="", help="regex over title, author, subjects and bookshelves")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--any-date", action="store_true", help="also authors who died after 1955 or have no dates")
    args = parser.parse_args()
    pattern = re.compile(args.search, re.IGNORECASE) if args.search else None
    shown = 0
    for row in catalog():
        if row["Type"] != "Text" or [x.strip() for x in row["Language"].split(";")] != [args.language]:
            continue
        years = deaths(row["Authors"])
        if not args.any_date and (not years or any(y is None or y > LAST_DEATH for y in years)):
            continue
        haystack = " ".join((row["Title"], row["Authors"], row["Subjects"], row["Bookshelves"]))
        if pattern and not pattern.search(haystack):
            continue
        title = re.sub(r"\s+", " ", row["Title"])
        print(f"{row['Text#']}\t{title[:90]}\t{row['Authors'][:70]}\t{row['Subjects'][:90]}")
        shown += 1
        if shown >= args.limit:
            break


if __name__ == "__main__":
    main()
