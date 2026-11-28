"""
Manx for tools/build_frequency_list.py, once the counts have gone to their words (fold).

Past its commonest few thousand words the Manx list is words its Wikipedia writes once or twice, so the counts alone file
noise as words there. So:

- a name goes: a word the pack has not that the articles write with a capital inside a sentence at least NAME_SHARE of the
  times they write it there (Marchal, Erin, Groe), and a word of the pack English writes as often that they write mostly
  with a capital (Side, Pearl);
- a word the pack has not goes where the articles write it in lower case in fewer than SENSE_PAGES of them (from so few
  uses nobody can tell what it means: aailagh, croymmag, femblagh), or where the Scottish or Irish Gaelic pack has it
  (thug, quoted Gaelic), or English writes it as often (focus, frankincense).
"""

import json
import os
import re
import sqlite3
from collections import defaultdict

# The articles a word is written in lower case in (by number), and how often it is written inside a sentence, and how
# often with a capital there (note_page).
LOWER_PAGES = defaultdict(set)
INSIDE = defaultdict(lambda: [0, 0])
SENTENCE_END = re.compile(r"[.!?\n]+")

NAME_SHARE = 0.5
SENSE_PAGES = 3


def note_page(text, page, words):
    """Notes an article's uses of its words: [page] is its number, [words] cuts a text into words as the counts do."""
    for sentence in SENTENCE_END.split(text):
        for i, word in enumerate(words(sentence)):
            low = word.lower()
            if word == low:
                LOWER_PAGES[low].add(page)
            if i > 0:
                inside = INSIDE[low]
                inside[1] += 1
                if word != low:
                    inside[0] += 1


def glosses_of(path):
    """The pack's words' senses, as sets of plain glosses ("to cleave, split" is cleave and split), names left out."""
    out = defaultdict(set)
    if not os.path.exists(path):
        return out
    db = sqlite3.connect(path)
    for word, senses in db.execute("SELECT word_lc, senses FROM entries WHERE pos != 'name' ORDER BY id"):
        for sense in json.loads(senses):
            for gloss in sense.get("glosses", []):
                for part in re.split(r"[;,]", re.sub(r"\([^)]*\)", "", gloss.lower())):
                    part = re.sub(r"^(to|a|an|the) ", "", part.strip())
                    if part:
                        out[word].add(part)
    db.close()
    return out


def words_of(path):
    if not os.path.exists(path):
        return set()
    db = sqlite3.connect(path)
    out = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos != 'name'")}
    db.close()
    return out


def fold(scores, forms, pos, case, named, dictionaries, unmutated, english):
    """
    Leaves out names and the pack-less words too seldom written, as the block above says. [case] is how often each source
    writes a word and how often in lower case, [named] the days, months and languages (kept however written), [english]
    whether English writes a word as often. Returns what went (None: left out), and why.
    """
    glosses = glosses_of(os.path.join(dictionaries, "gv-en.sqlite"))
    gaelic = words_of(os.path.join(dictionaries, "gd-en.sqlite")) | words_of(os.path.join(dictionaries, "ga-en.sqlite"))

    def spelled(word):
        return set(forms.get(word, {})) | {word}

    def name(word):
        if word in named:
            return False
        if word in glosses:
            lowered = sum(n for f in spelled(word) for n, _ in case.get(f, {}).values())
            written = sum(t for f in spelled(word) for _, t in case.get(f, {}).values())
            return english(word) and lowered < NAME_SHARE * written
        capital = sum(INSIDE[f][0] for f in spelled(word) if f in INSIDE)
        inside = sum(INSIDE[f][1] for f in spelled(word) if f in INSIDE)
        return inside > 0 and capital >= NAME_SHARE * inside

    done = {}
    for word in sorted(scores):
        if name(word):
            del scores[word]
            done[word] = (None, "name")
    for word in sorted(scores):
        if word in glosses or word in named:
            continue
        pages = set().union(*(LOWER_PAGES.get(f, set()) for f in spelled(word)))
        if len(pages) < SENSE_PAGES or word in gaelic or english(word):
            del scores[word]
            done[word] = (None, "unsure" if len(pages) < SENSE_PAGES else "gaelic" if word in gaelic else "english")
    return done
