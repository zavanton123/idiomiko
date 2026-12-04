"""
Azerbaijani (Latin script) for the frequency list.

The az-en pack (11,700 entries) has its nouns' plural, possessive and case forms and its verbs' tenses, but not the copula,
-la "with" or -ki written onto a word (yaxşıdır, onunla, evdəki), nor a verb's participles with their possessives and cases
(verdiyi, olduğunu, edəcəyini), its verbal nouns' (verməsi, almağa) or its passive's and causative's (verilir, olunub,
etdirir). Counted only through its tables, a quarter of the texts' words went to no word of the list. So (relink) a word's
regular forms (nominal_forms, verb_forms, derived_stems) and those with the endings written onto any word (with_clitics) are
its forms where the pack has no word or form spelled so; a pronoun or number that is a number's form (üçümüz) is the
number's, and the spoken orda, burda, hardan are ora's, bura's and hara's.

The subtitles, a twentieth of the words of the news, weigh as much as the news: a use in them counted as thirty there, and
below rank 4,000 the list was the pack's rare words ranked by a use or two in them (ərinəm, qalamışdım, daşmır). So a form used
once in the subtitles counts as not used there (prepare, SUBTITLE_DISCOUNT); USAGE notes how each source writes each word.

The pack lacks many everyday words (kino, rol, ekran, kamera, kifayət, turist, kredit, metr), and verbs (toplaşmaq,
maraqlanmaq). So (relink) a verb of the texts is a word when its forms that tell a verb are written, and a form of the texts
goes to the commonest spelling it is a regular form of (rolunu to rol, katibliyinin to katiblik), which is a word itself when it
reads as one (corpus_word): used in the news, written mostly in lowercase inside a sentence and seldom joined to another by a
hyphen, with its other forms written too, and no ending alone, verb form, misspelling (cox for çox, vetendash for vətəndaş),
English word or Turkish word the subtitles write more than the news (biraz). A spelling the pack has only as a verb's form is a
noun too where the texts write its noun forms (fənər "lantern", not fənmək's aorist alone).

After the counting (fold), a word's count is only its uses as that word. A pair written with a hyphen (gediş-gəliş, ər-arvad),
which the reader cuts in two, and a phrase are no words of the list, nor are forms with a hyphen; a word written mostly as half
of a pair counts only its uses alone, and so does one written mostly with a capital inside a sentence (Fidan, Həmzə,
Hürriyyət), which is a name. A place's or family's -lı (təbrizli, naxçıvanlı), words the pack has only as vulgar, offensive,
dialect or South Azerbaijani words, and NOISE_BY_HAND (names, misspellings, Turkish words and pieces the rules miss) are no
words of the list.
"""
import re

VOWELS = set("aıoueəiöü")
BACK = set("aıou")
ROUND = set("ouöü")
LETTERS = re.compile(r"[a-zçğıöşüə]+")
# The kinds of word that take a noun's endings, and those that take the endings written onto any word.
NOMINAL = {"noun", "adj", "num", "adv"}
# The personal pronouns, whose cases the pack has (mənə, onun), and the demonstratives' plurals (bunlar, şunlar).
PERSONAL = {"mən", "sən", "o", "biz", "siz", "onlar"}
PLURAL_STEMS = {"bu": "bunlar", "şu": "şunlar"}
# The spoken spellings of the place words, as subtitles write them.
SPOKEN = {"orda": "ora", "burda": "bura", "harda": "hara", "ordan": "ora", "burdan": "bura", "hardan": "hara", "orağa": "ora",
          "burağa": "bura"}
CLITIC_BASES = {"noun", "adj", "num", "pron", "det", "adv", "postp", "prep", "verb", "conj", "particle", "intj"}


def last_vowel(word):
    return next((c for c in reversed(word) if c in VOWELS), "ə")


def a2(word):
    """The two-way vowel an ending takes after [word]: a or ə."""
    return "a" if last_vowel(word) in BACK else "ə"


def i4(word):
    """The four-way vowel an ending takes after [word]: ı, i, u or ü."""
    v = last_vowel(word)
    return ("u" if v in ROUND else "ı") if v in BACK else ("ü" if v in ROUND else "i")


def ends_in_vowel(word):
    return word[-1] in VOWELS


def _syllables(word):
    return sum(1 for c in word if c in VOWELS)


def vowel_stems(word):
    """[word] as it is written before a vowel: a last k or q after a vowel voiced in a longer word (çörəyi, ayağı) or not (kitabı)."""
    if _syllables(word) > 1 and word[-1] in "kq" and word[-2] in VOWELS:
        return [word, word[:-1] + ("ğ" if word[-1] == "q" else "y")]
    return [word]


def _cases(stem, third):
    """[stem] in its cases; after a third-person possessive or -ki with an n before them (evinə, atasından, evdəkini)."""
    a, v = a2(stem), i4(stem)
    out = {stem, stem + "d" + a, stem + "d" + a + "n"}
    if third:
        return out | {stem + "n" + v + "n", stem + "n" + v, stem + "n" + a, stem + "nd" + a, stem + "nd" + a + "n", stem + "yl" + a}
    if ends_in_vowel(stem):
        return out | {stem + "n" + v + "n", stem + "n" + v, stem + "y" + a, stem + "yl" + a}
    out.add(stem + "l" + a)
    for st in vowel_stems(stem):
        out |= {st + v + "n", st + v, st + a}
    return out


