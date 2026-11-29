"""
Uzbek (Latin script) for the dictionary pack, the frequency list and the course checker.

Uzbek writes oʻ and gʻ with a turned comma (U+02BB) and the tutuq belgisi (ʼ, U+02BC) between letters (maʼno, sanʼat), but
texts type either as ' ` ´ ‘ or ’ as often as not. normalise writes each such mark as the letter it stands for, as the
reader does (UzbekParser.normalized): after o or g and before a letter, the turned comma; after a g ending a word, but for the
ng of keling, the turned comma too (bogʻ); between two other letters, the tutuq belgisi. Any other mark is a quotation mark.
"""
import json
import re

TURNED_COMMA = "ʻ"
TUTUQ = "ʼ"
MARKS = "'`´‘’" + TURNED_COMMA + TUTUQ
# A word as the reader reads it: its word characters (a-z, the Latin-1 and Latin Extended letters up to ȳ, and the two marks).
WORD = re.compile("[a-zA-ZÀ-ÖØ-öø-ȳ" + TURNED_COMMA + TUTUQ + "]+")


def normalise(text):
    """[text] with each apostrophe-like mark of oʻ, gʻ and the tutuq belgisi written as that letter; the length is kept."""
    if not any(c in MARKS for c in text):
        return text
    out = list(text)
    for i in range(1, len(text)):
        if text[i] not in MARKS:
            continue
        before = text[i - 1]
        after_letter = i + 1 < len(text) and text[i + 1].isalpha()
        two_before = text[i - 2] if i >= 2 else None
        if before in "oOgG" and after_letter:
            out[i] = TURNED_COMMA
        elif before in "gG" and two_before is not None and two_before.isalpha() and two_before not in "nN":
            out[i] = TURNED_COMMA
        elif before.isalpha() and after_letter and before not in "oOgG":
            out[i] = TUTUQ
    return "".join(out)


def words(text):
    """The words of [text] as the reader cuts them, normalised."""
    return WORD.findall(normalise(text))


# The corpora counted, as build_frequency_list downloads them: Leipzig's news (2011 and 2020) and Wikipedia sentences, and
# CC-100's web text (Common Crawl pages of 2018), each line once.
LEIPZIG_NEWS = ["uzb_newscrawl_2011_100K", "uzb_news_2020_30K"]
LEIPZIG_WIKIPEDIA = ["uzb_wikipedia_2021_100K"]
CC100 = "https://data.statmt.org/cc-100/uz.txt.xz"
# The CC-100 lines read: its first two million different ones (of about 7 million, some 25 million words).
CC100_LINES = 2_000_000
_CYRILLIC = re.compile("[Ѐ-ӿ]")


# A word written with a capital inside a line this many times as often as without is a name (Jamshid, Toshkent, Navoiy), however
# often a web address or a user name writes it in lowercase (jamshid).
NAME_SHARE = 9


def count_lines(lines, usage=None):
    """
    The words of [lines] as the reader reads them, lowercased, with their counts. A line written in Cyrillic (Uzbek's other
    alphabet) is left out; so is a word written mostly with a capital inside a line (NAME_SHARE), which is a name. [usage], if
    given, gets how each word is written (fold reads it): all its uses ("all"), those in lowercase ("plain"), those with a
    capital after a word of the same sentence ("inside"), and those joined to another word by a hyphen ("joined": shovqin-suron).
    """
    words, capital, plain = {}, {}, {}
    inside, joined = {}, {}
    for line in lines:
        if _CYRILLIC.search(line):
            continue
        text = normalise(line)
        end, last, linked = 0, None, False
        for i, match in enumerate(WORD.finditer(text)):
            word = match.group(0)
            key = word.lower()
            words[key] = words.get(key, 0) + 1
            if word[0] != key[0]:
                if i:
                    capital[key] = capital.get(key, 0) + 1
            else:
                plain[key] = plain.get(key, 0) + 1
            if usage is not None:
                gap = text[end:match.start()]
                if i and word[0] != key[0] and _IN_SENTENCE.fullmatch(gap):
                    inside[key] = inside.get(key, 0) + 1
                if i and gap == "-":
                    if not linked:
                        joined[last] = joined.get(last, 0) + 1
                    joined[key] = joined.get(key, 0) + 1
                    linked = True
                else:
                    linked = False
                end, last = match.end(), key
    if usage is not None:
        usage.update({"all": words, "plain": plain, "inside": inside, "joined": joined})
    return {w: n for w, n in words.items() if capital.get(w, 0) <= NAME_SHARE * plain.get(w, 0) or not capital.get(w, 0)}


# The space, after a comma or not, between two words of one sentence.
_IN_SENTENCE = re.compile(r",?\s+")


def leipzig_sentences(path):
    """A Leipzig corpus's sentences, each once."""
    import io
    import tarfile
    seen = set()
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            sentence = line.rstrip("\n").partition("\t")[2]
            if sentence not in seen:
                seen.add(sentence)
                yield sentence


def cc100_lines(path, limit=CC100_LINES):
    """CC-100's Uzbek lines, each once, up to [limit] of them."""
    import lzma
    seen = set()
    with lzma.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line in seen:
                continue
            seen.add(line)
            yield line
            if len(seen) >= limit:
                break


# The regular forms (paradigms). The English pack's Uzbek tables are made by a template that knows neither the voicing of a
# last k or q before a vowel (yurak, yuragi; qishloq, qishlogʻi), nor the vowel a few nouns drop (oʻgʻil, oʻgʻli; burun,
# burni), nor any form of a verb but its tenses; and of its 4,000 words only 200 are verbs. So, as the Kazakh list is, the
# Uzbek one is grouped by the regular forms of every word of the pack and of Apertium's Uzbek lexicon, which has 33,000 words
# with their kinds (APERTIUM): Uzbek has no vowel harmony, and each ending has one shape, or two after a vowel.

_VOWELS = set("aeiou")


def ends_in_vowel(word):
    return word[-1:] in _VOWELS or word.endswith("o" + TURNED_COMMA)


def _syllables(word):
    return sum(1 for i, c in enumerate(word) if c in _VOWELS)


def dative(stem, ending="ga"):
    """An ending in g (-ga, -gacha, -gan, -guncha) after a stem: k after k, q after q (yurakka, qishloqqa, ekkan, chiqqan)."""
    if stem.endswith("k"):
        return stem + "k" + ending[1:]
    if stem.endswith("q"):
        return stem + "q" + ending[1:]
    return stem + ending


def vowel_stems(word):
    """
    The stems a vowel ending joins: the word, with a last k or q voiced in a word of more than one syllable (yuragi,
    qishlogʻi), and short of the vowel of its last syllable where a few nouns drop it (oʻgʻli, burni, shahri, singlisi).
    """
    stems = [word]
    if _syllables(word) > 1 and word[-1] in "kq":
        stems.append(word[:-1] + ("g" if word[-1] == "k" else "g" + TURNED_COMMA))
    if word in ELIDING:
        stems.append(word[:-2] + word[-1])
    return stems


# The nouns that drop the vowel of their last syllable before a vowel ending (oʻgʻil, oʻgʻli; oʻrin, oʻrni).
ELIDING = {"oʻgʻil", "burun", "ogʻiz", "qorin", "boʻyin", "koʻngil", "singil", "shahar", "oʻrin", "bagʻir", "egin", "qayin"}


CASES = ("ning", "ni", "ga", "da", "dan", "dek", "day", "dagi", "gacha", "niki")
PREDICATIVES = ("man", "san", "miz", "siz", "dir", "lar")


def cases(stem):
    return [dative(stem, c) if c[0] == "g" else stem + c for c in CASES]


def possessives(word):
    """A noun's possessive forms (otam, otasi; kitobim, kitobi; yuragim, oʻgʻlim), without the plural's."""
    if ends_in_vowel(word):
        return [word + e for e in ("m", "ng", "si", "miz", "ngiz")]
    # A word in -iy takes -si as a vowel does (vodiysi, oliysi).
    out = [v + e for v in vowel_stems(word) for e in ("im", "ing", "i", "imiz", "ingiz")]
    return out + [word + "si"] if word.endswith("iy") else out


def noun_forms(word, plural=True):
    """A noun's (adjective's, number's) regular forms: plural, possessives, their cases, and the predicative endings."""
    out = set()
    bases = [word] + ([word + "lar"] if plural else [])
    for base in bases:
        out.add(base)
        out.update(cases(base))
        out.update(base + e for e in PREDICATIVES)
        out.add(base + "da" + "gi")
        # Those there (nafaqadagilar, uydagilarga).
        out.update(base + "dagi" + e for e in ("lar", "larni", "larga", "larning", "lardan", "ni", "ga", "dan"))
        for p in possessives(base) + [base + "lari"] if base == word else [base + e for e in ("im", "ing", "i", "imiz", "ingiz")]:
            out.add(p)
            out.update(cases(p))
            out.update(p + e for e in ("man", "san", "miz", "siz", "dir"))
    # Its -lik (yaxshilik), -li (suvli), -siz (suvsiz) and -cha (oʻzbekcha) words, where the lexicon has none of their own.
    for made in (word + "lik", word + "li", word + "siz", word + "cha", word + "chilik"):
        out.add(made)
    lik = word + "lik"
    out.update(cases(lik) + [lik + "lar", word + "ligi", word + "ligini", word + "ligiga", word + "ligida", word + "ligidan",
                             word + "ligining", word + "liklari"])
    out.discard(word)
    return out


