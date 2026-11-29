"""
The Marathi frequency list (build_frequency_list.py --language mr).

Marathi writes a noun's case endings and postpositions on its oblique stem (घर: घरात, घराला, घराचा, घरासाठी; शाळा: शाळेत;
पाणी: पाण्यात) and the clitics -च "just" and -ही "also" after them (घरीच, मीही). The pack's tables give most nouns' cases
and some verbs' tenses (केला, करतो, करावे), but not the postpositions, the pronouns' forms, the adjectives', nor most verbs'
future and habitual tenses. So each word of the pack is declined and conjugated here by its ending and its table, and a
corpus form is counted for the words it is a form of: by hand (MARATHI_FORMS: the pronouns, irregular verbs), by the pack's
tables, or by these rules. A form that is a word of the pack itself keeps its count (कारण "reason", not कर's), unless the
word it is also a form of is more common than the form (केले goes to करणे). A form of several words is shared between them
by how common each is by its forms of no other word.

The pack lacks thousands of everyday words (लक्ष, विभाग, पीक, पिढी, कारवाई, बांधकाम): they are found in the corpus itself
(induce), from the forms no word of the pack explains, as the Bengali and Punjabi lists find them. A form spelled with the
other i or u than an explained one (करुन, सुरु) is a slip of it. Names are left out: those the sentences show before the
honorific यांनी or a word of place (corpus_names), and by hand (INDUCED_NOT_WORDS), with pieces of words cut at a number and
abbreviations (FRAGMENTS). A found word that is a commoner word's form, spelling or case written as one goes to that word
(fold_into_higher: पुराचे, नेतृत्वाखालील, त्याठिकाणी), and abbreviations, Hindi, English in Devanagari and the names the
sentences show after titles and names are left out, with the names' forms (drop_noise: जीएसटी, में, ओपन, साताऱ्यात), and so
are English loans Marathi has a word as common for or uses among English words (स्पीड, आयडिया, गॅलरी: ENGLISH_EQUIVALENT).

The news corpus of 2016 was converted from an old font: it writes the eyelash ra as ऱ with no virama (दुसऱया) and the
conjunct -्य as य़ (मोठय़ा); such spellings are read as the ones texts and the reader have (marathi_fold).
"""
import heapq
import io
import itertools
import json
import math
import os
import re
import sqlite3
import tarfile
import unicodedata
from collections import Counter, defaultdict

# As the reader's Marathi wordCharacters: letters and vowel signs, no digits or danda.
LETTERS = re.compile("[\u0900-\u0963\u0971-\u097f\u200c\u200d]+")
CONSONANTS = "\u0915-\u0939\u0958-\u095f\u0979-\u097f"
VOWEL_SIGNS = set("ािीुूृॅेैॉोौंँः")
WORD_KINDS = {"noun", "adj", "verb", "adv", "pron", "num", "conj", "det", "intj", "particle", "postp", "prep"}
FORMS_LISTED = 400
# Each source's weight: the news (three Leipzig corpora, 1.4 million sentences) and the Wikipedia's sentences, which bring
# in the words of nature, places and things the news lacks.
SOURCE_WEIGHTS = {"leipzig": 0.8, "wikipedia_sentences": 0.2}


def marathi_fold(form):
    """A Marathi spelling as the reader and pack have it (NFC, eyelash ra as ऱ्), the old-font news spellings mended."""
    form = re.sub("(?<!\u094d)\u0930\u094d\u200d", "\u0931\u094d", unicodedata.normalize("NFC", form))
    form = form.replace("\u094d\u200d", "\u094d").replace("\u094d\u0931\u094d", "\u094d\u0930\u094d")
    # ऱ with no virama before a consonant (दुसऱया), and य़ after a consonant (मोठय़ा), are the old font's ऱ्य and ्य.
    form = re.sub(f"\u0931(?=[{CONSONANTS}])", "\u0931\u094d", form)
    form = re.sub(f"(?<=[{CONSONANTS}])\u092f\u093c", "\u094d\u092f", form).replace("\u094d\u092f\u093c", "\u094d\u092f")
    # A nukta after a vowel sign or at the start is a slip (आहे़), and so are आ typed as अ and the sign ा (अाहे), and ऑ, ॲ as
    # आ, अ and the sign ॅ (आॅनलाइन).
    form = re.sub(f"(?<![{CONSONANTS}])\u093c", "", form)
    form = form.replace("अा", "आ").replace("आॅ", "ऑ").replace("अॅ", "ॲ").replace("ाॅ", "ॉ")
    # The old font's झ्य as ङय (माङया), क्य as क्मय (शक्मयता), ल्ह्य as ह्य (जिह्यात), ृ as फ (मफत्यू), and its reph
    # after the cluster it goes before (पाश्र्वभूमी, रिझव्र्ह, विद्याथ्र्यांना): OLD_FONT.
    for old, new in OLD_FONT:
        form = form.replace(old, new)
    return form


OLD_FONT = [("ङय", "झ्य"), ("क्मय", "क्य"), ("जिह्य", "जिल्ह्य"), ("मफत्यू", "मृत्यू"), ("गफह", "गृह"), ("पाश्र्व", "पार्श्व"),
            ("व्र्ह", "र्व्ह"), ("श्र्व", "श्व"), ("थ्र्य", "र्थ्य")]
# A joiner left after folding (two after the व् of रिझर्व्ह, as one site types it) is a typing slip.
JOINER = re.compile("[\u200c\u200d]")

# The case endings a noun's oblique stem takes (घरा-ला, घरा-ने, घरा-त, घरा-चा), and the postpositions written on it
# (घरा-साठी, शाळे-मध्ये, पाण्या-वर).
CASES = ["ला", "ना", "ने", "नं", "नी", "शी", "त", "ं", "चा", "ची", "चे", "च्या", "चं", "स", "तून", "तील", "ंत"]
POSTPOSITIONS = ["साठी", "मध्ये", "मधून", "मधील", "मधे", "वर", "वरून", "वरील", "वरती", "कडे", "कडून", "कडील", "पासून", "पर्यंत",
                 "बरोबर", "सोबत", "सह", "शिवाय", "विना", "जवळ", "समोर", "मागे", "पुढे", "खाली", "नंतर", "पूर्वी", "आधी", "पेक्षा",
                 "प्रमाणे", "सारखा", "सारखी", "सारखे", "सारख्या", "सारखं", "मुळे", "विषयी", "बद्दल", "करिता", "ऐवजी", "द्वारे",
                 "पाशी", "भोवती", "विरुद्ध", "विरोधात", "पलीकडे", "बाबत", "संदर्भात", "पैकी", "तर्फे", "अंतर्गत", "दरम्यान",
                 "निमित्त", "निमित्ताने", "आत", "बाहेर", "मार्फत", "पोटी", "लाही", "लाच", "चाच", "चीच", "चेच", "च्याच", "हून",
                 "नुसार", "संबंधी"]
# The genitives of the locative and of postpositions (गावातला, गल्लीतल्या, धाब्यावरच्या, घरामधला, आईबद्दलचे), on the oblique.
POSTPOSITIONS += [p + t for p in ("त", "वर", "मध", "बद्दल", "साठी", "पर्यंत", "पासून", "कड", "जवळ", "समोर", "नंतर", "पूर्वी", "बाबत",
                                  "संबंधी")
                  for t in (("ला", "ली", "ले", "ल्या", "लं") if p in ("त", "मध") else ("चा", "ची", "चे", "च्या", "चं"))]
OBLIQUE_TAILS = CASES + POSTPOSITIONS
CLITICS = ["च", "ही", "सुद्धा"]
# Many nouns take the cases on their direct form too (सरकारने, रेल्वेत, सकाळचा, बाहेरच्या, प्रकारचे), and adverbs of time
# take the genitive and पर्यंत, पासून (सध्याचा, आतापर्यंत). Not -ं, -ंत, -स, -ना, -नी, -शी there: so many other words end
# in them (सावंत, मानस, परवाना, जोशी); after a consonant not the locative -त, -तून, -तील either (रावत, कामत), which goes on
# the oblique (हॉटेलात).
DIRECT_TAILS = [t for t in OBLIQUE_TAILS if t not in ("ं", "ंत", "स", "ना", "नी", "शी")]
CONSONANT_DIRECT_TAILS = [t for t in DIRECT_TAILS if t not in ("त", "तून", "तील", "तला", "तली", "तले", "तल्या", "तलं")]
ADVERB_TAILS = ["चा", "ची", "चे", "च्या", "चं", "पर्यंत", "पासून"]
# The tails that also end a verb's past or present (बसला, नसतील): not on a word that is a verb's stem too (बस, नस).
VERB_LIKE_TAILS = ("ला", "लाच", "लाही", "त", "तील")

# A verb's present stem's endings (करतो, करते, करतात, करत, करताना), its future's (करेन, करशील, करेल, करू, कराल, करतील), and
# the endings of the stem before -ाय (करायचा, करायला) and the infinitive's oblique (करण्यासाठी).
PRESENT_TAILS = ["त", "तो", "ते", "ता", "तात", "तोस", "तेस", "तं", "तोय", "तेय", "ताय", "तायत", "ताहेत", "ताना", "तील", "तेत",
                 "तच", "तोच", "तेच", "ताच", "त्या", "ती"]
FUTURE_TAILS = ["ेन", "ीन", "शील", "ेल", "ू", "ाल", "तील", "ेल", "ूया", "ूयात", "ा", "ावा", "ावी", "ावे", "ाव्या", "ाव्यात", "ावं", "ावेत",
                "ावीत", "ावेसे", "ावेसा", "ावेसं", "ावेसेच", "ायचा", "ायची", "ायचे", "ायच्या", "ायचं", "ायचो", "ायचास", "ायला",
                "ायलाच", "ायलाही", "ावयाचे", "ावयाचा", "ावयाची", "ावयाच्या", "ून", "ूनही", "ूनच", "ूनसुद्धा", "ू नका", "ेपर्यंत",
                "ेना"]
VOWEL_FUTURE_TAILS = ["ईन", "शील", "ईल", "ऊ", "ल", "तील", "ऊया", "वा", "वी", "वे", "व्या", "वं", "वेत", "वीत", "यचा", "यची", "यचे",
                      "यच्या", "यचं", "यचो", "यला", "यलाच", "यलाही", "ऊन", "ऊनही", "ऊनच", "ईपर्यंत", "ईना"]
INFINITIVE_TAILS = ["णे", "णं", "णार", "णारा", "णारी", "णारे", "णाऱ्या", "णाऱ्यां", "णाऱ्यांना", "णाऱ्यांनी", "णाऱ्यांचा", "णाऱ्यांची",
                    "णाऱ्यांचे", "णाऱ्यांच्या", "णाऱ्याला", "णाऱ्याचा", "णाऱ्याची", "णाऱ्याचे", "णाऱ्याच्या", "णारं", "णारच", "णारही",
                    "णेच", "णेही", "णंच"]
INFINITIVE_OBLIQUE_TAILS = ["ला", "त", "ची", "चा", "चे", "च्या", "चं", "स", "ने", "साठी", "पूर्वी", "आधी", "बद्दल", "मुळे", "पेक्षा",
                            "ऐवजी", "विषयी", "करिता", "पासून", "वर", "सारखे", "सारखी", "सारखा", "सारखं", "ऐवढे", "इतके", "ची", "तच", "तही",
                            "लाच", "साठीच", "पुरते"]
# A past's endings by gender, number and person (केला, केली, केले, केल्या, केलं, केलो, केलास, केलात, केलेत, केलीस), with
# the spoken -य of आहे (झालाय, झालंय), and its participle's (केलेला, केलेल्या) and oblique's (केल्याने, केल्यावर, केल्यास).
PAST_TAILS = ["ा", "ी", "े", "्या", "ं", "ो", "ास", "ात", "ेत", "ीत", "ीस", "्यात", "ेला", "ेली", "ेले", "ेल्या", "ेलं", "ेलो",
              "ेल्यां", "ेल्यांना", "ेल्यांनी", "ेल्यांचा", "ेल्यांची", "ेल्यांचे", "ेल्यांच्या", "ेल्याला", "ेल्याचा", "ेल्याची",
              "ेल्याचे", "ेल्याच्या", "्याने", "्यानं", "्यावर", "्यास", "्यानंतर", "्यामुळे", "्याशिवाय", "्याबद्दल", "्याप्रमाणे",
              "्याचा", "्याची", "्याचे", "्याच्या", "्याचं", "्यावरही", "्यासारखे", "्यासारखा", "्यासारखी", "्यापासून", "ाच", "ीच",
              "ेच", "्याच", "ाही", "ीही", "ेही", "्याही", "्यानेच", "्यावरच", "ेलेच", "ेलेही", "ेलेल्याच", "ाय", "ीय", "ंय", "ेय"]

