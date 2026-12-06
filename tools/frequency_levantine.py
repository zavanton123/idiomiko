"""
Levantine Arabic (apc): its dictionary pack's spellings and its frequency list (build_frequency_list.py --language apc).

The English Wiktionary files Levantine words under South Levantine Arabic (ajp: Palestinian, Jordanian) and North Levantine
Arabic (apc: Syrian, Lebanese), since 2023 one language, apc. The pack is built from both kaikki.org dumps joined
(join_dumps), their words and forms written unvowelled, as people write the dialect and as the reader compares them
(plain), with the Levantine words of the English entries' translation tables it lacks (translation_entries).

There is no Levantine Wikipedia, news corpus or Leipzig set. The list is counted from colloquial text only: the sentences of
Levanti (Guy Mor-Lan, CC BY-SA 4.0) that were collected and translated by hand (not its sentences generated from dictionary
entries, and not its Egyptian ones), the Shami Dialect Corpus (Abu Kwaik et al., Apache-2.0: Syrian, Lebanese, Palestinian
and Jordanian posts and stories) and Tatoeba's apc and ajp sentences (CC BY 2.0 FR), each the share of the blend WEIGHTS gives.
Only the pack's words are counted, so the many Standard Arabic words of the posts (هذا, الذي, سوف) are not listed, while
words the dialect shares with Standard Arabic are.

The reader keeps a Levantine word whole (parserType "spacedel", as Egyptian Arabic): والبيت, بيروح, منحكي, ما بعرفش are one word
each. A text word that is no word or form of the pack is read as one with letters in front (و, ف, ب, ل, ك, ال, ع "on", ه "this"),
a verb's ب, م (منروح), ح or رح in front, ما...ش around it, or a pronoun after it (levantine_parts); its count goes to the word
inside it and to the letters in front, which are words of the list (و, ال, ب, ل). A word's forms are the spellings counted for
it as whole words: its pack forms, a present with ب (بيروح of يروح), and its spellings with ه for ة, ي for ى, ا for أ or
إ, وا for و (راحوا).
"""
import csv
import io
import json
import os
import re
import sqlite3
import subprocess
import tarfile
import unicodedata
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICTIONARIES = os.path.join(ROOT, "dictionaries")
PACK = os.path.join(DICTIONARIES, "apc-en.sqlite")

KAIKKI = [("South Levantine Arabic", "SouthLevantineArabic"), ("North Levantine Arabic", "NorthLevantineArabic")]
JOINED = os.path.join(DICTIONARIES, "kaikki.org-dictionary-LevantineArabic.jsonl")

# Vowel signs, shadda, sukun, dagger alif and tatweel: the courses are written without them.
MARKS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭـ]")
ARABIC_RUN = re.compile("[ء-غف-يٱ-ۓە]+")
# A text's words: runs of Arabic letters, the marks inside them dropped first.
WORD = ARABIC_RUN


def plain(word):
    """[word] unvowelled, in NFC; of a table cell with a transcription or a label after it (عيّنت (ʕayyant), سمّى II), its
    first Arabic word; nothing when it has none or is more than one word."""
    word = MARKS.sub("", unicodedata.normalize("NFC", word or "")).strip()
    if not word:
        return ""
    if re.search(r"[A-Za-z(ʔʕ]", word):
        run = ARABIC_RUN.match(word)
        return run.group(0) if run else ""
    return word


def join_dumps():
    """The two kaikki.org dumps (downloaded to dictionaries/ when missing), South Levantine first, joined into one file
    (JOINED); its path."""
    if os.path.exists(JOINED):
        return JOINED
    parts = []
    for name, stem in KAIKKI:
        path = os.path.join(DICTIONARIES, f"kaikki.org-dictionary-{stem}.jsonl")
        if not os.path.exists(path):
            url = f"https://kaikki.org/dictionary/{name.replace(' ', '%20')}/kaikki.org-dictionary-{stem}.jsonl"
            subprocess.run(["curl", "-fsSL", "-o", path + ".part", url], check=True)
            os.replace(path + ".part", path)
        parts.append(path)
    with open(JOINED + ".part", "w", encoding="utf-8") as out:
        for path in parts:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    out.write(line if line.endswith("\n") else line + "\n")
    os.replace(JOINED + ".part", JOINED)
    return JOINED


