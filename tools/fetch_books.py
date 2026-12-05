#!/usr/bin/env python3
"""
Fetches the texts of a book pack (tools/books/<code>/books.json) from their free sources and
writes them, cleaned, to tools/books/<code>/text/<id>.txt for tools/build_books.py.

Sources a book can name (the wiki sites default to the pack's language, "<code>.wikisource.org"; a
book's "site" names another, such as "wikisource.org" for languages without a Wikisource of their own):
  {"source": "gutenberg", "gutenberg": 1342}  a Project Gutenberg plain text (public domain in the US; take only
      works published before 1931 whose authors and translators died before 1956), read from the pglaf mirror, its licence header and
      footer cut; hard-wrapped lines are joined into paragraphs unless "lines": true (poetry)
  {"source": "wikisource", "pages": ["Title/Chapter 1", ...]}  Wikisource pages (public domain texts)
  {"source": "wikibooks", "pages": [...]}  Wikibooks (CC BY-SA 4.0)
  {"source": "wikipedia", "pages": [...]}  Wikipedia article leads (CC BY-SA 4.0); "full": true takes whole articles
  {"source": "storyweaver", "files": ["8f1279cf…", ...]}  StoryWeaver picture books (CC BY 4.0) from
      data/storyweaver/<code>.tsv, as cached by tools/build_storyweaver_index.py, one after another with their credits
  {"source": "url", "text_url": "https://…", "format": "text" | "html"}  any other free text, its licence named in the book
      ("text_urls": [...] joins several pages, such as a work split into one page per chapter)
  {"source": "machado", "file": "contos/macn005.txt", "story": "A cartomante"}  the Machado de Assis
      corpus of machado.mec.gov.br (public domain) as packaged by NLTK; "story" picks one story of a
      collection by its title, "part": "romance" takes a whole novel after its front matter
  {"source": "machado-collection", "stories": [["contos/macn005.txt", "A cartomante"], ...]}  several corpus stories as one book
Several pages are joined with a blank line between them, each under its heading.

Then, for every source, in this order:
  "from": regex    the text starts at its first match (a whole Gutenberg book often opens on contents and a preface)
  "to": regex      and stops before its first match after that
  "parts": [{"from": …, "to": …, "title": "…"}, …]   instead of from/to, several pieces of the text joined
  "variant": "zh-hans"   on wiki sources, the script the wiki converts the page into (zh-hans, sr-ec, kk-cyrl…)
  "unwrap": true   lines broken inside paragraphs joined (Wikisource pages from scans), before the cuts
  "tables": true   on wikisource, wikibooks, wikipedia and html url sources, the text inside tables kept (left out
      otherwise): each cell a paragraph, its line breaks kept, such as verse in a centred block ({{block center}})
      or a work set in a header template («Заглавје»); the page's navigation and licence tables come with it, to cut
      with from/drop. Wikipedia then reads the article's HTML (its lead, or all with "full") instead of the extract
  "drop": [regex, …]       every match removed (multi-line; such as "\\[Illustration[^\\]]*\\]")
  "replace": [[regex, replacement], …]
  "append": "…"   a line added at the end, such as the source's credit

Usage: python3 tools/fetch_books.py --language pt [--only id,id...]
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import zipfile
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "books", ".cache")
MACHADO_ZIP = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/machado.zip"
USER_AGENT = "IdiomikoBookPacks/1.0 (https://github.com/zavanton123/idiomiko)"
GUTENBERG_MIRRORS = ("https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.txt", "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt")
STORYWEAVER_TEXTS = os.path.join(CACHE, "storyweaver", "books.jsonl")
LANGUAGE = "pt"  # the pack's language, set by main() from the manifest
SKIPPED = []  # pages left out because they could not be read; a run with any fails at the end


def fetch(url, retries=4):
    """Through curl, whose certificate store is the system's; the Wikimedia sites want a User-Agent."""
    for attempt in range(retries):
        result = subprocess.run(["curl", "-sS", "-f", "-L", "-m", "90", "-A", USER_AGENT, url], capture_output=True)
        if result.returncode == 0 and result.stdout:
            return result.stdout
        if attempt == retries - 1:
            raise RuntimeError(f"could not fetch {url}: {result.stderr.decode(errors='replace').strip()}")
        time.sleep(2 * (attempt + 1))


def cache_path(url):
    # A hash of the whole address keeps pages apart whose names differ only early on (long non-Latin titles).
    name = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + "_" + re.sub(r"[^A-Za-z0-9_.-]+", "_", url)[-100:]
    return os.path.join(CACHE, name)


