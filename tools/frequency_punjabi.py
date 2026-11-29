"""
Punjabi for tools/build_frequency_list.py (Gurmukhi).

The pa-en pack is small, and texts spell many of its words otherwise than it does: without the nukta (ਫਿਲਮ for ਫ਼ਿਲਮ,
ਖਾਸ for ਖ਼ਾਸ), without the addak (ਉਥੇ for ਉੱਥੇ, ਵਿਚੋਂ for ਵਿੱਚੋਂ, ਤਕ for ਤੱਕ), with tippi for bindi or the other way
round; and they write an oblique pronoun with its postposition joined on (ਉਸਨੇ, ਇਸਦਾ, ਜਿਸਨੂੰ). So a form the pack
lacks is (relink):

- the pronoun's, when it is an oblique pronoun with a postposition joined on;
- else the word of the pack's word or form spelled as it is but for nukta (ਲ਼ as ਲ: ਕਾਲੇ of ਕਾਲ਼ਾ), addak, tippi and bindi,
  a subjoined ਹ (ਥੋੜੀ for ਥੋੜ੍ਹੀ), and in a longer word a sihari before the last letter or ਣ for a last ਨ (ਸ਼ਾਮਿਲ for
  ਸ਼ਾਮਲ), the commonest (loose); or, failing that, but for a last bindi (ਨਹੀ for ਨਹੀਂ).

Most of the pack's words have no forms table, and the tables spell a -ਨਾ verb's infinitive with ਣ (ਪੜ੍ਹਣ), where texts
write ਨ as well (ਪੜ੍ਹਨ): so each word's regular forms are made by its kind, gender and ending (regular_forms), and filed
under it where the pack has no such word or form, and so are the verbs' irregular forms (IRREGULAR).

And the pack lacks thousands of everyday words (ਜਿੱਥੇ, ਹੋਟਲ, ਹਿੱਸਾ, ਚਲਾਉਣਾ): they are found in the corpus itself, as
the Kannada list finds them (induce), from the forms no word of the pack explains; names and English among the commoner
ones are left out by hand (NOT_WORDS), and WORDS are added by hand.

And the pack has many words twice, spelled with and without the nukta or addak (ਜ਼ਮੀਨ and ਜਮੀਨ, ਖ਼ੁਸ਼ੀ and ਖੁਸ਼ੀ, ਪੱਗ
and ਪਗ): two words spelled so that share a word of their glosses are one, under the spelling texts use most (spellings).
Two that share none stay apart (ਸਾਲ "year", ਸ਼ਾਲ "shawl"; ਪਤਾ "address", ਪੱਤਾ "leaf").

Once counted (fold), a form counts only its uses as a word, spread over the corpus's pages: not what one article repeats,
nor its uses as a piece of a name or of a word a space split (read_usage); a noun mostly so used is a name and left out,
with those left out by hand (NOT_LISTED). A verb's forms that tell no verb count for it only beside its telling ones
(_unpieced). And a word that is another's form or spelling is filed under it (_refile): by its glosses ("(variant of
ਉਹਨਾਂ)", "(plural of ਕਿਰਿਆ)"), by hand (VARIANTS), as a spelling (variant_key, glossed_key), a plural, oblique or
feminine (FORM_BASE) or a conjunctive participle written as one word (ਬਣਕੇ). Last (_tidy), the spellings and forms these
miss go to their words (ਘਿਉ, ਮਹਾਦੀਪ, ਟੈਕਨੋਲੋਜੀ; ਰੋਣ, ਕੁਆਰਾ, ਸ਼ੇਰਨੀ), and words written as two (ਰੇਲਗੱਡੀ), English of
titles (ਪਿਕਚਰ) and names the sentences write with ਸਿੰਘ, ਜੀ or after a title (ਦਿਆਲ) are left out.
"""
import heapq
import io
import itertools
import json
import os
import re
import sqlite3
import tarfile
import unicodedata
from collections import Counter

import frequency_marathi

NUKTA = "਼"
ADDAK = "ੱ"
TIPPI = "ੰ"
BINDI = "ਂ"
SUBJOINED_HA = "੍ਹ"
LONGER = 5
VOWEL_SIGNS = "ਾਿੀੁੂੇੈੋੌ"
VOWELS = "ਅਆਇਈਉਊਏਐਓਔ"
# A verb's stem after which the infinitive is -ਨਾ (ਕਰਨਾ, ਪੜ੍ਹਨਾ, ਸੁਣਨਾ), which texts also write -ਣਾ; else it is -ਣਾ only.
N_STEMS = ("ਰ", "ੜ", "ਣ", "ਨ", "ਲ਼", "ੜ੍ਹ", "ਰ੍ਹ")
NOMINAL_KINDS = {"noun", "adj", "det", "num"}
CONSONANT = re.compile("[\u0a15-\u0a39\u0a59-\u0a5e]")


def folded(word):
    """A Gurmukhi spelling without nukta and addak, with bindi for tippi."""
    return word.replace(NUKTA, "").replace(ADDAK, "").replace(TIPPI, BINDI)


def marks(word):
    """How many nuktas and addaks [word] is written with."""
    return word.count(NUKTA) + word.count(ADDAK)


def loose(word):
    """
    [folded], without a subjoined ਹ (ਥੋੜ੍ਹੀ as ਥੋੜੀ, ਪੜ੍ਹਨ as ਪੜਨ), and in a longer word without a sihari before the last
    letter and with ਨ for a last ਣ, as texts write such words either way (ਸ਼ਾਮਿਲ and ਸ਼ਾਮਲ, ਪ੍ਰਕਾਸ਼ਿਤ and ਪ੍ਰਕਾਸ਼ਤ,
    ਮਹੱਤਵਪੂਰਣ and ਮਹੱਤਵਪੂਰਨ).
    """
    word = folded(word).replace(SUBJOINED_HA, "")
    if len(word) >= LONGER:
        if word[-2] == "ਿ" and word[-1] not in VOWEL_SIGNS + BINDI:
            word = word[:-2] + word[-1]
        if word[-1] == "ਣ":
            word = word[:-1] + "ਨ"
    return word




# The oblique pronouns texts write their postpositions onto, and their words.
OBLIQUE_PRONOUNS = {
    "ਉਸ": "ਉਹ", "ਇਸ": "ਇਹ", "ਉਹ": "ਉਹ", "ਇਹ": "ਇਹ", "ਜਿਸ": "ਜੋ", "ਕਿਸ": "ਕੌਣ",
    "ਉਨ੍ਹਾਂ": "ਉਹ", "ਉਹਨਾਂ": "ਉਹ", "ਇਨ੍ਹਾਂ": "ਇਹ", "ਇਹਨਾਂ": "ਇਹ", "ਜਿਨ੍ਹਾਂ": "ਜੋ", "ਜਿਹਨਾਂ": "ਜੋ", "ਕਿਨ੍ਹਾਂ": "ਕੌਣ",
}
JOINED_POSTPOSITIONS = ("ਨੇ", "ਨੂੰ", "ਦਾ", "ਦੀ", "ਦੇ", "ਦੀਆਂ", "ਤੋਂ", "ਵਿੱਚ", "ਵਿਚ", "ਨਾਲ", "ਲਈ", "ਕੋਲ", "ਤੇ", "ਚ")

OVERRIDES = {
    # The plural obliques texts write with ਨ੍ਹ, which the pack has under the spelling with ਹ.
    "ਉਨ੍ਹਾਂ": ["ਉਹ"], "ਇਨ੍ਹਾਂ": ["ਇਹ"], "ਜਿਨ੍ਹਾਂ": ["ਜੋ"], "ਜਿਹਨਾਂ": ["ਜੋ"], "ਕਿਨ੍ਹਾਂ": ["ਕੌਣ"],
    "ਕਿਸੇ": ["ਕੋਈ"],
    # ਮਾਂ "mother", not the dialect dative of ਮੈਂ; ਧੀ "daughter".
    "ਮਾਂ": ["ਮਾਂ"], "ਮਾਵਾਂ": ["ਮਾਂ"], "ਧੀ": ["ਧੀ"], "ਧੀਆਂ": ["ਧੀ"],
    # The possessives, which the pack gives as forms of their pronouns.
    **{f: ["ਮੈਂ"] for f in ("ਮੇਰਾ", "ਮੇਰੀ", "ਮੇਰੇ", "ਮੇਰੀਆਂ")},
    **{f: ["ਤੂੰ"] for f in ("ਤੇਰਾ", "ਤੇਰੀ", "ਤੇਰੇ", "ਤੇਰੀਆਂ")},
    **{f: ["ਅਸੀਂ"] for f in ("ਸਾਡਾ", "ਸਾਡੀ", "ਸਾਡੇ", "ਸਾਡੀਆਂ")},
    **{f: ["ਤੁਸੀਂ"] for f in ("ਤੁਹਾਡਾ", "ਤੁਹਾਡੀ", "ਤੁਹਾਡੇ", "ਤੁਹਾਡੀਆਂ")},
    # The present participle of ਦੇਣਾ as texts write it (the pack has ਦੇਂਦਾ).
    **{f: ["ਦੇਣਾ"] for f in ("ਦਿੰਦਾ", "ਦਿੰਦੇ", "ਦਿੰਦੀ", "ਦਿੰਦੀਆਂ")},
    # The stem, not ਵਣ "forest" spelled with ਬ.
    "ਬਣ": ["ਬਣਨਾ"],
    # The oblique of ਸਮਾਂ "time" (the pack files it under a spelling ਸਮੈ it has no entry for).
    "ਸਮੇਂ": ["ਸਮਾਂ"],
    # ਵਿੱਚ and ਵਿੱਚੋਂ cut short ('ਚ, 'ਚੋਂ), which the reader reads without the apostrophe.
    "ਚ": ["ਵਿੱਚ"], "ਚੋਂ": ["ਵਿੱਚੋਂ"],
    # ਵਾਲਾ "the one who, -er" (the pack's ਵਾਲ਼ਾ) is no form of ਵਾਲ "hair" (the pack's vocative).
    **{f: ["ਵਾਲ਼ਾ"] for f in ("ਵਾਲਾ", "ਵਾਲੇ", "ਵਾਲੀ", "ਵਾਲੀਆਂ", "ਵਾਲਿਆਂ")},
    # Forms of ਮੰਨਣਾ and ਰੱਖਣਾ far more than ਮੰਨੀ "a thick cake" and ਰੱਖ "protection".
    "ਮੰਨੀ": ["ਮੰਨਣਾ"], "ਰੱਖ": ["ਰੱਖਣਾ"], "ਰਖ": ["ਰੱਖਣਾ"],
    # Words the pack lacks (WORDS), not the others it spells alike: ਕੇਸ "case" (ਕੇਸ਼ "hair"), ਪਦ "verse, post" (ਪੱਦ "fart"),
    # ਗੋਲੀ "bullet, pill" (ਗੋਲਾ "slave"), ਕੱਪ "cup" (ਕੱਪਣਾ "to cut").
    "ਕੇਸ": ["ਕੇਸ"], "ਕੇਸਾਂ": ["ਕੇਸ"], "ਪਦ": ["ਪਦ"], "ਗੋਲੀ": ["ਗੋਲੀ"], "ਗੋਲੀਆਂ": ["ਗੋਲੀ"], "ਕੱਪ": ["ਕੱਪ"], "ਕੱਪਾਂ": ["ਕੱਪ"],
    # ਕਰਨ is ਕਰਨਾ's oblique infinitive far more than the noun "doing".
    "ਕਰਨ": ["ਕਰਨਾ"],
    # The feminine of ਦਾ, which the pack has as an entry of its own; ਪੂਰੀ is ਪੂਰਾ's far more than the bread.
    "ਦੀ": ["ਦਾ"], "ਪੂਰੀ": ["ਪੂਰਾ"],
    # The past of ਰੱਖਣਾ far more than ਰੱਖਿਆ "defence".
    "ਰੱਖਿਆ": ["ਰੱਖਣਾ"], "ਰਖਿਆ": ["ਰੱਖਣਾ"],
    # ਬਾਰਾਂ "twelve", not the plural of ਬਾਰ (ਵਾਰ "time").
    "ਬਾਰਾਂ": ["ਬਾਰਾਂ"],
    # The oblique infinitive of ਜਾਣਾ and ਜਾਣਨਾ far more than ਜਾਣ "knowledge"; ਜਾਣੇ, ਜਾਣੋ are ਜਾਣਨਾ's.
    "ਜਾਣ": ["ਜਾਣਾ", "ਜਾਣਨਾ"], "ਜਾਣੇ": ["ਜਾਣਨਾ"], "ਜਾਣੋ": ["ਜਾਣਨਾ"],
    # ਦੁਨੀਆ "world" and ਨੂੰ as texts write them most.
    # ਜਨ "people", not ਜਨਵਰੀ cut short; ਨਾਲੋਂ "than", ਨਾਲ's, not ਨਾਲ੍ਹ "horseshoe"'s; ਸੰਨ "year (of an era)", not ਸੰਨ੍ਹ
    # "breach"; ਜਮ੍ਹਾਂ "deposited", not ਜਮ's; ਪੜਾਵਾਂ the plural of ਪੜਾਅ "stage", not of ਪੜ੍ਹਾਉਣਾ.
    "ਜਨ": ["ਜਨ"], "ਨਾਲੋਂ": ["ਨਾਲ"], "ਨਾਲੋ": ["ਨਾਲ"], "ਨਾਲ਼ੋਂ": ["ਨਾਲ"], "ਸੰਨ": ["ਸੰਨ"], "ਜਮ੍ਹਾਂ": ["ਜਮ੍ਹਾਂ"], "ਪੜਾਵਾਂ": ["ਪੜਾਅ"],
    "ਦੁਨੀਆਂ": ["ਦੁਨੀਆ"], "ਨੁੰ": ["ਨੂੰ"], "ਅਪਰੈਲ": ["ਅਪ੍ਰੈਲ"], "ਕਾਰਣ": ["ਕਾਰਨ"], "ਕਾਰਣਾਂ": ["ਕਾਰਨ"],
    # ਆਪਣਾ and ਇਨ੍ਹਾਂ spelled otherwise.
    **{f: ["ਆਪ"] for f in ("ਅਪਣੀ", "ਅਪਣੇ", "ਅਪਣੀਆਂ")}, "ਇੰਨ੍ਹਾਂ": ["ਇਹ"],
    # Words the pack lacks (WORDS), not the others spelled alike: ਆਗਿਆ "permission" (ਆਗਾ's oblique by rule), ਸਤਰ "line"
    # (ਸੱਤਰ "seventy"); and ਜ਼ਰੀਏ "by means of", ਜ਼ਰੀਆ's oblique, not ਜਰਨਾ's subjunctive.
    "ਆਗਿਆ": ["ਆਗਿਆ"], "ਸਤਰ": ["ਸਤਰ"], "ਸਤਰਾਂ": ["ਸਤਰ"], "ਜ਼ਰੀਏ": ["ਜ਼ਰੀਆ"], "ਜਰੀਏ": ["ਜ਼ਰੀਆ"],
}