def verb_forms(verb):
    """A verb's regular forms (cited in -moq: bormoq, oʻqimoq, ishlamoq), negated too, with its participles' and verbal noun's."""
    if not verb.endswith("moq") or len(verb) < 5:
        return set()
    stem = verb[:-3]
    out = set()
    out.update(_verb_forms(stem, ends_in_vowel(stem)))
    out.update(_verb_forms(stem + "ma", True, negative=True))
    out.discard(verb)
    return out


def _verb_forms(s, vowel, negative=False):
    out = set()
    persons = ("man", "san", "di", "miz", "siz", "dilar", "sizlar")
    # The infinitive with -chi (intention) and -da (now: bormoqda), and their predicative endings.
    for inf in (s + "moqchi", s + "moqda"):
        out.add(inf)
        out.update(inf + e for e in PREDICATIVES)
        out.update(inf + e for e in ("ydi", "ligi", "ligini"))
    # The present-future: boraman, boradi; oʻqiyman; bormayman. Its stem is the converb (bora, oʻqiy, bormay).
    present = s + ("y" if vowel else "a")
    out.add(present)
    out.update(present + e for e in persons)
    # The past: bordim, bording, bordi, bordik, bordingiz, bordilar.
    out.update(s + "di" + e for e in ("m", "ng", "", "k", "ngiz", "lar", "ngizlar", "ngizmi", "mi"))
    # The progressive: boryapman, boryapti; oʻqiyapti; and the present participle: borayotgan, oʻqiyotgan.
    out.update(s + "yap" + e for e in ("man", "san", "ti", "miz", "siz", "tilar", "sizlar", "di", "timi", "sizmi"))
    ongoing = present + "yotgan" if not vowel else s + "yotgan"
    for p in (ongoing,):
        out.add(p)
        out.update(noun_forms(p))
    out.update((present if not vowel else s) + "yot" + e for e in ("ib", "ir", "ibdi", "irman", "ganda"))
    # The past participle (borgan, chiqqan, ekkan, oʻqigan, bormagan) with its cases, possessives and endings, and -gancha.
    past = dative(s, "gan")
    out.add(past)
    out.update(noun_forms(past))
    out.update({past + "cha", past + "day", past + "dek"})
    # The future participle: boradigan, oʻqiydigan, bormaydigan.
    future = present + "digan"
    out.add(future)
    out.update(noun_forms(future))
    # The aorist: borar, oʻqir; negated bormas; with the endings (borarman, bormasman), and the habitual past made of it
    # (borardim, borardik; bormasdi).
    aorist = s + "s" if negative else s + ("r" if vowel else "ar")
    out.add(aorist)
    out.update(aorist + e for e in PREDICATIVES + ("di", "kan"))
    out.update(aorist + "di" + e for e in ("m", "ng", "k", "ngiz", "lar"))
    if negative:
        out.update({s + "sdan", s + "slik", s + "sligi", s + "sligini", s + "sligiga", s + "slikka", s + "slikni", s + "y", s + "ydi"})
    # The converb in -ib and the evidential past: borib, oʻqib, boribdi, boribman; and of a negated verb, bormabdi.
    converb = s + ("b" if vowel else "ib")
    out.add(converb)
    out.update(converb + e for e in persons + ("dir", "di", "man", "san", "miz", "siz", "dilar"))
    # The converbs -guncha, -gach, -gani (until, after, in order to), -gudek; and the agent -guvchi.
    for e in ("guncha", "gach", "gani", "gudek", "guday", "guvchi", "gulik", "gi", "gim", "ging", "gisi", "gimiz", "gingiz"):
        out.add(dative(s, e))
    # The conditional: borsam, borsa; and with -chi (borsachi).
    out.update(s + "sa" + e for e in ("m", "ng", "", "k", "ngiz", "lar", "chi", "ydi", "ydim", "m-u"))
    # The imperatives: bor, boring, boringiz, borgin, borsin, boray, boraylik; oʻqing, oʻqisin, oʻqiy, oʻqiylik; and with -chi.
    out.add(s)
    polite = s + ("ng" if vowel else "ing")
    out.update({polite, polite + "iz", polite + "lar", polite + "chi", polite + "izchi", s + "chi", dative(s, "gin"), s + "sin",
                s + "sinlar", present + ("" if vowel else "y"), present + ("lik" if vowel else "ylik"),
                present + ("in" if vowel else "yin")})
    # The verbal noun: borish, oʻqish, with its cases and possessives (borishga, borishi, borishini); negated, bormaslik.
    if not negative:
        noun = s + ("sh" if vowel else "ish")
        out.add(noun)
        out.update(noun_forms(noun))
        # The agent in -uvchi (boruvchi; oʻqi + uvchi is oʻquvchi, ishla + vchi ishlovchi), with its forms.
        agent = s[:-1] + "uvchi" if s.endswith("i") else s[:-1] + "ovchi" if s.endswith("a") else s + ("vchi" if vowel else "uvchi")
        out.add(agent)
        out.update(noun_forms(agent))
    return out


def derived_verbs(verb, words=()):
    """
    The passive, reflexive, reciprocal and causative verbs regularly made from a verb (oʻqilmoq, yozilmoq, koʻrishmoq, oʻqitmoq);
    the passive of a causative that is one of [words] is that word's (chaqirilmoq of chaqirmoq, not of chaqmoq).
    """
    if not verb.endswith("moq") or len(verb) < 5:
        return set()
    s = verb[:-3]
    if ends_in_vowel(s):
        made = [s + "l", s + "n", s + "sh", s + "t", s + "tir"]
    else:
        made = [s + ("in" if s.endswith("l") else "il"), s + "in", s + "ish", s + "tir", s + "dir", s + "giz", s + "ir", s + "iz"]
    made += [m + "il" for m in made if m.endswith(("tir", "dir", "t", "giz", "iz", "ir")) and m + "moq" not in words]
    return {m + "moq" for m in made if m + "moq" != verb}


# The copula's forms, of its stem e- (emoq): was, were; it is said.
COPULA = "edi edim eding edik edingiz edilar ediyu ediku edimi emish emishlar emishman emishsan".split()


def passive_of(verb, pos):
    """
    The verb [verb] (cited in -moq) is the passive, reflexive or reciprocal of, made with -il, -in, -l, -n, -ish or -sh, if a verb
    of [pos], else None.
    """
    s = verb[:-3]
    for endings, base, after_vowel in ((("il", "in"), s[:-2], False), (("l", "n"), s[:-1], True), (("yil", "yin"), s[:-3], True),
                                       (("ish",), s[:-3], False), (("sh",), s[:-2], True)):
        if s.endswith(endings) and len(base) > 1 and "verb" in pos.get(base + "moq", ()) and ends_in_vowel(base) == after_vowel:
            return base + "moq"
    return None


# The particles written onto a word: the question -mi, -chi "and what about", -ku, -gina "only".
CLITICS = ("mi", "chi", "ku", "gina")


def with_clitics(form):
    """A form with the question -mi, -chi, -ku, -gina (only) and -u/-yu (and) written onto it; none onto a letter alone (u)."""
    if len(form) < 2:
        return set()
    out = {form + c for c in CLITICS}
    out.add(form + ("yu" if ends_in_vowel(form) else "u"))
    return out


# The counter ta (beshta, 5 ta) and its cases, which take no other endings.
PRONOUNS_TA = "tasi tadan taga tani tasida tasini tasiga tasidan tasining tacha tagina"
# The personal and demonstrative pronouns' cases, which the pack's tables make as a noun's (menning, uga).
PRONOUNS = {
    "men": "mening menga meni menda mendan mendek meniki menimcha menman",
    "sen": "sening senga seni senda sendan sendek seniki sencha",
    "u": "uning unga uni unda undan undek uniki",
    "biz": "bizning bizga bizni bizda bizdan bizdek bizniki bizlar bizlarning bizlarga bizlarni bizlarda bizlardan bizningcha",
    "siz": "sizning sizga sizni sizda sizdan sizdek sizniki sizlar sizlarning sizlarga sizlarni sizlarda sizlardan sizningcha",
    "ular": "ularning ularga ularni ularda ulardan ulardek",
    "bu": "buning bunga buni bunda bundan bular bularning bularga bularni bularda bulardan bundek",
    "shu": "shuning shunga shuni shunda shundan shular shularning shularga shularni shularda shulardan shundek shuki",
    "oʻsha": "oʻshaning oʻshanga oʻshani oʻshanda oʻshandan oʻshalar oʻshalarning oʻshalarga oʻshalarni",
    "kim": "kimning kimga kimni kimda kimdan kimlar kimlarning kimlarga kimlarni kimsan kimman kimsiz",
    "necha": "nechada nechaga nechadan nechasi nechasini nechasida nechani",
    "nechta": "nechtasi nechtadan nechtasini nechtaga",
    "nima": "nimaning nimaga nimani nimada nimadan nimalar nimalarni nimasi nimasini nimang nimam",
    "ta": PRONOUNS_TA,
    # The particle ekan "it seems, it turns out" takes the endings of a participle (bilmas ekanman, kelgan ekanini).
    "ekan": "ekani ekanini ekaniga ekanidan ekanida ekanim ekanimni ekaning ekaningni ekanimiz ekanimizni ekaningiz "
            "ekaningizni ekanlari ekanlarini ekanligi ekanligini ekanligiga ekanligidan ekanlik ekanman ekansan ekanmiz "
            "ekansiz ekanlar ekanda ekanki",
    # And kimdir, nimadir "someone, something" take theirs before -dir (kimgadir, nimanidir).
    "kimdir": "kimlardir kimgadir kimnidir kimdandir kimningdir kimdadir",
    "nimadir": "nimalardir nimagadir nimanidir nimadandir nimaningdir nimadadir",
    "oʻz": "oʻzim oʻzing oʻzi oʻzimiz oʻzingiz oʻzlari oʻzimni oʻzingni oʻzini oʻzimizni oʻzingizni oʻzlarini oʻzimga "
           "oʻzingga oʻziga oʻzimizga oʻzingizga oʻzlariga oʻzimda oʻzida oʻzimizda oʻzingizda oʻzlarida oʻzimdan oʻzingdan "
           "oʻzidan oʻzimizdan oʻzingizdan oʻzlaridan oʻzimning oʻzingning oʻzining oʻzimizning oʻzingizning oʻzlarining "
           "oʻzlar oʻzicha oʻzingizni",
}