def nominal_forms(word):
    """A noun's, adjective's or number's plural, possessive and case forms (evlərimizdən, kinoda, çörəyini)."""
    out = set()
    plural = word + "l" + a2(word) + "r"
    for base in (word, plural):
        out |= _cases(base, False)
        for stem in vowel_stems(base):
            v = i4(stem)
            if ends_in_vowel(stem):
                possessed = [(stem + "m", False), (stem + "n", False), (stem + "s" + v, True), (stem + "m" + v + "z", False),
                             (stem + "n" + v + "z", False)]
            else:
                possessed = [(stem + v + "m", False), (stem + v + "n", False), (stem + v, True), (stem + v + "m" + v + "z", False),
                             (stem + v + "n" + v + "z", False)]
            for p, third in possessed:
                out |= _cases(p, third)
    return out


def with_clitics(word, cases=True):
    """
    [word] with the endings Azerbaijani writes onto any word: the copula and personal endings (yaxşıdır, müəllimsən,
    hazırıq, evdəyəm), the past and reported copula (evdəydi, xəstəymiş), the conditional (varsa), -la "with" (onunla,
    səninlə), the question particle (yaxşıdırmı) and, after a locative, -ki with its cases (evdəki, evdəkilər, evdəkini).
    """
    a, v = a2(word), i4(word)
    y = "y" if ends_in_vowel(word) else ""
    q = "q" if a == "a" else "k"
    out = {word + "d" + v + "r", word + "d" + v + "rl" + a + "r", word + y + a + "m", word + "s" + a + "n", word + y + v + q,
           word + "s" + v + "n" + v + "z", word + y + "m" + v + "ş", word + y + "s" + a, word + y + "l" + a}
    out |= {word + y + "d" + v + e for e in ("", "m", "n", q, "n" + v + "z", "l" + a + "r")}
    out |= {f + "m" + i4(f) for f in list(out) if not f.endswith(y + "l" + a)} | {word + "m" + v, word + "c" + a}
    if cases:
        # -ki after a locative, a genitive or a word of time (evdəki, onunku, sonrakı, bugünkü), with its cases.
        ki = word + "k" + (("ı" if a == "a" else "i") if word.endswith(("da", "də")) else i4(word))
        out |= _cases(ki, True) | {ki + "l" + a + "r"} | _cases(ki + "l" + a + "r", False)
    return out


def verb_stem(verb):
    return verb[:-3] if verb.endswith(("maq", "mək")) and len(verb) > 4 else None


def _voiced(stem):
    """[stem] as it is written before a vowel: a last q or k voiced (alacağam, gələcəyik)."""
    return stem[:-1] + ("ğ" if stem[-1] == "q" else "y") if stem[-1] in "qk" and _syllables(stem) > 1 else stem


def _persons(stem):
    """[stem] with the personal endings of the present, future and perfect (gəlirəm, gəlirsən, gəlirik, gəlirsiniz, gəlirlər)."""
    a, v = a2(stem), i4(stem)
    q = "q" if a == "a" else "k"
    st = _voiced(stem)
    if ends_in_vowel(stem):
        return {stem, stem + "y" + a + "m", stem + "s" + a + "n", stem + "y" + v + q, stem + "s" + v + "n" + v + "z", stem + "l" + a + "r"}
    return {stem, st + a + "m", stem + "s" + a + "n", st + v + q, stem + "s" + v + "n" + v + "z", stem + "l" + a + "r"}


def _past(stem):
    """[stem] with the past's endings (gəldi, gəldim, gəlirdik, gələcəkdilər)."""
    v, a = i4(stem), a2(stem)
    q = "q" if a == "a" else "k"
    y = "y" if ends_in_vowel(stem) else ""
    return {stem + y + "d" + v + e for e in ("", "m", "n", q, "n" + v + "z", "l" + a + "r")}