def translation_entries(kept, english_dump, open_text):
    """
    The Levantine words of the English entries' translation tables (apc and ajp) that the pack's own entries lack, by part of
    speech, each glossed with the English word it translates: word -> pos -> glosses.
    """
    entries = defaultdict(lambda: defaultdict(list))
    with open_text(english_dump) as f:
        for line in f:
            if '"code": "apc"' not in line and '"code": "ajp"' not in line:
                continue
            d = json.loads(line)
            tables = [(t, None) for t in d.get("translations", [])] + [(t, s) for s in d.get("senses", []) for t in s.get("translations", [])]
            for t, s in tables:
                if t.get("code") not in ("apc", "ajp"):
                    continue
                for cell in re.split(r"[,،/]", t.get("word", "")):
                    word = plain(cell)
                    if not word or word in kept or not ARABIC_RUN.fullmatch(word):
                        continue
                    sense = t.get("sense") or ((s.get("glosses") or [None])[-1] if s else None)
                    gloss = d["word"] + (f" ({sense})" if sense else "")
                    if gloss not in entries[word][d.get("pos") or "unknown"]:
                        entries[word][d.get("pos") or "unknown"].append(gloss)
    return entries


# Spellings the dumps lack that the dialect's writers use for a word, by hand: word -> spellings. They go into the pack as
# its forms (build_dictionary) and into the list's reading of a text.
HAND_FORMS = {
    "إنه": "إنو انو انه",
    "لأنو": "لانو لإنه لأنه لانه",
    "أيش": "إيش ايش",
    "هلأ": "هلا",
    "هاد": "هاض",
    "هادي": "هاي",
    "زغير": "صغير",
    "زغيرة": "صغيرة",
}

# Common words the pack's tables file under a rarer word, read by hand: علي "on me" (not the verb "raise"), نحن "we" (not
# "we miss"), قلو and قلي "he told him, me" (قال with the dative, not "fry"), بدو "he wants" (not "Bedouins"), and words that are no words of the list: a
# vulgar insult and the name of the stories' heroine (نورس).
READ = {"علي": {"على"}, "نحن": {"نحنا"}, "قلو": {"قال"}, "قلي": {"قال"}, "قلها": {"قال"}, "قلهم": {"قال"}, "بدو": {"بد"}}
LEFT_OUT = {"منيك", "نورس"}

# Parts of speech that are no words of a text.
NOT_WORDS = {"name", "prefix", "suffix", "infix", "interfix", "circumfix", "affix", "symbol", "character", "phrase", "proverb",
             "prep_phrase", "root", "abbrev", "punct", "romanization"}

# Letters written onto the front of a word, as headwords of the list: and, so; the article; with, in; to, for; like; and, only
# before the article, on (ع of على: عالبيت) and this (ه of هاد: هالبيت), which before another word would read too many words
# wrongly (عمره is عمر + ه, not ع + مره).
CONJUNCTIONS = ("و", "ف")
FRONTS = {"بال": ("ب", "ال"), "كال": ("ك", "ال"), "عال": ("ع", "ال"), "هال": ("ه", "ال"), "لل": ("ل", "ال"), "ال": ("ال",),
          "ب": ("ب",), "ل": ("ل",), "ك": ("ك",)}
# Pronouns after a word, the dative ones (قلّي, جبلو) first: me, you, him (ه or و), her, us, you (plural), them.
SUFFIXES = ("ليها", "لهن", "لهم", "لكن", "لكم", "لكو", "لنا", "لها", "لي", "لك", "لو", "له",
            "هن", "هم", "ها", "كن", "كم", "كو", "نا", "ني", "كي", "ه", "و", "ك", "ي")
HAMZA = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا"})


def spellings_of(word):
    """[word]'s other spellings in the dialect's writing: without hamza on its alif, ه for a final ة, ي for a final ى, وا for a
    final و (راحو, راحوا)."""
    out = {word.translate(HAMZA)}
    for w in list(out) + [word]:
        if w.endswith("ة"):
            out.add(w[:-1] + "ه")
        if w.endswith("ى"):
            out.add(w[:-1] + "ي")
        if w.endswith("و") and len(w) > 2:
            out.add(w + "ا")
    out.discard(word)
    return out