# Apertium's Uzbek lexicon (GPL-3.0), at a fixed commit: its words, each with the kind its continuation class gives. The English
# pack has about 3,700 Uzbek words; many of the commonest (ham, ushbu, orqali, asosiy, qarshi) are not among them.
APERTIUM = "https://raw.githubusercontent.com/apertium/apertium-uzb/1bdee4a38c357226176d516ae533c43f8ecb045b/apertium-uzb.uzb.lexc"
APERTIUM_KINDS = [
    (re.compile(r"^(?:V|VERB)-"), "verb"), (re.compile(r"^N1(?:-NAT|-PL)?$"), "noun"), (re.compile(r"^A[0-9]"), "adj"),
    (re.compile(r"^ADV"), "adv"), (re.compile(r"^PAREN$"), "adv"), (re.compile(r"^IJ$"), "intj"), (re.compile(r"^C[ACS]"), "conj"),
    (re.compile(r"^POST"), "prep"), (re.compile(r"^PRON"), "pron"), (re.compile(r"^DET"), "det"), (re.compile(r"^NUM$"), "num"),
    (re.compile(r"^(?:QST|MOD)"), "particle"),
]
_ENTRY = re.compile(r"^([^\s:!%<>]+):(\S+)\s+(\S+)\s*;")


def apertium_words(path):
    """
    The lexicon's words in its Common lexicon as the list writes them (a verb with -moq), each with its kinds. Its verbal nouns
    (oshirish, foydalanish: N1-VN) are left to their verbs, as the pack's are. Most of its entries were filed under a class by
    a classifier, whose confidence their comment gives; a verb only so filed, of a stem that is another kind of word too
    (uchun-, til-, et- "meat"), is often a made-up one (DOUBTFUL_VERBS), which load keeps only where texts use its forms (etdi,
    etgan: etmoq "to do"); a verb glossed by hand (qozon- "to win") is kept.
    """
    words, guessed_verbs, hand_verbs, others, mistakes = {}, set(), set(), set(), set()
    with open(path, encoding="utf-8") as f:
        common = False
        for line in f:
            if line.startswith("LEXICON "):
                common = line.split()[1] == "Common"
                continue
            match = common and _ENTRY.match(line.strip())
            if not match:
                continue
            lemma, cls = normalise(match.group(1)), match.group(3)
            # A misspelling or a piece of a word (mas, lari: MIST) is no word, under whatever other class it is filed too.
            if cls == "MIST":
                mistakes.add(lemma)
                continue
            kind = next((k for pattern, k in APERTIUM_KINDS if pattern.search(cls)), None)
            if kind is None or lemma != lemma.lower() or not WORD.fullmatch(lemma) or len(lemma) < 2:
                continue
            words.setdefault(lemma + "moq" if kind == "verb" else lemma, set()).add(kind)
            gloss = _GLOSS.search(line)
            if gloss:
                LEXICON_GLOSSES.setdefault(lemma + "moq" if kind == "verb" else lemma, []).append(gloss.group(1))
            if kind == "verb":
                (guessed_verbs if _GUESSED.search(line) else hand_verbs).add(lemma)
            else:
                others.add(lemma)
    for stem in guessed_verbs - hand_verbs:
        GUESSED_VERBS.add(stem + "moq")
        if stem in others:
            DOUBTFUL_VERBS.add(stem + "moq")
    for word in MISFILED | mistakes:
        words.pop(word, None)
    return words


# The lexicon's verbs glossed by hand that are misspelled (organ- "to learn" for oʻrgan-, togʻ- "to give birth" for tugʻ-) or
# no verb (kerak- "to require" for kerak).
MISFILED = {"organmoq", "togʻmoq", "kerakmoq"}


# The verbs only the lexicon's classifier filed, and those of them of a stem that is another kind of word too.
GUESSED_VERBS = set()
DOUBTFUL_VERBS = set()
# How common the plain forms of such a verb must be together (its past, perfect and present third persons, its converb in -ib)
# for it to be kept: about 50 uses in the 47 million words counted.
DOUBTFUL_SHARE = 1e-6


def finite_forms(verb):
    """A verb's commonest forms that no noun has: bordi, borgan, boradi, borib, bormoqda, boryapti (of bormoq)."""
    s = verb[:-3]
    vowel = ends_in_vowel(s)
    return {s + "di", dative(s, "gan"), s + ("ydi" if vowel else "adi"), s + ("b" if vowel else "ib"), s + "moqda", s + "yapti"}


# The English gloss the comment of an entry glossed by hand gives ("to pour"), and those glosses by word.
_GLOSS = re.compile(r'!\s*(?:!\s*)?"([^"]+)"')
LEXICON_GLOSSES = {}
# A classifier's confidence, as the comment of the entries it filed gives it.
_GUESSED = re.compile(r";\s*!\s*[01]\.\d+\s*$")


# The words of two letters the lexicon has that are words: the counter ta (beshta, 5 ta) and yo "or".
SHORT = {"ta", "yo"}
# Seen forms: when set (the builder sets it to the corpus's forms before load), only these of the generated forms are kept.
SEEN = None
# The words the Apertium lexicon adds, which the pack has no entry for.
LEXICON_ONLY = set()
_NOMINAL = {"noun", "adj", "num"}
# Words the pack has as another kind that take the noun endings too (hamma, hammasi; koʻp, koʻpi; bor, bori).
NOMINAL_ALSO = {"hamma", "barcha", "koʻp", "bor", "yoʻq", "kerak", "har", "ayrim", "baʼzi", "boshqa", "biri", "bari", "qarshi",
                "avval"}
# Spellings that are a form of a common word, though the pack or the lexicon has them as a rarer word of their own.
OVERRIDES = {"qil": ["qilmoq"]}
# bora "regard" (borasida "as regards"), no form of bormoq for being spelled as its converb.
OVERRIDES.update({form: ["bora"] for form in "bora borasida borada borasidagi boradagi".split()})
OVERRIDES.update({form: ["bormoq"] for form in "boraman borasan boramiz borasiz boramanmi borasanmi boramizmi borasizmi".split()})
# toʻladi is toʻlamoq's "paid" as often as toʻlmoq's "fills"; boʻyi "low" and boʻyida "along" are boʻy's "its side, by its
# side".
OVERRIDES.update({"toʻladi": ["toʻlmoq", "toʻlamoq"], "boʻyi": ["boʻy"], "boʻyida": ["boʻy"], "boʻyidagi": ["boʻy"]})
# The pack's table for chaqmoq has two of chaqirmoq's passive forms.
OVERRIDES.update({form: ["chaqirmoq"] for form in ("chaqirilmaganiga", "chaqirilishimdan")})
# Verbs the pack has as another kind only (toʻlamoq "to pay", as a noun), and those neither source has (minmoq "to ride",
# egmoq "to bend", ezmoq "to crush", choʻkmoq "to sink").
VERBS_ALSO = {"toʻlamoq"}
VERBS_MISSING = {"minmoq", "egmoq", "ezmoq", "choʻkmoq"}
# Words only the lexicon has that are words of their own, though spelled as another's form: quti "box" (qut "luck"), ini
# "younger brother" (in "nest").
OWN_WORDS = {"quti", "ini"}


def regular_forms(word, kinds):
    out = set()
    if "verb" in kinds and word.endswith("moq"):
        out |= verb_forms(word)
    # A little word the lexicon also has as a noun (ham "also") takes no noun endings.
    if kinds & _NOMINAL and not kinds & {"conj", "prep", "particle"} or word in NOMINAL_ALSO:
        out |= noun_forms(word)
    if kinds & {"adj", "adv"}:
        out.update({word + "roq", word + "roqdir", word + "roqqa", word + "gina"})
    if kinds & {"adv", "prep"}:
        out.add(word + "gi")
    # A number with the counter ta (ikkita, beshta, ikkitasi), but for bir, whose is bitta.
    if "num" in kinds and word != "bir":
        out.update([word + "ta"] + [word + e for e in PRONOUNS_TA.split()])
    return out