def verb_forms(verb, before_vowel=None):
    """
    A verb's regular forms: its tenses, moods and their negatives, its participles with their possessives and cases (verdiyi,
    olduğunu, edəcəyini, gələnlər), its verbal nouns' (verməsi, almağa, getməyini) and its converbs (gələndə, alaraq). Its stem
    before a vowel is [before_vowel] where that is another (ed- of etmək, ged- of getmək).
    """
    s = verb_stem(verb)
    if not s:
        return set()
    out = set()
    for negative in (False, True):
        base = s + "m" + a2(s) if negative else s
        before = base if negative else (before_vowel or s)
        a, v = a2(base), i4(base)
        y = "y" if ends_in_vowel(before) else ""
        q, g = ("q", "ğ") if a == "a" else ("k", "y")
        # Present (gəlir, gəlmir), its past and reported (gəlirdi, gəlirmiş).
        present = s + "m" + i4(s) + "r" if negative else before + y + i4(before) + "r"
        out |= _persons(present) | _past(present) | _persons(present + "m" + i4(present) + "ş")
        # Past (gəldi, gəlmədi), perfect (gəlib, gəlməyib, gəlmiş, gəlməmiş).
        out |= _past(base)
        perfect = base + "y" + v + "b" if negative else before + y + i4(before) + "b"
        out |= {perfect, perfect + "d" + i4(perfect) + "r", perfect + "l" + a2(perfect) + "r", perfect + "s" + a2(perfect) + "n",
                perfect + "s" + i4(perfect) + "n" + i4(perfect) + "z", perfect + "m" + i4(perfect) + "ş"}
        mis = base + "m" + i4(base) + "ş"
        out |= _persons(mis) | _past(mis) | {mis + "d" + i4(mis) + "r"}
        # Future (gələcək, gəlməyəcək), aorist (gələr, gəlməz) and their pasts.
        future = before + y + a + "c" + a + q
        # The spoken first person (edəcəm, olacam) too.
        out |= _persons(future) | _past(future) | {before + y + a + "c" + a + "m"}
        if negative:
            out |= {base + "r" + a + "m", base + "r" + v + q, base + "z", base + "zs" + a + "n", base + "zs" + v + "n" + v + "z",
                    base + "zl" + a + "r"} | _past(base + "z")
        else:
            out |= _persons(before + y + a + "r") | _past(before + y + a + "r")
            if y:
                # And as speech shortens it after a vowel (istər, istərdim of istəyər, istəyərdim).
                out |= _persons(before + "r") | _past(before + "r")
        # Conditional (gəlsə, gəlsəydi), necessity (gəlməli, gəlməlidir), optative (gələ, gələk, gələlim) and imperative.
        cond = base + "s" + a
        out |= {cond + e for e in ("", "m", "n", q, "n" + i4(cond) + "z", "l" + a + "r")} | _past(cond)
        nec = base + "m" + a + "l" + i4(base + "m" + a)
        out |= {nec} | with_clitics(nec, cases=False) | {nec + "l" + a + "r"}
        opt = before + y + a
        vo = i4(opt)
        out |= {opt, opt + "m", opt + q, opt + "s" + a + "n", opt + "s" + vo + "n" + vo + "z", opt + "l" + a + "r", opt + "l" + vo + "m"}
        out |= {base, base + "s" + v + "n", base + "s" + v + "nl" + a + "r", before + y + v + "n", before + y + v + "m"}
        # Converbs (gələndə, alaraq, gələrkən, gəlmədən, getdikcə).
        out |= {opt + "nd" + a, opt + "r" + a + q, opt + "rk" + a + "n", s + "m" + a2(s) + "d" + a2(s) + "n", base + "d" + v + q + "c" + a}
        # Participles in -an (gələn), -dıq (gəldiyi) and -acaq (gələcəyi), with plural, possessive and case.
        for part in (opt + "n", base + "d" + v + q, future):
            out |= nominal_forms(part)
        # The verbal nouns in -ma (gəlməsi, gəlməyi) and -maq (gəlməyə, gəlməkdən, gəlməklə).
        noun = base + "m" + a
        out |= nominal_forms(noun)
        out |= nominal_forms(noun + q)
    return out


def _infinitive(stem):
    return stem + ("maq" if a2(stem) == "a" else "mək")


def derived_stems(verb, before_vowel=None):
    """
    The stems of [verb]'s passive and causative and of their passives (veril- of vermək, olun- of olmaq, edil- of etmək,
    çevril- of çevirmək, saxlanıl- of saxlamaq, deyil- of demək; etdir-, oxut-, etdiril-), whose forms are its own.
    """
    s = verb_stem(verb)
    if not s:
        return []
    out = []
    if ends_in_vowel(s):
        out += [s + "n", s + "n" + i4(s + "n") + "l", s + "t", s + "t" + i4(s) + "r"]
        if len(s) == 2:
            out.append(s + "y" + i4(s) + "l")
    else:
        b = before_vowel or s
        out.append(b + i4(b) + ("n" if b[-1] == "l" else "l"))
        if _syllables(b) > 1 and b[-1] == "r" and b[-2] in "ıiuü" and b[-3] not in VOWELS:
            out.append(b[:-2] + "r" + i4(b[:-2] + "r") + "l")
        causative = s + "d" + i4(s) + "r"
        out += [causative, causative + i4(causative) + "l", s + a2(s) + "rt"]
    return out


def before_vowel_stem(verb, own):
    """The stem [verb] has before a vowel where it is another (ed- of etmək: edir), as its pack forms [own] write it."""
    s = verb_stem(verb)
    if s and s[-1] == "t" and s[:-1] + "d" + i4(s) + "r" in own:
        return s[:-1] + "d"
    return None


# A word of the texts that no pack has (corpus_word) needs this share of the counts, and as many uses in the news and Wikipedia
# (not only in the subtitles, which write Turkish, English and interjections: biraz, whoa, hmm).
CORPUS_LEAST = 0.3e-6
CORPUS_NEWS_USES = 20
# It is no name (NAME_SHARE of its uses inside a sentence capitalised: Bakı, Əliyev) nor mostly half of a pair (PIECE_SHARE),
# and its other forms are written too (a share of its count: rolu, kinoda, kifayətdir), as an English word's are not (the).
NAME_SHARE = 0.3
PIECE_SHARE = 0.5
CORPUS_FORMS = 0.01
# A verb of the texts needs this many of its forms written, or more where its infinitive is not.
VERB_FORMS = 3
VERB_FORMS_UNWRITTEN = 6
TELLING_FORMS = 2
# Endings no noun has: a verb's past, present and persons (gizlətmədi, istəyirsiz, gəlirəm).
FINITE_ENDINGS = ("mədi", "madı", "mədim", "madım", "dılar", "dilər", "dular", "dülər", "ırdı", "irdi", "urdu", "ürdü", "mır",
                  "mir", "mur", "mür", "yır", "yir", "yur", "yür", "acaq", "əcək", "ıram", "irəm", "uram", "ürəm", "ırsız",
                  "irsiz", "ursuz", "ürsüz", "sınız", "siniz", "sunuz", "sünüz", "dınız", "diniz", "dunuz", "dünüz", "ladı",
                  "lədi", "ladılar", "lədilər", "dıb", "dib", "dub", "düb", "tdı", "tdi", "tdu", "tdü")
