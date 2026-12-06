#!/usr/bin/env python3
"""
Finds a photo for each scene of the courses' pictures (tools/pictures/scenes.tsv) on Openverse, the
search over openly licensed images, and keeps it small: tools/pictures/photos/<scene>.webp, 480x320,
with who made it and under which licence in tools/pictures/credits.tsv.

Usage (needs Pillow; tools/pictures/README.md says how to set it up):
  fetch_pictures.py fetch --language pt      photos for the scenes the language's courses use, missing ones only
                     [--scenes FILE]         only the scenes listed in FILE
  fetch_pictures.py sheet --language pt      contact sheets of the chosen photos, to look them over
                     [--scenes FILE]         only the scenes listed in FILE
  fetch_pictures.py candidates <scene>       a sheet of a scene's candidates, numbered
  fetch_pictures.py choose <scene> <n>       use candidate n instead (0 is the first)
  fetch_pictures.py commons <scene> [words]  replace a scene's candidates with Wikimedia Commons ones (its
                                             query, or the words given), for scenes Openverse has nothing for

Only licences that allow any use are searched: CC0, the public domain mark, CC BY and CC BY-SA; the
credits name the author and licence of each, as they require. Openverse allows 1,000 searches a day
without a key; each scene costs one, and choosing again costs none (the candidates are kept).
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "tools", "pictures")
PHOTOS = os.path.join(HERE, "photos")
CANDIDATES = os.path.join(HERE, "candidates")
SHEETS = os.path.join(HERE, "sheets")
CREDITS = os.path.join(HERE, "credits.tsv")
API = "https://api.openverse.org/v1/images/"
COMMONS = "https://commons.wikimedia.org/w/api.php"
AGENT = "IdiomikoPictures/1.0 (open-source language-learning app; github.com/zavanton123/idiomiko)"
SIZE = (480, 320)
QUALITY = 62
KEPT_CANDIDATES = 8
# Seconds between searches, well under the burst limit (100 a minute).
PAUSE = 1.5
CREDIT_FIELDS = ["scene", "title", "author", "license", "license_url", "source_url", "openverse_id"]


def read_tsv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\"))


def scenes():
    return {row["scene_id"]: row for row in read_tsv(os.path.join(HERE, "scenes.tsv"))}


def used_scenes(language):
    """The scenes a language's courses use; language "all" gives every language's."""
    tags = os.path.join(HERE, "tags")
    files = sorted(f for f in os.listdir(tags) if f.endswith("-scenes.tsv") and not f.endswith("-new-scenes.tsv")) \
        if language == "all" else [f"{language}-scenes.tsv"]
    return sorted({row["scene_id"] for f in files for row in read_tsv(os.path.join(tags, f))})


def credits():
    return {row["scene"]: row for row in read_tsv(CREDITS)} if os.path.exists(CREDITS) else {}


def save_credits(rows):
    with open(CREDITS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, CREDIT_FIELDS, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\", lineterminator="\n")
        writer.writeheader()
        for scene in sorted(rows):
            writer.writerow({k: clean(rows[scene].get(k, "")) for k in CREDIT_FIELDS})


def clean(value):
    return " ".join(str(value or "").replace("\t", " ").split())


def get(url, accept="application/json"):
    """Fetched with curl: Openverse's bot protection now and then turns Python's own requests away."""
    for attempt in range(4):
        done = subprocess.run(["curl", "-fsSL", "--max-time", "60", "-A", AGENT, "-H", f"Accept: {accept}", "-w", "\n%{http_code}", url],
                              capture_output=True)
        body, _, status = done.stdout.rpartition(b"\n")
        if done.returncode == 0:
            return body
        # Openverse answers too many requests with 429, and now and then with 403 for a while.
        if status in (b"403", b"429") and attempt < 3 and ("api.openverse.org" in url or "wikimedia.org" in url):
            time.sleep(30 * (attempt + 1))
            continue
        raise OSError(f"{url}: HTTP {status.decode() or '?'} {done.stderr.decode().strip()}")


def search(query):
    """Wide photographs first; where the words find none, any image of them, then fewer of the words."""
    words = query.split()
    attempts = [(words, {"category": "photograph", "aspect_ratio": "wide"}), (words, {})]
    attempts += [(words[:n], {}) for n in range(len(words) - 1, 1, -1)]
    for terms, filters in attempts:
        params = {"q": " ".join(terms), "license": "cc0,pdm,by,by-sa", "page_size": 20, **filters}
        time.sleep(PAUSE)
        results = json.loads(get(API + "?" + urllib.parse.urlencode(params)))["results"]
        usable = [r for r in results if not r.get("mature") and (r.get("width") or 0) >= 480 and (r.get("height") or 0) >= 320]
        if usable:
            return usable[:KEPT_CANDIDATES]
    return []


def commons_license(short):
    """Commons' licence name as Openverse would give it, or None for one the app can't use (NC, ND, GFDL only)."""
    s = short.strip().lower().replace("-", " ")
    if s in ("cc0", "cc zero") or s.startswith("cc0"):
        return "cc0", "1.0"
    if s.startswith("public domain") or s == "pd":
        return "pdm", ""
    words = s.split()
    if len(words) >= 2 and words[0] == "cc" and words[1] == "by":
        rest = words[2:]
        code = "by-sa" if rest[:1] == ["sa"] else "by" if not rest or rest[0][0].isdigit() else None
        version = next((w for w in rest if w[0].isdigit()), "")
        return (code, version) if code else None
    return None


def commons_thumb(url, width=960):
    """The file's thumbnail at a standard width, asked for only when it is downloaded: asking the search for
    thumbnails makes Commons render one for every result, which soon gets requests refused (HTTP 429)."""
    url = url.split("?", 1)[0]
    head, sep, name = url.partition("/wikipedia/commons/")
    if not sep or name.startswith("thumb/") or name.lower().endswith(".svg"):
        return url
    return f"{head}/wikipedia/commons/thumb/{name}/{width}px-{name.rsplit('/', 1)[-1]}"


def commons_search(query):
    """Photos on Wikimedia Commons, in the same shape as Openverse's results."""
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
              "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"}
    time.sleep(4 * PAUSE)
    pages = json.loads(get(COMMONS + "?" + urllib.parse.urlencode(params))).get("query", {}).get("pages", {})
    found = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = {k: v.get("value", "") for k, v in (info.get("extmetadata") or {}).items()}
        licence = commons_license(meta.get("LicenseShortName", ""))
        if licence is None or info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if (info.get("width") or 0) < 480 or (info.get("height") or 0) < 320:
            continue
        strip = lambda html: " ".join(re.sub(r"<[^>]+>", " ", html).split())  # noqa: E731
        found.append({
            "id": "commons:" + page["title"], "title": strip(meta.get("ObjectName", "")) or page["title"][5:].rsplit(".", 1)[0],
            "creator": strip(meta.get("Artist", "")) or "Unknown", "license": licence[0], "license_version": licence[1],
            "license_url": meta.get("LicenseUrl", ""), "foreign_landing_url": info.get("descriptionurl", ""),
            "url": commons_thumb(info.get("url", "")), "thumbnail": info.get("url"),
        })
    return found[:KEPT_CANDIDATES]