def _mass(forms):
    seen = SEEN if isinstance(SEEN, dict) else {}
    return sum(seen.get(f, 0) for f in forms)


_OWN_KINDS = _NOMINAL | {"verb", "adv", "pron", "prep", "conj", "det", "intj", "particle"}


# How common a word must be, against a word only the lexicon has that is its regular form, to take that word as its form: a
# fifth as common takes instituti (institut), oʻgʻli (oʻgʻil), oshirish (oshirmoq), but not dollar (dol "gate"), kurash
# "struggle" (kuramoq "to shovel"), yoʻnalish "direction" (yoʻnalmoq).
FOLD_SHARE = 0.2


def derived_words(word, kinds):
    """The words made from [word] that are no inflection of it: its -lik, -li, -siz, -cha words, comparatives and -gi words,
    and of a verb its stem (the imperative), its converb, aorist and agent (bor, borma, bora, borar, boruvchi)."""
    out = {word + e for e in ("lik", "li", "siz", "cha", "chilik", "roq", "gi", "gina")}
    out |= {f for f in noun_forms(word + "lik")}
    if "verb" in kinds and word.endswith("moq"):
        s = word[:-3]
        out |= {s, s + "ma", s + "a", s + "y", s + "may", s + "ar", s + "r", s + "mas", s + "chi"}
        agent = s[:-1] + "uvchi" if s.endswith("i") else s[:-1] + "ovchi" if s.endswith("a") else s + ("vchi" if ends_in_vowel(s) else "uvchi")
        out |= {agent} | noun_forms(agent)
    return out


def load(db, pos, lemmas, common, lexicon_path):
    """Adds the lexicon's words and the regular forms above to the English pack's [pos], [lemmas] and [common], as
    load_dictionary has them. [SEEN], the counts, picks the generated forms kept and settles which words are folded."""
    seen = SEEN
    for word_lc, senses in db.execute("SELECT word_lc, senses FROM entries ORDER BY id"):
        word = normalise(word_lc)
        PACK.add(word)
        GLOSSES.setdefault(word, []).extend(g for sense in json.loads(senses) for g in sense.get("glosses", []))
    for word in VERBS_ALSO:
        if word in pos:
            pos[word].add("verb")
    for word, kinds in apertium_words(lexicon_path).items():
        if word in common or word in pos and pos[word] & _OWN_KINDS:
            continue
        # A word of two letters only the lexicon has (to, si, ol "front") is mostly noise, whose made-up forms would take real
        # words' (tong, olim); so is a verb of a stem of one or two letters only its classifier filed (yo-), but not one
        # glossed by hand (et- "to do").
        if len(word) < 3 and word not in SHORT or word in GUESSED_VERBS and len(word) < 6:
            continue
        if word in DOUBTFUL_VERBS and _mass(finite_forms(word)) < DOUBTFUL_SHARE:
            kinds = kinds - {"verb"}
            if not kinds:
                continue
        LEXICON_ONLY.add(word)
        pos[word].update(kinds)
        common.setdefault(word, word)
    for word in sorted(VERBS_MISSING):
        pos[word].add("verb")
        common.setdefault(word, word)
    # A passive or reflexive verb only the lexicon has (etilmoq, berilmoq, sotilmoq, deyilmoq) is its verb's (etmoq), as the
    # pack's Kazakh ones are: its forms are counted for that verb, and it is no word of the list. One commoner than its verb
    # (tugʻilmoq "to be born", of tugʻmoq; aylanmoq "to turn", of aylamoq) is a word of its own.
    folded = {}
    for word in sorted(w for w in LEXICON_ONLY if "verb" in pos[w] and w.endswith("moq")):
        base = passive_of(word, pos)
        if base and _mass(verb_forms(word) | {word}) < _mass(verb_forms(base) | {base}):
            folded[word] = base
    for word in folded:
        LEXICON_ONLY.discard(word)
        common.pop(word, None)
        pos.pop(word, None)
    fixed = set()
    # The copula's forms (edi, edim, emish): the others the pack's table makes are other words' (er "husband", esa, emas) or
    # none (ey, eyapman).
    lemmas.pop("emoq", None)
    for form in [f for f, of in lemmas.items() if "emoq" in of]:
        lemmas[form] = [l for l in lemmas[form] if l != "emoq"]
    for form in COPULA:
        lemmas[form] = ["emoq"]
        fixed.add(form)
    # The pack's tables for the pronouns are a noun's (menning, uga): their own cases instead.
    for word, forms in PRONOUNS.items():
        for form in [f for f, of in lemmas.items() if word in of]:
            lemmas[form] = [l for l in lemmas[form] if l != word]
        for form in forms.split():
            lemmas[form] = sorted(set(lemmas.get(form, [])) | {word})
            fixed.add(form)
    # A verb of the pack is a word of its own, though the pack has it as another's form too.
    for word in [w for w in lemmas if "verb" in pos.get(w, set()) and w.endswith("moq")]:
        del lemmas[word]

    generated = {}
    # The words each form is an inflection of, as no derived word is (yaxshilik, suvli; the verb's stem bor, borma, bora).
    inflected = {}

    def add(form, word, derived=()):
        if (seen is None or form in seen) and form != word:
            generated.setdefault(form, set()).add(word)
            if form not in derived:
                inflected.setdefault(form, set()).add(word)

    words = [w for w in common if WORD.fullmatch(w) and len(w) > 1 and w not in PRONOUNS and w != "emoq"]
    for word in words:
        kinds = pos.get(word, set())
        forms = regular_forms(word, kinds)
        # The -lik, -li, -siz, -cha words of their own (birlik, suvli) keep their forms.
        for made in (word + "lik", word + "li", word + "siz", word + "cha", word + "chilik"):
            if made in common:
                forms -= {made} | regular_forms(made, pos.get(made, set()))
        derived = derived_words(word, kinds)
        for form in forms | {word}:
            add(form, word, derived)
            # A clitic goes onto a form the counts have (uyimi on uyi).
            if seen is None or form in seen:
                for c in with_clitics(form):
                    # A noun in -chi is a doer (oʻyinchi "player", sportchi), no word with the particle -chi.
                    add(c, word, (c,) if c.endswith("chi") else ())
        if "verb" in kinds and word.endswith("moq"):
            # Its passive, causative and other verbs no source has are counted for it, but make no word its form (kurash
            # "struggle" is no form of kuramoq "to shovel" for being spelled as kura-sh-'s stem).
            for derived in derived_verbs(word, pos):
                if derived in pos:
                    continue
                made = verb_forms(derived) | {derived}
                for form in made:
                    add(form, word, made)
                    if seen is None or form in seen:
                        for c in with_clitics(form):
                            add(c, word, (c,))
    for word, base in folded.items():
        for form in verb_forms(word) | {word}:
            add(form, base)
            for c in with_clitics(form):
                add(c, base)
    for word in PRONOUNS:
        for form in PRONOUNS[word].split() + [word]:
            for c in with_clitics(form):
                add(c, word)
    # A noun or adjective only the lexicon has that is another word's regular form (instituti, shahri, oʻgʻli, oʻtgan,
    # oshirish: a possessive, a participle, a verbal noun) is that form, and no word of the list; but for the doers in -uvchi
    # (oʻqituvchi "teacher", oʻquvchi "pupil"), which are words of their own.
    def bare(word, other):
        """How common [word] is but for [other] and its forms."""
        if not (word.endswith("moq") and "verb" in pos.get(word, ())):
            return _mass([word])
        return _mass(verb_forms(word) - {other} - regular_forms(other, pos.get(other, set())))

    # One whose word is rare beside it (dollar, not dol's plural) is a word of its own.
    as_form = {w for w in LEXICON_ONLY if pos[w] <= _NOMINAL | {"verb"} and not w.endswith("vchi") and w not in OWN_WORDS
               and any(bare(g, w) >= FOLD_SHARE * _mass([w]) for g in inflected.get(w, ()) if g != w)}
    for word in as_form:
        LEXICON_ONLY.discard(word)
        common.pop(word, None)
    for form in list(generated):
        generated[form] -= as_form
        # A form of a word that is another's form too is the word's alone (kurashda of kurash "struggle", not of kuramoq,
        # whose verbal noun is spelled kurash).
        of = generated[form]
        if len(of) > 1:
            generated[form] = {g for g in of if not any(h != g and h in common and g in inflected.get(h, ()) for h in of)} or of
        if not generated[form]:
            del generated[form]
    for form, of in generated.items():
        if form in fixed or form in common and pos.get(form, set()) & _OWN_KINDS:
            continue
        have = lemmas.get(form, [])
        lemmas[form] = have + sorted(of - set(have))
    _LOADED.update(pos=pos, lemmas=lemmas, common=common)


def uzbek_base(word, ranks, cache={}):
    """The list word a regularly inflected Uzbek word is a form of (kitoblarimizda of kitob, borganimda of bormoq), or None."""
    for end in range(len(word) - 1, 0, -1):
        stem = word[:end]
        candidates = [(stem, "noun")]
        if stem.endswith("g"):
            candidates.append((stem[:-1] + "k", "noun"))
        if stem.endswith("g" + TURNED_COMMA):
            candidates.append((stem[:-2] + "q", "noun"))
        candidates += [(stem + "moq", "verb")]
        if stem.endswith("ma"):
            candidates.append((stem[:-2] + "moq", "verb"))
        for candidate, kind in candidates:
            if candidate not in ranks or candidate == word:
                continue
            key = (candidate, kind)
            if key not in cache:
                cache[key] = set().union(*(with_clitics(f) | {f} for f in regular_forms(candidate, {kind})))
            if word in cache[key]:
                return candidate
    return None