# Forms the rules make wrongly or not at all, by hand: form -> word. The pronouns' forms are their obliques with the cases
# and postpositions (OBLIQUE_TAILS) and clitics; MARATHI_PRONOUNS gives each pronoun's own ones and its oblique stems.
MARATHI_PRONOUNS = {
    "मी": ("मला मलाच मलाही माझा माझी माझे माझ्या माझं माझेच माझाच माझीच माझ्याच मीच मीही मीसुद्धा मज मजला", ["माझ्या"]),
    "तू": ("तुला तुलाच तुलाही तुझा तुझी तुझे तुझ्या तुझं तुझेच तुझाच तुझीच तूच तूही तुज", ["तुझ्या"]),
    "आम्ही": ("आम्हा आम्हाला आम्हांला आम्हीच आम्हीही आमचा आमची आमचे आमच्या आमचं आमचेच आम्हां आम्हास", ["आमच्या", "आम्हां"]),
    "तुम्ही": ("तुम्हाला तुम्हांला तुम्हीच तुम्हीही तुमचा तुमची तुमचे तुमच्या तुमचं तुमचेच तुम्हां तुम्हास", ["तुमच्या", "तुम्हां"]),
    "आपण": ("आपणा आपल्याला आपला आपली आपले आपल्या आपलं आपलेच आपलाच आपलीच आपणच आपणही आपणास आपणांस", ["आपल्या"]),
    "तो": ("त्या त्याला त्याने त्यानं त्याचा त्याची त्याचे त्याच्या त्याचं त्याच त्यास तोच तोही त्याचाच त्याचीच त्याचेच", ["त्या", "त्याच्या"]),
    "ती": ("तिला तिने तिनं तिचा तिची तिचे तिच्या तिचं तीच तीही तिलाच तिचाच तिचीच तिचेच", ["तिच्या"]),
    "ते": ("त्यांना त्यांनी त्यांचा त्यांची त्यांचे त्यांच्या त्यांचं तेच तेही त्यांनाच त्यांचाच त्यांचीच त्यांचेच त्यांच्याच त्यांस",
           ["त्यां", "त्यांच्या"]),
    "हा": ("या ह्या याला याने यानं याचा याची याचे याच्या याचं हाच हाही ह्याला ह्याने ह्याचा ह्याची ह्याचे ह्याच्या ह्याचं यास", ["या", "ह्या", "याच्या"]),
    "ही": ("हिला हिने हिचा हिची हिचे हिच्या हिचं हीच", ["हिच्या"]),
    "हे": ("यांना यांनी यांचा यांची यांचे यांच्या यांचं हेच हेही ह्यांना ह्यांनी ह्यांचा ह्यांची ह्यांचे ह्यांच्या", ["यां", "ह्यां", "यांच्या"]),
    "कोण": ("कोणा कुणा कोणाला कोणी कोणाचा कोणाची कोणाचे कोणाच्या कोणाचं कोणाशी कोणीही कोणाही कोणालाही कुणाला कुणाचा कुणाची कुणाचे कुणाच्या "
            "कोणच कोणता कोणती कोणते कोणत्या कोणतं कोणतीही कोणताही कोणतेही कोणत्याही", ["कोणा", "कुणा", "कोणत्या", "कोणाच्या"]),
    "काय": ("कशाला कशाचा कशाची कशाचे कशाच्या कशात कशानं कशाने कशामुळे कशासाठी कशावर कशाबद्दल कायच कायही", ["कशा"]),
    "जो": ("ज्या ज्याला ज्याने ज्याचा ज्याची ज्याचे ज्याच्या ज्याचं जी जे ज्यांना ज्यांनी ज्यांचा ज्यांची ज्यांचे ज्यांच्या जोच", ["ज्या", "ज्यां", "ज्याच्या", "ज्यांच्या"]),
    "स्वतः": ("स्वतःला स्वतःचा स्वतःची स्वतःचे स्वतःच्या स्वतःचं स्वतःच स्वतःशी स्वतःहून स्वत", ["स्वतःच्या"]),
    "कोणी": ("कोणीतरी कुणीतरी कोणालातरी कुणालातरी", []),
    "एकमेक": ("एकमेकांना एकमेकांनी एकमेकांचा एकमेकांची एकमेकांचे एकमेकांच्या एकमेकांचं एकमेकांनाच एकमेकांचेच", ["एकमेकां"]),
}
MARATHI_FORMS = {
    # असणे's present and past (आहे, होता), and its negative नसणे's (नाही is the particle "no, not").
    "आहे": "असणे", "आहेत": "असणे", "आहेस": "असणे", "आहोत": "असणे", "आहात": "असणे", "आहेच": "असणे", "आहेतच": "असणे",
    "आहेही": "असणे", "आहेना": "असणे", "आहेय": "असणे",
    "होता": "असणे", "होती": "असणे", "होते": "असणे", "होतो": "असणे", "होतास": "असणे", "होतात": "असणे", "होत्या": "असणे",
    "होतीस": "असणे", "होतं": "असणे", "होतेच": "असणे", "होताच": "असणे", "होतीच": "असणे",
    "नव्हता": "नसणे", "नव्हती": "नसणे", "नव्हते": "नसणे", "नव्हतो": "नसणे", "नव्हत्या": "नसणे", "नव्हतं": "नसणे", "नव्हतास": "नसणे",
    "नाहीत": "नाही", "नाहीस": "नाही", "नाहीये": "नाही", "नाहीयेत": "नाही", "नाहीच": "नाही", "नाहीतच": "नाही", "नाहीय": "नाही",
    # होणे's past (झाला) and its forms on व्हा- (व्हावे, व्हायला).
    "झाला": "होणे", "झाली": "होणे", "झाले": "होणे", "झाल्या": "होणे", "झालं": "होणे", "झालो": "होणे", "झालास": "होणे",
    "झालात": "होणे", "झालेत": "होणे", "झालीत": "होणे", "झालीस": "होणे", "झाल्यात": "होणे", "होईल": "होणे", "होईन": "होणे",
    "होशील": "होणे", "होऊ": "होणे", "व्हाल": "होणे", "होतील": "होणे", "व्हा": "होणे", "होवो": "होणे",
    # जाणे's past (गेला), येणे's (आला) and its forms on या- (यायला, यावे), देणे's (दिला) and घेणे's (घेतला).
    "गेला": "जाणे", "गेली": "जाणे", "गेले": "जाणे", "गेल्या": "जाणे", "गेलं": "जाणे", "गेलो": "जाणे", "गेलास": "जाणे", "गेलात": "जाणे",
    "गेलेत": "जाणे", "गेलीत": "जाणे",
    "आला": "येणे", "आली": "येणे", "आले": "येणे", "आल्या": "येणे", "आलं": "येणे", "आलो": "येणे", "आलास": "येणे", "आलात": "येणे",
    "आलेत": "येणे", "आलीत": "येणे", "ये": "येणे", "येईल": "येणे", "येईन": "येणे", "येशील": "येणे", "येऊ": "येणे",
    "याल": "येणे", "येतील": "येणे",
    "दिला": "देणे", "दिली": "देणे", "दिले": "देणे", "दिल्या": "देणे", "दिलं": "देणे", "दिलो": "देणे", "दिलास": "देणे",
    "दिलात": "देणे", "दिलेत": "देणे", "दिलीत": "देणे", "द्या": "देणे", "दे": "देणे", "देईल": "देणे", "देईन": "देणे",
    "द्याल": "देणे", "देतील": "देणे", "द्यावे": "देणे", "द्यावा": "देणे", "द्यावी": "देणे", "द्यायला": "देणे", "द्यायचे": "देणे",
    "द्यायचा": "देणे", "द्यायची": "देणे",
    "न्यायला": "नेणे", "न्यायचा": "नेणे", "न्यायची": "नेणे", "न्यायचे": "नेणे", "न्यायच्या": "नेणे", "न्यायचं": "नेणे",
    "न्यावे": "नेणे", "न्यावा": "नेणे", "न्यावी": "नेणे", "असेपर्यंत": "असणे", "असेपर्यंतच": "असणे",
    "घ्या": "घेणे", "घे": "घेणे", "घेईल": "घेणे", "घेईन": "घेणे", "घ्याल": "घेणे", "घेतील": "घेणे", "घ्यावे": "घेणे",
    "घ्यावा": "घेणे", "घ्यावी": "घेणे", "घ्यायला": "घेणे", "घ्यायचे": "घेणे", "घ्यायचा": "घेणे", "घ्यायची": "घेणे",
    # करणे's past on के- (केला: the table's), खाणे's (खाल्ला), पिणे's (प्यायला), पाहणे's (पाहिला), सांगणे's (सांगितला).
    "कर": "करणे", "करा": "करणे", "करीत": "करणे", "करीन": "करणे", "करील": "करणे", "गाई": "गाय",
    "प्या": "पिणे", "पी": "पिणे", "प्यायला": "पिणे", "प्यायले": "पिणे", "प्यायली": "पिणे", "प्यायचा": "पिणे", "प्यायचे": "पिणे",
    "प्यावे": "पिणे", "पितो": "पिणे", "पिते": "पिणे", "पितात": "पिणे", "पित": "पिणे",
    # शकणे "can" and पाहिजे "must" (a word of its own).
    "शकतो": "शकणे", "शकते": "शकणे", "शकतात": "शकणे", "शकत": "शकणे", "शकेल": "शकणे", "शकतील": "शकणे", "शकाल": "शकणे",
    "शकलो": "शकणे", "शकला": "शकणे", "शकली": "शकणे", "शकले": "शकणे", "शकल्या": "शकणे", "शकतोस": "शकणे", "शकतेस": "शकणे",
    "शकू": "शकणे", "शकेन": "शकणे", "शकशील": "शकणे", "शकतं": "शकणे",
    "पाहिजेत": "पाहिजे", "पाहिजेच": "पाहिजे", "हवी": "हवा", "हवे": "हवा", "हव्या": "हवा", "हवं": "हवा", "हवेत": "हवा",
    "हवीत": "हवा", "हवाच": "हवा", "हवेच": "हवा", "नकोत": "नको", "नकोच": "नको", "नकोस": "नको", "नका": "नको", "नये": "नको",
    "नयेत": "नको",
    "नेते": "नेता", "जागी": "जागा", "जागीच": "जागा",
    # Time and place words with their cases.
    "आजचा": "आज", "आजची": "आज", "आजचे": "आज", "आजच्या": "आज", "आजचं": "आज", "आजच": "आज", "आजही": "आज",
    "उद्याचा": "उद्या", "उद्याची": "उद्या", "उद्याचे": "उद्या", "उद्याच्या": "उद्या", "कालचा": "काल", "कालची": "काल",
    "कालचे": "काल", "कालच्या": "काल", "आताचा": "आता", "आताची": "आता", "आताचे": "आता", "आताच्या": "आता", "आताच": "आता",
    "आत्ता": "आता", "आत्ताच": "आता", "इथला": "इथे", "इथली": "इथे", "इथले": "इथे", "इथल्या": "इथे", "तिथला": "तिथे",
    "तिथली": "तिथे", "तिथले": "तिथे", "तिथल्या": "तिथे", "इथेच": "इथे", "तिथेच": "तिथे", "कुठला": "कुठे", "कुठली": "कुठे",
    "कुठले": "कुठे", "कुठल्या": "कुठे", "कुठेही": "कुठे", "कुठेतरी": "कुठे", "कधीही": "कधी", "कधीच": "कधी", "कधीतरी": "कधी",
    "इथून": "इथे", "येथून": "इथे", "तिथून": "तिथे", "तेथून": "तिथे", "कुठून": "कुठे", "कोठून": "कुठे", "दिवशी": "दिवस",
    "दिवशीच": "दिवस", "दिवशीही": "दिवस", "वेळाने": "वेळ", "वेळानं": "वेळ",
    "पहिल्यांदा": "पहिले", "पहिल्यांदाच": "पहिले",
    # The genitives of adverbs of place (पुढचा "next", मागचा, खालचा, वरचा, आतला).
    **{stem + t: word for stem, word, tails in (("पुढ", "पुढे", "च"), ("माग", "मागे", "च"), ("खाल", "खाली", "च"), ("वर", "वर", "च"),
                                                ("आत", "आत", "ल"), ("पुढ", "पुढे", "ल"), ("पलीकड", "पलीकडे", "च"),
                                                ("अलीकड", "अलीकडे", "च"))
       for t in (tails + e + c for e in ("ा", "ी", "े", "्या", "ं") for c in ("", "च", "ही"))},
    # स्त्री's plural स्त्रिया, on स्त्रियां- in the cases (स्त्रियांना).
    **{f: "स्त्री" for f in ["स्त्रिया"] + [c + t for c in ("स्त्रियां",) for t in CASES + POSTPOSITIONS]},
    # Spellings of conjunctives with व for ऊ, or ऊ for वू (घेवून for घेऊन, ठेऊन for ठेवून).
    "घेवून": "घेणे", "देवून": "देणे", "येवून": "येणे", "होवून": "होणे", "ठेऊन": "ठेवणे", "ठेऊ": "ठेवणे", "जावून": "जाणे",
    "होवू": "होणे", "पहा": "पाहणे", "रहा": "राहणे", "मधे": "मध्ये", "जाई": "जाणे", "अशे": "असे", "पहावयास": "पाहणे",
    # राहणे's and पाहणे's present on राहा-, रहा- (राहात, रहातो), and कडे's ablative कडून.
    **{stem + t: verb for stem, verb in (("राहा", "राहणे"), ("रहा", "राहणे"), ("पाहा", "पाहणे")) for t in ("त", "तो", "ते", "तात", "ताना")},
    **{"कड" + t: "कडे" for t in ("ून", "ुन", "ूनही", "ूनच", "ूनसुद्धा")},
    # घर's genitive on its direct form (घरचा "of the house, home-made"; घरच्यांना "to the family").
    **{"घर" + t + c: "घर" for t in ("चा", "ची", "चे", "च्या", "चं", "च्यां", "च्यांना", "च्यांनी", "च्यांचा", "च्यांची", "च्यांचे",
                                    "च्यांच्या") for c in ("", "ही")}, "दुसरीकडे": "दुसरे", "दुसरीकडून": "दुसरे", "दुसरीकडेच": "दुसरे",
    "काहीतरी": "काही", "संध्याकाळी": "संध्याकाळ", "संध्याकाळीच": "संध्याकाळ", "दुपारी": "दुपार", "दुपारीच": "दुपार",
    # असे "so", तसे, कसे, जसे agree as adjectives, with स as श before -ी and -्या (अशी, अशा).
    **{c + t: c + "से" for c in ("अ", "त", "क", "ज") for t in ("सा", "शी", "शा", "सं", "सेच", "साच", "शीच", "शाच", "शाप्रकारे", "सेही")},
}
# Words of their own that are spelled as another's form, which keep their count however common that word is: कारण
# "reason" (not कर's), नेता "leader" (not नेणे's), चालू "running".
KEEP = {"कारण", "मात्र", "सारखा", "आज", "काल", "म्हणजे", "म्हणून", "बाजार", "दरम्यान", "पण", "तर", "जर", "वर", "कमी", "आता", "भर",
        "नेता", "स्वीकार", "जपून", "देखावा", "कसला", "चालू", "म्हणे", "खाते", "देवी"}
# Spellings the pack has the other way, or lacks: each is declined as the word it is a spelling of.
SPELLINGS = {
    "येथे": "इथे", "तेथे": "तिथे", "जेथे": "जिथे", "कोठे": "कुठे", "पोलिस": "पोलीस", "आणी": "आणि", "सुध्दा": "सुद्धा",
    "पाहीजे": "पाहिजे", "बध्दल": "बद्दल", "महत्व": "महत्त्व", "कसा": "कसे", "संभाळणे": "सांभाळणे",
}
# Everyday words the pack lacks, with their kind as the rules decline them.
MARATHI_WORDS = {
    "येथील": "adj", "तेथील": "adj", "त्यामुळे": "conj", "यामुळे": "conj", "यावेळी": "adv", "त्यावेळी": "adv", "त्यानंतर": "adv",
    "यानंतर": "adv", "तसेच": "conj", "मात्र": "conj", "सर्व": "det", "प्रत्येक": "det", "इतर": "adj", "अनेक": "adj",
    "म्हणणे": "verb", "सांगणे": "verb", "पाहणे": "verb", "बघणे": "verb", "मिळणे": "verb", "घेणे": "verb", "खाणे": "verb",
    "ठेवणे": "verb", "विचारणे": "verb", "शिकणे": "verb", "आवडणे": "verb", "वाटणे": "verb", "पिणे": "verb", "झोपणे": "verb",
    "उठणे": "verb", "धावणे": "verb", "थांबणे": "verb", "विसरणे": "verb", "पोहोचणे": "verb",
    "जिथे": "adv", "इथे": "adv", "पाहिजे": "verb", "सुरू": "adv", "जसे": "adv", "एवढा": "adj", "इतका": "adj", "तितका": "adj",
    "नेता": "noun", "अधिकारी": "noun", "प्रमाणे": "postp", "आरोपी": "noun", "व्यक्ती": "noun", "पूर्वी": "adv", "जरी": "conj",
    "प्रवासी": "noun", "संस्कृती": "noun", "सारे": "adj", "कसला": "adj", "पुरावा": "noun", "पान": "noun",
    "किती": "adv", "बाबा": "noun", "संध्याकाळ": "noun", "दुपार": "noun", "डॉक्टर": "noun", "थंडी": "noun", "उशीर": "noun",
    "पटकन": "adv", "शिजवणे": "verb", "टेबल": "noun", "कृपया": "adv", "तिकीट": "noun", "हॉटेल": "noun", "नाटक": "noun",
    "फोन": "noun", "संगणक": "noun", "वरण": "noun", "मोदक": "noun", "पूजा": "noun", "सूर्य": "noun", "चंद्र": "noun",
    "हस्तकला": "noun", "आसन": "noun", "न": "particle", "सांभाळणे": "verb",
    "खोका": "noun", "मजुरी": "noun", "अलीकडे": "adv", "लढत": "noun", "शेती": "noun",
}
# The masculine and neuter nouns with a locative in -ी (घरी "at home", गावी, वर्षी "in the year").
LOCATIVE_I = {"घर", "गाव", "वर्ष", "साल", "ठिकाण", "प्रकरण", "मार्ग", "स्थान", "हात", "शेत", "देव", "जाग", "दार", "पाठ", "मन", "काम",
              "सोमवार", "मंगळवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"}