def pack_forms(words, taken):
    """(form, word) rows the pack adds to its own: HAND_FORMS, and each word's spelling without the hamza on its alif (انا of
    أنا, اكل of أكل), which most write, where no word or form of the pack is spelled so."""
    rows = []
    for word, forms in HAND_FORMS.items():
        rows += [(form, word) for form in forms.split() if word in words and form not in taken]
    for word in sorted(words):
        bare = word.translate(HAMZA)
        if bare != word and bare not in taken:
            rows.append((bare, word))
    return rows


def present_stems(word):
    """The presents a word with ب, م, ح or ه in front may be: the rest when it starts as a present does (بيروح: يروح; منحكي:
    نحكي), and the first person's with its ا (بعرف: اعرف); never a word with the article (بالبيت is ب + البيت)."""
    rest = word[1:]
    out = [rest] if rest[:1] in "يتن" else []
    if rest[:1] not in "اأإآ" and not rest.startswith("ل"):
        out.append("ا" + rest)
    return out


class Lexicon:
    """The pack's words and forms, and how a text word is read as them."""

    def __init__(self, pack=PACK):
        db = sqlite3.connect(pack)
        poses = defaultdict(set)
        for word, pos in db.execute("SELECT word, pos FROM entries"):
            poses[word].add(pos)
        self.words = {w for w, ps in poses.items() if ps - NOT_WORDS}
        self.exact = defaultdict(set)
        for w in self.words:
            self.exact[w].add(w)
        for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
            if lemma in self.words:
                self.exact[form].add(lemma)
        db.close()
        for lemma, forms in HAND_FORMS.items():
            for form in forms.split():
                self.exact[form].add(lemma)
        # A verb's present with ب in front of its subjunctive (بيروح, بتروح, بنروح of يروح), the way most writers have it: made from
        # the forms in ي, which are the present's alone (a form in ت may be a past: تعلم "he learned").
        verbs = {w for w, ps in poses.items() if "verb" in ps}
        made = defaultdict(set)
        for form, lemmas in self.exact.items():
            for lemma in lemmas & verbs:
                if form[:1] == "ي" and len(form) > 2:
                    for person in "يتن":
                        made["ب" + person + form[1:]].add(lemma)
        for form, lemmas in made.items():
            if form not in self.exact:
                self.exact[form] = lemmas
        # A verb in ت (تطلع "look", تعرف "get to know") is spelled as another verb's present with ت (تطلع "she goes out", تعرف "you
        # know"), which the texts mostly mean: the word is either, shared by how common each is.
        self.either = {}
        for w in self.words:
            if w[:1] == "ت" and "verb" in poses[w]:
                others = {lemma for lemma in self.exact.get("ي" + w[1:], set()) if lemma != w and "verb" in poses.get(lemma, ())}
                if others and "ي" + w[1:] not in self.words:
                    self.either[w] = {w} | others
        self.variant = defaultdict(set)
        for form, lemmas in self.exact.items():
            for other in spellings_of(form):
                if other not in self.exact:
                    self.variant[other] |= lemmas

    def whole(self, word):
        """The words [word] is, written whole (a word, a form, or one of their spellings); a word of its own is itself."""
        if word in READ:
            return READ[word]
        if word in LEFT_OUT:
            return set()
        if word in self.either:
            return self.either[word]
        if word in self.words:
            return {word}
        return self.exact.get(word) or self.variant.get(word) or set()

    def with_pronoun(self, word):
        """The words of the pack [word] is with a pronoun after it, written whole as a word of their own (ابني of ابن, بنتي of
        بنت, عمي of عم): no form."""
        for suffix in SUFFIXES:
            base = word[:-len(suffix)]
            if not word.endswith(suffix) or len(base) < 2:
                continue
            for b in (base, base[:-1] + "ة" if base.endswith("ت") else None):
                if b and b in self.words:
                    return {b}
        return set()

    def _bases(self, word):
        """(lemmas, pieces) of [word] whole or with a pronoun after it (بيتو, مدرستي of مدرسة, عليه of على)."""
        found = self.whole(word)
        out = [(found, 0)] if found else []
        for suffix in SUFFIXES:
            base = word[:-len(suffix)]
            if not word.endswith(suffix) or len(base) < 2:
                continue
            for b in (base, base[:-1] + "ة" if base.endswith("ت") else None, base[:-1] + "ى" if base.endswith(("ي", "ا")) else None,
                      base + "ا" if base.endswith("و") else None, base + "ى" if suffix.startswith("ي") else None):
                if b and self.whole(b):
                    out.append((self.whole(b), 1))
                    break
        return out

    def _verb(self, word):
        """Also a present with ب, م, ح or ه in front of a subjunctive the pack has (بنروح, منحكي, حيروح)."""
        out = self._bases(word)
        if word[:1] in "بمحه" and len(word) > 3:
            for rest in present_stems(word):
                out += [(lemmas, n + 1) for lemmas, n in self._bases(rest) if rest not in self.words]
        return out

    def _stems(self, word):
        """Also inside the negation ما...ش or م...ش, or ...ش after a ما written apart (مابعرفش, ما بعرفش)."""
        out = self._verb(word)
        if word.endswith("ش") and len(word) > 3:
            for negation in ("ما", "م", ""):
                inner = word[len(negation):-1]
                if word.startswith(negation) and len(inner) >= (3 if not negation else 2):
                    for each in [inner] + ([inner[:-1] + "ه"] if inner.endswith("و") else []):
                        out += [(lemmas, n + 1) for lemmas, n in self._verb(each)]
        elif word.startswith("ما") and len(word) > 4:
            out += [(lemmas, n + 1) for lemmas, n in self._verb(word[2:])]
        return out

    def parts(self, word, rank=None):
        """
        (fronts, lemmas) of a text word: the letters in front of it (و, ال...) and the words it is a use of; None when no word of
        the pack is in it. Whole words first; then the reading with the fewest pieces, then (by [rank], a word -> rank function)
        the one whose word is the commonest.
        """
        found = self.whole(word)
        if found:
            return (), found
        fronts = [((), word)] + [((c,), word[len(c):]) for c in CONJUNCTIONS if word.startswith(c)]
        for clitics, rest in list(fronts):
            fronts += [(clitics + pieces, rest[len(front):]) for front, pieces in FRONTS.items()
                       if rest.startswith(front) and not (front == "ل" and rest.startswith("لل"))]
        best = None
        for clitics, rest in fronts:
            if len(rest) < 2:
                continue
            for lemmas, pieces in self._stems(rest):
                cost = min((rank(w) for w in lemmas), default=0) if rank else 0
                reading = (len(clitics) + pieces, cost, clitics, lemmas)
                if best is None or reading[:2] < best[:2]:
                    best = reading
        return None if best is None else (best[2], best[3])