def cached(url):
    os.makedirs(CACHE, exist_ok=True)
    path = cache_path(url)
    if os.path.exists(path):
        return open(path, "rb").read()
    data = fetch(url)
    open(path, "wb").write(data)
    return data


class WikiText(HTMLParser):
    """The readable text of a MediaWiki page's HTML: no headers, navigation, references, tables (unless asked for) or edit links."""

    SKIP_CLASSES = ("ws-noexport", "noprint", "mw-editsection", "reference", "mw-ref", "navbox", "toc", "headertemplate", "navigation", "mw-headline-number", "printfooter", "catlinks", "thumb", "gallery", "wikitable", "infobox", "metadata", "ambox", "hatnote", "mbox", "mw-jump", "shortdescription", "mw-cite")
    SKIP_TAGS = ("style", "script", "table", "sup", "figure", "img", "noscript")
    BLOCKS = ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "br", "blockquote", "dd", "dt", "tr", "center", "section")
    CELLS = ("td", "th", "caption")  # paragraphs of their own when tables are read

    def __init__(self, tables=False):
        super().__init__()
        self.tables = tables
        self.out = []
        self.stack = []  # (tag, skipped)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        ids = a.get("id") or ""
        skipped = (tag in self.SKIP_TAGS and not (self.tables and tag == "table")) or any(c.startswith(self.SKIP_CLASSES) for c in classes) or ids in ("toc", "navigationHeader")
        if tag in ("br", "img"):
            if tag == "br" and not self.skipping():
                self.out.append("\n")
            return
        self.stack.append((tag, skipped))
        if tag in self.BLOCKS and not self.skipping():
            self.out.append("\n")
        if self.tables and tag in self.CELLS and not self.skipping():
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break
        if tag in self.BLOCKS and not self.skipping() and not (tag == "br" and self.in_cell()):
            self.out.append("\n")
        if self.tables and tag in self.CELLS and not self.skipping():
            self.out.append("\n\n")

    def skipping(self):
        return any(skipped for _, skipped in self.stack)

    def in_cell(self):
        """In a table cell, read only with tables: there a <br> breaks a line once and source newlines are spaces, so verse keeps its lines."""
        return self.tables and any(tag in self.CELLS for tag, _ in self.stack)

    def handle_data(self, data):
        if not self.skipping():
            if self.in_cell():
                data = data.replace("\n", " ")
            self.out.append(data)

    def text(self):
        text = "".join(self.out)
        text = text.replace(" ", " ")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def wiki_api(site, params, tries=6):
    """A MediaWiki API reply. A rate limit or a reply that is not JSON is not kept: it is fetched again after a pause."""
    query = urllib.parse.urlencode({**params, "format": "json"})
    url = f"https://{site}/w/api.php?{query}"
    for attempt in range(tries):
        try:
            reply = json.loads(cached(url))
            if not (isinstance(reply, dict) and reply.get("error", {}).get("code") in ("ratelimited", "maxlag", "readonly", "internal_api_error_DBQueryError")):
                return reply
        except ValueError:
            pass
        os.remove(cache_path(url))
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"{site}: no usable reply after {tries} tries for {params}")


def wiki_page_text(site, page, heading=True, variant=None, tables=False):
    params = {"action": "parse", "page": page, "prop": "text|displaytitle", "disabletoc": 1}
    if variant:
        params["variant"] = variant
    reply = wiki_api(site, params)
    if "error" in reply:
        raise RuntimeError(f"{site}: {page}: {reply['error'].get('info')}")
    parser = WikiText(tables)
    parser.feed(reply["parse"]["text"]["*"])
    text = parser.text()
    if not heading:
        return text
    title = re.sub(r"<[^>]+>", "", reply["parse"].get("displaytitle") or page).split("/")[-1].strip()
    if text.split("\n", 1)[0].strip().casefold() == title.casefold():
        return text
    return f"{title}\n\n{text}"


def site_of(book, kind):
    """The wiki a book's pages are on: its own "site", or the pack language's wiki of that kind."""
    return book.get("site") or f"{LANGUAGE}.{kind}.org"


REFERENCE_HEADINGS = "Referências|References|Einzelnachweise|Références|Referencias|Riferimenti|Ver também|See also|Siehe auch|Voir aussi|Véase también|Weblinks|Liens externes|Enlaces externos|Ligações externas|External links|Bibliografia|Bibliography|Notas|Notes"


