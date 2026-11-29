"""
Malay words and forms for the frequency list.

The ms-en pack (11,000 entries) lists some affixed verbs as words of their own (mengajar, menjelaskan, selamatkan,
bertanya) and has no entry or form for many others (menggunakan, dibeli, diambil, memeriksa, mengucapkan), so the list
filed a verb's voices under different words or dropped them. Nor has it many everyday words (penting, petani, sila,
terakhir, tersenyum). So (relink):

- a word of the Indonesian packs is a Malay word where the ms pack has no word or form spelled so and Malaysian web
  text uses it (OTHER_PACKS, MALAYSIAN_SHARE): Indonesian-only words (uang, mobil, karena, pikir) are written in
  subtitles, not on .my pages;
- a root's verb forms go to the root: meN-, di-, ber-, memper-/diper- with or without -kan/-i, and -kan/-i alone
  (ajar: mengajar, diajar, mengajarkan, mengajari; guna: menggunakan, digunakan, gunakan; tanya: bertanya, ditanya,
  tanyakan), and so do they with a clitic (menggunakannya). A pack word so spelled goes there too when it is a verb
  alone, unless it is a root itself, whose own forms text writes (menang: memenangi; didik: mendidik);
- a word with -nya the packs have as an adverb (biasanya, akhirnya) is its word's, as the reader reads it;
- se- with a time or measure word (sehari, seminggu, setahun, seorang) is that word's.

Derived nouns and adjectives (pelajar, pendidikan, makanan, terakhir, tertentu) and the other ter- words stay words of
their own.

Many common Malaysian words are in no pack (tempatan, selesa, jualan, peperiksaan, percutian, penghantaran, telefon
bimbit), so a word of Malaysian web text that no pack has is a word too when it reads as one (corpus_word): mostly
written in lower case mid-sentence, not English, not a piece of hyphenated words, not two words written solid
(pilihanraya, diatas) or a misspelling of a commoner word (kebanyakkan); its verb forms go to it, and its ter- forms to
their root. A word the pack has only as a classifier or a name (helai, keping, peratus, matahari) is the Indonesian
packs' word where Malaysian text uses it.

A word of the list is no word of a course (noise, by the corpus's sentences and the pack's senses) when it is mostly a
name or a piece of one (Lau, Banting, Sungai Lembing, Bagan Serai, Abdul Karim), English (sound, cup), Indonesian
(kantor, canda), colloquial or slang, a piece of hyphenated words, or in NOISE_BY_HAND; a spelling the pack calls
another's (gi of pergi, ulu of hulu, episode of episod) and a ter- voice form glossed as its verb's participle
(terancam of ancam, terjamin of jamin) are that word's.
"""
import collections
import io
import json
import os
import re
import sqlite3
import tarfile

LETTERS = re.compile(r"[a-z]+")
# The Indonesian packs, whose words Malay mostly shares.
OTHER_PACKS = ["id-en", "id-fr", "id-pl", "id-pt", "id-ru", "id-zh"]
# An Indonesian pack's word counts as Malay when Malaysian web text (Leipzig's .my crawl) has at least this share of
# its count in the blend: penting 1.0, sila 0.9, tersenyum 0.6, but uang 0.01, karena 0.05, banget 0.03.
MALAYSIAN_SHARE = 0.25
# What the reader takes off a word (check_course's indonesian_bare): the particles, then the possessives.
PARTICLES = ("lah", "kah", "pun", "tah")
POSSESSIVES = ("nya", "ku", "mu")
# The words se- ("one") is put before: sehari, seminggu, seorang, sebuah.
MEASURES = {
    "hari", "minggu", "bulan", "tahun", "jam", "minit", "saat", "malam", "pagi", "petang", "abad", "dekad", "orang",
    "buah", "ekor", "biji", "helai", "keping", "batang", "pasang", "cawan", "gelas", "botol", "pinggan", "mangkuk",
    "kilo", "kilometer", "meter", "liter", "jenis", "kumpulan",
}
# An Indonesian pack's word needs at least this share of the counts (one in a million): rarer ones are mostly Indonesian
# spellings (keuangan for kewangan, sorga for syurga).
LEAST = 1e-6
# The kinds a pack word so spelled may have to be a root's verb form (bertanya, mengajar, berada "to be at" and adj).
VERBAL = {"verb", "adj", "noun"}
# How much a verb root counts above another root that makes the same form (root_of).
VERB_WEIGHT = 10
# A word is a root itself, not another's form, when its own forms make this share of its count (memenangi of menang).
ROOT_SHARE = 0.02
# Indonesian packs' words that are English, abbreviations, names or misspellings in Malaysian text.
NOT_WORDS = {
    "dr", "en", "km", "sri", "go", "de", "am", "web", "set", "super", "kim", "tok", "wan", "ali", "dato", "pak", "mara",
    "not", "are", "top", "real", "order", "per", "pro", "sun", "port", "los", "non", "lin", "hong", "wong", "malik", "amir",
    "hafiz", "zahid", "gombak", "ampang", "besut", "metro", "fam", "nas", "ram", "android", "email", "area", "didalam",
    "kedalam", "menit", "mikir", "bel", "kop", "meng", "aja",
}
# The kinds of word that make verbs.
CONTENT = {"noun", "verb", "adj", "adv", "num"}
# Words spelled as a root's form that are words of their own (berani "brave", not rani's; gulai "curry", not gula's).
OWN = {"berani", "capai", "gulai", "daki", "kasi", "maki", "berak", "tarikan", "bercukur", "mengeong", "mengelek", "mengaku", "berhala"}
# Forms whose root is not the commonest that makes them.
ROOTS = {
    **{f: ["tahu"] for f in ("ketahui", "mengetahui", "diketahui", "ketahuilah", "mengetahuinya", "diketahuinya")},
    "menumpukan": ["tumpu"], "ditumpukan": ["tumpu"],
    # mengaku "to admit" is no form of aku "I".
    **{f: ["mengaku"] for f in ("mengakui", "diakui", "akui", "mengakuinya", "diakuinya", "akuilah")},
    # Forms VERB_WEIGHT gives to the wrong verb (beramal of amal, not ramal; mengeratkan of erat, not kerat).
    **{f: ["amal"] for f in ("beramal", "beramallah")},
    **{f: ["perangkap"] for f in ("memerangkap", "memerangkapkan", "diperangkap")},
    **{f: ["erat"] for f in ("mengerat", "mengeratkan", "dieratkan", "eratkan")},
    **{f: ["suai"] for f in ("menyuai", "disuai", "menyuaikan", "disuaikan")},
    **{f: ["tapai"] for f in ("menapai", "ditapai")},
    "menyepi": ["sepi"],
}