# Abbreviations the lexicon has as words, the accusative ending written apart (5 ni) and the .uz of web addresses.
EXCLUDE = set("km kg sm mm mln mlrd ni uz".split())
# The letter oʻ (its name, to the pack), a piece of -dagi, and the misspellings halq (xalq) and etkazmoq (yetkazmoq).
EXCLUDE |= {"oʻ", "dag", "halq", "etkazmoq"}


# The core paradigms: the regular forms every word of the list is listed with, whether the counts have them or not (oʻrnagimda,
# koʻrasizlar, kechiktirmaganingiz). The counts have only the commoner forms of most words, and courses use the others as often.
# A noun's possessives and their cases, the plural's, its predicative endings; a verb's tenses with their persons, positive and
# negative, its participles in -gan, -ayotgan and -adigan, its verbal noun in -ish with possessives and cases, its conditional,
# imperatives and converbs, and the -ish- of a plural subject (sochishdi). Passive, reflexive and causative verbs are verbs of
# their own, and get no forms here.

# The third person of a noun whose vowel drops and takes -si besides (singil, singlim, singlisi).
THIRD = {"singil": "singlisi"}


def vowel_stem(word, seen):
    """
    The stem a vowel ending joins (vowel_stems), as the counts write it most (yuragi, oʻgʻli, but ittifoqi, banki); with no
    counts, a dropped vowel where a noun drops it, else a last k or q voiced.
    """
    stems = vowel_stems(word)
    if len(stems) == 1:
        return word
    preferred = stems[-1]

    def mass(stem):
        return sum(seen.get(stem + e, 0) for e in ("i", "im", "ing", "imiz", "ingiz", "ini", "iga", "ida", "idan", "ining"))
    return max(stems, key=lambda stem: (mass(stem), stem == preferred))


def core_noun(word, seen):
    """A noun's core forms, by slot (pl.1.loc: kitoblarimda)."""
    v = vowel_stem(word, seen)
    if ends_in_vowel(word):
        own = [word + e for e in ("m", "ng", "si", "miz", "ngiz")]
    else:
        own = [v + e for e in ("im", "ing", "i", "imiz", "ingiz")]
        if word.endswith("iy"):
            own[2] = word + "si"
        own[2] = THIRD.get(word, own[2])
    plural = word + "lar"
    bases = {"": word, "pl": plural, **dict(zip(PERSONS, own))}
    bases.update({"pl." + p: plural + e for p, e in zip(PERSONS, ("im", "ing", "i", "imiz", "ingiz"))})
    out = {}
    for label, base in bases.items():
        for case, ending in NOUN_CASES:
            out[f"{label}.{case}"] = dative(base, ending) if ending == "ga" else base + ending
    for label in ("", "pl", "3", "pl.3"):
        out[label + ".dagi"] = bases[label] + "dagi"
    for label in ("", "pl"):
        for e in ("man", "san", "miz", "siz", "dir", "mi"):
            out[f"{label}.{e}"] = bases[label] + e
    out.update({"3.mi": own[2] + "mi", "pl.3.mi": plural + "imi", ".dek": word + "dek"})
    return out


PERSONS = ("1", "2", "3", "1pl", "2pl")
NOUN_CASES = (("nom", ""), ("gen", "ning"), ("acc", "ni"), ("dat", "ga"), ("loc", "da"), ("abl", "dan"))


def core_adjective(word, seen):
    """An adjective's or number's core forms, by slot."""
    third = word + "si" if ends_in_vowel(word) or word.endswith("iy") else vowel_stem(word, seen) + "i"
    out = {"." + e: word + e for e in ("lar", "roq", "man", "san", "miz", "siz", "dir", "mi")}
    for label, base in (("", word), ("pl", word + "lar"), ("3", third)):
        for case, ending in NOUN_CASES:
            out[f"{label}.{case}"] = dative(base, ending) if ending == "ga" else base + ending
    return out


def core_verb(verb):
    """A verb's core forms, by slot (neg.past.2pl: kechiktirmadingiz)."""
    s = verb[:-3]
    vowel = ends_in_vowel(s)
    out = {}

    def put(label, endings, stem):
        for e in endings:
            out[f"{label}{e}"] = stem + e
    for negative in (False, True):
        n = "neg." if negative else ""
        t = s + "ma" if negative else s
        tv = negative or vowel
        present = t + ("y" if tv else "a")
        put(n + "pres:", ("man", "san", "di", "miz", "siz", "dilar", "sizlar", "manmi", "sanmi", "dimi", "mizmi", "sizmi"), present)
        put(n + "past:", ("m", "ng", "", "k", "ngiz", "lar", "ngizlar", "mmi", "ngmi", "mi", "kmi", "ngizmi"), t + "di")
        aorist = t + "s" if negative else t + ("r" if vowel else "ar")
        put(n + "aor:", ("", "man", "san", "miz", "siz", "lar", "mi", "kan", "di", "dim", "ding", "dik", "dingiz", "dilar"), aorist)
        put(n + "prog:", ("man", "san", "ti", "miz", "siz", "tilar", "sizlar", "timi", "sizmi", "sanmi"), t + "yap")
        past = dative(t, "gan")
        put(n + "gan:", ("", "man", "san", "miz", "siz", "lar", "mi", "dir", "da", "dan", "ga", "ni", "ning", "dek"), past)
        for own in ("i", "im", "ing", "imiz", "ingiz", "lari"):
            put(f"{n}gan.{own}:", ("", "ni", "ga", "da", "dan", "ning"), past + own)
        put(n + "cond:", ("m", "ng", "", "k", "ngiz", "lar"), t + "sa")
        put(n + "conv:", ("", "di", "man", "san", "miz", "siz", "dilar", "mi"), t + ("b" if tv else "ib"))
        put(n + "ayotgan:", ("", "da", "i", "ini", "ida", "idan", "iga", "im", "imni", "imda", "ing", "ingiz", "ingizni", "imiz",
                             "imizni", "lar", "lari", "larni"), present + "yotgan" if not tv else t + "yotgan")
        put(n + "adigan:", ("", "lar", "i", "ini", "ga", "da", "lari", "larni"), present + "digan")
        polite = t + ("ng" if tv else "ing")
        out.update({n + "imp": t, n + "imp:2": polite, n + "imp:2pl": polite + "lar", n + "imp:2iz": polite + "iz",
                    n + "imp:3": t + "sin", n + "imp:3pl": t + "sinlar", n + "imp:gin": dative(t, "gin"),
                    n + "guncha": dative(t, "guncha"), n + "gach": dative(t, "gach"), n + "imp:1": present + ("" if tv else "y"),
                    n + "imp:1pl": present + ("lik" if tv else "ylik"), n + "imp:1in": present + ("in" if tv else "yin")})
    put("moqda:", ("", "man", "san", "miz", "siz", "lar", "dir", "mi"), s + "moqda")
    put("moqchi:", ("", "man", "san", "miz", "siz", "lar", "mi", "ydi", "ydim"), s + "moqchi")
    put("mas:", ("dan", "lik", "likni", "likka", "likdan", "ligi", "ligini"), s + "mas")
    noun = s + ("sh" if vowel else "ish")
    for own in ("", "i", "im", "ing", "imiz", "ingiz", "lari"):
        put(f"ish.{own}:", ("", "ni", "ga", "da", "dan", "ning"), noun + own)
    # The -ish- of a plural subject (sochishdi "they scattered", tozalashadi).
    put("ish-:", ("di", "adi", "gan", "yapti", "moqda", "sin", "sa", "ib", "ardi", "madi", "maydi", "magan"), noun)
    return {label: form for label, form in out.items() if form != verb}


# The slots left out, the rarest in texts as in stories, to keep the list small: a noun's plural with a possessive other than the
# third's in a case but the accusative (kitoblarimda, not kitoblarimni), and its plural with a predicative ending (kitoblarman);
# a verb's participles and verbal noun with a possessive other than the third's in the rarer cases (yozganimdan, yozishingga),
# its negated questions but for -dimi and -madimi, its negated participles in the rarer cases (yozmaganingdan), and its
# negated converb but for -mabdi.
LEFT_OUT = {f"pl.{p}.{c}" for p in ("1", "2", "1pl", "2pl") for c in ("gen", "dat", "loc", "abl")}
LEFT_OUT |= {"pl." + e for e in ("man", "san", "miz", "siz", "mi")}
LEFT_OUT |= {f"ish.{p}:{c}" for p in ("im", "ing", "imiz", "ingiz", "lari") for c in ("da", "dan", "ga", "ning")} | {"ish.i:ning"}
LEFT_OUT |= {f"gan.{p}:{c}" for p in ("im", "ing", "imiz", "ingiz", "lari") for c in ("dan", "ning")}
LEFT_OUT |= {"adigan:" + e for e in ("ga", "da", "lari", "larni")}
LEFT_OUT |= {"ayotgan:" + e for e in ("idan", "imiz", "imizni", "ing", "lari", "larni")}
LEFT_OUT |= {"neg.pres:" + e for e in ("manmi", "sanmi", "mizmi", "sizmi")}
LEFT_OUT |= {"neg.past:" + e for e in ("mmi", "ngmi", "kmi", "ngizmi")}
LEFT_OUT |= {"neg.aor:mi", "neg.aor:kan"} | {"neg.prog:" + e for e in ("timi", "sizmi", "sanmi")}
LEFT_OUT |= {"neg.gan:" + e for e in ("ning", "dek", "dan", "ga")}
LEFT_OUT |= {f"neg.gan.{p}:{c}" for p in ("i", "im", "ing", "imiz", "ingiz", "lari") for c in ("dan", "ning")}
LEFT_OUT |= {"neg.ayotgan:" + e for e in ("da", "ida", "idan", "iga", "im", "imni", "imda", "ing", "ingiz", "ingizni", "imiz",
                                          "imizni", "lari", "larni")}
