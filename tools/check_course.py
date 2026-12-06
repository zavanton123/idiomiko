#!/usr/bin/env python3
"""
Checks a frequency-list course (tools/courses/<code>/<id>.json) against the language's word
frequency list, lesson by lesson, so generated lessons stay readable at their level:

- coverage: the share of a lesson's words ranked within the course's rankUpTo (names in the
  course's "names", and numbers, count as known); words outside are listed with their ranks;
- new words: each is a word of the course's band (ranks rankUpTo-99 .. rankUpTo), new in the
  course, and used at least twice in its lesson, counting its forms;
- length: words per lesson within the course's range.

Cantonese courses are adapted from the Mandarin ones (tools/courses/yue/BRIEF.md), so their new words
come from the lesson, not a band of the list, and the list, from Wikipedia, lacks much of the spoken
language: they are checked for length, new words in their lesson and not taught before, and simplified
characters instead (check_cantonese).

Usage: python3 tools/check_course.py tools/courses/pt/pt-mini-0100.json [--brief]
Exit status 0 when every lesson passes.
"""
import glob
import json
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frequency_cornish  # noqa: E402
import frequency_bengali  # noqa: E402
import frequency_marathi  # noqa: E402
import frequency_kannada  # noqa: E402
import frequency_swahili  # noqa: E402
import frequency_tamil  # noqa: E402
import frequency_hausa  # noqa: E402
import frequency_zulu  # noqa: E402
import frequency_amharic  # noqa: E402
import frequency_somali  # noqa: E402
import frequency_yoruba  # noqa: E402
import frequency_persian  # noqa: E402
import frequency_urdu  # noqa: E402
import frequency_telugu  # noqa: E402
import frequency_nepali  # noqa: E402
import frequency_pashto  # noqa: E402
import frequency_gujarati  # noqa: E402
import frequency_sinhala  # noqa: E402
import frequency_uzbek  # noqa: E402
import frequency_burmese  # noqa: E402
import frequency_levantine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTS = os.path.join(ROOT, "feature", "frequency", "src", "commonMain", "composeResources", "files", "frequency")
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
BAND = 100
# Hindi words as the reader cuts them (its wordCharacters in PredefinedLanguages.kt): Latin and Devanagari letters, vowel
# signs, virama, nukta and Devanagari digits, without the danda; Python's \w leaves out the signs and would cut every word.
HINDI_WORD = re.compile(r"[a-zA-Z\u0900-\u0963\u0966-\u097f\u200c\u200d]+")
# Punjabi words as the reader cuts them (its wordCharacters in PredefinedLanguages.kt): the Gurmukhi block with its vowel
# signs, tippi and addak; Python's \w leaves out the signs and would cut every word. Its digits are numbers, not words.
PUNJABI_WORD = re.compile(r"[\u0a01-\u0a65\u0a70-\u0a7f]+")
# Kannada words as the reader cuts them (its wordCharacters in AddedLanguages.kt): the Kannada block with its vowel signs,
# virama and digits, and the joiners; Python's \w leaves out the signs and would cut every word.
KANNADA_WORD = re.compile(r"[\u0c80-\u0cff\u200c\u200d]+")
# Tamil words as the reader cuts them (its wordCharacters in AddedLanguages.kt): the Tamil block with its vowel signs, virama
# and digits, and the joiners.
TAMIL_WORD = re.compile(r"[\u0b80-\u0bff\u200c\u200d]+")
# Bengali words as the reader cuts them (its wordCharacters in PredefinedLanguages.kt): the Bengali block with its vowel
# signs, virama and digits; Python's \w leaves out the signs and would cut every word. The joiners are no part of a word.
BENGALI_WORD = re.compile(r"[\u0980-\u09ff]+")
# The endings a Bengali name takes (রিনার, রিনাকে, ঢাকায়, রাফিদের), and the clitics -ই and -ও after them.
BENGALI_NAME_ENDINGS = sorted({e + c for e in frequency_bengali.CONSONANT_TAILS + frequency_bengali.VOWEL_TAILS + ["য়ে"]
                               for c in ("", "ই", "ও")} | {"ই", "ও"}, key=len, reverse=True)
# Telugu words as the reader cuts them (its wordCharacters in AddedLanguages.kt): the Telugu block and the joiners.
TELUGU_WORD = re.compile(r"[\u0c00-\u0c7f\u200c\u200d]+")
# Nepali words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Latin and Devanagari letters, vowel signs,
# virama and the joiners, without the danda and the digits (२०८० is a number, as 2080 is).
NEPALI_WORD = re.compile(r"[a-zA-Z\u0900-\u0963\u0971-\u097f\u200c\u200d]+")
# Gujarati words as the reader cuts them (its wordCharacters in AddedLanguages.kt): the Gujarati block with its vowel signs,
# virama and digits. The joiners are no part of a word: the reader cuts a word at one.
GUJARATI_WORD = re.compile(r"[\u0a80-\u0aff]+")
# Sinhala words as the reader cuts them (its wordCharacters in AddedLanguages.kt): the Sinhala block with its vowel signs,
# al-lakuna and digits, and the joiner of a conjunct (ප්‍රශ්නය); the reader drops the non-joiner (its characterSubstitutions).
SINHALA_WORD = re.compile(r"[\u0d80-\u0dff\u200d]+")
# The endings and postpositions a Sinhala name takes written on (නිමල්ට, නිමල්ගේ, ගාල්ලේ, කොළඹදී, නිමල්ලා), and the clitics.
SINHALA_NAME_ENDINGS = sorted({e + c for e in ["", "ට", "ගේ", "ව", "ගෙන්", "ේ", "ෙන්", "ින්", "දී", "ේදී", "ලා", "ලාට", "ලාගේ",
                                               "ගෙ", "වත්"]
                               for c in ("", "ත්", "ද", "ම", "යි")} - {""}, key=len, reverse=True)
# Marathi words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Devanagari letters, vowel signs, virama
# and nukta, and the joiners, without the digits and the danda; Python's \w leaves out the signs and would cut every word.
MARATHI_LETTERS = "\u0900-\u0963\u0971-\u097f\u200c\u200d"
MARATHI_WORD = re.compile(f"[{MARATHI_LETTERS}]+")
PERSIAN_WORD = re.compile(r"[^\W\d_]+(?:\u200c[^\W\d_]+)*", re.UNICODE)
# An Urdu word: a run of the reader's word characters for Urdu (AddedLanguages), as the text is folded (frequency_urdu).
URDU_WORD = re.compile("[\u200c\u0600-\u0608\u0610-\u061a\u0620-\u065f\u066e-\u06d3\u06d5-\u06ef\u06fa-\u06ff\ufb50-\ufdff\ufe70-\ufefc]+")
# Yiddish words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Hebrew letters with their points, the
# maqaf, the geresh and gershayim, the presentation forms, and the apostrophe, which its characterSubstitutions write for
# ´ ` ’ ‘. Python's \w leaves out the points and would cut אַ off its word. The reader matches words as written, points and
# all, with no other folding: פֿון and פון are two words to it.
# Zulu words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Latin letters only, so an apostrophe or a
# hyphen ends a word (ngakho-ke is ngakho + ke).
ZULU_WORD = re.compile(r"[A-Za-z]+")
YIDDISH_WORD = re.compile("[\u0591-\u05c7\u05d0-\u05f4\ufb1d-\ufb4f']+")
YIDDISH_APOSTROPHES = str.maketrans("´`’‘", "''''")


def rules(rank_up_to):
    """Coverage and length a lesson needs: the first courses have few words to work with."""
    if rank_up_to <= 100:
        return 0.90, 80, 180
    if rank_up_to <= 300:
        return 0.93, 120, 240
    if rank_up_to <= 600:
        return 0.95, 180, 320
    if rank_up_to <= 1000:
        return 0.95, 220, 380
    if rank_up_to <= 2000:
        return 0.95, 260, 450
    if rank_up_to <= 3000:
        return 0.95, 300, 520
    if rank_up_to <= 4000:
        return 0.95, 320, 550
    return 0.95, 350, 600


# Ancient Greek words are matched as the reader matches them (AncientGreekParser) and as the list was built (greek_folded in
# build_frequency_list.py): the grave read as the acute, an enclitic's second accent left out, the elision's apostrophe
# straight. Keep the three the same.
GRC_ACCENTS = "\u0301\u0342"


def greek_folded(word):
    decomposed = unicodedata.normalize("NFD", word.replace("\u2019", "'")).replace("\u0300", "\u0301")
    accents = [i for i, c in enumerate(decomposed) if c in GRC_ACCENTS]
    if len(accents) > 1 and decomposed[accents[-1]] == "\u0301":
        decomposed = decomposed[:accents[-1]] + decomposed[accents[-1] + 1:]
    return unicodedata.normalize("NFC", decomposed)


def greek_bare(word):
    """An Ancient Greek word without accents, breathings, iota subscripts or diaereses, lowercase."""
    return "".join(c for c in unicodedata.normalize("NFD", word.lower()) if not unicodedata.combining(c))


# The case endings an Ancient Greek name takes, by the ending of its nominative, compared bare (greek_bare), as the accent
# moves with the ending (Δημήτριος, Δημητρίου): 2nd declension -ος, 1st -ας, -ης, -α, -η, 3rd -ων, -ις, -ευς, -ω, and
# plural place names in -αι, -οι.
GRC_NAME_ENDINGS = [
    ("ους", ("ους", "ου", "ουν")),
    ("ευς", ("ευς", "εως", "ει", "εα", "ευ")),
    ("ος", ("ος", "ου", "ω", "ον", "ε")),
    ("ας", ("ας", "ου", "α", "αν")),
    ("ης", ("ης", "ου", "η", "ην", "ους", "ει", "ε")),
    ("ων", ("ων", "ωνος", "ωνι", "ωνα", "ον", "οντος", "οντι", "οντα")),
    ("ις", ("ις", "ιδος", "ιδι", "ιδα", "ιν", "ι", "εως", "ει")),
    ("αι", ("αι", "ων", "αις", "ας")),
    ("οι", ("οι", "ων", "οις", "ους")),
    ("α", ("α", "ας", "ης", "η", "αν")),
    ("η", ("η", "ης", "ην")),
    ("ω", ("ω", "ους", "οι", "ουν")),
]


def grc_name_forms(names):
    """The bare case forms of the course's Ancient Greek names (Νικίας: νικιου, νικια, νικιαν)."""
    out = set()
    for name in names:
        bare = greek_bare(name)
        out.add(bare)
        for ending, endings in GRC_NAME_ENDINGS:
            if bare.endswith(ending):
                out.update(bare[:-len(ending)] + e for e in endings)
                break
    return out