# The endings that make verbs of words, which texts write alone after a hyphen (-lənmək), are no verbs.
AFFIX_STEMS = {"lan", "lən", "laş", "ləş", "landır", "ləndir", "laşdır", "ləşdir", "lat", "lət", "las", "ləs"}
# Verbs the rules make of a noun's forms (təqmək of təqib, təqiblər), which are no verbs.
NO_VERBS = {"təqmək"}
# The endings that tell a verb's form, of the present, past, perfect, future and converbs (gəlir, gəlmir, gəldi, gəlib).
VERB_ENDINGS = ("ır", "ir", "ur", "ür", "mır", "mir", "mur", "mür", "dı", "di", "du", "dü", "dılar", "dilər", "dular", "dülər",
                "ıb", "ib", "ub", "üb", "acaq", "əcək", "araq", "ərək", "madı", "mədi", "ırdı", "irdi", "urdu", "ürdü", "malı", "məli")
# A spelling with a letter of Azerbaijani's own typed as another (cox for çox, hec for heç, yaxsi for yaxşı) this much
# commoner is the word it misspells.
MISSPELT = 3
_RESPELT = {"c": "ç", "s": "ş", "g": "ğq", "i": "ı", "ı": "i", "o": "ö", "u": "ü", "e": "ə", "a": "ə", "ç": "c", "ş": "s",
            "ğ": "g", "q": "ğ", "ö": "o", "ü": "u", "ə": "ea", "y": "j", "d": "t"}


def respellings(word, most=2):
    """
    [word] with up to [most] of its letters written as the letter they may stand for (cox: çox, yaxsi: yaxşı), and sh and
    ch as ş and ç (vetendash: vətəndaş).
    """
    out = {word, word.replace("sh", "ş").replace("ch", "ç")}
    for _ in range(most):
        out |= {w[:i] + r + w[i + 1:] for w in out for i, c in enumerate(w) if c in _RESPELT for r in _RESPELT[c]}
    # A last g or ğ for q or k (olmag, dolanışığ), and a consonant written once that is doubled (hakimiyət, haq) or twice
    # that is not (ehtiyyat).
    out |= {w[:-1] + e for w in list(out) if w[-1] in "gğ" for e in "qk"}
    out |= {word[:i + 1] + c + word[i + 1:] for i, c in enumerate(word) if c not in VOWELS and word[i + 1:i + 2] != c
            and (i + 1 == len(word) or word[i + 1] in VOWELS)}
    out |= {word[:i] + word[i + 1:] for i in range(1, len(word)) if word[i] == word[i - 1] and word[i] not in VOWELS}
    out.discard(word)
    return out


def _endings():
    """The endings alone (nın, dən, dır), which texts write after a hyphen or an apostrophe (ABŞ-nin, 2010-cu)."""
    out = set()
    for stem in ("ev", "at", "göz", "qol", "ata", "dəvə", "quzu", "ütü"):
        for form in nominal_forms(stem) | with_clitics(stem):
            out.add(form[len(stem):])
    return out - {""}


ENDINGS = _endings()


def _suffixes():
    """Every ending a word's regular forms put on it, stacked (lərindəndir, ları, yla)."""
    out = set()
    for stem in ("ev", "göz", "qol", "at", "kitab", "ata", "dəvə", "quzu", "ütü", "qapı", "gəmi", "kitabı", "evi"):
        forms = nominal_forms(stem) | {stem}
        for form in forms | {g for f in forms for g in with_clitics(f)}:
            out.add(form[len(stem):])
    return out - {""}


SUFFIXES = _suffixes()
# The forms of the texts filed under the spelling they are a regular form of need this share of the counts.
ROOT_LEAST = 0.05e-6
# A spelling is a word only if it makes this share of its forms' count itself (rol, katiblik; not pye of pyesi, ləkəl of
# ləkəli), and a verb's form only if its other forms make this share of its own (fənər).
ROOT_OWN_SHARE = 0.05
ROOT_PICK = 0.03
VERBAL_NOUN_SHARE = 0.3