def _levanti(path):
    """The Levantine sentences of Levanti collected and translated by hand: not its generated ones, nor its Egyptian ones."""
    csv.field_size_limit(1 << 30)
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["synthesized"] == "False" and row["dialect"] != "Egyptian":
                yield row["arabic"]


def _shami(paths):
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as f:
            yield from f


def _tatoeba(paths):
    import bz2
    for path in paths:
        with bz2.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                yield line.rstrip("\n").split("\t")[-1]


LEVANTI_URL = "https://huggingface.co/datasets/guymorlan/levanti/resolve/main/levanti_v1.csv"
SHAMI_URL = "https://raw.githubusercontent.com/GU-CLASP/shami-corpus/master/Data/{}.txt"
SHAMI_FILES = ("syrian", "Lebanees", "Palestinian", "jordinian")
TATOEBA_URL = "https://downloads.tatoeba.org/exports/per_language/{0}/{0}_sentences.tsv.bz2"
# Levanti's hand-collected sentences are 290,000 words of everyday speech; the Shami corpus 1.5 million words of posts and
# stories, with Standard Arabic mixed in; Tatoeba's are a few hundred sentences.
WEIGHTS = {"levanti": 0.45, "shami": 0.5, "tatoeba": 0.05}
LICENCES = {"levanti": "Levanti, hand-collected sentences (Guy Mor-Lan, CC BY-SA 4.0)",
            "shami": "Shami Dialect Corpus (Abu Kwaik et al., Apache-2.0)",
            "tatoeba": "Tatoeba apc + ajp (CC BY 2.0 FR)"}
# A word must be counted this often (all its uses, all sources) to be listed.
LEAST_COUNT = 3
FORMS_LISTED = 200


def tokens(text):
    return WORD.findall(MARKS.sub("", unicodedata.normalize("NFC", text)))