# What the reader would cut otherwise than the text means: an elided word keeps its apostrophe (δι’), and the Greek
# question mark and ano teleia are letters to it.
GRC_ELISION = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff][’'᾽ʼ](?![^\W\d_])")


_SINHALA_FORMS = None


def _sinhala_forms():
    global _SINHALA_FORMS
    if _SINHALA_FORMS is None:
        _SINHALA_FORMS = set(load_list("si")[0])
    return _SINHALA_FORMS


def sinhala_problems(text):
    """What makes a Sinhala text spelled otherwise than the list: not NFC, a joiner astray, a conjunct without its joiner."""
    problems = []
    if unicodedata.normalize("NFC", text) != text:
        problems.append("the text is not NFC: write ො ෝ ෞ ේ as one sign each")
    for word in sorted(set(SINHALA_WORD.findall(text.replace("\u200c", "")))):
        if frequency_sinhala.STRAY_JOINER.search(word):
            problems.append(f"a joiner astray in '{word}': it goes only after al-lakuna, in ්‍ර ්‍ය and ක්‍ෂ")
        # Repaya (ර්ය) and a plain al-lakuna before ර/ය (දුම්රිය) are written without the joiner, as the list has them:
        # only a word the list knows solely in its joined spelling is flagged.
        joined = re.sub("\u0dca(?=[\u0dbb\u0dba])", "\u0dca\u200d", word)
        if joined != word and word not in _sinhala_forms() and joined in _sinhala_forms():
            problems.append(f"'{word}' has ්ර or ්ය without the joiner: write ්\u200dර, ්\u200dය (the reader takes them for other words)")
    return problems


def greek_problems(text):
    problems = []
    if "\u037e" in text:
        problems.append("U+037E (Greek question mark): write the ASCII ';'")
    if "\u0387" in text:
        problems.append("U+0387 (ano teleia): write the middle dot '·' (U+00B7)")
    if unicodedata.normalize("NFC", text) != text:
        problems.append("the text is not NFC: write precomposed letters")
    for elided in sorted(set(m.group(0) for m in GRC_ELISION.finditer(text))):
        problems.append(f"an elided word ('{elided}'): write the word in full")
    return problems


GREEK_ACCENTED = {"ά": "α", "έ": "ε", "ή": "η", "ί": "ι", "ό": "ο", "ύ": "υ", "ώ": "ω", "ΐ": "ϊ", "ΰ": "ϋ"}
TURKISH_CIRCUMFLEX = str.maketrans("âîû", "aiu")
ROMANIAN_COMMA_BELOW = str.maketrans("şţŞŢ’", "șțȘȚ'")
# Armenian writes ՞ ՛ ՜ over a word's stressed vowel and ՟ in abbreviations, inside the word (ինչո՞ւ, ո՞վ, գնա՛նք); the reader
# (ArmenianParser) keeps the word whole and matches it without them.
ARMENIAN_WORD_MARKS = str.maketrans("", "", "՛՜՞՟")


# OpenCC's tables, as the app bundles them, for reading Chinese in simplified characters.
OPENCC = os.path.join(ROOT, "core", "ui", "src", "commonMain", "composeResources", "files", "opencc")
_to_simplified = []


def to_simplified(text):
    """[text] in simplified characters, as the app's OpenCC tables convert it (TSPhrases, then TSCharacters)."""
    if not _to_simplified:
        for name in ("TSPhrases.txt", "TSCharacters.txt"):
            table = {}
            for line in open(os.path.join(OPENCC, name), encoding="utf-8"):
                key, _, values = line.rstrip("\n").partition("\t")
                if key and values:
                    table[key] = values.split(" ")[0]
            _to_simplified.append((table, max(map(len, table))))
    out, i = [], 0
    while i < len(text):
        for table, longest in _to_simplified:
            match = next((text[i:i + n] for n in range(min(longest, len(text) - i), 0, -1) if text[i:i + n] in table), None)
            if match:
                out.append(table[match])
                i += len(match)
                break
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _is_kanji(c):
    return "\u3400" <= c <= "\u9fff" or "\uf900" <= c <= "\ufaff"


def fold(code, word):
    # Yoruba words are matched in NFC with their tones and dots, as the reader matches them (YorubaParser).
    if code == "yo":
        return frequency_yoruba.yoruba_standard(word)
    # Lao words are matched in today's spelling, as the reader reads them (LaoParser.normalise).
    if code == "lo":
        return lao_normalised(word)
    # Chinese courses are written in simplified characters; the list's words are traditional, with their simplified forms.
    if code == "zh":
        return to_simplified(word)
    # The German list folds ß to ss in most of its forms, so both spellings are compared folded.
    if code == "de":
        return word.replace("ß", "ss")
    # The French, Italian, Dutch and Catalan lists write the straight apostrophe; texts may use the curly one.
    if code in ("fr", "it", "nl", "ca"):
        return word.replace("’", "'")
    # Russian texts for learners write ё where it belongs, while the list holds both spellings of most words.
    if code == "ru":
        return word.replace("ё", "е")
    # The Ukrainian list writes the apostrophe straight (м'ясо); texts may use the curly one or the modifier letter (м’ясо, мʼясо).
    if code == "uk":
        return word.replace("’", "'").replace("ʼ", "'")
    # The Belarusian list writes the apostrophe straight (сям'я); texts may use the curly one or the modifier letter. A word's
    # first у is written ў after a vowel (яна ўбачыла, брат убачыў): the list holds most words one way or both, so ў is read as у.
    if code == "be":
        word = word.replace("’", "'").replace("ʼ", "'")
        return "у" + word[1:] if word.startswith("ў") else word
    # Arabic words are matched without their vowel signs, as the reader matches them.
    if code == "ar":
        return re.sub("[\u064b-\u065f\u0670\u0640]", "", word)
    # Hebrew words are matched without their points, with the geresh and gershayim as the Hebrew signs (ג׳ינס, צה״ל), as
    # the reader matches them.
    if code == "he":
        return hebrew_spelled(word)
    # Turkish texts may write â, î, û (hâlâ, dükkân, millî) where the list mostly has a, i, u; and a
    # capital İ lowercased by Python keeps a combining dot.
    if code == "tr":
        return word.replace("̇", "").translate(TURKISH_CIRCUMFLEX)
    # A Greek word stressed on the third syllable from the end takes a second accent before an enclitic
    # pronoun (όνομά μου, τηλέφωνό της): the word is the one with the first accent only.
    # Each part of a hyphenated pair keeps its own accent (άνω-κάτω, σιγά-σιγά).
    if code == "el" and "-" in word:
        return "-".join(fold(code, part) for part in word.split("-"))
    if code == "el" and sum(1 for c in word if c in GREEK_ACCENTED) > 1:
        last = max(i for i, c in enumerate(word) if c in GREEK_ACCENTED)
        return word[:last] + GREEK_ACCENTED[word[last]] + word[last + 1:]
    # Romanian is written with the comma-below ș and ț, which the list and the reader use; older text and some keyboards
    # write the cedilla ş and ţ, which the reader turns into them. The apostrophe is the straight one, as the reader has it.
    if code == "ro":
        return word.translate(ROMANIAN_COMMA_BELOW)
    # Macedonian writes нѐ ("us") and сѐ ("everything") with the Cyrillic ѐ; a text may have the Latin è in its place.
    if code == "mk":
        return word.replace("è", "ѐ")
    # The Irish list writes the straight apostrophe (d'fhág, b'fhéidir) and the curly one; texts may use either.
    if code == "ga":
        return word.replace("’", "'").replace("ʼ", "'")
    # So may the Welsh (mae'n, i'r).
    if code == "cy":
        return word.replace("’", "'").replace("ʼ", "'")
    # And the Cornish (y'n, dhe'n, ha'y), as the reader has it.
    if code == "kw":
        return word.replace("’", "'").replace("‘", "'").replace("ʼ", "'")
    # And the Gaelic (a', b', dh'fhàg).
    if code == "gd":
        return word.replace("’", "'").replace("ʼ", "'").replace("‘", "'")
    # And the Breton, whose c'h is a letter (c'hoazh, lec'h) and whose short words are written onto the next (d'ar, n'eo).
    if code == "br":
        return word.replace("’", "'").replace("‘", "'")
    # Persian words are matched as the reader matches them: ک and ی for ك and ي, no marks, no non-joiner.
    if code == "fa":
        return frequency_persian.bare(frequency_persian.persian_fold(word))
    # Urdu words are matched as the reader matches them (UrduParser): ک, ی and ہ for ك, ي and ه, no marks, no non-joiner.
    if code == "ur":
        return frequency_urdu.urdu_fold(word)
    # Pashto words are matched as the reader matches them (PashtoParser): its yes all as ي, ك as ک, گ as ګ, no marks.
    if code == "ps":
        return frequency_pashto.pashto_fold(word)
    if code == "grc":
        return greek_folded(word)
    # The Maltese reader reads ’ ‘ ´ ` as the apostrophe (ta’, f’Malta).
    if code == "mt":
        return word.translate(MALTESE_APOSTROPHES)
    # The Swahili list writes the straight apostrophe (ng'ombe); the reader reads ’ ‘ ´ ` as it.
    if code == "sw":
        return word.translate(frequency_swahili.APOSTROPHES)
    # Hausa words are matched with their hooked letters, written so or with an apostrophe (k'asa as ƙasa, 'yan as ƴan), as the
    # reader matches them (HausaParser).
    if code == "ha":
        return frequency_hausa.hausa_fold(word)
    # So does the Somali one (su'aal, lo').
    if code == "so":
        return word.translate(frequency_somali.APOSTROPHES)
    # So does the Afrikaans one (’n, ma’s).
    if code == "af":
        return word.translate(AFRIKAANS_APOSTROPHES)
    # Uzbek oʻ, gʻ and the tutuq belgisi are matched however a text (or a newWords entry) types them (o'zbek, ma’no).
    if code == "uz":
        return frequency_uzbek.normalise(word)
    # Armenian և is matched as the one letter where a text writes it as two (նաեւ), as the reader matches it.
    if code == "hy":
        return word.replace("եւ", "և")
    # Khmer subscript ដ is matched as the ត it looks like (សប្ដាហ៍ as សប្តាហ៍), and a subscript រ written first as written after
    # the subscript beside it (សាស្រ្ត as សាស្ត្រ), as the reader matches them.
    if code == "km":
        import build_frequency_list as fl
        return fl.khmer_fold(word)
    # Burmese is matched Unicode-normalised, as the reader reads it (BurmeseParser.normalise): ၀င် as ဝင်, ့ before ်.
    if code == "my":
        return frequency_burmese.my_normalise(word)
    return word


def load_list(code):
    ranks, words = {}, {}
    # A language's courses may pin the list they were written against, so a rebuilt app list
    # (which can reorder ranks) does not move their bands.
    pinned = os.path.join(ROOT, "tools", "courses", code, "wordlist.tsv")
    path = pinned if os.path.exists(pinned) else os.path.join(LISTS, f"{code}.tsv")
    with open(path, encoding="utf-8") as f:
        rank = 0
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            rank += 1
            word, _, forms = line.rstrip("\n").partition("\t")
            key = fold(code, word.lower())
            forms = [fold(code, form) for form in forms.split()]
            # A Japanese kanji form that shares no kanji with its word is another word read alike (秋 of 時).
            if code == "ja" and any(_is_kanji(c) for c in key):
                forms = [f for f in forms if not any(_is_kanji(c) for c in f) or any(c in key for c in f if _is_kanji(c))]
            if key in words:
                # The same word listed twice once ё and е are one letter (ученый, учёный): the commoner entry stays.
                first_rank, first_word, first_forms = words[key]
                words[key] = (first_rank, first_word, first_forms + [f for f in forms if f not in first_forms])
            else:
                words[key] = (rank, word, forms)
            for form in [key] + forms:
                ranks[form] = min(ranks.get(form, rank), rank)
    # A Japanese word that is an entry of its own is that entry, not a form of a commoner one (できる, not する).
    if code == "ja":
        for key, (rank, _, _) in words.items():
            ranks[key] = rank
    # Forms the list misses, kept per language next to its courses (tools/courses/<code>/extra_forms.tsv).
    extra = os.path.join(ROOT, "tools", "courses", code, "extra_forms.tsv")
    if os.path.exists(extra):
        for line in open(extra, encoding="utf-8"):
            if line.startswith("#") or not line.strip():
                continue
            word, _, forms = line.rstrip("\n").partition("\t")
            key = fold(code, word.lower())
            if key not in words:
                print(f"warning: {extra}: '{word}' is not a headword of the list; its forms are ignored", file=sys.stderr)
                continue
            rank, headword, known = words[key]
            added = [fold(code, form) for form in forms.split()]
            words[key] = (rank, headword, known + [f for f in added if f not in known])
            for form in added:
                ranks[form] = min(ranks.get(form, rank), rank)
    return ranks, words


# As SegmentingParser has them: the numbers and demonstratives a measure word follows, and the measure words.
COUNTING = "一二两三四五六七八九十百千万几这那哪每"
MEASURES = "个個本只隻位次天名家件张張条條种種句双雙块塊杯碗岁歲点點辆輛台層层门門份节節场場篇首遍"
# A number in characters, with a time character or a measure word the list joins to it (八点, 十年, 一道, 第二).
CHINESE_MEASURES = "点半号岁年月日天周个次道本只位张条件名家种句双块杯碗辆台层门份节场篇首遍口群片封部棵支根套座间所头箱盒包瓶袋盘串排把顿笔扇枚粒颗幅"
CHINESE_NUMBER = re.compile(r"第?[零〇一二三四五六七八九十百千万亿两]+[" + CHINESE_MEASURES + "]?")
CJK_RUN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
# What the reader takes as Cantonese letters: the language's word characters and the Han characters beyond the Basic Multilingual Plane (𨋢).
CANTONESE_RUN = re.compile(r"[\u3005\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323ff]+")


def chinese_tokens(text, ranks, code="zh"):
    """
    Chinese words as the app's reader cuts them (SegmentingParser): each run of characters into its
    likeliest words, those of the frequency list; a character no word covers is a word of its own.
    Letters outside the characters are words as usual.
    """
    longest = min(16, max((len(w) for w in ranks), default=1))
    out = []
    letters = CANTONESE_RUN if code == "yue" else CJK_RUN
    for match in re.finditer(letters.pattern + r"|[^\W\d_]+", text):
        run = match.group(0)
        if not letters.fullmatch(run):
            out.append(run)
            continue
        # The likeliest cut, as SegmentingParser.likeliest makes it: each word costs the log of its rank plus 4,
        # a character no word covers is a word of its own at rank 100,000.
        best = [0.0] + [math.inf] * len(run)
        start = [0] * (len(run) + 1)
        for end in range(1, len(run) + 1):
            for i in range(max(0, end - longest), end):
                # After a number or a demonstrative, a measure word goes with it (两个人 is 两 + 个 + 人).
                if end - i > 1 and i > 0 and run[i - 1] in COUNTING and run[i] in MEASURES:
                    continue
                rank = ranks.get(fold(code, run[i:end]))
                if rank is None:
                    if end - i > 1:
                        continue
                    rank = 100_000
                cost = best[i] + math.log(rank) + 4.0
                if cost < best[end]:
                    best[end], start[end] = cost, i
        words, end = [], len(run)
        while end > 0:
            words.append(run[start[end]:end])
            end = start[end]
        out.extend(reversed(words))
    return out


# A word the checker counts as known whatever its rank: a name, a number.
KNOWN = "\u0000name"
_thai = {}


def thai_reader():
    """
    The Thai cut of the reader with the th-en pack installed: ThaiParser by the shipped list's words and forms and the pack's,
    and the shipped list's ranks, not the courses' pinned one's.
    """
    if not _thai:
        import sqlite3
        import build_frequency_list as fl
        words, ranks = fl.list_ranks(open(os.path.join(LISTS, "th.tsv"), encoding="utf-8").read())
        path = os.path.join(ROOT, "dictionaries", "th-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Thai courses need the th-en pack at {path}")
        db = sqlite3.connect(path)
        pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms")}
        _thai.update(run=fl.THAI_RUN, segment=fl.segmenter("th", {w for w in words | pack if w and " " not in w}, ranks))
    return _thai


def thai_spans(text):
    """
    The Thai words of [text] as the reader cuts them (ThaiParser), with where each starts and ends: each run of letters into its
    likeliest words by their ranks, never inside a syllable, letters no word covers one word together, the grammatical words
    that stand apart never joined to the word next to them (ไม่ดี is ไม่ + ดี, คิดว่า คิด + ว่า). ๆ, the Thai digits and
    anything not Thai are no words.
    """
    reader = thai_reader()
    out = []
    for match in reader["run"].finditer(text):
        at = match.start()
        for word in reader["segment"](match.group(0)):
            out.append((word, at, at + len(word)))
            at += len(word)
    return out


_lao = {}


def lao_reader():
    """
    The Lao cut of the reader with the lo-en pack installed: LaoParser by the shipped list's words and forms, the app's own
    word list (files/lexicon/lo.txt) and the pack's, and the shipped list's ranks, not the courses' pinned one's.
    """
    if not _lao:
        import build_frequency_list as fl
        words, ranks = fl.list_ranks(open(os.path.join(LISTS, "lo.tsv"), encoding="utf-8").read())
        if not os.path.exists(os.path.join(ROOT, "dictionaries", "lo-en.sqlite")):
            sys.exit(f"Lao courses need the lo-en pack at {os.path.join(ROOT, 'dictionaries', 'lo-en.sqlite')}")
        lexicon = fl.lao_lexicon() | {fl.lao_normalise(w) for w in words}
        ranks = {fl.lao_normalise(w): r for w, r in sorted(ranks.items(), key=lambda kv: kv[1], reverse=True)}
        _lao.update(run=fl.LAO_RUN, segment=fl.segmenter("lo", {w for w in lexicon if w and " " not in w}, ranks), normalise=fl.lao_normalise)
    return _lao


def lao_spans(text):
    """
    The Lao words of [text] as the reader cuts them (LaoParser), with where each starts and ends, [text] in today's spelling
    (lao_normalised): each run of letters into its likeliest words by their ranks, never inside a syllable, letters no word
    covers one word together, ບໍ່, ຢູ່, ຕອນ and ປະເທດ never joined to the word after them (but ຢູ່ໃນ, ຢູ່ແລ້ວ, ປະເທດຊາດ),
    nor ວ່າ and ຢູ່ to the word before them, and a word only the app's own list has no word where the list's words make it
    up (fl.lao_word). ໆ, the Lao digits and anything not Lao are no words.
    """
    reader = lao_reader()
    out = []
    for match in reader["run"].finditer(text):
        at = match.start()
        for word in reader["segment"](match.group(0)):
            out.append((word, at, at + len(word)))
            at += len(word)
    return out


_khmer = {}


def khmer_spans(text):
    """
    The Khmer words of [text] as the reader cuts them (KhmerParser) with the km-en pack installed, with where each starts and
    ends: each run of letters into its likeliest words, by the shipped list's ranks (not the courses' pinned one's), among the
    list's words and forms and the pack's, never inside a syllable, a consonant alone no word, letters no word covers one word
    together, subscript ដ matched as ត. ។ ៕ ៖ ៗ, the digits and anything not Khmer are no words.
    """
    if not _khmer:
        import sqlite3
        import build_frequency_list as fl
        words, ranks = fl.list_ranks(open(os.path.join(LISTS, "km.tsv"), encoding="utf-8").read())
        path = os.path.join(ROOT, "dictionaries", "km-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Khmer courses need the km-en pack at {path}")
        db = sqlite3.connect(path)
        pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms")}
        _khmer.update(run=fl.KHMER_RUN, fold=fl.khmer_fold, segment=fl.segmenter("km", {w for w in words | pack if w and " " not in w}, ranks))
    out = []
    for match in _khmer["run"].finditer(text):
        run, at = match.group(0), match.start()
        for word in _khmer["segment"](_khmer["fold"](run)):
            out.append((text[at:at + len(word)], at, at + len(word)))
            at += len(word)
    return out


_burmese = {}


def burmese_spans(text):
    """
    The Burmese words of [text] as the reader cuts them (BurmeseParser) with the my-en pack installed, with where each starts
    and ends, [text] Unicode-normalised as the reader reads it (frequency_burmese.my_normalise): each run of letters into its
    likeliest words, by the shipped list's ranks (not the courses' pinned one's), among the list's words and forms, the app's
    own word list (files/lexicon/my.txt) and the pack's, never inside a syllable, letters no word covers one word together.
    ၊ ။, the digits and anything not Burmese are no words.
    """
    if not _burmese:
        import build_frequency_list as fl
        words, ranks = fl.list_ranks(open(os.path.join(LISTS, "my.tsv"), encoding="utf-8").read())
        path = os.path.join(ROOT, "dictionaries", "my-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Burmese courses need the my-en pack at {path}")
        normalise = frequency_burmese.my_normalise
        lexicon = {normalise(w) for w in words} | frequency_burmese.pack_words(path) | frequency_burmese.lexicon_words()
        ranks = {normalise(w): r for w, r in sorted(ranks.items(), key=lambda kv: kv[1], reverse=True)}
        _burmese.update(segment=fl.segmenter("my", {w for w in lexicon if w and " " not in w}, ranks))
    text = frequency_burmese.my_normalise(text)
    out = []
    for match in frequency_burmese.MY_RUN.finditer(text):
        at = match.start()
        for word in _burmese["segment"](match.group(0)):
            out.append((word, at, at + len(word)))
            at += len(word)
    return out


def lao_normalised(text):
    """[text] in today's spelling, as LaoParser reads it (ໍ + າ as ຳ; ຫນ, ຫມ, ຫລ as ໜ, ໝ, ຫຼ)."""
    return lao_reader()["normalise"](text)


_mecab = []


def _tagger():
    """MeCab with IPADIC, the dictionary of the Kuromoji the desktop reader cuts Japanese with."""
    if not _mecab:
        try:
            import MeCab
            import ipadic
        except ImportError:
            sys.exit("Japanese courses need MeCab: run the checker with a Python that has mecab-python3 and ipadic installed")
        _mecab.append(MeCab.Tagger(ipadic.MECAB_ARGS))
    return _mecab[0]


# What a name the checker has matched is left as, so the text around it is cut as it would be around the name.
JA_NAME = "鈴木"
# A number written as one word with its counter (一つ, 三時, 十二月).
JA_NUMBER = re.compile(r"[一二三四五六七八九十百千万〇零]+(?:つ|時|月|日|年|人|歳|回|個|本|枚|匹|分|円|階|週間|か月|ヶ月|番|度|台|冊|杯)?")
# The particles that join a verb to the one helping it (住んでいる, 食べてしまう), and -たり, as KuromojiBoundaries has them.
JA_JOINING = {"て", "で", "ちゃ", "じゃ", "たり", "だり"}


def ja_continues(pos, detail, surface, previous):
    """KuromojiBoundaries.continues: whether a piece belongs to the word before it."""
    if previous is None or previous == "記号":
        return False
    after_inflecting = previous in ("動詞", "形容詞", "助動詞")
    if pos == "助動詞":
        return after_inflecting
    if pos == "動詞" and detail in ("非自立", "接尾"):
        return after_inflecting or (detail == "接尾" and previous == "名詞")
    if pos == "形容詞" and detail in ("非自立", "接尾"):
        return after_inflecting
    if pos == "名詞" and detail == "接尾":
        return previous == "名詞"
    if pos == "助詞" and detail in ("接続助詞", "並立助詞") and surface in JA_JOINING:
        return after_inflecting
    return False


def japanese_tokens(text, ranks):
    """
    Japanese words as the desktop reader cuts them: MeCab's pieces joined into words as
    KuromojiBoundaries joins them (食べ・まし・た is 食べました), and within a word the longest run of
    pieces the list knows, a verb or adjective with what follows it read as its dictionary form, as the
    reader looks 食べました up as 食べる. Each word is given as the form the list ranks: 食べる for
    食べました. A number in kanji with its counter (三人, 五つ) is [KNOWN], as digits are not words.
    """
    out = []
    node = _tagger().parseToNode(text)
    pieces = []
    while node:
        if node.surface:
            f = node.feature.split(",")
            pieces.append((node.surface, f[0], f[1], f[2], f[6] if len(f) > 6 and f[6] != "*" else node.surface))
        node = node.next
    position = {id(piece): n for n, piece in enumerate(pieces)}
    # Words: runs of pieces, each joined to the one before as the reader joins them.
    words, previous = [], None
    for piece in pieces:
        surface, pos, detail = piece[0], piece[1], piece[2]
        if words and ja_continues(pos, detail, surface, previous):
            words[-1].append(piece)
        else:
            words.append([piece])
        previous = "動詞" if words[-1][-1] is piece and len(words[-1]) > 1 and pos == "助詞" else pos
    for word in words:
        i = 0
        while i < len(word):
            head = word[i]
            if head[1] == "記号" or not re.search(r"[^\W\d_]", head[0]):
                i += 1
                continue
            # さん, ちゃん, 様 and 君 right after a name go with the name (not 君 after 「マキさん！」).
            before = pieces[position[id(head)] - 1] if position[id(head)] else None
            if head[2] == "接尾" and head[3] == "人名" and before and (before[0] == JA_NAME or before[3] == "人名"):
                out.append(KNOWN)
                i += 1
                continue
            if head[0] == JA_NAME:
                i += 1
                continue
            if head[2] == "数" and head[0] != "何":
                # A number and the counters after it.
                j = i + 1
                while j < len(word) and (word[j][2] == "数" or word[j][3] == "助数詞"):
                    j += 1
                out.append(KNOWN)
                i = j
                continue
            end, lemma = i + 1, head[4]
            whole = "".join(p[0] for p in word[i:])
            if head[1] in ("動詞", "形容詞", "助動詞") and (head[4] in ranks or whole in ranks):
                end = len(word)
                # The commoner of the dictionary form and the word as written (ください is 下さい, not 下さる).
                lemma = min((x for x in (head[4], whole) if x in ranks), key=ranks.get)
            else:
                for j in range(len(word), i, -1):
                    if "".join(p[0] for p in word[i:j]) in ranks:
                        end, lemma = j, "".join(p[0] for p in word[i:j])
                        break
            written = "".join(p[0] for p in word[i:end])
            # Grammar the list lacks (によって, という, らしい, the ん of のだ) is grammar, never an outside word.
            unlisted = lemma not in ranks and head[0] not in ranks
            if JA_NUMBER.fullmatch(written) or unlisted and (head[1] in ("助詞", "助動詞") or head[0] == "ん" and head[2] == "非自立"):
                out.append(KNOWN)
            else:
                out.append(lemma if lemma in ranks or head[0] not in ranks else head[0])
            i = end
    return out


# The Georgian reader's words are runs of Georgian letters: a hyphen (ერთ-ერთი, 2020-ში), an apostrophe or a Latin letter ends one.
GEORGIAN_WORD = re.compile("[\u10a0-\u10ff\u2d00-\u2d2f\u1c90-\u1cbf]+")
# A Georgian name takes the case endings and the postpositions written onto them (ნინომ, ნინოსთან, თბილისში, ლევანმა,
# ბათუმიდან, ნინოც, თბილისსა), after the name or the name without its nominative -ი.
GEORGIAN_NAME_ENDING = re.compile("(?:მა|მ|ს|ის|ით|თ|ად|დ|ო|ა|ე|ი)?(?:ში|ზე|თან|თვის|კენ|გან|იდან|დან|ამდე|მდე)?(?:ა?ც|ვე|ა)?")


def georgian_name(word, names):
    """Whether a Georgian word is a name of [names] with its endings."""
    for name in names:
        for stem in (name, name[:-1] if name.endswith("ი") else None):
            if stem and len(word) > len(stem) and word.startswith(stem) and GEORGIAN_NAME_ENDING.fullmatch(word, len(stem)):
                return True
    return False


# The case endings a Basque name takes, written onto it (Mikelek, Aneri, Bilbora, Gasteizetik, Donostiako, Mikelekin).
BASQUE_NAME_ENDINGS = frozenset((
    # After a vowel (Ane, Bilbo, Donostia).
    "k ri ren rena rekin rentzat rengatik rengana rengandik rengan n ra tik ko koa koak raino rantz rako z gatik "
    # After a consonant (Mikel, Gasteiz).
    "ek i en ena ekin entzat engatik engana engandik engan era etik eko ekoa ekoak eraino erantz erako ez egatik"
).split())


def basque_name(word, names):
    """Whether a word the list lacks is a name in `names` with a case ending (Mikelek, Bilbon, Gasteizera), a name in -r
    doubling it (Oierrek, Xabierren)."""
    for name in names:
        rest = word[len(name):] if len(name) > 2 and word.startswith(name) else None
        if rest is not None and (rest in BASQUE_NAME_ENDINGS or name.endswith("r") and rest[:1] == "r" and rest[1:] in BASQUE_NAME_ENDINGS):
            return True
    return False


SOMALI_WORD = re.compile(r"[A-Za-z']+")


def tokens(text, code=None, ranks=None, names=frozenset(), verbs=None, heads=None):
    if code == "ka":
        return GEORGIAN_WORD.findall(text)
    if code == "th":
        return [word for word, _, _ in thai_spans(text)]
    if code == "lo":
        return [word for word, _, _ in lao_spans(text)]
    if code == "km":
        return [word for word, _, _ in khmer_spans(text)]
    if code == "my":
        return [word for word, _, _ in burmese_spans(text)]
    if code == "ja":
        return japanese_tokens(text, ranks)
    if code == "zh":
        return chinese_tokens(text, ranks)
    if code == "fr":
        return french_tokens(text, ranks)
    if code == "ca":
        return catalan_tokens(text, ranks)
    if code == "es":
        return spanish_tokens(text, ranks, names, verbs)
    if code == "gl":
        return galician_tokens(text, ranks, names, verbs)
    if code in ("ru", "uk", "hu", "be"):
        return russian_tokens(text)
    if code == "it":
        return italian_tokens(text, ranks, names, verbs, heads)
    if code == "nl":
        return dutch_tokens(text)
    if code in ("da", "no", "sv", "el"):
        return danish_tokens(text, ranks)
    if code == "tr":
        return turkish_tokens(text)
    # Azerbaijani words as the reader reads them: lowercased the Turkish way, an apostrophe inside a word (Qur'an) kept.
    if code == "az":
        return [azerbaijani_lower(word) for word in WORD.findall(text.replace("’", "'"))]
    # Uzbek words as the reader reads them (UzbekParser): oʻ, gʻ and the tutuq belgisi kept inside a word however they are
    # typed (o'zbek, ma’no), a hyphen between words.
    if code == "uz":
        return [word.lower() for word in frequency_uzbek.words(text)]
    if code == "ko":
        return korean_tokens(text, ranks, names, heads)
    if code == "ar":
        return arabic_tokens(text, ranks, names)
    if code == "he":
        return hebrew_tokens(text, ranks, names)
    # Malay is read as Indonesian is: the same reader, clitics and reduplication.
    if code in ("id", "ms"):
        return indonesian_tokens(text, ranks, heads, names)
    if code == "tl":
        return tagalog_tokens(text, ranks, names)
    if code == "ga":
        return irish_tokens(text, ranks, names)
    if code == "cy":
        return welsh_tokens(text, ranks, names)
    if code == "gd":
        return gaelic_tokens(text, ranks, names)
    if code == "kw":
        return cornish_tokens(text, ranks, names)
    if code == "gv":
        return manx_tokens(text)
    if code == "br":
        return breton_tokens(text, ranks, names)
    if code == "mt":
        return maltese_tokens(text)
    if code == "af":
        return AFRIKAANS_WORD.findall(text.translate(AFRIKAANS_APOSTROPHES))
    # Hausa words as the reader cuts them: an apostrophe inside a word (sa'a, k'asa) and one before b, d or y ('yan) is part
    # of it, one at its edges otherwise a quotation mark.
    if code == "ha":
        return frequency_hausa.WORD.findall(text.translate(frequency_hausa.APOSTROPHES))
    # Yoruba words keep their combining tone marks inside them (ẹ́ is ẹ and an acute); a hyphen or an apostrophe parts them.
    if code == "yo":
        return frequency_yoruba.WORD.findall(frequency_yoruba.yoruba_standard(text))
    if code in FINNIC:
        return finnic_tokens(text, code)
    if code == "hi":
        return HINDI_WORD.findall(text)
    if code == "pa":
        return PUNJABI_WORD.findall(text)
    if code == "yi":
        return YIDDISH_WORD.findall(text.translate(YIDDISH_APOSTROPHES))
    if code == "kn":
        return KANNADA_WORD.findall(text)
    if code == "ta":
        return TAMIL_WORD.findall(text)
    if code == "zu":
        return ZULU_WORD.findall(text)
    if code == "bn":
        return BENGALI_WORD.findall(text)
    if code == "te":
        return TELUGU_WORD.findall(text)
    if code == "ne":
        return NEPALI_WORD.findall(text)
    if code == "gu":
        return GUJARATI_WORD.findall(text)
    if code == "si":
        return SINHALA_WORD.findall(text.replace("\u200c", ""))
    if code == "mr":
        return MARATHI_WORD.findall(text)
    # Amharic words as the reader cuts them (its wordCharacters and exceptionsSplitSentences in AddedLanguages.kt): runs
    # of Ethiopic letters, cut at the word space ፡ and the other Ethiopic marks; one written in Ethiopic digits is a number.
    if code == "am":
        return [w for w in frequency_amharic.reader_words(text) if not frequency_amharic.DIGIT.search(w)]
    # The non-joiner stays inside a Persian word (می‌روم, کتاب‌ها), as it does in the reader; a mark is no break in one.
    if code == "fa":
        return PERSIAN_WORD.findall(frequency_persian.persian_fold(text))
    if code == "ur":
        return URDU_WORD.findall(frequency_urdu.urdu_fold(text))
    # A Pashto word: a run of the reader's word characters for Pashto (AddedLanguages), folded after it is cut.
    if code == "ps":
        return [f for f in map(frequency_pashto.pashto_fold, frequency_pashto.READER_WORD.findall(text)) if f]
    # Somali words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Latin letters and the apostrophe of the
    # glottal stop, inside a word or at its end (su'aal, lo'), with ’ ‘ ´ ` read as it; a hyphen or a digit ends a word (2024-ka).
    if code == "so":
        return SOMALI_WORD.findall(text.translate(frequency_somali.APOSTROPHES))
    if code == "hy":
        text = text.translate(ARMENIAN_WORD_MARKS)
    # The reader cuts Albanian at an apostrophe, which is no letter of its words: s'kam is s + kam, t'i is t + i.
    if code == "sq":
        text = re.sub(r"['’]", " ", text)
    out = []
    for match in WORD.finditer(text):
        out.extend(part for part in re.split(r"-", match.group(0)) if part)
    return out


# Dutch writes some short words with an apostrophe in front: 's ochtends (des), 't (het), 'n (een),
# 'k (ik), 'm (hem). They count as the words they stand for; an apostrophe inside a word (auto's,
# zo'n, m'n) keeps the word whole, as the list has it.
DUTCH_WORD = re.compile(r"(?<![^\W\d_])['’](?:s|t|n|k|m)(?![^\W\d_])|[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
DUTCH_CLITICS = {"'s": "des", "'t": "het", "'n": "een", "'k": "ik", "'m": "hem"}


def dutch_tokens(text):
    out = []
    for match in DUTCH_WORD.finditer(text):
        word = match.group(0).replace("’", "'")
        clitic = DUTCH_CLITICS.get(word.lower())
        if clitic:
            out.append(clitic)
            continue
        out.extend(part for part in word.split("-") if part)
    return out


# A Danish, Norwegian or Swedish word joined by a hyphen stays whole when the list has it whole (e-mail, id-kort, p-plads);
# otherwise its parts count apart.
DANISH_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)


def danish_tokens(text, ranks):
    out = []
    for match in DANISH_WORD.finditer(text):
        word = match.group(0)
        if "-" in word and word.lower() not in ranks:
            out.extend(part for part in word.split("-") if part)
        else:
            out.append(word)
    return out


GREEK_ELIDED = {"σ": "σε", "τ": "το", "μ": "με", "απ": "από", "γι": "για", "ν": "να", "θ": "θα"}
GREEK_ELISION = re.compile(r"(?<![^\W\d_])(σ|τ|μ|απ|γι|ν|θ)['’](?=\s*[^\W\d_])", re.IGNORECASE)


ORDINAL_ENDINGS = {"e", "er", "re", "ère", "es", "ers", "res", "ème", "èmes", "nd", "nde", "nds", "ndes"}
FRENCH_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)


def french_tokens(text, ranks):
    """
    French words as the reader counts them, split at hyphens and apostrophes (l'homme is l +
    homme, est-ce is est + ce), except the words the list has whole (aujourd'hui, jusqu'à,
    quelqu'un, week-end), which a learner knows as one word.
    """
    out = []
    for match in FRENCH_WORD.finditer(text):
        word = match.group(0).replace("’", "'")
        # The ending of an ordinal (20e, 1er, 2nde) belongs to its number, which is not counted.
        if match.start() > 0 and text[match.start() - 1].isdigit() and word.lower() in ORDINAL_ENDINGS:
            continue
        if word.lower() in ranks:
            out.append(word)
            continue
        for part in word.split("-"):
            # Elided words come off the front one at a time, so d'aujourd'hui is d + aujourd'hui.
            while part and part.lower() not in ranks and "'" in part:
                elided, _, part = part.partition("'")
                if elided:
                    out.append(elided)
            if part:
                out.extend([part] if part.lower() in ranks else [piece for piece in part.split("'") if piece])
    return out


# The endings of Catalan ordinals written with digits (1r, 2n, 3a, 4t, 5è, 1rs).
CATALAN_ORDINAL_ENDINGS = {"r", "n", "t", "è", "a", "s", "rs", "ns", "ts", "es"}
CATALAN_WORD = re.compile(r"[^\W\d_]+(?:['’·-][^\W\d_]+)*", re.UNICODE)
# The conjunction i ("and") is missing from the list (the ca-en pack has no entry for it): it counts as known.
CATALAN_UNLISTED = {"i"}


def catalan_tokens(text, ranks):
    """
    Catalan words as the list counts them. As the reader does, a word is split at hyphens (dona-m'ho is
    dona + m'ho, anar-se'n is anar + se'n) and the punt volat stays inside it (col·legi); the elided
    pronouns and articles come off at the apostrophe on either side (l'home is l + home, s'aixeca is
    s + aixeca, se'n is se + n, porta'l is porta + l), except the few forms the list has whole (adona't).
    """
    out = []
    for match in CATALAN_WORD.finditer(text.replace("ŀl", "l·l").replace("Ŀl", "L·l")):
        word = match.group(0).replace("’", "'")
        if match.start() > 0 and text[match.start() - 1].isdigit() and word.lower() in CATALAN_ORDINAL_ENDINGS:
            continue
        for part in word.split("-"):
            if part.lower() in ranks or "'" not in part:
                out.extend([part] if part else [])
            else:
                out.extend(piece for piece in part.split("'") if piece)
    return out


ROMAN = re.compile(r"(?=[IVXLC])M{0,3}(C[MD]|D?C{0,3})(X[CL]|L?X{0,3})(I[XV]|V?I{0,3})")

def russian_tokens(text):
    """
    Russian words, split at hyphens; the ending of an ordinal glued to its digits (5-го, 20-м) is not a word. So for
    Hungarian, whose endings follow digits after a hyphen (7-kor, 2010-ben).
    """
    out = []
    for match in WORD.finditer(text):
        start = match.start()
        if start >= 2 and text[start - 1] == "-" and text[start - 2].isdigit():
            continue
        out.append(match.group(0))
    return out


def russian_name_forms(names):
    """
    The case forms of Russian names, from their regular declension: Анна, Анны, Анне, Анну, Анной;
    Иван, Ивана, Ивану, Иваном, Иване; Игорь, Игоря, Игорю, Игорем, Игоре; Мария, Марии, Марию,
    Марией. A name of several words or with a hyphen (Нижний Новгород, Санкт-Петербург) gives
    the forms of each part. A name whose stem changes (Лев, Пётр, Любовь) is listed by its stems.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower().replace("ё", "е")):
            if not part:
                continue
            forms.add(part)
            stem, last = part[:-1], part[-1]
            if last == "а":
                forms.update(stem + e for e in ("ы", "и", "е", "у", "ой", "ою"))
                if stem[-1:] in "жшщч":
                    forms.update(stem + e for e in ("ей", "ею"))
            elif last == "я":
                if part.endswith("ия"):
                    forms.update(stem + e for e in ("и", "ю", "ей"))
                else:
                    forms.update(stem + e for e in ("и", "е", "ю", "ей", "ею"))
            elif last in "ьй":
                forms.update(stem + e for e in ("я", "ю", "ем", "е", "и", "ью"))
            elif last not in "оеиыуюэ":
                forms.update(part + e for e in ("а", "у", "ом", "е", "ем"))
    return forms


def mongolian_name_forms(names):
    """The case forms of Mongolian names, by the list builder's paradigms (Дорж, Доржийн, Доржид, Доржоос, Доржтой)."""
    import frequency_mongolian
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if part:
                forms.add(part)
                forms.update(frequency_mongolian.noun_forms(part))
    return forms