LEFT_OUT |= {"neg.adigan:" + e for e in ("ga", "da", "lari", "larni")}
LEFT_OUT |= {"neg.conv:" + e for e in ("", "man", "san", "miz", "siz", "dilar", "mi")}


# The endings a number takes with the counter ta in its core forms (beshta, beshtasi, beshtadan).
TA_ENDINGS = ("", "si", "dan", "ni", "ga", "sini", "siga", "sidan", "sida")


def core_forms(word, kinds, seen):
    """The forms [word] of [kinds] is listed with, whether the counts have them or not."""
    if word in PRONOUNS:
        return set(PRONOUNS[word].split())
    out = set()
    if "verb" in kinds and word.endswith("moq") and len(word) >= 5:
        out.update(f for slot, f in core_verb(word).items() if slot not in LEFT_OUT)
    if "noun" in kinds and not kinds & {"conj", "particle"} or word in NOMINAL_ALSO:
        out.update(f for slot, f in core_noun(word, seen).items() if slot not in LEFT_OUT)
    elif kinds & {"adj", "num"} and not kinds & {"conj", "prep", "particle"}:
        out.update(core_adjective(word, seen).values())
    if "num" in kinds and word != "bir":
        out.update(word + "ta" + e for e in TA_ENDINGS)
    out.discard(word)
    return out


# What load leaves for with_paradigms: the words' kinds, the words each form is the pack's or the rules' form of, the words.
_LOADED = {}
# The core forms with_paradigms left out, by why: another word of the list has it (listed), another word of the pack or the
# rules does (other), or more than one word of the list makes it (shared).
COLLISIONS = {"listed": {}, "other": {}, "shared": {}}
# The core forms with_paradigms added, by word.
CORE_ADDED = {}


def with_paradigms(lines):
    """[lines] of the list, each word with the core forms (core_forms) no other word of the list or of the pack has."""
    pos, lemmas, common = _LOADED["pos"], _LOADED["lemmas"], _LOADED["common"]
    seen = SEEN if isinstance(SEEN, dict) else {}
    rows = [line.split("\t") for line in lines if not line.startswith("#")]
    listed = {r[0] for r in rows} | {f for r in rows for f in r[1].split()}
    core, makers = {}, {}
    for word, _ in rows:
        core[word] = sorted(core_forms(word, pos.get(word, set()), seen))
        for form in core[word]:
            makers.setdefault(form, []).append(word)
    out = []
    for line in lines:
        if line.startswith("#"):
            out.append(line)
            continue
        word, forms = line.split("\t")
        added = []
        for form in core[word]:
            others = [l for l in lemmas.get(form, ()) if l != word and l in common]
            if form in listed:
                if form not in forms.split() and form != word:
                    COLLISIONS["listed"].setdefault(word, []).append(form)
            elif others or form in common and pos.get(form, set()) & _OWN_KINDS:
                COLLISIONS["other"].setdefault(word, []).append(form)
            elif len(makers[form]) > 1:
                COLLISIONS["shared"].setdefault(word, []).append(form)
            else:
                added.append(form)
        CORE_ADDED[word] = added
        out.append(word + "\t" + " ".join(forms.split() + added))
    return out


# The app's list (files/frequency/uz.tsv) is the pinned one the courses are checked against (tools/courses/uz/wordlist.tsv)
# with most of the core forms no text has left out (trim_uzbek_list.py): all of them made it 13.5 MB, three times any other
# list, and a form 47 million words never have is seldom in what a learner reads. A form the counts have stays (it is what the
# word's rank is counted from), and so does one the courses use. Of the others, every word keeps the cells stories use most
# (APP_EVERY); a word up to rank APP_RANK keeps those of APP_CELLS too: a noun's possessives, its plural's and its third
# person's main cases, a verb's present and past with their persons, positive and negative, its imperatives, conditional,
# participles, verbal noun and -moqchi, an adjective's -roq, a number's ta forms.
APP_RANK = 2000
APP_EVERY = {"noun:" + c for c in ("pl.nom", "3.nom", ".gen", ".acc", ".dat", ".loc", ".abl", "3.acc", "3.loc")}
APP_EVERY |= {"verb:" + c for c in ("past:", "pres:di", "gan:", "conv:")} | {"pronoun"}
APP_CELLS = {"noun:" + c for c in ("1.nom", "2.nom", "1pl.nom", "2pl.nom", "3.gen", "3.dat", "3.abl", "pl.acc", "pl.dat", "pl.loc",
                                   "pl.3.nom", "pl.3.acc", ".dagi")}
APP_CELLS |= {"verb:" + p + e for p in ("pres:", "neg.pres:") for e in ("man", "san", "di", "miz", "siz", "dilar")}
APP_CELLS |= {"verb:" + p + e for p in ("past:", "neg.past:") for e in ("m", "ng", "", "k", "ngiz", "lar")}
APP_CELLS |= {"verb:" + c for c in ("neg.gan:", "gan:da", "imp", "imp:2", "imp:2iz", "neg.imp", "neg.imp:2", "cond:",
                                    "aor:", "aor:di", "neg.aor:", "prog:ti", "moqda:", "moqchi:", "adigan:", "ayotgan:", "ish.:",
                                    "ish.:ni", "ish.i:")}
APP_CELLS |= {"adj:.roq"} | {"num:ta" + e for e in TA_ENDINGS}


def core_cells(word, seen):
    """[word]'s core forms and the cell each fills, kind first (noun:pl.3.acc, verb:neg.past:m): a verb's before a noun's."""
    cells = {}
    if word.endswith("moq") and len(word) >= 5:
        for slot, form in core_verb(word).items():
            cells.setdefault(form, "verb:" + slot)
    for slot, form in core_noun(word, seen).items():
        cells.setdefault(form, "noun:" + slot)
    for slot, form in core_adjective(word, seen).items():
        cells.setdefault(form, "adj:" + slot)
    for ending in TA_ENDINGS:
        cells.setdefault(word + "ta" + ending, "num:ta" + ending)
    for form in PRONOUNS.get(word, "").split():
        cells.setdefault(form, "pronoun")
    return cells


def app_list(lines, seen, used):
    """
    [lines] of the pinned list as the app lists them: each word with the forms [seen] counts, those [used] has (the courses'
    words) and its core forms of APP_EVERY, and of APP_CELLS up to APP_RANK. Words and ranks are as they were.
    """
    out, rank = [], 0
    for line in lines:
        if line.startswith("#") or not line.strip():
            out.append(line)
            continue
        rank += 1
        word, _, forms = line.partition("\t")
        cells = core_cells(word, seen)
        keep = APP_EVERY | APP_CELLS if rank <= APP_RANK else APP_EVERY
        out.append(word + "\t" + " ".join(f for f in forms.split() if f in seen or f in used or cells.get(f) in keep))
    return out


# After the counting (fold): a word's count is only its uses as that word. USAGE has how the corpora write each word, by source
# (count_lines fills it; a build from cached counts that leaves it empty keeps the halves of pairs and the names); GLOSSES and
# PACK are the English pack's (load fills them).
USAGE = {}
GLOSSES = {}
PACK = set()
# The words fold reads, the commonest of the counts: the list's 10,000 and those it may bring in.
CANDIDATES = 20_000
# A word written mostly as half of a hyphenated pair or doubled word (shovqin-suron, toat-ibodat, koʻm-koʻk, duv-duv) counts only
# its uses alone; so does one written mostly with a capital inside a sentence (Sarvar, Makka, Xoja, Lord), which is a name.
PIECE_SHARE = 0.5
NAMED_SHARE = 0.5


def _shares(weights):
    """How often each form is written joined by a hyphen, and capitalised inside a sentence, of its uses, over the sources."""
    totals = {s: sum(u["all"].values()) for s, u in USAGE.items() if u.get("all")}

    def mean(form, part, whole):
        top = sum(weights.get(s, 0) * sum(USAGE[s][p].get(form, 0) for p in part) / n for s, n in totals.items())
        bottom = sum(weights.get(s, 0) * sum(USAGE[s][p].get(form, 0) for p in whole) / n for s, n in totals.items())
        return top / bottom if bottom else 0.0
    return (lambda form: mean(form, ("joined",), ("all",))), (lambda form: mean(form, ("inside",), ("inside", "plain")))


def _scale_uses(scores, forms, words, share, least):
    """A word whose forms are mostly ([least]) the uses [share] tells counts only its others; the words it scaled."""
    scaled = set()
    for word in words:
        counted = forms[word]
        total = sum(counted.values())
        if total and sum(c * share(f) for f, c in counted.items()) >= least * total:
            for form in counted:
                counted[form] *= 1 - share(form)
            scaled.add(word)
    return scaled