def _texts(download):
    levanti = download(LEVANTI_URL, "levanti_v1.csv")
    shami = [download(SHAMI_URL.format(name), f"shami-corpus/{name}.txt") for name in SHAMI_FILES]
    tatoeba = [download(TATOEBA_URL.format(code), f"tatoeba-{code}_sentences.tsv.bz2") for code in ("apc", "ajp")]
    return {"levanti": _levanti(levanti), "shami": _shami(shami), "tatoeba": _tatoeba(tatoeba)}


def build(size, download, pack=PACK):
    """The list: the pack's words by their uses' weighted counts, each source weighted by WEIGHTS."""
    lexicon = Lexicon(pack)
    counts = {kind: defaultdict(int) for kind in WEIGHTS}
    for kind, lines in _texts(download).items():
        for line in lines:
            for word in tokens(line):
                counts[kind][word] += 1
    share, raw = defaultdict(float), defaultdict(int)
    for kind, kind_counts in counts.items():
        total = sum(kind_counts.values())
        for word, n in kind_counts.items():
            share[word] += WEIGHTS[kind] * n / total
            raw[word] += n

    # First the words written whole, a word read as several shared by how common each is written whole by itself; then the
    # words with letters in front or a pronoun after, read with those counts. A form of a word that is also another word with
    # a pronoun after it is that word's when it is the commoner of the two written alone (ابني "my son", not "build!"; بنتي
    # "my daughter", not "you appeared"; عمي "my uncle", not "make blind!").
    alone = {w: share.get(w, 0.0) for w in lexicon.words}
    possessed = {}
    for word in share:
        found = lexicon.whole(word)
        if found and word not in lexicon.words:
            other = lexicon.with_pronoun(word)
            if other and max(alone.get(w, 0.0) for w in other) > max(alone.get(w, 0.0) for w in found):
                possessed[word] = other
    own = defaultdict(float)
    for word, value in share.items():
        found = possessed.get(word) or lexicon.whole(word)
        if len(found) == 1:
            own[next(iter(found))] += value
    order = {w: i for i, w in enumerate(sorted(own, key=lambda w: -own[w]))}

    def rank(w):
        return order.get(w, len(order))

    scores, totals, forms = defaultdict(float), defaultdict(int), defaultdict(lambda: defaultdict(float))
    for word, value in share.items():
        read = ((), possessed[word]) if word in possessed else lexicon.parts(word, rank)
        if read is None:
            continue
        fronts, lemmas = read
        weights = {w: own.get(w, 0.0) for w in lemmas}
        whole = sum(weights.values())
        for lemma in lemmas:
            part = weights[lemma] / whole if whole else 1 / len(lemmas)
            if part <= 0:
                continue
            scores[lemma] += value * part
            totals[lemma] += raw[word]
            if not fronts and word not in possessed and lexicon.whole(word):
                forms[lemma][word] += value * part
        for front in fronts:
            head = next(iter(lexicon.whole(front)), front)
            scores[head] += value
            totals[head] += raw[word]
            forms[head][front] += value

    ranked = [w for w in sorted(scores, key=lambda w: (-scores[w], w)) if totals[w] >= LEAST_COUNT][:size]
    label = " + ".join(LICENCES[kind] for kind in WEIGHTS)
    # The headword as most write it: the pack's spelling, or the same without its hamza when that is commoner. Two words of the
    # pack so written alike (أخت, إخت) are one word, at the commoner's rank.
    heads, merged = [], {}
    for lemma in ranked:
        written = forms[lemma]
        head = lemma
        bare = lemma.translate(HAMZA)
        if bare != lemma and bare not in lexicon.words and written.get(bare, 0) > written.get(lemma, 0):
            head = bare
        if head in merged:
            for form, value in written.items():
                merged[head][form] = merged[head].get(form, 0.0) + value
            continue
        merged[head] = dict(written)
        heads.append(head)
    lines = [f"# source: {label}", f"# words: {len(heads)}"]
    for head in heads:
        written = merged[head]
        listed = sorted(written, key=lambda f: (-written[f], f))[:FORMS_LISTED]
        listed = [head] + [f for f in listed if f != head][:FORMS_LISTED - 1]
        lines.append(head + "\t" + " ".join(listed))
    return "\n".join(lines) + "\n", label