def kazakh_name_forms(names):
    """The case and possessive forms of Kazakh names, by the list builder's paradigms (Асқар, Асқардың, Алматыда, Айгүлге)."""
    import frequency_kazakh
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if part:
                forms.add(part)
                forms.update(frequency_kazakh.noun_forms(part))
    return forms


def marathi_name_stems(name):
    """A Marathi name's stems the endings go on: itself (मीराला, राहुलचा), its oblique (पुण्यात of पुणे, नाशिकाला) and its
    honorific plural (रामभाऊंनी, गौरींना, रावांच्या)."""
    stems = {name, name + ("ं" if frequency_marathi.vowel_final(name) else "ां")}
    if name[-1] == "ा":
        stems |= {name[:-1] + "े", name[:-1] + "्या"}
    elif name[-1] == "े":
        stems.add(name[:-1] + "्या")
    elif not frequency_marathi.vowel_final(name):
        stems.add(name + "ा")
    return stems


# The stems of the Marathi list's words (frequency_marathi.checker_stems), by the list they are of.
marathi_stems = {}


def marathi_name_forms(names):
    """A Marathi name's forms, and each part's of a name of several words: its stems with the cases, postpositions and clitics."""
    out = set()
    for name in names:
        for part in name.split():
            for stem in marathi_name_stems(part):
                out |= frequency_marathi.with_clitics({stem} | {stem + t for t in frequency_marathi.OBLIQUE_TAILS})
    return out


def uzbek_name_forms(names):
    """The case and possessive forms of Uzbek names, by the list builder's paradigms (Dilnoza, Dilnozaga, Toshkentda)."""
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", frequency_uzbek.normalise(name).lower()):
            if part:
                for form in frequency_uzbek.noun_forms(part) | {part}:
                    forms.add(form)
                    forms.update(frequency_uzbek.with_clitics(form))
    return forms


def armenian_name_forms(names):
    """
    The case forms of Armenian names, from their regular declension, with the article: Արամ, Արամը, Արամն, Արամի, Արամին,
    Արամից, Արամով, Արամում, Արամենց, Արամենցից; Աննա, Աննան, Աննայի, Աննային, Աննայից, Աննայով; Անի, Անին, Անիի, Անիից; Երևանում.
    A name of several words gives the forms of each part.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", fold("hy", name.lower().translate(ARMENIAN_WORD_MARKS))):
            if not part:
                continue
            forms.add(part)
            if part[-1] in "աո":
                forms.update(part + e for e in ("ն", "յի", "յին", "յից", "յով", "յում", "յենց"))
            elif part[-1] in "եէիու":
                forms.update(part + e for e in ("ն", "ի", "ին", "ից", "ով", "ում", "ենց"))
            else:
                forms.update(part + e for e in ("ը", "ն", "ի", "ին", "ից", "ով", "ում", "ենց"))
            # And the family's, which takes the case endings itself: Արամենցից, Նինոյենցի.
            forms.update(f + e for f in list(forms) if f.endswith("ենց") for e in ("ի", "ից"))
    return forms


UKRAINIAN_SOFTENED = {"г": "з", "к": "ц", "х": "с"}


def ukrainian_name_forms(names):
    """
    The case forms of Ukrainian names, the vocative too, from their regular declension: Оксана, Оксани,
    Оксані, Оксану, Оксаною, Оксано (Ольга, Ользі; Саша, Сашею); Марія, Марії, Марією, Маріє; Таня, Тані,
    Танею, Таню; Іван, Івана, Іванові, Іваном, Іване; Ігор, Ігоря, Ігореві, Ігорем, Ігорю; Андрій, Андрія,
    Андрієві, Андрієм, Андрію; Петро, Петра, Петрові, Петре; Карпати, Карпат, Карпатах; Біла Церква, Білої
    Церкви; Кривий, Кривого. A name in -ів or -їв (Львів, Харків, Київ) also gives its stem in -ов-/-єв-
    (Львова, Києва). A name of several words or with a hyphen gives the forms of each part. A name whose
    stem changes otherwise (Ірпінь, Ірпеня; Ріг, Рогу) is listed by its stems.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", fold("uk", name.lower())):
            if not part:
                continue
            forms.add(part)
            stem, last = part[:-1], part[-1]
            if part.endswith("ий"):
                forms.update(part[:-2] + e for e in ("ого", "ому", "им", "ім"))
            elif last == "а":
                forms.update(stem + e for e in ("и", "і", "у", "ою", "о", "ої", "ій"))
                if stem[-1:] and stem[-1] in "жчшщ":
                    forms.add(stem + "ею")
                if stem[-1:] in UKRAINIAN_SOFTENED:
                    forms.add(stem[:-1] + UKRAINIAN_SOFTENED[stem[-1]] + "і")
            elif last == "я":
                if stem[-1:] and stem[-1] in "аеєиіїоуюя'":
                    forms.update(stem + e for e in ("ї", "ю", "єю", "є"))
                else:
                    forms.update(stem + e for e in ("і", "ю", "ею", "е"))
            elif last == "й":
                forms.update(stem + e for e in ("я", "ю", "єві", "єм", "ї"))
            elif last == "ь":
                forms.update(stem + e for e in ("я", "ю", "еві", "ем", "і"))
            elif last == "о":
                forms.update(stem + e for e in ("а", "у", "ові", "ом", "е", "і"))
            elif last == "и":
                forms.update(stem + e for e in ("", "ах", "ам", "ами"))
            elif last not in "еєіїую'":
                forms.update(part + e for e in ("а", "у", "ові", "ом", "і", "е", "я", "ю", "еві", "ем"))
                if part.endswith(("ів", "їв")):
                    short = part[:-2] + ("о" if part[-2] == "і" else "є") + "в"
                    forms.update(short + e for e in ("а", "у", "ові", "ом", "і", "е"))
    forms.discard("")
    return forms


BELARUSIAN_SOFTENED = {"г": "з", "к": "ц", "х": "с", "д": "дз", "т": "ц"}
BELARUSIAN_HARDENED = "жшчрц"


def belarusian_name_forms(names):
    """
    The case forms of Belarusian names, the vocative too, from their regular declension: Ганна, Ганны, Ганне, Ганну,
    Ганнай, Ганнаю (Вольга, Вольгі, Вользе; Наташа, Наташы, Наташай; Ліда, Лідзе); Алеся, Алесі, Алесю, Алесяй; Марыя,
    Марыі, Марыю, Марыяй; Іван, Івана, Івану, Іванам, Іване (Брэст, у Брэсце); Андрэй, Андрэя, Андрэю, Андрэем, Андрэі;
    Міхась, Міхася, Міхасю, Міхасём; Гомель, Гомелі; Гродна, Гроднам; Магілёў, Магілёва, Магілёве; Баранавічы,
    Баранавічах. A name of several words or with a hyphen gives the forms of each part. A name whose stem changes
    otherwise (Пётр, Пятра; Навагрудак, Навагрудка) is listed by its stems.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", fold("be", name.lower())):
            if not part:
                continue
            forms.add(part)
            stem, last = part[:-1], part[-1]
            if part.endswith(("ы", "і")) and len(part) > 3:
                forms.update(stem + e for e in ("аў", "ах", "ам", "амі"))
            elif last == "а":
                hard = stem[-1:] in BELARUSIAN_HARDENED or stem.endswith("дж")
                forms.update(stem + e for e in ("у", "ай", "аю", "ам", "о"))
                forms.update(stem + e for e in (("ы",) if hard else ("і", "е") if stem[-1:] in "гкх" else ("ы", "е")))
                soft = next((s for s in ("ст", "д", "т", "г", "к", "х") if stem.endswith(s)), None)
                if soft:
                    forms.add(stem[:-len(soft)] + ("сц" if soft == "ст" else BELARUSIAN_SOFTENED[soft]) + "е")
            elif last == "я":
                forms.update(stem + e for e in ("і", "ю", "яй", "яю", "ям", "е"))
            elif last == "й":
                forms.update(stem + e for e in ("я", "ю", "ем", "ём", "і", "ям"))
            elif last == "ь":
                forms.update(stem + e for e in ("я", "ю", "ем", "ём", "і", "ям"))
            elif last == "ў":
                forms.update(stem + "в" + e for e in ("а", "у", "ам", "е", "ы"))
            elif last == "о":
                forms.update(stem + e for e in ("а", "у", "ам", "е"))
            elif last not in "аеёіоуыэюя'":
                forms.update(part + e for e in ("а", "у", "ам", "е", "ы", "і", "ам"))
                soft = next((s for s in ("ст", "д", "т") if part.endswith(s)), None)
                if soft:
                    forms.add(part[:-len(soft)] + ("сц" if soft == "ст" else BELARUSIAN_SOFTENED[soft]) + "е")
    forms.discard("")
    return forms


def croatian_serbianisms(code="hr"):
    """
    The ekavian spellings and Serbian words a Croatian lesson must not use, with the word to write instead; for
    Bosnian, which shares Serbian's words but is ijekavian too, the ekavian spellings alone.
    """
    path = os.path.join(ROOT, "tools", "courses", code, "serbian_forms.tsv" if code == "hr" else "ekavian_forms.tsv")
    found = {}
    for line in open(path, encoding="utf-8") if os.path.exists(path) else ():
        if line.strip() and not line.startswith("#"):
            form, _, word = line.rstrip("\n").partition("\t")
            found[form] = word
    return found


CROATIAN_FUTURE = ("ćemo", "ćete", "ćeš", "ću", "će")


def croatian_joined_future(word, words):
    """Croatian writing of a future Serbian writes joined (radiću, videćemo): radit ću, vidjet ćemo; or None."""
    for ending in CROATIAN_FUTURE:
        stem = word[:-len(ending)]
        if word.endswith(ending) and len(stem) > 1 and word != "biće" and word not in words and stem + "ti" in words:
            return f"{stem}t {ending}"
    return None


def serbian_name_forms(names):
    """
    The case forms of Serbian names, from their regular declension: Ana, Ane, Ani, Anu, Anom; Marko,
    Marka, Marku, Markom; Jovan, Jovana, Jovanu, Jovanom, Jovane; Petrović, Petrovića, Petroviću;
    Niš, Niša, Nišu; Novi Sad, Novog Sada, Novom Sadu. A name whose vowel drops (Petar, Kragujevac, Čačak) also
    gives the short stem (Petra, Kragujevca, Čačka). A name of several words or with a hyphen gives the
    forms of each part.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if not part:
                continue
            forms.add(part)
            stem, last = part[:-1], part[-1]
            if last == "a":
                # Ana, Ane, Ani, Anu, Anom, and the adjective-like Fruška gora: Fruškoj gori; Ana's: Anin, Anina.
                forms.update(stem + e for e in ("e", "i", "u", "o", "om", "oj", "im", "in", "ina", "ino", "ine", "inu", "inim", "inoj", "ini"))
            elif last == "o":
                forms.update(stem + e for e in ("a", "u", "om", "o"))
            elif last == "e":
                forms.update(stem + e for e in ("a", "u", "em"))
            elif last == "i":
                forms.update(stem + e for e in ("og", "om", "oj", "im", "ih", "a", "e", "u", "i"))
            elif last not in "uy":
                forms.update(part + e for e in ("a", "u", "om", "em", "e", "i", "ov", "ova", "ovo", "ove", "ovu", "ovom", "ovoj", "ovi", "ovim"))
                if len(part) > 4 and part.endswith(("ac", "ak", "ar", "ec", "ek")):
                    short = part[:-2] + part[-1]
                    forms.update(short + e for e in ("a", "u", "om", "em", "e", "i"))
    return forms


def slovene_name_forms(names):
    """
    The case forms of Slovene names, from their regular declension, and the possessive adjectives made from them: Ana,
    Ane, Ani, Ano, Anin, Anina; Peter, Petra, Petru, Petrom, Petrov; Matej, Mateja, Matejem, Matejev; Marko, Marka,
    Marku, Markom; Jože, Jožeta, Jožetu; Celje, Celja, Celju, Celjem; Jesenice, Jesenic, Jesenicah; Bled, Bledu. A name
    whose e drops (Peter, Gradec) also gives the short stem (Petra, Gradca); one in -r its forms with j too (Gregorja,
    Gregorjev); one in -a a masculine possessive too (Žigov), and one in -ca its possessive with č (Mojčin). A name of
    several words or with a hyphen gives the forms of each part (Nova Gorica, Novi Gorici).
    """
    possessive = ("", "a", "o", "e", "i", "ega", "emu", "em", "im", "ih", "imi", "ima")
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if not part:
                continue
            forms.add(part)
            stem, last = part[:-1], part[-1]
            if last == "a":
                forms.update(stem + e for e in ("e", "i", "o", "ama", "ah", "am", "ami", "ega", "emu", "em", "im", "ih", "imi"))
                forms.update(stem + "in" + e for e in possessive)
                forms.update(stem + "ov" + e for e in possessive)
                if stem.endswith("c"):
                    forms.update(stem[:-1] + "čin" + e for e in possessive)
            elif last == "o":
                forms.update(stem + e for e in ("a", "u", "om", "i", "ov", "e", "ih"))
                forms.update(stem + "ov" + e for e in possessive)
            elif last == "e":
                forms.update(stem + e for e in ("a", "u", "em", "ih", "ah", "am", "ami", "i"))
                forms.update(part + e for e in ("ta", "tu", "tom", "tov"))
                forms.update(part + "tov" + e for e in possessive)
                if part.endswith("ice"):
                    forms.update(part[:-1] + e for e in ("", "ah", "am", "ami"))
            elif last == "i":
                forms.update(stem + e for e in ("ega", "emu", "em", "im", "ih", "a", "e", "o"))
            else:
                soft = last in "cčšžj"
                forms.update(part + e for e in ("a", "u", "om", "em", "i", "e", "ov", "ev", "ih", "ah", "ama"))
                forms.update(part + ("ev" if soft else "ov") + e for e in possessive)
                if last == "r":
                    forms.update(part + "j" + e for e in ("a", "u", "em", "i", "e", "ev", "ih"))
                    forms.update(part + "jev" + e for e in possessive)
                if len(part) > 3 and part[-2] == "e" and last in "crklnm" and part[-3] not in "aeiou":
                    short = part[:-2] + last
                    forms.update(short + e for e in ("a", "u", "om", "em", "i", "e", "ov", "ev", "ih"))
                    forms.update(short + ("ev" if last == "c" else "ov") + e for e in possessive)
    return forms


def _is_umlaut(stem):
    """An Icelandic stem with its last a made ö, as the u of an ending makes it (Anna, Önnu; Katla, Kötlu)."""
    i = stem.rfind("a")
    return stem[:i] + "ö" + stem[i + 1:] if i >= 0 else stem


def icelandic_name_forms(names):
    """
    The case forms of Icelandic names, from their regular declension: Jón, Jóni, Jóns; Guðrún, Guðrúnu, Guðrúnar;
    Reykjavík, Reykjavíkur; Sigurður, Sigurð, Sigurði, Sigurðar; Noregur, Noregi, Noregs; Pétur, Pétri; Anna, Önnu;
    Bjarni, Bjarna; Akureyri, Akureyrar; Páll, Pál, Páls; Steinunn, Steinunni, Steinunnar; Þórir, Þóris; Egilsstaðir,
    Egilsstöðum; Hrísey, Hríseyjar; Vestmannaeyjar, Vestmannaeyjum; Jónsdóttir, Jónsdóttur; Jónsson, Jónssyni. A name
    of several words or with a hyphen gives the forms of each part. A name whose stem changes more (Hafnarfjörður,
    Hafnarfirði; Danmörk, Danmerkur) is listed by its forms.
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if not part:
                continue
            forms.add(part)
            if part.endswith("dóttir"):
                forms.add(part[:-2] + "ur")
            elif part.endswith("son"):
                forms.update((part[:-3] + "syni", part + "ar"))
            elif part.endswith("ur"):
                stem = part[:-2]
                forms.update(stem + e for e in ("", "i", "ar", "s", "ri"))
                forms.add(part + "s")
            elif part.endswith("ir"):
                stem = part[:-2]
                forms.update(stem + e for e in ("i", "is", "a", "um"))
                forms.add(_is_umlaut(stem) + "um")
            elif part.endswith("ey"):
                forms.update(part + e for e in ("ju", "jar"))
            elif part.endswith("i"):
                forms.update(part[:-1] + e for e in ("a", "ar"))
            elif part.endswith("a"):
                stem = part[:-1]
                forms.update((stem + "u", _is_umlaut(stem) + "u"))
            else:
                forms.update(part + e for e in ("i", "s", "u", "ar", "ur"))
                if part.endswith(("ll", "nn")):
                    forms.update(part[:-1] + e for e in ("", "i", "s"))
                if part.endswith("ar"):
                    forms.update(part[:-2] + e for e in ("um", "a"))
    return forms


def latin_name_forms(names):
    """
    The case forms of Latin names, from their regular declension: Marcus, Marci, Marco, Marcum, Marce; Iulius, Iuli,
    Iulii; Iulia, Iuliae, Iuliam; Thomas, Thomae, Thomam; Londinium, Londinii, Londinio; Neapolis, Neapolim, Neapoli;
    Athenae, Athenas, Athenis; Delphi, Delphos, Delphis; Olisipo, Olisiponis, Carthago, Carthaginis; Alexander, Alexandri; Felix, Felicis; a name
    ending in another consonant as the third declension has it (David, Davidis, Davidem).
    """
    forms = set()
    for name in names:
        for part in re.split(r"[\s-]+", name.lower()):
            if not part:
                continue
            forms.add(part)
            if part.endswith("us"):
                stem = part[:-2]
                forms.update(stem + e for e in ("i", "o", "um", "e"))
                if stem.endswith("i"):
                    forms.add(stem)
            elif part.endswith("as"):
                forms.update(part[:-2] + e for e in ("ae", "am", "a"))
            elif part.endswith("ae"):
                forms.update(part[:-2] + e for e in ("as", "is", "arum"))
            elif part.endswith("a"):
                forms.update(part[:-1] + e for e in ("ae", "am"))
            elif part.endswith("um"):
                forms.update(part[:-2] + e for e in ("i", "o"))
            elif part.endswith(("is", "es")):
                forms.update(part[:-2] + e for e in ("is", "i", "im", "em", "e"))
            elif part.endswith("i"):
                forms.update(part[:-1] + e for e in ("os", "is", "orum"))
            elif part.endswith("o"):
                forms.update(part + e for e in ("nis", "ni", "nem", "ne"))
                forms.update(part[:-1] + e for e in ("inis", "ini", "inem", "ine"))
            elif part.endswith("er"):
                forms.update(part[:-2] + e for e in ("ri", "ro", "rum"))
                forms.update(part + e for e in ("i", "o", "um"))
            elif part.endswith("x"):
                forms.update(part[:-1] + e for e in ("cis", "ci", "cem", "ce", "gis", "gi", "gem", "ge"))
            elif not part.endswith(("e", "u")):
                forms.update(part + e for e in ("is", "i", "em", "e"))
    return forms


# Latin joins the enclitics -que ("and"), -ne (a question) and -ve ("or") to a word: a word the list lacks counts as the
# word before its enclitic (Marcusque, videsne, plusve), a name's too.
LATIN_ENCLITICS = ("que", "ne", "ve")


def latin_word(word, ranks, names, name_forms):
    """A Latin word as the checker counts it: itself when listed, else a name's case form, else the word before its
    enclitic."""
    if word in ranks or word in names:
        return word
    if word in name_forms:
        return "\u0000name"
    for clitic in LATIN_ENCLITICS:
        stem = word[:-len(clitic)]
        if word.endswith(clitic) and len(stem) > 1:
            if stem in ranks or stem in names:
                return stem
            if stem in name_forms:
                return "\u0000name"
    return word


# Object pronouns a Spanish verb can carry at its end, longest first so "les" goes before "le".
SPANISH_CLITICS = ("los", "las", "les", "nos", "os", "lo", "la", "le", "me", "te", "se")
UNACCENTED = str.maketrans("áéíóú", "aeiou")


def spanish_verb_forms(words):
    """Every form of the list's verbs, the words whose headword is an infinitive (arrepentirse too)."""
    return {form for key, (_, _, forms) in words.items() if key.endswith(("ar", "er", "ir", "ír", "arse", "erse", "irse", "írse")) for form in [key] + forms}


def spanish_imperative_infinitives(form):
    """
    The infinitives an imperative (or a usted/ustedes form) may come from: pregunta, pregunte and
    pregunten from preguntar, vive from vivir, and with the stem change undone, cuenta from contar,
    piensa from pensar, pide from pedir.
    """
    bare = form[:-1] if form.endswith("n") else form
    stems = []
    if bare.endswith("a"):
        stems += [bare[:-1] + "ar", bare[:-1] + "er", bare[:-1] + "ir"]
    if bare.endswith("e"):
        stems += [bare[:-1] + "er", bare[:-1] + "ir", bare[:-1] + "ar"]
    out = set(stems)
    for infinitive in stems:
        root, ending = infinitive[:-2], infinitive[-2:]
        for changed, plain in (("ue", "o"), ("ie", "e"), ("i", "e")):
            at = root.rfind(changed)
            if at >= 0:
                out.add(root[:at] + plain + root[at + len(changed):] + ending)
    return out


def spanish_clitics(word, ranks, verbs=None):
    """
    A verb carrying pronouns split into the verb and them, as a learner reads it: levantarse is
    levantar + se, dándoselo is dando + se + lo, dímelo is di + me + lo. The written accent such a
    form needs comes off the verb. None when the word does not split that way.
    """
    lower = word.lower()
    for first in SPANISH_CLITICS:
        if not lower.endswith(first) or len(lower) <= len(first) + 1:
            continue
        rest = lower[: -len(first)]
        for second in ("",) + SPANISH_CLITICS:
            if second and (not rest.endswith(second) or len(rest) <= len(second) + 1):
                continue
            stem = rest[: len(rest) - len(second)] if second else rest
            for candidate in (stem, stem.translate(UNACCENTED)):
                # Only forms of verbs carry pronouns (an infinitive, gerund or imperative), so chiles
                # is not chi + les; without the list's verbs, the ending decides.
                is_verb = candidate in verbs if verbs is not None else candidate.endswith(("ar", "er", "ir", "ndo", "a", "e", "i", "n", "z", "d"))
                # The list may file a verb's imperative as a noun (pregunta), yet with pronouns and
                # its written accent (pregúntales) it can only be the verb's.
                if verbs is not None and not is_verb and any(c in "áéíóú" for c in lower):
                    is_verb = any(infinitive in verbs for infinitive in spanish_imperative_infinitives(candidate))
                # Pronouns after any form but an infinitive call for a written accent (tómate,
                # dímelo), save one pronoun after a one-syllable form (ponte, dime); so an unaccented
                # tomate is the noun, not toma + te.
                # The vosotros imperative takes them unaccented, and drops its d before os: habladlo,
                # sentaos.
                if verbs is not None and not is_verb and first == "os" and not second and candidate + "d" in verbs:
                    is_verb = True
                elif is_verb and not candidate.endswith(("ar", "er", "ir", "ír", "d")) and not any(c in "áéíóú" for c in lower):
                    is_verb = not second and len(re.findall("[aeiouáéíóúü]+", candidate)) == 1
                if candidate in ranks and is_verb:
                    return [candidate] + ([second] if second else []) + [first]
    return None


def spanish_tokens(text, ranks, names=frozenset(), verbs=None):
    """Spanish words split at hyphens, and a verb's attached pronouns counted as words of their own."""
    out = []
    for match in WORD.finditer(text):
        for part in re.split(r"-", match.group(0)):
            if not part:
                continue
            # A name is never a verb with pronouns, though Chile ends like one.
            split = None if part.lower() in ranks or part.lower() in names else spanish_clitics(part, ranks, verbs)
            out.extend(split or [part])
    return out


# The pronouns a Galician verb carries joined to its end (díxolle, chámase, vémonos, fíxeno, facelo, déuno), as the
# RAG norms write them: the indirect and reflexive ones, the direct ones in their three shapes (o; lo after a dropped
# -r or -s: facelo, vémolo; no after a diphthong: déuno, faino) and the contracted pairs (mo, cho, llo, llelo, nolo).
GALICIAN_INDIRECT = ("me", "te", "che", "lle", "lles", "nos", "vos", "se")
GALICIAN_DIRECT = ("o", "a", "os", "as")
GALICIAN_DIRECT_L = ("lo", "la", "los", "las")
GALICIAN_DIRECT_N = ("no", "na", "nos", "nas")
GALICIAN_PAIRS = ("mo", "ma", "mos", "mas", "cho", "cha", "chos", "chas", "llo", "lla", "llos", "llas", "llelo", "llela", "llelos",
                  "llelas", "nolo", "nola", "nolos", "nolas", "volo", "vola", "volos", "volas")
GALICIAN_PRONOUNS = GALICIAN_INDIRECT + GALICIAN_DIRECT + GALICIAN_DIRECT_L + GALICIAN_DIRECT_N + GALICIAN_PAIRS
GALICIAN_ENDINGS = sorted(set(GALICIAN_PRONOUNS) | {"se" + p for p in GALICIAN_PRONOUNS if p != "se"}, key=lambda p: (-len(p), p))
GALICIAN_INFINITIVES = ("ar", "er", "ir", "ír", "ór")
GALICIAN_VOWELS = "aeiouáéíóú"


def galician_verb_forms(words):
    """Every form of the list's verbs, the words whose headword is an infinitive (falar, saír, pór, supor; not por)."""
    return {form for key, (_, _, forms) in words.items()
            if key.endswith(GALICIAN_INFINITIVES) or key.endswith("por") and len(key) > 3 for form in [key] + forms}