# Names and surnames the pack has as words (ਸਿੰਘ "lion" is the Sikh surname in text), and letters.
EXCLUDE = {"ਸਿੰਘ", "ਕੌਰ", "ਕੁਮਾਰ", "ਮੋਹਨ", "ਸੁਰਜੀਤ", "ਗਿੱਲ", "ਕਪੂਰ", "ਬੀ", "ਆਲ", "ਕਾ"}


GLOSS_WORD = re.compile(r"[a-z]{3,}")
GLOSS_STOP = {"the", "and", "for", "with", "from", "that", "this", "form", "used", "one", "something", "someone", "person",
              "thing", "act", "state", "being", "having", "which", "who", "make", "made", "into", "out", "not", "any", "all",
              "punjabi", "spelling", "alternative", "standard", "india", "pakistan", "also", "very", "etc", "kind", "type",
              "masculine", "feminine", "plural", "singular", "oblique", "direct"}


# A gloss that only names the spelling with the nukta ("nuqtaless form of ਜ਼ਮੀਨ (zamīn)").
NUQTALESS = re.compile(r"^nuqtaless form of (\S+)")


def gloss_words(dictionaries):
    """Each word of the pa-en pack: the content words of its glosses (but those that call it a nuqtaless form), and the
    words those call it the nuqtaless form of."""
    words, nuqtaless = {}, {}
    with sqlite3.connect(os.path.join(dictionaries, "pa-en.sqlite")) as db:
        for word, senses in db.execute("SELECT word_lc, senses FROM entries"):
            glosses = [g for s in json.loads(senses) for g in s.get("glosses", [])]
            own = " ".join(g for g in glosses if not NUQTALESS.match(g)).lower()
            words.setdefault(word, set()).update(set(GLOSS_WORD.findall(own)) - GLOSS_STOP)
            nuqtaless.setdefault(word, set()).update(m.group(1) for m in map(NUQTALESS.match, glosses) if m)
    return words, nuqtaless


def spellings(dictionaries, is_word, count):
    """
    The words of the pack that are another's spelling (see the module's note): word -> the spelling it is filed under. A
    word glossed as another's nuqtaless form is filed under that word.
    """
    glossed, nuqtaless = gloss_words(dictionaries)
    moved = {}
    for w, targets in nuqtaless.items():
        targets = [t for t in targets if t != w and is_word(t) and not nuqtaless.get(t)]
        # Only a word that is nothing else (ਜੰਗ is "war" as well as the nuqtaless ਜ਼ੰਗ "rust").
        if targets and is_word(w) and not glossed[w]:
            moved[w] = max(targets, key=lambda t: (count(t), t))
    groups = {}
    for w in glossed:
        if is_word(w) and w not in moved:
            groups.setdefault(folded(w), []).append(w)
    for group in groups.values():
        group = sorted(group, key=lambda w: (-count(w), w))
        for i, w in enumerate(group[1:], 1):
            head = next((h for h in group[:i] if h not in moved and glossed[h] & glossed[w]), None)
            if head:
                moved[w] = head
    return moved


def pack_genders(dictionaries):
    """Each noun of the pa-en pack: "m", "f" or "" as its senses tag it."""
    genders = {}
    with sqlite3.connect(os.path.join(dictionaries, "pa-en.sqlite")) as db:
        for word, senses in db.execute("SELECT word_lc, senses FROM entries WHERE pos = 'noun'"):
            tags = {t for sense in json.loads(senses) for t in sense.get("tags", [])}
            genders[word] = genders.get(word, "") + ("m" if "masculine" in tags else "") + ("f" if "feminine" in tags else "")
    return genders


def nominal_forms(word, kinds, gender):
    """A noun's or adjective's regular forms: of one in -ਾ its oblique and plural (ਮਾਮਲੇ, ਮਾਮਲਿਆਂ), feminine (ਕਾਲੀ,
    ਕਾਲੀਆਂ) or plural in -ਵਾਂ (ਭਾਸ਼ਾਵਾਂ) by its kind and gender; of one in another vowel its plural in -ਆਂ (ਵਿਦਿਆਰਥੀਆਂ);
    of one in a consonant its plural in -ਾਂ (ਪਿੰਡਾਂ). Not the ablative in -ੋਂ, as ਵਰਤੋਂ "use" is no ਵਰਤ "fast"'s."""
    adjective = bool(kinds & {"adj", "det", "num"})
    if word.endswith("ਾ"):
        stem = word[:-1]
        forms = [stem + "ੇ", stem + "ਿਆਂ", stem + "ਿਆ"] if adjective or "f" not in gender or "m" in gender else []
        if adjective:
            forms += [stem + "ੀ", stem + "ੀਆਂ"]
        if "noun" in kinds and "m" not in gender:
            forms.append(word + "ਵਾਂ")
        return forms
    if word[-1] in VOWEL_SIGNS or word[-1] in VOWELS:
        return [] if adjective and "noun" not in kinds else [word + "ਆਂ"]
    if word[-1] in (BINDI, TIPPI) or adjective and "noun" not in kinds:
        return []
    return [word + "ਾਂ"]


def verb_stem(verb):
    """A verb's stem and the letters of its infinitive (ਣ, or ਨ and ਣ), or None."""
    if len(verb) < 3 or not verb.endswith(("ਣਾ", "ਨਾ")):
        return None
    stem = verb[:-2]
    return stem, ("ਨ", "ਣ") if stem.endswith(N_STEMS) else ("ਣ",)


def verb_forms(stem, letters):
    """
    A verb's regular forms from its stem, each with whether it is a telling one, which no noun has (a participle, the
    future, the infinitive in -ਾ): its infinitive in each spelling (ਪੜ੍ਹਨ and ਪੜ੍ਹਣ, ਪੜ੍ਹਨੀ, ਪੜ੍ਹਨਗੇ), present and past
    participles, subjunctive, future and imperative, as a stem in -ਉ (ਚਲਾਉਣਾ: ਚਲਾਉਂਦਾ, ਚਲਾਇਆ, ਚਲਾਵੇ), another vowel
    (ਪੀਣਾ: ਪੀਂਦਾ; ਪੀਤਾ is no rule's) or a consonant (ਭੇਜਣਾ: ਭੇਜਦਾ, ਭੇਜਿਆ, ਭੇਜੇਗਾ) makes them.
    """
    forms = {}

    def add(base, tails, telling):
        for tail in tails:
            forms.setdefault(base + tail, telling)

    for n in letters:
        add(stem + n, ("ਾ", "ਗੇ", "ਗੀਆਂ"), True)
        add(stem + n, ("", "ੀ", "ੇ", "ੀਆਂ", "ੋਂ"), False)
    participles = ("ਦਾ", "ਦੀ", "ਦੇ", "ਦੀਆਂ", "ਦਿਆਂ")
    if stem[-1] in VOWEL_SIGNS or stem[-1] in VOWELS:
        base = stem[:-1] if stem.endswith("ਉ") and len(stem) > 1 else stem
        add(stem + BINDI, participles, True)
        add(base, ("ਇਆ", "ਵੇਗਾ", "ਵੇਗੀ", "ਵਾਂਗਾ", "ਵਾਂਗੀ", "ਵਾਂਗੇ", "ਵੋਗੇ") + (("ਏਗਾ", "ਏਗੀ") if base != stem else ()), True)
        add(base, ("", "ਈ", "ਏ", "ਈਆਂ", "ਇਆਂ", "ਓ", "ਵਾਂ", "ਵੇ", "ਵੋ", "ਈਏ"), False)
    else:
        add(stem, participles + ("ਿਆ", "ੇਗਾ", "ੇਗੀ", "ਾਂਗਾ", "ਾਂਗੀ", "ਾਂਗੇ", "ੋਗੇ"), True)
        add(stem, ("", "ੀ", "ੇ", "ੀਆਂ", "ਿਆਂ", "ੋ", "ਾਂ", "ਿਓ", "ੀਏ"), False)
    return forms


def regular_forms(word, kinds, gender):
    """A word's regular forms by its kinds (nominal_forms, verb_forms)."""
    forms = nominal_forms(word, kinds, gender) if kinds & NOMINAL_KINDS else []
    if "verb" in kinds and verb_stem(word):
        forms += list(verb_forms(*verb_stem(word)))
    return [f for f in forms if f != word]