def _nominal(word, pos):
    return bool(pos.get(word, set()) & _NOMINAL) or word in NOMINAL_ALSO


def _plurals_of_nouns(scores, forms, pos, words):
    """
    The forms of a verb made of a noun in -la (tuzlamoq, of tuz) or spelled as one (butamoq, of buta) that are spelled as the
    noun's plural and its forms (tuzlar, tuzlarni; butalar: the aorist of tuzla-, of butal-) are the noun's, where the noun is
    commoner. The words they went to.
    """
    seen = SEEN if isinstance(SEEN, dict) else {}
    moved = set()
    for verb in words:
        if not verb.endswith("moq") or "verb" not in pos.get(verb, ()):
            continue
        stem = verb[:-3]
        for end in range(len(stem), 1, -1):
            noun = stem[:end]
            listed = noun in scores and _nominal(noun, pos)
            # A noun no source has (mashaqqat "hardship", of mashaqqatlamoq) takes them from the verb too, if texts have it as
            # often as the verb.
            if (scores[noun] if listed else seen.get(noun, 0)) < scores[verb]:
                continue
            # The noun's forms only (tuzlarni, tuzlari), not the verb's habitual past (amallardi of amallamoq).
            of_noun = noun_forms(noun)
            of_noun |= {c for f in of_noun for c in with_clitics(f)}
            for form in [f for f in forms[verb] if f.startswith(noun + "lar") and f in of_noun]:
                share = forms[verb].pop(form)
                if listed:
                    forms[noun][form] = forms[noun].get(form, 0) + share
                    moved.add(noun)
                moved.add(verb)
    return moved


def reciprocal_base(verb, scores, pos):
    """
    The verb [verb] is the reciprocal of (tarqatishmoq of tarqatmoq, belgilashmoq of belgilamoq), if that is a commoner verb of
    the counts: its forms are mostly those of the base verb with a plural subject (ular tarqatishdi), and its stem the base's
    verbal noun (tarqatish). One the pack glosses as a verb of its own (qizishmoq "to get heated", chatishmoq "to interbreed"),
    not "(of several people) to ..." or "... each other" nor first as the base verb is (tasdiqlashmoq "to confirm"), is a word.
    """
    glosses = GLOSSES.get(verb)
    own = glosses and not _PLURAL_SUBJECT.search(glosses[0])
    first = {re.sub(r"^(?:to|a|an|the) ", "", g.strip().lower()) for g in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", glosses[0]))
             if g.strip()} if own else set()
    s = verb[:-3]
    for ending, after_vowel in (("ish", False), ("sh", True)):
        base = s[:-len(ending)]
        if not s.endswith(ending) or len(base) < 2 or ends_in_vowel(base) != after_vowel:
            continue
        target = base + "moq"
        if target in scores and "verb" in pos.get(target, ()) and scores[target] > scores[verb] and (
                not own or first & _gloss_keys(target)):
            return target
    return None


_PLURAL_SUBJECT = re.compile(r"of several people|each other|one another|together")


# The letters texts type for another, mostly for want of the turned comma (koz, kumir, urug for koʻz, koʻmir, urugʻ) or as the
# Cyrillic у for ў (obru for obroʻ), and k for q and x for h or h for x (yakin, jixat, uhlamoq).
_RESPELT = {"o": ("o" + TURNED_COMMA,), "u": ("o" + TURNED_COMMA,), "g": ("g" + TURNED_COMMA,), "k": ("q",), "h": ("x",),
            "x": ("h",)}


def respellings(word, most=2):
    """[word] as it would be spelled with up to [most] of the letters above set right, or a tutuq belgisi put in (talim)."""
    out = set()

    def walk(i, done, edits):
        if i == len(word):
            if edits:
                out.add(done)
            return
        letter, after = word[i], word[i + 1:i + 2]
        walk(i + 1, done + letter, edits)
        if edits == most:
            return
        for fixed in _RESPELT.get(letter, ()):
            if after != TURNED_COMMA:
                walk(i + 1, done + fixed, edits + 1)
        if 0 < i < len(word) - 1 and letter.isalpha() and after.isalpha() and TUTUQ not in done:
            walk(i + 1, done + letter + TUTUQ, edits + 1)
    walk(0, "", 0)
    out.discard(word)
    return out


# How much commoner a word's right spelling must be than the word for it to be a misspelling of it.
MISSPELT_SHARE = 25
MISSPELT_GLOSSED = 3
# The pack's glosses naming the word another spelling of (oʻltirmoq: "(variant of oʻtirmoq) to sit"), or one Uzbek has a
# commoner word for (kofe: "synonym of qahva").
_VARIANT = re.compile(r"^\((?:[a-z]+ )?variant of ([^\s)]+)\)|^(?:earlier|[A-Z][a-z]+(?: and [A-Z][a-z]+)?) form of ([^\s(“]+)")
_SYNONYM = re.compile(r"^synonym of ([^\s(“:]+)")


def _owners(scores, forms, words):
    """Each form of [words] with the word it is counted for most."""
    owner = {}
    for word in words:
        for form, share in forms[word].items():
            if form not in owner or share > forms[owner[form]].get(form, 0) or (
                    share == forms[owner[form]].get(form, 0) and word < owner[form]):
                owner[form] = word
    for word in words:
        owner[word] = word
    return owner


def senses(word):
    """[word]'s English senses, the pack's and the lexicon's (to pour, health)."""
    keys = _gloss_keys(word)
    for gloss in LEXICON_GLOSSES.get(word, ()):
        keys.update(re.sub(r"^(?:to|a|an|the) ", "", g.strip().lower()) for g in re.split(r"[,;]", gloss) if g.strip())
    return keys


def misspelt_as(word, scores, forms, owner):
    """
    The word [word], one the pack lacks, is a misspelling of (soglik of sogʻliq, karash of qaramoq's qarash), or None: its right
    spelling is MISSPELT_SHARE times as common, or MISSPELT_GLOSSED times where the lexicon glosses both alike (kocha "street",
    koʻcha "street"). One glossed otherwise is a word (quymoq "to pour", not qoʻymoq "to put"; kul "to laugh", not qoʻl
    "hand").
    """
    if word in PACK or word in OWN_WORDS:
        return None
    own_senses = senses(word)
    best = None
    for spelling in sorted(respellings(word)):
        target = owner.get(spelling)
        if not target or target == word:
            continue
        their = senses(target)
        if own_senses and their and not own_senses & their:
            continue
        least = MISSPELT_GLOSSED if own_senses & their else MISSPELT_SHARE
        # Against the word, or, if the right spelling is another word's form (qarash of qaramoq), against its own spelling.
        mass, own = (scores[target], scores[word]) if spelling == target else (forms[target].get(spelling, 0), forms[word].get(word, 0))
        if mass >= least * own and (best is None or mass > best[0]):
            best = (mass, target)
    return best and best[1]


def pack_variant_of(word, owner):
    """The word the pack's gloss says [word] is another spelling of (moshina of mashina, ximiya of kimyo), if one of the counts."""
    for gloss in GLOSSES.get(word, ()):
        match = _VARIANT.match(gloss)
        if match:
            target = owner.get(normalise(match.group(1) or match.group(2)).lower())
            if target and target != word:
                return target
    return None


def pack_synonym_of(word, owner):
    """The word the pack's gloss says [word] is a synonym of (kofe of qahva, muzika of musiqa), if one of the counts."""
    for gloss in GLOSSES.get(word, ()):
        match = _SYNONYM.match(gloss)
        if match:
            target = owner.get(normalise(match.group(1)).lower())
            if target and target != word:
                return target
    return None


_INFLECTED = _NOMINAL | {"verb", "adv"}


def inflections(word, kinds):
    """
    [word]'s inflected forms, with the particles: its cases, possessives, a verb's tenses, participles with their cases and
    converbs in -ib (ichkaridan, bori, aytganday, toʻgʻrilab, endigi), but not the words made of it (yaxshilik, suvli,
    oʻzbekcha, boruvchi, bormas) nor a verb's stem (yoz "summer", bosma "print").
    """
    made = {word + e for e in ("lik", "li", "siz", "cha", "chilik", "roq")} | noun_forms(word + "lik")
    if "verb" in kinds and word.endswith("moq"):
        s = word[:-3]
        agent = s[:-1] + "uvchi" if s.endswith("i") else s[:-1] + "ovchi" if s.endswith("a") else s + ("vchi" if ends_in_vowel(s) else "uvchi")
        # And its stem, present stem and aorist, often words of their own (bosma "print", qarata "towards", koʻtara "wholesale").
        made |= {s, s + "ma", s + "a", s + "y", s + "ar", s + "r", s + "mas", agent} | noun_forms(agent)
    plain = regular_forms(word, kinds) - made - {word}
    # A word in -chi is a doer (yordamchi, qissachi), no form with the particle -chi.
    return {c for f in plain | {word} for c in with_clitics(f) | {f} if not c.endswith("chi")} - made - {word}


_STOP = set("to of a an the from as in on at by with for and or someone something be is it its all out".split())