def galician_clitics(word, ranks, verbs):
    """
    A verb carrying pronouns split into the verb and them, as a learner reads it: díxolle is dixo + lle, chámase is
    chama + se, vémonos is vemos + nos, facelo is facer + lo, déuno is deu + no, dígollo is digo + llo, fóiselle is
    foi + se + lle. The written accent the joined form needs comes off the verb. None when the word does not split.
    """
    lower = word.lower()
    for ending in GALICIAN_ENDINGS:
        if not lower.endswith(ending) or len(lower) <= len(ending) + 1:
            continue
        stem = lower[: -len(ending)]
        pieces = ["se", ending[2:]] if ending.startswith("se") and ending != "se" else [ending]
        last = pieces[-1]
        diphthong = stem[-1] in "iu" and len(stem) > 1 and stem[-2] in GALICIAN_VOWELS
        bases = [stem, stem.translate(UNACCENTED)]
        candidates = bases
        if last in GALICIAN_DIRECT_L:
            # o after a verb ending in -r or -s is lo, and the -r or -s goes: facelo (facer), vémolo (vemos).
            candidates = [base + end for base in bases for end in ("r", "s")]
        elif last in ("no", "na", "nas") and not diphthong:
            # o after a diphthong is no (déuno, faino); after anything else, no is no pronoun.
            continue
        elif last in GALICIAN_DIRECT and (stem.endswith(("r", "s")) or diphthong):
            # A bare o follows neither -r, -s nor a diphthong: falara is no verb with a.
            continue
        if last == "nos" and stem.endswith(("mo", "mó")):
            # The -s of a first person plural goes before nos: vámonos (vamos), sentémonos (sentemos).
            candidates = candidates + [base + "s" for base in bases]
        for candidate in candidates:
            if candidate in ranks and candidate in verbs:
                return [candidate] + pieces
    return None


def galician_tokens(text, ranks, names=frozenset(), verbs=None):
    """
    Galician words as the list counts them: split at hyphens, and a verb's joined pronouns counted as words of their
    own (díxolle is dixo + lle). The contractions (do, na, ao, á, polo, cun, desta, niso) are forms of their
    preposition in the list and stay whole, as do the joined forms the list has (díxome, síntoo). The º and ª of an
    ordinal (1.º, 2.ª) belong to its number.
    """
    out = []
    for match in WORD.finditer(re.sub(r"(?<=\d)\.?[ºª]", "", text)):
        for part in match.group(0).split("-"):
            if not part:
                continue
            lower = part.lower()
            split = None if lower in ranks or lower in names else galician_clitics(part, ranks, verbs or set())
            out.extend(split or [part])
    return out


# Pronouns an Italian verb can carry at its end: the combined ones (glielo, melo, ce ne) first, then the single ones.
ITALIAN_PRONOUN_PAIRS = {
    first + second: (first_word, second)
    for first, first_word in (("glie", "gli"), ("me", "me"), ("te", "te"), ("se", "se"), ("ce", "ce"), ("ve", "ve"))
    for second in ("lo", "la", "li", "le", "ne")
}
ITALIAN_PRONOUNS = ("mi", "ti", "ci", "vi", "si", "lo", "la", "li", "le", "gli", "ne")
# The short imperatives (da', di', fa', sta', va') double the first letter of the pronoun: dammi, dimmi, fallo, vattene.
ITALIAN_SHORT_IMPERATIVES = ("da", "di", "fa", "sta", "va")


def italian_verb_forms(words):
    """Every form of the list's verbs, the words whose headword is an infinitive (alzarsi too)."""
    return {form for key, (_, _, forms) in words.items() if key.endswith(("are", "ere", "ire", "rre", "arsi", "ersi", "irsi", "rsi")) for form in [key] + forms}


# Pronoun compounds the list files as words of their own beside the real words they resemble (dimmi, fammi, eccolo).
ITALIAN_LISTED_COMPOUNDS = {"dimmi", "fammi", "fallo", "falla", "eccomi", "eccolo", "ditemi", "fatemi", "vattene", "dammi"}


def italian_clitics(word, ranks, verbs=None, listed=False, heads=None):
    """
    A verb carrying pronouns split into the verb and them, as a learner reads it: mangiarlo is
    mangiare + lo, dimmelo is di + me + lo, guardandolo is guardando + lo, eccomi is ecco + mi. The
    infinitive loses its final e (mangiar-lo, por-lo for porre). None when the word does not split
    that way.
    """
    lower = word.lower()
    if listed and lower in ITALIAN_LISTED_COMPOUNDS:
        listed = False
    elif listed and heads is not None and lower not in heads:
        # A form the list files under a verb (parla, under parlare) is that verb's, not pare + la.
        return None
    elif listed:
        # A word the list holds is only taken for verb and pronouns when it is an apocopated infinitive with them
        # (farmi, dirlo, esserci, alzarsi): parola, bene and portale are words.
        pass
    options = [(suffix, pair) for suffix, pair in sorted(ITALIAN_PRONOUN_PAIRS.items(), key=lambda kv: -len(kv[0]))]
    options += [(pronoun, (pronoun,)) for pronoun in sorted(ITALIAN_PRONOUNS, key=lambda p: -len(p))]
    for suffix, pair in options:
        if not lower.endswith(suffix) or len(lower) <= len(suffix) + 1:
            continue
        stem = lower[: -len(suffix)]
        if listed and not (stem.endswith("r") and (stem + "e" in verbs or stem + "re" in verbs)):
            continue
        candidates = [stem, stem + "e", stem + "re"]
        # The short imperatives double the pronoun's first consonant: da + mmi.
        if stem[-1] == suffix[0] and stem[:-1] in ITALIAN_SHORT_IMPERATIVES:
            candidates.append(stem[:-1])
        for candidate in candidates:
            if candidate in ITALIAN_SHORT_IMPERATIVES and candidate != stem:
                return [candidate] + list(pair)
            if candidate in ranks and (candidate in verbs if verbs is not None else candidate.endswith(("are", "ere", "ire", "rre", "ndo", "a", "i", "e", "o"))):
                return [candidate] + list(pair)
            if candidate == "ecco":
                return [candidate] + list(pair)
    return None


def italian_tokens(text, ranks, names=frozenset(), verbs=None, heads=None):
    """
    Italian words as the reader counts them: elisions come off the front (l'amico is l + amico,
    dell'acqua is dell + acqua, c'è is c + è) except the words the list has whole, and a verb's
    attached pronouns are counted as words of their own. The ª and º of an ordinal (1º) are no words.
    """
    out = []
    for token in french_tokens(re.sub(r"(?<=\d)[ºª°]", "", text), ranks):
        lower = token.lower()
        # An elided pair the list holds as a word of its own at a higher rank than its parts (com'è) counts as the parts.
        if "'" in token and lower in ranks:
            parts = [part for part in token.split("'") if part]
            if len(parts) > 1 and all(part.lower() in ranks for part in parts) and ranks[lower] > max(ranks[part.lower()] for part in parts):
                out.extend(parts)
                continue
        split = None if lower in names else italian_clitics(token, ranks, verbs, listed=lower in ranks, heads=heads)
        out.extend(split or [token])
    return out


def turkish_lower(text):
    """Lowercased as Turkish does: I is ı, İ is i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def azerbaijani_lower(text):
    """Lowercased as Azerbaijani does, as Turkish: I is ı, İ is i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


# The endings an Azerbaijani name takes straight on, with no apostrophe (Leylanın, Bakıda, Əliyə, Kamranla, Bakıdakı,
# Bakılı, Leyladır): plural, possessive, case, and the copula.
AZ_NAME_ENDING = re.compile(
    r"(?:l[aə]r)?(?:[ıiuü]?m|[ıiuü]?n|s?[ıiuü]|[ıiuü]?m[ıiuü]z|[ıiuü]?n[ıiuü]z|l[aə]r[ıiuü])?"
    r"(?:n?[ıiuü]n|n?[ıiuü]|y?[aə]|n?[aə]|n?d[aə]|n?d[aə]n|n?d[aə]k[ıi]|y?l[aə]|l[ıiuü])?"
    r"(?:d[ıiuü]r(?:l[aə]r)?|y?d[ıiuü](?:m|n|q|k|n[ıiuü]z|l[aə]r)?|y?[ıiuü]m|s[aə]n|y?[ıiuü]q|y?[ıiuü]k|s[ıiuü]n[ıiuü]z)?$")


# The copula and the question particle Azerbaijani writes onto any word (böyükdür, evdədir, müəllimdir, həkiməm, evdəydi,
# gəlirsənmi), after -la "with" or -ki (bizimlə, onunla, evdəki) or not, which the list's forms run out on: the word is the
# one before them.
AZ_COPULA = re.compile(r"(?:y?l[aə]|k[ıi])?(?:d[ıiuü]r(?:l[aə]r)?|y?[aə]m|s[aə]n|y?[ıiuü]q|y?[ıiuü]k|s[ıiuü]n[ıiuü]z|"
                       r"y?d[ıiuü](?:m|n|q|k|n[ıiuü]z|l[aə]r)?|y?m[ıiuü]ş|y?s[aə])?(?:m[ıiuü])?")


def azerbaijani_base(word, ranks):
    """The listed word an Azerbaijani word the list lacks is with the copula or question particle written on, or None."""
    return next((word[:at] for at in range(len(word) - 1, 1, -1) if word[:at] in ranks and AZ_COPULA.fullmatch(word, at)), None)


def azerbaijani_word(word, ranks, names):
    """
    The word an Azerbaijani word counts as: itself, or with the copula or question particle written on, the word before it
    when the list lacks it, or with the copula -dır/-dı, when the list files it under a rarer word (atasıdır under atmaq,
    not ata's; but kimi is not ki + mi); a name with its endings counts as a name.
    """
    if word in names:
        return word
    base = azerbaijani_base(word, ranks)
    if base and (word not in ranks or len(base) > 2 and word[len(base):].startswith(("d", "yd")) and ranks[base] < ranks[word]):
        return base
    if word in ranks or not azerbaijani_name(word, names):
        return word
    return "\u0000name"


def azerbaijani_name(word, names):
    """Whether an Azerbaijani word the list lacks is a name of [names] with its endings written on (Leylanın, Bakıda)."""
    return any(len(word) > len(name) and word.startswith(name) and AZ_NAME_ENDING.match(word, len(name)) for name in names)


def turkish_tokens(text):
    """
    Turkish words, lowercased the Turkish way. A suffix set off by an apostrophe (Ali'nin, Ankara'ya,
    TDK'ya) goes with the word before it, which is counted alone; after digits (3'te, 1990'larda) it
    belongs to the number, which is not counted.
    """
    text = re.sub(r"(?<=\d)['’][^\W\d_]+", " ", text)
    return [turkish_lower(re.split(r"['’]", match.group(0))[0]) for match in WORD.finditer(text)]


# Regular Turkish endings the list's forms run out on: the copula and personal endings on any word
# (evdeydi, masaydı, yıldır, telefondaydım), and a verb's -me/-dik/-ecek nouns and converbs with their
# possessive and case (görmesini, yaşadığını, olacağını, çalıştıktan, görmeden).
TR_COPULA = re.compile(r"(?:y?ken|y?[dt][ıiuü](?:m|n|k|nız|niz|nuz|nüz|lar|ler)?|y?m[ıiuü]ş(?:[ıiuü]m|s[ıiuü]n|[ıiuü]z|l[ae]r)?|[dt][ıiuü]r(?:l[ae]r)?|y?s[ae]|y?[ıiuü]m|y?[ıiuü]z|s[ıiuü]n(?:[ıiuü]z)?)$")
TR_VERBAL = re.compile(
    # -me nouns with plural, possessive and case (görmesini, yapmalarını, harcamamız)
    r"(?:m[ae](?:l[ae]r)?(?:s?[ıiuü]|[ıiuü]m|[ıiuü]n|[ıiuü]m[ıiuü]z|[ıiuü]n[ıiuü]z|l[ae]r[ıiuü])?(?:n?[ıiuü]|n?[ae]|n?d[ae]|n?d[ae]n|yl[ae]|y[ıiuü]|y[ae])?"
    # -dik and -ecek participles with plural, possessive and case (yaşadığını, istediklerini, gittiğimde, edeceklerine)
    r"|(?:[dt][ıiuü][kğ]|y?[ae]c[ae][kğ])(?:l[ae]r)?(?:[ıiuü](?:m|n|m[ıiuü]z|n[ıiuü]z)?|l[ae]r[ıiuü])?(?:n?[ıiuü]|n?[ae]|n?d[ae]|n?d[ae]n)?"
    # -en participles (çalışanın, çalışanlarını) and converbs (çalıştıktan, görmeden, -erek, -ince, -ip)
    r"|y?[ae]n(?:l[ae]r)?(?:[ıiuü]|l[ae]r[ıiuü])?(?:n?[ıiuü]|n?[ae]|n?d[ae]|n?d[ae]n|[ıiuü]n)?"
    r"|[dt][ıiuü]k[dt][ae]n|m[ae]d[ae]n|y?[ae]r[ae]k|y?[ıiuü]nc[ae]|y?[ıiuü]p"
    # conditional -se and aorist -erse (yıkarsak, temizlerlerse)
    r"|(?:[ae]r|[ıiuü]r)?(?:l[ae]r)?s[ae](?:k|m|n|n[ıiuü]z)?)$")
# -ebil- (yapabileceğini, yatabiliyordu) and the passive -il-/-n- (yapılıyor) before any of those, or a tense.
TR_ABLE = re.compile(r"y?[ae]bil")
TR_HARD = {"d": "t", "ğ": "k", "b": "p", "c": "ç"}
# A noun's plural, possessive and case (kartınızla, komşularınızla, telefonundaki, dükkânlardaki).
TR_NOMINAL = re.compile(r"(?:l[ae]r)?(?:[ıiuü]?m|[ıiuü]?n|s?[ıiuü]|[ıiuü]?m[ıiuü]z|[ıiuü]?n[ıiuü]z|l[ae]r[ıiuü])?"
                        r"(?:n?[ıiuü]|n?[ae]|y[ıiuü]|y[ae]|n?[dt][ae]|n?[dt][ae]n|n?[dt][ae]ki|yl[ae]|l[ae]|n[ıiuü]n|[ıiuü]n)?$")
TR_DERIVED = re.compile(r"(?:l[ıiuü]|s[ıiuü]z)" + TR_NOMINAL.pattern)
TR_PASSIVE = re.compile(r"(?:[ıiuü]l|n)$")
TR_TENSE = re.compile(r"(?:m?[ıiuü]?yor|[ae]r|[ıiuü]r|[dt][ıiuü]|m[ıiuü]ş|y?[ae]c[ae][kğ]|m[ae]l[ıi]|m[ae]z|m[ae])\w*$")


def turkish_base(word, ranks):
    """The list word a regularly suffixed Turkish word is a form of, or None."""
    match = TR_COPULA.search(word)
    if match and match.start() >= 3:
        base = word[:match.start()]
        if base in ranks:
            return base
        # The y may be the word's own last letter rather than the buffer (kaykaydı is kaykay + dı).
        if word[match.start()] == "y" and base + "y" in ranks:
            return base + "y"
        # What looks like a copula may be a case ending (rağbetin is rağbet + in, not rağbe + tin).
        return _turkish_stem(base, ranks) or _turkish_stem(word, ranks)
    return _turkish_stem(word, ranks)


def _turkish_stem(word, ranks):
    # The longest list noun the rest of the word is a plural, possessive and case ending of (omuzdaki is
    # omuz + daki, not o + muzdaki); a two-letter noun (el, ev, su) only with an ending of three letters or more.
    for end in range(len(word) - 1, 1, -1):
        if end == 2 and len(word) < 5:
            break
        if not TR_NOMINAL.fullmatch(word, end):
            continue
        base = word[:end]
        for noun in (base, base[:-1] + TR_HARD[base[-1]] if base[-1:] in TR_HARD else None):
            if noun in ranks:
                return noun
    # A noun with -li or -siz (amonyaklı, kokusuz) and its endings.
    for end in range(len(word) - 2, 2, -1):
        if word[:end] in ranks and TR_DERIVED.fullmatch(word, end):
            return word[:end]
    # A verb stem may be two letters (ol-, öl-): the verb itself must be a list word.
    stems = []
    match = TR_VERBAL.search(word)
    if match and match.start() >= 2:
        stems.append(word[:match.start()])
    match = TR_ABLE.search(word, 2)
    if match:
        stems.append(word[:match.start()])
    # Every place a tense ending may start (tekrarlanıyor is tekrarla-n-ıyor, not tekr-ar...).
    stems += [word[:i] for i in range(2, len(word)) if TR_TENSE.match(word, i)]
    # A negative stem (kararma- of kararmak, in kararmadığını).
    stems += [stem[:-2] for stem in stems if len(stem) > 4 and stem[-2:] in ("ma", "me")]
    for stem in list(stems):
        passive = TR_PASSIVE.search(stem)
        if passive and passive.start() >= 2:
            stems.append(stem[:passive.start()])
    # A stem softened before a vowel (gid- of gitmek, ed- of etmek).
    stems += [stem[:-1] + TR_HARD[stem[-1]] for stem in stems if stem[-1:] in TR_HARD]
    for stem in stems:
        for verb in (stem + "mak", stem + "mek"):
            if verb in ranks:
                return verb
    # The list keeps some verbs under their bare stem (hıçkır, durakla).
    return next((stem for stem in stems if len(stem) > 3 and stem in ranks), None)


# Hungarian: the reader cuts words at spaces, hyphens and punctuation, so a verbal prefix written apart (nem nézi
# meg) is a word of its own (meg), and one written on (megnézi) is part of the verb. The list keeps at most 40 forms
# of a word, and extra_forms.tsv adds the dictionary's; hungarian_base reads the regular endings on top of them.
# Verbal prefixes: a prefixed verb the list lacks counts as its verb (visszajövök as jön, megfőzte as főz).
HU_PREFIXES = ("vissza", "össze", "hozzá", "végig", "tovább", "félre", "körül", "hátra", "haza", "szét", "bele", "neki",
               "elő", "meg", "fel", "föl", "oda", "ide", "át", "ki", "be", "le", "el", "rá")
# A noun's case endings, and -é, -ék, -éi (Annáé, Annáék).
HU_CASES = ("nként", "ként", "ért", "ig", "kor", "nak", "nek", "ban", "ben", "ba", "be", "ból", "ből", "ról", "ről",
            "ra", "re", "nál", "nél", "hoz", "hez", "höz", "tól", "től", "val", "vel", "vá", "vé", "ul", "ül", "on",
            "en", "ön", "n", "at", "et", "ot", "öt", "t", "é", "ék", "éi")
# A noun's plural and possessive endings, which come before the case (táskámban, kulcsomat, barátaival).
HU_POSSESSIVES = ("jaitok", "jeitek", "aitok", "eitek", "itok", "itek", "jaink", "jeink", "aink", "eink", "ink",
                  "jaim", "jeim", "aim", "eim", "im", "jaid", "jeid", "aid", "eid", "id", "jaik", "jeik", "aik", "eik",
                  "ik", "jai", "jei", "ai", "ei", "i", "atok", "etek", "otok", "ötök", "tok", "tek", "tök", "unk",
                  "ünk", "nk", "juk", "jük", "uk", "ük", "ja", "je", "am", "em", "om", "öm", "m", "ad", "ed", "od",
                  "öd", "d", "a", "e", "ak", "ek", "ok", "ök", "k")
# A verb's personal endings: present, past, conditional and imperative, indefinite and definite, -lak/-lek, the
# participles and the infinitive. The stem before them is the list's verb (olvas, dolgoz+ik), a potential stem
# in -hat/-het (olvashat, tehet, lehet) or, for the personal infinitive (mennem, tudnunk), the infinitive.
HU_VERB_ENDINGS = tuple(sorted({
    "ok", "ek", "ök", "sz", "ol", "el", "öl", "unk", "ünk", "tok", "tek", "tök", "otok", "etek", "ötök", "nak", "nek",
    "anak", "enek", "om", "em", "öm", "od", "ed", "öd", "ja", "i", "juk", "jük", "játok", "itek", "ják", "ik",
    "a", "uk", "ük", "átok", "étek", "ák", "ék", "e", "on", "en", "ön", "ak", "atok", "unk", "ünk", "anak", "enek",
    "lak", "lek", "talak", "telek", "alak", "elek", "nálak", "nélek",
    "tam", "tem", "tál", "tél", "t", "tunk", "tünk", "tatok", "tetek", "tak", "ta", "te", "tad", "ted", "tuk",
    "tük", "tátok", "tétek", "ták", "ték", "ott", "ett", "ött", "ottam", "ettem", "öttem", "ottál", "ettél",
    "öttél", "ottunk", "ettünk", "öttünk", "ottatok", "ettetek", "öttetek", "ottak", "ettek", "öttek", "otta",
    "ette", "ötte", "ottad", "etted", "ötted", "ottuk", "ettük", "öttük", "ottátok", "ettétek", "öttétek", "ották",
    "ették", "ötték",
    "nék", "nál", "nél", "na", "ne", "nánk", "nénk", "nátok", "nétek", "nának", "nének", "nám", "ném", "nád", "néd",
    "ná", "né", "anék", "enék", "anál", "enél", "ana", "ene", "anánk", "enénk", "anátok", "enétek", "anának",
    "enének", "anám", "eném", "anád", "enéd", "aná", "ené",
    "j", "jon", "jen", "jön", "jak", "jek", "jam", "jem", "jad", "jed", "je", "junk", "jünk", "jatok", "jetek",
    "janak", "jenek", "jék", "jétek", "d", "s", "son", "sen", "sön", "sak", "sek", "sunk", "sünk", "satok",
    "setek", "sanak", "senek", "sam", "sem", "sa", "se", "suk", "sük", "sátok", "sétek", "sák", "sék",
    "ó", "ő", "va", "ve", "ás", "és", "ni", "ani", "eni", "andó", "endő",
}, key=len, reverse=True))
HU_PERSONAL_INFINITIVE = ("niuk", "niük", "notok", "netek", "nötök", "nunk", "nünk", "nom", "nem", "nöm", "nod",
                          "ned", "nöd", "nia", "nie")


def _hu_shortened(stem):
    """[stem] and the word it may be, as the list writes it, with its last vowel short: almá- is alma, kefé- kefe."""
    out = [stem]
    if stem[-1:] == "á":
        out.append(stem[:-1] + "a")
    if stem[-1:] == "é":
        out.append(stem[:-1] + "e")
    return out


def _hu_assimilated(stem):
    """The stem before an assimilated -val/-vel or -vá/-vé: kerttel is kert, lánnyal is lány, kosszal is kosz."""
    for doubled, single in (("ssz", "sz"), ("zzs", "zs"), ("ccs", "cs"), ("ggy", "gy"), ("lly", "ly"), ("nny", "ny"),
                            ("tty", "ty")):
        if stem.endswith(doubled):
            return stem[:-len(doubled)] + single
    if len(stem) > 2 and stem[-1] == stem[-2] and stem[-1] not in "aáeéiíoóöőuúüű":
        return stem[:-1]
    return None


def hungarian_nominal(word, known):
    """The list word (or name, as [known] has it) a noun form is: its case, plural and possessive endings off."""
    found = []
    stems = []
    for case in ("",) + HU_CASES:
        if word.endswith(case) and len(word) - len(case) >= 2:
            stems += [(case, stem) for stem in _hu_shortened(word[:len(word) - len(case)])]
    # After a consonant the v of -val/-vel and -vá/-vé becomes the consonant before it (kerttel, Péterrel, lánnyá).
    for case in ("al", "el", "á", "é"):
        single = _hu_assimilated(word[:-len(case)]) if word.endswith(case) else None
        if single and len(single) >= 2:
            stems.append((case, single))
    for case, stem in stems:
        if case and stem in known:
            found.append(stem)
        for ending in HU_POSSESSIVES:
            # A base of two letters only takes a case (tót, sót, fán): fája is a form the list has.
            if stem.endswith(ending) and len(stem) - len(ending) >= 3:
                found += [base for base in _hu_shortened(stem[:-len(ending)]) if base in known]
    return max(found, key=len) if found else None


def hungarian_verbs(words):
    """The list's verbs: the words with an infinitive in -ni among their forms (tudni, menni, dolgozni)."""
    return {key for key, (_, _, forms) in words.items()
            if key in ("van", "eszik", "iszik") or any(f.endswith("ni") and len(f) > 3 and f[:2] == key[:2] for f in forms)}


def _hu_verb_stems(stem):
    """[stem] and what it may stand for before an ending: olvass- and nézz- are olvas, néz (olvassa, nézzük); láss-
    and fuss- are lát, fut, tarts- and segíts- are tart, segít (the imperative)."""
    out = [stem]
    for doubled, single in (("ssz", "sz"), ("zzs", "zs"), ("ss", "s"), ("zz", "z")):
        if stem.endswith(doubled):
            out.append(stem[:-len(doubled)] + single)
            break
    if stem.endswith("ss"):
        out.append(stem[:-2] + "t")
    if stem.endswith("ts"):
        out.append(stem[:-1])
    return out


def hungarian_verb(word, ranks, verbs):
    """The list's verb a regular verb form is (olvastunk, dolgozom, segítenék, olvashatunk), or the form of it the
    list has (mennem is menni, lehetnék is lehet)."""
    found = []
    for ending in HU_PERSONAL_INFINITIVE:
        if word.endswith(ending) and word[:-len(ending)] + "ni" in ranks:
            found.append(word[:-len(ending)] + "ni")
    for ending in ("",) + HU_VERB_ENDINGS:
        if not word.endswith(ending) or len(word) - len(ending) < 2:
            continue
        for stem in _hu_verb_stems(word[:len(word) - len(ending)]):
            if stem in verbs:
                found.append(stem)
            elif stem + "ik" in verbs:
                found.append(stem + "ik")
            elif stem.endswith(("hat", "het")) and len(stem) > 4:
                # The potential: tehet and lehet are forms the list has, olvashat is olvas + hat.
                inner = stem[:-3]
                if stem in ranks:
                    found.append(stem)
                elif inner in verbs or inner + "ik" in verbs:
                    found.append(inner if inner in verbs else inner + "ik")
    return max(found, key=len) if found else None


_hu_heads = {}