# Verbs' forms that no rule makes and the tables lack (ਖਾਧਾ, ਕੀਤਾ; ਲੱਗਾ, which is not ਲਗਾ, ਲਗਾਉਣਾ's stem), filed under the
# verb where the pack has no such word or form.
IRREGULAR = {
    "ਹੋਣਾ": "ਹਾਂ ਹੈਂ ਹੋ ਹੈ ਹਨ ਸੀ ਸਾਂ ਸੀਂ ਸਨ ਸੀਗਾ ਹੋਵੇ ਹੋਵੇਗਾ ਹੋਵੇਗੀ ਹੋਣਗੇ ਹੋਵਾਂਗੇ ਹੋਇਆ ਹੋਈ ਹੋਏ ਹੋਈਆਂ ਹੁੰਦਾ ਹੁੰਦੀ ਹੁੰਦੇ ਹੁੰਦੀਆਂ",
    "ਜਾਣਾ": "ਗਿਆ ਗਈ ਗਏ ਗਈਆਂ ਜਾਂਦਾ ਜਾਂਦੀ ਜਾਂਦੇ ਜਾਂਦੀਆਂ ਜਾਵਾਂ ਜਾਵੇ ਜਾਵੋ ਜਾਓ ਜਾਣਗੇ ਜਾਵੇਗਾ ਜਾਵੇਗੀ ਜਾਵਾਂਗਾ ਜਾਵਾਂਗੀ ਜਾਵਾਂਗੇ ਜਾਏਗਾ ਜਾਏਗੀ",
    "ਕਰਨਾ": "ਕੀਤਾ ਕੀਤੀ ਕੀਤੇ ਕੀਤੀਆਂ ਕਰੋ ਕਰਿਓ ਕਰੀਏ",
    "ਦੇਣਾ": "ਦਿੱਤਾ ਦਿੱਤੀ ਦਿੱਤੇ ਦਿੱਤੀਆਂ ਦਿੰਦਾ ਦਿੰਦੀ ਦਿੰਦੇ ਦਿੰਦੀਆਂ ਦਿਓ ਦੇਵੋ ਦੇਵਾਂ ਦੇਵੇ ਦੇਵੇਗਾ ਦੇਵੇਗੀ ਦੇਣਗੇ",
    "ਲੈਣਾ": "ਲਿਆ ਲਈ ਲਏ ਲਈਆਂ ਲੈਂਦਾ ਲੈਂਦੀ ਲੈਂਦੇ ਲੈਂਦੀਆਂ ਲਓ ਲਵੋ ਲਵਾਂ ਲਵੇ ਲਵੇਗਾ ਲਵੇਗੀ ਲੈਣਗੇ",
    "ਪੀਣਾ": "ਪੀਤਾ ਪੀਤੀ ਪੀਤੇ ਪੀਂਦਾ ਪੀਂਦੀ ਪੀਂਦੇ ਪੀਓ ਪੀਵੇ",
    "ਖਾਣਾ": "ਖਾਧਾ ਖਾਧੀ ਖਾਧੇ ਖਾਧੀਆਂ ਖਾਂਦਾ ਖਾਂਦੀ ਖਾਂਦੇ ਖਾਓ ਖਾਵੇ ਖਾਵਾਂ",
    "ਆਉਣਾ": "ਆਇਆ ਆਈ ਆਏ ਆਈਆਂ ਆਉਂਦਾ ਆਉਂਦੀ ਆਉਂਦੇ ਆਉਂਦੀਆਂ ਆਓ ਆਵੇ ਆਵਾਂ ਆਵੇਗਾ ਆਵੇਗੀ ਆਉਣਗੇ",
    "ਕਹਿਣਾ": "ਕਿਹਾ ਕਹੀ ਕਹੇ ਕਹਿੰਦਾ ਕਹਿੰਦੀ ਕਹਿੰਦੇ ਕਹਿੰਦੀਆਂ ਕਹੋ",
    "ਰਹਿਣਾ": "ਰਿਹਾ ਰਹੀ ਰਹੇ ਰਹੀਆਂ ਰਹਿੰਦਾ ਰਹਿੰਦੀ ਰਹਿੰਦੇ ਰਹਿੰਦੀਆਂ ਰਹੋ",
    "ਸੌਣਾ": "ਸੁੱਤਾ ਸੁੱਤੀ ਸੁੱਤੇ ਸੌਂਦਾ ਸੌਂਦੀ ਸੌਂਦੇ",
    "ਲੱਗਣਾ": "ਲੱਗਾ ਲੱਗੀ ਲੱਗੇ ਲੱਗੀਆਂ",
    "ਚੁੱਕਣਾ": "ਚੁੱਕਾ ਚੁੱਕੀ ਚੁੱਕੇ ਚੁੱਕੀਆਂ",
    "ਖੜ੍ਹਨਾ": "ਖੜ੍ਹਾ ਖੜ੍ਹੀ ਖੜ੍ਹੇ ਖੜ੍ਹੀਆਂ ਖੜਾ ਖੜੀ ਖੜੇ",
}


# Everyday words the pack lacks, or has only as a name, with their kinds: ਰੱਬ "God", ਬ੍ਰਹਿਮੰਡ "universe", ਸੁਆਹ "ash",
# languages, months and days; ਵਜੇ "o'clock" (the pack's ਵੱਜੇ, a form of ਵੱਜਣਾ, otherwise); ਕੇਸ "case", ਪਦ "verse, post",
# ਗੋਲੀ "bullet, pill" and ਕੱਪ "cup", which it has only spelled as other words (ਕੇਸ਼ "hair", ਪੱਦ "fart", ਗੋਲਾ "slave",
# ਕੱਪਣਾ "to cut"); ਆਗਿਆ "permission" and ਸਤਰ "line" (see OVERRIDES).
WORDS = {"ਰੱਬ": "noun", "ਬ੍ਰਹਿਮੰਡ": "noun", "ਸੁਆਹ": "noun", "ਅੰਗਰੇਜ਼ੀ": "noun", "ਸੰਸਕ੍ਰਿਤ": "noun", "ਜਨਵਰੀ": "noun",
         "ਦਸੰਬਰ": "noun", "ਐਤਵਾਰ": "noun", "ਵਜੇ": "noun", "ਕੇਸ": "noun", "ਪਦ": "noun", "ਗੋਲੀ": "noun", "ਕੱਪ": "noun",
         "ਸੰਨ": "noun", "ਜਮ੍ਹਾਂ": "adj", "ਆਗਿਆ": "noun", "ਸਤਰ": "noun"}
# Forms of the corpus that are no words for induce, among the first 3,000 it would find: names of people, places, parties
# and firms (as the pack's names are none), English words that come only in English names (ਆਫ, ਐਂਡ, ਨੈਸ਼ਨਲ), and
# abbreviations and ordinal endings written apart (ਸ੍ਰ, ਪ੍ਰੋ, ਕਿਮੀ, ਵੀਂ).
NOT_WORDS = set("""
ਨਾਨਕ ਲਾਹੌਰ ਬਾਦਲ ਖਾਨ ਭਾਜਪਾ ਕਾਂਗਰਸ ਬਠਿੰਡਾ ਮੋਦੀ ਯੂਰਪ ਏਸ਼ੀਆ ਸ਼ਰਮਾ ਰਣਜੀਤ ਹੁਸ਼ਿਆਰਪੁਰ ਫਰਾਂਸ ਨਿਊਯਾਰਕ ਆਸਟਰੇਲੀਆ
ਅਫਰੀਕਾ ਨਰਿੰਦਰ ਚੰਦਰ ਜਾਪਾਨ ਮਹਾਰਾਸ਼ਟਰ ਸੋਨ ਫਰੀਦਕੋਟ ਰਾਓ ਗੂਗਲ ਕਲਕੱਤਾ ਸਪੇਨ ਡੇਵਿਡ ਤਲਵਾੜਾ ਕੇਜਰੀਵਾਲ ਕੈਲੀਫੋਰਨੀਆ ਵਿਲੀਅਮ
ਜਾਰਜ ਸੁਰਿੰਦਰ ਅਕਬਰ ਜੰਮੂ ਕਬੀਰ ਟੈਗੋਰ ਫੇਸਬੁੱਕ ਰਾਹੁਲ ਸੇਨ ਫਿਲਮਫੇਅਰ ਫ਼ਰੀਦ ਟਾਈਮਜ਼ ਮੈਰੀ ਆਂਧਰਾ ਹੈਰੀ ਇਰਾਕ ਇਕਬਾਲ ਮਨਮੋਹਨ
ਅਰਜਨ ਗੁਰਦਾਸਪੁਰ ਜੋਸ਼ੀ ਕੋਲਕਾਤਾ ਯਾਰਕ ਜੌਨ ਦੱਤ ਗੁਪਤਾ ਸ਼੍ਰੀਲੰਕਾ ਅਬਦੁਲ ਜੈਕ ਮੀਰ ਕਿਸ਼ੋਰ ਜੱਸਾ ਮਾਲਵੇ ਗੁਰਸ਼ਰਨ ਅਰਜੁਨ ਨਾਭਾ
ਸੁਖਬੀਰ ਯਾਦਵ ਗੋਆ ਜੇਮਜ਼ ਮਾਈਕਲ ਚਾਰਲਸ ਅਮਰਜੀਤ ਮਦਰਾਸ ਹਰਮਨ ਪ੍ਰੀਤਮ ਸੁਖਦੇਵ ਵਿਜੇ ਸੱਯਦ ਲਖਨਊ ਮੋਗਾ ਕੇਰਲ ਅਜਮੇਰ ਹਿਮਾਚਲ
ਸ਼ੰਕਰ ਬੰਗਲੌਰ ਪ੍ਰਤਾਪ ਮੰਮਟ ਭਰਤ ਹੈਨਰੀ ਲੰਦਨ ਸਿਕੰਦਰ ਬਰਨਾਲਾ ਕਾਰਲ ਜਸਵੰਤ ਅਰਸਤੂ ਪੀਟਰ ਹਰਭਜਨ ਅਜੀਤ ਫਿਰੋਜ਼ਪੁਰ ਵਾਸ਼ਿੰਗਟਨ
ਮਲਿਕ ਰਾਬਰਟ ਤਾਮਿਲਨਾਡੂ ਗੁਰਬਖਸ਼ ਹੁਸੈਨ ਅਹਿਮਦ ਬੇਦੀ ਵਰਮਾ ਯੂਕੇ ਇੰਡੀਆ ਕਪੂਰਥਲਾ ਕਿਸ਼ਨ ਕੋਲੰਬੀਆ ਜੈਪੁਰ ਟਾਟਾ ਠਾਕੁਰ ਤਲਵੰਡੀ
ਪਟੇਲ ਬਲਦੇਵ ਮਹਿਤਾ ਮਹਿੰਦਰ ਮੁਕਤਸਰ ਰਾਧਾ ਲੈਨਿਨ ਵਿਸ਼ਨੂੰ ਸਮਿਥ ਸ਼ਿਕਾਗੋ ਸਿੰਗਾਪੁਰ ਸੰਨੀ ਹਸਨ ਹਿਮਾਲਾ ਲਾਲਾ
ਬ੍ਰਾਜ਼ੀਲ ਮਾਨਸਾ ਰਾਜੀਵ ਬ੍ਰਾਜ਼ੀਲ ਮਾਨਸਾ ਰਾਜੀਵ ਕਿੰਗਡਮ ਸਾਊਥ ਸੈਂਟਰਲ ਵਾਟਰ
ਆਫ ਆਫ਼ ਐਂਡ ਦ ਫਾਰ ਇੰਨ ਓਵਰ ਅੰਡਰ ਈਸਟ ਵੈਸਟ ਵ੍ਹਾਈਟ ਰੈੱਡ ਬਲੈਕ ਬਿੱਗ ਬੈਸਟ ਗੋਲਡਨ ਮੈਨ ਨੈਸ਼ਨਲ ਇੰਟਰਨੈਸ਼ਨਲ ਵਰਲਡ ਸਟੇਟ
ਏਅਰ ਸੇਂਟ ਯੂਨਾਈਟਿਡ ਰਾਇਲ ਐਕਸਪ੍ਰੈਸ ਕਿੰਗ ਹਾਈ ਨਿਊ ਆਰਟਸ ਸਪੋਰਟਸ ਓਪਨ ਡਬਲਯੂ ਲਵ ਵਨ ਹਮ
ਸ੍ਰ ਪ੍ਰੋ ਕਿਮੀ ਵੀਂ ਵੇਂ
""".split())
# A form no word of the pack explains is a word of its own when written bare INDUCED_BARE times, or INDUCED_LONE times when
# the corpus has it in no other form (most such are names and English); a verb when INDUCED_FORMS of its telling forms
# (verb_forms), an infinitive and a participle among them, are written INDUCED_VERB times in all, and it takes its other
# forms (its subjunctive, ਭੇਜੇ) only when they are at most INDUCED_LOOSE times those (not ਵਿਖੇ "at" of ਵਿਖਣਾ, nor ਚੋਣ
# "election" of ਚੋਣਾ), its stem (ਭੇਜ, written apart before ਦਿੱਤਾ, ਕੇ) INDUCED_STEM times. A word in -ਾ takes its feminine forms (ਪਿਛਲੀ of ਪਿਛਲਾ) only when they are between
# INDUCED_FEMININE times its others and 1/INDUCED_FEMININE of them (not ਦੇਵੀ of ਦੇਵਾ, nor ਹਿੱਸੀਆਂ of ਹਿੱਸਾ).
INDUCED_BARE = 20
INDUCED_LONE = 100
INDUCED_FORMS = 3
INDUCED_VERB = 30
INDUCED_LOOSE = 3
INDUCED_STEM = 10
INDUCED_FEMININE = 3
INFINITIVE_TAILS = ("ਣਾ", "ਨਾ", "ਣ", "ਨ", "ਣੀ", "ਨੀ", "ਣੇ", "ਨੇ")
PARTICIPLE_TAILS = ("ਦਾ", "ਦੀ", "ਦੇ", "ਦੀਆਂ", "ਿਆ", "ਇਆ")
# The endings a verb's form is told by, longest first: the stem before them is the verb's (ਭੇਜ of ਭੇਜਦੇ, ਚਲਾਉ of ਚਲਾਉਂਦਾ).
VERB_TAILS = sorted({"ਣਾ", "ਨਾ", "ਣ", "ਨ", "ਣੀ", "ਨੀ", "ਣੇ", "ਨੇ", "ਦਾ", "ਦੀ", "ਦੇ", "ਦੀਆਂ", "ਦਿਆਂ", "ਿਆ", "ੇਗਾ", "ੇਗੀ",
                     "ਣਗੇ", "ਨਗੇ"}, key=len, reverse=True)