# Pack words of rare senses whose spelling is a commoner word's form: वेळा "large cardamoms" (वेळ's plural), ज्या "bowstring"
# (जो's oblique), शीस "fruit bud" (its oblique शिसा- is शिसे "lead"'s).
DROPPED = {"वेळा", "ज्या", "शीस"}
# Pasts of verbs the rules make wrongly: the past stem (for PAST_TAILS) by verb.
# The stem the future's and desiderative's endings in -व-, -य- go on of verbs whose stem changes (यावे, घ्यायला, न्यायचे).
VOWEL_STEMS = {"येणे": "या", "घेणे": "घ्या", "देणे": "द्या", "नेणे": "न्या", "पिणे": "प्या", "होणे": "व्हा"}
DESIDERATIVE_TAILS = ["वे", "वी", "वा", "वेत", "वीत", "वं", "व्या", "व्यात", "यला", "यलाच", "यलाही", "यचा", "यची", "यचे", "यच्या", "यचं",
                      "यचो", "वयाचा", "वयाची", "वयाचे", "वयाच्या", "वेसे", "वेसा", "वेसं"]
PAST_STEMS = {"करणे": ["केल"], "जाणे": ["गेल"], "येणे": ["आल"], "देणे": ["दिल"], "घेणे": ["घेतल"], "होणे": ["झाल"], "असणे": ["असल"],
              "खाणे": ["खाल्ल"], "पिणे": ["प्यायल", "पील"], "पाहणे": ["पाहिल"], "सांगणे": ["सांगितल"], "बघणे": ["बघितल"],
              "लिहिणे": ["लिहिल"], "राहणे": ["राहिल"], "म्हणणे": ["म्हटल", "म्हणाल"], "मारणे": ["मारल"], "धुणे": ["धुतल"],
              "नसणे": ["नसल"], "शिकणे": ["शिकल"], "बसणे": ["बसल"], "वाहणे": ["वाहिल"], "सोडणे": ["सोडल"], "शोधणे": ["शोधल"],
              "हसणे": ["हसल"], "रडणे": ["रडल"], "ऐकणे": ["ऐकल"], "सापडणे": ["सापडल"], "भेटणे": ["भेटल"], "आणणे": ["आणल"],
              "नेणे": ["नेल"], "झोपणे": ["झोपल"], "पडणे": ["पडल"], "धरणे": ["धरल"], "मिळणे": ["मिळाल"], "वाटणे": ["वाटल"],
              "लागणे": ["लागल"], "दिसणे": ["दिसल"], "कळणे": ["कळल"], "समजणे": ["समजल"], "आवडणे": ["आवडल"]}
# Links of the pack's tables that are wrong: मल "dirt" has no form मला.
WRONG_LINKS = {("मला", "मल")}
# Corpus spellings that are no words: letters, abbreviations, English words in Devanagari.
NOT_WORDS = {"डॉ", "श्री", "सौ", "कु", "प्रा", "ना", "रु", "क्र", "स", "क", "द", "ए", "बी", "सी", "डी", "जी", "ऑफ", "एस", "आर", "टी"}
# Pack words the news has as names far more than as words (पाटील "village headman", शरद "autumn", अनिल "wind").
NOT_WORDS |= {"पाटील", "शरद", "देसाई", "अनिल", "शहा", "प्रशांत", "कृष्ण", "कृष्णा"}
# Names, parties, English words of names (ऑफ, इंडिया) and abbreviations the corpus has that the pack does not and the
# sentences do not show as names (corpus_names): no words for induce. Their forms (मुंबईत, भाजपने) are theirs.
INDUCED_NOT_WORDS = set("""
भाजप भाजपा काँग्रेस कॉंग्रेस काँगेस शिवसेना मनसे मनसा आप तृणमूल मगो युवासेना राष्ट्रवादी अमेरिका लोकसभा कर्नाटक गोवा बिहार
पंजाब बंगाल फेसबुक श्रीलंका न्यूझीलंड इटली जम्मू हरियाणा हरयाणा आंध्र कार्तिक दाऊद न्यूयॉर्क सीरिया नागपुर कोल्हापुर तामिळनाडू
तमिळनाडू हिमालय उत्तराखंड नायर शिव वाराणसी मेक्सिको श्रीनगर मद्रास बेल्जियम बांदा बार्सिलोना अरुणाचल कोलंबिया सिडनी स्वीडन उमर
विकिपीडिया वेल्स कालिदास यूट्यूब बीजिंग आगरा मालदीव गया बर्लिन सिंध त्रिपुरा बांग्लादेश सिद्धिविनायक क्रोएशिया मौर्य
ऑस्ट्रिया हिंदुस्तान हिंद सातवाहन मुहम्मद मोहम्मद सौराष्ट्र बाहुबली चालुक्य उज्जैन उस्मान चंद्रभागा कन्याकुमारी लेह नॉर्वे
कंबोडिया चाणक्य नेपोलियन इंद्राणी अमेठी पनामा बाल्कन आर्यन बनारस जॉर्जिया मध्यप्रदेश उत्तरप्रदेश तेलंगणा ओडिसा ओरिसा
विराट धोनी कोहली टाटा बजाज महिंद्रा रिलायन्स एअरटेल जिओ गुगल सिडको म्हाडा बीसीसीआय आयसीसी सीबीआय आयपीएल आरबीआय बीएसई
एलबीटी विंडीज इंडीज छत्रपती शिवराय लोकमान्य टिळक शाहू स्वामी पंडित भारती मारुती समर्थ दत्त गौतम गांधीजी श्रीकृष्ण श्रीराम
सह्याद्री सिंधू कंगना अश्विन अजिंक्य सायना दीपिका द्रविड धवन जॉर्ज डेव्हिड जेम्स रिओ मसूद सय्यद हार्दिक महालक्ष्मी संता
अली निपाणी डोंबिवली पनवेल वसई इंडियन नॅशनल इंटरनॅशनल युनायटेड न्यू वेस्ट स्टेट बेस्ट वर्ल्ड सेंट्रल ग्लोबल रॉयल इंडस्ट्रीज
मोटर्स फाऊंडेशन फेडरेशन लिमिटेड ग्रीन हिरो बिग स्पेशल सुपर रेड
विल्यम मावळ गेल साई डहाणू जव्हार कोयना रिया पुजारा वॉशिंग्टन सेरेना पंचगंगा अंधेरी अलेक्झांडर हिमाचल चंदू मीरा जवाहरलाल
सानिया फेडरर हेस्कॉम लोकमत लोकसत्ता वारणा जोतिबा अंबरनाथ धारावी अँडरसन मुरगाव अंबाबाई सावित्रीबाई बोरिवली लालू अबू
रॉबर्ट म्हादई वाळपई पिंपरी आंध्रप्रदेश छत्तीसगड साहा राजर्षी निजाम पीटर काउंटी इसिस
ख्रिस अकबर माद्रिद बलुचिस्तान निजद राफेल इन्फोसिस फिलिप तिलारी अंदमान टेंभू तेजस कुपवाड बुमराह रेणुका रिचर्ड रतन महंमद
वानखेडे लोकेश औरंगजेब क्लार्क दाबोळी मांडवी डॉल्बी शाहूपुरी फ्लिपकार्ट स्टोक्स खंडोबा सैफ सावित्री गोमेकॉ कुडचडे बांदेश्वर
रोनाल्डो बसवराज शिवाजीनगर मॅगी मणिपूर गिरगाव एव्हरेस्ट बेन अलाहाबाद नादाल हेन्री जोहर साईबाबा मेस्सी महेंद्रसिंग स्टीव्ह
रॉजर बिर्ला बसपा किर्लोस्कर माहीम कोंकण सातारकर द्रमुक पठाणकोट कुर्ला सांबरा आचरा बोईसर रंकाळा स्टार्क सिक्कीम कुश जॅक
मोपा जैतापूर ज्यो हिटलर मिशेल कार्लसन हृतिक पानिपत मायकेल मँचेस्टर आफ्रिदी कपिलेश्वर खडेबाजार राजद चार्ल्स विकी विम्बल्डन
घाटकोपर म्हैसाळ सेसा शिरोडा बसवेश्वर वाल्मिकी सिद्धेश्वर दहिसर आश्विन लक्ष्मीबाई गायत्री प्रज्वल हाजी जयप्रकाश डेव्हिस महू
महाराणा चिन्मय कोपर्डी व्होडाफोन कडोली मेकॉलम गलवान चेंबूर कोथरूड बाबरी शेकाप संपुआ रालोआ पेटीएम नीरा वऱ्हाड लायन्स सेबी
आमला हाँगकाँग नासा
पतंजली मोईन येरवडा राजारामपुरी कित्तूर नील जिजाऊ मॉर्गन जसप्रीत भैरव पाचगणी बोईंग एडवर्ड बालगंधर्व स्टुअर्ट बेलापूर हॅरी
बाळाजी नांदगाव गिल शकील फर्ग्युसन जोगेश्वरी कांदिवली सायन वावरिंका कॅरोलिन वडाळा हिंडाल्को बटलर घाडी जिंदाल रविचंद्रन
सत्यनारायण कल्याणी ग्लेन इस्तंबूल जोकोव्हिक ज्योकोव्हिक दाभोळ नाबार्ड शरापोव्हा औंध मेयो माळमारुती नोकिया अम्मा जॉनी
मेळघाट कतरिना रसेल ओशो धामणे मेलबर्न उचगाव शांघाय विप्रो व्हिक्टोरिया गोदरेज सफाळे काकती मॅथ्यू लालबाग बळ्ळारी चिंतामण
ससून स्टीफन देवगिरी कच्छ चिपी तिरुपती कुरुंदवाड नदाल जोधपूर बेंगळुरू सैराट सिरम तुकोबा ख्वाजा पीटरसन ब्रायन जोस रवळनाथ
शिरोली कमिन्स भैरवनाथ नेमार माकप तेजपाल बाली कलर्स दूधगंगा शकीब टिकटॉक हॅमिल्टन मॅक्स मालाड संजद अब्दाली शाहीन खालिद
रासप कॅग भादंवि दौंड माथेरान विक्रमगड सोमदेव आर्थर लक्ष्मीपुरी चंगीझ मल्हार बरसू भाभा हॅलेप अजमल आरोंदा फोर्ड डॅनियल
नागनाथ इस्माईल अभाविप गाडगेबाबा आरिफ नमो अॅमेझॉन ॲमेझॉन
मंजुनाथ मोमीन अण्णाद्रमुक देवबाग स्टीव्हन जेजुरी देवदास जिजाबाई लोणंद सिकंदर सिराज वेदगंगा विजयदुर्ग आंद्रे प्लेटो इनोव्हा
कासिम अथर्व बिद्री लिव्हरपूल क्विटोव्हा दासोपंत बलराम अंनिस मेघालय जोतीराव रिकी तारापूर तळेगाव आदम चांदोली बसप इशान अमूल
द्वारका तुलसी महमूद कूपर न्यूटन रेड्डीज नारद ईडन तबलिगी मेसी मोदीजी नागालँड तिहार कार्लो राघवेंद्र इंदिराजी भोज किंगफिशर
भीष्म कलिंग अजिंक्यतारा लारा बालन इंदोर जयगड महाकाली नेटफ्लिक्स राजगड ल्युपिन पद्मावती टोयोटा मॉरिस फोर्ब्स अत्री
खडकवासला रायुडू गोवर्धन युनेस्को अथेन्स सांगवी शिलाहार कुंडई डिस्ने पार्ले हेराथ काळम्मावाडी मनाली श्रीनाथ हिरण्यकेशी
मर्सिडीज वैजनाथ बहामनी विजयनगर हर्णे हिजबुल भुईंज धामणी गोरक्षनाथ उर्वशी शाओमी हाशिम कोहिनूर गदिमा देवनार लियांडर
पुसेगाव तापसी कोडोली नरकासूर वेलिंग्टन ॲन जेन जिजामाता अल्लू पूर्णा तारिक इयान मोरोपंत अल्बर्ट केरू धेंपो सिद्दी प्लुटो
दूधसागर वासिम मिसबाह कशेडी कसाब गुप्टील मोहसीन सज्जनगड सातपुडा क्रेग कनिका अंबाती एल्फिन्स्टन रामपाल धीरूभाई चाफेकर बिजू
ऍना केट झेन मॉर्कल कोमुनिदाद माणगंगा बेडकिहाळ कॉलोराडो पांडू व्हर्जिनिया भोगावती ब्रॅव्हो जोकोव्हिच अंबड कुंकळ्ळी
फिक्सिंग जस्ट ट्यूब मेरीटाईम सायकलिंग फॉलोअर्स चेस लकी हार्डवेअर क्लस्टर लॉबी शूटआऊट ऍटलेटिको प्रीपेड सर्टिफिकेट
वाईल्ड ग्रे जम्बो वॉरियर्स पॅट कॅलिस हाऊसफुल्ल फिल्मफेअर बॅच कंपाऊंड ट्रेकिंग व्हील इमेज मिलिटरी क्लिनर बोर्डिंग ड्युअल
सॅटेलाईट कनेक्टिव्हिटी डिव्हिजन हायब्रीड फ्रेम ह्युमन फिल साऊंड ऍश इन्फ्रा प्रोटोकॉल राऊंड स्विंग चाईल्ड बोअर प्लॅनिंग ईस्टर्न
फेज डिश पॉप्युलर परफॉर्मन्स प्रोडक्शन ट्रान्सफर पॅशन मेडिसिन वर्कशॉप कलेक्शन स्विमिंग शेल फोटोशूट ब्रेकअप ग्लॅमर बटन
स्टॅण्ड पॅरा क्रूझ सन्स क्रिएटिव्ह कास्टिंग सोल वाईड ऑलिव्ह गॅस्ट्रो लँडर लोन ऑडिशन फिल्टर हेडफोन ट्रायल व्हिडियो सॉ एड
क्लाऊड रेन जेनेरिक टेप लेग निक बॉण्ड मोनो प्रोफाईल लाइक्स स्कायवॉक रिलेशनशिप लेन्स टाय डिपार्टमेंट फ्रीस्टाईल पँथर कनेक्ट
फॉरेन्सिक स्पाईस एन्काऊंटर सेक्युलर प्लांट वर्कर्स डेमोक्रेटिक ड्रायव्हिंग पेंट्स वॉलेट मीडियम सोल्युशन रोझ पोर्टफोलिओ
कटिंग टुरिस्ट आर्किटेक्चर साइन ग्रेटर डेल्टा ट्रोलिंग रेडिमेड किंग्डम आयकॉन ओव्हन ट्रीटमेंट रन वुमन स्किल इंटर गेज
प्राईड पॉलिश ट्रेडिंग चार्टर स्टायलिश लर्निंग ओव्हल डिस्ट्रिक्ट व्हॅलेंटाईन केमिस्ट्री पॅकिंग करियर सॉलिसिटर स्क्रिप्ट
इफेक्ट शेड्युल्ड कॉमिक कौन्सिलिंग पिकअप रॅम्प स्टोअरेज शिपिंग चार्टर्ड इन्फ्रास्ट्रक्चर
बैठे बच्चे सबका बातचीत कैसे अभी पसंद ताकत यार मुबारक
पुलं गांधीजी शिवतारे जोसेफ फिफा बोलेरो चॅलेंजर्स टुरिझम रॉक जनधन ॲण्ड ॲन्ड ॲंड लिओ कोस्टा बेअरस्टो विनयकुमार ऍरोनियन
बर्डीच फ्रान्सिस्को मन्सूर मर्ढेकर बोको केविन पवई कागवाड बल्लाळ पल्सर पायरेट्स आयर्न रियर सेक्शन शॉपी इन्स्टाग्राम
फिट युथ सोलर क्रूड गार्ड जॉब फोर्ट एर राईट स्लीप डिलीट मॅट अलर्ट मॉडर्न कमांड व्हाईस यंग फेम रिअल मो स्वाईप थ्री वॉक
बेसिक एरिया ड्रॉ स्टँड कोर रिझर्व क्लिनिक ट्रेक स्क्वेअर किंग्ज क्वीन टॅब ट्रे प्राइम डीप विथ एंट्री रेस ब्ल्यू लव बीटा टर्म
केप चाट फर्म लो कॉटन चॅलेंज ज्युनियर गय फॅन एक्झिट डेमोक्रॅटिक काऊंटर स्केल पिन फायटर क्रेन हेरिटेज बोल्ड हॉट येस सॅन
स्पॉट कटर हब गन साइड कॉलर रेटिंग पाम प्रॉपर्टी पेड झिरो फेक वो ऍक्ट स्टिंग इक्विटी सॉफ्ट रील शटर कस्टम मिस्टर वॉल
व्हॉइस मेस लोकेशन स्पीकर ओल्ड हेडर ॲक्टिव्ह अॅपल ऐसा रहे बच्चा करो ज्यादा
बिझनेस नो वाय साऊथ मेक सपोर्ट रॉ चक क्लिक कॅश माय लेन क्राईम वेस सब प्ले लॉर्ड सेक्रेटरी प्रो कूल टॉम रेल बॉडी गुड्स फादर
थीम हेड बॅक ब्राऊन ओव्हर माउंट कोअर शॉप टाईप अपर रोल ब्लू पोल टाऊन नॉन प्रायव्हेट एनर्जी स्टाफ ग्राऊंड व्हॅली टायगर
वेस्टर्न ग्रॅण्ड गाईड ट्राय लाईक सेमी फॉरवर्ड एशियन बेबी इज डेल
सो ऑल लॉ शू अप हाय बाय ईस्ट ग्रेट डाऊन न्यूज किंग टाइम्स व्हाइट लाईट लाईफ नाईट टॉप वेब गो टाईम कलर सुप्रीम सर्जिकल रियल
""".split())
# Pieces of words cut at a number (१०वी, २०१६च्या), abbreviations, letters and Hindi or English words the corpus has: no words
# for induce, nor are their forms.
FRAGMENTS = set("""
चं चे ची चा च्या वू वी वा वे व्या ला ले अल रू के मा एम ता आय पा दि है इन एन पं स्व को से खा डा एल अन पर मेरे और आदमी बहुत
रा सा ग्रा उदा श्रीमती ऍड ऍप अँड फॉर टू ऑफ द यू जिहे कै शा हू जी बी सी डी आर टी एस ओ जे यांच्याहस्ते
पु श्र चौ भव कं सान पेंद्र हेते चित्री तर्फ नुसार अगर ग्राम में सु दु सें बॅ अश किं गं फे पो उप कॉ मै दो क्या ऐसे जैसे
होई बिन तील सेंमी छोट झाल ब्रा स्वा त्रस करतान झालेल्य
चि चिट वीचे जाले टा प्रंट चू तक जस तस बन उद आह ओझ पन इतक हं मोठ असलेल्य चांगल कराव गुप नसो जाला सू बि पश्च रोको
दिया नै
""".split())