# Malaysian web text (Leipzig's .my crawl, one of the list's sources), whose sentences tell how a word is written.
CORPUS = "leipzig-msa-my_web_2013_1M.tar.gz"
TOKEN = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
# A word of no pack is a word when it has at least this count (one in two million) and this share of its count from
# Malaysian web text (MALAYSIAN_SHARE's measure): Indonesian subtitles' words (karena, terlihat, sihir) have less.
CORPUS_LEAST = 0.5e-6
CORPUS_SHARE = 0.75
# Below this count (one in a million) such a word must be made of another with affixes (affixed_roots).
CORPUS_RARE = 1e-6
# A word is written in lower case in at least this share of its uses mid-sentence (names: umno, najib, petaling).
CORPUS_LOWER = 0.2
# A word is English when English text has it at least this share of its count here (your, popular, single).
CORPUS_ENGLISH = 0.5
# A word of the pack is English when English text has it this many times as often and it is written in lower case less
# than this share of its uses (sound, along, start, personal, level; not festival, studio, ideal, genius).
PACK_ENGLISH, PACK_ENGLISH_LOWER = 3, 0.6
# A word is Indonesian when Indonesian text has it this many times as often as Malaysian web text, or than this count
# where that has none (kantor, sepeda, butuh, gratis, toko, persen; not selalu, peduli, entah, bingung).
INDONESIAN_TIMES, INDONESIAN_FLOOR = 60, 0.05e-6
# A misspelling (kebanyakkan, eletrik) has a word a consonant away at least this many times commoner, a vowel more or
# less or two letters swapped this many (sebgai, unutk), or another vowel this many (definasi; not pencirian, lampai).
MISSPELT, MISSPELT_VOWEL, MISSPELT_OTHER = 10, 20, 50
# Two words written solid lost their space when both are this many times commoner (penduduktenang, biliksatu).
SOLID = 100
# A word of the list is a name when fewer than this share of its uses mid-sentence are in lower case (Lau, Banting,
# Karim, Kangsar), and it has at least USAGE_LEAST of them...
NAME_LOWER = 0.08
USAGE_LEAST = 10
# ...unless it is a title or the head of names, followed by a capitalised word this often and by this many different
# ones (Tanjung, Wisma, Leftenan, Datin).
TITLE_NEXT, TITLE_FOLLOWERS = 0.9, 15
# A piece of a place's or a person's name: written in lower case less than this share, and written after a capitalised
# place word or name word (PLACE_HEADS, NAME_HEADS) in at least PIECE_SHARE of its uses (Sungai Lembing, Bagan Serai,
# Kuala Pilah, Abdul Karim, Allahu Akbar).
PIECE_LOWER, PIECE_SHARE = 0.4, 0.4
PLACE_HEADS = {
    "sungai", "sg", "bandar", "bagan", "kampung", "kg", "padang", "kuala", "pulau", "bukit", "batu", "teluk", "telok",
    "tanjung", "tg", "taman", "jalan", "jln", "kota", "pekan", "pasir", "air", "ayer", "alor", "gua", "lubuk", "parit",
    "permatang", "simpang", "ulu", "hulu", "changkat", "pengkalan", "pantai", "ladang", "felda", "lembah", "tasik",
    "gunung", "seri", "sri", "lahad", "port", "lebuh", "lorong", "persiaran", "daerah", "parlimen", "dun", "mukim",
}
NAME_HEADS = {
    "abdul", "abd", "ab", "mohd", "md", "muhammad", "mohamad", "mohamed", "mohammad", "ahmad", "siti", "nur", "nurul",
    "datuk", "dato", "datin", "tan", "tun", "tunku", "tengku", "raja", "wan", "nik", "che", "haji", "hj", "hajah", "encik",
    "puan", "dr", "prof", "ustaz", "ustazah", "pak", "mak", "tok", "cik", "bin", "binti", "bt", "allahu", "sultan",
    "tuanku", "syed", "sharifah", "puteri", "putera", "awang", "dayang", "mr", "mrs", "ms", "sir", "saint", "st",
}
# An abbreviation is written in capitals at least this share of its uses (IPTA, KLIA, USIM, ISO).
ABBREVIATION = 0.5
# Days and months are written with a capital.
CALENDAR = {
    "isnin", "selasa", "rabu", "khamis", "jumaat", "sabtu", "ahad", "januari", "februari", "mac", "april", "mei", "jun",
    "julai", "ogos", "september", "oktober", "november", "disember",
}
# The pack's tags of a sense no course teaches: words of speech, slang and chat (not a dated word: dakwat).
COLLOQUIAL = {"colloquial", "slang", "Internet", "informal", "vulgar"}
# And the tags of a word of another region's or a dialect's speech (gawak, abab), unless Malaysia's too or Malaysian web
# text uses it as much as the other sources (lokasi, ilmuwan, cabai).
REGIONAL = {"dialectal", "Singapore", "Indonesia", "Brunei", "Riau", "Pahang", "Javanese", "Jakarta", "Sabah", "Medan", "Penang",
            "North", "Eastern", "Southern", "Thailand", "Johore", "Sarawak-Malay"}