# Forms induce keeps as words of their own though another word's paradigm makes them: postpositions in -ੇ (ਸਾਹਮਣੇ "in
# front of", not ਸਾਹਮਣਾ "encounter"; ਵਾਸਤੇ "for", not ਵਾਸਤਾ "connection").
INDUCED_OWN = {"ਸਾਹਮਣੇ", "ਵਾਸਤੇ", "ਸਿਟੀ", "ਵਿਧੀ"}


def induce(unexplained):
    """
    The words the corpus's forms [unexplained] (form: count) are of (see INDUCED_BARE): word -> (kind, its forms). The
    commonest by their forms' counts first, so a form goes to one of them only; spellings alike but for loose are one word,
    under the commonest.
    """
    alike = {}
    for form in unexplained:
        alike.setdefault(loose(form), []).append(form)

    def variants(forms):
        return {v for f in forms for v in alike.get(loose(f), ())}

    def mass(forms):
        return sum(unexplained[f] for f in forms)

    def verbal(forms):
        return len(forms) >= INDUCED_FORMS and mass(forms) >= INDUCED_VERB and any(
            f.endswith(PARTICIPLE_TAILS) for f in forms)

    own = variants(INDUCED_OWN)
    candidates = set()
    for group in alike.values():
        head = max(group, key=lambda f: (unexplained[f], f))
        # Not a Latin letter's name (ਬੀ, ਡੀ, ਐਸ), but a word of two consonants (ਦਰ "rate", ਦਲ "party").
        if unexplained[head] >= INDUCED_BARE and (len(head) > 2 or all(CONSONANT.fullmatch(c) for c in head)):
            candidates.add((head, "noun"))
    for form in unexplained:
        for tail in VERB_TAILS:
            stem = form[:-len(tail)]
            if not form.endswith(tail) or len(stem) < 2 or stem.endswith("੍"):
                continue
            # A vowel stem takes a bindi before the participle (ਚਲਾਉਂਦਾ, ਪੀਂਦਾ).
            if tail.startswith("ਦ") and stem.endswith(BINDI) and (stem[-2] in VOWEL_SIGNS or stem[-2] in VOWELS):
                stem = stem[:-1]
            letters = ("ਨ", "ਣ") if stem.endswith(N_STEMS) else ("ਣ",)
            candidates.add((max((stem + n + "ਾ" for n in letters), key=lambda v: unexplained.get(v, 0)), "verb"))
    paradigms = {}
    for word, kind in candidates:
        made = verb_forms(*verb_stem(word)) if kind == "verb" else dict.fromkeys(nominal_forms(word, {"noun", "adj"}, ""), False)
        forms = variants(list(made) + [word]) - (own - {word})
        telling = set()
        if kind == "verb":
            telling = variants(f for f, tells in made.items() if tells) & forms
            if not verbal(telling) or not any(f.endswith(INFINITIVE_TAILS) for f in forms):
                continue
            stems = variants([verb_stem(word)[0], verb_stem(word)[0][:-1]] if word.endswith("ਉਣਾ") else [verb_stem(word)[0]])
            forms = telling | {f for f in forms - telling
                               if unexplained[f] <= (INDUCED_STEM if f in stems else INDUCED_LOOSE) * mass(telling)}
        elif word.endswith("ਾ"):
            # An adjective's feminine (ਪਿਛਲੀ), not a noun in -ੀ made from one in -ਾ (ਗਾਇਕੀ "singing" of ਗਾਇਕਾ "singer"):
            # an adjective's oblique in -ੇ is common too.
            feminine = variants([word[:-1] + "ੀ", word[:-1] + "ੀਆਂ"]) & forms
            others = forms - feminine
            if not (mass(others) <= INDUCED_FEMININE * mass(feminine) <= INDUCED_FEMININE ** 2 * mass(others)
                    and INDUCED_FEMININE * mass(variants([word[:-1] + "ੇ"]) & forms) >= mass(variants([word]) & forms)):
                forms -= feminine
        paradigms[word, kind] = (forms, telling)
    claimed, chosen = set(), {}
    heap = [(-mass(forms), word, kind) for (word, kind), (forms, _) in paradigms.items()]
    heapq.heapify(heap)
    while heap:
        negative, word, kind = heapq.heappop(heap)
        forms, telling = paradigms[word, kind]
        forms, telling = forms - claimed, telling - claimed
        if mass(forms) < -negative:
            paradigms[word, kind] = (forms, telling)
            if forms:
                heapq.heappush(heap, (-mass(forms), word, kind))
            continue
        if kind == "noun":
            bare = variants([word]) & forms
            if word in claimed or mass(bare) < INDUCED_BARE or forms <= bare and mass(bare) < INDUCED_LONE:
                continue
        elif not verbal(telling):
            continue
        # The word as texts write it most.
        shown = max(variants([word]) & forms or {word}, key=lambda f: (unexplained.get(f, 0), f == word))
        chosen[shown] = (kind, forms | {shown})
        claimed |= forms | {word}
    return chosen


def relink(freq, pos, lemmas, is_word, count, overrides, excluded, dictionaries, common):
    """
    Files the forms the pack lacks (see the module's note) in [lemmas], and a word spelled as another (spellings) under it,
    and adds the words the corpus shows the pack lacks (induce) to [pos] and [common]; gives the overrides that sends such a
    word's spelling to the other.
    """
    moved = spellings(dictionaries, is_word, count)
    for form, of in lemmas.items():
        if any(l in moved for l in of):
            lemmas[form] = list(dict.fromkeys(moved.get(l, l) for l in of))
    for w, head in moved.items():
        lemmas[w] = [head]
    for word, kind in WORDS.items():
        pos[word].add(kind)
        common[word] = word

    def free(form):
        return form not in pos and not lemmas.get(form) and form not in overrides and form not in excluded

    genders = pack_genders(dictionaries)
    made = {}
    for word in [w for w in pos if is_word(w) and w not in moved]:
        for form in regular_forms(word, pos[word], genders.get(word, "")):
            if free(form):
                made.setdefault(form, []).append(word)
    for verb, forms in IRREGULAR.items():
        for form in forms.split():
            if free(form):
                made[form] = [verb]
    for form, words in made.items():
        lemmas[form] = words
    known = {}
    for w in set(pos) | set(lemmas):
        if is_word(w) or lemmas.get(w):
            known.setdefault(loose(w), []).append(w)
    for form in list(freq):
        if not free(form):
            continue
        joined = next((OBLIQUE_PRONOUNS[form[:-len(p)]] for p in JOINED_POSTPOSITIONS
                       if form.endswith(p) and form[:-len(p)] in OBLIQUE_PRONOUNS), None)
        if joined and is_word(joined):
            lemmas[form] = [joined]
            continue
        spelled = [w for w in known.get(loose(form), ()) if w != form]
        # Or as it is but for a last bindi the text forgot or added (ਨਹੀ for ਨਹੀਂ, ਵਿੱਚੋ for ਵਿੱਚੋਂ), the commoner spelling.
        if not spelled:
            other = form[:-1] if form[-1] in (BINDI, TIPPI) else form + BINDI
            spelled = [w for w in known.get(loose(other), ()) if count(w) > count(form)]
        # Texts leave out nukta and addak, seldom add them: a form with both more than a spelling is another word (ਸ਼ੱਕੀ
        # "suspicious", not ਸਕੀ of ਸਕਣਾ).
        spelled = [w for w in spelled if marks(form) - marks(w) < 2]
        if spelled:
            like = max(spelled, key=lambda w: (count(w), w))
            lemmas[form] = list(dict.fromkeys(moved.get(w, w) for w in ([like] if is_word(like) else lemmas[like])))
    unit = min(freq.values())
    # A name left out leaves out its forms too (ਬਠਿੰਡੇ of ਬਠਿੰਡਾ), however spelled (ਫ਼ਰਾਂਸ).
    unwanted = {loose(f) for word in NOT_WORDS for f in [word] + nominal_forms(word, {"noun"}, "")}
    unexplained = {f: round(n / unit) for f, n in freq.items() if free(f) and len(f) > 1 and loose(f) not in unwanted}
    for word, (kind, forms) in induce(unexplained).items():
        pos[word].add(kind)
        common[word] = word
        for form in forms - {word}:
            lemmas[form] = [word]
    return {w: [head] for w, head in moved.items() if w not in overrides}