def relink(freq, pos, lemmas, common, is_word, overrides, excluded, word_pos, weights, dictionaries, english_list):
    """
    Files in [lemmas] the regular forms of the pack's words that it has no word or form for, and adds to [pos] and [common]
    the words of the texts that no pack has ([english_list]: the English frequency list, whose commonest words and forms
    are English to these).
    """
    def free(form):
        # A pack entry that is no word nor name (necəsən, a phrase) is no word of the list either.
        return not pos.get(form, set()) & (word_pos | {"name"}) and not lemmas.get(form) and form not in overrides \
            and form not in excluded

    own = {}
    for form, of in lemmas.items():
        for lemma in of:
            own.setdefault(lemma, set()).add(form)
    words = sorted(w for w in pos if is_word(w) and LETTERS.fullmatch(w))
    made = {}

    def add(form, word):
        if form in freq and form != word:
            made.setdefault(form, set()).add(word)

    def paradigm(word, kinds):
        if (kinds & NOMINAL or kinds & {"pron", "det"} and word not in PERSONAL) and len(word) > 1:
            for form in nominal_forms(PLURAL_STEMS.get(word, word)) | nominal_forms(word):
                add(form, word)
        if "verb" in kinds and verb_stem(word):
            before = before_vowel_stem(word, own.get(word, set()))
            for form in verb_forms(word, before):
                add(form, word)
            for stem in derived_stems(word, before):
                if _infinitive(stem) not in pos:
                    for form in verb_forms(_infinitive(stem)):
                        add(form, word)

    for word in words:
        kinds = pos[word] & word_pos
        # The pack calls a few verbs adjectives (təsdiqləmək "confirm").
        if "verb" not in kinds and verb_stem(word) and kinds & {"adj"}:
            kinds = kinds | {"verb"}
        paradigm(word, kinds)

    def assign():
        for form, of in made.items():
            if free(form):
                lemmas[form] = sorted(of)
        made.clear()

    assign()
    # A pronoun or number of the pack that is a number's form (üçümüz "the three of us", ikiniz) is that number's.
    for word in words:
        if pos[word] & word_pos <= {"pron", "num"} and word not in PERSONAL:
            for at in range(2, len(word)):
                base = word[:at]
                if base in pos and "num" in pos[base] and word in nominal_forms(base):
                    lemmas[word] = sorted(set(lemmas.get(word, [])) | {base})
                    break
    known = {}

    def parse_clitics(new_words):
        """A form with the endings written onto any word (yaxşıdır, onunla, evdəki) is the word's before them, the longest."""
        for word in new_words:
            if pos.get(word, set()) & CLITIC_BASES:
                known[word] = [word]
        for form, of in lemmas.items():
            if form not in known and form not in excluded:
                of = [l for l in of if l in pos and is_word(l)]
                if of:
                    known[form] = of
        for form in sorted(freq):
            if not free(form) or not LETTERS.fullmatch(form):
                continue
            for at in range(len(form) - 1, 1, -1):
                base = form[:at]
                if base in known and form in with_clitics(base):
                    lemmas[form] = known[form] = list(known[base])
                    break

    parse_clitics(words)
    # Spoken spellings of the pack's words (orda, burda, hardan): the word's, with the endings written on.
    for form, word in SPOKEN.items():
        if form in freq and free(form) and word in pos:
            lemmas[form] = [word]
    parse_clitics(SPOKEN)

    # The words of the texts that no pack has.
    joined, named = shares(weights)
    news = {}
    for source in ("leipzig", "wikipedia_sentences"):
        for word, row in USAGE.get(source, {}).items():
            news[word] = news.get(word, 0) + row[0]
    subtitles = {w: row[0] for w, row in USAGE.get("subtitles", {}).items()}

    forms_cache = {}

    def forms_of(word):
        """[word]'s regular forms and those with the endings written onto any word."""
        if word not in forms_cache:
            forms = nominal_forms(word) | {word}
            forms_cache[word] = forms | {g for f in forms for g in with_clitics(f) if g in freq}
        return forms_cache[word]

    def roots(form):
        """The shorter spellings of the texts [form] is a regular form of (rol of rolunu, katiblik of katibliyinin), shortest first."""
        for at in range(3, len(form)):
            if form[at:] not in SUFFIXES:
                continue
            for root in (form[:at], form[:at - 1] + {"y": "k", "ğ": "q"}.get(form[at - 1], "") if form[at - 1] in "yğ" else None):
                if root and root in freq and form in forms_of(root):
                    yield root

    # The verbs of the texts that no pack has (toplaşmaq, maraqlanmaq, modernləşdirmək): an infinitive whose other forms are
    # written too (VERB_FORMS of them), with its passive's and causative's.
    # And one whose infinitive the texts lack, by its forms (əsəbləşir, çıxartmır): VERB_FORMS_UNWRITTEN of them.
    proposed = set()
    for form in freq:
        if freq[form] >= CORPUS_LEAST and LETTERS.fullmatch(form) and free(form):
            for ending in VERB_ENDINGS:
                if form.endswith(ending) and len(form) - len(ending) > 2:
                    proposed.add(_infinitive(form[:-len(ending)]))
    verbs = []
    for verb in sorted(w for w in set(proposed) | {w for w in freq if free(w) and LETTERS.fullmatch(w) and verb_stem(w)}
                       if len(w) > 5 and free(w) and verb_stem(w)):
        least = VERB_FORMS if verb in freq else VERB_FORMS_UNWRITTEN
        verb_count = freq[verb] if verb in freq else 0.0
        if verb_count and (named(verb) >= NAME_SHARE or joined(verb) >= PIECE_SHARE) or verb_stem(verb) in AFFIX_STEMS \
                or verb_stem(verb) in ENDINGS or verb in NO_VERBS:
            continue
        forms = verb_forms(verb) | {f for stem in derived_stems(verb) for f in verb_forms(_infinitive(stem))}
        forms = [f for f in forms if f in freq and free(f) and f != verb]
        total = verb_count + sum(freq[f] for f in forms)
        # A misspelling of another verb (goturmaq of götürmək, cixmək of çıxmaq).
        if any(freq.get(r, 0) >= MISSPELT * max(verb_count, total / 10) for r in respellings(verb, 3)) or any(
                _infinitive(r) in pos and is_word(_infinitive(r)) for r in respellings(verb_stem(verb), 3)):
            continue
        # Its forms that tell a verb, and are no regular form of a shorter spelling of the texts (fondu of fond, kilin of kil).
        telling = [f for f in forms if f.endswith(VERB_ENDINGS + FINITE_ENDINGS) and next(roots(f), None) is None]
        if len(forms) >= least and len(telling) >= TELLING_FORMS and sum(news.get(f, 0) for f in forms + [verb]) >= CORPUS_NEWS_USES:
            verbs.append(verb)
            for form in forms:
                add(form, verb)
    for verb in verbs:
        pos[verb] = {"verb"}
        common[verb] = verb
    assign()
    parse_clitics(verbs)

    # The other words of the texts that no pack has (corpus_word), shortest first, each with its regular forms.
    turkish = pack_words(dictionaries, "tr-en")
    english = english_words(english_list)
    by_sense = senses_of(dictionaries, "az-en", lower)
    turkish_senses = senses_of(dictionaries, "tr-en", lower, first=True)

    def turkish_for(word):
        """The Azerbaijani word, TURKISH_SHARE times commoner, of a Turkish word's first sense (azadlıq for özgürlük)."""
        return turkish_word(word, turkish_senses, by_sense, lambda w: freq.get(w, 0))

    def corpus_word(word, forms):
        """
        Whether [word], whose other forms of the texts are [forms], reads as a word: no ending alone, name or half of pairs,
        misspelling, English or Turkish word; used in the news and Wikipedia, with its other forms written too.
        """
        if word in ENDINGS or not any(c in VOWELS for c in word) or named(word) >= NAME_SHARE or joined(word) >= PIECE_SHARE:
            return False
        # A verb's form (gizlətmədi, istəyirsiz) is no noun, whether or not its verb is a word.
        if word.endswith(FINITE_ENDINGS) and word not in known:
            return False
        if any(freq.get(r, 0) >= MISSPELT * freq[word] for r in respellings(word, 3)):
            return False
        uses = sum(news.get(f, 0) for f in forms + [word])
        others = sum(freq[f] for f in forms)
        if uses < CORPUS_NEWS_USES or others < CORPUS_FORMS * freq[word]:
            return False
        if word in english and others < 5 * CORPUS_FORMS * freq[word]:
            return False
        # A Turkish word the subtitles write more than the news (biraz), or one Azerbaijani has a commoner word of its sense for
        # (özgürlük for azadlıq).
        if word in turkish and (sum(subtitles.get(f, 0) for f in forms + [word]) > uses or turkish_for(word)):
            return False
        return True

    # Each free form of the texts goes to the commonest spelling it is a regular form of: a word's (zonada of zona, zon's), or
    # one no pack has, which is a word itself if corpus_word says so (rol: rolu, rolunu; katiblik: katibliyinin), or one the pack
    # has only as a verb's form, which is a noun too if the texts write its other forms (fənər "lantern": fənərləri, fənərin;
    # not fənmək's aorist alone).
    families = {}
    for form in sorted(f for f, c in freq.items() if c >= ROOT_LEAST and LETTERS.fullmatch(f) and free(f) and not verb_stem(f)):
        found = list(roots(form))
        if not found:
            families.setdefault(form, [])
            continue
        # The shortest that is not much rarer than the commonest (pyes, not pye, of pyesi; adres, not adresi, of adresinə).
        top = max(freq[r] for r in found)
        root = next(r for r in found if freq[r] >= ROOT_PICK * top)
        if root in known:
            owners = known[root]
            if is_word(root) or all(pos.get(o, set()) & NOMINAL for o in owners):
                lemmas[form] = list(owners)
            elif all("verb" in pos.get(o, set()) for o in owners):
                families.setdefault(root, []).append(form)
        elif free(root):
            families.setdefault(root, []).append(form)
    added = []
    for word in sorted(families, key=lambda w: (len(w), w)):
        forms = families[word]
        others = sum(freq[f] for f in forms)
        if len(word) < 3 or word not in freq or freq[word] + others < CORPUS_LEAST or freq[word] < ROOT_OWN_SHARE * (freq[word] + others):
            continue
        if word in known and others < VERBAL_NOUN_SHARE * freq[word]:
            continue
        if corpus_word(word, forms):
            added.append(word)
            pos[word] = set(pos.get(word, set())) | {"noun"}
            common[word] = word
            for form in forms:
                lemmas[form] = [word]
    parse_clitics(added)