def commons_candidates(scene, query):
    """Commons matches every word, so a long query that finds nothing is tried again with fewer words."""
    words = query.split()
    for n in range(len(words), 0, -1):
        found = commons_search(" ".join(words[:n]))
        if found or n <= 2:
            query = " ".join(words[:n])
            break
    os.makedirs(CANDIDATES, exist_ok=True)
    with open(os.path.join(CANDIDATES, f"{scene}.json"), "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, indent=1)
    print(f"{scene}: {len(found)} Commons candidates for '{query}'")


def candidates_of(scene, query):
    path = os.path.join(CANDIDATES, f"{scene}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    found = search(query)
    if not found:
        return found
    os.makedirs(CANDIDATES, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, indent=1)
    return found


def download_image(result):
    for url in (result.get("url"), result.get("thumbnail")):
        if not url:
            continue
        try:
            return Image.open(io.BytesIO(get(url, accept="image/*")))
        except Exception as e:  # noqa: BLE001 - a dead link only means the next candidate
            print(f"    {url}: {e}", file=sys.stderr)
    return None


def small(image):
    return ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), SIZE, Image.LANCZOS)


def license_name(result):
    code = (result.get("license") or "").lower()
    version = result.get("license_version") or ""
    if code == "cc0":
        return "CC0 1.0"
    if code == "pdm":
        return "Public Domain Mark"
    return f"CC {code.upper()} {version}".strip()