def wikipedia_intro(page, site=None, full=False, variant=None, tables=False):
    site = site or f"{LANGUAGE}.wikipedia.org"
    if tables:
        return wikipedia_html(page, site, full, variant)
    params = {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": page}
    if variant:
        params["variant"] = variant
    if not full:
        params["exintro"] = 1
    reply = wiki_api(site, params)
    p = list(reply["query"]["pages"].values())[0]
    text = (p.get("extract") or "").strip()
    if not text:
        raise RuntimeError(f"{site}: {page}: no extract")
    # Whole articles end on their lists of references and links, which are not reading.
    text = re.split(rf"\n=+ *({REFERENCE_HEADINGS}) *=+", text)[0]
    text = re.sub(r"\n=+ *([^=\n]+?) *=+\n", r"\n\n\1\n\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return f"{p['title']}\n\n{text}"


def wikipedia_html(page, site, full, variant):
    """An article read from its HTML, which keeps its tables: the extracts API removes them on the server."""
    params = {"action": "parse", "page": page, "prop": "text", "redirects": 1, "disabletoc": 1}
    if variant:
        params["variant"] = variant
    if not full:
        params["section"] = 0
    reply = wiki_api(site, params)
    if "error" in reply:
        raise RuntimeError(f"{site}: {page}: {reply['error'].get('info')}")
    parser = WikiText(tables=True)
    parser.feed(reply["parse"]["text"]["*"])
    text = re.split(rf"\n(?:{REFERENCE_HEADINGS})\n", "\n" + parser.text() + "\n")[0].strip()
    if not text:
        raise RuntimeError(f"{site}: {page}: no text")
    return f"{reply['parse']['title']}\n\n{text}"


def machado_corpus():
    data = cached(MACHADO_ZIP)
    return zipfile.ZipFile(io.BytesIO(data))


def machado_file(name):
    with machado_corpus() as z:
        # Windows-1252: the corpus writes its dashes and curly quotes above Latin-1.
        return z.read("machado/" + name).decode("cp1252", errors="replace").replace("\r\n", "\n")


def unwrap(text):
    """The corpus wraps lines inside paragraphs; paragraphs are blank-line separated, so lines are joined back."""
    paragraphs = re.split(r"\n\s*\n", text)
    joined = []
    for paragraph in paragraphs:
        lines = [line.strip() for line in paragraph.split("\n") if line.strip()]
        if not lines:
            continue
        joined.append(" ".join(lines))
    return "\n\n".join(joined)


def machado_story(file, story):
    """
    One story of a collection. The file opens with an index of the stories, one title each
    (broken over lines when long), and each story then begins with its title again.
    """
    raw = machado_file(file)
    lines = raw.split("\n")

    def norm(text):
        return re.sub(r"\s+", " ", text.strip().upper())

    def is_heading(text):
        """An upper-case line short enough to be a title or a piece of one ("A" / "CARTOMANTE", "D." / "PAULA")."""
        t = re.sub(r"\s+", " ", text.strip())
        return bool(t) and t == t.upper() and any(c.isalpha() for c in t) and len(t) < 80 and not t.endswith(",") and (not t.endswith(".") or len(t) <= 3)

    index_start = next((i for i, line in enumerate(lines) if norm(line) == "ÍNDICE"), None)
    if index_start is None:
        raise RuntimeError(f"{file}: no index")
    titles = []
    i = index_start + 1
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        if not is_heading(lines[i]):
            break
        parts = []
        while i < len(lines) and lines[i].strip() and is_heading(lines[i]):
            parts.append(lines[i].strip())
            i += 1
        titles.append(norm(" ".join(parts)))
    index_end = i
    wanted = norm(story)
    if wanted not in titles:
        raise RuntimeError(f"{file}: story {story!r} is not in the index {titles}")

    def heading_at(j):
        """The index title starting at line j, over consecutive heading lines, with the line after it."""
        parts, k = [], j
        while k < len(lines) and lines[k].strip() and is_heading(lines[k]) and len(parts) < 4:
            parts.append(lines[k].strip())
            k += 1
            if norm(" ".join(parts)) in titles:
                return norm(" ".join(parts)), k
        return None, j

    body_from = None
    j = index_end
    while j < len(lines):
        title, after = heading_at(j)
        if title == wanted:
            body_from = after
            break
        j += 1
    if body_from is None:
        raise RuntimeError(f"{file}: story {story!r} has no text after the index")
    stop = len(lines)
    j = body_from
    while j < len(lines):
        title, _ = heading_at(j)
        if title and title != wanted:
            stop = j
            break
        j += 1
    body = "\n".join(lines[body_from:stop])
    return f"{story}\n\n{strip_chapter_index(unwrap(body))}"


def strip_chapter_index(text):
    """A story with chapters lists them first; the list runs up to the second time the first chapter's heading appears."""
    paragraphs = text.split("\n\n")
    if not paragraphs or paragraphs[0].strip().upper() != "ÍNDICE" or len(paragraphs) < 3:
        return text
    first = paragraphs[1].strip()
    later = [k for k in range(2, len(paragraphs)) if paragraphs[k].strip() == first]
    if not later:
        return text
    return "\n\n".join(paragraphs[later[0]:])


def machado_novel(file):
    raw = machado_file(file)
    # Front matter ends where the first chapter heading starts.
    match = re.search(r"^(CAPÍTULO|CAPITULO|PRÓLOGO|AO LEITOR|ADVERTÊNCIA|I\n)", raw, re.MULTILINE)
    body = raw[match.start():] if match else raw
    body = re.sub(r"\n\s*FIM\s*$", "", body.strip())
    return unwrap(body)


def gutenberg(book_id, lines=False):
    """A Project Gutenberg plain text between its START and END lines, its italics marks and illustrations gone."""
    data = None
    for pattern in GUTENBERG_MIRRORS:
        try:
            data = cached(pattern.format(id=book_id))
            if data.lstrip().startswith(b"<"):
                raise RuntimeError("an HTML page, not the text")
            break
        except Exception as e:  # noqa: BLE001
            print(f"  {pattern.format(id=book_id)}: {e}", file=sys.stderr)
            data = None
    if data is None:
        raise RuntimeError(f"Gutenberg {book_id}: no mirror had the text")
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n").lstrip("\ufeff")
    start = re.search(r"^\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG.*$", text, re.MULTILINE)
    end = re.search(r"^\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG.*$", text, re.MULTILINE)
    if not start or not end:
        raise RuntimeError(f"Gutenberg {book_id}: no START/END lines")
    body = text[start.end():end.start()]
    body = re.sub(r"\[[^\]\n]{0,20}(?i:illustr|ilustr|abbildung|afbeelding|kuva|kép)[^\]]*\]", "", body)
    body = re.sub(r"^\s*End of (the )?Project Gutenberg.*$", "", body, flags=re.MULTILINE | re.IGNORECASE)
    body = re.sub(r"^Note: Project Gutenberg also has.*(\n.+)*", "", body, flags=re.MULTILINE)
    body = re.sub(r"^Images of the original pages.*(\n.+)*", "", body, flags=re.MULTILINE)
    body = re.sub(r"(?<![\w_])_(?=\S)([^_\n]+(?:\n[^_\n]+)*?)(?<=\S)_(?![\w_])", r"\1", body)
    body = re.sub(r"^\s*(\*\s*){3,}\s*$", "", body, flags=re.MULTILINE)
    body = re.sub(r"^.*(Produced by|Transcriber|E-text prepared by|This file was produced).*(\n.+)*", "", body, count=1, flags=re.MULTILINE)
    if lines:
        body = re.sub(r"[ \t]+\n", "\n", body)
        return re.sub(r"\n{3,}", "\n\n", body).strip()
    return unwrap(body)


def storyweaver(files):
    """StoryWeaver picture books, each under its title, with the credits CC BY asks for after its text."""
    index = {}
    with open(os.path.join(ROOT, "data", "storyweaver", f"{LANGUAGE}.tsv"), encoding="utf-8") as f:
        for row in f:
            cells = row.rstrip("\n").split("\t")
            if len(cells) >= 5:
                index[cells[0]] = {"title": cells[3], "authors": cells[4]}
    texts = {}
    with open(STORYWEAVER_TEXTS, encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            if record["file"] in files:
                texts[record["file"]] = record["text"]
    stories = []
    for file in files:
        if file not in texts:
            raise RuntimeError(f"StoryWeaver {file}: not read yet (run tools/build_storyweaver_index.py)")
        raw = texts[file].replace("\f", "\n\n")
        lines = raw.split("\n")
        # The first lines are the title and the credits; the back cover after the story repeats them in English.
        body = [ln for ln in lines[1:] if not re.match(r"^(Author|Illustrator|Translator|Written by|Illustrated by|Translated by)s?:", ln.strip())]
        story = "\n".join(ln for ln in body if not re.fullmatch(r"\s*\d{1,3}\s*", ln))
        story = re.split(r"\n\s*(This book was made possible|Pratham Books goes digital|Brought to you by|This book has been published on StoryWeaver|\(\w+[^)]*\)\s*$)", story)[0]
        title = index.get(file, {}).get("title") or lines[0].strip()
        credit = index.get(file, {}).get("authors", "")
        stories.append(f"{title}\n\n{unwrap(story)}\n\n(StoryWeaver, Pratham Books, CC BY 4.0{': ' + credit if credit else ''})")
    return "\n\n".join(stories)


def from_url(url, form, tables=False):
    data = cached(url).decode("utf-8", errors="replace")
    if form == "html":
        parser = WikiText(tables)
        parser.feed(data)
        return parser.text()
    return unwrap(data.replace("\r\n", "\n"))


def shape(book, text):
    """The book's own cuts and fixes: from/to or parts, then drop and replace."""
    def piece(spec, whole):
        start = 0
        if spec.get("from"):
            m = re.search(spec["from"], whole, re.MULTILINE)
            if not m:
                raise RuntimeError(f"{book['id']}: 'from' {spec['from']!r} not found")
            start = m.start()
        stop = len(whole)
        if spec.get("to"):
            m = re.compile(spec["to"], re.MULTILINE).search(whole, start + 1)
            if not m:
                raise RuntimeError(f"{book['id']}: 'to' {spec['to']!r} not found")
            stop = m.start()
        found = whole[start:stop].strip()
        return f"{spec['title']}\n\n{found}" if spec.get("title") else found

    if book.get("unwrap"):
        text = unwrap(text)
    if book.get("parts"):
        text = "\n\n".join(piece(p, text) for p in book["parts"])
    elif book.get("from") or book.get("to"):
        text = piece({"from": book.get("from"), "to": book.get("to")}, text)
    for pattern in book.get("drop", []):
        text = re.sub(pattern, "", text, flags=re.MULTILINE)
    for pattern, replacement in book.get("replace", []):
        text = re.sub(pattern, replacement, text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def attempt(fetcher, *args, **kwargs):
    """A page that cannot be read is left out, with a warning, so one missing chapter does not stop the bundle."""
    try:
        return fetcher(*args, **kwargs)
    except Exception as e:  # noqa: BLE001
        print(f"  warning: {e}", file=sys.stderr)
        SKIPPED.append(str(e))
        return None


def text_for(book):
    source = book["source"]
    if source == "machado":
        if "story" in book:
            return machado_story(book["file"], book["story"])
        return machado_novel(book["file"])
    if source == "machado-collection":
        return "\n\n".join(machado_story(file, story) for file, story in book["stories"])
    if source in ("wikisource", "wikibooks"):
        site = site_of(book, source)
        parts = [found for found in (attempt(wiki_page_text, site, page, heading=book.get("headings", True), variant=book.get("variant"), tables=book.get("tables", False)) for page in book["pages"]) if found]
        return "\n\n".join(parts)
    if source == "wikipedia":
        site = site_of(book, "wikipedia")
        return "\n\n".join(found for found in (attempt(wikipedia_intro, page, site, book.get("full", False), book.get("variant"), book.get("tables", False)) for page in book["pages"]) if found)
    if source == "gutenberg":
        return gutenberg(book["gutenberg"], lines=book.get("lines", False))
    if source == "storyweaver":
        return storyweaver(book["files"])
    if source == "url":
        if "text_urls" in book:
            return "\n\n".join(from_url(u, book.get("format", "text"), book.get("tables", False)) for u in book["text_urls"])
        return from_url(book["text_url"], book.get("format", "text"), book.get("tables", False))
    raise RuntimeError(f"unknown source {source!r}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    folder = os.path.join(ROOT, "tools", "books", args.language)
    manifest = json.load(open(os.path.join(folder, "books.json"), encoding="utf-8"))
    global LANGUAGE
    LANGUAGE = manifest.get("language", args.language)
    only = {s for s in args.only.split(",") if s}
    os.makedirs(os.path.join(folder, "text"), exist_ok=True)
    for book in manifest["books"]:
        if only and book["id"] not in only:
            continue
        text = shape(book, text_for(book))
        if book.get("append"):
            text = text.rstrip() + "\n\n" + book["append"]
        path = os.path.join(folder, "text", f"{book['id']}.txt")
        open(path, "w", encoding="utf-8").write(text.strip() + "\n")
        words = len(re.findall(r"\w+", text))
        print(f"{book['id']}: {words} words -> {os.path.relpath(path, ROOT)}")


if __name__ == "__main__":
    main()
    if SKIPPED:
        print(f"{len(SKIPPED)} page(s) left out, fetch again before building:", file=sys.stderr)
        for reason in SKIPPED:
            print(f"  {reason}", file=sys.stderr)
        sys.exit(1)