# The English list's words taken for English: its first ENGLISH_TOP rows, with their forms.
ENGLISH_TOP = 3000


def english_words(path):
    out = set()
    try:
        with open(path, encoding="utf-8") as f:
            rows = [line.rstrip("\n").split("\t") for line in f if not line.startswith("#")]
    except OSError:
        return out
    for row in rows[:ENGLISH_TOP]:
        out.add(row[0].lower())
        out.update(row[1].split() if len(row) > 1 else ())
    return out


# A Turkish word is Azerbaijani's when no word of its first sense is this much commoner (batı, özgürlük, yetkili are not).
TURKISH_SHARE = 5


def gloss_keys(gloss, first=False):
    """The senses an English gloss names, plainly ("to confirm (a statement)" is confirm), or with [first] its first."""
    gloss = re.sub(r"\([^)]*\)", "", gloss).lower()
    keys = [re.sub(r"^(?:to|a|an|the) ", "", g.strip()) for g in re.split(r"[,;]", gloss) if g.strip()]
    return set(keys[:1] if first else keys)


def senses_of(dictionaries, name, lowercase, first=False):
    """A pack's words by each sense their glosses name, or with [first] each word's first gloss's senses."""
    import json
    import os
    import sqlite3
    path = os.path.join(dictionaries, f"{name}.sqlite")
    out = {}
    if not os.path.exists(path):
        return out
    db = sqlite3.connect(path)
    for word, senses in db.execute("SELECT word_lc, senses FROM entries ORDER BY id"):
        glosses = [g for sense in json.loads(senses) for g in sense.get("glosses", [])]
        word = lowercase(word)
        if first:
            if glosses and word not in out:
                out[word] = gloss_keys(glosses[0], first=True)
            continue
        for gloss in glosses:
            for key in gloss_keys(gloss):
                out.setdefault(key, set()).add(word)
    db.close()
    return out