def use(scene, result, image):
    os.makedirs(PHOTOS, exist_ok=True)
    small(image).save(os.path.join(PHOTOS, f"{scene}.webp"), "WEBP", quality=QUALITY, method=6)
    rows = credits()
    rows[scene] = {
        "scene": scene,
        "title": result.get("title") or "Untitled",
        "author": result.get("creator") or "Unknown",
        "license": license_name(result),
        "license_url": result.get("license_url") or "",
        "source_url": result.get("foreign_landing_url") or result.get("url") or "",
        "openverse_id": result.get("id") or "",
    }
    save_credits(rows)


def fetch(language, only=None):
    library = scenes()
    done = credits()
    wanted = [s for s in used_scenes(language) if (only is None or s in only) and (s not in done or not os.path.exists(os.path.join(PHOTOS, f"{s}.webp")))]
    print(f"{len(wanted)} scenes to fetch")
    for n, scene in enumerate(wanted, 1):
        try:
            found = candidates_of(scene, library[scene]["query"])
        except OSError as e:
            print(f"[{n}/{len(wanted)}] {scene}: search failed, left for the next run ({e})")
            continue
        chosen = next(((r, img) for r in found if (img := download_image(r)) is not None), None)
        if chosen is None:
            print(f"[{n}/{len(wanted)}] {scene}: nothing found for '{library[scene]['query']}'")
            continue
        use(scene, *chosen)
        print(f"[{n}/{len(wanted)}] {scene}: {chosen[0].get('title', '')[:60]}")


def choose(scene, index):
    path = os.path.join(CANDIDATES, f"{scene}.json")
    with open(path, encoding="utf-8") as f:
        found = json.load(f)
    image = download_image(found[index])
    if image is None:
        sys.exit("That candidate could not be downloaded")
    use(scene, found[index], image)
    print(f"{scene}: now {found[index].get('title', '')}")


def sheet(images, labels, path, columns=5):
    w, h = 240, 160
    rows = (len(images) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * w, rows * (h + 22)), "white")
    draw = ImageDraw.Draw(canvas)
    for i, (image, label) in enumerate(zip(images, labels)):
        x, y = (i % columns) * w, (i // columns) * (h + 22)
        canvas.paste(image.resize((w - 4, h - 4)), (x + 2, y + 2))
        draw.text((x + 4, y + h + 4), label[:38], fill="black")
    os.makedirs(SHEETS, exist_ok=True)
    canvas.save(path, "JPEG", quality=80)
    print(path)


def sheets(language, only=None):
    used = [s for s in used_scenes(language) if only is None or s in only]
    per = 30
    for start in range(0, len(used), per):
        chunk = [s for s in used[start:start + per] if os.path.exists(os.path.join(PHOTOS, f"{s}.webp"))]
        if not chunk:
            continue
        name = f"{language}-{'some-' if only else ''}{start // per + 1:02d}.jpg"
        sheet([Image.open(os.path.join(PHOTOS, f"{s}.webp")) for s in chunk], chunk, os.path.join(SHEETS, name))


def candidate_sheet(scene):
    with open(os.path.join(CANDIDATES, f"{scene}.json"), encoding="utf-8") as f:
        found = json.load(f)
    images, labels = [], []
    for i, result in enumerate(found):
        image = download_image(result)
        if image is not None:
            images.append(small(image))
            labels.append(f"{i}: {result.get('title', '')}")
    sheet(images, labels, os.path.join(SHEETS, f"candidates-{scene}.jpg"), columns=4)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    get_photos = sub.add_parser("fetch")
    get_photos.add_argument("--language", required=True)
    get_photos.add_argument("--scenes", help="a file of scene ids, one a line, to fetch only those")
    looks = sub.add_parser("sheet")
    looks.add_argument("--language", required=True)
    looks.add_argument("--scenes", help="a file of scene ids, one a line, to show only those")
    sub.add_parser("candidates").add_argument("scene")
    commons = sub.add_parser("commons")
    commons.add_argument("scene")
    commons.add_argument("words", nargs="*")
    pick = sub.add_parser("choose")
    pick.add_argument("scene")
    pick.add_argument("index", type=int)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.language, set(open(args.scenes).read().split()) if args.scenes else None)
    elif args.command == "sheet":
        sheets(args.language, set(open(args.scenes).read().split()) if args.scenes else None)
    elif args.command == "commons":
        commons_candidates(args.scene, " ".join(args.words) or scenes()[args.scene]["query"])
    elif args.command == "candidates":
        candidate_sheet(args.scene)
    else:
        choose(args.scene, args.index)


if __name__ == "__main__":
    main()