def _stems(word):
    """The stems of the words of [word]'s glosses in the pack (from inside: inside; hearing: hear)."""
    out = set()
    for gloss in GLOSSES.get(word, ()):
        for token in re.findall(r"[a-z]+", gloss.lower()):
            if token in _STOP:
                continue
            for end in ("ly", "ing", "ed", "es", "s"):
                if token.endswith(end) and len(token) - len(end) >= 3:
                    token = token[:-len(end)]
                    break
            out.add(token)
    return out


def form_of(word, scores, pos, cache):
    """
    The commoner word of the counts [word] is an inflected form of (ichkaridan of ichkari, toʻgʻrilab of toʻgʻrilamoq, bori of
    bor), the longest if several, or None. A word the pack glosses is that word's form only if a gloss shares a word with that
    word's (ichkaridan "from inside", ichkari "inside"; not ertaga "tomorrow" of erta "morning", oqim "current" of oq "white");
    and a noun or adjective of the pack spelled as a verb's form (tesha "adze", as tesh-'s converb) is a word.
    """
    if word.endswith("moq") or word in OWN_WORDS:
        return None
    nominal = word in PACK and bool(pos.get(word, set()) & {"noun", "adj"})
    glossed = _stems(word)
    for end in range(len(word) - 1, 1, -1):
        stem = word[:end]
        bases = [stem, stem + "moq"]
        if stem.endswith("g"):
            bases.append(stem[:-1] + "k")
        if stem.endswith("g" + TURNED_COMMA):
            bases.append(stem[:-2] + "q")
        if stem.endswith("ma"):
            bases.append(stem[:-2] + "moq")
        for base in bases:
            if base not in scores or base == word or scores[base] <= scores[word] or nominal and base.endswith("moq") or not (
                    pos.get(base, set()) & _INFLECTED or base in NOMINAL_ALSO) or glossed and not glossed & _stems(base):
                continue
            if base not in cache:
                cache[base] = inflections(base, pos.get(base, set()))
            if word in cache[base]:
                return base
    return None


# How much commoner than a loan a native word of one of its senses must be for the loan to be left out (sfera beside soha,
# ministr beside vazir).
LOAN_SHARE = 5
# A borrowing from Russian, as its spelling tells: two consonants to begin it (planeta, sfera, krizis, zveno), ts for ц
# (oppozitsiya, not muddatsiz), a hard sign (sʼezd, not sanʼat), ye, yu or yo after a consonant but n (schyot, not saryogʻ,
# dunyo), or an ending in -lka, -tka, -chka, -shka, -ika, -nt, -kt, -str, -nik, -izm or -iya (butilka, pechka, ekonomika,
# remont, konflikt, ministr, xolodilnik, kollegiya; but ont "oath", miya "brain", and the Arabic soniya, saviya, qariya).
_RUSSIAN = re.compile(r"^(?![sc]h|ng)[bcdfghjklmnpqrstvxz]{2}|ts(?:iy|io|e|$)|[bcdfgjklmnpqrstvxz]ʼ(?:e|y[aou])"
                      r"|[bcdfgjklmpqrstvxz]y(?:[eu]|o(?![" + TURNED_COMMA + "gq]))|[lt]ka$|[cs]hka$|ika$|..nt$|kt$|str$|nik$|izm$"
                      r"|..[bcfgjklmpstxz]iya$|[bcdfgjklmnprstvxz][nvrd]iya$")


def looks_russian(word):
    return bool(_RUSSIAN.search(word))


def _gloss_keys(word):
    keys = set()
    for gloss in GLOSSES.get(word, ()):
        gloss = re.sub(r"\([^)]*\)", "", gloss)
        for part in re.split(r"[,;]", gloss):
            part = re.sub(r"^(?:to|a|an|the) ", "", part.strip().lower())
            if part and not part.startswith(("synonym of", "variant of")):
                keys.add(part)
    return keys


def _natives(words):
    """The native words of the pack among [words] (in their order) by each sense."""
    index = {}
    for word in words:
        if word in PACK and not looks_russian(word):
            for key in _gloss_keys(word):
                index.setdefault(key, []).append(word)
    return index


def native_for(word, scores, natives, pos):
    """
    The commoner native word of the pack of the kind and with a sense of the Russian loan [word] (soha for sfera, vazir for
    ministr), or None.
    """
    if word not in PACK or not looks_russian(word):
        return None
    kinds = pos.get(word, set()) & _OWN_KINDS
    found = [w for key in sorted(_gloss_keys(word)) for w in natives.get(key, ()) if w != word and w in scores
             and kinds & pos.get(w, set())]
    best = max(found, key=lambda w: (scores[w], w), default=None)
    return best if best and scores[best] >= LOAN_SHARE * scores[word] else None


# The words past rank 7600 of the courses' list the rules miss (2026-11-29): forms filed as words (yaxshiyam, uzunasiga, zahri),
# misspellings and variants (uhlamoq, jarroxlik, muomila, shahr, ogʻil), loans Uzbek has a commoner word for (tekst, reforma,
# apteka, zakaz, kurtka), names, titles and religious figures (navoiy, raisa, mufti, anbiyo), halves of pairs and ideophones
# (xas, hang, mang, yalt, yarq, tuf), pieces (gʻayri, nim, gidro) and noise of the counts (esh, sila, zip, tir).
NOISE = set("""
shundayligicha yaxshiyam odatdagidan gʻayri aʼlam uhlamoq jarroxlik qayoqdan dub mashinka miq manavi esh xas vilka ayn nim
vedomost qayga soyuz zahri sila qur korzinka barlos tekst reforma plug volost simvol garmoniya observatoriya kush tema batalon
polka yashik maska qushbegi shayxulislom mashoyix gidro burungi yalt apteka sekret gudok anbiyo him rama irmok naridan navoiy
muomila evolutsiya gimn dog birvarakayiga uzunasiga axiyri hechqisi qayerdalik oshamoq raisa shahr tuf ogzi bron fara
zagotovka zir zakaz zam yuqorigi sad sar oʻshal xay picha part mufti yarq doklad sort pechenye tugdirmoq gum hang territoriya
shir lip ogʻ salmok maʼsuma oʻqmoq koyka siyo mang gujum sostav kart pechene latish xurram kurt roja mayya churq hov ogʻil
rabb sanatkor cherepitsa okop yanmoq zip soray fas tir gʻul etap fonar kurtka ministrlik muazzin yepiskop kohin iya ogʻoch
umaro uzatishmoq pero kolonka podval hijolamoq sharxlamoq tualet temp arka redaksiya
""".split())


def fold(scores, forms, pos, weights):
    """
    After the counting: a word's count is only its uses as that word. Halves of pairs (PIECE_SHARE) and names (NAMED_SHARE) count
    their other uses; a -la verb's forms spelled as its noun's plural are the noun's; a reciprocal verb, a variant the pack
    names and an inflected form of a commoner word go to that word; a misspelling, a Russian loan with a commoner native word of
    its sense, a synonym the pack names of a commoner word and NOISE are no words of the list.
    """
    words = sorted(scores, key=lambda w: (-scores[w], w))[:CANDIDATES]
    touched = set()
    if USAGE:
        joined, named = _shares(weights)
        touched |= _scale_uses(scores, forms, words, joined, PIECE_SHARE)
        touched |= _scale_uses(scores, forms, words, named, NAMED_SHARE)
        for word in touched:
            scores[word] = sum(forms[word].values())
    moved = _plurals_of_nouns(scores, forms, pos, words)
    for word in moved:
        scores[word] = sum(forms[word].values())
    touched |= moved
    owner = _owners(scores, forms, words)
    natives = _natives(words)
    cache = {}
    into, dropped, inflected = {}, {}, set()
    for word in words:
        if word in NOISE:
            dropped[word] = "noise"
            continue
        target = None
        if word.endswith("moq") and "verb" in pos.get(word, ()):
            target = reciprocal_base(word, scores, pos)
        target = target or pack_variant_of(word, owner)
        if target is None:
            target = form_of(word, scores, pos, cache)
            if target:
                inflected.add(word)
        if target and target in scores:
            into[word] = target
            continue
        why = None
        for rule, test in (("misspelt", lambda: misspelt_as(word, scores, forms, owner)),
                           ("loan", lambda: native_for(word, scores, natives, pos)), ("synonym", lambda: pack_synonym_of(word, owner))):
            if why:
                break
            other = test()
            why = other and f"{rule} {other}"
        if why:
            dropped[word] = why
    FOLDED.clear()
    for word in sorted(into):
        target, seen = into[word], {word}
        while target in into and target not in seen:
            seen.add(target)
            target = into[target]
        if target in dropped:
            dropped[word] = "of " + target
            continue
        # An inflected form brings itself and its particles (ichkaridanmi), not the forms made of it as of a word (uzasidan).
        carried = forms[word] if word not in inflected else {
            f: c for f, c in forms[word].items() if f == word or f in with_clitics(word)}
        for form, share in carried.items():
            forms[target][form] = forms[target].get(form, 0) + share
        FOLDED[word] = target
        touched.add(target)
    for word in set(into) | set(dropped):
        scores.pop(word, None)
        touched.discard(word)
    DROPPED.clear()
    DROPPED.update(dropped)
    for word in touched:
        scores[word] = sum(forms[word].values())


# What fold did: the words it sent to another, and those it left out, with why.
FOLDED = {}
DROPPED = {}