def lexicon(dictionaries):
    """The pack's words by kind, its forms tables (form -> words), and the words that are only names."""
    db = sqlite3.connect(os.path.join(dictionaries, "mr-en.sqlite"))
    kinds = defaultdict(set)
    names = set()
    for word, pos, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if " " in word or "-" in word:
            continue
        # A language's name is an everyday word (मराठी); other names are left out.
        if pos == "name" and any("language" in g for s in json.loads(senses) for g in s.get("glosses", [])):
            pos = "noun"
        if pos == "name":
            names.add(word)
        elif pos in WORD_KINDS and word not in NOT_WORDS:
            kinds[word].add(pos)
    for word, kind in MARATHI_WORDS.items():
        kinds[word].add(kind)
    folded = {variant: word for variant, word in SPELLINGS.items() if variant in kinds and word in kinds and variant != word}
    # A verb in -विणे is its -वणे's (थांबविणे, थांबवणे; पाठविणे): its forms on -वि- are counted for the -वणे (VI_SPELLINGS).
    VI_SPELLINGS.clear()
    for word in sorted(kinds):
        if word.endswith("विणे") and "verb" in kinds[word] and len(word) > 5:
            VI_SPELLINGS[word] = folded[word] = word[:-4] + "वणे"
            kinds[word[:-4] + "वणे"].add("verb")
    for word in DROPPED:
        kinds.pop(word, None)
    # The pack has some words in two spellings: a neuter's spoken -ं beside its -े (सोनं, सोने), an adjective in its masculine
    # beside the neuter it is cited in (छोटा, छोटे). Each is folded into the -े.
    for word in list(kinds):
        other = word[:-1] + "े"
        if word[-1] == "ं" and word[:-1] in kinds and not vowel_final(word[:-1]):
            folded[word] = word[:-1]
        elif word[-1] == "े" and word[:-1] in kinds and "noun" in kinds[word] & kinds[word[:-1]] and not vowel_final(word[:-1]):
            folded[word] = word[:-1]
        elif word not in folded and other in kinds and (word[-1] == "ं" or word[-1] == "ा" and "adj" in kinds[word] | kinds[other]
                                                       and not kinds[word] & {"noun", "verb"}):
            folded[word] = other
        # So is an adjective in -ा the pack has as a noun (काळा, हिरवा, अर्धा) beside its -े; जागा "place" is no जागे "awake".
        elif (word[-1] == "ा" and other in kinds and "adj" in kinds[other] and kinds[word] <= {"adj", "noun", "adv"}
              and word not in ("जागा", "विसावा")):
            folded[word] = other
    for variant in folded:
        del kinds[variant]
    table = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        lemma = folded.get(lemma, lemma)
        if (" " in lemma or "-" in lemma or lemma not in kinds or form == lemma or (form, lemma) in WRONG_LINKS
                or lemma in MARATHI_PRONOUNS or form in MARATHI_FORMS or form in PRONOUN_FORMS):
            continue
        table[form].add(lemma)
    ALSO_NAMES.clear()
    ALSO_NAMES.update(names & set(kinds))
    return kinds, table, names - set(kinds)


def pronoun_forms():
    """Each pronoun's forms: its own, and its oblique stems with the cases and postpositions, with the clitics."""
    out = {}
    for word, (own, obliques) in MARATHI_PRONOUNS.items():
        forms = set(own.split())
        for stem in obliques:
            forms |= {stem + t for t in OBLIQUE_TAILS if not t.startswith(("ला", "ना", "ने", "नं", "नी", "चा", "ची", "चे", "च्या", "चं"))}
        for form in with_clitics(forms):
            out.setdefault(form, word)
    for word in list(MARATHI_PRONOUNS) + list(MARATHI_WORDS):
        out.pop(word, None)
    return out


def vowel_final(word):
    return word[-1] in VOWEL_SIGNS or word[-1] in "अआइईउऊएऐओऔ"


SHORT = {"ी": "ि", "ू": "ु"}


def noun_classes(word):
    """
    A noun's declensions it may follow, by its last letter: each its oblique stems (singular, plural) and direct plurals.
    A consonant-final noun is masculine or neuter (घर: घरा-, घरां-, घरे) or one of the two feminine kinds (वेळ: वेळे-, वेळा;
    गोष्ट: गोष्टी-, गोष्टी); one in -ा masculine (रस्ता: रस्त्या-, रस्ते) or feminine (शाळा: शाळे-, शाळां-); one in -ी feminine
    or masculine (नदी: नदी-, नद्या) or neuter (पाणी: पाण्या-); one in -े neuter (केळे: केळ्या-, केळी).
    """
    last, base = word[-1], word[:-1]
    # A noun in -सा or a masculine in -सी has its स as श in the oblique (आरसा: आरशात, आरश्यात; प्रवासी: प्रवाशांना).
    hushed = base[:-1] + "श" if base.endswith("स") else None
    if last == "ा":
        return [((base + "्या", base + "्यां"), {base + "े"}), ((base + "े", word + "ं"), set()), ((word, word + "ं"), {base + "े"})] + (
            [((hushed + "ा", hushed + "ां"), {base + "े"}), ((hushed + "्या", hushed + "्यां"), {base + "े"})] if hushed else [])
    if last == "ी":
        return [((word, word + "ं"), {base + "्या"}), ((base + "्या", base + "्यां"), set())] + (
            [((hushed + "ा", hushed + "ां"), set())] if hushed else [])
    if last in "ें":
        return [((base + "्या", base + "्यां"), {base + "ी"})]
    # A feminine in -ाई has its plural in -ाया (कारवाई: कारवाया, कारवायांना).
    if word.endswith("ाई"):
        return [((word, word + "ं"), {word[:-1] + "या"}), ((word[:-1] + "या", word[:-1] + "यां"), set())]
    # A neuter in -ू has its oblique in -ा (पिल्लू: पिल्लाला, पिल्ले; लिंबू: लिंबाचा); a masculine keeps the -ू (खेळाडूला).
    if last == "ू":
        return [((word, word + "ं"), set()), ((base + "ा", base + "ां"), {base + "े"})]
    if vowel_final(word):
        return [((word, word + "ं"), set())]
    # The locative in -ी with the first feminine kind (वेळी); a masculine's or neuter's is LOCATIVE_I. A long ी or ू before the
    # last consonant may be short in the oblique (तिकीट: तिकिटा-; जमीन: जमिनी-; पूल: पुला-).
    stems = [word] + ([word[:-2] + SHORT[word[-2]] + word[-1]] if len(word) > 2 and word[-2] in SHORT else [])
    # A feminine in -स has its स as श in the oblique (शिफारस: शिफारशी).
    hushed = [((word[:-1] + "शी", word[:-1] + "शीं"), {word[:-1] + "शी"})] if word[-1] == "स" else []
    return [cls for w in stems for cls in [((w + "ा", w + "ां"), {w + "े", w + "ं"}), ((w + "े", w + "ां"), {w + "ा", w + "ी"}),
                                           ((w + "ी", w + "ीं"), {w + "ी"})]] + hushed


def oblique_count(stem):
    return sum(COUNTS.get(s + t, 0.0) for s in eyelash({stem}) for t in CASES)


def free_count(stem, tails):
    """How often the corpus has [stem] with [tails], but for the spellings that are words of their own or a pronoun's forms."""
    return sum(COUNTS.get(s + t, 0.0) for s in eyelash({stem}) for t in tails
               if s + t not in KINDS and s + t not in MARATHI_FORMS and s + t not in PRONOUN_FORMS)


def stem_of_its_own(stem, word):
    """
    Whether a stem is another word's: a word of its own (आरोपी beside आरोप), another's form (दिले), another noun's oblique
    (किल्ल्या- of किल्ला beside किल्ली, तारे- of तार beside तारा) or a verb's infinitive's (करण्या- of करणे beside करणी).
    """
    if stem != word and (stem in KINDS or stem in MARATHI_FORMS or stem in PRONOUN_FORMS) or STEM_NOUNS.get(stem, {word}) - {word}:
        return True
    infinitive = stem[:stem.rfind("ण्या")] + "णे" if "ण्या" in stem else ""
    return "verb" in KINDS.get(infinitive, ())


def is_verb(word):
    return "verb" in KINDS.get(word, ()) or word in VERBS_BY_HAND


def table_obliques(table):
    """
    A table's oblique stems: its datives' (मुलाला, मुलांना: मुला-, मुलां-) when it has their other cases too (मुलाने), so not
    an oblique that is itself in -ला (गोला of गोल).
    """
    return {f[:-2] for f in table if f.endswith(("ला", "ंना")) and len(f) > 2 and any(f[:-2] + t in table for t in ("ने", "नी", "चा", "त"))}


def nominal_forms(word, table, adjective=False, numeral=False):
    """
    A noun's forms: its table's, its obliques (from its table's datives: घराला is घरा + ला; else of the declensions whose
    case forms the corpus has at least a quarter as often as the commonest's) with the cases and postpositions, and its plurals.
    """
    obliques, forms = set(), set(table)
    obliques |= table_obliques(table)
    if not obliques:
        # An adjective is a noun in the plural (भारतीयांना, श्रीमंतांचे): व्यक्तींना is व्यक्ती's, not व्यक्त's.
        classes = [((word + "ां",), set())] if adjective and not vowel_final(word) else noun_classes(word)
        # A stem that is another noun's own oblique is that noun's: राज्या- is राज्य's, not राजा's; पायां- पाय's, not पाया's.
        classes = [(tuple(stem for stem in stems if PRIMARY_OBLIQUES.get(stem, word) == word), plurals) for stems, plurals in classes]
        # A number declines as it is (दहा: दहाही, दहांना), not as a noun in -ा (दह्या is दही's).
        if numeral and vowel_final(word):
            classes = [((word, word + "ं"), set())]
        scores = [sum(oblique_count(stem) for stem in stems) for stems, _ in classes]
        best = max(scores)
        for (stems, plurals), score in zip(classes, scores):
            if score >= best / 4 and (score > 0 or not best and (stems, plurals) == classes[0]):
                obliques |= set(stems)
                forms |= plurals
    if word in LOCATIVE_I:
        forms.add(word + "ी")
    forms |= obliques
    for stem in obliques:
        forms |= {stem + t for t in OBLIQUE_TAILS}
    return forms


def keeps_table_kind(word, stem, obliques):
    """
    Whether a declension (by its first oblique) may stand for a table's: of a consonant-final noun, a feminine table's no
    masculine (गप्पा- for गप्पी-) and only an -ी table's an -ी one (जखमी "wounded" is no oblique of जखम); not the direct
    oblique of a noun in -ा whose table has -्या when the word without its -ा is a word (गजरा: गजरात is गजर's; दर्जा:
    दर्जाचे is its), nor -्या of a noun in -ी whose plural is -्यां (वाटी).
    """
    if not vowel_final(word):
        feminine = any(o.endswith(("े", "ी", "ीं")) for o in obliques)
        if stem.endswith("ी"):
            return any(o.endswith(("ी", "ीं")) for o in obliques)
        return not (stem.endswith("ा") and feminine)
    if word[-1] == "ा" and stem == word and word[:-1] in KINDS:
        return not any(o.endswith(("्या", "्यां")) for o in obliques)
    if word[-1] == "ी" and stem.endswith("्या"):
        return not any(o.endswith("्यां") for o in obliques)
    return True


def retabled_forms(word, ks, table):
    """
    The forms of a noun whose table has obliques the corpus hardly has (दूध: दधा- for दुधा-; खेळाडू: खेळाडूवा-) by the
    declensions the corpus has four times as often, on no stem that is another word's.
    """
    obliques = table_obliques(table)
    if "noun" not in ks or not obliques:
        return set()
    classes = [(stems, plurals) for stems, plurals in noun_classes(word) if keeps_table_kind(word, stems[0], obliques)
               and not (stems[0] == word and word in ALSO_NAMES)
               and not any(PRIMARY_OBLIQUES.get(stem, word) != word or stem_of_its_own(stem, word) for stem in stems)
               and not any(p != word and p in KINDS for p in plurals)] or [((), set())]
    scores = [sum(free_count(stem, CASES) for stem in stems) for stems, _ in classes]
    best = max(scores)
    forms = set()
    if best > 4 * sum(free_count(stem, CASES) for stem in obliques):
        for (stems, plurals), score in zip(classes, scores):
            if score >= best / 4:
                forms |= set(stems) | plurals | {stem + t for stem in stems for t in OBLIQUE_TAILS}
        return forms
    # Or only its plural's (व्यक्ती: व्यक्त्यां- for व्यक्तीं-).
    plural = [free_count(stems[1], CASES) if len(stems) > 1 else 0.0 for stems, _ in classes]
    top = max(plural)
    if top > 4 * sum(free_count(stem, CASES) for stem in obliques if stem.endswith("ं")):
        for (stems, _), score in zip(classes, plural):
            if score > 0 and score >= top / 4:
                forms |= {stems[1]} | {stems[1] + t for t in OBLIQUE_TAILS}
    return forms