# A gloss that makes a word another's spelling or shortening (gi of pergi, ulu of hulu, tau of tahu).
SPELLING_OF = re.compile(
    r"^(?:\([^)]*\)\s*)?(?:apheretic|syncopic|paragogic|alternative|dated|obsolete|archaic|nonstandard|informal|"
    r"colloquial|indonesian|eye dialect|pronunciation|variant|schwa-variety|/[a-z]/-variety)(?: form| spelling)? of ([a-z][a-z-]*)", re.I)
VARIANT_IN = re.compile(r"^\((?:variant|indonesian spelling|dated spelling|alternative spelling) of ([a-z-]+)\)", re.I)
INDONESIAN = re.compile(r"^\(Indonesian\)|^Indonesian (?:spelling|form) of", re.I)
# Words of the list no rule catches: names, English, abbreviations, colloquial words and pieces (list fix 1).
NOISE_BY_HAND = {
    "murai", "opera", "suria", "kesatria", "akbar", "banting", "kubang", "hilir", "au", "tata", "demo", "melepak", "lepak",
    "muslim", "exco", "maha", "persatu", "favorites", "spambots", "drupal", "dihantarmesej", "perlaksanaan", "secukup",
    "gangster", "saleh", "mal", "anu", "zadah", "sinetron", "lokal", "laba", "nek", "stail", "bek", "pixel", "gadget",
    "intro", "hatrik", "puma", "barua", "keusahawan", "kecermelangan", "nego", "awning", "hardcopy", "explorace", "zhulian",
    "colostrum", "topup", "ngok", "acapella", "chalok", "syafiqah", "khairun", "robik", "ef", "siyasi", "webmaster",
    "megapixel", "navigationattorney", "maafpenyelia", "wasallam", "warahmatullahi", "wabarakatuh", "sallallahu",
    "shallallahu", "ekslusif", "sessi", "namum", "perihatin", "keperihatinan", "mengistiharkan", "memberansangkan", "utuk",
    "deman", "ngada", "eperolehan", "emailkan", "netbook", "hypermarket", "maggi", "kelisa", "wego", "tonto", "poco",
    "pundek", "bencong", "walaun", "laksmi",
}


def vowels(word):
    """How many syllables [word] has: its vowels, ai, au and oi as one (luar has two, cat and bom one)."""
    return len(re.findall(r"ai|au|oi|[aeiou]", word))


def men(root):
    """The spellings of meN- with [root]: mengajar, menggunakan, mengira, membeli, memilih, mencari, menulis, menyimpan."""
    c, out = root[0], []
    if c in "aeiou" or c in "gh":
        out.append("meng" + root)
    elif c == "k":
        # And kept before some (mengkaji).
        out += ["meng" + root[1:], "mengk" + root[1:]]
    elif c in "bfv":
        out.append("mem" + root)
    elif c == "p":
        # p drops (memilih), and stays in loans and punya (memproses, mempunyai).
        out += ["mem" + root[1:], "mem" + root]
    elif root.startswith("sy") or c in "cdjz":
        out.append("men" + root)
    elif c == "s":
        out.append("meny" + root[1:])
    elif c == "t":
        # t drops (menulis), and stays in some (mentadbir).
        out += ["men" + root[1:], "men" + root]
    elif c in "lmnrwy":
        out.append("me" + root)
    if vowels(root) == 1:
        # A root of one syllable takes menge- (mengecat, mengebom).
        out.append("menge" + root)
    return out


def ber(root):
    """ber- with [root]: bertanya, bermain; be- before r and a first syllable in -er (berehat, bekerja)."""
    if root[0] == "r":
        return ["be" + root, "ber" + root]
    if re.match(r"[^aeiou]er", root):
        return ["be" + root, "ber" + root]
    return ["ber" + root]