def hungarian_base(word, ranks, verbs, words):
    """The list word a regularly inflected Hungarian word is a form of, or None: a noun with its case, plural and
    possessive endings (táskámban, barátaival), a verb with its personal endings (olvastunk, mennem), and a prefixed
    verb the list lacks, as its verb (megfőzte as főz, visszajövök as jön)."""
    found = [base for base in (hungarian_nominal(word, ranks), hungarian_verb(word, ranks, verbs)) if base]
    if found:
        return min(found, key=lambda base: (ranks[base], -len(base)))
    if not _hu_heads:
        for key, (_, _, forms) in words.items():
            for form in [key] + forms:
                _hu_heads.setdefault(form, set()).add(key)
    for prefix in HU_PREFIXES:
        rest = word[len(prefix):]
        if not word.startswith(prefix) or len(rest) < 2:
            continue
        if rest in ranks and _hu_heads.get(rest, set()) & verbs:
            return rest
        verb = hungarian_verb(rest, ranks, verbs)
        if verb:
            return verb
    return None


# Korean: runs of Hangul are the words, each cut as the reader cuts it (KoreanParser, ported as
# build_frequency_list.korean_pieces) by the ranks of the list the app ships, not the courses' pinned one.
KOREAN_RUN = re.compile("[가-힣ᄀ-ᇿ㄰-㆏]+")
# Number words (build_frequency_list.korean_number) before a counter (세 명, 두 시, 열두 개, 오 분): the number
# and the counter count as known.
_korean = {}


def korean_reader():
    """The bundled list's words and ranks, as LexiconService gives them to the reader, and the ko-en pack's words."""
    if not _korean:
        import sqlite3
        import build_frequency_list as fl
        words, bundled = fl.list_ranks(open(os.path.join(LISTS, "ko.tsv"), encoding="utf-8").read())
        path = os.path.join(ROOT, "dictionaries", "ko-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Korean courses need the ko-en pack at {path}")
        db = sqlite3.connect(path)
        # An entry that is a word with its particle or plural 들 (아이들, "plural of 아이") is cut, as the list counts it.
        fused = {w for w, senses in db.execute("SELECT word_lc, senses FROM entries") if fl.korean_fused(w, senses)}
        pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w} - fused
        # The copula's forms are listed under 이다; its stem 이 would otherwise begin any word in ㅇ (있었구나).
        verbs = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('verb', 'adj')")} - {"이다"}
        lemmas = {}
        for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
            lemmas.setdefault(form, set()).add(lemma)
        # The pack's words that are another's forms (화려한, 먹기, 아빤), as the list builder reads them.
        glossed = fl.korean_glossed(db.execute("SELECT word_lc, pos, senses FROM entries"), verbs)
        # Nouns and names of the pack, which the rules would read as some verb's form (김 of 기다, 오이 of 오다).
        nominal = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('noun', 'name', 'pron', 'num')")} - glossed.keys()
        _korean.update(fl=fl, known=lambda w: w in words or w in pack, rank=bundled.get, verbs=verbs, lemmas=lemmas,
                       reu=fl.korean_reu_doubling(lemmas), nominal=nominal, excluded=fl.EXCLUDE.get("ko", set()), glossed=glossed)
    return _korean


def korean_number_word(word):
    """Whether [word] is a Korean number of two syllables or more written out (다섯, 일흔, 이십만), which counts as known."""
    fl = korean_reader()["fl"]
    return len(word) > 1 and bool(fl.KOREAN_NATIVE_NUMBER.fullmatch(word)) or fl.korean_whole_number(word)


def korean_guess(form, ranks, heads, depth=0):
    """
    The list's verb or adjective a whole Korean form the list lacks inflects, as build_frequency_list's korean_guess
    finds it: by Yomitan's rules, the nearest, then the commonest; then the spoken endings in 잖아, then without a
    polite 요 (같네요, 할게요).
    """
    k = korean_reader()
    fl = k["fl"]

    def listed_verb(lemma):
        # A verb of the list: a headword, or one in 하다 or 되다 the list counts for its noun (운동하다 of 운동).
        return lemma in k["verbs"] and (lemma in heads or lemma.endswith(fl.KOREAN_MERGED_LIGHT_VERBS) and lemma in ranks
                                        and lemma[:-2] in heads)

    # A name the list leaves out (김, 박) is no verb's form: the course lists it in its names.
    if form in k["excluded"]:
        return None
    # The copula's form, which the list lists under 이다 (선생님 + 이세요).
    if form in fl.KOREAN_COPULA_FORMS:
        return "이다" if "이다" in heads else None
    # A form the pack has as a word, which the list counts for the word it is the form of (화려한 of 화려하다).
    if k["glossed"].get(form) in ranks:
        return k["glossed"][form]
    # The pack's own verb for the form (나으세요 of 낫다, not 나다), as the list builder takes it.
    listed = [lemma for lemma in k["lemmas"].get(form, ()) if listed_verb(lemma)]
    if listed:
        return min(listed, key=ranks.get)
    # The polite 요 after a word of the list (이거요), before the rules take it for a verb's (익다).
    if form.endswith(fl.KOREAN_POLITE) and form[:-1] in ranks:
        return form[:-1]
    # A noun or name of the pack is no verb's form, though the rules may make it one (김 of 기다, 오이 of 오다).
    if form in k["nominal"]:
        return None
    humble = fl.korean_humble_verb(form, listed_verb)
    if humble:
        return humble
    stems = [verb for verb, beginnings in fl.KOREAN_STEMS.items() if form.startswith(beginnings) and listed_verb(verb)]
    if stems:
        return stems[0]
    found = [(steps, ranks[lemma], lemma) for lemma, steps in fl.korean_dictionary_forms(form)
             if listed_verb(lemma) and fl.korean_stem_of(lemma, form) and fl.korean_reu_fits(lemma, form, k["reu"])]
    if found:
        return min(found)[2]
    # A verb of a noun and 하다, 되다, 시키다 or 당하다 the pack lacks is the noun's (출시했어요, 출시됐어요 of 출시), as the list
    # builder takes it.
    for lemma, _ in [(form, 0)] + fl.korean_dictionary_forms(form):
        noun = fl.korean_light_noun(lemma, form)
        if noun and lemma not in k["verbs"] and noun in heads and noun in k["nominal"] and lemma not in fl.KOREAN_APART:
            return noun
    # A verb in 지다 "become" the list lacks is its verb's (쉬워졌다 of 쉽다), as the list builder takes it.
    for lemma, _ in fl.korean_dictionary_forms(form):
        stem = fl.korean_become_stem(lemma)
        verb = stem and not listed_verb(lemma) and depth < 2 and korean_guess(stem, ranks, heads, depth + 1)
        if verb:
            return next((v for v in fl.korean_become_verbs(verb) if listed_verb(v)), verb)
    stem = next((form[:-len(e)] for e in fl.KOREAN_SPOKEN_ENDINGS if form.endswith(e) and len(form) > len(e)), None)
    if stem and stem + "다" in heads and stem + "다" in k["verbs"]:
        return stem + "다"
    # After a verb's form in 다 without it (했잖아요 of 했다, 하다's).
    if stem and len(stem) > 1 and depth < 2:
        verb = korean_guess(stem + "다", ranks, heads, depth + 1)
        if verb:
            return verb
    if form.endswith(fl.KOREAN_POLITE) and len(form) > 2 and depth < 2:
        base = form[:-1]
        listed = [lemma for lemma in k["lemmas"].get(base, ()) if listed_verb(lemma)]
        return min(listed, key=ranks.get) if listed else korean_guess(base, ranks, heads, depth + 1)
    return None


def korean_name(run, names):
    """A run that is a name with particles after it (민수가, 서울에서, 민준이는) or called by it (민수야, 민준아): None, or the particles."""
    k = korean_reader()
    for name in names:
        if not run.startswith(name):
            continue
        rest = run[len(name):]
        if not rest:
            return []
        final = (ord(name[-1]) - 0xAC00) % 28 if "가" <= name[-1] <= "힣" else -1
        # The vocative, and the 이 a given name ending in a consonant takes before particles (민준이가).
        if rest == ("아" if final > 0 else "야"):
            return []
        stacks = k["fl"].korean_stacks(rest, name)
        if not stacks and final > 0 and rest.startswith("이"):
            if rest == "이":
                return []
            stacks = k["fl"].korean_stacks(rest[1:], name + "이")
        if stacks:
            return min(stacks, key=lambda stack: sum(math.log(k["rank"](p) or k["fl"].KOREAN_UNRANKED) for p in stack))
    return None


def korean_tokens(text, ranks, names, heads):
    """
    Korean words as the reader cuts them: each run of Hangul into a word and the particles after it, by the
    bundled list's ranks and the ko-en pack's words. Each piece is the list's word as written, or, for a whole
    verb form the list lacks, the verb it inflects. A name, and a number's counter, is [KNOWN]; the
    particles after it are words.
    """
    k = korean_reader()
    names = sorted({part for name in names for part in name.split() if part}, key=len, reverse=True)
    fl = k["fl"]
    out = []
    previous_number, previous_end, previous_run = False, 0, None
    for match in KOREAN_RUN.finditer(text):
        run = match.group(0)
        start = match.start()
        # The word before, as the reader gives it: the run before after spaces, or the digits just before.
        gap = text[previous_end:start]
        after_digits = start > 0 and text[start - 1].isdigit()
        before = re.search(r"\d+$", gap).group(0) if after_digits else previous_run if gap and gap.isspace() else None
        previous_run = run
        particles = korean_name(run, names)
        if particles is not None:
            out.append(KNOWN)
            out.extend(particles)
            previous_number, previous_end = False, match.end()
            continue
        # After a number, a counter and its particles (한 대가 is 대 + 가, not 대가 "price").
        pieces = fl.korean_counter_cut(run, k["known"], k["rank"], before) or fl.korean_pieces(run, k["known"], k["rank"])
        # A counter after digits (3개, 2024년에) or after a number word (세 명, 오 분) belongs to the number; another
        # word after digits (1구역) is a word.
        spaced = previous_number and bool(gap) and gap.isspace()
        if (after_digits or spaced) and pieces[0] in fl.KOREAN_COUNTERS:
            if spaced:
                out[-1] = KNOWN
            out.append(KNOWN)
            pieces = pieces[1:]
        previous_end = match.end()
        previous_number = len(pieces) == 1 and pieces[0] == run and fl.korean_number(run)
        # The copula's form that is a word too (고양이 + 다, 결과 + 일) is not named by its spelling: it counts with the
        # word before it, as one word.
        if len(pieces) > 1 and pieces[-1] in fl.KOREAN_COPULA_WORDS:
            pieces = pieces[:-1]
        # The copula's form alone, which takes a noun before it, is a verb's (말을 이었다 is 잇다's); after a quote it
        # is the copula ("…"이라며).
        if pieces == [run] and run in fl.KOREAN_COPULA_FORMS and (start == 0 or text[start - 1].isspace()):
            verbs = [lemma for lemma in k["lemmas"].get(run, ()) if lemma in heads and lemma in k["verbs"]]
            if verbs:
                pieces = [min(verbs, key=ranks.get)]
        for piece in pieces:
            out.append(piece if piece in ranks else korean_guess(piece, ranks, heads) or piece)
    return out


# Arabic: words cut as the reader cuts them (ArabicParser, ported as build_frequency_list.arabic_pieces) by the ranks
# of the list the app ships, not the courses' pinned one, and the ar-en pack's words: والكتاب is و + ال + كتاب.
_arabic = {}
# How much rarer a noun in ة may be than the verb's form in ت spelled alike before a pronoun, to be the word read.
ARABIC_NOUN_OVER_FORM = 3.0


def arabic_reader():
    """The bundled list's words and ranks, as LexiconService gives them to the reader, and the ar-en pack's words."""
    if not _arabic:
        import sqlite3
        import build_frequency_list as fl
        text = open(os.path.join(LISTS, "ar.tsv"), encoding="utf-8").read()
        words, bundled = fl.list_ranks(text)
        path = os.path.join(ROOT, "dictionaries", "ar-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Arabic courses need the ar-en pack at {path}")
        db = sqlite3.connect(path)
        pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
        _arabic.update(fl=fl, known=lambda w: w in words or w in pack, rank=bundled.get, head=fl.list_heads(text).get)
    return _arabic


def arabic_tokens(text, ranks, names=frozenset()):
    """
    Arabic words as the reader cuts them: the letters written onto a word's front (و, ف, ب, ك, ل, ال, لل, س) and the
    word, each a word of its own; the letters in front are known little words. A word the list lacks with a pronoun
    after it is counted as the list's word it is on (كتابهم as كتاب). A name, with the letters in front of it (وسارة),
    is [KNOWN]. Vowel signs are left out, as the reader leaves them out of the words it matches. فقد and فهم are cut by
    the word after them, when only spaces part the two.
    """
    a = arabic_reader()
    fl = a["fl"]
    out = []
    text = fl.ARABIC_MARKS.sub("", text)
    matches = list(WORD.finditer(text))
    for i, match in enumerate(matches):
        run = match.group(0)
        gap = text[match.end():matches[i + 1].start()] if i + 1 < len(matches) else ""
        following = matches[i + 1].group(0) if gap and not gap.strip() else None
        if run in names:
            out.append(KNOWN)
            continue
        named = next((clitics for clitics, stem in fl.arabic_analyses(run) if stem in names), None)
        if named is not None:
            out.extend(named + [KNOWN])
            continue
        for piece in fl.arabic_pieces(run, a["known"], a["rank"], following, a["head"]):
            if piece in ranks:
                out.append(piece)
            elif piece in fl.ARABIC_CLITICS:
                out.append(KNOWN)
            else:
                # The commonest word it can be with a pronoun after it (غرفتهما is غرفة's, not غرفت's), but a noun in ة before
                # a verb's form in ت not much commoner (عجلتها is عجلة's, not عجلت's; أكلته is أكلت's).
                base = min((b for b in fl.arabic_bases(piece) if b in ranks), key=ranks.get, default=piece)
                noun = base[:-1] + "ة"
                if base.endswith("ت") and base in ranks and noun in ranks and a["head"](noun) and ranks[noun] <= ARABIC_NOUN_OVER_FORM * ranks[base]:
                    base = noun
                out.append(base)
    return out


# Egyptian Arabic is read as space-delimited text (parserType "spacedel", not ArabicParser): والكتاب, بيروح, ماقالهاش are
# one word each, as the reader has them. A word the list lacks counts as a use of the list's word inside it, at the rank
# of its rarest piece: the letters in front (و, ف, ب, ل, ك, ال, لل) at their own ranks; the verb's ب, ه or ح (بنروح,
# هيكتب), the negation ما...ش and the pronouns after a word (كتابه, عندها, قالها, قالله) free.
EGYPTIAN_MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")
EGYPTIAN_CONJUNCTIONS = ("و", "ف")
EGYPTIAN_FRONTS = {"بال": ("ب", "ال"), "كال": ("ك", "ال"), "لل": ("ل", "ال"), "ال": ("ال",), "ب": ("ب",), "ل": ("ل",),
                   "ك": ("ك",)}
EGYPTIAN_SUFFIXES = ("ليها", "ليهم", "ليكم", "ليكو", "لينا", "ليا", "ليك", "لها", "لهم", "لكم", "لنا", "له", "لك", "لي",
                     "كوا", "كو", "كم", "هم", "ها", "نا", "ني", "يا", "كي", "ه", "ك", "ي")


def egyptian_bases(word, ranks):
    """(form, pieces): the list's forms [word] is, whole or with a pronoun after it (كتابه of كتاب, مدرسته of مدرسة,
    عليه and عليا of على, كتبوه of كتبوا)."""
    out = [(word, 0)] if word in ranks else []
    for suffix in EGYPTIAN_SUFFIXES:
        base = word[:-len(suffix)]
        if not word.endswith(suffix) or len(base) < 2:
            continue
        for b in (base, base[:-1] + "ة" if base.endswith("ت") else None, base[:-1] + "ى" if base.endswith(("ي", "ا")) else None,
                  base + "ا" if base.endswith("و") else None, base + "ى" if suffix.startswith("ي") else None):
            if b and b in ranks:
                out.append((b, 1))
    return out


def egyptian_verb(word, ranks, words):
    """(form, pieces) of [word], also as a verb's present with ب, ه or ح in front of a present the list has (بنروح,
    هيكتب; بكتب and هكتب for اكتب), never of a headword (بيوم is ب + يوم)."""
    out = egyptian_bases(word, ranks)
    if word[:1] in "بهح" and len(word) > 3:
        for rest in (word[1:], "ا" + word[1:]):
            out += [(b, n + 1) for b, n in egyptian_bases(rest, ranks) if b[:1] in "يتناأ" and b not in words]
    return out


def egyptian_stems(word, ranks, words):
    """(form, pieces) of [word], also inside the negation ما...ش, م...ش or ...ش after a ما written apart (ماقالهاش,
    مبيعرفش, معندوش, ما قدرتش; ماشفتوش: the pronoun ه is written و before ش)."""
    out = egyptian_verb(word, ranks, words)
    if word.endswith("ش") and len(word) > 3:
        for negation in ("ما", "م", ""):
            inner = word[len(negation):-1]
            if not word.startswith(negation) or len(inner) < (3 if not negation else 2):
                continue
            for each in [inner] + ([inner[:-1] + "ه"] if inner.endswith("و") else []):
                out += [(b, n + 1) for b, n in egyptian_verb(each, ranks, words)]
    return out


def egyptian_word(word, ranks, words, names, heads):
    """
    (rank, headwords) of a word the list lacks: the rank it counts at and the headwords it is a use of, the letters in
    front among them; None when no word of the list (or name, with letters in front) is inside it. The reading with the
    fewest pieces wins, then the one whose rarest piece is the commonest.
    """
    fronts = [((), word)] + [((c,), word[len(c):]) for c in EGYPTIAN_CONJUNCTIONS if word.startswith(c)]
    # لل is ل + ال (للبيت), not ل on a word in ل.
    for clitics, rest in list(fronts):
        fronts += [(clitics + pieces, rest[len(front):]) for front, pieces in EGYPTIAN_FRONTS.items()
                   if rest.startswith(front) and not (front == "ل" and rest.startswith("لل"))]
    best = None
    for clitics, rest in fronts:
        if len(rest) < 2:
            continue
        front_rank = max((ranks.get(c, ranks.get(c + "\u0640", 1)) for c in clitics), default=0)
        readings = [(None, 0)] if clitics and rest in names else egyptian_stems(rest, ranks, words)
        for stem, pieces in readings:
            reading = (len(clitics) + pieces, max(front_rank, ranks[stem] if stem else 0), clitics, stem)
            if best is None or reading[:2] < best[:2]:
                best = reading
    if best is None:
        return None
    _, rank, clitics, stem = best
    return rank, list(dict.fromkeys(list(clitics) + (heads.get(stem, []) if stem else [])))


def egyptian_forms(lowered, ranks, words, names):
    """Files each word of [lowered] the list lacks under the words inside it, at the rank [egyptian_word] gives it."""
    heads = {}
    for key, (_, _, forms) in words.items():
        for form in [key] + forms:
            heads.setdefault(form, []).append(key)
    for word in sorted(set(lowered)):
        if word in ranks or word in names:
            continue
        found = egyptian_word(word, ranks, words, names, heads)
        if found is None:
            continue
        ranks[word] = found[0]
        for key in found[1]:
            if key in words and word not in words[key][2]:
                words[key][2].append(word)


# Levantine Arabic is read as Egyptian is (parserType "spacedel"): والبيت, بيروح, منحكي, مابعرفش are one word each. A word the
# list lacks counts as a use of the list's words inside it, at the rank of its rarest piece, by the affixes the list was counted
# with (frequency_levantine): the letters in front (و, ف, ب, ل, ك, ال; ع "on" and ه "this" before ال: عالبيت, هالبيت) at
# their own ranks; the verb's ب, م, ح or ه in front (بنروح, منحكي, حيروح), the negation ما...ش and the pronouns after a word
# (بيتو, عندها, قلّي) free.
def levantine_bases(word, ranks):
    """(form, pieces): the list's forms [word] is, whole or with a pronoun after it (بيتو of بيت, مدرستي of مدرسة, عليه of على)."""
    out = [(word, 0)] if word in ranks else []
    for suffix in frequency_levantine.SUFFIXES:
        base = word[:-len(suffix)]
        if not word.endswith(suffix) or len(base) < 2:
            continue
        for b in (base, base[:-1] + "ة" if base.endswith("ت") else None, base[:-1] + "ى" if base.endswith(("ي", "ا")) else None,
                  base + "ا" if base.endswith("و") else None, base + "ى" if suffix.startswith("ي") else None):
            if b and b in ranks:
                out.append((b, 1))
                break
    return out


def levantine_verb(word, ranks, words):
    """Also a present with ب, م, ح or ه in front of a present the list has (بنروح, منحكي, حيروح), never of a headword."""
    out = levantine_bases(word, ranks)
    if word[:1] in "بمحه" and len(word) > 3:
        for rest in frequency_levantine.present_stems(word):
            if rest not in words:
                out += [(b, n + 1) for b, n in levantine_bases(rest, ranks)]
    return out


def levantine_stems(word, ranks, words):
    """Also inside the negation ما...ش or م...ش, ...ش after a ما written apart, or after a ما joined on (مابعرف)."""
    out = levantine_verb(word, ranks, words)
    if word.endswith("ش") and len(word) > 3:
        for negation in ("ما", "م", ""):
            inner = word[len(negation):-1]
            if word.startswith(negation) and len(inner) >= (3 if not negation else 2):
                for each in [inner] + ([inner[:-1] + "ه"] if inner.endswith("و") else []):
                    out += [(b, n + 1) for b, n in levantine_verb(each, ranks, words)]
    elif word.startswith("ما") and len(word) > 4:
        out += [(b, n + 1) for b, n in levantine_verb(word[2:], ranks, words)]
    return out


def levantine_word(word, ranks, words, names, heads):
    """(rank, headwords) of a word the list lacks, as egyptian_word reads an Egyptian one; None when no word of the list (or
    name, with letters in front) is inside it."""
    fronts = [((), word)] + [((c,), word[len(c):]) for c in frequency_levantine.CONJUNCTIONS if word.startswith(c)]
    for clitics, rest in list(fronts):
        fronts += [(clitics + pieces, rest[len(front):]) for front, pieces in frequency_levantine.FRONTS.items()
                   if rest.startswith(front) and not (front == "ل" and rest.startswith("لل"))]
    best = None
    for clitics, rest in fronts:
        if len(rest) < 2:
            continue
        if any(c not in ranks for c in clitics):
            continue
        front_rank = max((ranks[c] for c in clitics), default=0)
        readings = [(None, 0)] if clitics and rest in names else levantine_stems(rest, ranks, words)
        for stem, pieces in readings:
            reading = (len(clitics) + pieces, max(front_rank, ranks[stem] if stem else 0), clitics, stem)
            if best is None or reading[:2] < best[:2]:
                best = reading
    if best is None:
        return None
    _, rank, clitics, stem = best
    return rank, list(dict.fromkeys([k for c in clitics for k in heads.get(c, [c])] + (heads.get(stem, []) if stem else [])))


def levantine_forms(lowered, ranks, words, names):
    """Files each word of [lowered] the list lacks under the words inside it, at the rank [levantine_word] gives it."""
    heads = {}
    for key, (_, _, forms) in words.items():
        for form in [key] + forms:
            heads.setdefault(form, []).append(key)
    for word in sorted(set(lowered)):
        if word in ranks or word in names:
            continue
        found = levantine_word(word, ranks, words, names, heads)
        if found is None:
            continue
        ranks[word] = found[0]
        for key in found[1]:
            if key in words and word not in words[key][2]:
                words[key][2].append(word)


# Hebrew: words cut as the reader cuts them (HebrewParser, ported as build_frequency_list.hebrew_pieces) by the ranks
# of the list the app ships, not the courses' pinned one, and the he-en pack's words: ובבית is ו + ב + בית.
_hebrew = {}
HEBREW_WORD = re.compile("[\u05d0-\u05ea\u05f3\u05f4]+")


def yiddish_spelling_problems(text):
    """
    Spellings the reader would not match with the list's, which writes a point after its letter as a character of its own
    (אַ as א + ַ, in Unicode's order), ey as two yods (קליין), ay as the ligature with its patah (ײַ), and וו, וי as two
    letters: a presentation form (אַ or פֿ as one character), the ligatures װ and ױ, ײ without its patah, ייַ, or points in
    another order.
    """
    import unicodedata
    problems = []
    for found in sorted(set(re.findall("[\ufb1d-\ufb4f]", text))):
        problems.append(f"'{found}' is one character: write the letter and its point ({unicodedata.normalize('NFD', found)})")
    if re.search("[\u05f0\u05f1]", text):
        problems.append("write װ and ױ as two letters (וו, וי), as the list does")
    if re.search("\u05f2(?!\u05b7)", text):
        problems.append("write ey as two yods (יי), not the ligature ײ, as the list does")
    if "\u05d9\u05d9\u05b7" in text:
        problems.append("write ay as the ligature and its patah (ײַ), not ייַ, as the list does")
    plain = re.sub("[\ufb1d-\ufb4f]", "", text)
    if unicodedata.normalize("NFC", plain) != plain:
        problems.append("a letter's points are in another order than the list's: retype the word")
    return problems


def hebrew_spelled(text):
    """[text] as the reader matches it: without points or cantillation, the geresh and gershayim as the Hebrew signs."""
    text = re.sub("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]", "", text)
    text = re.sub("(?<=[\u05d0-\u05ea])['\u2019]", "\u05f3", text)
    return re.sub('(?<=[\u05d0-\u05ea])"(?=[\u05d0-\u05ea])', "\u05f4", text)


def hebrew_reader():
    """The bundled list's words and ranks, as LexiconService gives them to the reader, and the he-en pack's words."""
    if not _hebrew:
        import sqlite3
        import build_frequency_list as fl
        text = open(os.path.join(LISTS, "he.tsv"), encoding="utf-8").read()
        words, bundled = fl.list_ranks(text)
        path = os.path.join(ROOT, "dictionaries", "he-en.sqlite")
        if not os.path.exists(path):
            sys.exit(f"Hebrew courses need the he-en pack at {path}")
        db = sqlite3.connect(path)
        pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
        _hebrew.update(fl=fl, known=lambda w: w in words or w in pack, rank=bundled.get, head=fl.list_heads(text).get)
    return _hebrew