# How the sentences use a word (read_usage), once it is counted: a page (an article, a web page) counts it PAGE_MOST times at
# most, so that a word one article or blog repeats (ਰਾਮਾਨੁਜਨ, ਸਪਿੱਨੌਰ, ਜਨਮਸਾਖੀ) is not a common one; and its uses as a name's
# piece count for nothing: after a title (ਡਾ ਰਵਿੰਦਰ, ਸ੍ਰੀ ਲੰਕਾ), before a Sikh or Muslim name's second part or a surname
# (ਕੁਲਦੀਪ ਸਿੰਘ, ਸਲਮਾਨ ਖ਼ਾਨ, ਸੰਜੇ ਦੱਤ), or beside a word no word of the list explains that the sentences have fewer than
# RARE_SEEN times (the news's and Wikipedia's other names and English: ਰਿਚਰਡ ਨਿਕਸਨ, ਮਾਰਟਿਨ ਲੂਥਰ, ਹੋਮ ਗਾਰਡ).
PAGE_MOST = 2
RARE_SEEN = 40
TITLES = set("""
ਡਾ ਸ ਸ੍ਰ ਸ੍ਰੀ ਸ਼੍ਰੀ ਸ੍ਰੀਮਤੀ ਸ਼੍ਰੀਮਤੀ ਸਰ ਸੇਂਟ ਕਿੰਗ ਲਾਰਡ ਪੰਡਤ ਪੰਡਿਤ ਮਿਸਟਰ ਮਿਸ ਮੌਲਾਨਾ ਬਾਬਾ ਭਾਈ ਸੰਤ ਪ੍ਰੋ ਪ੍ਰੋਫੈਸਰ
ਪ੍ਰੋਫ਼ੈਸਰ ਮਹਾਰਾਜਾ ਰਾਜਾ ਰਾਣੀ ਬੀਬੀ ਸ਼ੇਖ ਮੀਆਂ ਸਰਦਾਰ ਗਿਆਨੀ ਜਥੇਦਾਰ ਕਾਮਰੇਡ ਹਜ਼ਰਤ ਬਾਬੂ ਕੈਪਟਨ ਕਰਨਲ ਮੇਜਰ ਸਵਾਮੀ ਮੁਹੰਮਦ
""".split())
NAME_PARTS = set("""
ਸਿੰਘ ਕੌਰ ਖ਼ਾਨ ਖਾਨ ਅਲੀ ਮੁਹੰਮਦ ਕੁਮਾਰ ਪ੍ਰਸਾਦ ਨਾਥ ਰਾਓ ਸ਼ਰਮਾ ਗੁਪਤਾ ਵਰਮਾ ਗਾਂਧੀ ਦੱਤ ਬਾਜਵਾ ਸੰਧੂ ਗਿੱਲ ਢਿੱਲੋਂ ਸਿੱਧੂ ਗਰੇਵਾਲ
ਬਰਾੜ ਚੀਮਾ ਬੇਦੀ ਕਪੂਰ ਜੋਸ਼ੀ ਯਾਦਵ ਪਟੇਲ ਮਹਿਤਾ ਮਲਿਕ ਅਹਿਮਦ ਹੁਸੈਨ
""".split())
# A noun the sentences use as a name's piece (above) NAMED_SHARE of the times they have it is a name, and left out.
NAMED_SHARE = 0.45
# And left out by hand, as the shares miss them: places, people and titles; the English of names, titles and firms, and
# letters' names; pieces (ਵਾਂ, the ordinal ending written apart; ਖ਼ਾਨਾ, ਨਵ, ਬਹੁ of compounds), Hindi (ਮੇਂ, ਜਬ, ਜਹਾ).
NOT_LISTED = set("""
ਬੰਬੇ ਸੰਗਰੂਰ ਉੜੀਸਾ ਆਗਰਾ ਆਕਸਫੋਰਡ ਬਟਾਲਾ ਵਿਕਟੋਰੀਆ ਬਰਲਿਨ ਥਾਈਲੈਂਡ ਅਹਿਮਦਾਬਾਦ ਪਟਨਾ ਮਾਝਾ ਸਵੀਡਨ ਇਜ਼ਰਾਈਲ ਇੰਡੋਨੇਸ਼ੀਆ
ਸਕਾਟਲੈਂਡ ਨਕੋਦਰ ਉਤਰਾਖੰਡ ਮੈਸੂਰ ਸ਼ਿਮਲਾ ਅੰਬਾਲਾ ਵੇਲਜ਼ ਟੋਰਾਂਟੋ ਪੂਨਾ ਨੰਗਲ ਫਗਵਾੜਾ ਸਿਰਸਾ ਦਸੂਹਾ ਪੋਲੈਂਡ ਮੱਕਾ ਅਨੰਦਪੁਰ ਹੰਗਰੀ
ਰਾਮਪੁਰਾ ਕਿਊਬਾ ਸਾਊਦੀ ਜਾਵਾ ਬੰਗਾ ਕਾਂਗੜਾ ਚਿਲੀ ਕੋਟਕਪੂਰਾ ਇਸਲਾਮਾਬਾਦ ਗਜ਼ਨੀ ਅਜਨਾਲਾ ਅਮੀਰਾਤ ਜੰਡਿਆਲਾ ਮਲੇਰਕੋਟਲਾ ਮਾਲੇਰਕੋਟਲਾ
ਕੰਧਾਰ ਨਨਕਾਣਾ ਚੰਬਾ ਟੈਕਸਸ ਭਾਖੜਾ ਟਾਂਡਾ ਕੱਛ ਸਮਰਾਲਾ ਗਿੱਦੜਬਾਹਾ ਮੋਰਿੰਡਾ ਪ੍ਰਯਾਗ ਬਸਰਾ ਮਜੀਠਾ ਖੁਰਦ ਫ਼ਲਸਤੀਨ ਜਮਨਾ
ਵਿਆਸ ਏਂਜਲਸ ਅਰਵਿੰਦ ਮਸੀਹ ਮਜੀਠੀਆ ਭੁੱਲਰ ਲਲਿਤ ਪ੍ਰਿੰਸ ਜਹਾਂਗੀਰ ਪ੍ਰਸ਼ਾਂਤ ਰਾਂਝਾ ਚੌਹਾਨ ਪੁਰੀ ਚਿਤਰਾ ਕ੍ਰਿਸ਼ਨਾ ਸਰਸਵਤੀ ਔਲਖ
ਖੇੜਾ ਡਿਜ਼ਨੀ ਅੰਬੇਦਕਰ ਅੰਬੇਡਕਰ ਮਿਸ਼ਰਾ ਮੀਰਾ ਰਾਮਦਾਸ ਨਸਰ ਪਾਰਵਤੀ ਬੋਸ ਬਾਬਰ ਧਰੁਵ ਸਿਧਾਰਥ ਬੱਬਰ ਮਦਨ ਗੌਰ ਅਗਰਵਾਲ ਭੀਮ
ਰਵਿਦਾਸ ਖਹਿਰਾ ਫਰੈਂਕ ਕਮਲਾ ਅਮਿਤ ਗੌਤਮ ਅਰੋੜਾ ਰਜ਼ਾ ਰਹਿਮਾਨ ਨਾਰਾਇਣ ਜੈਕਸਨ ਸੁਭਾਸ਼ ਵਿਨੋਦ ਅਰੁਣ ਹੈਦਰ ਹਿਟਲਰ ਨੰਦਾ ਨਿਊਟਨ
ਲੋਧੀ ਵਿਕਰਮ ਸਲੀਮ ਆਈਨਸਟਾਈਨ ਗੌਰੀ ਗੁੱਗਾ ਬਲਵੰਤ ਰਾਜੂ ਅਫ਼ਜ਼ਲ ਢੀਂਡਸਾ ਗੋਪੀ ਆਮਿਰ ਉਮਾ ਦੁੱਲਾ ਸੱਸੀ ਐਮੀ ਚਿਸ਼ਤੀ ਪਲੈਟੋ ਟਿਵਾਣਾ
ਸਰਾਭਾ ਬਜਾਜ ਰਸ਼ੀਦ ਚੰਦਰਾ ਰਮਨ ਦਿਓਲ ਮਹਿਰਾ ਮਹਾਜਨ ਅਬਦਾਲੀ ਗੁਲਸ਼ਨ ਕਾਲੀਦਾਸ ਨਿਰਮਲਾ ਦੁਰਾਨੀ ਪਰਮਾਰ ਰਹੀਮ ਨੀਨਾ ਈਸ਼ਾ ਘੁਮਾਣ
ਕੰਗ ਵਾਮਨ ਸਾਈ ਸ੍ਰੀ
ਯੂਐਸ ਪੀਐਚ ਪੀਐਚਡੀ ਫੇਮ ਈਅਰ ਸਾਇੰਸਜ਼ ਪੀਪਲਜ਼ ਐਪਲ ਹੈਲਥ ਸਿੰਗਲਜ਼ ਸਿਲਵਰ ਗ੍ਰੀਨ ਮੈਡੀਸਨ ਸਮਰ ਪੀਸ ਐਕਸ ਆਊਟ ਮੇਨ ਡਬਲਿਊ ਬੈਕ
ਵੂਮੈਨ ਬਲੱਡ ਰੀਅਲ ਮੈਡਮ ਵਰਕ ਟੈਕ ਹੋਲ ਸਾਈਡ ਵਰਕਸ ਕੁਈਨ ਪੇ ਬੀਟ ਲੋ ਸਮ ਫੈਮਲੀ ਕੂਲ ਲਾਕ ਟਰਮ ਪਲੇਨ ਟਾਪ ਲਿਟ ਸੀਡੀ ਡੀਵੀਡੀ
ਪ੍ਰੋਬੇਬਿਲਿਟੀ
ਵਾਂ ਵਾ ਖ਼ਾਨਾ ਮੇਂ ਨਵ ਬਹੁ ਸਵ ਜਹਾ ਜਬ
ਹਮੀਦ ਸਾਹਿਰ ਦੀਪਾ ਨੈਨਾ ਅਮ੍ਰਿਤਾ ਰਿਤੂ ਦੇਵਾ ਨਸੀਰ ਡਾਇਨਾ ਲੱਧਾ ਰਾਂਝਣ ਮੁੰਨਾ ਅਸਦ ਸਨਾ ਬੁੱਲ੍ਹਾ ਯੁਵਰਾਜ ਸਿਨ੍ਹਾ ਨਈਅਰ ਕਲੇਰ ਬਾਠ ਵੜੈਚ
ਪੰਨੂ ਪੂਨੀ ਜ਼ੈਦੀ ਬੁੱਟਰ ਕਲਸੀ ਲਹਿਰੀ ਭੰਗੂ ਨਿਆਜ਼ੀ ਕੈਂਥ ਖਰਲ ਭੰਡਾਰੀ ਤੁਗ਼ਲਕ ਕੁਤਬ ਮੌਲਾ ਸਰਸਾ ਦਾਖਾ ਤਖਤੂਪੁਰਾ ਤਪਾ ਪੁਸ਼ਕਰ ਕੁੱਸਾ
ਕਰਬਲਾ ਗੋਬਿੰਦਪੁਰਾ ਸਿਓਲ ਸਰਗੋਧਾ ਦੋਆਬ ਸਰਗੁਜਾ ਪੁਆਧੀ ਮਝੈਲ ਕੰਧਾਰੀ ਜੈਨੀ ਨਾਮਧਾਰੀ ਕਾਦਰੀ ਸ਼ੈਵ ਨਿਰੰਕਾਰੀ ਨਾਨਕਪੰਥੀ ਬਹੁਜਨ
ਵਰਡ ਹਾਰਡੀ ਕੋਕਾ ਆਰਕ ਸਪਿੱਨੌਰ ਔਬਜ਼ਰਵੇਬਲ ਹੈਮਿਲਟੋਨੀਅਨ ਹੋਮੋਮੌਰਫਿਜ਼ਮ ਪੇਅਰਟੀ ਕੁਆਟ੍ਰਨੀਔਨ ਪਿਕਾਚੂ ਮੈਕਬੁੱਕ ਡਿਊਡ ਫ਼ੋੜ ਨੀਗਰੋ
ਪਰਿਣਾ ਦਿਆ ਮੁੱਖਾ ਤੂਰ ਏਸੀ ਕੁਸ਼ ਮਲੂਕਾ ਖਲੀ ਹੋਤਾ ਪਣ ਮ
""".split())
LETTERS = re.compile("[\u0a01-\u0a65\u0a70-\u0a75]+")


