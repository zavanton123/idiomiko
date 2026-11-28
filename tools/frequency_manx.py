"""
Manx for tools/build_frequency_list.py, once the counts have gone to their words (fold).

Past its commonest few thousand words the Manx list is words its Wikipedia writes once or twice, so the counts alone file
noise as words there. So:

- a name goes: a word the pack has not that the articles write with a capital inside a sentence at least NAME_SHARE of the
  times they write it there (Marchal, Erin, Groe), and a word of the pack English writes as often that they write mostly
  with a capital (Side, Pearl);
- a mutated spelling or another spelling of a commoner word is that word's, with its forms, where no sense of its own in
  the pack says otherwise: one its gloss names a variant of (ineen of inneen, shooill of shooyl), an initial mutation either
  way (toccar of doccar, geddin of keddin), çh written ch (chirrym of çhirrym), a vowel more or less beside a vowel or a
  consonant doubled or not (feu of feeu, jeeg of jeeig, slaneid of slanid, janoo of jannoo), a vowel for another or lh for l
  where the pack glosses both alike (fyrryn of firryn, lhiare of liare), and a verb's stem under its verbal noun (scolt of
  scoltey, mooadee of mooadaghey);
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
VOWELS = "aeiouy"
VARIANT = re.compile(r"\(variant of ([a-zç]+)\)")
# How a verb's stem makes its verbal noun (scolt: scoltey, mooadee: mooadaghey, jeeagh: jeeaghyn).
VERBAL_NOUNS = (("", "ey"), ("", "aghey"), ("ee", "aghey"), ("", "yn"))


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
    """
    The pack's words' senses, as sets of plain glosses ("to cleave, split" is cleave and split), names left out; and the
    words a gloss names a word a variant of ("daughter (variant of inneen)").
    """
    out, variants = defaultdict(set), {}
    if not os.path.exists(path):
        return out, variants
    db = sqlite3.connect(path)
    for word, senses in db.execute("SELECT word_lc, senses FROM entries WHERE pos != 'name' ORDER BY id"):
        for sense in json.loads(senses):
            for gloss in sense.get("glosses", []):
                variant = VARIANT.search(gloss)
                if variant:
                    variants.setdefault(word, variant.group(1))
                for part in re.split(r"[;,]", re.sub(r"\([^)]*\)", "", gloss.lower())):
                    part = re.sub(r"^(to|a|an|the) ", "", part.strip())
                    if part:
                        out[word].add(part)
    db.close()
    return out, variants


def words_of(path):
    if not os.path.exists(path):
        return set()
    db = sqlite3.connect(path)
    out = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos != 'name'")}
    db.close()
    return out


def spellings(word, unmutated):
    """
    The words [word] may be another spelling of, as (spelling, kind): its radicals ("mutated"); with çh for ch or ch for
    çh, a vowel more or less beside a vowel, or a consonant doubled or not ("spelled"); with a vowel for another, or lh for
    l ("respelled"); and a stem's verbal nouns ("verbal").
    """
    out = [(r, "mutated") for r in sorted(unmutated(word))]
    if "çh" in word:
        out.append((word.replace("çh", "ch"), "spelled"))
    if "ch" in word:
        out.append((word.replace("ch", "çh"), "spelled"))
    for i, c in enumerate(word):
        if c in VOWELS and len(word) > 3 and any(n in VOWELS for n in word[max(i - 1, 0):i] + word[i + 1:i + 2]):
            out.append((word[:i] + word[i + 1:], "spelled"))
    for i in range(1, len(word) + 1):
        if word[i - 1] in VOWELS or word[i:i + 1] in tuple(VOWELS):
            out += [(word[:i] + v + word[i:], "spelled") for v in VOWELS]
    for i in range(1, len(word)):
        if word[i] == word[i - 1] and word[i] not in VOWELS and len(word) > 3:
            out.append((word[:i] + word[i + 1:], "spelled"))
        elif word[i] not in VOWELS and word[i - 1] in VOWELS:
            out.append((word[:i] + word[i] + word[i:], "spelled"))
    for i, c in enumerate(word):
        if c in VOWELS:
            out += [(word[:i] + v + word[i + 1:], "respelled") for v in VOWELS if v != c]
    if "lh" in word:
        out.append((word.replace("lh", "l", 1), "respelled"))
    elif word.startswith("l"):
        out.append(("lh" + word[1:], "respelled"))
    for stem, ending in VERBAL_NOUNS:
        if word.endswith(stem) and len(word) - len(stem) >= 3:
            out.append((word[:len(word) - len(stem)] + ending, "verbal"))
    return [(s, kind) for s, kind in dict.fromkeys(out) if s != word]


def fold(scores, forms, pos, case, named, dictionaries, unmutated, english):
    """
    Leaves out names and the pack-less words too seldom written, and moves each spelling of a commoner word into it, as the
    block above says. [case] is how often each source writes a word and how often in lower case, [named] the days, months
    and languages (kept however written), [unmutated] the radicals a spelling may be a mutation of, [english] whether
    English writes a word as often. Returns what went where (None: left out), and why.
    """
    glosses, variants = glosses_of(os.path.join(dictionaries, "gv-en.sqlite"))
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
    # Each spelling's word: its own, else the commonest that lists it; and the spellings each radical's mutations are.
    owner = {}
    for word in sorted(scores, key=lambda w: (-scores[w], w)):
        owner[word] = word
    for word in sorted(scores, key=lambda w: (-scores[w], w)):
        for form in sorted(forms.get(word, {}), key=lambda f: (-forms[word][f], f)):
            owner.setdefault(form, word)
    mutations = defaultdict(set)
    for spelling in owner:
        for radical in unmutated(spelling):
            mutations[radical].add(spelling)
    moved = {}

    def now(word):
        while word in moved:
            word = moved[word]
        return word

    # The rarest first, so that a chain of spellings ends at the commonest.
    for word in sorted(scores, key=lambda w: (scores[w], w)):
        if word in named:
            continue
        tries = [(variants[word], "variant")] if word in variants else []
        tries += spellings(word, unmutated) + [(m, "mutated") for m in sorted(mutations.get(word, ()))]
        for spelling, kind in tries:
            into = now(owner[spelling]) if spelling in owner else None
            if into is None or into == word or into not in scores:
                continue
            if kind != "variant" and (scores[into], into) < (scores[word], word):
                continue
            mine, theirs = glosses.get(word, set()), glosses.get(into, set()) | glosses.get(spelling, set())
            if kind == "verbal" and "verb" not in pos.get(word, set()):
                continue
            if kind in ("mutated", "spelled") and mine and not mine & theirs or kind == "respelled" and not mine & theirs:
                continue
            scores[into] += scores.pop(word)
            for form, share in forms.pop(word, {}).items():
                forms[into][form] = forms[into].get(form, 0) + share
            moved[word] = into
            done[word] = (into, kind)
            break
    for word in sorted(scores):
        if word in glosses or word in named:
            continue
        pages = set().union(*(LOWER_PAGES.get(f, set()) for f in spelled(word)))
        if len(pages) < SENSE_PAGES or word in gaelic or english(word):
            del scores[word]
            done[word] = (None, "unsure" if len(pages) < SENSE_PAGES else "gaelic" if word in gaelic else "english")
    return done