def paradigm(root):
    """A root's verb forms but itself: meN-, di-, ber-, memper-/diper- with or without -kan/-i, and -kan/-i alone."""
    out = set()
    for suffix in ("", "kan", "i"):
        if suffix == "i" and root.endswith("i"):
            continue
        if suffix:
            out.add(root + suffix)
            out.add("per" + root + suffix)
        out.update(m + suffix for m in men(root))
        out.update(("di" + root + suffix, "memper" + root + suffix, "diper" + root + suffix))
        if suffix != "i":
            out.update(b + suffix for b in ber(root))
    # And ber- verbs' meN- and di- with -kan (memberhentikan, diberhentikan of berhenti).
    out.update(p + b + "kan" for b in ber(root) for p in ("mem", "di"))
    out.discard(root)
    return out


def bare(form):
    """[form] without the clitics the reader takes off (menggunakannya, ambillah, diambilnya), longest first."""
    out = []
    for particle in ("",) + PARTICLES:
        if particle and not (form.endswith(particle) and len(form) - len(particle) >= 3):
            continue
        stem = form[:len(form) - len(particle)]
        if particle:
            out.append(stem)
        for possessive in POSSESSIVES:
            if stem.endswith(possessive) and len(stem) - len(possessive) >= 3:
                out.append(stem[:-len(possessive)])
    return out



def read_one(parts):
    """Whether the reader reads a hyphenated word as one, its first part (check_course: kanak-kanak, berlari-lari, seolah-olah)."""
    return len(parts) == 2 and (parts[1] == parts[0] or parts[0] in bare(parts[1]) or parts[0].endswith(parts[1]))


def read_usage(path, pairs):
    """
    How Malaysian web text writes its words, from the corpus's sentences: per word its uses mid-sentence in lower case
    and capitalised, its capitalised uses after a capitalised word, before one, after a place or name word (PLACE_HEADS,
    NAME_HEADS), the capitalised words after it; its uses alone, as the reader's word of a hyphenated word and as a piece
    of one, and in capitals; and the counts of the word pairs [pairs] written apart.
    """
    usage = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0, 0, 0])
    followers = collections.defaultdict(set)
    apart = collections.Counter()
    if not os.path.exists(path):
        return usage, followers, apart
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            tokens = TOKEN.findall(line.rstrip("\n").partition("\t")[2])
            last = ""
            for i, token in enumerate(tokens):
                word = token.lower()
                if "-" in word:
                    parts = [p for p in word.split("-") if p]
                    if read_one(parts):
                        usage[parts[0]][6] += 1
                    else:
                        for part in parts:
                            usage[part][7] += 1
                    last = ""
                    continue
                if (last, word) in pairs:
                    apart[last, word] += 1
                counts = usage[word]
                counts[5] += 1
                if len(token) > 1 and token.isupper():
                    counts[8] += 1
                if i and token.islower():
                    counts[0] += 1
                elif i and token[0].isupper() and not token.isupper():
                    counts[1] += 1
                    before = tokens[i - 1]
                    if before[0].isupper():
                        counts[2] += 1
                        if before.lower() in PLACE_HEADS or before.lower() in NAME_HEADS:
                            counts[4] += 1
                    after = tokens[i + 1] if i + 1 < len(tokens) else ""
                    if after[:1].isupper():
                        counts[3] += 1
                        followers[word].add(after)
                last = word
    return usage, followers, apart


def pack_senses(path):
    """The ms-en pack's senses per word: (glosses, tags) of each."""
    out = collections.defaultdict(list)
    if not os.path.exists(path):
        return out
    db = sqlite3.connect(path)
    for word_lc, senses in db.execute("SELECT word_lc, senses FROM entries ORDER BY id"):
        for sense in json.loads(senses):
            out[word_lc].append((sense.get("glosses", []), set(sense.get("tags", []))))
    db.close()
    return out


def english(word):
    """How common [word] is in English, or 0 without wordfreq."""
    try:
        import wordfreq
    except ImportError:
        return 0.0
    return wordfreq.word_frequency(word, "en")


def indonesian(word):
    """How common [word] is in Indonesian, or 0 without wordfreq."""
    try:
        import wordfreq
    except ImportError:
        return 0.0
    return wordfreq.word_frequency(word, "id")


def one_away(word):
    """
    The spellings a consonant longer or shorter than [word] (kebanyakkan: kebanyakan; eletrik: elektrik; menganggu:
    mengganggu); not -an's and -kan's (hentian is no hentikan).
    """
    out = {word[:i] + word[i + 1:] for i in range(len(word)) if word[i] not in "aeiou"}
    out.update(word[:i] + c + word[i:] for i in range(len(word) + 1) for c in "bcdfghjklmnprstwyz")
    out.discard(word)
    # But a root in -k takes no -kan in a ke- noun (kebanyakkan, kerosakkan are kebanyakan, kerosakan misspelt).
    if word.endswith("kan") and not (word.startswith("ke") and word.endswith("kkan")):
        out.discard(word[:-3] + "an")
    elif word.endswith("an"):
        out.discard(word[:-2] + "kan")
    return out