def turkish_word(word, turkish_senses, by_sense, count):
    """The Azerbaijani word TURKISH_SHARE times commoner than [word] that has its Turkish first sense, or None."""
    for key in sorted(turkish_senses.get(word, ())):
        for other in sorted(by_sense.get(key, ())):
            if other != word and count(other) >= TURKISH_SHARE * max(count(word), 1e-9):
                return other
    return None


def pack_words(dictionaries, name):
    """The words and forms of a pack."""
    import os
    import sqlite3
    path = os.path.join(dictionaries, f"{name}.sqlite")
    if not os.path.exists(path):
        return set()
    db = sqlite3.connect(path)
    out = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w}
    db.close()
    return out


# How each word is written in each source (read_usage): all its uses, those in lowercase, those with a capital after a word
# of the same sentence, and those joined to another word by a hyphen (gediş-gəliş).
USAGE = {}
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
_IN_SENTENCE = re.compile(r",?\s+")
# A form used once in the subtitles counts as not used there, and one used n times as n - 1 times.
SUBTITLE_DISCOUNT = 1


def lower(text):
    return text.replace("I", "ı").replace("İ", "i").lower()


def count_usage(lines):
    """How [lines] write each word, lowercased: [all, plain, inside, joined] uses."""
    usage = {}
    for line in lines:
        line = line.replace("’", "'")
        end, last, linked, i = 0, None, False, 0
        for match in WORD.finditer(line):
            word = match.group(0)
            key = lower(word)
            row = usage.get(key)
            if row is None:
                row = usage[key] = [0, 0, 0, 0]
            row[0] += 1
            gap = line[end:match.start()]
            if word[0] == key[0]:
                row[1] += 1
            elif i and _IN_SENTENCE.fullmatch(gap):
                row[2] += 1
            if i and gap == "-":
                if not linked:
                    usage[last][3] += 1
                row[3] += 1
                linked = True
            else:
                linked = False
            end, last, i = match.end(), key, i + 1
    return usage


def leipzig_sentences(path):
    import io
    import tarfile
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            yield line.rstrip("\n").partition("\t")[2]


def subtitle_lines(path):
    """The subtitles' lines in the Latin alphabet (two in five are South Azerbaijani's Arabic one)."""
    import gzip
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if not any("\u0600" <= c <= "\u06ff" for c in line):
                yield line


def read_usage(paths):
    """USAGE from each source's text: [paths] maps a source to its Leipzig corpora or, for the subtitles, their file."""
    for source, files in paths.items():
        if source == "subtitles":
            USAGE[source] = count_usage(subtitle_lines(files))
        else:
            usage = {}
            for path in files:
                for word, row in count_usage(leipzig_sentences(path)).items():
                    old = usage.setdefault(word, [0, 0, 0, 0])
                    for k in range(4):
                        old[k] += row[k]
            USAGE[source] = usage


def prepare(found, paths):
    """The sources' counts, with each subtitle form's SUBTITLE_DISCOUNT taken off; reads USAGE."""
    read_usage(paths)
    out = []
    for name, counts, label in found:
        if name == "subtitles":
            counts = {w: n - SUBTITLE_DISCOUNT for w, n in counts.items() if n > SUBTITLE_DISCOUNT}
        out.append((name, counts, label))
    return out


def shares(weights):
    """
    Functions of a form: of its uses, the share written joined by a hyphen, and the share capitalised inside a sentence of
    those inside one, over the sources by [weights].
    """
    totals = {s: sum(r[0] for r in u.values()) or 1 for s, u in USAGE.items()}

    def mean(form, top, bottom):
        up = down = 0.0
        for s, n in totals.items():
            row = USAGE[s].get(form)
            if row:
                w = weights.get(s, 0) / n
                up += w * sum(row[k] for k in top)
                down += w * sum(row[k] for k in bottom)
        return up / down if down else 0.0
    return (lambda form: mean(form, (3,), (0,))), (lambda form: mean(form, (2,), (1, 2)))


# A word written mostly as half of a hyphenated pair or doubled word (gəliş, tələm, salamat) counts only its uses alone; so does
# one written mostly with a capital inside a sentence (Fidan, Həmzə, Hürriyyət, Məşhəd), which is a name. Words past the first
# CANDIDATES are not looked at.
PIECE_FOLD_SHARE = 0.5
NAMED_FOLD_SHARE = 0.5
CANDIDATES = 16_000
# The pack's tags of a sense no course teaches: vulgar and offensive words, dialect and South Azerbaijani (Iran's) words.
NOISE_TAGS = {"vulgar", "offensive", "derogatory", "dialectal", "South-Azerbaijani", "obsolete", "Qazakh", "Ordubad", "Kurdamir",
              "Salyan", "Tabriz", "Zangilan", "Zaqatala", "Gadabay", "Nakhchivan"}