def _sentences(corpora):
    """Each sentence of the Leipzig archives [corpora] as (its page, its words)."""
    for path in corpora:
        if not path:
            continue
        name = os.path.basename(path)
        with tarfile.open(path) as tar:
            members = {m.name.rsplit("-", 1)[-1]: m for m in tar.getmembers() if m.isfile()}
            page_of = {}
            for line in io.TextIOWrapper(tar.extractfile(members["inv_so.txt"]), encoding="utf-8"):
                source, sentence = line.rstrip("\n").split("\t")[:2]
                page_of[sentence] = source
            for line in io.TextIOWrapper(tar.extractfile(members["sentences.txt"]), encoding="utf-8"):
                number, _, text = line.rstrip("\n").partition("\t")
                yield name + "/" + page_of.get(number, ""), LETTERS.findall(unicodedata.normalize("NFC", text))


def read_usage(sentences, known):
    """
    How often the [sentences] (_sentences, by page) have each word (seen), counting each page PAGE_MOST times at most
    (spread), and how often as a name's piece or as a piece of a word a space split (lost; see PAGE_MOST).
    """
    seen = Counter()
    for _, words in sentences:
        seen.update(words)

    def rare(word):
        return word and word not in known and seen[word] < RARE_SEEN

    spread, lost, pairs = Counter(), Counter(), Counter()
    page, on_page = None, Counter()
    for here, words in sentences + [(None, [])]:
        if here != page:
            spread.update({w: min(n, PAGE_MOST) for w, n in on_page.items()})
            page, on_page = here, Counter()
        on_page.update(words)
        last = len(words) - 1
        for i, word in enumerate(words):
            before = words[i - 1] if i else ""
            after = words[i + 1] if i < last else ""
            if before in TITLES or after in NAME_PARTS or rare(before) or rare(after):
                lost[word] += 1
            if after and word + after in known:
                pairs[word, after] += 1
    # Two pieces of a word the sentences write whole at least as often as apart (ਬਹੁ ਗਿਣਤੀ, ਨਵ ਉਦਾਰਵਾਦੀ, ਡਾਕ ਖ਼ਾਨਾ).
    for (a, b), n in sorted(pairs.items()):
        if seen[a + b] >= n:
            lost[a] += n
            lost[b] += n
    return seen, spread, {w: min(n, seen[w]) for w, n in lost.items()}


# A word of the pack glossed as another's form or spelling ("(variant of ਉਹਨਾਂ) them", "(plural of ਕਿਰਿਆ) actions",
# "(feminine of ਹੇਠਲਾ) lower", "(oblique of ਕੋਨਾ)", "(colloquial for ਜਿਸ ਦਾ) whose") is that word's; of a word the list
# lacks, it is that word (ਕੋਨਾ for ਕੋਨੇ), unless a name's (ਲੁਧਿਆਣੇ) or one left out (ਸਿੰਘਾਂ).
FORM_GLOSS = re.compile(r"\((?:[a-z ,]+?) (?:of|for) ([\u0a00-\u0a7f]+)")
# Words that are others' spellings, which no rule finds: a dialect's (ਓਸ for ਉਸ, ਚਾਵਲ for ਚੌਲ, ਆਵਦਾ for ਆਪਣਾ) or
# Hindi's (ਇਤਨਾ for ਇੰਨਾ, ਕਿਸੀ for ਕਿਸੇ).
VARIANTS = {"ਜ਼ਬਾਨ": "ਜ਼ੁਬਾਨ", "ਓਸ": "ਉਹ", "ਚਾਵਲ": "ਚੌਲ", "ਇਤਨਾ": "ਇੰਨਾ", "ਜਿਨਾ": "ਜੋ", "ਕਿਸੀ": "ਕੋਈ", "ਜੀਹਦਾ": "ਜੋ", "ਓਹਦਾ": "ਉਹ",
            "ਆਵਦਾ": "ਆਪ", "ਨਈਂ": "ਨਹੀਂ", "ਥੋਡ਼ਾ": "ਥੋੜ੍ਹਾ", "ਤਿਓਹਾਰ": "ਤਿਉਹਾਰ", "ਪ੍ਰਤੀਨਿਧੀ": "ਪ੍ਰਤੀਨਿਧ",
            "ਪ੍ਰਤਿਨਿੱਧੀ": "ਪ੍ਰਤੀਨਿਧ", "ਆਖਿਰ": "ਆਖਰ",
            # Spellings past rank 5500 no rule finds: ਬ੍ਰਾਹਮਣ's folk ones, ਕਿੰਨਾ's Hindi one, ਪੂਰਾ's slip, ਹ after the consonant.
            "ਬਾਹਮਣ": "ਬ੍ਰਾਹਮਣ", "ਬਾਮ੍ਹਣ": "ਬ੍ਰਾਹਮਣ", "ਪਠਾਨ": "ਪਠਾਣ", "ਦੂਹਰਾ": "ਦੋਹਰਾ", "ਕਿਤਨਾ": "ਕਿੰਨਾ",
            "ਸਾਮਹਣੇ": "ਸਾਹਮਣੇ", "ਸਾਮਹਣਾ": "ਸਾਹਮਣਾ", "ਦਿਓਰ": "ਦਿਉਰ", "ਪ੍ਰੋਟਾਨ": "ਪ੍ਰੋਟੋਨ", "ਬਾਦਾਮ": "ਬਦਾਮ", "ਨਾਤ": "ਨਾਅਤ",
            "ਜਾੜ੍ਹ": "ਦਾੜ੍ਹ", "ਸ੍ਵਰਗ": "ਸਵਰਗ", "ਅਠਾਰਹ": "ਅਠਾਰਾਂ", "ਸੋਲ਼ਹ": "ਸੋਲ਼ਾਂ", "ਤ੍ਰਿਕਾਲ਼": "ਤਰਕਾਲ਼ਾਂ", "ਪੁਰਾ": "ਪੂਰਾ",
            "ਪਖੰਡ": "ਪਾਖੰਡ", "ਸੁਰਗ": "ਸਵਰਗ", "ਲਕਸ਼ਣ": "ਲੱਛਣ", "ਤਿਹਾਰ": "ਤਿਉਹਾਰ",
            "ਕੁਆਟਰ": "ਕੁਆਰਟਰ", "ਮਜਲਸ": "ਮਜਲਿਸ"}
# A plural or oblique the pack has as a word of its own (ਮੁੱਲਾਂ "mullahs", ਗੋਡੇ "knees") is its singular's when that is
# FORM_BASE times as common or glossed alike; an adjective's feminine (ਹਲਕੀ, ਉੱਘੀ) is its adjective's.
FORM_BASE = 2


def variant_key(word, verb):
    """[loose], and for a verb as texts write it too: -ਣਾ as -ਨਾ (ਬਦਲਣਾ, ਬਦਲਨਾ), ਉ before -ਣਾ left out (ਚਲਾਉਣਾ, ਚਲਾਣਾ),
    ਿ, ੀ and ਉ, ਊ alike (ਜਿਊਣਾ, ਜੀਉਣਾ); and ੁਆ as ਵਾ (ਸੁਆਦ, ਸਵਾਦ)."""
    key = loose(word).replace("ੁਆ", "ਵਾ")
    if verb:
        key = re.sub("ਉ?[ਣਨ]ਾ$", "ਨਾ", key.replace("ੀ", "ਿ").replace("ਊ", "ਉ"))
    return key


def glossed_key(word):
    """[variant_key], with ਿ, ੀ, ੁ, ੂ but a last one left out and ਰ subjoined or not (ਬੀਮਾਰ, ਬਿਮਾਰ; ਹਿਮਾਇਤ, ਹਮਾਇਤ;
    ਕਿਰਿਆ, ਕ੍ਰਿਆ; ਸਰੋਤ, ਸ੍ਰੋਤ): for two words of the pack glossed alike (_alike)."""
    key = variant_key(word, False).replace("ਿਰ", "ਰ").replace("੍ਰ", "ਰ").replace("ਈ", "ਇ").replace("ਊ", "ਉ")
    return re.sub("[ਿੀੁੂ](?=.)", "", key.replace("ੀ", "ਿ").replace("ੂ", "ੁ"))