def hebrew_tokens(text, ranks, names=frozenset()):
    """
    Hebrew words as the reader cuts them: the letters written onto a word's front (ו, ש, כש, מש, לכש, ב, כ, ל, מ, ה) and
    the word, each a word of its own; the letters in front are known little words. A word the list lacks with a pronoun
    after it is counted as the list's word it is on (ביתנו as בית), and one with its ו doubled after the letters in front
    as the word (וועדה as ועדה). Words are parted by the maqaf and the hyphen as by a space (בית־ספר). A name, with the
    letters in front of it (ודנה), is [KNOWN].
    """
    h = hebrew_reader()
    fl = h["fl"]
    out = []
    for run in HEBREW_WORD.findall(hebrew_spelled(text)):
        if run in names:
            out.append(KNOWN)
            continue
        named = next((clitics for clitics, stem in fl.hebrew_analyses(run) if stem in names), None)
        if named is not None:
            out.extend(named + [KNOWN])
            continue
        for piece in fl.hebrew_pieces(run, h["known"], h["rank"], h["head"]):
            if piece in ranks:
                out.append(piece)
            elif piece in fl.HEBREW_CLITICS:
                out.append(KNOWN)
            else:
                # The commonest word it can be with a pronoun after it (ביתנו is בית's), or as written with its ו doubled.
                out.append(min((b for s in fl.hebrew_spellings(piece) for b in [s] + fl.hebrew_bases(s) if b in ranks),
                               key=ranks.get, default=piece))
    return out


# Indonesian: the reader cuts words at spaces, hyphens and punctuation (anak-anak is anak + anak). The list files
# most affixed forms under their word (membaca under baca; makanan is an entry of its own), but files their clitic
# forms haphazardly (makanannya under makan, not makanan). So a clitic comes off before a word is looked up: the
# particles -lah, -kah, -pun, then the possessives -nya, -ku, -mu, and the proclitics ku-, kau- on a word the list
# lacks; a word whose bare form is an entry counts as that entry. A reduplicated word (anak-anak, teman-temanku,
# berlari-lari, sehari-hari) is one word, its first half; the ending after a number (1990-an) is not a word.
INDONESIAN_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)
INDONESIAN_PARTICLES = ("lah", "kah", "pun")
INDONESIAN_POSSESSIVES = ("nya", "ku", "mu")


def indonesian_bare(word):
    """The forms [word] may be without its clitics, the particle coming off before the possessive."""
    out = []
    for particle in ("",) + INDONESIAN_PARTICLES:
        if particle and not (word.endswith(particle) and len(word) - len(particle) >= 3):
            continue
        stem = word[:len(word) - len(particle)]
        if particle:
            out.append(stem)
        for possessive in INDONESIAN_POSSESSIVES:
            if stem.endswith(possessive) and len(stem) - len(possessive) >= 3:
                out.append(stem[:-len(possessive)])
    return out


def indonesian_word(word, ranks, heads, names=frozenset()):
    """The list word a lowercased Indonesian word counts as: an entry, the entry its bare form is, or a listed form."""
    if word in names or word in heads:
        return word
    bare = indonesian_bare(word)
    for stem in bare:
        if stem in heads:
            return stem
    if word in ranks:
        return word
    for stem in bare:
        if stem in ranks:
            return stem
    for proclitic in ("kau", "ku"):
        if word.startswith(proclitic) and len(word) - len(proclitic) >= 3:
            found = indonesian_word(word[len(proclitic):], ranks, heads)
            if found in ranks:
                return found
    return word


def indonesian_tokens(text, ranks, heads, names=frozenset()):
    out = []
    for match in INDONESIAN_WORD.finditer(text):
        start = match.start()
        if start >= 2 and text[start - 1] == "-" and text[start - 2].isdigit():
            continue
        parts = [part.lower() for part in match.group(0).split("-") if part]
        if len(parts) == 2 and parts[0] not in names and (
                parts[1] == parts[0] or parts[0] in indonesian_bare(parts[1]) or parts[0].endswith(parts[1])):
            out.append(indonesian_word(parts[0], ranks, heads, names))
        else:
            out.extend(indonesian_word(part, ranks, heads, names) for part in parts)
    return out