def vowel_away(word):
    """
    The spellings a vowel longer or shorter than [word], or with two letters swapped (sebgai: sebagai; unutk: untuk),
    which a misspelling has MISSPELT_VOWEL times commoner (jualan is no jalan's).
    """
    out = {word[:i] + word[i + 1:] for i in range(len(word)) if word[i] in "aeiou"}
    out.update(word[:i] + c + word[i:] for i in range(len(word) + 1) for c in "aeiou")
    out.update(word[:i] + word[i + 1] + word[i] + word[i + 2:] for i in range(len(word) - 1))
    out.discard(word)
    return out


def vowel_other(word):
    """The spellings with another vowel than one of [word]'s (definasi: definisi), which a misspelling has MISSPELT_OTHER times commoner."""
    out = {word[:i] + c + word[i + 1:] for i in range(len(word)) if word[i] in "aeiou" for c in "aeiou"}
    out.discard(word)
    return out


# The affixes that make Malay nouns, adjectives and verbs, with the nasal of peN- and meN- and the consonant it takes the
# place of (pemandu of pandu, penulis of tulis, pengurus of urus or kurus, penyimpan of simpan).
PREFIXES = {
    "pem": ("", "p"), "pen": ("", "t"), "peng": ("", "k"), "peny": ("s",), "pe": ("",), "per": ("",), "ke": ("",),
    "ber": ("",), "be": ("",), "se": ("",), "ter": ("",), "juru": ("",), "di": ("",), "mem": ("", "p"), "men": ("", "t"),
    "meng": ("", "k"), "meny": ("s",), "me": ("",), "": ("",),
}
SUFFIXES = ("an", "kan", "i", "nya", "isme", "wan", "wati", "iah", "")


def affixed_roots(word):
    """The words [word] may be made of with PREFIXES and SUFFIXES (pembajaan: baja, pbaja...; kerancakan: rancak)."""
    out = set()
    for prefix, heads in PREFIXES.items():
        if not word.startswith(prefix):
            continue
        for suffix in SUFFIXES:
            if not prefix and not suffix or not word.endswith(suffix):
                continue
            stem = word[len(prefix):len(word) - len(suffix)]
            for head in heads:
                if len(stem) >= 3:
                    out.add(head + stem)
    return out


def splits(word):
    """
    [word] cut in two, a part of at least two letters before one of at least three (di atas, pilihan raya), or two words
    that share the letter where they meet (samada: sama ada, tengahari: tengah hari).
    """
    out = [(word[:i], word[i:]) for i in range(2, len(word) - 2)]
    return out + [(word[:i], word[i - 1:]) for i in range(3, len(word) - 1)]



def element(word, senses):
    """Whether the pack glosses [word] as a chemical element (aktinium)."""
    return any("chemical element" in g for glosses, _ in senses.get(word, ()) for g in glosses)


def gloss_words(glosses):
    """The words of [glosses], lower-cased."""
    return [w for g in glosses for w in re.findall(r"[a-z]+", g.lower())]


def participle(ter, root, senses):
    """
    Whether the pack glosses a ter- word as its root's participle, a voice form (terancam "threatened" of ancam "to
    threaten", tersusun "arranged" of susun "to arrange").
    """
    verbs = {m.group(1) for glosses, _ in senses.get(root, ()) for g in glosses for m in re.finditer(r"\bto ([a-z]+)", g.lower())}
    words = gloss_words(g for glosses, _ in senses.get(ter, ()) for g in glosses)
    for verb in verbs:
        stem = verb[:-1] if verb.endswith("e") else verb
        if len(stem) >= 4 and any(w.startswith(stem) and w.endswith(("ed", "en", "t")) and w != verb for w in words):
            return True
    return False


def respelt(one, other):
    """
    Whether two words are spellings of one, by their ends: alike but for their last one or two letters (romantis,
    romantik) or a last vowel (episode, episod); not a word and its -an noun (rantai, rantaian).
    """
    if min(len(one), len(other)) < 5:
        return False
    if len(one) == len(other):
        return one[:-2] == other[:-2]
    short, long = sorted((one, other), key=len)
    return len(long) == len(short) + 1 and long.startswith(short) and long[-1] in "aeiou"


def first_gloss(word, senses):
    """The pack's first gloss of [word], cut before its explanation (episode: an incident... is episode)."""
    for glosses, _ in senses.get(word, ()):
        for g in glosses:
            return re.split(r"[:;(,.]", g.lower())[0].strip()
    return ""


# Why each word was left out of the list (noise_reason), for review.
LEFT_OUT = {}