# Words the rules miss: names, misspellings, Turkish words, pieces and the like.
NOISE_BY_HAND = set("""
nolmaq noolmaq olamaq olarmaq etimək istiymək isteymək gozleymək bilmeymək danismək dushunmaq yashaymaq yasaymaq tapilmaq
çıxardmaq doğruldmaq oturdmaq qabardmaq keçirdmək gizlədmək çıxardar keçirdib başladıb yaşadıb öldürtdü bəyanlaymaq
təstiqləmək eliymək neyləsin neynək neyçün neyləməli mənimçün olmalıdı etməlidi maraqlıdı görsənir görsənə bilərsiz kimiler
ibn eyn ist edici lin but qodu psix bla benn dey bro çe sit boss gözl temi rin kom sea ram nov məs kəl bam red cip ce zin
maq səbə sak pal tum lotu avtoş kurasiya lari emo mid siya feli za lik oma hep kuti cod ze morfi beh hin dığa maz cay çəm
ting baw dü pus abra qall vasil babi şu yok degil deil ediyor diye sonuc ilginc yüzil kökənli ilçə gəlişmə sayğısızlıq ödül
görəv ipucu topluluq yalnızlıq işbirliyi suçlamaq suçladı suçlanmaq önləmək öncül dartışmaq qafa çocuq rüzgar uyqu sürəc
sözlük sözcüyü yabançı bilgisayar koğuş orman doğu batı ünlü anayasa uluslararası konum yanıt armağan yanardağ dolayısıyla
dolay kirli şişman kitayski zapravka bomj naçalnik razborka siğə şaiyə müqaisə valideyin hakimyyət milliyətçilik televizya
tempratur orjinal inkşaf inkshaf cixis cameə strit prizident telebeler olkelerde olkelerinde meseleler gelecekde derecede
milletde konteksdə deklorasiya xobbi qurup sanbal devr məllim ümüd müşaiyət müşayət dalıyca təsiril yüzminlər yüzminlərlə
yaşadılması ünvanladı təkrarladı yayımladı adladı payladı əvəzlədi təsdiqlədi kapitalbank bakıelektrikşəbəkə yapokratiya
yapokrat yaptokrat zilhiccə neftxuda bronx gestapo mətanət coşqun pərvanə şaban həmzə fidan bakir müzəffər yalçın xaliq
soltan valid hilal məsud izzət cahan jalə çələbi cəfəri tumurcuq hürriyyət buta məşhəd samur təbrizli vəli fahişəxana
ermənipərəst
""".split())
# What fold did: the words it left out, with why.
DROPPED = {}


def _scale_uses(forms, words, share, least):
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


def tagged_noise(dictionaries):
    """The pack's words whose every sense is tagged NOISE_TAGS (daşşaq "vulgar"; not gədə, which has untagged senses too)."""
    import json
    import os
    import sqlite3
    path = os.path.join(dictionaries, "az-en.sqlite")
    if not os.path.exists(path):
        return set()
    db = sqlite3.connect(path)
    tagged, plain = set(), set()
    for word, senses in db.execute("SELECT word_lc, senses FROM entries"):
        word = lower(word)
        for sense in json.loads(senses):
            (tagged if set(sense.get("tags", ())) & NOISE_TAGS else plain).add(word)
    db.close()
    return tagged - plain


def fold(scores, forms, pos, weights, dictionaries):
    """
    After the counting: a word's count is only its uses as that word. A pair written with a hyphen, which the reader cuts in
    two, is no word of the list; halves of pairs (PIECE_FOLD_SHARE) and names (NAMED_FOLD_SHARE) count only their other uses;
    words the pack has only in senses tagged NOISE_TAGS and NOISE_BY_HAND are no words of the list.
    """
    words = sorted(scores, key=lambda w: (-scores[w], w))[:CANDIDATES]
    DROPPED.clear()
    # A form written with a hyphen (təzə-təzə, ola-ola) is no form the reader finds.
    for word in words:
        for form in [f for f in forms[word] if "-" in f and f != word]:
            del forms[word][form]
        scores[word] = sum(forms[word].values())
    named = lambda form: 0.0  # noqa: E731
    if USAGE:
        joined, named = shares(weights)
        touched = _scale_uses(forms, words, joined, PIECE_FOLD_SHARE) | _scale_uses(forms, words, named, NAMED_FOLD_SHARE)
        for word in touched:
            scores[word] = sum(forms[word].values())
    noise = tagged_noise(dictionaries)
    for word in words:
        why = None
        if "-" in word or " " in word:
            why = "pair"
        elif word in NOISE_BY_HAND:
            why = "hand"
        elif word in noise:
            why = "tagged"
        elif word.endswith(("lı", "li", "lu", "lü")) and len(word) > 4 and (
                pos.get(word[:-2], set()) & {"name"} and not pos[word[:-2]] - {"name"} or named(word[:-2]) >= NAMED_FOLD_SHARE):
            # A name's -lı (təbrizli, naxçıvanlı, şamaxılı): of a place or family.
            why = "demonym"
        if why:
            DROPPED[word] = why
            scores.pop(word, None)