# Tagalog: a word with a hyphen (mag-aral, pag-ibig, may-ari) is one word, as the list has it. A fully reduplicated
# word (araw-araw, bahay-bahay, gustong-gusto, bagong-bago) is one word, its base. The contractions 'y and 't are
# ay and at joined to the word before (ako'y is ako + ay, iba't is iba + at), except in the words written with 't
# (ba't for bakit, sapagka't, bagama't, nguni't, subali't, datapuwa't). The linker -ng after a vowel, -g after n, is
# joined to the word before and counts for it (kapeng of kape, aking of akin) where the list lacks the joined form.
# A word joined by a hyphen to digits (ika-5) is part of the number.
TAGALOG_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*(?:-[^\W\d_]+(?:'[^\W\d_]+)*)*", re.UNICODE)
TAGALOG_WHOLE_T = {"ba't", "sapagka't", "bagama't", "nguni't", "subali't", "datapuwa't", "datapwa't"}
TAGALOG_VOWELS = "aeiou"


def tagalog_linked(word, ranks, names=frozenset()):
    """The list word a lowercased Tagalog word is: itself if listed, else its base before the linker -ng or -g."""
    if word in ranks or word in names or not word.endswith("ng") or len(word) < 4:
        return word
    if word[-3] in TAGALOG_VOWELS and word[:-2] in ranks:
        return word[:-2]
    if word[-3] == "n" and word[:-1] in ranks:
        return word[:-1]
    return word


def tagalog_tokens(text, ranks, names=frozenset()):
    out = []
    text = text.replace("’", "'")
    for match in TAGALOG_WORD.finditer(text):
        if text[match.end():match.end() + 1] == "-" and text[match.end() + 1:match.end() + 2].isdigit():
            continue
        word = match.group(0).lower()
        if word in TAGALOG_WHOLE_T:
            out.append(tagalog_linked(word.replace("'", ""), ranks, names))
            continue
        tail = None
        if word.endswith(("'y", "'t")):
            word, tail = word[:-2], "ay" if word.endswith("'y") else "at"
        parts = word.split("-")
        if len(parts) == 2 and word not in names and parts[0] in (
                parts[1], parts[1] + "ng" if parts[1][-1] in TAGALOG_VOWELS else None,
                parts[1] + "g" if parts[1][-1] == "n" else None):
            word = parts[1]
        out.append(tagalog_linked(word, ranks, names))
        if tail:
            out.append(tail)
    return out


# Irish changes the first sound of a word after certain words: lenition (cat, a chat; féach, d'fhéach), eclipsis
# (bord, ar an mbord; athair, ár n-athair; Gaillimh, i nGaillimh), h before a vowel (aois, a haois; Éire, na hÉireann),
# t before a vowel or s (uisce, an t-uisce; sráid, an tsráid), and d', b', m' before a vowel or fh (d'ól, b'fhéidir,
# m'athair). A mutated form the list lacks counts as the word it mutates, and a mutated name as the name; a capital
# after the mutation's letters (nÉirinn, tUachtarán, bPáras) marks them as a mutation even where the lowercased word
# is listed (nathair "snake" is not ár nAthair). A word with a hyphen is one word where the list has it (príomh-aire,
# t-uisce, n-oibreacha), and its parts otherwise. Letters joined to digits (an 3ú lá, sna 1990idí) are the number's.
IRISH_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*(?:-[^\W\d_]+(?:'[^\W\d_]+)*)*", re.UNICODE)
IRISH_VOWELS = "aeiouáéíóú"
IRISH_ECLIPSIS = {"mb": "b", "gc": "c", "nd": "d", "ng": "g", "bp": "p", "dt": "t"}
IRISH_CAPITAL_MUTATION = re.compile(r"(?:bh|[nthmgdb])(?=[A-ZÁÉÍÓÚ])")


def irish_bases(word):
    """The unmutated words a lowercased Irish word may be, the likeliest first."""
    m = re.match(r"[dbm]'(.+)", word)
    if m:
        return [m.group(1)] + irish_bases(m.group(1))
    out = []
    if word[:2] in ("t-", "n-") and word[2:3] in IRISH_VOWELS:
        out.append(word[2:])
    if word.startswith("bhf"):
        out.append("f" + word[3:])
    elif word[:2] in IRISH_ECLIPSIS and len(word) > 2:
        out.append(IRISH_ECLIPSIS[word[:2]] + word[2:])
    if word.startswith("ts") and len(word) > 2:
        out.append(word[1:])
    if len(word) > 2 and word[1] == "h" and word[0] in "bcdfgmpst":
        out.append(word[0] + word[2:])
    if word[:1] == "h" and word[1:2] in IRISH_VOWELS:
        out.append(word[1:])
    return out


def irish_word(word, ranks, names=frozenset()):
    """The list word or name a (not yet lowercased) Irish word is: itself if listed, else the word it mutates."""
    capital = IRISH_CAPITAL_MUTATION.match(word)
    if capital and word[:capital.end()].islower():
        base = word[capital.end():].lower()
        if base in ranks or base in names:
            return base
    word = word.lower()
    if word in ranks or word in names:
        return word
    return next((b for b in irish_bases(word) if b in ranks or b in names), word)


def irish_tokens(text, ranks, names=frozenset()):
    ranks = ranks or {}
    out = []
    text = text.replace("’", "'").replace("ʼ", "'")
    for match in IRISH_WORD.finditer(text):
        if match.start() > 0 and text[match.start() - 1].isdigit():
            continue
        word = match.group(0)
        whole = irish_word(word, ranks, names)
        if "-" not in word or whole in ranks or whole in names:
            out.append(whole)
            continue
        out.extend(irish_word(part, ranks, names) for part in word.split("-") if part)
    return out


def irish_name_pattern(name):
    """A name as the text writes it, also mutated (Baile Átha Cliath, i mBaile Átha Cliath, ó Bhaile Átha Cliath)."""
    first, rest = name[0], name[1:]
    lenited = "h?" if first.lower() in "bcdfgmpst" else ""
    return re.compile(r"(?<![^\W\d_])(?:bh|t-|n-|[nthmgdb])?" + re.escape(first) + lenited + re.escape(rest) + r"(?![^\W\d_])")


# Welsh writes a short word onto the word before it with an apostrophe (mae'n, i'r, a'i, wedi'u, i'w, a'm, o'th, i'ch):
# the two count as the two words they are. A word the list lacks counts as the word or name it mutates (ddefnyddiodd is
# defnyddiodd, Nghaerdydd is Caerdydd, hysgol is ysgol), the commonest where it could be several.
WELSH_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*(?:-[^\W\d_]+(?:'[^\W\d_]+)*)*", re.UNICODE)
WELSH_CLITICS = {"n": "yn", "r": "y", "i": "ei", "u": "eu", "w": "ei", "m": "fy", "th": "dy", "ch": "eich"}
# The initial mutations, as (written, radical), and the same the other way for a name of several words.
WELSH_MUTATIONS = (("ngh", "c"), ("mh", "p"), ("nh", "t"), ("ng", "g"), ("ph", "p"), ("th", "t"), ("ch", "c"), ("dd", "d"),
                   ("b", "p"), ("d", "t"), ("g", "c"), ("f", "b"), ("f", "m"), ("l", "ll"), ("r", "rh"), ("m", "b"), ("n", "d"))
WELSH_VOWELS = "aeiouwyâêîôûŵŷ"


def welsh_bases(word):
    """The radical words a lowercased Welsh word may be, by the mutations."""
    out = [radical + word[len(written):] for written, radical in WELSH_MUTATIONS if word.startswith(written) and len(word) > len(written)]
    if word[:1] in WELSH_VOWELS or word[:1] in ("l", "r"):
        out.append("g" + word)
    if word[:1] == "h" and word[1:2] and word[1:2] in WELSH_VOWELS:
        out.append(word[1:])
    return out


def welsh_word(word, ranks, names=frozenset()):
    """The list word or name a Welsh word is: itself if listed, else the word it mutates."""
    word = word.lower()
    if word in ranks or word in names:
        return word
    found = [b for b in welsh_bases(word) if b in ranks or b in names]
    return min(found, key=lambda b: ranks.get(b, len(ranks) + 1)) if found else word


def welsh_part(word, ranks, names):
    host, apostrophe, clitic = word.rpartition("'")
    if apostrophe and host and clitic.lower() in WELSH_CLITICS and word.lower() not in names:
        return [welsh_word(host, ranks, names), WELSH_CLITICS[clitic.lower()]]
    return [welsh_word(word, ranks, names)]


def welsh_tokens(text, ranks, names=frozenset()):
    ranks = ranks or {}
    out = []
    text = text.replace("’", "'").replace("ʼ", "'")
    for match in WELSH_WORD.finditer(text):
        # The letters after an ordinal's digits belong to the number (3ydd, 20fed).
        if match.start() > 0 and text[match.start() - 1].isdigit():
            continue
        word = match.group(0)
        if "-" in word and word.lower() not in ranks and word.lower() not in names and welsh_word(word, ranks, names) not in ranks:
            for part in word.split("-"):
                if part:
                    out.extend(welsh_part(part, ranks, names))
        else:
            out.extend(welsh_part(word, ranks, names))
    return out


# Cornish mutates a word's first letter (an gath of kath, y vamm of mamm, dhe Gernow): a form the list lacks counts as
# the word it mutates (frequency_cornish.unmutated, as the list was built). A word with a hyphen (a-dro, yn-dann) the list
# has counts whole; any other is its parts.
CORNISH_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*(?:-[^\W\d_]+(?:'[^\W\d_]+)*)*", re.UNICODE)


def cornish_word(word, ranks, names=frozenset()):
    """The list word or name a Cornish word is: itself if listed, else the commonest word it mutates."""
    word = word.lower()
    if word in ranks or word in names:
        return word
    found = [b for b in frequency_cornish.unmutated(word) if b in ranks or b in names]
    return min(found, key=lambda b: ranks.get(b, len(ranks) + 1)) if found else word


def cornish_tokens(text, ranks, names=frozenset()):
    ranks = ranks or {}
    out = []
    text = text.replace("’", "'").replace("‘", "'").replace("ʼ", "'")
    for match in CORNISH_WORD.finditer(text):
        word = match.group(0)
        if "-" in word and cornish_word(word, ranks, names) not in ranks and word.lower() not in names:
            out.extend(cornish_word(part, ranks, names) for part in word.split("-") if part)
        else:
            out.append(cornish_word(word, ranks, names))
    return out


# Scottish Gaelic writes a dropped sound with an apostrophe at a word's edge (a' dol, b' urrainn, 's e, m' athair, th' agam),
# which the list has as forms; any other apostrophe at an edge is a quotation mark. It lenites (mhòr of mòr, bhean of bean),
# puts h- or t- before a vowel or s (a h-uile, an t-uisge, an t-sràid, na h-òrain) and dh', b', m', d' before a vowel or fh
# (dh'fhàg of fàg, b'urrainn of urrainn, m'athair of athair): a form the list lacks counts as the word it mutates.
GAELIC_WORD = re.compile(r"(?<![^\W\d_])'?[^\W\d_]+(?:['-][^\W\d_]+)*'?", re.UNICODE)
GAELIC_ELIDED_END = {"a", "b", "m", "d", "th", "bh", "dh", "de", "fo", "o"}
GAELIC_ELIDED_START = {"s", "n", "m", "ga", "gam", "gad", "gan", "gar", "gur", "na", "nam", "nad", "nan", "nar", "nur", "san", "sa", "sna"}


def gaelic_bases(word):
    """The unmutated words a lowercased Gaelic word may be, the likeliest first."""
    out = []
    for prefix in ("dh'", "b'", "m'", "d'", "t-", "h-", "n-"):
        if word.startswith(prefix) and len(word) > len(prefix):
            rest = word[len(prefix):]
            return [rest] + gaelic_bases(rest)
    if len(word) > 2 and word[1] == "h" and word[0] in "bcdfgmpst":
        out.append(word[0] + word[2:])
    return out


def gaelic_word(word, ranks, names=frozenset()):
    """The list word or name a Gaelic word is: itself if listed, else the word it mutates."""
    word = word.lower()
    if word in ranks or word in names:
        return word
    return next((b for b in gaelic_bases(word) if b in ranks or b in names), word)


def gaelic_tokens(text, ranks, names=frozenset()):
    ranks = ranks or {}
    out = []
    text = text.replace("’", "'").replace("ʼ", "'").replace("‘", "'")
    for match in GAELIC_WORD.finditer(text):
        if match.start() > 0 and text[match.start() - 1].isdigit():
            continue
        word = match.group(0)
        key = word.lower()
        if key.startswith("'") and key[1:] not in GAELIC_ELIDED_START:
            word = word[1:]
        if word.endswith("'") and word[:-1].lower() not in GAELIC_ELIDED_END:
            word = word[:-1]
        whole = gaelic_word(word, ranks, names)
        if "-" not in word or whole in ranks or whole in names:
            out.append(whole)
            continue
        out.extend(gaelic_word(part, ranks, names) for part in word.split("-") if part)
    return out


def gaelic_name_pattern(name):
    """A name of several words as the text writes it, also mutated (Eilean Sgitheanach, an Gleann Comhann, à Ghleann Comhann, na h-Alba)."""
    first, rest = name[0], name[1:]
    lenited = "h?" if first.lower() in "bcdfgmpst" else ""
    return re.compile(r"(?<![^\W\d_])(?:[thn]-)?" + re.escape(first) + lenited + re.escape(rest) + r"(?![^\W\d_])")


def welsh_name_pattern(name):
    """A name of several words as the text writes it, also mutated (Bae Colwyn, ym Mae Colwyn, o Fae Colwyn)."""
    first, rest = name[0].lower(), name[1:]
    if name[:2].lower() in ("ll", "rh"):
        first, rest = name[:2].lower(), name[2:]
    spelled = [w.capitalize() + rest for w in [first] + [written for written, radical in WELSH_MUTATIONS if radical == first]]
    if first == "g":
        spelled.append(rest.capitalize())
    return re.compile(r"(?<![^\W\d_])(?:" + "|".join(map(re.escape, spelled)) + r")(?![^\W\d_])")


# Manx, as ManxParser reads it: t', v', s', b', d', dt' and m' written onto the next word (t'eh, s'mie, dt'ennym) and 'n "the"
# and 's "and" onto the word before (ta'n, jeh'n) are words of their own; an apostrophe at a word's edge ('sy) and a mutation's
# h-, n- or t- before a vowel (ny h-ellanyn) are no part of a word; a hyphen parts two words (ry-akin).
MANX_WORD = re.compile("[a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ']+")
MANX_APOSTROPHES = str.maketrans("´`’‘", "''''")
MANX_VOWELS = "aeiouyàáâèéêìíîòóôùúû"
MANX_MUTATION_HYPHEN = re.compile(f"(?<![a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ'])[hntHNT]-(?=[{MANX_VOWELS}{MANX_VOWELS.upper()}])")


def manx_pieces(word):
    word = word.strip("'")
    if not word:
        return []
    low = word.lower()
    for prefix in ("dt'", "t'", "v'", "s'", "b'", "d'", "m'"):
        if low.startswith(prefix) and len(word) > len(prefix):
            return [word[:len(prefix)]] + manx_pieces(word[len(prefix):])
    for suffix in ("'n", "'s"):
        if low.endswith(suffix) and len(word) > len(suffix):
            return manx_pieces(word[:-len(suffix)]) + [word[-len(suffix):]]
    return [word]


def manx_tokens(text):
    text = MANX_MUTATION_HYPHEN.sub(" ", text.translate(MANX_APOSTROPHES))
    return [piece for run in MANX_WORD.findall(text) for piece in manx_pieces(run)]


# Breton writes c'h as a letter (c'hoazh, merc'h) and a short word onto the next with an apostrophe (d'ar, n'eo, m'en,
# p'edo; ma'z, pa'z), which the reader keeps whole: the two count as the two words they are. The reader takes ’ and ‘ for
# the apostrophe, not the modifier letter ʼ, which here makes an unknown word. A word joined by a hyphen (e-barzh, a-raok,
# war-lerc'h) counts whole where the list has it whole, as Welsh and Gaelic do, else as its parts. A word the list lacks
# counts as the word or name it mutates (vreudeur is breudeur, Vrest is Brest, c'hoarvez is goarvez), the commonest where
# it could be several.
BRETON_WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*", re.UNICODE)
BRETON_ELIDED = {"d": "da", "n": "ne", "m": "ma", "p": "pa"}
BRETON_ELIDED_EZ = {"ma'z": "ma", "pa'z": "pa", "ne'z": "ne"}
# The initial mutations, as (written, radical): soft, spirant, hard and mixed.
BRETON_MUTATIONS = (("c'h", "g"), ("c'h", "k"), ("kw", "gw"), ("w", "gw"), ("g", "k"), ("d", "t"), ("b", "p"), ("v", "b"),
                    ("v", "m"), ("z", "d"), ("z", "t"), ("f", "p"), ("p", "b"), ("t", "d"), ("k", "g"))


def breton_bases(word):
    """The radical words a lowercased Breton word may be, by the mutations."""
    return [radical + word[len(written):] for written, radical in BRETON_MUTATIONS if word.startswith(written) and len(word) > len(written)]


def breton_word(word, ranks, names=frozenset()):
    """The list word or name a Breton word is: itself if listed, else the word it mutates."""
    word = word.lower()
    if word in ranks or word in names:
        return word
    found = [b for b in breton_bases(word) if b in ranks or b in names]
    return min(found, key=lambda b: ranks.get(b, 0)) if found else word


def breton_part(word, ranks, names):
    key = word.lower()
    if key in names:
        return [key]
    if key in BRETON_ELIDED_EZ:
        return [BRETON_ELIDED_EZ[key], "ez"]
    first, apostrophe, rest = key.partition("'")
    if apostrophe and first in BRETON_ELIDED and rest[:1].isalpha():
        return [BRETON_ELIDED[first], breton_word(rest, ranks, names)]
    return [breton_word(word, ranks, names)]


def breton_tokens(text, ranks, names=frozenset()):
    ranks = ranks or {}
    out = []
    text = text.replace("’", "'").replace("‘", "'")
    for match in BRETON_WORD.finditer(text):
        # The letters after an ordinal's digits belong to the number (2vet, 1añ).
        if match.start() > 0 and text[match.start() - 1].isdigit():
            continue
        word = match.group(0)
        whole = breton_word(word, ranks, names) if "-" in word else None
        if whole is not None and (whole in ranks or whole in names):
            out.append(whole)
            continue
        for part in word.split("-"):
            if part:
                out.extend(breton_part(part, ranks, names))
    return out


def breton_name_pattern(name):
    """A name of several words as the text writes it, also mutated (Sant-Brieg, Kemper, e Gemper, da Vrest)."""
    first, rest = name[0].lower(), name[1:]
    spelled = [first.upper() + rest] + [w.capitalize() + rest for w, radical in BRETON_MUTATIONS if radical == first]
    return re.compile(r"(?<![^\W\d_'])(?:" + "|".join(map(re.escape, spelled)) + r")(?![^\W\d_])")


# Maltese words as MalteseParser reads them: letters and the apostrophe (ta', seta'), cut at a hyphen (il-kelb is il +
# kelb, tad-dar tad + dar), and with a word cut short before another cut off it (f'Malta is f' + Malta, x'inhu x' + inhu);
# the abbreviations the reader keeps with their full stop (Sur., Dr.) are words the list lacks.
MALTESE_WORD = re.compile(r"Sur\.|Sinj\.|Dr\.|eż\.|Nru\.|[a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ']+", re.IGNORECASE)
MALTESE_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "´": "'", "`": "'"})


def maltese_tokens(text):
    out = []
    for match in MALTESE_WORD.finditer(text.translate(MALTESE_APOSTROPHES)):
        word = match.group(0)
        while len(word) > 2 and word[1] == "'" and word[0].lower() in "fbmxst" and word[2].isalpha():
            out.append(word[:2])
            word = word[2:]
        out.append(word)
    return out


# Afrikaans words as the reader cuts them (its wordCharacters in AddedLanguages.kt): Latin letters with every accent
# (ná, dít, appèl, brûe, ŉ) and the apostrophe, which its characterSubstitutions write for ’ ‘ ´ `, so 'n, ma's and a quote's
# ' stay on their word; cut at a hyphen. The abbreviations it keeps with their full stop (mnr., asb., bv.) are words the
# list lacks.
AFRIKAANS_WORD = re.compile(r"a\.g\.v\.|afk\.|Afr\.|asb\.|bv\.|i\.p\.v\.|mev\.|mnr\.|[a-zA-ZÀ-ÖØ-öø-ȳ']+", re.IGNORECASE)
AFRIKAANS_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "´": "'", "`": "'"})


# The header of a lesson's questions, one per language: after it, a question and its answer on a line each, in turn.
# The app cuts them off the text into a stage of their own (LessonQuestions.kt holds the same headers).
QUESTION_HEADERS = {
    h.replace("\u00a0", " ") for h in (
        "أسئلة:", "Въпроси:", "Pitanja:", "Preguntes:", "Otázky:", "Cwestiynau:", "Spørgsmål:", "Fragen:",
        "Ερωτήσεις:", "Ἐρωτήσεις:", "Questions:", "Demandoj:", "Preguntas:", "Küsimused:", "پرسش\u200cها:", "Kysymykset:",
        "Questions :", "Ceisteanna:", "Ceistean:", "שאלות:", "सवाल:", "Kérdések:", "Հարցեր\u2024", "Հարցեր։",
        "Pertanyaan:", "Spurningar:", "Domande:", "質問：", "კითხვები:", "질문:", "Quaestiones:", "Klausimai:",
        "Прашања:", "Vragen:", "Spørsmål:", "Pytania:", "Perguntas:", "Întrebări:", "Вопросы:", "Vprašanja:",
        "Frågor:", "คำถาม:", "សំណួរ៖", "Mga tanong:", "Sorular:", "Запитання:", "問題：", "问题：", "wile sona:",
        "Câu hỏi:", "Pyetje:", "Govynnow:", "פֿראַגעס:", "Асуултууд:", "Feyshtyn:", "ຄຳຖາມ:", "Jautājumi:",
        "Goulennoù:", "ಪ್ರಶ್ನೆಗಳು:", "Nā nīnau:", "Galderak:", "Пытанні:", "Mistoqsijiet:", "Soalan:", "প্রশ্ন:",
        "Maswali:", "Сұрақтар:", "Suallar:", "Vrae:", "سوالات:",
        "கேள்விகள்:", "ਸਵਾਲ:", "ప్రశ్నలు:", "प्रश्नहरू:", "پوښتنې:", "પ્રશ્નો:", "ප්\u200dරශ්න:", "Tambayoyi:", "प्रश्न:", "Imibuzo:", "Su'aalo:", "Savollar:", "Àwọn ìbéèrè:", "မေးခွန်းများ:",
        "ጥያቄዎች፦", "ጥያቄዎች:",
    )
}


def questions_problem(text):
    """Why the app could not cut a lesson's questions off its text, or None when it can."""
    lines = text.split("\n")
    headers = [i for i, line in enumerate(lines) if line.strip().replace("\u00a0", " ") in QUESTION_HEADERS]
    if not headers:
        return "no questions: end the text with the header and a question and its answer on a line each"
    if len(headers) > 1:
        return "the questions' header is written more than once"
    qa = [line for line in lines[headers[0] + 1:] if line.strip()]
    if len(qa) < 2 or len(qa) % 2:
        return f"{len(qa)} lines after the questions' header: write each question and its answer on a line each"
    return None


# The Finnic languages join case endings, possessive suffixes and clitics to a word (taloissammekin, "in our houses
# too"), more forms than a list can hold. Their rules, per language (an Estonian entry fills in its own):
# - questions: the header of a lesson's questions, which is layout, not a word;
# - clitics: the particles joined at a word's end, at most two (onkohan is on + ko + han), the outermost first;
# - possessives: the possessive suffixes, which come before the clitics (kotiinsakin is kotiin + sa + kin). Before one
#   a word's final -n or -t drops (taloni is talo, talon or talot + ni; kotiini is kotiin + ni) and the translative's
#   -ksi becomes -kse- (talokseni), and the third person is also a vowel lengthened + n after a case ending in a
#   vowel (talossaan, taloaan, tehdäkseen);
# - name_endings: the case endings a name takes (Liisan, Liisalle, Tampereella), after at most two letters of a stem
#   changed by the ending (Helsinki, Helsingissä; Turku, Turussa; Lahti, Lahdessa);
# - hyphen_endings: whether an ending is joined to a number or an abbreviation with a hyphen (Estonian 5-le, 1990-ndatel,
#   EL-i), where it goes with them.
FINNIC = {
    "fi": {
        "questions": "Kysymykset:",
        "clitics": ("kaan", "kään", "kin", "hans", "häns", "han", "hän", "kos", "kös", "pas", "päs", "pa", "pä", "ko",
                    "kö"),
        "possessives": ("nsa", "nsä", "mme", "nne", "ni", "si"),
        "long_possessive": True,
        "name_endings": ("n", "a", "ä", "ta", "tä", "ssa", "ssä", "sta", "stä", "an", "en", "in", "on", "un", "yn", "än",
                         "ön", "seen", "lla", "llä", "lta", "ltä", "lle", "na", "nä", "ksi", "tta", "ttä", "t"),
    },
    # Estonian has no possessive suffixes; its clitic is -gi/-ki (minagi, sealgi, keegi's kellelgi), and a name takes the
    # cases on its genitive stem (Mari, Marile, Mariga; Tallinn, Tallinna, Tallinnas; Saaremaa, Saaremaal; Peipus, Peipsil).
    "et": {
        "questions": "Küsimused:",
        "clitics": ("gi", "ki"),
        "possessives": (),
        "name_endings": ("a", "e", "i", "u", "d", "t", "de", "te", "id", "sse", "s", "st", "le", "l", "lt", "ks", "ni",
                         "na", "ta", "ga", "desse", "des", "dest", "dele", "del", "delt", "deks", "dega"),
        "hyphen_endings": True,
    },
}
FINNIC_VOWELS = "aeiouyäöå"
# A word with a hyphen (linja-auto, EU-maa) is one word, outside the list unless listed; the ending after digits
# (1990-luvulla) is a word of its own. An ending joined to an abbreviation or a number with a colon (tv:ssä, EU:n,
# 5:een) goes with it.
FINNIC_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*(?:-[^\W\d_]+(?:['’][^\W\d_]+)*)*", re.UNICODE)


def finnic_tokens(text, code="fi"):
    if FINNIC.get(code, {}).get("hyphen_endings"):
        # An ending after a number (5-le, 1990-ndatel) is the number's; after an abbreviation (EL-i, SMS-iga), the
        # abbreviation's.
        text = re.sub(r"(?<=\d)-[^\W\d_]+", "", text)
        text = re.sub(r"(?<![^\W\d_])([^\W\d_a-zõäöüšž]{2,})-[^\W\d_]+", r"\1", text)
    text = re.sub(r"(?<=[^\W_]):[^\W\d_]+", "", text)
    return [m.group(0) for m in FINNIC_WORD.finditer(text)]


def finnic_possessive_bases(stem, rules):
    """The words [stem] may be with its possessive suffix off: taloni is talo, talon or talot; kotiinsa is kotiin;
    talokseni is taloksi; tehdäkseni is tehdä; talossaan is talossa."""
    out = []
    for ending in rules["possessives"]:
        base = stem[:-len(ending)]
        if not stem.endswith(ending) or len(base) < 2:
            continue
        out += [base, base + "n", base + "t"]
        if base.endswith("kse"):
            out += [base[:-3] + "ksi", base[:-3]]
    if rules.get("long_possessive") and len(stem) > 4 and stem[-1] == "n" and stem[-2] == stem[-3] and stem[-2] in FINNIC_VOWELS:
        base = stem[:-2]
        out.append(base)
        if base.endswith("kse"):
            out += [base[:-3] + "ksi", base[:-3]]
    return out


def finnic_clitic_stems(word, rules):
    """[word] and what it is with one or two clitics off (onkohan: onko, on)."""
    stems = [word]
    for _ in range(2):
        stems += [s[:-len(c)] for s in stems for c in rules["clitics"] if s.endswith(c) and len(s) - len(c) >= 2]
    return list(dict.fromkeys(stems))


def finnic_base(word, code, ranks):
    """The listed form an unlisted Finnic word is with its clitics and possessive suffix off, or None; of several, the
    one with the least cut off."""
    rules = FINNIC[code]
    found = []
    for stem in finnic_clitic_stems(word, rules):
        for base in ([stem] if stem != word else []) + finnic_possessive_bases(stem, rules):
            if base in ranks:
                found.append(base)
    return max(found, key=len) if found else None


def finnic_name(word, code, names):
    """Whether a lowercased Finnic word is a name of [names] with case endings, a possessive suffix or clitics
    (liisalle, tampereella, helsingissä, turkuunkin), or with an ending after an apostrophe (Joe'n)."""
    rules = FINNIC[code]
    head = re.split("['’]", word)[0]
    if head != word and head in names:
        return True
    endings = "|".join(sorted(map(re.escape, rules["name_endings"]), key=len, reverse=True))
    rest_pattern = re.compile(r"[^\W\d_]{0,2}(?:" + endings + ")")
    for stem in finnic_clitic_stems(word, rules):
        for candidate in [stem] + finnic_possessive_bases(stem, rules):
            for name in names:
                for cut in range(3):
                    prefix = name[:len(name) - cut]
                    if len(prefix) >= 3 and candidate.startswith(prefix) and rest_pattern.fullmatch(candidate, len(prefix)):
                        return True
    return False


# Characters OpenCC has only as simplified that Hong Kong writes too: 吓 and 晒 are Cantonese words, the rest its standard forms.
HONG_KONG_FORMS = set("吓晒群床秘峰灶痴霉")
# A character named in quotes is spoken of, not written with (the radical 「气」).
NAMED_CHARACTER = re.compile("「.」")
_simplified_only = set()
_courses_in = {}


def simplified_characters(text):
    """The characters of [text] used only in simplified writing: in OpenCC's table with no traditional form of their own."""
    if not _simplified_only:
        for line in open(os.path.join(OPENCC, "STCharacters.txt"), encoding="utf-8"):
            key, _, values = line.rstrip("\n").partition("\t")
            if key and key not in values.split(" ") and key not in HONG_KONG_FORMS:
                _simplified_only.add(key)
    return sorted(set(NAMED_CHARACTER.sub("", text)) & _simplified_only)


# Toki Pona writes its sentences in lowercase: a capital marks a name, an adjective after its head noun (jan Sonja,
# ma Kanata, toki Inli), shaped as Toki Pona words: syllables of a consonant and a vowel with an optional final n, the
# first without a consonant if it likes, and no ji, ti, wo, wu or n before n or m.
TOK_NAME = re.compile(r"(?!.*(?:ji|ti|wo|wu|nn|nm))[jklmnpstw]?[aeiou]n?(?:[jklmnpstw][aeiou]n?)*")


def toki_pona_words(toks, ranks):
    """The words of a Toki Pona text with each name as a name, and what is wrong with its capitals."""
    problems, out = [], []
    for t in toks:
        if not t[:1].isupper():
            out.append(t)
        elif t.lower() in ranks:
            problems.append(f"'{t}' is a word of the list written with a capital: only names take one")
            out.append(t)
        else:
            if not TOK_NAME.fullmatch(t.lower()):
                problems.append(f"the name '{t}' is not shaped as a Toki Pona word: write its Toki Pona form")
            out.append("\u0000name")
    return sorted(set(problems), key=problems.index), out


def courses_in(folder):
    """The courses of [folder], read once: a pack's check reads them all for each course."""
    if folder not in _courses_in:
        _courses_in[folder] = [json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(folder, "yue-*.json"))]
    return _courses_in[folder]


def check_cantonese(path, course):
    """The lessons of a Cantonese course: their length in words as the reader cuts them, their new words, their script."""
    others = courses_in(os.path.dirname(os.path.abspath(path)))
    ranks = dict(load_list("yue")[0])
    # The taught words the list lacks are in the dictionary pack, whose words the reader cuts by at this rank (SegmentingParser.UNRANKED).
    for other in others + [course]:
        for lesson in other["lessons"]:
            for new in lesson.get("newWords", []):
                ranks.setdefault(new, 50_000)
    up_to = course["rankUpTo"]
    shortest, longest = rules(up_to)[1:]
    # Its particles, and the spoken words the list lacks, cut into more words than the languages the lengths were set for.
    longest = longest * 5 // 4
    names = sorted(course.get("names", []), key=len, reverse=True)
    taught = {new for other in others if other["rankUpTo"] < up_to for lesson in other["lessons"] for new in lesson.get("newWords", [])}
    seen_new = set()
    ok = True
    report = []
    written = [course["title"], course["description"]] + course.get("names", [])
    for found in simplified_characters("".join(written)):
        ok = False
        report.append(f"course: simplified character '{found}'")
    for i, lesson in enumerate(course["lessons"], start=1):
        text = re.sub(r"(?m)^問題：", "", lesson["text"])
        whole_names = 0
        for name in names:
            whole_names += text.count(name)
            text = text.replace(name, " ")
        count = len(chinese_tokens(text, ranks, "yue")) + whole_names
        problems = []
        if (qa_problem := questions_problem(lesson["text"])) is not None:
            problems.append(qa_problem)
        if not shortest <= count <= longest:
            problems.append(f"{count} words, needs {shortest}-{longest}")
        for new in lesson.get("newWords", []):
            if new not in lesson["text"]:
                problems.append(f"new word '{new}' is not in the text")
            if new in taught:
                problems.append(f"new word '{new}' was taught in an earlier course")
            elif new in seen_new:
                problems.append(f"new word '{new}' was introduced in an earlier lesson")
            seen_new.add(new)
        for found in simplified_characters(lesson["title"] + lesson["text"]):
            problems.append(f"simplified character '{found}'")
        ok = ok and not problems
        report.append(f"lesson {i:2} {'PASS' if not problems else 'FAIL'}  {count} words, {len(lesson.get('newWords', []))} new")
        report.extend("    - " + p for p in problems)
    report.append(f"{len(seen_new)} new words taught")
    print("\n".join(report))
    return ok


def check(path, brief=False):
    course = json.load(open(path, encoding="utf-8"))
    code = course["id"].split("-")[0]
    if code == "yue":
        return check_cantonese(path, course)
    ranks, words = load_list(code)
    verbs = spanish_verb_forms(words) if code == "es" else italian_verb_forms(words) if code == "it" else None
    if code == "gl":
        verbs = galician_verb_forms(words)
    up_to = course["rankUpTo"]
    band_start = up_to - BAND + 1
    need, shortest, longest = rules(up_to)
    # Chinese cuts into more, shorter words than the languages the lengths were set for.
    if code in ("zh", "ja", "ko") and up_to > 4000:
        longest = 700
    names = {fold(code, n.lower()) for n in course.get("names", [])}
    # In Spanish a name of several words or joined by a hyphen (San José, al-Ándalus) counts as one known word wherever it
    # is written whole; the earlier languages count such names word by word, as they were written to.
    long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n or (code in ("it", "ca") and "'" in n)), key=len, reverse=True) if code in ("es", "it", "sr", "nl", "da", "no", "sv", "el", "ar", "he", "ca", "id", "hr", "bs", "bg", "ro", "mk", "fa", "yi", "ms") else []
    # So is an Egyptian one (شرم الشيخ, بور سعيد), and a Levantine one (ساحة الشهدا).
    if code in ("arz", "apc"):
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # So is a Galician one (A Coruña, Santiago de Compostela, O Porriño).
    if code == "gl":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # A Zulu name keeps its capital behind the prefixes it takes (uThemba, kaThemba, noThemba, eGoli, eKwaZulu-Natal): each
    # name counts as one known word wherever it is written, with or without them.
    if code == "zu":
        long_names = sorted(course.get("names", []), key=len, reverse=True)
    # Chinese writes no spaces, so every name is matched whole, the longest first; and so do Thai, Lao and Khmer.
    if code in ("zh", "ja", "th", "km"):
        long_names = sorted(course.get("names", []), key=len, reverse=True)
    # Vietnamese names are made of syllables that are words too (Mai, "tomorrow"; Hà Nội): a name counts where it is
    # written as listed, with its capital, whole, and the same syllable in lower case is the word.
    if code == "vi":
        long_names = sorted(course.get("names", []), key=len, reverse=True)
        names = set()
    if code == "lo":
        long_names = sorted({lao_normalised(n) for n in course.get("names", [])}, key=len, reverse=True)
    if code == "my":
        long_names = sorted({fold(code, n) for n in course.get("names", [])}, key=len, reverse=True)
    if code == "ru":
        names = names | russian_name_forms(course.get("names", []))
    # Mongolian names take the case endings joined (Доржийн, Доржид, Ануг, Ховдоос).
    if code == "mn":
        names = names | mongolian_name_forms(course.get("names", []))
    # A Bengali name takes its case endings and clitics written on (রিনার, রিনাকেও, ঢাকায়); one of several words (নিউ ইয়র্ক)
    # counts as one known word wherever it is written whole.
    if code == "bn":
        names = names | {n + ending for n in names for ending in BENGALI_NAME_ENDINGS}
        long_names = sorted((n for n in course.get("names", []) if " " in n), key=len, reverse=True)
    # A Nepali name takes the postpositions joined (रामको, सीतालाई, काठमाडौंमा, रामहरूसँगै).
    if code == "ne":
        names = names | {n + tail for n in names for tail in frequency_nepali.NOMINAL_TAILS if tail}
    # A Gujarati name takes the postpositions written on (મીનાનો, રાજને, અમદાવાદમાં); one of several words (નવી દિલ્હી) counts
    # as one known word wherever it is written whole.
    if code == "gu":
        names = names | {f for n in names for f in frequency_gujarati.name_forms(n)}
        long_names = sorted((n for n in course.get("names", []) if " " in n), key=len, reverse=True)
    # A Sinhala name takes its endings written on (නිමල්ට, ගාල්ලේ, කොළඹදී); one of several words (ශ්‍රී ලංකාව) counts as one
    # known word wherever it is written whole.
    if code == "si":
        names = names | {n + ending for n in names for ending in SINHALA_NAME_ENDINGS}
        long_names = sorted((n for n in course.get("names", []) if " " in n), key=len, reverse=True)
    # A Marathi name takes its case endings, postpositions and clitics written on (मीराला, पुण्यात, नाशिकमध्ये); one of several
    # words (नवी मुंबई) counts as one known word wherever it is written whole, its last word's endings too.
    if code == "mr":
        names = names | marathi_name_forms(course.get("names", []))
        long_names = sorted((n for n in course.get("names", []) if " " in n), key=len, reverse=True)
    # Kazakh names take the case endings joined (Асқардың, Алматыда, Айгүлге).
    if code == "kk":
        names = names | kazakh_name_forms(course.get("names", []))
    # Uzbek names take the case endings joined (Dilnozaga, Toshkentda), and are read with their oʻ and gʻ as the text is.
    if code == "uz":
        names = names | uzbek_name_forms(course.get("names", []))
    if code == "uk":
        names = names | ukrainian_name_forms(course.get("names", []))
    # A Yiddish name takes the possessive -ס, or -עס after a sibilant, or -'ס (חנהס, מאָריסעס, מאָשע'ס).
    if code == "yi":
        names = names | {n + ending for n in names for ending in ("ס", "עס", "'ס")}
    if code == "be":
        names = names | belarusian_name_forms(course.get("names", []))
    # Armenian names take the article and the case endings (Արամը, Աննայի, Երևանում); a name of several words (Լոս Անջելես)
    # counts as one known word wherever it is written whole.
    if code == "hy":
        names = names | armenian_name_forms(course.get("names", []))
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # Croatian names decline as Serbian ones do (Ana, Ane; Zagreb, Zagrebu; Split, Splitu).
    if code in ("sr", "hr", "bs"):
        names = names | serbian_name_forms(course.get("names", []))
    serbian = croatian_serbianisms(code) if code in ("hr", "bs") else {}
    # A Polish name of several words or with a hyphen (Zielona Góra, Bielsko-Biała) counts as one known word wherever it
    # is written whole; each case form the text uses is listed whole (Zielonej Górze).
    if code == "pl":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # Slovene names decline (Ana, Ane, Ani, Ano; Ljubljana, Ljubljani), and a name of several words (Novo mesto, Murska
    # Sobota) counts as one known word wherever it is written whole.
    if code == "sl":
        names = names | slovene_name_forms(course.get("names", []))
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # Turkish names are lowercased the Turkish way (Işıl, İzmir); one of several words (Kız Kulesi) counts as one
    # known word wherever it is written whole, its suffix too (Kız Kulesi'ne).
    if code == "tr":
        names = {fold(code, turkish_lower(n)) for n in course.get("names", [])}
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # Azerbaijani names are lowercased the Turkish way (İlham, Işıq) and take their endings straight on (Leylanın).
    if code == "az":
        names = {azerbaijani_lower(n) for n in course.get("names", [])}
    # A Finnish name of several words or with a hyphen (Anna-Liisa, Uusi-Seelanti) counts as one known word wherever it is
    # written whole, and each part of a name counts too, with its endings (finnic_name).
    if code in FINNIC:
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
        names = names | {fold(code, part.lower()) for n in course.get("names", []) for part in re.split(r"[\s-]+", n) if part}
    # An Icelandic name of several words or with a hyphen (Bláa lónið, Anna-María) counts as one known word wherever it is
    # written whole; a word the list lacks counts as a name when it is a case form of a name's part (Önnu, Reykjavíkur).
    if code == "is":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
        is_names = icelandic_name_forms(course.get("names", []))
    # So does a Tagalog one (Puerto Princesa, Lapu-Lapu).
    if code == "tl":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # An Irish name of several words (Baile Átha Cliath, Port Láirge) counts as one known word wherever it is written
    # whole, mutated too (i mBaile Átha Cliath, ó Bhaile Átha Cliath).
    if code == "ga":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # So does a Welsh one (Bae Colwyn, ym Mae Colwyn, Ynys Môn).
    if code == "gd":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    if code == "cy":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # And a Breton one (Sant-Brieg, Pont-'n-Abad), mutated too (da Sant-Brieg, e Gemper).
    if code == "br":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n), key=len, reverse=True)
    # And a Maltese one (Ħal Qormi, San Ġwann, Sant'Iljan).
    if code == "mt":
        long_names = sorted((n for n in course.get("names", []) if " " in n or "-" in n or "'" in n or "’" in n), key=len, reverse=True)
    # Hungarian names take their endings unmarked (Annának, Budapestre): each part of a name counts, with its endings.
    if code == "hu":
        names = names | {fold(code, part.lower()) for n in course.get("names", []) for part in n.split()}
        hu_verbs = hungarian_verbs(words)
    # A Basque name of several words (Donibane Lohizune) counts word by word, each part with its case endings (basque_name).
    if code == "eu":
        names = names | {fold(code, part.lower()) for n in course.get("names", []) for part in re.split(r"[\s-]+", n) if part}
    # A Latin word the list lacks counts as a case form of a name (Marcum, Romae) or as the word before its enclitic.
    if code == "la":
        la_names = latin_name_forms(course.get("names", []))
    # An Ancient Greek word the list lacks counts as a name when it is a case form of one (Νικίου, Δημητρίῳ).
    if code == "grc":
        grc_names = grc_name_forms(course.get("names", []))
    seen_new = set()
    ok = True
    report = []
    # Where each new word is taught, by its forms: a Chinese lesson must not use a word a later lesson teaches.
    taught_in = {}
    if code in ("zh", "ja", "ko", "th", "lo", "km", "my"):
        for j, later in enumerate(course["lessons"], start=1):
            for new in later.get("newWords", []):
                key = fold(code, new.lower())
                entry = words.get(key) or next((e for w, e in words.items() if key in e[2]), None)
                for form in [key] + (entry[2] if entry else []):
                    taught_in.setdefault(form, (j, new))
    for i, lesson in enumerate(course["lessons"], start=1):
        text = lesson["text"]
        whole_names = 0
        # The reader knows no names: a Thai or Khmer name must start and end where the reader's words do, or it runs into the words around it.
        run_on = []
        if code in ("th", "km"):
            edges = {at for _, start, end in (thai_spans(text) if code == "th" else khmer_spans(text)) for at in (start, end)}
            run_on = sorted({name for name in long_names for found in re.finditer(re.escape(name), text)
                             if found.start() not in edges or found.end() not in edges})
        # The reader reads Lao in today's spelling, and so does the checker; a name is matched as the reader cuts as Thai's is.
        old_spelling = False
        if code == "lo":
            old_spelling = lao_normalised(text) != text
            text = lao_normalised(text)
            edges = {at for _, start, end in lao_spans(text) for at in (start, end)}
            run_on = sorted({name for name in long_names for found in re.finditer(re.escape(name), text)
                             if found.start() not in edges or found.end() not in edges})
        # The reader reads Burmese Unicode-normalised, and so does the checker; a name must start and end where its words do.
        if code == "my":
            text = fold(code, text)
            edges = {at for _, start, end in burmese_spans(text) for at in (start, end)}
            run_on = sorted({name for name in long_names for found in re.finditer(re.escape(name), text)
                             if found.start() not in edges or found.end() not in edges})
        for name in long_names:
            if code in ("da", "nl", "no", "sv"):
                # The genitive of a name of several words goes with it (Maja Holms, Jan de Vries').
                pattern = re.compile(re.escape(name) + r"(?:['’]s|s|['’])?(?![^\W\d_])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "ga":
                pattern = irish_name_pattern(name)
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "gd":
                pattern = gaelic_name_pattern(name)
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "cy":
                pattern = welsh_name_pattern(name)
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "vi":
                pattern = re.compile(r"(?<![^\W\d_])" + re.escape(name) + r"(?![^\W\d_])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "bn":
                pattern = re.compile(r"(?<![\u0980-\u09ff])" + re.escape(name) + "(?:" + "|".join(BENGALI_NAME_ENDINGS) + r")?(?![\u0980-\u09ff])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "gu":
                endings = sorted({f[len(name):] for f in frequency_gujarati.name_forms(name)}, key=len, reverse=True)
                pattern = re.compile(r"(?<![\u0a80-\u0aff])" + re.escape(name) + "(?:" + "|".join(endings) + r")?(?![\u0a80-\u0aff])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "si":
                pattern = re.compile(r"(?<![\u0d80-\u0dff\u200d])" + re.escape(name) + "(?:" + "|".join(SINHALA_NAME_ENDINGS) + r")?(?![\u0d80-\u0dff\u200d])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "mr":
                *first, last = name.split()
                endings = sorted(frequency_marathi.with_clitics(frequency_marathi.OBLIQUE_TAILS), key=len, reverse=True)
                pattern = re.compile(f"(?<![{MARATHI_LETTERS}])" + re.escape(" ".join(first)) + " (?:"
                                     + "|".join(re.escape(s) for s in sorted(marathi_name_stems(last), key=len, reverse=True))
                                     + ")(?:" + "|".join(map(re.escape, endings)) + f")?(?![{MARATHI_LETTERS}])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "br":
                pattern = breton_name_pattern(name)
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "zu":
                pattern = re.compile(r"(?<![A-Za-z])[A-Za-z]{0,7}?" + re.escape(name) + r"(?![A-Za-z])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            if code == "tr":
                pattern = re.compile(r"(?<![^\W\d_])" + re.escape(name) + r"(?:['’][^\W\d_]+)?(?![^\W\d_])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(" ", text)
                continue
            # A katakana name is not matched inside a longer katakana word (リン in オリンピック).
            if code == "ja" and re.fullmatch(r"[ァ-ヺー]+", name):
                pattern = re.compile(r"(?<![ァ-ヺー])" + re.escape(name) + r"(?![ァ-ヺー])")
                whole_names += len(pattern.findall(text))
                text = pattern.sub(JA_NAME, text)
                continue
            whole_names += text.count(name)
            text = text.replace(name, JA_NAME if code == "ja" else " ")
        # A decade or number ending joined to the digits is a number (Danish 1960'erne, Norwegian 1960-tallet, Swedish 1960-talet).
        if code in ("da", "no"):
            text = re.sub(r"\d+['’][^\W\d_]+", " ", text)
        if code == "no":
            text = re.sub(r"\d+-tall(?:et|ets)?\b", " ", text)
        if code == "sv":
            text = re.sub(r"\d+-tal(?:et|ets|s)?\b", " ", text)
            # Swedish joins an ending to an abbreviation with a colon (tv:n, cd:n): it counts as the abbreviation.
            text = re.sub(r"(?<=[^\W\d_]):[^\W\d_]+", "", text)
        # Greek elides a short word before a vowel (σ' αγαπώ, τ' όνομα, απ' το): it counts as the word it stands for.
        if code == "el":
            text = GREEK_ELISION.sub(lambda m: GREEK_ELIDED[m.group(1).lower()] + " ", text)
            # ό,τι ("whatever") is one word written with a comma.
            text = re.sub(r"([Όό]),τι", r"\1τι", text)
            # An ordinal written with digits (19ος, 19ου, 3η) is a number.
            text = re.sub(r"(?<=\d)(?:ος|ός|ης|ής|ου|ού|ων|ών|ους|ούς|οι|οί|ες|ές|ο|ό|η|ή|α|ά)(?![^\W\d_])", "", text)
        # The header of the questions is the lesson's layout, not one of its words.
        if code == "ja":
            text = text.replace("質問：", "")
        if code == "uk":
            text = re.sub(r"(?m)^Запитання:", "", text)
        if code == "be":
            text = re.sub(r"(?m)^Пытанні:", "", text)
        if code == "sl":
            text = re.sub(r"(?m)^Vprašanja:", "", text)
        if code == "ko":
            text = re.sub(r"(?m)^질문:", "", text)
        if code in ("ar", "arz", "apc"):
            text = re.sub(r"(?m)^أسئلة:", "", text)
        if code == "he":
            text = re.sub(r"(?m)^שאלות:", "", text)
        if code == "yi":
            text = re.sub(r"(?m)^פֿראַגעס:", "", text)
        if code == "hu":
            text = re.sub(r"(?m)^Kérdések:", "", text)
        if code == "ca":
            text = re.sub(r"(?m)^Preguntes:", "", text)
        if code == "id":
            text = re.sub(r"(?m)^Pertanyaan:", "", text)
        if code == "ms":
            text = re.sub(r"(?m)^Soalan:", "", text)
        if code == "mk":
            text = re.sub(r"(?m)^Прашања:", "", text)
        if code == "bg":
            text = re.sub(r"(?m)^Въпроси:", "", text)
        if code == "gl":
            text = re.sub(r"(?m)^Preguntas:", "", text)
        if code in ("hr", "bs"):
            text = re.sub(r"(?m)^Pitanja:", "", text)
        if code == "ro":
            text = re.sub(r"(?m)^Întrebări:", "", text)
        if code == "sq":
            text = re.sub(r"(?m)^Pyetje:", "", text)
        if code in FINNIC:
            text = re.sub(r"(?m)^" + re.escape(FINNIC[code]["questions"]), "", text)
        if code == "is":
            text = re.sub(r"(?m)^Spurningar:", "", text)
        if code == "la":
            text = re.sub(r"(?m)^Quaestiones:", "", text)
        if code == "grc":
            text = re.sub(r"(?m)^Ἐρωτήσεις:", "", text)
        if code == "tl":
            text = re.sub(r"(?m)^Mga tanong:", "", text)
        if code == "haw":
            text = re.sub(r"(?m)^Nā nīnau:", "", text)
        if code == "ga":
            text = re.sub(r"(?m)^Ceisteanna:", "", text)
        if code == "gd":
            text = re.sub(r"(?m)^Ceistean:", "", text)
        if code == "cy":
            text = re.sub(r"(?m)^Cwestiynau:", "", text)
        if code == "kw":
            text = re.sub(r"(?m)^Govynnow:", "", text)
        if code == "gv":
            text = re.sub(r"(?m)^Feyshtyn:", "", text)
        if code == "br":
            text = re.sub(r"(?m)^Goulennoù:", "", text)
        if code == "mt":
            text = re.sub(r"(?m)^Mistoqsijiet:", "", text)
        if code == "af":
            text = re.sub(r"(?m)^Vrae:", "", text)
        if code == "ka":
            text = re.sub(r"(?m)^კითხვები:", "", text)
        if code == "hi":
            text = re.sub(r"(?m)^सवाल:", "", text)
        if code == "pa":
            text = re.sub(r"(?m)^ਸਵਾਲ:", "", text)
        if code == "kn":
            text = re.sub(r"(?m)^ಪ್ರಶ್ನೆಗಳು:", "", text)
        if code == "ta":
            text = re.sub(r"(?m)^கேள்விகள்:", "", text)
        if code == "mr":
            text = re.sub(r"(?m)^प्रश्न:", "", text)
            # A number in Devanagari or Western digits, with the ending written on (१०वी, २०२४मध्ये, ५व्या), is a number.
            text = re.sub(f"[०-९0-9]+[{MARATHI_LETTERS}]*", " ", text)
        if code == "bn":
            text = re.sub(r"(?m)^প্রশ্ন:", "", text)
            # A number in Bengali or Western digits, with the classifier or ending written on (১০টা, ৫ জন's ৫, ২০২৪-এ), is a number.
            text = re.sub(r"[০-৯0-9]+(?:-?[\u0980-\u09ff]+)?", " ", text)
        if code == "si":
            text = re.sub("(?m)^ප්\u200dරශ්න:", "", text)
            # A number with its ending written on (10ට, 2024දී) is a number.
            text = re.sub(r"[0-9\u0de6-\u0def]+(?:-?[\u0d80-\u0dff\u200d]+)?", " ", text)
        if code == "sw":
            text = re.sub(r"(?m)^Maswali:", "", text)
        if code == "te":
            text = re.sub(r"(?m)^ప్రశ్నలు:", "", text)
        if code == "ne":
            text = re.sub(r"(?m)^प्रश्नहरू:", "", text)
        if code == "gu":
            text = re.sub(r"(?m)^પ્રશ્નો:", "", text)
            # A number in Gujarati or Western digits, with a postposition written on (૧૦માં, 2020ની, ૫-૬), is a number.
            text = re.sub(r"[૦-૯0-9]+(?:-?[\u0a80-\u0aff]+)?", " ", text)
        if code == "ha":
            text = re.sub(r"(?m)^Tambayoyi:", "", text)
        if code == "zu":
            text = re.sub(r"(?m)^Imibuzo:", "", text)
        if code == "am":
            text = re.sub(r"(?m)^ጥያቄዎች[፦:]", "", text)
        if code == "so":
            text = re.sub(r"(?m)^Su'aalo:", "", text)
        if code == "th":
            text = re.sub(r"(?m)^คำถาม:", "", text)
        if code == "vi":
            text = re.sub(r"(?m)^Câu hỏi:", "", text)
        if code == "lo":
            text = re.sub(r"(?m)^ຄຳຖາມ:", "", text)
        if code == "km":
            text = re.sub(r"(?m)^សំណួរ៖", "", text)
        if code == "my":
            text = re.sub(r"(?m)^မေးခွန်းများ:", "", text)
        if code == "fa":
            text = re.sub("(?m)^پرسش\u200cها:", "", text)
        if code == "tok":
            text = re.sub(r"(?m)^wile sona:", "", text)
        if code == "ur":
            text = re.sub(r"(?m)^سوالات:", "", text)
        if code == "ps":
            text = re.sub(r"(?m)^پوښتنې:", "", text)
        if code == "yo":
            text = re.sub(r"(?m)^Àwọn ìbéèrè:", "", text)
        if code == "mn":
            text = re.sub(r"(?m)^Асуултууд:", "", text)
        if code == "lv":
            text = re.sub(r"(?m)^Jautājumi:", "", text)
        if code == "kk":
            text = re.sub(r"(?m)^Сұрақтар:", "", text)
        if code == "uz":
            text = re.sub(r"(?m)^Savollar:", "", text)
        if code == "eu":
            text = re.sub(r"(?m)^Galderak:", "", text)
            # A case ending written onto digits (7etan, 2020an, 3ra) is part of the number.
            text = re.sub(r"(?<=\d)[^\W\d_]+", "", text)
        if code == "hy":
            text = re.sub(r"(?m)^Հարցեր[:։․]", "", text)
            # A number's ending written after a hyphen (ժամը 7-ին, 5-րդ, 1990-ական) is part of the number.
            text = re.sub(r"(?<=\d)-[\u0561-\u0587]+", "", text)
        toks = tokens(text, code, ranks, names, verbs, set(words) if code in ("it", "ko", "id", "ms") else None)
        if code == "tok":
            tok_problems, toks = toki_pona_words(toks, ranks)
        # A century or a king's number in capital Roman numerals (siglo XVI, Carlos V) is a number.
        if code in ("es", "ru", "it", "sr", "uk", "ca", "hr", "bs", "bg", "ro", "mk", "be"):
            numerals = sum(1 for t in toks if ROMAN.fullmatch(t))
            toks = [t for t in toks if not ROMAN.fullmatch(t)]
            whole_names += numerals
        # And in Galician (o século XIX).
        if code == "gl":
            numerals = sum(1 for t in toks if ROMAN.fullmatch(t))
            toks = [t for t in toks if not ROMAN.fullmatch(t)]
            whole_names += numerals
        # So is a Polish one (XIX wiek, Jan III Sobieski); a capital I alone is the word i.
        if code == "pl":
            numerals = sum(1 for t in toks if t != "I" and ROMAN.fullmatch(t))
            toks = [t for t in toks if t == "I" or not ROMAN.fullmatch(t)]
            whole_names += numerals
        # And a Latin one (saeculo XXI); a capital I alone is eo's imperative.
        if code == "la":
            numerals = sum(1 for t in toks if t != "I" and ROMAN.fullmatch(t))
            toks = [t for t in toks if t == "I" or not ROMAN.fullmatch(t)]
            whole_names += numerals
        raw_words = [fold(code, t.lower()) for t in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", text)]
        lowered = [fold(code, t.lower()) for t in toks] + ["\u0000name"] * whole_names
        if code == "tr":
            # A language name takes its endings without an apostrophe (Türkçede, Fransızcadan): it counts as the name.
            def tr_name(w):
                copula = TR_COPULA.search(w)
                bare = w[:copula.start()] if copula and copula.start() > 3 else w
                return next((n for n in names if len(n) > 3 and bare.startswith(n) and TR_NOMINAL.fullmatch(bare, len(n))), None)
            lowered = [w if w in ranks or w in names else turkish_base(w, ranks) or tr_name(w) or w for w in lowered]
        # Ukrainian writes у/в and і/й by the sound before (учинив, вчинив): a word the list has only one way counts.
        if code == "uk":
            swap = {"у": "в", "в": "у", "і": "й", "й": "і"}
            lowered = [w if w in ranks or w in names or w[:1] not in swap or swap[w[0]] + w[1:] not in ranks else swap[w[0]] + w[1:] for w in lowered]
        if code == "hu":
            lowered = [w if w in ranks or w in names else hungarian_nominal(w, names) or hungarian_base(w, ranks, hu_verbs, words) or w
                       for w in lowered]
        if code in FINNIC:
            lowered = [w if w in ranks or w in names else finnic_base(w, code, ranks) or ("\u0000name" if finnic_name(w, code, names) else w)
                       for w in lowered]
        if code == "is":
            lowered = [w if w in ranks or w in names or w not in is_names else "\u0000name" for w in lowered]
        if code == "la":
            lowered = [latin_word(w, ranks, names, la_names) for w in lowered]
        if code == "grc":
            lowered = [w if w in ranks or w in names or greek_bare(w) not in grc_names else "\u0000name" for w in lowered]
        if code == "ka":
            lowered = [w if w in ranks or w in names or not georgian_name(w, names) else "\u0000name" for w in lowered]
        if code == "eu":
            lowered = [w if w in ranks or w in names or not basque_name(w, names) else "\u0000name" for w in lowered]
        if code == "az":
            lowered = [azerbaijani_word(w, ranks, names) for w in lowered]
        if code == "fa":
            dictionary = os.path.join(ROOT, "dictionaries", "fa-en.sqlite")
            lowered = [w if w in ranks or w in names else frequency_persian.checker_word(w, ranks, dictionary) or w for w in lowered]
        if code == "arz":
            egyptian_forms(lowered, ranks, words, names)
        if code == "apc":
            levantine_forms(lowered, ranks, words, names)
        # Kannada joins its endings and clitics on (ಮಾಡುತ್ತೇನೆ, ಹುಡುಗನಿಗೆ, ಮನೆಗೂ, ರಾಮನಿಗೆ): a word the list lacks is read by the
        # rules the list was built with (frequency_kannada).
        if code == "kn":
            # A word the course gives as a name (a country, ಇಂಗ್ಲೆಂಡ್) is a name in all its listed forms (ಇಂಗ್ಲೆಂಡ್‌ನ).
            named_forms = {f for n in names if n in words for f in words[n][2]}
            lowered = ["\u0000name" if w in named_forms and w not in names else w for w in lowered]
            lowered = [w if w in ranks or w in names else frequency_kannada.checker_word(w, words, ranks, names) or w for w in lowered]
        # Tamil joins its case endings, clitics and verb endings on and doubles a consonant onto a word before the next
        # (வீட்டிலும், செய்திருக்கிறார், பள்ளிக்குப், ராணியிடம்): a word the list lacks is read by the rules the list was built
        # with (frequency_tamil).
        if code == "ta":
            lowered = [w if w in ranks or w in names else frequency_tamil.checker_word(w, words, ranks, names) or w for w in lowered]
        # A Bengali word with the clitic -ই "just" or -ও "also" written on (দেশেও, আমিই) that the list lacks is read as the
        # form without it.
        if code == "bn":
            lowered = [w if w in ranks or w in names or len(w) < 3 or w[-1] not in "ইও" or w[:-1] not in ranks else w[:-1]
                       for w in lowered]
        # A Marathi word with the clitic -च "just", -ही "also" or -सुद्धा written on (घरीच, मीही) that the list lacks is read as
        # the form without it.
        if code == "mr":
            lowered = [w if w in ranks or w in names else next((b for b in frequency_marathi.unclitic(w) if b in ranks), w)
                       for w in lowered]
            # And one with a case or postposition on a listed word's stem (पिल्लाबद्दल, गल्लीतल्या, ड्रॅगनला) as that word.
            if marathi_stems.get(id(words)) is None:
                marathi_stems[id(words)] = frequency_marathi.checker_stems(words)
            lowered = [w if w in ranks or w in names else frequency_marathi.checker_word(w, marathi_stems[id(words)]) or w
                       for w in lowered]
        # Swahili writes a verb with its markers in front (tutakapokutana) and an adjective with its class prefix (vizuri): a word
        # the list lacks is read by the rules the list was built with (frequency_swahili).
        if code == "sw":
            lowered = [w if w in ranks or w in names else frequency_swahili.checker_word(w, ranks) or w for w in lowered]
        # Telugu joins its endings and clitics on as Kannada does (చేస్తున్నాను, ఇంటికి, అదే, రాముడికి): read by the rules the list
        # was built with (frequency_telugu).
        if code == "te":
            lowered = [w if w in ranks or w in names else frequency_telugu.checker_word(w, words, ranks, names) or w for w in lowered]
        # Gujarati writes the postpositions on (ઘરમાં, રામનો, છોકરાને) and a verb's endings on its stem (કર્યું, કરશે): a word
        # the list lacks is read by the rules the list was built with (frequency_gujarati).
        if code == "gu":
            lowered = [w if w in ranks or w in names else frequency_gujarati.checker_word(w, words, ranks, names) or w for w in lowered]
        # A Sinhala word with a clitic written on (ගෙදරත්, පොතකි) that the list lacks is read as the form without it.
        if code == "si":
            lowered = [w if w in ranks or w in names else frequency_sinhala.checker_word(w, ranks) or w for w in lowered]
        # A Hausa noun's linked form and possessives (gidanmu, motarsa, ɗalibansu) that the list lacks are read as the list's
        # forms they are made on (frequency_hausa).
        if code == "ha":
            lowered = [w if w in ranks or w in names else frequency_hausa.checker_word(w, ranks) or w for w in lowered]
        # Zulu writes a verb with its concords (ngiyambona), a noun with its prefix (nomngane, ngesikhathi) and a pronoun's
        # forms (nabo, kuye): a word the list lacks is read by the rules the list was built with (frequency_zulu); one with a
        # capital after its prefix only as a word the pack writes so (ngoMsombuluko, isiZulu).
        if code == "zu":
            lowered = [w if w in ranks or w in names else
                       frequency_zulu.checker_word(w, ranks, i < len(toks) and any(c.isupper() for c in toks[i][1:])) or w
                       for i, w in enumerate(lowered)]
        # Amharic writes its prepositions and endings onto a word (ለልጆቻችን, የሚሰብሩት, የሳራ) and some letters two ways (ሰ ሠ,
        # ሀ ሐ ኀ): a name with them is a name, and a word the list lacks is read by the rules the list was built with
        # (frequency_amharic).
        if code == "am":
            lowered = [w if w in ranks or w in names else "\u0000name" if frequency_amharic.checker_name(w, names)
                       else frequency_amharic.checker_word(w, ranks) or w for w in lowered]
        # Somali puts its determiners and a verb's person and tense on the end of a word (gurigayaga, qoraysaa) and runs its
        # particles together (waan, loogu): a word the list lacks is read by the rules the list was built with (frequency_somali).
        if code == "so":
            lowered = [w if w in ranks or w in names else frequency_somali.checker_word(w, ranks) or w for w in lowered]
        names_here = names | {"\u0000name"}
        outside = {}
        known = 0
        after_number = False
        for t in lowered:
            # An English possessive ("emma's") counts as its word: the list has few of them.
            if t.endswith(("'s", "’s")) and t not in ranks and len(t) > 2:
                t = t[:-2]
            if t in names_here or (code == "ca" and t in CATALAN_UNLISTED):
                known += 1
                continue
            # A Chinese number written in characters (三, 二十五, 两) is a number, as digits are, and so is a
            # measure word right after one (两 + 遍).
            if code == "zh":
                measure = len(t) == 1 and t in CHINESE_MEASURES and after_number
                after_number = bool(re.fullmatch(r"第?[零〇一二三四五六七八九十百千万亿两几]+", t))
                if measure or CHINESE_NUMBER.fullmatch(t):
                    known += 1
                    continue
            # A Korean number written out (스물, 일흔, 이십만) is a number, as digits are; one syllable (한, 세, 일) is as often a word.
            if code == "ko" and korean_number_word(t):
                known += 1
                continue
            rank = ranks.get(t)
            if rank is not None and rank <= up_to:
                known += 1
            else:
                outside[t] = rank
        coverage = known / max(1, len(lowered))
        problems = [f"the reader runs the name '{name}' into the words around it: rewrite around it" for name in run_on]
        if code == "tok":
            problems += tok_problems
        if code == "lo" and old_spelling:
            problems.append("old spelling: write ຳ, ໜ, ໝ, ຫຼ (not ໍາ, ຫນ, ຫມ, ຫລ)")
        if (qa_problem := questions_problem(lesson["text"])) is not None:
            problems.append(qa_problem)
        # The reader keeps the vowel signs and the tatweel in an Egyptian word: كتاب written with them is another word.
        if code in ("arz", "apc") and EGYPTIAN_MARKS.search(lesson["text"]):
            problems.append("vowel signs or tatweel in the text: write it unvowelled")
        if code == "grc":
            problems += greek_problems(lesson["text"])
        # The list and the dictionary have Bengali in NFC (য় as য + ়): a precomposed ড় ঢ় য় is another word to them.
        if code == "bn" and unicodedata.normalize("NFC", lesson["text"]) != lesson["text"]:
            problems.append("ড় ঢ় or য় typed as one character: write the text in NFC (letter + nukta)")
        # The list has Nepali in NFC: a letter with nukta typed as one character is another word to it.
        if code == "ne" and unicodedata.normalize("NFC", lesson["text"]) != lesson["text"]:
            problems.append("a letter with nukta typed as one character: write the text in NFC (letter + nukta)")
        if code == "si":
            problems += sinhala_problems(lesson["text"])
        # The list and the dictionary have Marathi in NFC, its eyelash ra as ऱ् (दुसऱ्या): the reader reads one typed with a
        # joiner (र् + ZWJ) or a precomposed nukta letter as another word.
        if code == "mr" and unicodedata.normalize("NFC", lesson["text"]) != lesson["text"]:
            problems.append("a nukta letter typed as one character: write the text in NFC (letter + nukta)")
        if code == "mr" and re.search("[\u200c\u200d]", lesson["text"]):
            problems.append("a joiner in the text: write the eyelash ra as ऱ् (दुसऱ्या), with no joiner")
        if coverage < need:
            problems.append(f"coverage {coverage:.1%} < {need:.0%}")
        if not shortest <= len(lowered) <= longest:
            problems.append(f"{len(lowered)} words, needs {shortest}-{longest}")
        # A Bosnian name spelled as an ekavian word (Zenica, zjenica's) is a name.
        for t in sorted({t for t in lowered if t in serbian and not (code == "bs" and t in names)}):
            problems.append(f"'{t}' is ekavian: write {serbian[t]} (ijekavian Bosnian)" if code == "bs" else f"'{t}' is Serbian or ekavian: write {serbian[t]} (ijekavian Croatian)")
        if code == "yi":
            problems.extend(yiddish_spelling_problems(lesson["text"]))
        # The reader keeps a full stop after some Hindi words (है., था.) as part of the word: sentences end with the danda.
        if code == "hi" and re.search(r"[\u0900-\u097f]\.(?!\.)", lesson["text"]):
            problems.append("a sentence ends with '.': write the danda '।'")
        # So does the Punjabi reader (ਸੀ., ਈ.), and the list and the pack have Gurmukhi in NFC (ਸ਼ as ਸ + nukta): a
        # precomposed ਸ਼ ਖ਼ ਗ਼ ਜ਼ ਫ਼ ਲ਼ is another word to them.
        if code == "pa" and re.search(r"[\u0a00-\u0a7f]\.(?!\.)", lesson["text"]):
            problems.append("a sentence ends with '.': write the danda '।'")
        # The list and the pack have Gujarati in NFC and without joiners, which the reader cuts a word at.
        if code == "gu" and unicodedata.normalize("NFC", lesson["text"]) != lesson["text"]:
            problems.append("the text is not in NFC: retype the letters with their signs in Unicode order")
        if code == "gu" and re.search("[\u200c\u200d]", lesson["text"]):
            problems.append("a zero-width joiner in the text: the reader cuts the word there, leave it out")
        if code == "pa" and unicodedata.normalize("NFC", lesson["text"]) != lesson["text"]:
            problems.append("ਸ਼ ਖ਼ ਗ਼ ਜ਼ ਫ਼ or ਲ਼ typed as one character: write the text in NFC (letter + nukta)")
        for t in sorted({t for t in lowered if code in ("hr", "bs") and croatian_joined_future(t, words)}):
            problems.append(f"'{t}' joins the future as Serbian writes it: write {croatian_joined_future(t, words)}")
        for new in lesson.get("newWords", []):
            key = fold(code, new.lower())
            entry = words.get(key)
            # A Chinese word may be written in a simplified spelling the list keeps as a form (着 of 著).
            if entry is None and code == "zh":
                heads = [w for w, (r, _, forms) in words.items() if key in forms and band_start <= r <= up_to]
                if len(heads) == 1:
                    key, entry = heads[0], words[heads[0]]
            if entry is None:
                problems.append(f"new word '{new}' is not in the list")
                continue
            rank, _, forms = entry
            if not band_start <= rank <= up_to:
                problems.append(f"new word '{new}' is rank {rank}, outside {band_start}-{up_to}")
            if key in seen_new:
                problems.append(f"new word '{new}' was introduced in an earlier lesson")
            uses = sum(1 for t in lowered if t == key or t in forms)
            # A word the checker splits (Italian farci is fare + ci) still counts when the list teaches it whole.
            if code == "it":
                uses = max(uses, sum(1 for t in raw_words if t == key))
            if uses < 2:
                problems.append(f"new word '{new}' used {uses}x, needs 2+")
            seen_new.add(key)
        early = sorted({taught_in[t] for t in lowered if t in taught_in and taught_in[t][0] > i})
        for j, new in early:
            problems.append(f"uses '{new}' before lesson {j} teaches it")
        status = "PASS" if not problems else "FAIL"
        ok = ok and not problems
        line = f"lesson {i:2} {status}  {len(lowered)} words, coverage {coverage:.1%}, {len(lesson.get('newWords', []))} new"
        report.append(line)
        for p in problems:
            report.append("    - " + p)
        if outside and (problems or not brief):
            listed = sorted(outside.items(), key=lambda kv: (kv[1] is None, kv[1] or 0))
            report.append("    outside: " + ", ".join(f"{w}({r if r else 'not in list'})" for w, r in listed))
    band = [w for w, (r, _, _) in words.items() if band_start <= r <= up_to]
    # Chinese band words are shown as the courses write them, in simplified characters.
    missing = [w if code == "zh" else words[w][1] for w in band if w not in seen_new]
    report.append(f"band {band_start}-{up_to}: {len(seen_new)} new words taught; not taught ({len(missing)}): {', '.join(missing)}")
    print("\n".join(report))
    return ok


if __name__ == "__main__":
    sys.exit(0 if check(sys.argv[1], brief="--brief" in sys.argv) else 1)