def noise_reason(word, freq, pos, usage, followers, senses, share):
    """Why no course teaches [word] (noise), or None: [share] is its share of Malaysian web text (MALAYSIAN_SHARE's)."""
    low, capital, _, before_capital, marked, alone, one, piece, upper = usage[word]
    seen = low + capital
    glosses = [g for gs, _ in senses.get(word, ()) for g in gs]
    tags = [t for _, t in senses.get(word, ())]
    title = capital and before_capital >= TITLE_NEXT * capital and len(followers.get(word, ())) >= TITLE_FOLLOWERS
    if word in NOISE_BY_HAND:
        return "by hand"
    if seen >= USAGE_LEAST and not title:
        if low < NAME_LOWER * seen and word not in CALENDAR and "intj" not in pos.get(word, set()):
            return "name"
    if seen >= USAGE_LEAST and low < PIECE_LOWER * seen and marked >= PIECE_SHARE * seen:
        return "piece of a name"
    if piece >= USAGE_LEAST and piece > alone + one:
        return "piece of hyphenated words"
    if alone >= USAGE_LEAST and upper >= ABBREVIATION * alone:
        return "abbreviation"
    counted = freq.get(word, 0)
    if counted and (english(word) >= PACK_ENGLISH * counted and low < PACK_ENGLISH_LOWER * seen
                    or not senses.get(word) and english(word) >= CORPUS_ENGLISH * counted):
        return "English"
    if glosses and all(INDONESIAN.match(g) for g in glosses) or tags and all("Indonesia" in t for t in tags) and share < 1 \
            or counted and indonesian(word) >= INDONESIAN_TIMES * max(share * counted, INDONESIAN_FLOOR):
        return "Indonesian"
    if tags and all(t & COLLOQUIAL for t in tags) and not any("dated" in t for t in tags):
        return "colloquial"
    if tags and all(t & REGIONAL for t in tags) and not any("Malaysia" in t for t in tags) and share < 1:
        return "regional"
    if "-" in word:
        return "hyphenated: the reader reads its halves"
    if glosses and all(g.startswith("The name of the Latin script letter") for g in glosses):
        return "letter"
    return None


def noise(freq, pos, words, result, overrides, malaysian, usage, followers, senses):
    """
    The overrides of the list's words that no course teaches: [] for a name or a piece of one, English, Indonesian,
    colloquial, a piece of hyphenated words or NOISE_BY_HAND, and the word it is for a spelling the pack calls another's
    (SPELLING_OF), a ter- voice form (participle) and a spelling with the gloss of a word spelled alike (respelt) that
    Malaysian text uses at least twice as much (episode of episod, romantis of romantik).
    """
    out = {}
    words = sorted(w for w in words if w not in result and w not in overrides and w not in OWN)
    listed = set(words)

    def share(word):
        return malaysian.get(word, 0) / freq[word] if freq.get(word) else 0

    by_gloss = collections.defaultdict(list)
    for word in words:
        gloss = first_gloss(word, senses)
        if gloss:
            by_gloss[gloss].append(word)

    for word in words:
        glosses = [g for gs, _ in senses.get(word, ()) for g in gs]
        targets = {(SPELLING_OF.match(g) or VARIANT_IN.match(g) or [None, None])[1] for g in glosses}
        if glosses and len(targets) == 1 and None not in targets and targets != {word} and next(iter(targets)).lower() in listed:
            out[word] = [next(iter(targets)).lower()]
            continue
        if word.startswith("ter"):
            root = next((r for r in (word[3:], "r" + word[3:]) if r in listed and "verb" in pos.get(r, set())), None)
            if root and participle(word, root, senses):
                out[word] = [root]
                continue
        others = [w for w in by_gloss.get(first_gloss(word, senses), ()) if w != word and respelt(w, word)]
        other = max(others, key=lambda w: (share(w), w), default=None)
        if other and share(word) * 2 <= share(other):
            out[word] = [other]
            continue
        reason = noise_reason(word, freq, pos, usage, followers, senses, share(word))
        if reason:
            LEFT_OUT[word] = reason
            out[word] = []
    return out