def direct_forms(word, ks, table):
    """
    A noun's cases and postpositions on its direct form (सरकारने, रेल्वेत, सकाळचा, बाहेरच्या), when the corpus has them at
    least a quarter as often as on its obliques (not घरने beside घराने), and an adverb's genitive (सध्याचा, आतापर्यंत).
    """
    if word in ALSO_NAMES:
        return set()
    if ks & NOMINAL_KINDS and (not vowel_final(word) or word[-1] == "े"):
        tails = DIRECT_TAILS if vowel_final(word) else CONSONANT_DIRECT_TAILS
        # A verb's stem, or one the corpus has with a past's other endings too (मेला, मेली of मरणे; मधला, मधले "middle").
        if is_verb(word + "णे") or word + "ली" in COUNTS or word + "ले" in COUNTS:
            tails = [t for t in tails if t not in VERB_LIKE_TAILS]
        rivals = [sum(oblique_count(stem) for stem in stems) for stems, _ in noun_classes(word)]
        rivals.append(sum(oblique_count(stem) for stem in table_obliques(table)))
        score = free_count(word, [t for t in tails if t in CASES])
        tails = tails if score > 0 and score >= max(rivals) / 4 else []
    elif "adv" in ks:
        tails = ADVERB_TAILS
    else:
        return set()
    # Not a word said twice (जवळजवळ "almost").
    return {word + t for t in tails if t != word}


def adjective_forms(word):
    """An adjective in -ा or -े agrees (चांगला, चांगली, चांगले, चांगल्या, चांगलं) and takes the cases on its oblique."""
    if word[-1] not in "ाे":
        return set()
    base = word[:-1]
    forms = {base + "ा", base + "ी", base + "े", base + "्या", base + "ं", base + "्यां"}
    stems = [base + "्या", base + "्यां"]
    # One in -सा has its स as श before -ी and -ा (पुरेसा: पुरेशी, पुरेशा; फारसा: फारशा).
    if base.endswith("स"):
        forms |= {base[:-1] + "शी", base[:-1] + "शा"}
        stems.append(base[:-1] + "शा")
    for stem in stems:
        forms |= {stem + t for t in OBLIQUE_TAILS}
    return forms


def verb_forms(word, table):
    """A verb's forms: its table's, and by rule its present, future, habitual, infinitive's and past's from its stem."""
    forms = set(table)
    if not word.endswith("णे"):
        return forms
    stem = word[:-2]
    forms |= {stem + t for t in PRESENT_TAILS}
    if vowel_final(stem):
        forms |= {stem + t for t in VOWEL_FUTURE_TAILS}
    else:
        forms |= {stem + t for t in FUTURE_TAILS}
    if word in VOWEL_STEMS:
        forms |= {VOWEL_STEMS[word] + t for t in DESIDERATIVE_TAILS}
    # The -ाय stem the table's desiderative shows (व्हायला: व्हा-; यायला: या-).
    for form in table:
        if form.endswith("ायला"):
            forms |= {form[:-3] + t for t in ("यचा", "यची", "यचे", "यच्या", "यचं", "वा", "वी", "वे", "व्या", "वं", "वेत", "वीत")}
    infinitive = stem + "ण"
    forms |= {infinitive + t[1:] if t.startswith("ण") else stem + t for t in INFINITIVE_TAILS}
    forms |= {infinitive + "्या" + t for t in INFINITIVE_OBLIQUE_TAILS + OBLIQUE_TAILS} | {infinitive + "्या"}
    pasts = set(PAST_STEMS.get(word, []))
    # The table's masculine past (केला, लागला) gives the stem; without one, the stem + ल (बसला), + िल (राहिला) or + ाल (उडाला).
    pasts |= {f[:-1] for f in table if f.endswith("ला") and f[:-1] + "ी" in table}
    if not pasts:
        pasts = {stem + "ल"} if vowel_final(stem) else {stem + "ल", stem + "िल", stem + "ितल", stem + "ाल"}
    for p in pasts:
        forms |= {p + t for t in PAST_TAILS}
    return forms


NOMINAL_KINDS = {"noun", "num", "det", "postp"}


def word_forms(word, ks, table_of):
    table = table_of.get(word, set())
    forms = set(table)
    if ks & NOMINAL_KINDS or "adj" in ks and not vowel_final(word):
        forms |= nominal_forms(word, table, adjective=not ks & NOMINAL_KINDS, numeral="num" in ks and not ks & {"noun"})
    if ks & {"adj", "pron", "adv", "num"} and len(word) > 2:
        forms |= adjective_forms(word)
    if "verb" in ks:
        forms |= verb_forms(word, table)
    return eyelash(forms)


EYELASH = re.compile("(?<!\u094d)\u0930\u094d(?=[\u092f\u0939])")


def eyelash(forms):
    """The forms with र before य or ह also written as the eyelash ra, as Marathi has it (दुसऱ्या, करणाऱ्या), and the other way
    round, as texts have it too (करणार्या)."""
    return set(forms) | {EYELASH.sub("\u0931\u094d", f) for f in forms} | {f.replace("\u0931\u094d", "\u0930\u094d") for f in forms}


def with_clitics(forms):
    """The forms with the clitics -च, -ही and -सुद्धा."""
    return set(forms) | {f + c for f in forms for c in CLITICS}


def unclitic(form):
    """The form without the clitic it may end in (घरीच, मीही)."""
    for c in CLITICS:
        if form.endswith(c) and len(form) > len(c) + 1:
            return {form[:-len(c)]}
    return set()


def tail_cost(word, form):
    """How far [form] is from [word]: none, a case or ending (one), or a postposition on it (two)."""
    if form == word:
        return 0
    if not form.startswith(word[:-1] if vowel_final(word) else word):
        return 1
    tail = form[len(word):]
    return 2 if any(tail.endswith(p) for p in POSTPOSITIONS if len(p) > 2) else 1


PARTICIPLE = re.compile("(?:लेल|णार|णाऱ)(?:ा|ी|े|्या|ं)$")
PRONOUN_FORMS = {}
COUNTS = {}
KINDS = {}
# The pack's words that it has as names too (अक्षय, सागर): a name takes the cases on its direct form (अक्षयने), so those
# forms are the name's, not the word's.
ALSO_NAMES = set()
# The verbs MARATHI_FORMS gives forms of, the pack has or not (नसणे).
VERBS_BY_HAND = {word for word in MARATHI_FORMS.values() if word.endswith("णे")}
# Each oblique stem a noun's table or rules give: stem -> nouns.
STEM_NOUNS = {}
PRIMARY_OBLIQUES = {}


def primary_obliques(kinds, table_of):
    """Each noun's own oblique stems, the ones its table or its ending leave no doubt about: stem -> noun."""
    out = {}
    for word, ks in kinds.items():
        if "noun" not in ks:
            continue
        stems = table_obliques(table_of.get(word, ()))
        if not stems and not vowel_final(word):
            stems = {word + "ा", word + "ां"}
        for stem in stems:
            out[stem] = word if stem not in out else None
    return {stem: word for stem, word in out.items() if word}


# A word the corpus has and the pack lacks (induce): a noun (or adjective) when its forms are written INDUCED_BARE times (of
# the corpus's words) and itself INDUCED_SEEN times, or INDUCED_LONE times when the corpus has it in no other form; a verb
# when INDUCED_FORMS of its telling forms by rule (VERB_TELLING: an infinitive's, a participle's, a conjunctive's, which no
# noun has) are written INDUCED_VERB times in all.
INDUCED_BARE = 1e-6
INDUCED_SEEN = 2e-7
INDUCED_LONE = 4e-6
INDUCED_FORMS = 3
INDUCED_VERB = 2e-6
VERB_TELLING = ("णे", "णं", "णार", "णारा", "णारी", "णारे", "णाऱ्या", "णाऱ्यांना", "ण्यात", "ण्याची", "ण्याचा", "ण्याचे", "ण्याच्या",
                "ण्यासाठी", "ण्यास", "ण्याने", "ण्याला", "ण्यापूर्वी", "ायला", "ायचे", "ायचा", "ायची", "ायच्या", "ावे", "ावा", "ावी",
                "ावेत", "ून", "ूनही", "ताना", "तात", "लेल्या", "लेले", "लेला", "लेली", "ल्याने", "ल्यानंतर", "ल्यावर", "ल्यास",
                "ल्याचे", "ल्याची", "ल्याचा", "ल्यामुळे")
# A form ending so is a verb's, no noun's.
NOT_NOUN = tuple(t for t in VERB_TELLING if t.startswith(("ण", "ायला", "ल्या", "लेल", "ताना")) and len(t) > 2)
# A word of the corpus that the sentences have before the honorific यांनी, यांच्या (पाटील यांनी) NAME_HONOURED of the times,
# before such a name NAME_FIRST of the times (नरेंद्र मोदी), or before a word of place (PLACE_AFTER: सातारा येथे, सांगली
# जिल्ह्यातील) NAME_PLACE of the times, is a name; of the words written NAME_SEEN times.
NAME_SEEN = 30
NAME_HONOURED = 0.2
NAME_FIRST = 0.25
NAME_PLACE = 0.2
HONORIFIC = ("यां", "ह्यां")
PLACE_AFTER = {"येथे", "येथील", "येथून", "इथे", "इथल्या", "जिल्ह्यातील", "जिल्ह्यात", "जिल्ह्याच्या", "जिल्हा", "तालुक्यातील",
               "तालुक्यात", "तालुका", "शहरात", "शहरातील", "शहर", "गावात", "गावातील", "राज्यात", "राज्यातील", "राज्याच्या", "देशात"}
# Words the corpus shows that are others' spellings: induce files their forms under these.
INDUCED_SPELLINGS = {"पहणे": "पाहणे", "पहाणे": "पाहणे", "रहणे": "राहणे", "रहाणे": "राहणे", "लिहणे": "लिहिणे", "पोहचणे": "पोहोचणे",
                     "पोहचवणे": "पोहोचवणे"}
VI_SPELLINGS = {}


def sentences(corpora):
    """The words of each sentence of the Leipzig archives [corpora], folded (marathi_fold)."""
    folded = {}
    for path in corpora:
        if not path:
            continue
        with tarfile.open(path) as tar:
            member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
            for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
                words = []
                for w in LETTERS.findall(unicodedata.normalize("NFC", line.partition("\t")[2])):
                    f = folded.get(w)
                    if f is None:
                        f = folded[w] = marathi_fold(w)
                    words.append(f)
                yield words


def corpus_names(corpora, wanted):
    """Of the words [wanted], those the sentences show as names (NAME_HONOURED, NAME_FIRST)."""
    seen, honoured, before = Counter(), Counter(), defaultdict(Counter)
    for words in sentences(corpora):
        seen.update(words)
        for i in range(len(words) - 1):
            word, after = words[i], words[i + 1]
            if after.startswith(HONORIFIC):
                honoured[word] += 1
            if word in wanted:
                before[word][after] += 1
    honoured_names = {w for w, n in honoured.items() if seen[w] >= NAME_SEEN and n >= NAME_HONOURED * seen[w]}
    out = set()
    for word in wanted:
        if seen[word] < NAME_SEEN:
            continue
        if (word in honoured_names or sum(n for w, n in before[word].items() if w in honoured_names) >= NAME_FIRST * seen[word]
                or sum(n for w, n in before[word].items() if w in PLACE_AFTER) >= NAME_PLACE * seen[word]):
            out.add(word)
    return out


def name_stems(name):
    """A name's stems: itself, its oblique (पुण्या- of पुणे) and its honorific plural (रामभाऊं-, रावां-)."""
    stems = {name, name + ("ं" if vowel_final(name) else "ां")}
    if name[-1] == "ा":
        stems |= {name[:-1] + "े", name[:-1] + "्या"}
    elif name[-1] == "े":
        stems.add(name[:-1] + "्या")
    elif not vowel_final(name):
        stems.add(name + "ा")
    return stems


def name_forms(name):
    """A name's forms: its stems (name_stems) with the cases, postpositions and clitics."""
    stems = name_stems(name)
    return with_clitics(stems | {stem + t for stem in stems for t in OBLIQUE_TAILS})


# A nasal with the virama before a consonant of its own class, as the anusvara writes it (केन्द्र, केंद्र; सिद्धान्त).
CLASS_NASAL = re.compile("ङ्(?=[कखगघ])|ञ्(?=[चछजझ])|ण्(?=[टठडढ])|न्(?=[तथदध])|म्(?=[पफबभ])")


def slipped(form):
    """[form] with the slips and other spellings of the same word made alike: the long and short i and u, as signs and as
    letters (करुन, करून; सुरु, सुरू; उर्जा, ऊर्जा), a य after a consonant with or without the virama (मोठया, मोठ्या), the old
    ध्द as द्ध (पध्दत, पद्धत), a class nasal as the anusvara (केन्द्र, केंद्र), त्त्व as त्व (महत्त्व, महत्व), ज्ये as जे
    (ज्येष्ठ, जेष्ठ), ह्म and ह्न as म्ह and न्ह (ब्राह्मण, ब्राम्हण), ष as श (दृश्य, दृष्य), no visarga (अक्षरशः, अक्षरश), the
    old ांव and ेंव्ह and a slipped ांन (गांव, गाव; तेंव्हा, तेव्हा; यानी, यांनी), वू for ऊ after a vowel (देवू, देऊ)
    and a verb's -वि- before its endings as -व- (राबवित, राबवत; पाठविले, पाठवले)."""
    form = re.sub("(?<=[ेोा])वू", "ऊ", form).replace("ज्ये", "जे")
    form = form.replace("ी", "ि").replace("ू", "ु").replace("ई", "इ").replace("ऊ", "उ").replace("\u094dय", "य")
    form = CLASS_NASAL.sub("ं", form.replace("ध्द", "द्ध")).replace("त्त्व", "त्व").replace("ह्म", "म्ह").replace("ह्न", "न्ह")
    form = form.replace("ः", "").replace("ष", "श").replace("ांव", "ाव").replace("ांन", "ान").replace("ेंव्ह", "ेव्ह")
    return re.sub("वि(?=[तलण])", "व", form)


def telling_tail(tail):
    """Whether a verb's ending, after its past's -ा or -ि (उडाल्याने, पाठविलेल्या), tells a verb (VERB_TELLING)."""
    return tail.startswith(VERB_TELLING) or tail[:1] in ("ा", "ि") and tail[1:].startswith(VERB_TELLING)