def _alike(first, a, b):
    """Whether two words of the pack are glossed alike: their first glosses share a word ([first]), or all their glosses
    half the smaller's (ਹਿਮਾਇਤ, ਹਮਾਇਤ "support")."""
    return bool(first) or len(a & b) >= max(1, -(-min(len(a), len(b)) // 2))


# Words of the pack spelled alike but for glossed_key that are other words, though their glosses meet: ਜੁੱਟ "group, team"
# (ਜੱਟ "Jatt (ethnic group)"), ਤਸੱਵੁਰ "imagination, mental image" (ਤਸਵੀਰ "picture, image"), ਪਰਵਾਹ "care" (ਪ੍ਰਵਾਹ "flow").
APART = {"ਜੁੱਟ", "ਤਸੱਵੁਰ", "ਪਰਵਾਹ"}


def _pack(dictionaries):
    """Each word of the pa-en pack's first glosses, and its kinds."""
    firsts, kinds = {}, {}
    with sqlite3.connect(os.path.join(dictionaries, "pa-en.sqlite")) as db:
        for word, kind, senses in db.execute("SELECT word_lc, pos, senses FROM entries ORDER BY id"):
            firsts.setdefault(word, []).extend(g for s in json.loads(senses)[:1] for g in s.get("glosses", [])[:1])
            kinds.setdefault(word, set()).add(kind)
    return firsts, kinds


def _merge(word, into, scores, forms):
    for form, credit in sorted(forms.pop(word, {}).items()):
        forms[into][form] = forms[into].get(form, 0) + credit
    scores[into] = sum(forms[into].values())
    del scores[word]


def _refile(scores, forms, pos, lemmas, dictionaries):
    """
    Files the words of [scores] that are others' under them, in place: by their glosses (FORM_GLOSS) or by hand (VARIANTS);
    then a spelling under the commonest (variant_key, glossed_key); then a plural, oblique, feminine (FORM_BASE) or joined
    conjunctive participle under its word.
    """
    firsts, kinds = _pack(dictionaries)
    glossed, _ = gloss_words(dictionaries)
    left_out = EXCLUDE | NOT_WORDS
    merged = {}

    def listed(word, depth=0):
        while word in merged:
            word = merged[word]
        if word in scores:
            return word
        for lemma in OVERRIDES.get(word, []) + lemmas.get(word, []) if depth < 3 else []:
            if lemma != word and listed(lemma, depth + 1):
                return listed(lemma, depth + 1)
        return None

    def apply(moves):
        for word in sorted(moves):
            into = listed(moves[word])
            if into and into != word and word in scores:
                _merge(word, into, scores, forms)
                merged[word] = into

    def first_words(word):
        return set(GLOSS_WORD.findall(" ".join(firsts.get(word, ())).lower())) - GLOSS_STOP

    def gloss_of(word):
        return next((m.group(1) for m in map(FORM_GLOSS.search, firsts.get(word, ())) if m), None)

    for word in sorted(scores):
        of = gloss_of(word)
        if not of or of == word or listed(of):
            continue
        if lemmas.get(of) or of in OVERRIDES or kinds.get(of) == {"name"} or of in left_out:
            del scores[word]
        else:
            pos[of] = set(pos.get(word, ()))
            forms[of] = forms.pop(word)
            scores[of] = scores.pop(word)
            merged[word] = of
    apply({w: VARIANTS.get(w) or gloss_of(w) for w in scores if VARIANTS.get(w) or gloss_of(w)})

    moves = {}
    for key, kinds_of in ((lambda w: (variant_key(w, "verb" in pos.get(w, ())), "verb" in pos.get(w, ())), None),
                          (glossed_key, "glossed")):
        groups = {}
        for word in sorted(scores):
            if word in WORDS or kinds_of and (word not in glossed or "verb" in pos.get(word, ()) or word in APART):
                continue
            groups.setdefault(key(word), []).append(word)
        for words in groups.values():
            words.sort(key=lambda w: (-scores[w], w))
            for i, word in enumerate(words[1:], 1):
                # Two words of the pack are one only when their glosses share a word (ਸਤਰ "line" and ਸੱਤਰ "seventy" are
                # two); the second key, only then.
                head = next((h for h in words[:i] if h not in moves and pos.get(h, set()) & pos.get(word, set()) and (
                    (_alike(first_words(word) & first_words(h), glossed[word], glossed[h]) if kinds_of else
                     glossed[word] & glossed[h]) if word in glossed and h in glossed else not kinds_of)), None)
                if head and word not in moves:
                    moves[word] = head
    apply(moves)

    def alike(word, base):
        """Whether two words of the pack are glossed alike (ਗੋਡੇ "knees", ਗੋਡਾ "knee")."""
        return bool({g[:4] for g in glossed.get(word, ())} & {g[:4] for g in glossed.get(base, ())})

    spelled = {}
    for word in sorted(scores, key=lambda w: (-scores[w], w)):
        spelled.setdefault(loose(word), word)
    moves = {}
    for word in sorted(scores):
        kind = pos.get(word, set())
        bases = []
        # A verb's conjunctive participle written as one word (ਬਣਕੇ, ਛੱਡਕੇ, ਆਕੇ for ਬਣ ਕੇ, ਛੱਡ ਕੇ, ਆ ਕੇ).
        if word.endswith("ਕੇ") and len(word) > 2:
            verbs = [listed(v) for v in (word[:-2] + "ਣਾ", word[:-2] + "ਨਾ", word[:-2] + "ਉਣਾ")]
            verbs = [v for v in verbs if v and "verb" in pos.get(v, ())]
            if verbs:
                moves[word] = verbs[0]
                continue
        if kind and kind <= {"adj"} and word.endswith(("ੀ", "ੀਆਂ")):
            bases = [(word[:-1] if word.endswith("ੀ") else word[:-4]) + "ਾ"]
        elif kind and kind <= {"noun"}:
            # -ਵਾਂ and -ਆਂ after a vowel (ਕਿਰਿਆਵਾਂ, ਕੁੜੀਆਂ), -ਾਂ after a consonant (ਮੁੱਲਾਂ), -ੇ for -ਾ (ਗੋਡੇ).
            if word.endswith("ਵਾਂ") and word[-4:-3] in VOWEL_SIGNS + VOWELS:
                bases.append(word[:-3])
            if word.endswith("ਆਂ") and word[-3:-2] in VOWEL_SIGNS + VOWELS or word.endswith("ਾਂ") and CONSONANT.fullmatch(
                    word[-3:-2]):
                bases.append(word[:-2])
            if word.endswith("ੇ"):
                bases.append(word[:-1] + "ਾ")
        for base in bases:
            # An adjective's own (not ਪੈਨਾ "sharp" as the pack files it, under ਪੈਨ "pen").
            base = (listed(base) if base in scores or base in merged else None) if "adj" in kind else (
                listed(base) or spelled.get(loose(base)))
            if base and len(base) > 1 and base != word and pos.get(base, set()) & kind and (
                    "adj" in kind or scores[base] >= FORM_BASE * scores[word] or alike(word, base)):
                moves[word] = base
                break
    apply(moves)


def _unpieced(scores, forms, pos):
    """
    A verb's forms that tell no verb (its stem, subjunctive, -ੀ, -ੇ: ਚੌਂਕ, ਚੌਂਕੀ of ਚੌਂਕਣਾ, ਜਰੀਏ of ਜਰਨਾ, ਸੀਤਾ of ਸਿਊਣਾ)
    count for it only when at most INDUCED_LOOSE times its telling forms (verb_forms, IRREGULAR), its stem INDUCED_STEM
    times, as induce has it: else they are another word's or a name.
    """
    for verb in sorted(scores):
        if "verb" not in pos.get(verb, ()) or not verb_stem(verb):
            continue
        stem, letters = verb_stem(verb)
        made = verb_forms(stem, letters)
        tells = {loose(f) for f, telling in made.items() if telling} | {loose(f) for f in IRREGULAR.get(verb, "").split()}
        stems = {loose(stem), loose(stem[:-1])} if verb.endswith("ਉਣਾ") else {loose(stem)}
        counted = forms[verb]
        telling = sum(c for f, c in counted.items() if loose(f) in tells)
        for form in sorted(counted):
            if loose(form) not in tells and counted[form] > (INDUCED_STEM if loose(form) in stems else INDUCED_LOOSE) * telling:
                del counted[form]
        scores[verb] = sum(counted.values())


# How Punjabi writes English sounds, as frequency_marathi.ipa_sounds has them (t, d as ਟ, ਡ; θ, ð as ਥ, ਦ; æ as ੈ); ਣ and ੜ
# write none.
ENGLISH_CONSONANTS = {
    "ਕ": "k", "ਖ": "kh", "ਗ": "g", "ਘ": "gh", "ਙ": "n", "ਚ": "c", "ਛ": "ch", "ਜ": "j", "ਝ": "jh", "ਞ": "n", "ਟ": "T",
    "ਠ": "Th", "ਡ": "D", "ਢ": "Dh", "ਣ": "N", "ਤ": "t", "ਥ": "θ", "ਦ": "ð", "ਧ": "dh", "ਨ": "n", "ਪ": "p", "ਫ": "f", "ਬ": "b",
    "ਭ": "bh", "ਮ": "m", "ਯ": "y", "ਰ": "r", "ਲ": "l", "ਵ": "v", "ੜ": "R", "ਸ": "s", "ਹ": "h"}
ENGLISH_NUKTA_CONSONANTS = {"ਸ": "s", "ਖ": "k", "ਗ": "g", "ਜ": "z", "ਫ": "f", "ਲ": "l"}
ENGLISH_VOWELS = {"ਾ": ("a",), "ਿ": ("i",), "ੀ": ("i",), "ੁ": ("u",), "ੂ": ("u",), "ੇ": ("e",), "ੈ": ("a", "e", "ay"),
                  "ੋ": ("o",), "ੌ": ("o", "au"), "ਅ": ("a",), "ਆ": ("a",), "ਇ": ("i",), "ਈ": ("i",), "ਉ": ("u",),
                  "ਊ": ("u",), "ਏ": ("e",), "ਐ": ("a", "e", "ay"), "ਓ": ("o",), "ਔ": ("o", "au"), BINDI: ("n",),
                  TIPPI: ("n",)}


def english_sounds(word):
    """How [word] sounds, as frequency_marathi.ipa_sounds has English: each inherent a between consonants also left out
    (ਸਟਰਿੰਗ as sTring), at most four of them."""
    parts, units, i = [], [], 0
    word = unicodedata.normalize("NFD", word).replace(ADDAK, "")
    while i < len(word):
        ch = word[i]
        if ch in ENGLISH_CONSONANTS:
            nukta = word[i + 1:i + 2] == NUKTA
            units.append(("c", ENGLISH_NUKTA_CONSONANTS.get(ch, ENGLISH_CONSONANTS[ch]) if nukta else ENGLISH_CONSONANTS[ch]))
            i += nukta
            if word[i + 1:i + 2] == "੍":
                units.append(("virama", ""))
                i += 1
        elif ch in ENGLISH_VOWELS:
            units.append(("v", ENGLISH_VOWELS[ch]))
        i += 1
    dropped = 0
    for j, (kind, sound) in enumerate(units):
        if kind == "c":
            parts.append((sound,))
            if j + 1 < len(units) and units[j + 1][0] == "c":
                parts.append(("a", "") if dropped < 4 else ("a",))
                dropped += 1
        elif kind == "v":
            parts.append(sound)
    return {re.sub(r"(.)\1+", r"\1", "".join(p)).replace("iy", "y") for p in itertools.islice(itertools.product(*parts), 256)}


def english_index(dictionaries):
    """Each sound of the words of the English list (en.tsv), as the English dictionary pronounces them: sound -> words."""
    with open(frequency_marathi.EN_LIST, encoding="utf-8") as f:
        common = {line.split("\t")[0] for line in f if not line.startswith("#")}
    index = {}
    with sqlite3.connect(os.path.join(dictionaries, "en-en.sqlite")) as db:
        for word, ipa in db.execute("SELECT word_lc, ipa FROM entries WHERE ipa != '' ORDER BY word_lc"):
            if word in common and re.fullmatch("[a-z]+", word):
                for sound in frequency_marathi.ipa_sounds(ipa):
                    index.setdefault(sound, set()).add(word)
    return index


# What _tidy left out or filed under another word, and why: (word, why, the word it went to or None).
TIDIED = []
# Two listed words that sound as one English word of ENGLISH_SPELLING letters or more, neither glossed otherwise by the pack, are
# one loan spelled two ways (ਓਪਰੇਸ਼ਨ, ਆਪ੍ਰੇਸ਼ਨ; ਟੈਕਨੋਲੋਜੀ, ਟੈਕਨਾਲੋਜੀ; ਫੋਟੋਨ, ਫੋਟੌਨ).
ENGLISH_SPELLING = 5
# An English word written in Gurmukhi that the sentences have mostly in English names, titles and phrases (ਦਿ ਕਲਰ ਪਰਪਲ,
# ਮੋਸ਼ਨ ਪਿਕਚਰ): one that sounds as a word of the English list, written ENGLISH_BESIDE of the times beside a word that sounds
# English and is no word of the pack nor of the list, at least ENGLISH_SEEN times in all.
ENGLISH_BESIDE = 0.3
ENGLISH_SEEN = 20
# A word the sentences write before a Sikh name's second part or an honorific (ਦਿਆਲ ਸਿੰਘ, ਪਾਤਸ਼ਾਹ ਜੀ) or after a title
# HONOURED_SHARE of the times, at least HONOURED_SEEN times in all, is a name or a title.
HONOURED = {"ਸਿੰਘ", "ਕੌਰ", "ਜੀ", "ਸਾਹਿਬ", "ਸਾਹਬ"}
HONOURED_SHARE = 0.33
HONOURED_SEEN = 15
# Spellings texts write a word in (variant_key, and): a nasal sign inside the word, a long or short i or u, ੜ, ਢ for ਡ, ਯ for ਜ,
# ਣ for ਨ, a first ਆ for ਅ, ੋ, ੇ before ਹ for ੁ, ਿ, a ਹ after a vowel before a consonant (ਸਾਹਮਣਾ, ਸਾਮ੍ਹਣਾ), ਉ for ਓ after a
# vowel (ਘਿਉ, ਘਿਓ; ਦਿਉਰ, ਦਿਓਰ).
SPELLING_SIGNS = str.maketrans({"ਣ": "ਨ", "ੀ": "ਿ", "ੂ": "ੁ", "ੜ": "ਡ", "ਢ": "ਡ", "ਯ": "ਜ"})
# A noun's feminine (ਸ਼ੇਰਨੀ, ਨੌਕਰਾਣੀ, ਸਾਥਣ), or another in -ਾ or -ੀ (ਕੁਆਰਾ, ਕੁਆਰੀ; ਮੰਜਾ, ਮੰਜੀ; ਥੈਲਾ, ਥੈਲੀ), glossed alike.
FEMININE_TAILS = ("ਣੀ", "ਨੀ", "ਾਣੀ", "ਆਣੀ", "ਣ")
FEMININE_GLOSS = re.compile(r"\b(female|feminine|woman|women|wife|girl|daughter|lioness|tigress|hen|maid\w*|mare|she)\b")
# A word written as two listed words joined (ਦੇਸ਼ਭਗਤ, ਰੇਲਗੱਡੀ, ਮਾਨਵਵਾਦੀ, ਨਾਪਸੰਦ), each COMPOUND_PART letters or more (or one of
# SHORT_PARTS), is no word of its own.
COMPOUND_PART = 3
SHORT_PARTS = {"ਨਾ", "ਜਨ", "ਮਨ"}
# A gloss that names a letter or sign of the script (ਕੱਕਾ, ਖੱਖਾ, ਕੰਨਾ): a word with no other sense is no word for the courses.
LETTER_GLOSS = re.compile(r"(?i)\bthe [a-z-]+ (letter|diacritic)\b|\bdiacritics? (of|used)\b")
# A gloss that calls the word another's form.
FORM_OF = re.compile(r"^(?!nuqtaless)(?:[a-z/ ,-]+ )?(?:stem|plural|oblique|form|infinitive|participle|adjective|inflection)"
                     r"[a-z/ ,-]* of (\S+)")
# Words that are no others' though _tidy's rules would file or leave them out.
TIDY_OWN = {"ਪੈਨਸਿਲ", "ਰੁਖ਼ਸਾਰ", "ਸੁਰਮਈ", "ਪਿੰਨੀ", "ਪਿੰਨਾ", "ਮਿਹਰਬਾਨੀ", "ਅਗਰਬੱਤੀ", "ਸ਼ੱਕਰਪਾਰਾ", "ਮੱਛਰਦਾਨੀ", "ਪਾਰਦਰਸ਼ਕ",
            "ਸੂਰਜਮੁਖੀ", "ਅਚਾਰ", "ਪੰਖ", "ਠੱਠਾ"}


def spelling_key(word, verb, nasal):
    """[variant_key] with the spellings of SPELLING_SIGNS alike, and a nasal sign left out, or as ਨ before a consonant
    ([nasal]: ਮਿੰਟ, ਮਿਨਟ)."""
    key = variant_key(word, verb).translate(SPELLING_SIGNS)
    key = "ਅ" + key[1:] if key.startswith("ਆ") else key
    if nasal:
        key = re.sub(f"{BINDI}(?=[\u0a15-\u0a39])", "ਨ", key)
    key = key.replace(BINDI, "").replace("ੋਹ", "ੁਹ").replace("ੇਹ", "ਿਹ")
    key = re.sub("(?<=[ਾਿੁੇੈੋੌ])ਹ(?=[ਕ-ਹ])", "", key)
    return re.sub("(?<=[ਾਿੁੇੈੋੌ])ਉ", "ਓ", key)


def _glossed_alike(a, b):
    """Whether two sets of gloss words share a word, or one's beginning (rot, rotten; bride, bridegroom) or five letters
    (tremble, trembling)."""
    return any(x[:5] == y[:5] or x.startswith(y) or y.startswith(x) for x in a for y in b if len(x) >= 3 and len(y) >= 3)


def _tidy(scores, forms, pos, dictionaries, sentences, seen, known):
    """
    The last of the folding, in place: a misspelling or a form the pack glosses so (FORM_OF), a loan's other spelling
    (ENGLISH_SPELLING), a word's other spelling glossed alike (spelling_key), a verb's oblique infinitive, perfective or
    stem (ਰੋਣ, ਸੜਿਆ, ਭਿੱਜ) and a noun's feminine or other gender (FEMININE_TAILS) go to the commoner word; letters' names
    (LETTER_GLOSS), words written as two (COMPOUND_PART), English of names and titles (ENGLISH_BESIDE) and names and
    titles (HONOURED_SHARE) are left out. TIDIED tells what went where.
    """
    TIDIED.clear()
    glossed, _ = gloss_words(dictionaries)
    firsts, _ = _pack(dictionaries)
    index = english_index(dictionaries)

    def first_stems(word):
        return set(GLOSS_WORD.findall(" ".join(firsts.get(word, ())[:1]).lower())) - GLOSS_STOP

    def into(word, head, why):
        if word in scores and head in scores and word != head and word not in TIDY_OWN:
            _merge(word, head, scores, forms)
            TIDIED.append((word, why, head))

    def drop(word, why):
        if word in scores and word not in TIDY_OWN:
            del scores[word], forms[word]
            TIDIED.append((word, why, None))

    def order():
        return sorted(scores, key=lambda w: (-scores[w], w))

    def english_of(word):
        return {e for s in english_sounds(word) for e in index.get(s, ())}

    # A word written with an addak after a long vowel (ਘਾੱਟਾ, ਖਾੱਜਾ), or glossed as another's form ("stem of ਬਣਾਉਣਾ",
    # "direct/oblique plural of ਵੰਗ"), is the listed word that spelling or that word is, or is a form of.
    holder = {}
    for word in order():
        for form in [word] + sorted(forms[word]):
            holder.setdefault(form, word)
    for word in order():
        of = re.sub(f"(?<=[ਾੀੂੇੈੋੌ]){ADDAK}", "", word)
        if of != word and holder.get(of) in scores:
            into(word, holder[of], "misspelling")
            continue
        gloss = next((m.group(1) for m in map(FORM_OF.match, firsts.get(word, [])[:1]) if m), None)
        if gloss:
            # The word it is a form of, or its singular (ਵੰਗਾਂ, whose gloss names ਵੰਗ in Shahmukhi); else a form of no
            # listed word.
            singular = [word[:-len(t)] for t in ("ਵਾਂ", "ਆਂ", "ਾਂ") if word.endswith(t)]
            target = next((holder[t] for t in [gloss] + singular if holder.get(t) in scores and holder[t] != word), None)
            if target:
                into(word, target, "form")
            else:
                drop(word, "form")
    # A loan's spellings: the later ones go to the first.
    first_of = {}
    for word in order():
        words = {e for e in english_of(word) if len(e) >= ENGLISH_SPELLING}
        # Not a word of the pack glossed as no such English word.
        words = {e for e in words if not glossed.get(word) or _glossed_alike({e}, glossed[word])}
        head = next((first_of[e] for e in sorted(words) if e in first_of), None)
        if head:
            into(word, head, "loan spelling")
        else:
            for e in words:
                first_of.setdefault(e, word)
    # Spellings glossed alike (a verb's only a verb's), or of one kind and alike but for a nasal sign where one has no gloss.
    for nasal in (False, True):
        groups = {}
        for word in order():
            groups.setdefault(spelling_key(word, "verb" in pos.get(word, ()), nasal), []).append(word)
        for words in groups.values():
            for i, word in enumerate(words[1:], 1):
                for head in words[:i]:
                    kinds = pos.get(head, set()), pos.get(word, set())
                    if head not in scores or word not in scores or ("verb" in kinds[0]) != ("verb" in kinds[1]):
                        continue
                    both = glossed.get(word) and glossed.get(head)
                    if both and _glossed_alike(glossed[word], glossed[head]) or not both and kinds[0] & kinds[1] and (
                            loose(word).replace(BINDI, "") == loose(head).replace(BINDI, "")):
                        into(word, head, "spelling")
                        break
    # A verb's oblique infinitive, perfective, stem or -ੀ, rarer than it and glossed alike or not at all.
    verb_of = {}
    for verb in order():
        if "verb" in pos.get(verb, ()) and verb_stem(verb):
            stem, letters = verb_stem(verb)
            for form in [stem + n for n in letters] + [stem + "ਿਆ"] + [stem, stem + "ੀ"]:
                verb_of.setdefault(form.replace(NUKTA, ""), verb)
    for word in order():
        verb = verb_of.get(word.replace(NUKTA, ""))
        if verb and "verb" not in pos.get(word, ()) and scores.get(verb, 0) > scores[word] and (
                not glossed.get(word) or _glossed_alike(glossed[word], glossed.get(verb, ()))):
            into(word, verb, "verb form")
    # A noun's other gender: in -ਾ or -ੀ glossed alike, not a people and its language (ਡੋਗਰਾ, ਡੋਗਰੀ); or its feminine.
    def gendered(word, other):
        return other in scores and scores[other] > scores[word] and "noun" in pos.get(other, ())

    for word in reversed(order()):
        if word not in scores or "noun" not in pos.get(word, ()):
            continue
        swapped = word[:-1] + ("ੀ" if word.endswith("ਾ") else "ਾ") if word.endswith(("ਾ", "ੀ")) else None
        gloss = " ".join(firsts.get(word, []) + firsts.get(swapped or word, [])).lower()
        if swapped and gendered(word, swapped) and _glossed_alike(first_stems(word), first_stems(swapped)) and (
                "language" not in gloss):
            into(word, swapped, "gender")
            continue
        for other in sorted({word + t for t in FEMININE_TAILS} | {word[:-len(t)] for t in FEMININE_TAILS if word.endswith(t)}):
            gloss = " ".join(firsts.get(word, []) + firsts.get(other, [])).lower()
            if gendered(word, other) and (_glossed_alike(first_stems(word), first_stems(other)) or FEMININE_GLOSS.search(gloss)):
                into(word, other, "gender")
                break
    # Letters' names.
    with sqlite3.connect(os.path.join(dictionaries, "pa-en.sqlite")) as db:
        senses = {}
        for word, entry in db.execute("SELECT word_lc, senses FROM entries ORDER BY id"):
            senses.setdefault(word, []).extend(g for s in json.loads(entry) for g in s.get("glosses", [])[:1])
    for word in order():
        if senses.get(word) and all(LETTER_GLOSS.search(g) for g in senses[word]):
            drop(word, "letter")
    # Words written as two.
    for word in order():
        if "verb" in pos.get(word, ()):
            continue
        for i in range(2, len(word) - 1):
            a, b = word[:i], word[i:]
            whole = not a.endswith("੍") and b[0] not in VOWEL_SIGNS + BINDI + TIPPI + ADDAK + NUKTA + "੍"
            if whole and (len(a) >= COMPOUND_PART or a in SHORT_PARTS) and len(b) >= COMPOUND_PART and not b.endswith(
                    ("ਨਾ", "ਣਾ")) and a in scores and b in scores:
                drop(word, f"compound {a}+{b}")
                break
    # English of names and titles, and names and titles: by how the sentences use them.
    listed = set(scores) | {f for w in scores for f in forms[w]}
    english = {w for w, n in seen.items() if n >= 3 and w not in known | listed | TITLES and english_of(w)}
    wanted = {f: w for w in sorted(scores) for f in sorted(forms[w])}
    uses, beside, honoured = Counter(), Counter(), Counter()
    for _, words in sentences:
        last = len(words) - 1
        for i, form in enumerate(words):
            word = wanted.get(form)
            if word is None:
                continue
            before, after = words[i - 1] if i else "", words[i + 1] if i < last else ""
            uses[word] += 1
            beside[word] += before in english or after in english
            honoured[word] += after in HONOURED or before in TITLES
    for word in order():
        n = uses[word]
        if "verb" in pos.get(word, ()):
            continue
        if n >= ENGLISH_SEEN and beside[word] >= ENGLISH_BESIDE * n and any(len(e) >= 4 for e in english_of(word)):
            drop(word, "English")
        elif n >= HONOURED_SEEN and honoured[word] >= HONOURED_SHARE * n:
            drop(word, "name")


def fold(scores, forms, pos, lemmas, dictionaries, corpora):
    """
    After the counting: a form counts only its uses as a word, spread over the pages (read_usage); a verb's forms that tell
    none count only beside its telling ones (_unpieced); a word that is another's form or spelling is that word's (_refile);
    a noun mostly a name's piece (NAMED_SHARE) is left out, as are those of NOT_LISTED.
    """
    for word in sorted(NOT_LISTED & set(scores)):
        del scores[word]
    known = set(pos) | {f for f, of in lemmas.items() if of}
    sentences = sorted(_sentences(corpora), key=lambda s: s[0])
    seen, spread, lost = read_usage(sentences, known)
    for word in sorted(scores):
        counted = forms[word]
        for form in sorted(counted):
            if seen[form]:
                counted[form] *= spread[form] / seen[form] * (1 - lost.get(form, 0) / seen[form])
        scores[word] = sum(counted.values())
    _unpieced(scores, forms, pos)
    _refile(scores, forms, pos, lemmas, dictionaries)
    for word in sorted(scores):
        uses = sum(seen[f] for f in forms[word])
        if scores[word] <= 0 or uses and not pos.get(word, set()) - {"noun", "name"} and sum(
                lost.get(f, 0) for f in forms[word]) >= NAMED_SHARE * uses:
            del scores[word]
    _tidy(scores, forms, pos, dictionaries, sentences, seen, known)