def relink(freq, pos, lemmas, is_word, overrides, excluded, dictionaries, common, found, word_pos):
    """
    Adds the Indonesian packs' Malay words to [pos] and [common], files the roots' verb forms the pack lacks in [lemmas],
    and gives the overrides that send the pack's affixed verbs and -nya adverbs to their root.
    """
    web = next((counts for name, counts, _ in found if name == "leipzig"), {})
    total = sum(web.values()) or 1
    malaysian = {}
    for w, c in web.items():
        for piece in w.lower().split("-"):
            if piece:
                malaysian[piece] = malaysian.get(piece, 0) + c / total
    own = {w for w in pos if is_word(w)}

    def free(form):
        return form not in pos and not lemmas.get(form) and form not in overrides and form not in excluded

    senses = pack_senses(os.path.join(dictionaries, "ms-en.sqlite"))
    # A chemical element's symbol is no form of its name (ac of aktinium).
    for form, of in sorted(lemmas.items()):
        if len(form) <= 2 and any(element(l, senses) for l in of):
            lemmas[form] = [l for l in of if not element(l, senses)]

    def unnamed(word):
        """A word the pack has only as a name or the like (matahari), which the Indonesian packs may have as a word."""
        return word in pos and not pos[word] & word_pos and not lemmas.get(word) and word not in overrides \
            and word not in excluded

    # The Indonesian packs' words.
    candidates = {}
    packed = set()
    for name in OTHER_PACKS:
        path = os.path.join(dictionaries, f"{name}.sqlite")
        if not os.path.exists(path):
            continue
        db = sqlite3.connect(path)
        for word, word_lc, p in db.execute("SELECT word, word_lc, pos FROM entries"):
            packed.add(word_lc)
            if p in word_pos and word == word_lc and LETTERS.fullmatch(word_lc) and len(word_lc) > 2:
                candidates.setdefault(word_lc, set()).add(p)
        db.close()
    candidates = {w: kinds for w, kinds in candidates.items() if (free(w) or unnamed(w)) and w not in NOT_WORDS and freq.get(w)
                  # A clitic form of a word is that word's (katanya, akhirnya).
                  and not any(b in own for b in bare(w))}

    # The words of Malaysian web text that no pack has (corpus_word).
    unpacked = sorted(w for w, c in freq.items() if c >= CORPUS_LEAST and free(w) and w not in packed and w not in NOT_WORDS
                      and LETTERS.fullmatch(w) and len(w) > 3 and not any(b in own for b in bare(w)))
    pairs = {(a, b) for w in unpacked for a, b in splits(w) if a in freq and b in freq}
    usage, followers, apart = read_usage(os.path.join(dictionaries, "frequency-sources", CORPUS), pairs)

    def corpus_word(word):
        """
        Whether a word of no pack reads as a Malay word: written mostly in lower case (not umno, najib), not English
        (your, single), not mostly a piece of hyphenated words (buahan, sekurang), not two words written solid (diatas,
        pilihanraya), not a misspelling of a word MISSPELT times commoner (kebanyakkan, menganggu), not an abbreviation
        (ipta, klia), with two vowels.
        """
        low, capital, _, _, _, alone, one, piece, upper = usage[word]
        if upper >= ABBREVIATION * alone or low < CORPUS_LOWER * (low + capital) or english(word) >= CORPUS_ENGLISH * freq[word]:
            return False
        if piece > alone + one or len(re.findall(r"[aeiou]", word)) < 2:
            return False
        if any(apart[a, b] > alone for a, b in splits(word) if (a, b) in pairs):
            return False
        if any(min(freq.get(a, 0), freq.get(b, 0)) >= SOLID * freq[word] for a, b in splits(word) if len(a) > 3 and len(b) > 3):
            return False
        return len(word) < 6 or not any(freq.get(f, 0) >= MISSPELT * freq[word] for f in one_away(word)) and not any(
            freq.get(f, 0) >= MISSPELT_VOWEL * freq[word] for f in vowel_away(word)) and not any(
            freq.get(f, 0) >= MISSPELT_OTHER * freq[word] for f in vowel_other(word))

    # A rare one is a word only when it is made of a word with Malay affixes (pembajaan of baja, kerancakan of rancak,
    # seutas of utas): rare words of no pack are mostly names, slang, English and misspellings (iswara, umah, sachet, releven).
    common_corpus = {w for w in unpacked if freq[w] >= CORPUS_RARE and corpus_word(w)}
    known = own | set(candidates) | common_corpus
    corpus = {w: {"noun"} for w in unpacked if w in common_corpus or freq[w] < CORPUS_RARE and corpus_word(w) and any(
        r in known and r != w for r in affixed_roots(w))}
    # A ter- word of no pack is its root's form (terpilih of pilih, terjejas of jejas, terhebat of hebat), not a word.
    ter_forms = {}
    for word in sorted(corpus):
        if word.startswith("ter"):
            roots_of = [r for r in (word[3:], "r" + word[3:]) if r in own or r in candidates or r in corpus and r != word]
            if roots_of:
                ter_forms[word] = roots_of[0]
    for word in ter_forms:
        del corpus[word]
    candidates.update(corpus)

    pool = own | set(candidates)
    made = {}
    for root in sorted(pool):
        # A pronoun, conjunction or the like makes no verbs (mengaku is no form of aku, mengedan none of dan).
        if not LETTERS.fullmatch(root) or len(root) < 3 or not (pos.get(root) or candidates.get(root, set())) & CONTENT:
            continue
        for form in paradigm(root):
            made.setdefault(form, set()).add(root)
    # A word of no pack spelled as another's verb form is that verb's (memujuk of pujuk, diiktiraf of iktiraf), and one
    # with a clitic is its word's (menggunakannya, as the forms with a clitic below).
    for word in sorted(corpus):
        if any(b in pool or b in made or lemmas.get(b) or b in ter_forms for b in bare(word)):
            del corpus[word]
            del candidates[word]
        elif made.get(word, set()) - {word}:
            corpus[word] = candidates[word] = {"verb"}
    pool = own | set(candidates)

    def family(word):
        """[word] and the forms the counts have that would be its: rampas with merampas, letup with meletup."""
        out = [word]
        for form in paradigm(word):
            # Its forms the pack has as verbs count too (membantu and dibantu, bantu's).
            if form in freq and (free(form) or form in candidates or lemmas.get(form) or "verb" in pos.get(form, set())):
                of = (made.get(form, set()) & pool) - {form}
                if of and max(sorted(of), key=lambda r: freq.get(r, 0)) == word:
                    out.append(form)
        return out

    # A word of theirs is Malay when it and its forms are common enough, and common in Malaysian text.
    added = {}
    for w, kinds in candidates.items():
        forms = family(w)
        count = sum(freq.get(f, 0) for f in forms)
        if count >= (CORPUS_LEAST if w in corpus else LEAST) and sum(malaysian.get(f, 0) for f in forms) >= (
                CORPUS_SHARE if w in corpus else MALAYSIAN_SHARE) * count:
            added[w] = kinds
    roots = own | set(added)

    # And a word's other spelling makes its forms (memahami of paham, faham's).
    for spelling, of in sorted(lemmas.items()):
        if len(of) == 1 and of[0] in own and pos[of[0]] & CONTENT and spelling not in own and LETTERS.fullmatch(spelling) \
                and len(spelling) > 2:
            for form in paradigm(spelling):
                made.setdefault(form, set()).add(of[0])

    def is_root(word):
        """
        A word whose own verb forms text writes (memenangi, mendidik, dimengerti) is a root, not another's form; forms its
        roots make too (dijelaskan of jelas, not only of jelaskan) do not count.
        """
        of = made.get(word, set())
        return sum(freq.get(f, 0) for f in paradigm(word) if not made.get(f, set()) & of) >= ROOT_SHARE * freq.get(word, 0)

    def measured(word):
        return word.startswith("se") and word[2:] in MEASURES and word[2:] in roots

    for word, kinds in added.items():
        if measured(word) or word in ROOTS or word not in OWN and word in made and "verb" in kinds and (
                word in corpus and (made[word] & roots) - {word} or word not in corpus and not is_root(word)):
            continue
        pos[word].update(kinds)
        common[word] = word
    roots = {w for w in roots if is_word(w)}
    # A word of the pack is no form of an added word (pen, not penting's).
    for word in own:
        if lemmas.get(word) and set(lemmas[word]) & set(added):
            lemmas[word] = [l for l in lemmas[word] if l not in added]

    def root_of(form):
        """
        The commonest root that makes [form], a verb before others VERB_WEIGHT times commoner (mengawal of kawal, not awal;
        berikan of beri, not ikan; but memalukan of malu, not palu).
        """
        of = (made.get(form, set()) & roots) - {form}
        weight = lambda r: freq.get(r, 0) * (VERB_WEIGHT if "verb" in pos.get(r, set()) else 1)  # noqa: E731
        return [max(sorted(of), key=weight)] if of else []

    def verbal(form, root):
        """
        Whether a pack word spelled as [root]'s form is a verb, as the pack has it or, where it calls it a noun, adjective or
        adverb, as its root is (berenang, berjaya, dilarang; but beras "rice" is no form of ras, nor bahaya's berbahaya).
        """
        kinds = pos[form] & word_pos
        return "verb" in kinds and kinds <= VERBAL or kinds <= VERBAL | {"adv"} and "verb" in pos.get(root, set()) and (
            form.startswith(("me", "di", "be")) and not form.startswith("per"))

    result = {}
    for form in made:
        if form not in freq or form in OWN:
            continue
        of = ROOTS.get(form) or root_of(form)
        if not of:
            continue
        if free(form):
            lemmas[form] = of
        elif form in own and form not in overrides and (form in ROOTS or verbal(form, of[0]) and not is_root(form)):
            result[form] = of
    for form, of in ROOTS.items():
        if form in freq and form not in made:
            if free(form):
                lemmas[form] = of
            elif form in own:
                result[form] = of
    for word in sorted("se" + m for m in MEASURES):
        if measured(word) and word in freq and free(word):
            lemmas[word] = [word[2:]]
    for word in OWN:
        if word in freq:
            result[word] = [word]
    for word, root in sorted(ter_forms.items()):
        if root in roots and free(word):
            lemmas[word] = [root]
    left_out = noise(freq, pos, roots | own, result, overrides, malaysian, usage, followers, senses)
    result.update(left_out)
    # And the forms of a word left out go with it (izzati of izzat), but to their other words.
    gone = {w for w, of in left_out.items() if not of}
    for form, of in sorted(lemmas.items()):
        if set(of) & gone:
            lemmas[form] = [l for l in of if l not in gone]
            if not lemmas[form] and form not in pos and form not in result and form not in overrides:
                result[form] = []

    def head(word):
        """The word [word] is counted for: itself, or the root it was sent to."""
        if word in overrides:
            return [w for w in overrides[word] if w == word or is_word(w)]
        if word in result:
            return result[word]
        if word in roots:
            return [word]
        return lemmas.get(word) if word in made or measured(word) else []

    # A form with a clitic is its word's (menggunakannya of guna, pentingnya, berani of berani).
    for form in list(freq):
        if not free(form):
            continue
        for b in bare(form):
            of = head(b)
            if of:
                lemmas[form] = of
                break
    # A word left out takes its forms with a clitic along (sepedanya, sepedaku).
    for form in list(freq):
        if free(form) and form not in result and any(b in gone for b in bare(form)):
            result[form] = []
    # And an adverb in -nya is its word's (biasanya, akhirnya).
    for word in sorted(own):
        if word.endswith("nya") and word[:-3] in roots and pos[word] & word_pos <= {"adv", "adj"} and word not in overrides \
                and word not in OWN:
            result[word] = head(word[:-3]) or [word[:-3]]
    return result