def induce(unexplained, claimers):
    """
    The words the corpus's forms no word of the pack explains ([unexplained]: form -> count) are of: word -> its forms. A
    name's forms ([claimers]) are its, and no word's. Each form goes to one word, the one with the most forms' count of those
    left: a noun's forms are its nominal_forms and direct_forms with the clitics, a verb's its verb_forms.
    """
    claimed = (FRAGMENTS | NOT_WORDS) & set(unexplained)
    # A name's forms, but for those the corpus has more often than the name (आढावा "review", not आढाव's).
    for name in claimers - NOT_WORDS:
        claimed |= {f for f in name_forms(name) if f in unexplained and (f == name or unexplained[f] <= COUNTS.get(name, 0))}
    left = {f: n for f, n in unexplained.items() if f not in claimed}
    # The forms spelled alike but for slips (slipped), as one, under the spelling written most often (मुस्लीम, मुस्लिम).
    alike = defaultdict(set)
    for form in left:
        alike[slipped(form)].add(form)

    def spelled(forms):
        return {f for form in forms for f in alike.get(slipped(form), ())}

    def commonest(form):
        return max(alike[slipped(form)], key=lambda f: (left[f], f)) == form

    paradigms, verbs, tried = {}, set(), set()
    for form, n in left.items():
        for tail in VERB_TELLING:
            stem = form[:-len(tail)]
            # The verbs the pack lacks have a consonant stem; a past on -ाल is the stem's (उडाल्याने of उडणे).
            if tail.startswith("ल") and stem.endswith("ा") and len(stem) > 2 and not vowel_final(stem[:-1]):
                stem = stem[:-1]
            if not form.endswith(tail) or len(stem) < 2 or vowel_final(stem) or stem[-1] == "्" or stem + "णे" in tried:
                continue
            word = stem + "णे"
            tried.add(word)
            # Not its bare stem + -ा, -ू, -ं (खोका "box" is no imperative of खोकणे).
            made = {f for f in verb_forms(word, set()) if f[len(stem):] not in ("ा", "ू", "ं")}
            made = spelled(f for f in with_clitics(eyelash(made)) if f in left)
            telling = {f for f in made if telling_tail(f[len(stem):])}
            if len(telling) >= INDUCED_FORMS and math.fsum(left[f] for f in telling) >= INDUCED_VERB:
                paradigms[word] = made
                verbs.add(word)
    for form, n in left.items():
        if n < INDUCED_SEEN or len(form) < 2 or form.endswith(NOT_NOUN) or form in paradigms or not commonest(form):
            continue
        # A consonant-final word the corpus has less often than the same in -ा, or a third as often as in -ी, is that one's
        # (मालिक, मालिका; विक्र, विक्री).
        if not vowel_final(form) and (left.get(form + "ा", 0) > n or left.get(form + "ी", 0) > 3 * n):
            continue
        # A word in -े is the plural or the neuter of one in -ा the corpus has too (रस्ते, मोठे): that one stands for it.
        if form[-1] == "े" and left.get(form[:-1] + "ा", 0) >= INDUCED_BARE:
            continue
        ks = {"noun", "adj"} if form[-1] in "ाे" else {"noun"}
        made = word_forms(form, ks, {}) | {form}
        tails = direct_forms(form, ks, set())
        if form + "णे" in verbs:
            tails = {f for f in tails if not f[len(form):].startswith(VERB_LIKE_TAILS)}
        paradigms[form] = spelled(f for f in with_clitics(made | eyelash(tails)) if f in left)
    # Lazy greedy: a word's count only falls as others take its forms, so one popped with its count unchanged is the best left.
    chosen = {}
    heap = [(-math.fsum(left[f] for f in forms), word) for word, forms in paradigms.items()]
    heapq.heapify(heap)
    while heap:
        negative, word = heapq.heappop(heap)
        forms = paradigms[word] - claimed
        mass = math.fsum(left[f] for f in forms)
        if mass < -negative:
            paradigms[word] = forms
            if mass > 0:
                heapq.heappush(heap, (-mass, word))
            continue
        if word in verbs:
            stem = word[:-2]
            telling = {f for f in forms if telling_tail(f[len(stem):])}
            if len(telling) < INDUCED_FORMS or math.fsum(left[f] for f in telling) < INDUCED_VERB:
                continue
        elif word in claimed or mass < INDUCED_BARE or forms <= {word} and left[word] < INDUCED_LONE:
            continue
        claimed |= forms | {word}
        # An adjective in -ा is cited in its -े, as the pack has them (मोठे): one whose -ी and -े the corpus has a fourth as often
        # as its -ा, and its -े's cases (a feminine's oblique: शाळेत) less often than its -ी.
        base = word[:-1]
        if (word[-1] == "ा" and word not in verbs and left.get(base + "ी", 0) >= left.get(word, 0) / 4
                and left.get(base + "े", 0) >= left.get(word, 0) / 4
                and math.fsum(left.get(base + "े" + t, 0) for t in CASES) < left.get(base + "ी", 0)):
            word = base + "े"
        # One the corpus has in -ी three times as often as in -ा and -े is an adjective in -ी (नागरी, पाकिस्तानी).
        if word[-1] in "ाे" and word not in verbs and left.get(base + "ी", 0) > 3 * (left.get(base + "ा", 0) + left.get(base + "े", 0)):
            word = base + "ी"
        # A verb in -विणे is its -वणे's (पाठविणे, पाठवणे), and a few are others' spellings (INDUCED_SPELLINGS).
        if word in verbs and word.endswith("विणे"):
            word = word[:-4] + "वणे"
        word = INDUCED_SPELLINGS.get(word, word)
        # A noun's plural the pack's table lacks is the noun's (लढे of लढा, नद्या of नदी).
        if word not in verbs:
            word = next((w for w in (word[:-1] + "ा" if word[-1] == "े" else "", word[:-3] + "ी" if word.endswith("्या") else "")
                         if "noun" in KINDS.get(w, ())), word)
        chosen.setdefault(word, set()).update(forms)
    return chosen


# The endings a word found in the corpus (induce) may be another's form by, on a stem of that word (fold_into_higher): the
# cases and postpositions, and the words written on a genitive (समितीच्यावतीने, शहराच्यावेळी) or on a noun (नेतृत्वाखालील,
# अध्यक्षपदी, आठवडाभर, मोठ्याप्रमाणात) as one.
JOINED_TAILS = ["देखील", "वेळी", "प्रसंगी", "च्यावतीने", "च्यावतीनं", "वतीने", "च्यावेळी", "च्यादृष्टीने", "च्यासमवेत", "समवेत",
                "प्रकरणी", "प्रश्नी", "प्रमाणात",
                "पुरता", "पुरती", "पुरते", "पुरतं", "भर", "खालील", "खालून", "खालचा", "खालची", "खालचे", "खालच्या", "पदी", "लगत",
                "स्तरावर", "पातळीवर"]
# The genitives of a locative in -ी (वर्षीचे, कमालीचे), and the adjective in -ील of a place (समोरील, शेजारील).
LOCATIVE_GENITIVES = ["ीचा", "ीची", "ीचे", "ीच्या", "ीचं", "ीही", "ीच", "ील"]
NAME_FORM_TAILS = sorted({t for t in with_clitics(OBLIQUE_TAILS) if len(t) >= 2}, key=lambda t: (-len(t), t))
# An English plural on a loan (हॉटेल्स, पोस्टर्स).
FOLD_TAILS = sorted(set(with_clitics(OBLIQUE_TAILS)) | set(JOINED_TAILS) | set(LOCATIVE_GENITIVES) | {"्स"},
                    key=lambda t: (-len(t), t))
# A verb's first-person future (वाढवू, उद्भवू), which induce leaves out of a verb's forms (its imperative in -ा is often a
# noun: थांबा, ठेवा).
VERB_FOLD_TAILS = ("ू",)
# Of those, the ones too short or too common at a word's end to fold by on the word itself (संगत, मानस, सावंत): only on an
# oblique two of its forms show.
OBLIQUE_ONLY_TAILS = {"त", "स", "ं", "ंत", "ना", "नी", "शी"}
# The words written before another as one (त्याठिकाणी, अशाप्रकारचे, गेल्यावर्षी, अनेकवेळा): another word's oblique in -्या
# (not a word's own -्या: कन्यादान, विद्यामंदिर), or these.
JOINED_FIRST = {"या", "ह्या", "त्या", "ज्या", "अशा", "तशा", "कशा", "जशा", "अनेक", "प्रत्येक", "याच", "त्याच"}
# Spellings and forms of words fold_into_higher does not tell: word -> the word it is of.
HAND_FOLDS = {"संबध": "संबंध", "सबंध": "संबंध", "पारंपारिक": "पारंपरिक", "उन्ह": "ऊन", "बहुतांशी": "बहुतांश", "प्रवाशी": "प्रवासी",
              "मोठ्ठे": "मोठे", "उध्वस्त": "उद्ध्वस्त", "त्यांनतर": "त्यानंतर", "तांदळा": "तांदूळ", "स्वता": "स्वतः",
              "आत्तापर्यंत": "आतापर्यंत", "महत्वपूर्ण": "महत्त्वपूर्ण", "सबंधी": "संबंधी", "वषी": "वर्ष", "र्वष": "वर्ष",
              "करणो": "करणे", "रहिवाशी": "रहिवासी", "म्हंटल": "म्हणणे", "असतान": "असणे", "गव्हाचे": "गहू", "बसेसचे": "बस",
              "जिल्ह": "जिल्हा", "केल": "करणे", "थोड": "थोडे", "दोघींना": "दोघी", "अर्थिक": "आर्थिक", "म्हणले": "म्हणणे",
              "र्निबध": "निर्बंध", "माङो": "मी", "फेबुवारी": "फेब्रुवारी", "नुस्ते": "नुसते", "उद्धवस्त": "उद्ध्वस्त",
              "आपआपले": "आपापले", "उदघाटन": "उद्घाटन", "कुठलं": "कुठे", "फ्ल्यू": "फ्लू", "व्यावसाय": "व्यवसाय",
              "दुर्देवी": "दुर्दैवी", "पोहचू": "पोहोचणे", "थांबवा": "थांबवणे", "काढ": "काढणे", "महिती": "माहिती",
              "अमिष": "आमिष", "अहे": "असणे", "आह़े": "असणे", "आधिकारी": "अधिकारी", "सर्वागीण": "सर्वांगीण",
              "आंतराष्ट्रीय": "आंतरराष्ट्रीय", "प्रकिया": "प्रक्रिया", "उद्दिष्ट्य": "उद्दिष्ट", "आत्महत्त्या": "आत्महत्या",
              "पाहाणे": "पाहणे", "राहाणे": "राहणे", "यावषी": "वर्ष", "सदृश्य": "सदृश", "वगैरेंचे": "वगैरे",
              "बऱ्याचवेळा": "वेळ", "दहावीचे": "दहावी"}
# The words of count, time and manner written on the word before them as one (fold_into_higher: तीनवेळा, एकप्रकारचे).
JOINED_REST = ["प्रकारच्या", "प्रकारचे", "प्रकारची", "प्रकारचा", "प्रकारे", "वेळा", "वेळी", "वेळेस", "वेळ", "जण", "जणांनी", "जणांना",
               "काळ", "तास", "वर्षे"]
# The counts and quantities a time or count is written on (but the manner, प्रकारे, on any word): काहीवेळा, not कार्यकाळ.
COUNT_FIRST = {"एक", "एका", "एकाच", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ", "दहा", "काही", "कित्येक", "बऱ्याच",
               "अनेक", "प्रत्येक", "सर्व", "कमी", "जास्त", "थोडा", "थोडे", "खूप", "बहुतेक", "दर", "किती", "अधिक", "दोघे", "तिघे",
               "चौघे", "पुष्कळ", "बहुतांश"}
# Words of their own that fold_into_higher would take for others' forms.
INDUCED_OWN = {"उसने", "सत्याग्रह", "एकाएकी", "एके", "मार्गे", "रोखे", "म्हणी", "अज्ञात", "करोना"}
# A word in -ी is another's locative (क्षणी, निवासस्थानी, बालपणी) when the sentences have it after a genitive or a
# demonstrative LOCATIVE_AFTER of the times (त्या क्षणी, यांच्या निवासस्थानी); an adjective in -ी is not (लोखंडी पूल).
LOCATIVE_AFTER = 0.3
LOCATIVE_BEFORE = {"या", "ह्या", "त्या", "ज्या", "एका", "कोणत्या", "दुसऱ्या", "गेल्या", "पुढच्या", "मागच्या", "अशा", "त्याच", "याच",
                   "प्रत्येक", "दर", "पहिल्या", "शेवटच्या", "आपल्या", "माझ्या", "त्यांच्या", "यांच्या", "त्याच्या", "तिच्या"}
FOLDED = []
CONTEXT = {}


# Titles before a name (श्री, डॉ. as the sentences have them, without the dot).
TITLES = {"श्री", "डॉ", "प्रा", "सौ", "श्रीमती", "कु", "अॅड", "ऍड", "ॲड", "स्व", "पं", "मा", "कै", "मिस्टर", "मिसेस", "सर", "सेंट"}
# Words of Hindi that Marathi has not: a sentence with two of them is Hindi (a song, a quote), and a word the sentences have
# in Hindi ones HINDI_SHARE of the times is Hindi (में, हम, अच्छा).
HINDI_MARKS = {"है", "हैं", "में", "और", "नहीं", "यह", "था", "थी", "थे", "मैं", "को", "भी", "लिए", "गया", "गई", "रहा", "रही", "हुआ",
               "कहा", "किया", "अपने", "उन्होंने", "इस", "उस", "वह", "हम", "कोई", "कुछ", "साथ", "बहुत", "मेरा", "मेरी", "तुम"}
HINDI_SHARE = 0.5
# A word the corpus has that the sentences show after a title NAME_AFTER_TITLE of the times, or after a name NAME_AFTER of the
# times and before one less than NAME_BETWEEN (a surname: कोहली after विराट; not a title between names: पक्षप्रमुख), is a
# name.
NAME_AFTER_TITLE = 0.2
NAME_AFTER = 0.4
NAME_BETWEEN = 0.2
# The English letters' names as Marathi writes them: a word that is two or more of them (जीएसटी, आयटी, सीईओ), or one of these
# alone, with or without a case (बीएसईचा), is an abbreviation.
LETTER_NAMES = ["ए", "बी", "सी", "डी", "ई", "एफ", "जी", "एच", "आय", "आई", "जे", "के", "एल", "एम", "एन", "ओ", "पी", "क्यू", "आर",
                "एस", "टी", "यू", "यु", "व्ही", "वी", "डब्ल्यू", "डब्लू", "एक्स", "वाय", "झेड", "जेड", "इ"]
LONE_LETTERS = {"एच", "एफ", "एल", "एम", "एन", "क्यू", "डब्ल्यू", "डब्लू", "एक्स", "झेड", "जेड", "व्ही", "आर", "एस", "डी", "बी",
                "सी", "टी", "पी", "जे"}
# An English word written in Devanagari (ओपन, सेंट, फ्रॉम, सिव्हिल) the corpus has mostly in English names and phrases (फ्रेंच
# ओपन, सेंट झेविअर्स, सिव्हिल हॉस्पिटल): one that sounds as a word of the English list (en.tsv, by the English dictionary's
# pronunciations), written bare ENGLISH_BARE of the times, and beside another such word ENGLISH_BESIDE of the times. A short
# one (three sounds) needs a letter of English loans (ऑ, ॅ, ट, ड, फ, व्ह: जेट, डे, आर्ट).
ENGLISH_BARE = 0.8
ENGLISH_BESIDE = 0.5
ENGLISH_SEEN = 3e-8
ENGLISH_LETTERS = re.compile("[ॅॉऑॲऍटडफ]|व्ह")
# Nor is Marathi to use one (स्पीड, आयडिया, टार्गेट, कमेंट, फेस्टिव्हल) that a word of the pack glossed so in its first two
# senses is at least as common as (ENGLISH_EQUIVALENT: वेग, कल्पना, लक्ष्य, प्रतिक्रिया, उत्सव), nor one the sentences have
# beside another English word the pack lacks ENGLISH_AMONG of the times (गॅलरी after आर्ट, सिस्टम after ऑपरेटिंग, डिस्टन्सिंग
# after सोशल). The loans it has no word as common for are its words (ट्रॅक्टर, बल्ब, सिगारेट, फर्निचर, पासवर्ड, टेलिफोन). Not a
# word with a letter English is not written with (NATIVE_LETTERS: खाण, शिक्षा), nor the Marathi words that sound as English
# ones (LOOKALIKES: अटक as attack, सेवन as seven, वाली as valley), nor the loans the writers teach though Marathi has a word as
# common (ENGLISH_OWN).
ENGLISH_EQUIVALENT = 1.0
ENGLISH_AMONG = 0.4
NATIVE_LETTERS = re.compile("[ळणषृऋञङखघछठढधभः]|क्ष|ज्ञ")
ENGLISH_OWN = {"केबल", "ड्रेस", "रेस्टॉरंट", "कंटेनर", "कॉन्स्टेबल", "टूर", "प्रमोशन"}
LOOKALIKES = set("""
अटक अग्नी आगरी आटा उकार कंस कमान कोलाम चट्टा टांग टाच टेक डाक नवल पट पाट पेट फुली फेड फेरी फोल बंड मानक मानी माड मारक
रोट वंश वरी वर्दी वाली सदन सफर सांग सेवन सोड
""".split())
EN_LIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "feature", "frequency", "src", "commonMain",
                       "composeResources", "files", "frequency", "en.tsv")
# English sounds as Marathi writes them (t, d as ट, ड; θ, ð as थ, द): R an r a non-rhotic transcription leaves out (ɑː), F a
# final schwa (-a or -er), S another schwa (any vowel or none), A ɑ or ɒ (आ or ऑ: कमेंट), I ɪ (इ or ए: टार्गेट, पॅसेंजर), Y
# ɪə (-िया: आयडिया), E eə (-ेअर: केअर), Z z (ज or झ: युजर).
IPA_SOUNDS = sorted([
    ("tʃ", "c"), ("dʒ", "j"), ("eɪ", "e"), ("aɪ", "ay"), ("aʊ", "au"), ("ɔɪ", "oy"), ("oʊ", "o"), ("əʊ", "o"), ("ɪə", "Y"),
    ("eə", "E"), ("ɛə", "E"), ("ʊə", "u"), ("ɑː", "aR"), ("ɔː", "oR"), ("ɜː", "aR"), ("ŋɡ", "ng"), ("ŋk", "nk"), ("ŋ", "ng"),
    ("ə", "F"), ("ʌ", "a"), ("ɐ", "a"), ("ɑ", "A"), ("æ", "a"), ("ɜ", "a"), ("ɚ", "ar"), ("ɝ", "ar"), ("a", "a"), ("ɒ", "A"),
    ("ɔ", "o"), ("o", "o"), ("e", "e"), ("ɛ", "e"), ("ɪ", "I"), ("i", "i"), ("ɨ", "i"), ("ʊ", "u"), ("u", "u"), ("ɵ", "o"),
    ("θ", "θ"), ("ð", "ð"), ("ʃ", "s"), ("ʒ", "j"), ("ɡ", "g"), ("g", "g"), ("k", "k"), ("x", "k"), ("t", "T"), ("ɾ", "T"),
    ("d", "D"), ("n", "n"), ("m", "m"), ("p", "p"), ("b", "b"), ("f", "f"), ("v", "v"), ("w", "v"), ("j", "y"), ("s", "s"),
    ("z", "Z"), ("l", "l"), ("ɫ", "l"), ("ɹ", "r"), ("r", "r"), ("ɻ", "r"), ("h", "h"), ("ç", "s")], key=lambda p: -len(p[0]))
SOUND_CHOICES = {"R": ("", "r"), "F": ("a", "ar"), "A": ("a", "o"), "S": ("a", "i", "e", "o", "u", ""), "I": ("i", "e"),
                 "Y": ("iy", "iya"), "E": ("e", "ea", "ear", "er"), "Z": ("z", "j")}
MARATHI_SOUNDS = {ch: sound for letters, sound in [
    ("क", "k"), ("ख", "kh"), ("ग", "g"), ("घ", "gh"), ("च", "c"), ("छ", "ch"), ("ज", "j"), ("झ", "z"), ("ट", "T"), ("ठ", "Th"),
    ("ड", "D"), ("ढ", "Dh"), ("त", "t"), ("थ", "θ"), ("द", "ð"), ("ध", "dh"), ("नणञङ", "n"), ("प", "p"), ("फ", "f"), ("ब", "b"),
    ("भ", "bh"), ("म", "m"), ("य", "y"), ("रऱ", "r"), ("लळ", "l"), ("व", "v"), ("शषस", "s"), ("ह", "h")] for ch in letters}
MARATHI_SIGN_SOUNDS = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "ay", "ो": "o", "ौ": "au", "ॅ": "a", "ॉ": "o",
                       "ृ": "ru"}
# The anusvara is m before p, b and m (चेंबर, चॅम्पियन), n elsewhere (N).
MARATHI_VOWEL_SOUNDS = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "ay", "ओ": "o", "औ": "au",
                        "ऑ": "o", "ॲ": "a", "ऍ": "a", "ं": "N", "ँ": "N"}
DROPPED_WORDS = []


def squashed(sounds):
    """[sounds] with doubled ones single, i before a vowel as y (पियन, piən) and y after c and j left out (म्युच्युअल)."""
    sounds = re.sub(r"(.)\1+", r"\1", sounds).replace("iy", "y")
    sounds = re.sub("i(?=[aeou])", "y", sounds).replace("cy", "c").replace("jy", "j")
    return re.sub(r"(.)\1+", r"\1", sounds)


def ipa_sounds(ipa):
    """The ways Marathi may write a word pronounced [ipa] (the English dictionary's), as sounds (MARATHI_SOUNDS)."""
    out = set()
    for one in re.split("[,;]", ipa):
        one = one.strip().strip("/[]")
        for variant in {re.sub(r"\(([^)]*)\)", r"\1", one), re.sub(r"\([^)]*\)", "", one)}:
            variant = unicodedata.normalize("NFD", variant)
            variant = unicodedata.normalize("NFC", re.sub("[ˈˌ.ˑ̯̩̃͡‿ ʰ]", "", variant))
            sounds, i = "", 0
            while i < len(variant):
                for ipa_sound, sound in IPA_SOUNDS:
                    if variant.startswith(ipa_sound, i):
                        sounds += sound
                        i += len(ipa_sound)
                        break
                else:
                    i += 1
            sounds = sounds[:-1].replace("F", "S") + sounds[-1:]
            parts = [p for p in re.split("([RFASIYEZ])", sounds) if p]
            if len(parts) > 12:
                continue
            for combo in itertools.islice(itertools.product(*[SOUND_CHOICES.get(p, (p,)) for p in parts]), 256):
                out.add(squashed("".join(combo)))
    return out - {""}


def marathi_sounds(word):
    """How [word] sounds, as ipa_sounds has English (व्ह as v; each inherent a between consonants also left out: हिटलर; इ
    and ई after a vowel as y: लाईव्ह, ऑईल)."""
    word = unicodedata.normalize("NFC", word.replace("़", "")).replace("व्ह", "व")
    spots = [i for i in range(1, len(word) - 1) if word[i] in MARATHI_SOUNDS and word[i + 1] in MARATHI_SOUNDS]
    out = set()
    for drop in itertools.product((False, True), repeat=min(len(spots), 4)):
        letters = list(word)
        for i, d in zip(spots, drop):
            if d:
                letters[i] += "्"
        spelled, sounds, i = "".join(letters), "", 0
        while i < len(spelled):
            ch, after = spelled[i], spelled[i + 1] if i + 1 < len(spelled) else ""
            if ch in MARATHI_SOUNDS:
                sounds += MARATHI_SOUNDS[ch]
                if after == "्":
                    i += 1
                elif after and after in MARATHI_SIGN_SOUNDS:
                    sounds += MARATHI_SIGN_SOUNDS[after]
                    i += 1
                elif after:
                    sounds += "a"
            elif ch in MARATHI_VOWEL_SOUNDS:
                sounds += "y" if ch in "इई" and sounds[-1:] in ("a", "e", "o", "u") else MARATHI_VOWEL_SOUNDS[ch]
            i += 1
        out.add(squashed(re.sub("N(?=[pbm])", "m", sounds).replace("N", "n")))
    return out


def english_sounds(dictionaries):
    """The words of the English list by their sounds (ipa_sounds), as the English dictionary pronounces them."""
    with open(EN_LIST, encoding="utf-8") as f:
        common = {line.split("\t")[0] for line in f if not line.startswith("#")}
    common = {w for w in common if re.fullmatch("[a-z]+", w)}
    db = sqlite3.connect(os.path.join(dictionaries, "en-en.sqlite"))
    out = defaultdict(set)
    for word, ipa in db.execute("SELECT word_lc, ipa FROM entries WHERE ipa != ''"):
        if word in common:
            for sound in ipa_sounds(ipa):
                out[sound].add(word)
    return out


# An English plural or gerund as Marathi writes it on the word (युजर्स, चॅम्पियन्स, ड्रग्ज; नेटवर्किंग).
ENGLISH_ENDINGS = {"्स": ("s", "z"), "्ज": ("j",), "िंग": ("ing",), "ींग": ("ing",)}


def english_words(word, by_sound):
    """The words of the English list [word] sounds as ([by_sound]: english_sounds), or as their plural or gerund."""
    out = set()
    tails = next((t for end, t in ENGLISH_ENDINGS.items() if word.endswith(end)), ())
    for sounds in marathi_sounds(word):
        out |= by_sound.get(sounds, set())
        for tail in tails:
            if sounds.endswith(tail) and len(sounds) - len(tail) >= 3:
                out |= by_sound.get(sounds[:-len(tail)], set())
    return out


def pack_glosses(dictionaries):
    """The pack's words by the English words their first two senses are glossed with (वेग: speed; कल्पना: idea)."""
    db = sqlite3.connect(os.path.join(dictionaries, "mr-en.sqlite"))
    out = defaultdict(set)
    for word, senses in db.execute("SELECT word_lc, senses FROM entries WHERE pos != 'name'"):
        for sense in json.loads(senses)[:2]:
            for gloss in sense.get("glosses", []):
                for item in re.split("[,;]", re.sub(r"\([^)]*\)", "", gloss)):
                    item = re.sub("^(to|a|an|the) ", "", item.strip().lower())
                    if re.fullmatch("[a-z]+", item):
                        out[item].add(word)
    return out


def abbreviation(word):
    """Whether [word] is English letters' names (LETTER_NAMES), with or without a case (बीएसईचा)."""
    def letters(rest):
        if not rest:
            return 0
        counts = [1 + n for name in LETTER_NAMES if rest.startswith(name) for n in [letters(rest[len(name):])] if n >= 0]
        return max(counts, default=-1)
    for tail in [""] + FOLD_TAILS:
        rest = word[:-len(tail)] if tail else word
        if word.endswith(tail) and rest:
            n = letters(rest)
            if n >= 2 or n == 1 and rest in LONE_LETTERS:
                return True
    return False


def drop_noise(scores, forms, induced, context, english, names, glossed=None):
    """
    Leaves out the words found in the corpus ([induced]) that are no Marathi words: abbreviations, Hindi, English (see
    ENGLISH_BARE and ENGLISH_EQUIVALENT: [english] has the English words each sounds as, [glossed] the pack's words by their
    English glosses), names the sentences show after titles and names, and the forms of names (साताऱ्यात, कोल्हापुरात).
    """
    glossed = glossed or {}
    seen = context["seen"]
    for word in sorted(induced & set(scores)):
        n = seen.get(word, 0) or 1
        bare = sum(forms[word].get(f, 0.0) for f in with_clitics({word})) / scores[word] if scores[word] else 1.0
        sounds = marathi_sounds(word)
        why = None
        if word in INDUCED_OWN:
            continue
        loan = None
        if (word in english and word not in ENGLISH_OWN and word not in LOOKALIKES and not NATIVE_LETTERS.search(word)
                and (max(map(len, sounds)) > 3 or ENGLISH_LETTERS.search(word))):
            native = max((w for e in english[word] for w in glossed.get(e, ()) if w != word and w in scores),
                         key=lambda w: (scores[w], w), default=None)
            if native and scores[native] >= ENGLISH_EQUIVALENT * scores[word]:
                loan = "English, Marathi has " + native
            elif context["beside_foreign"].get(word, 0) >= ENGLISH_AMONG * n:
                loan = "English among English"
        if abbreviation(word):
            why = "abbreviation"
        elif word in HINDI_MARKS or context["hindi"].get(word, 0) >= HINDI_SHARE * n:
            why = "Hindi"
        elif (word in english and bare >= ENGLISH_BARE and context["beside_english"].get(word, 0) >= ENGLISH_BESIDE * n
              and (max(map(len, sounds)) > 3 or ENGLISH_LETTERS.search(word))):
            why = "English"
        elif loan:
            why = loan
        elif context["after_title"].get(word, 0) >= NAME_AFTER_TITLE * n:
            why = "name after a title"
        elif context["after_name"].get(word, 0) >= NAME_AFTER * n and context["before_name"].get(word, 0) < NAME_BETWEEN * n:
            why = "name after a name"
        if why:
            DROPPED_WORDS.append((word, why))
            del scores[word], forms[word]
    # A name's forms, but for those the corpus has more often than the name (आढावा, संत, लस), the name in any spelling.
    names = set(names) | {w for w, why in DROPPED_WORDS if why.startswith("name")}
    written = defaultdict(float)
    for form, n in COUNTS.items():
        key = slipped(form)
        written[key] = max(written[key], n)
    spelled_names = defaultdict(float)
    for name in names:
        if len(name) >= 3:
            for form in eyelash(name_forms(name)):
                key = slipped(form)
                spelled_names[key] = max(spelled_names[key], written[slipped(name)])
    # And a name's case or postposition of two letters or more however common (स्पेनच्या, सर्बियाचा, शिवरायांचा), also on its
    # honorific in -जी (गांधीजींनी).
    stem_names = {}
    for name in names:
        if len(name) >= 3 and name not in KINDS and name not in NOT_WORDS:
            for stem in name_stems(name) | {name + "जीं"}:
                stem_names.setdefault(slipped(stem), name)
    for word in sorted(induced & set(scores)):
        if word in INDUCED_OWN:
            continue
        if COUNTS.get(word, 0.0) <= spelled_names.get(slipped(word), -1.0):
            DROPPED_WORDS.append((word, "a name's form"))
            del scores[word], forms[word]
        elif any(word.endswith(tail) and slipped(word[:-len(tail)]) in stem_names for tail in NAME_FORM_TAILS):
            DROPPED_WORDS.append((word, "a name's case"))
            del scores[word], forms[word]


def corpus_context(corpora, wanted, names, english, foreign=frozenset()):
    """
    For each word [wanted], how often the sentences have it: in all; after a genitive or demonstrative (LOCATIVE_BEFORE);
    after a title (TITLES), after or before one of [names]; beside one of [english], and of those of them the pack lacks
    ([foreign]); and in a Hindi sentence (HINDI_MARKS).
    """
    keys = ("seen", "after_genitive", "after_title", "after_name", "before_name", "beside_english", "beside_foreign", "hindi")
    out = {key: Counter() for key in keys}
    for words in sentences(corpora):
        hindi = len(HINDI_MARKS.intersection(words)) >= 2
        for i, word in enumerate(words):
            if word not in wanted:
                continue
            before, after = words[i - 1] if i else "", words[i + 1] if i + 1 < len(words) else ""
            out["seen"][word] += 1
            out["after_genitive"][word] += before in LOCATIVE_BEFORE or before.endswith("च्या")
            out["after_title"][word] += before in TITLES
            out["after_name"][word] += before in names
            out["before_name"][word] += after in names
            out["beside_english"][word] += before in english or after in english
            out["beside_foreign"][word] += before in foreign or after in foreign
            out["hindi"][word] += hindi
    return out


def fold_into_higher(scores, forms, induced, context):
    """
    A word found in the corpus ([induced]) that is a commoner word's form goes to that word, its forms with it: another
    spelling of its form (slipped: पुराचे of पूर, उर्जा of ऊर्जा, राबवित of राबवणे), a case, postposition or word written as
    one on its stem (हजारचे, नेतृत्वाखालील, वर्षीचे, समितीच्यावतीने), its locative in -ी (क्षणी), or its form written
    after another word as one (त्याठिकाणी, गेल्यावर्षी).
    """
    order = sorted(scores, key=lambda w: (-scores[w], w))
    position = {w: i for i, w in enumerate(order)}
    holder, stem_of = {}, {}
    for word in order:
        verb = word.endswith("णे")
        shown = defaultdict(set)
        for form in list(forms[word]) + [word]:
            holder.setdefault(slipped(form), word)
            for tail in STEM_SHOWING:
                stem = form[:-len(tail)]
                if form.endswith(tail) and len(stem) >= 2 and (not verb or stem.endswith("ण्या")):
                    shown[slipped(stem)].add(tail)
        for stem, tails in shown.items():
            if len(tails) >= 2:
                stem_of.setdefault(stem, (word, True))
        if not verb:
            # The obliques its ending gives it (पिढ्यां- of पिढी, बायकां-), the forms the corpus has or not, and with a long
            # vowel before its last consonant left out (तारखे- of तारीख, जोखमी- of जोखीम).
            for stems, _ in noun_classes(word):
                for stem in stems:
                    stem_of.setdefault(slipped(stem), (word, True))
            if len(word) > 3 and not vowel_final(word) and word[-2] in "ीिूु":
                for end in ("े", "ी", "ा", "ां"):
                    stem_of.setdefault(slipped(word[:-2] + word[-1] + end), (word, True))
            stem_of.setdefault(slipped(word), (word, False))
    FOLDED.clear()
    # The words folded so far, to the word each went to: a word written on one of them goes where it went (ज्याप्रकारे with
    # प्रकारे to प्रकार).
    moved = {}

    def resolved(other):
        while other in moved:
            other = moved[other]
        return other

    for word in order:
        if word not in induced or word not in scores or word in INDUCED_OWN:
            continue

        def higher(other):
            other = resolved(other)
            return other is not None and other != word and other in scores and position[other] < position[word]

        target, why = holder.get(slipped(word)), "spelling"
        if word in HAND_FOLDS and resolved(HAND_FOLDS[word]) in scores:
            target, why = HAND_FOLDS[word], "by hand"
        elif word in HAND_FOLDS:
            # A form of a word the list lacks (फटकावला of फटकावणे) is listed as the word.
            base = HAND_FOLDS[word]
            scores[base], forms[base] = scores.pop(word), forms.pop(word)
            position[base], moved[word] = position[word], base
            FOLDED.append((word, base, "renamed by hand"))
            continue
        elif not higher(target):
            # The longest stem of a commoner word it is that word's ending on (वृद्धी-चे, not वृद्ध-ीचे).
            target, best = None, 0
            for tail in FOLD_TAILS:
                stem = word[:-len(tail)]
                if not word.endswith(tail) or len(stem) < 3 or len(stem) <= best:
                    continue
                other, oblique = stem_of.get(slipped(stem), (None, False))
                if higher(other) and (oblique or tail not in OBLIQUE_ONLY_TAILS):
                    target, why, best = other, "ending " + tail, len(stem)
        if not target and word.endswith(VERB_FOLD_TAILS) and higher(word[:-1] + "णे"):
            target, why = word[:-1] + "णे", "verb"
        # A plural (ओढे of ओढा, नियुक्त्या of नियुक्ती, पोती of पोते, कलमे of कलम) or a spoken neuter (डोकं of डोके).
        for tail, single in (("े", "ा"), ("्या", "ी"), ("ी", "े"), ("े", ""), ("ं", "े")):
            if (not target and word.endswith(tail) and len(word) > len(tail) + 1 and higher(word[:-len(tail)] + single)
                    and not (word[:-len(tail)] + single).endswith("णे")):
                target, why = word[:-len(tail)] + single, "plural"
        if not target and word[-1] == "ी" and len(word) > 3:
            other, _ = stem_of.get(slipped(word[:-1]), (None, False))
            seen = context["seen"].get(word, 0)
            if higher(other) and seen and context["after_genitive"].get(word, 0) >= LOCATIVE_AFTER * seen:
                target, why = other, "locative"
        if not target:
            for cut in range(2, len(word) - 2):
                first, rest = word[:cut], word[cut:]
                owner = holder.get(slipped(first))
                if first in JOINED_FIRST or first.endswith("\u094dया") and higher(owner) and owner != first:
                    other = holder.get(slipped(rest))
                    if higher(other) and len(rest) >= 3:
                        target, why = other, "joined " + first
                        break
        # A count or manner written on the word before it (तीनवेळा, काहीकाळ, प्रत्येकजण; योग्यप्रकारे), a word written twice
        # with -त- (जास्तीतजास्त, कमीतकमी) and देखील written on a form (असतानादेखील): the word after it, the word, the form's.
        if not target:
            for rest in JOINED_REST:
                first = word[:-len(rest)]
                if (word.endswith(rest) and len(first) >= 2 and higher(holder.get(slipped(first)))
                        and (first in COUNT_FIRST or rest.startswith("प्रकार")) and higher(holder.get(slipped(rest)))):
                    target, why = holder[slipped(rest)], "joined after " + first
                    break
        if not target:
            half = next((word[:i] for i in range(2, len(word) // 2) if word == word[:i] + "त" + word[:i]), None)
            if half and higher(holder.get(slipped(half))):
                target, why = holder[slipped(half)], "twice"
        if not target and word.endswith("देखील") and higher(holder.get(slipped(word[:-5]))):
            target, why = holder[slipped(word[:-5])], "देखील"
        # Or it is a word the corpus has mostly in one case named by it (घटनास्थळाचा): named by its stem.
        if not target:
            for tail in ("ाचा", "ाची", "ाचे", "ाच्या", "ाला", "ाने", "ातील", "ावर", "ाकडे", "ासाठी"):
                base = word[:-len(tail)]
                if (word.endswith(tail) and len(base) >= 3 and not vowel_final(base) and base not in KINDS
                        and slipped(base) not in holder and COUNTS.get(base, 0.0) >= 0.1 * COUNTS.get(word, 0.0)):
                    if base in scores and base != word:
                        target, why = base, "named"
                    elif COUNTS.get(base, 0.0) > 0 and base not in scores:
                        scores[base], forms[base] = scores.pop(word), forms.pop(word)
                        position[base], moved[word] = position[word], base
                        FOLDED.append((word, base, "renamed"))
                    break
        if target:
            target = resolved(target)
            moved[word] = target
            FOLDED.append((word, target, why))
            scores[target] += scores.pop(word)
            for form, n in forms.pop(word).items():
                forms[target][form] = forms[target].get(form, 0.0) + n


def build(found, size, label, corpora=()):
    """The list: the pack's words and those the corpus shows (induce), by their forms' counts in [found]."""
    dictionaries = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dictionaries")
    PRONOUN_FORMS.clear()
    PRONOUN_FORMS.update(pronoun_forms())
    kinds, table, names = lexicon(dictionaries)
    counts = defaultdict(float)
    weights = {name: SOURCE_WEIGHTS.get(name, 1.0) for name, _, _ in found}
    whole_weight = sum(weights.values())
    for name, source, _ in found:
        total = sum(source.values())
        for form, n in source.items():
            form = marathi_fold(form)
            if LETTERS.fullmatch(form) and not JOINER.search(form):
                counts[form] += n / total * weights[name] / whole_weight

    COUNTS.clear()
    COUNTS.update(counts)
    KINDS.clear()
    KINDS.update(kinds)
    table_of = defaultdict(set)
    for form, lemmas in table.items():
        for lemma in lemmas:
            table_of[lemma].add(form)
    PRIMARY_OBLIQUES.clear()
    PRIMARY_OBLIQUES.update(primary_obliques(kinds, table_of))
    STEM_NOUNS.clear()
    for word, ks in kinds.items():
        if "noun" in ks:
            for stem in table_obliques(table_of.get(word, ())) | {s for stems, _ in noun_classes(word) for s in stems}:
                STEM_NOUNS.setdefault(stem, set()).add(word)
    # A verb's forms (its table's and the rules') and a noun's, adjective's or pronoun's, apart: form -> words.
    verbal, nominal = defaultdict(set), defaultdict(set)
    # A noun's forms on its direct form (direct_forms) and on the obliques its table lacks (retabled_forms): its only when no
    # other word has the form.
    direct = defaultdict(set)
    # Of a verb's forms, the ones its table has and its participles (बिघडलेले, धावणारा): the only ones a word of its own
    # spelled the same may be (केलं "banana" is करणे's केलं; खाते "account" is no form of खाणे, nor देवी "goddess" of देणे).
    attested = defaultdict(set)

    def add(word, as_word, ks):
        made = word_forms(word, ks, table_of if word == as_word else {})
        verb_made = eyelash(verb_forms(word, table_of.get(word, set()) if word == as_word else set())) if "verb" in ks else set()
        for form in with_clitics(made | {word}):
            if form in counts and form != as_word:
                if form in verb_made or (form[:-1] in verb_made and form.endswith(("च", "ी"))):
                    verbal[form].add(as_word)
                    if form in table_of.get(as_word, ()) or PARTICIPLE.search(form):
                        attested[form].add(as_word)
                else:
                    nominal[form].add(as_word)
        made = with_clitics(made | {word})
        own_table = table_of.get(word, set()) if word == as_word else set()
        for form in with_clitics(eyelash(direct_forms(word, ks, own_table) | retabled_forms(word, ks, own_table))):
            if form in counts and form != as_word and form not in made:
                direct[form].add(as_word)

    for word, ks in kinds.items():
        add(word, word, ks)
    for variant, word in list(SPELLINGS.items()) + list(VI_SPELLINGS.items()):
        if word in kinds and variant != word:
            add(variant, word, kinds[word])
            if variant in counts:
                nominal[variant].add(word)

    def candidates(form):
        """(the word the form is itself, or None; the other words it is a form of)."""
        if form in MARATHI_FORMS:
            return None, {MARATHI_FORMS[form]}
        if form in PRONOUN_FORMS:
            return None, {PRONOUN_FORMS[form]}
        if form in NOT_WORDS or form in names and not table.get(form):
            return None, set()
        own = form if form in kinds else None
        if own in KEEP:
            return own, set()
        for base in unclitic(form) if not own else ():
            if base in MARATHI_FORMS:
                return None, {MARATHI_FORMS[base]}
        verbs = verbal.get(form, set()) - {form}
        if own:
            return own, attested.get(form, set()) - {form}
        nouns = nominal.get(form, set()) - {form}
        if nouns:
            fewest = min(tail_cost(w, form) for w in nouns)
            nouns = {w for w in nouns if tail_cost(w, form) == fewest}
            # Of those, the longest (मुलीला is मुलगी's, not मुल's).
            longest = max(len(w) for w in nouns)
            nouns = {w for w in nouns if len(w) == longest}
            # A verb's form is no short noun with a postposition on it.
            if verbs and fewest == 2:
                nouns = set()
        others = verbs | nouns
        if not others:
            for base in unclitic(form):
                if base in kinds:
                    return None, {base}
            others = direct.get(form, set())
            if others:
                longest = max(len(w) for w in others)
                others = {w for w in others if len(w) == longest}
        return own, others

    found_heads = {form: candidates(form) for form in counts}
    # A form no word explains is a slip or another spelling (slipped) of a form spelled with the other i or u (करुन of
    # करून, सुरु of सुरू) or so that is written at least as often, or is of a word written more often than it, and goes
    # where that goes (गरिबांना of गरीब, पुराचे of पूर).
    spelled = defaultdict(list)
    written = defaultdict(float)
    for form, (own, others) in found_heads.items():
        if own or others:
            spelled[slipped(form)].append(form)
            for head in others or {own}:
                written[head] += counts[form]
    for form, (own, others) in list(found_heads.items()):
        if not own and not others and form not in NOT_WORDS and form not in names:
            right = [f for f in spelled.get(slipped(form), ()) if counts[f] >= counts[form]
                     or any(written[h] > counts[form] for h in found_heads[f][1] or {found_heads[f][0]})]
            heads = {h for f in right for h in found_heads[f][1] or {found_heads[f][0]}}
            if heads:
                found_heads[form] = (None, heads)
    # How common each word is by its forms of no other word.
    alone = defaultdict(float)
    for form, (own, others) in found_heads.items():
        heads = ({own} if own else set()) | others
        if len(heads) == 1:
            alone[next(iter(heads))] += counts[form]
    scores = defaultdict(float)
    forms = defaultdict(dict)
    unexplained = {}
    for form, share in counts.items():
        own, others = found_heads[form]
        if own and others and max(alone.get(o, 0.0) for o in others) <= share:
            heads = {own}
        else:
            heads = others or ({own} if own else set())
        if not heads:
            unexplained[form] = share
            continue
        weights_here = {h: alone.get(h, 0.0) for h in heads}
        whole = sum(weights_here.values())
        for head in heads:
            part = weights_here[head] / whole if whole else 1 / len(heads)
            if part <= 0:
                continue
            scores[head] += share * part
            forms[head][form] = forms[head].get(form, 0.0) + share * part

    wanted = {f for f, n in unexplained.items() if n >= INDUCED_BARE}
    claimers = names | NOT_WORDS | INDUCED_NOT_WORDS | corpus_names(corpora, wanted)
    induced = induce(unexplained, claimers)
    for word, made in induced.items():
        for form in sorted(made):
            scores[word] += counts[form]
            forms[word][form] = forms[word].get(form, 0.0) + counts[form]
    found_words = set(induced) - set(kinds)
    by_sound = english_sounds(dictionaries)
    english = {form: words for form, n in counts.items() if n >= ENGLISH_SEEN for words in [english_words(form, by_sound)] if words}
    held = {form for word in kinds if word in forms for form in forms[word]}
    foreign = {form for form in english if form not in kinds and form not in held}
    context = corpus_context(corpora, found_words, claimers, english, foreign)
    CONTEXT.clear()
    CONTEXT.update(context)
    DROPPED_WORDS.clear()
    drop_noise(scores, forms, found_words, context, english, claimers, pack_glosses(dictionaries))
    fold_into_higher(scores, forms, found_words, context)

    ranked = sorted(scores, key=lambda w: (-scores[w], w))[:size]
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        listed = sorted(forms[word], key=lambda f: (-forms[word][f], f))[:FORMS_LISTED]
        if word not in listed:
            listed = [word] + listed[:FORMS_LISTED - 1]
        lines.append(word + "\t" + " ".join(listed))
    return "\n".join(lines) + "\n", label


# The endings that go on a word's oblique (घरा-ला, शाळे-त, पिल्ला-चे): two of them on a stem in a word's listed forms show
# the stem (checker_stems).
STEM_SHOWING = ("ला", "ने", "चा", "ची", "चे", "च्या", "चं", "त", "ना", "नी", "शी", "स", "साठी", "वर", "मध्ये", "कडे", "पासून")
CHECKER_TAILS = sorted(set(with_clitics(OBLIQUE_TAILS)), key=lambda t: (-len(t), t))


def checker_stems(words):
    """
    For check_course: the stems the list's words take the cases and postpositions on, as each one's listed forms show with
    two endings of STEM_SHOWING (पिल्लाला, पिल्लाचे: पिल्ला-), and a consonant-final noun's own (ड्रॅगन-): stem -> its word.
    Not a verb's but on its infinitive (करण्या-), and not a stem two words show.
    """
    shown = defaultdict(lambda: defaultdict(set))
    for key, (_, _, forms) in words.items():
        verb = key.endswith("णे")
        for form in set(forms) | {key}:
            for tail in STEM_SHOWING:
                stem = form[:-len(tail)]
                if form.endswith(tail) and len(stem) >= 2 and (not verb or stem.endswith("ण्या")):
                    shown[stem][key].add(tail)
    out = {}
    for stem, by in shown.items():
        keys = [key for key, tails in by.items() if len(tails) >= 2]
        if len(keys) == 1:
            out[stem] = keys[0]
    for key in words:
        if len(key) >= 3 and not vowel_final(key) and not key.endswith("णे"):
            out.setdefault(key, key)
    return out


def checker_word(token, stems):
    """A word the list lacks read as a listed word's stem (checker_stems) with a case, postposition or clitic (पिल्लाबद्दल,
    गल्लीतल्या, ड्रॅगनला), or None."""
    for tail in CHECKER_TAILS:
        if token.endswith(tail) and token[:-len(tail)] in stems:
            return stems[token[:-len(tail)]]
    return None
