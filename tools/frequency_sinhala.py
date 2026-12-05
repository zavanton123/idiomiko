"""
Sinhala for tools/build_dictionary.py, tools/build_frequency_list.py (--language si) and tools/check_course.py.

Spelling. A word is the Sinhala block's letters, vowel signs and al-lakuna, in NFC (ො as ෙ + ා composed), as the reader reads
it (its wordCharacters: the block and the joiner). The zero-width joiner after al-lakuna writes a conjunct (ශ්‍රී, ප්‍රශ්නය,
අවශ්‍ය, ක්‍ෂ) and belongs to the word; a joiner anywhere else (ශ‍්‍රී, ‍මේ) is a typing slip, and a corpus form with one is no
word. The non-joiner, which some sites write after al-lakuna (දක්‌වා, ක්‌), changes nothing to how a word looks: the reader
drops it (its characterSubstitutions), and so does everything here.

Words. The English Wiktionary has about 1,200 Sinhala entries, nearly without forms, so the pack adds the Sinhala words of
the Sinhala-English parallel word dictionary (kasunw22/sinhala-para-dict, MIT), each glossed with the English words it is
paired with that are English words (the English list's or the en-ru pack's).

The list. Sinhala writes a noun's cases, its indefinite and plural, and the clitics -ත් "also", -ද (question), -ම, -යි on
it (පොතට, පොතක්, පොත්වලින්, ළමයාගේ, ළමයෙක්, ගෙදරත්), and a verb's tenses (බලනවා, බැලුවා, බලන්න, බලමින්). A corpus form
is counted for the words it is a form of: by hand (SINHALA_FORMS: pronouns, the common verbs' irregular forms, the
literary language's auxiliaries), by the rules below, or as itself. A Wiktionary word or one of SINHALA_WORDS is a word
of its own and keeps its count; a word only the parallel dictionary has (which pairs forms too: නිවසට "house") is a word
only when no rule makes it a form of another.
"""
import json
import os
import re
import sqlite3
import unicodedata
from collections import defaultdict

ZWJ = "‍"
ZWNJ = "‌"
AL_LAKUNA = "්"
# The block's signs, vowels, consonants, al-lakuna and vowel signs, without the Lith digits and the kunddaliya; and the joiner.
LETTERS = re.compile("[ඁ-෥ෲෳ‍]+")
STRAY_JOINER = re.compile("(?<!්)‍|‍$")
VOWEL_SIGNS = set("ාැෑිීුූෘෙේෛොෝෞෟෲෳ")
VOWELS = {chr(c) for c in range(0x0d85, 0x0d97)}
CONSONANTS = {chr(c) for c in range(0x0d9a, 0x0dc7)}


def clean(word):
    """A Sinhala spelling as the reader has it: NFC, without the non-joiner."""
    return unicodedata.normalize("NFC", word).replace(ZWNJ, "").strip()


def is_word(word):
    """Whether [word] is Sinhala letters only, with no stray joiner."""
    return bool(LETTERS.fullmatch(word)) and not STRAY_JOINER.search(word)


PARA_DICT = "sinhala-para-dict-En-Si-dict-filtered-V2.tsv"
# English words of two letters or one that are glosses; others that short are the parallel dictionary's fragments.
SHORT_GLOSSES = {"a", "i", "am", "an", "as", "at", "be", "by", "do", "go", "he", "if", "in", "is", "it", "me", "my", "no",
                 "of", "oh", "ok", "on", "or", "ox", "so", "to", "up", "us", "we"}
GLOSSES_KEPT = 6


def english_words(root):
    """The English words a gloss may be: the English list's words and forms, and the en-ru pack's forms of its words."""
    words = set()
    with open(os.path.join(root, "feature", "frequency", "src", "commonMain", "composeResources", "files", "frequency", "en.tsv"),
              encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                words.add(line.split("\t", 1)[0].strip().lower())
    db = sqlite3.connect(os.path.join(root, "dictionaries", "en-ru.sqlite"))
    forms = {form for form, lemma in db.execute("SELECT form_lc, lemma FROM forms") if lemma.lower() in words}
    return {w for w in words | forms if re.fullmatch("[a-z]+", w) and (len(w) > 2 or w in SHORT_GLOSSES)}


def para_dict_glosses(root):
    """The parallel dictionary's Sinhala words, each with its English glosses, the most often paired first: word -> glosses."""
    english = english_words(root)
    paired = defaultdict(lambda: defaultdict(int))
    order = {}
    with open(os.path.join(root, "dictionaries", PARA_DICT), encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 2:
                continue
            word = clean(parts[1])
            gloss = parts[0].strip().lower()
            if not is_word(word) or gloss not in english:
                continue
            # Its English side has each word as typed (People, PEOPLE, people): the spellings a pair has count for it.
            paired[word][gloss] += 1
            order.setdefault((word, gloss), len(order))
    return {word: sorted(glosses, key=lambda g: (-glosses[g], order[(word, g)]))[:GLOSSES_KEPT] for word, glosses in paired.items()}


# The sources, each a share of the blend: the written language (news, books and the web, counted by the parallel
# dictionary's authors from the STM and SinMin corpora, 250 million words), the spoken one (subtitles), and Wikipedia.
COUNTS_URL = "https://raw.githubusercontent.com/kasunw22/sinhala-para-dict/main/word-frequencies/all_counts.txt"
SUBTITLES_URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/si/si_full.txt"
WIKIPEDIA = "sin_wikipedia_2021_100K"
WEIGHTS = {"written": 0.7, "subtitles": 0.2, "wikipedia": 0.1}
LABELS = {
    "written": "Sinhala-English parallel word dictionary word counts (STM and SinMin corpora; kasunw22/sinhala-para-dict, MIT)",
    "subtitles": "FrequencyWords si (OpenSubtitles 2018; CC BY-SA 4.0)",
    "wikipedia": f"Leipzig Corpora Collection {WIKIPEDIA} (terms at https://wortschatz.uni-leipzig.de/en/download)",
}
FORMS_LISTED = 300
# A form used less than this share of the blend (some 5 times in 250 million words) is a typo or a one-off, and is not listed.
LEAST_FORM_SHARE = 2e-8
WORD_KINDS = {"noun", "adj", "verb", "adv", "pron", "num", "conj", "det", "intj", "particle", "postp", "prep", "phrase"}
NOMINAL_KINDS = {"noun", "adj", "num", "pron", "det", "unknown", "adv", "postp"}

# A noun's endings. After a final consonant with its inherent a (පොත: පොතක්, පොතට, පොතේ, පොතෙන්, පොත්, පොත්වලට), and
# after a final vowel (ගෙදර is the first kind; කෝපි: කෝපියක්, කෝපියට, කෝපියේ).
A_TAILS = ["ක්", "ක", "කට", "කින්", "කුත්", "කි", "ක්වත්", "කදී", "ට", "දී", "ේ", "ේදී", "ෙන්", "ෙහි", "ින්", "්", "්වල", "්වලට", "්වලින්",
           "්වලදී", "්වලත්", "වල", "වලට", "වලින්", "ව", "ගේ", "ගෙන්"]
# A learned noun's stem takes its definite -ය and the cases on it (ප්‍රදේශ: ප්‍රදේශය, ප්‍රදේශයේ, ප්‍රදේශයක්), and a noun in -ය or
# -ව has its stem as its plural (ප්‍රශ්නය: ප්‍රශ්න, ප්‍රශ්නවලට; කතාව: කතා, කතාවලින්), a noun in -ව an animate plural in -න්
# (කාන්තාව: කාන්තාවන්).
YA_TAILS = ["ය", "යක්", "යක", "යකට", "යකින්", "යකි", "යකදී", "යට", "යේ", "යේදී", "යෙන්", "යෙහි"]
VA_TAILS = ["න්", "න්ට", "න්ගේ", "න්ව", "න්ගෙන්", "ෝ"]
VOWEL_TAILS = ["ට", "ගේ", "ව", "ගෙන්", "යක්", "යක", "යකට", "යකින්", "යකදී", "යේ", "යේදී", "යෙන්", "යෙහි", "යින්", "යට", "වල", "වලට",
               "වලින්", "ක්", "කට", "කින්", "කදී", "දී", "හි"]
# (And an adjective's adverb in -ව: ශක්තිමත්ව.)
CONSONANT_TAILS = ["වල", "වලට", "වලින්", "ට", "දී", "ගේ", "ව"]
# An animate noun in -ා (ළමයා: ළමයාට, ළමයාගේ, ළමයාව; ළමයෙක්, ළමයෙකුට; ළමයි, ළමයින්ට; අම්මලා; බල්ලෝ).
ANIMATE_TAILS = ["ට", "ගේ", "ව", "ගෙන්", "ගේදී"]
ANIMATE_STEM_TAILS = ["ෙක්", "ෙකු", "ෙකුට", "ෙකුගේ", "ෙකුව", "ෙකුගෙන්", "කු", "කුට", "කුගේ", "කුව", "ි", "ින්", "ින්ට", "ින්ගේ",
                      "ින්ව", "ින්ගෙන්", "ලා", "ලාට", "ලාගේ", "ලාව", "ෝ", "ෝව"]
# A noun in -යා or -වා also takes -න් in the plural (දරුවන්, නායකයන්).
N_PLURAL_TAILS = ["න්", "න්ට", "න්ගේ", "න්ව", "න්ගෙන්"]
# An animate noun in -ා may take -ුන් in the plural (පුතා: පුතුන්).
U_PLURAL_TAILS = ["ුන්", "ුන්ට", "ුන්ගේ", "ුන්ව", "ුන්ගෙන්"]
# A noun in -වරයා or -කරුවා takes -ු in the plural (ගුරුවරු, ගුරුවරුන්ට); one in -ියා -ී (නිලධාරීන්).
YA_PLURAL_TAILS = ["ු", "ුන්", "ුන්ට", "ුන්ගේ", "ුන්ව", "ුන්ගෙන්", "ුහු"]
IYA_PLURAL_TAILS = ["ීන්", "ීන්ට", "ීන්ගේ", "ීන්ව", "ීන්ගෙන්", "ීහු"]
# (Its plural is often spelled with a short ි: නිලධාරින්.)
IYA_SHORT_PLURAL_TAILS = ["ින්", "ින්ට", "ින්ගේ", "ින්ව", "ින්ගෙන්"]
# The clitics -ත් "also, even", -ද (question), -ම "just, very", -යි (emphasis), on any form.
CLITICS = ["ත්", "ද", "ම", "යි"]
# After the instrumental and ablative (පොතෙන්, ගමින්) only -ම (හොඳින්ම, මුලින්ම).
ABLATIVES = ("ෙන්", "ින්")

# A verb's forms by its present stem (බල of බලනවා), and its past by the fronted stem (බැල: බැලුවා, බැලූ, බැලීම).
PRESENT_TAILS = ["නවා", "නව", "නවලු", "න", "න්නේ", "න්නෙ", "න්න", "න්නට", "න්නම්", "න්නා", "යි", "ති", "මි", "මු", "මින්", "ද්දී",
                 "ද්දි", "නකොට", "නකම්", "නු", "න්නේය"]
# The colloquial participle and past relative of an a-stem of two syllables or more (බලලා, බලපු; not ක of කනවා).
A_PRESENT_TAILS = ["ලා", "ල", "පු"]
NASAL_PRESENT_TAILS = ["නවා", "නව", "නවලු", "න", "නේ", "නෙ", "නට", "නම්", "නා", "නු", "නකොට", "නකම්"]
PAST_TAILS = ["ුවා", "ුව", "ුවේ", "ුවෙ", "ූ", "ුවේය", "ුවාය", "ුවොත්", "ුවාම", "ීම", "ීමට", "ීමේ", "ීමෙන්", "ීමක්", "ීම්",
              "ීමේදී", "ූහ"]
# A verbal noun's other cases (විමසීමකදී, ලිවීමකට), on a past's stem as above.
VERBAL_NOUN_CASES = ["ීමක", "ීමකට", "ීමකින්", "ීමකදී", "ීමෙහි", "ීම්වල", "ීම්වලට", "ීම්වලින්"]
PAST_TAILS += VERBAL_NOUN_CASES
# The written language's past in -ිය, -ීය on the fronted stem (ගෙවිය, තැබිය, බැලීය), often spelled as a noun (බිරිය, දිවිය).
LITERARY_PAST_TAILS = ["ිය", "ීය"]
E_PAST_TAILS = ["ුණා", "ුණ", "ුණේ", "ුණු", "ුණි", "ුණොත්", "ුණාම", "ුණාය", "ුණේය", "ී", "ිලා", "ිල", "ීම", "ීමට", "ීමේ", "ීමෙන්",
                "ීමක්", "ීමේදී", "ිණ", "ිණි", "ීම්"] + VERBAL_NOUN_CASES
# The negative prefix (නොකළ, නොවේ, නොදන්නා): a verb's form with it is the verb's.
NEGATIVE = "නො"


def _forms(lemma, text):
    return {lemma: text.split()}


# Forms no rule makes or makes wrongly, by hand: word -> its forms. The pronouns, the commonest verbs' irregular pasts and
# participles, and the literary language's verbs and auxiliaries.
_BY_HAND = {
    "මම": "මට මගේ මාව මගෙන් මා මාගේ මං මටත් මගේම මමත් මාත් මමද මටම මගෙ",
    "අපි": "අපට අපිට අපේ අපව අපිව අපෙන් අපිත් අප අපගේ අපටත් අපේම අපිම අපිද අපගෙන් අපිටත් අපෙ",
    "ඔයා": "ඔයාට ඔයාගේ ඔයාව ඔයාගෙන් ඔයාත් ඔයාද ඔයාටත් ඔයාගෙ",
    "ඔයාලා": "ඔයාලට ඔයාලාට ඔයාලගේ ඔයාලාගේ ඔයාලව ඔයාලාව ඔයාල",
    "ඔබ": "ඔබට ඔබේ ඔබගේ ඔබව ඔබෙන් ඔබත් ඔබද ඔබටත් ඔබලා ඔබලාට ඔබලාගේ",
    "ඔහු": "ඔහුට ඔහුගේ ඔහුව ඔහුගෙන් ඔහුත් ඔහුද ඔහුටත් ඔහුම",
    "ඇය": "ඇයට ඇයගේ ඇයව ඇයගෙන් ඇයත් ඇයද ඇයටත් ඈ ඇගේ ඇයම",
    "එයා": "එයාට එයාගේ එයාව එයාගෙන් එයාත් එයාද එයාලා එයාලට එයාලාට එයාලගේ එයාලාගේ එයාගෙ",
    "ඔවුන්": "ඔවුන්ට ඔවුන්ගේ ඔවුන්ව ඔවුන්ගෙන් ඔවුහු ඔවුනට ඔවුන්ද ඔවුන්ටත් ඔවුනොත්",
    "උඹ": "උඹට උඹේ උඹව උඹලා උඹලට උඹලාට උඹත් උබ උබට උබව උබේ",
    "ඌ": "ඌව ඌට ඌගේ",
    "තමන්": "තමන්ට තමන්ගේ තමන්ව තමන්ගෙන් තමා තමාට තමාගේ තමාව තමාම තමන්ම තමන්ටම",
    "එය": "එයට එහි එයින් එයත් එයද එයම",
    "ඒක": "ඒකට ඒකේ ඒකෙන් ඒකත් ඒකද ඒකම ඒකෙ",
    "මේක": "මේකට මේකේ මේකෙන් මේකත් මේකද මේකම මේකෙ",
    "ඒවා": "ඒවාට ඒවායේ ඒවායින් ඒවාත් ඒවාද ඒවට",
    "ඕක": "ඕකට ඕකේ ඕකෙන් ඕකත් ඕකද",
    "උන්": "උන උන්ට උන්ගේ උන්ව",
    "මහතා": "මහතාගේ මහතාට මහතාව මහතාත් මහත්වරු මහත්වරුන් මහත්වරුනි",
    "මේවා": "මේවාට මේවායේ මේවායින් මේවාත් මේවාද",
    "කවුද": "කවුරු කාට කාගේ කාව කවුරුත් කවුරුහරි කවුරුවත් කවුරුන් කවුරුන්ට",
    "මොකක්": "මොකක්ද මොකද මොකටද මොකට මොකුත් මොකක්හරි",
    "මොනවා": "මොනවද මොනවාද මොනවත් මොනවාත්",
    "කෙනා": "කෙනෙක් කෙනෙකු කෙනෙකුට කෙනෙකුගේ කෙනකු කෙනකුට කෙනකුගේ කෙනෙක්ද කෙනෙක්වත් කෙනෙකුත් කෙනාට කෙනාගේ",
    "යනවා": "යන යන්න යන්නේ යනවා යයි යති යමු යමින් යද්දී යනකොට යනකම් ගියා ගිය ගියේ ගියේය ගියාය ගියත් ගියොත් ගියාම ගිහින් "
             "ගිහිල්ලා ගිහිං ගොස් ගොසින් යාම යෑම යාමට යෑමට යාමේ යෑමේ යන්නට යා ගියෝය ගියහ යන්නම් ගියාද යනවද යනවාද යනවලු "
             "යන්නෙ යනව ගියෙ යයිද යන්නද යාවි යැම යන්නයි යැමට යැමේ යාමෙන් ගියාට යනවට",
    "එනවා": "එන එන්න එන්නේ එයි එති එමු එමින් එද්දී එනකොට ආවා ආව ආවේ ආවේය ආවාය ආවත් ආවොත් ආවාම ඇවිත් ඇවිල්ලා ඒම ඒමට "
            "ඊමට ඒමේ ආ ආවාද එනවද එනවාද එන්නම් එයිද එනව ආවෙ එන්නෙ ආවම ආවහම ආවට ආවද ආපු",
    "කරනවා": "කරන කරන්න කරන්නේ කරයි කරති කරමු කරමින් කරද්දී කරනකොට කළා කළ කළේ කළේය කළාය කළත් කළොත් කළාම කරලා කරල කර "
             "කොට කිරීම කිරීමට කිරීමේ කිරීමෙන් කිරීමක් කරනු කරන්නට කරපු කළහ කරගෙන කරන්නම් කරනවද කරනවාද කරයිද කරන්නද කරන්නත් "
             "කෙරුවා කෙරුව කෙරුවේ කරනව කළෙ කරන්නෙ කිරීමත් කිරීමද කරති කරන්නා කරන්නන් කරමි කිරීම් කිරීමේදී කරනවට කිරිමට කෙළේ "
             "කළහොත් කළාට කරන්නැයි කිරීමය කරන්ඩ කිරිම්",
    "වෙනවා": "වෙන වෙන්න වෙන්නේ වෙයි වේ වෙති වෙමු වෙමින් වෙද්දී වුණා වුණ වුණේ වුණු වුණත් වුණොත් වුණාම වී වෙලා වෙල විය වූ "
             "වූයේ වූයේය වූහ වීම වීමට වීමේ වීමෙන් වන වන්නේ වන්නට වනු වේද වෙයිද වෙනවද වෙනවාද වෙනකොට වුවත් වුවද වුවහොත් "
             "වේවා වුණාද වෙනව වෙන්නෙ වුණෙ වූවා වූවාය වන්නා වීමක් වනවා වුයේ වුව වීම් වන්නේය වූවත් වූවද වීමේදී වීය විණි වූවන් "
             "වෙන්ඩ උනහම වුණහම",
    "දෙනවා": "දෙන දෙන්න දෙන්නේ දෙයි දෙති දෙමු දෙමින් දෙද්දී දුන්නා දුන්න දුන්නේ දුන්නේය දුන් දුන්නත් දුන්නොත් දීලා දීල දීම "
             "දීමට දීමේ දීමෙන් දෙනු දෙන්නම් දෙනවද දෙනවාද දෙන්නට දුන්නාද දෙයිද දෙනව දුන්නෙ දීමක් දුනි දීම්",
    "ගන්නවා": "ගන්න ගන්නේ ගනී ගනියි ගනිති ගනිමු ගනිමින් ගත්තා ගත්ත ගත්තේ ගත්තේය ගත් ගත්තත් ගත්තොත් ගෙන ගෙනත් අරන් අරගෙන "
              "ගැනීම ගැනීමට ගැනීමේ ගැනීමෙන් ගනු ගන්නට ගන්නම් ගන්නවද ගන්නවාද ගත්තාද ගන්නා ගන්නව ගත්තෙ ගැනීමක් ගනිද්දී ගත්හ ගැනිණ",
    "කියනවා": "කියන කියන්න කියන්නේ කියයි කියති කියමු කියමින් කියද්දී කිව්වා කිව්ව කිව්වේ කිව්වත් කිව්වොත් කීවා කී කීවේය "
              "කියූ කියූයේ කියා කියලා කියල කීම කීමට කියනු කියන්නට කියනවද කියනවාද කිව්වාද කියාද කියනව කිව්වෙ කියන්නෙ කීවේ කිව කියාය "
              "කීහ කීවාය කියූහ",
    "දන්නවා": "දන්න දන්නේ දනී දනියි දනිති දැන දන්නවද දන්නවාද දන්නව දන්නෙ දන්නා දැනීම",
    "දකිනවා": "දකින දකින්න දකින්නේ දකී දකියි දකිති දකිමු දකිමින් දැක්කා දැක්ක දැක්කේ දැක්කත් දැක්කොත් දුටු දුටුවේ දුටුවා දැක "
              "දැකලා දැකල දැකීම දැකීමට දකිනු දැක්කාද දකිනවද දකිනවාද දකින්නට දක්නට",
    "ඉන්නවා": "ඉන්න ඉන්නේ ඉන්නවද ඉන්නවාද හිටියා හිටිය හිටියේ හිටපු ඉඳලා ඉඳල ඉඳන් ඉද්දී ඉන්නකොට හිටියත් හිටියොත් ඉන්නම් "
              "ඉන්නත් ඉන්නව ඉන්නෙ හිටියෙ ඉඳිද්දී ඉදල ඉඳලම",
    "සිටිනවා": "සිටින සිටින්නේ සිටියි සිටී සිටිති සිටිමු සිටිමින් සිටියා සිටිය සිටියේ සිටියේය සිටියාය සිටි සිටීම සිටීමට "
               "සිටිද්දී සිටියහ සිටියෝය සිටින්න සිටින්නට සිටියදී",
    "තිබෙනවා": "තිබෙන තිබෙන්නේ තිබේ තිබෙයි තිබෙති තිබූ තිබූයේ තිබුණි තිබිණ තිබිණි තිබී තිබීම තිබීමට තිබීමේ තිබෙනු තිබේද "
               "තිබුණා තිබුණ තිබුණේ තිබුණු තිබුණත් තිබුණොත් තිබිලා තියෙනවා තියෙන තියෙන්න තියෙන්නේ තියෙනවද තියෙනවාද තියෙනව "
               "තියනවා තියන තියෙන්නෙ තිබ්බා තිබුණෙ තිබෙන්න තිබෙන්නට තිබිය තිබියදී",
    "කනවා": "කන කන්න කන්නේ කයි කති කමු කමින් කද්දී කෑවා කෑව කෑවේ කෑවත් කාලා කාල කා කෑ කනු කන්නට කනවද කනවාද කෑවාද කනව",
    "බොනවා": "බොන බොන්න බොන්නේ බොයි බොති බොමු බොමින් බිව්වා බීවා බීව බීවේ බීලා බීල බී බොනවද බොනවාද බොනව බොන්නට",
    "ලියනවා": "ලියන ලියන්න ලියන්නේ ලියයි ලියති ලියමු ලියමින් ලිව්වා ලිව්ව ලිව්වේ ලියූ ලියා ලියලා ලියල ලිවීම ලිවීමට ලියනු "
              "ලිව්වත් ලියන්නට ලියනවද",
    "කියවනවා": "කියවන කියවන්න කියවන්නේ කියවයි කියෙව්වා කියෙව්ව කියෙව්වේ කියවූ කියවා කියවලා කියවීම කියවීමට කියවන්නට",
    "ලබනවා": "ලද ලදී ලදුව ලැබුවා ලැබූ ලැබුවේය ලබා ලබන ලබන්නේ ලබයි ලබති ලැබීම ලැබීමට ලබමින් ලබන්න ලබන්නට ලබනු ලද්දේ ලදි ලද්දා ලැබ ලැබිය ලැබු ලත්",
    "දානවා": "දාන දාන්න දාන්නේ දායි දාමු දාලා දාල දාපු දැම්මා දැම්ම දැම්මේ දැම්මෙ දාන්නම් දානව දාන්නෙ දැම්මාම",
    "ලැබෙනවා": "ලැබෙන ලැබේ ලැබෙයි ලැබුණා ලැබුණ ලැබුණේ ලැබුණු ලැබී ලැබිණ ලැබිණි ලැබීමට ලැබෙන්නේ ලැබෙන්න",
    "පවසනවා": "පවසයි පවසති පැවසීය පැවසූ පැවසුවා පවසා පවසමින් පැවසීම පවසන පවසන්නේ පැවසුවේය පැවසේ පැවසූහ",
    "පැමිණෙනවා": "පැමිණ පැමිණි පැමිණියේ පැමිණියා පැමිණෙන පැමිණේ පැමිණීම පැමිණීමට පැමිණෙයි පැමිණිය පැමිණෙන්නේ පැමිණියහ",
    "සිතනවා": "සිතන සිතන්න සිතන්නේ සිතයි සිතුවා සිතූ සිතා සිතීම සිතමින් සිතුවේය",
    "හිතනවා": "හිතන හිතන්න හිතන්නේ හිතයි හිතුවා හිතුව හිතුවේ හිතලා හිතල හිතනවද හිතනවාද හිතන්නෙ",
    "ඉගෙන ගන්නවා": "",
    "බලනවා": "බලන බලන්න බලන්නේ බලයි බලමු බලමින් බැලුවා බැලුව බැලුවේ බැලූ බලා බලලා බලල බැලීම බැලීමට බලනවද බලනවාද බලන්නට",
    "අහනවා": "අහන අහන්න අහන්නේ අහයි ඇහුවා ඇහුව ඇහුවේ අහලා අහල ඇසූ අසා අසයි අසන ඇසීම ඇසීමට අහනවද",
    "යවනවා": "යවන යවන්න යැව්වා යැව්ව යැව්වේ යැවූ යවා යවලා යැවීම යැවීමට යවයි",
    "පවතිනවා": "පවතින පවතී පවතියි පවතිති පැවති පැවැති පැවතියේ පැවැතියේ පැවතුණා පැවතුණු පැවතීම පවතින්නේ පවතින්නට "
               "පැවතිණ පැවතිණි පවත්නා",
    "පවත්වනවා": "පවත්වන පවත්වා පවත්වාගෙන පැවැත්වූ පැවැත්වීම පැවැත්වීමට පැවැත්වීමේ පවත්වයි පවත්වන්න පවත්වන්නේ පැවැත්වෙන "
                "පැවැත්වේ පැවැත්විණ පැවැත්විණි පැවැත්වුණා පැවැත්වුණු පැවැත්වෙයි පවත්වමින් පැවැත්වුවා පැවැත්විය",
    "හඳුන්වනවා": "හඳුන්වන හඳුන්වා හැඳින්වූ හැඳින්වීම හැඳින්වේ හඳුන්වයි හඳුන්වන්නේ හැඳින්වෙන හඳුන්වමින් හඳුන්වාදීම "
                 "හැඳින්වෙන්නේ",
    "ලබාදෙනවා": "ලබාදී ලබාදීම ලබාදීමට ලබාදීමේ ලබාදෙන ලබාදෙයි ලබාදුන් ලබාදුන්නා ලබාදෙන්න ලබාදෙන්නේ ලබාදුන්නේ ලබාදෙමින්",
    "ලබාගන්නවා": "ලබාගත ලබාගත් ලබාගැනීම ලබාගැනීමට ලබාගැනීමේ ලබාගන්න ලබාගන්නා ලබාගෙන ලබාගත්තා ලබාගන්නට ලබාගනී ලබාගත්තේ",
    "කරගන්නවා": "කරගත කරගත් කරගත්තා කරගන්න කරගැනීම කරගැනීමට කරගන්නට කරගන්නා කරගනී කරගත්තේ කරගනිමින්",
    "වහිනවා": "වහින වහියි වහිද්දී වැස්සා වැස්සේ වැහැලා වැහැල වැහැපු වහින්න",
    "අවුරුද්ද": "අවුරුදු අවුරුද්දක් අවුරුද්දට අවුරුද්දේ අවුරුද්දෙන් අවුරුද්දකට අවුරුදුවල අවුරුදුවලට අවුරුදුවලින් අවුරුද්දකින්",
    "මිනිසා": "මිනිසුන් මිනිස්සු මිනිසුන්ට මිනිසුන්ගේ මිනිස්සුන් මිනිස්සුන්ට මිනිසෙක් මිනිසෙකු මිනිහා මිනිහෙක් මිනිහට මිනිහගේ "
              "මිනිහාගේ මිනිහාට",
    "සිසුවා": "සිසුන් සිසුන්ට සිසුන්ගේ සිසුවෙක් සිසුවකු සිසුවාගේ සිසුවාට",
    "සතා": "සතුන් සත්තු සතුන්ට සතුන්ගේ සත්තුන්",
    "සොයනවා": "සොයන සොයන්න සෙව්වා සෙව්ව සෙව්වේ සෙවූ සොයා සොයලා සෙවීම සෙවීමට සොයයි සොයමින් හොයනවා හොයන හොයන්න හෙව්වා "
              "හොයලා",
    "පෙන්වනවා": "පෙන්වන පෙන්වන්න පෙන්නුවා පෙන්වූ පෙන්වා පෙන්වලා පෙන්වීම පෙන්වීමට පෙන්වයි පෙන්වමින් පෙන්නන්න පෙන්නලා",
    "පිහිටනවා": "පිහිටි පිහිටියේ පිහිටා පිහිටන පිහිටීම",
    "හම්බවෙනවා": "හම්බවුණා හම්බවෙන හම්බවෙන්න හම්බවුණේ",
}
SINHALA_FORMS = {}
# (The forms as written by hand, without those made from them below.)
HAND_FORMS = {_form for _text in _BY_HAND.values() for _form in _text.split()}
for _lemma, _text in _BY_HAND.items():
    for _form in _text.split():
        SINHALA_FORMS.setdefault(_form, _lemma)
# And a verb's past and relative in -ා and -ේ with the written language's -ය (කීවා: කීවාය, ආවේ: ආවේය).
for _lemma, _text in _BY_HAND.items():
    for _form in _text.split():
        if _lemma.endswith("නවා") and _form.endswith(("ා", "ේ")) and sum(1 for c in _form if "ක" <= c <= "ෆ" or "අ" <= c <= "ඖ") >= 2:
            SINHALA_FORMS.setdefault(_form + "ය", _lemma)
# And a past's conditional, concessive and "when" (කීවා, කීවේ: කීවොත්, කීවත්, කිව්වට, කීවාම), a colloquial participle's past
# relative (දීලා: දීපු), and a verbal noun's cases (ලිවීම: ලිවීමේ, ලිවීමකදී).
for _lemma, _text in _BY_HAND.items():
    if not _lemma.endswith("නවා"):
        continue
    _all = set(_text.split())
    for _form in sorted(_all):
        if _form.endswith("ා") and _form[:-1] + "ේ" in _all and len(_form) >= 3:
            for _tail in ("ොත්", "ට", "ත්", "ාම", "ාට"):
                SINHALA_FORMS.setdefault(_form[:-1] + _tail, _lemma)
        if _form.endswith("ලා") and len(_form) >= 4:
            SINHALA_FORMS.setdefault(_form[:-2] + "පු", _lemma)
        if _form.endswith(("ීම", "ෑම")):
            for _tail in ("ක්", "ක", "කට", "කින්", "කදී", "ට", "ේ", "ේදී", "ෙන්", "ෙහි", "ත්", "යි", "්", "්වල", "්වලට", "්වලින්"):
                SINHALA_FORMS.setdefault(_form + _tail, _lemma)
del _lemma, _text, _form, _all, _tail
# Everyday words the pack lacks or has under another kind, with the kind the rules decline them by.
SINHALA_WORDS = {
    "යනවා": "verb", "ඉන්නවා": "verb", "තිබෙනවා": "verb", "ලැබෙනවා": "verb", "පැමිණෙනවා": "verb", "කියවනවා": "verb",
    "යවනවා": "verb", "හම්බවෙනවා": "verb", "ඔවුන්": "pron", "තමන්": "pron", "ඒක": "pron", "මේක": "pron", "ඒවා": "pron",
    "මේවා": "pron", "මොකක්": "pron", "එය": "pron", "එයා": "pron",
    # Words a rule would take for another's form: නම් "if" (නම "name"), සිට "from" (සිටිනවා), ඇති, ඇත "there is".
    "නම්": "conj", "සිට": "postp", "ඇති": "adj", "ඇත": "verb", "නැහැ": "adv", "නැත": "adv", "නැති": "adj",
    # Postpositions and conjunctions made from a noun's case (විසින් "by", මගින් "by means of", නමුත් "but", වගේ "like"),
    # and words of their own spelled as another's form (හැකි "able", සමත් "successful", පත් "appointed", යම් "some").
    "විසින්": "postp", "මගින්": "postp", "මඟින්": "postp", "නමුත්": "conj", "එහෙත්": "conj", "එහෙම": "adv",
    "එහෙයින්": "conj", "වගේ": "postp", "ඉතින්": "conj", "හැකි": "adj", "සමත්": "adj", "වහන්සේ": "noun", "පත්": "adj",
    "යම්": "det", "තරම්": "postp", "ඕනෑම": "det", "මෙන්ම": "conj", "ඕනෑ": "adj",
    # Postpositions and adverbs a noun in -ය or -ව would take as its stem or its form (මත "on", not මතය "opinion"'s).
    "මත": "postp", "පසු": "postp", "පසුව": "adv", "යුතු": "adj", "පිළිබඳ": "postp", "පිළිබඳව": "postp", "අනුව": "postp",
    "අනතුරුව": "adv", "සිදු": "adj", "සඳහන්": "adj", "නව": "adj", "සම්බන්ධ": "adj", "සම්බන්ධයෙන්": "postp", "අදාළ": "adj",
    "ඇතුළු": "adj", "අමතර": "adj", "කලින්": "adv", "කල්": "noun", "නිකුත්": "adj", "නොහැකි": "adj", "තබනවා": "verb",
    "යොදනවා": "verb", "සොයනවා": "verb", "ඉල්ලනවා": "verb", "පෙන්වනවා": "verb", "පවතිනවා": "verb", "පිහිටනවා": "verb",
    # Words a verb's rule form is spelled as: වඩා "than", වහාම "at once", ගහන "population", වහල "roof", දක්වා "until".
    "වඩා": "adv", "වහාම": "adv", "ගහන": "noun", "වහල": "noun", "දක්වා": "postp", "ගණන": "noun", "යැයි": "particle",
    "පැහැදිලි": "adj", "නියමිත": "adj",
    # A noun the pack has only in its forms (වතාවට, වතාවක් "times").
    "වතාව": "noun",
}
# Everyday words the pack lacks, with their kind and an English gloss: they go into the pack too (build_dictionary).
HAND_ENTRIES = {
    "ඒ": ("det", "that, those; it"), "මහතා": ("noun", "Mr.; gentleman"), "මහත්මිය": ("noun", "Mrs.; lady"),
    "මහත්තයා": ("noun", "sir, gentleman"), "ඕක": ("pron", "that (near you)"), "එදා": ("adv", "that day; then"),
    "අතන": ("adv", "over there"), "ඔතන": ("adv", "there (near you)"), "කෙරෙහි": ("postp", "towards, regarding"),
    "මෙවර": ("adv", "this time"), "ආදී": ("det", "and so on, etc."), "ආදිය": ("noun", "and so on, etc."),
    "වනවිට": ("conj", "by the time"), "මිය": ("adj", "dead (මිය යනවා: to die)"), "බෞද්ධ": ("adj", "Buddhist"),
    "උදෙසා": ("postp", "for, for the sake of"), "කවදා": ("adv", "when?"), "විතර": ("postp", "about; only"),
    "හැබැයි": ("conj", "but, however"), "බැගින්": ("postp", "each, apiece"), "නෙමෙයි": ("adv", "not (it is not)"),
    "පස්සේ": ("postp", "after; behind"), "දැයි": ("particle", "whether"), "යැයි": ("particle", "that (closing a quote)"),
    "මොවුන්": ("pron", "these people, they"), "මොහු": ("pron", "this man, he"), "නොමැත": ("adv", "there is not"),
    "නැතහොත්": ("conj", "or else, otherwise"), "එනිසා": ("conj", "therefore"), "හැමදාම": ("adv", "every day, always"),
    "වැඩිපුර": ("adv", "more, too much"), "එකල": ("adv", "at that time"), "එවකට": ("adv", "at that time"),
    "එදින": ("adv", "that day"), "එවන්": ("det", "such"), "ලාංකික": ("adj", "Sri Lankan"), "ඉංග්‍රීසි": ("noun", "English"),
    "චීන": ("adj", "Chinese"), "ඉන්දීය": ("adj", "Indian"), "ආසියානු": ("adj", "Asian"), "ඇමරිකානු": ("adj", "American"),
    "මුස්ලිම්": ("adj", "Muslim"), "උන්": ("pron", "they (colloquial)"), "තිබෙනවා": ("verb", "to be, to exist, to have (of things)"),
    "පැමිණෙනවා": ("verb", "to arrive, to come"), "තබනවා": ("verb", "to put, to place, to keep"),
    "මේවා": ("pron", "these, these things"), "හම්බවෙනවා": ("verb", "to meet, to be found"),
    "ලබාදෙනවා": ("verb", "to provide, to give"), "පවත්වනවා": ("verb", "to hold, to conduct, to maintain"),
    "හඳුන්වනවා": ("verb", "to introduce, to call (by a name)"), "ලබාගන්නවා": ("verb", "to obtain, to get"),
    "කරගන්නවා": ("verb", "to get done, to do for oneself"), "මිනිසා": ("noun", "man, human being"),
    "කෝච්චිය": ("noun", "train"), "ඉර": ("noun", "sun"),
    "ඉස්පිරිතාලය": ("noun", "hospital"), "සතුට": ("noun", "happiness, joy"),
    # Common words of the corpus the pack lacks (its parallel dictionary pairs them with English it does not read).
    "බිත්තිය": ("noun", "wall"), "ලියුම": ("noun", "letter"), "ඩ්‍රෝන්": ("noun", "drone"), "කිසිවෙක්": ("pron", "anyone; (with a negative) no one"),
    "ඇතුළ": ("noun", "inside, interior"), "වහිනවා": ("verb", "to rain"), "බ්‍රිතාන්‍ය": ("adj", "British"),
    "ඉන්දියානු": ("adj", "Indian"), "ත්‍රස්තවාදය": ("noun", "terrorism"), "ඩෙංගු": ("noun", "dengue"),
    "වර්ෂය": ("noun", "year"), "ආස": ("adj", "fond of, liking (spoken)"), "කිලෝ": ("noun", "kilo"),
    "ද්‍රවිඩ": ("adj", "Dravidian"), "පෙරහර": ("noun", "procession, perahera"), "ඔලිම්පික්": ("adj", "Olympic"),
    "විහාරාධිපති": ("noun", "chief incumbent (of a temple)"), "බෙහෙවින්": ("adv", "greatly, largely"),
    "පුද": ("noun", "offering, worship"), "බෝධි": ("noun", "Bodhi (the sacred fig tree)"),
    "ක්‍රියාමාර්ගය": ("noun", "measure, course of action"), "එමගින්": ("adv", "thereby, by that"),
    "මෙමගින්": ("adv", "hereby, by this"), "මැති": ("noun", "member of parliament"), "හෙළ": ("adj", "Sinhalese (of old), Hela"),
    "උඩරට": ("noun", "the up-country, the Kandyan highlands"), "මෙකී": ("det", "this (aforesaid)"),
    "ඉමහත්": ("adj", "immense, great"), "පණ්ඩිත": ("noun", "scholar, pundit"), "අප්‍රිකානු": ("adj", "African"),
    "කොරියානු": ("adj", "Korean"), "යුරෝපීය": ("adj", "European"), "ජපන්": ("adj", "Japanese"),
    "ටෙලිනාට්‍ය": ("noun", "teledrama, TV serial"), "ත්‍රිරෝද": ("adj", "three-wheel"), "ග්‍රෑම්": ("noun", "gram"),
    "ජෛව": ("adj", "biological, bio-"), "මැතිතුමා": ("noun", "the honourable member"), "සිල්": ("noun", "the (Buddhist) precepts"),
    "මහලේකම්": ("noun", "general secretary"), "පාලි": ("noun", "Pali"), "පූජ්‍ය": ("adj", "venerable"),
    "හොත්": ("conj", "if; or"), "කතාබහ": ("noun", "chat, conversation"), "දර": ("noun", "firewood"),
    "දොස්තර": ("noun", "doctor (spoken)"), "සසර": ("noun", "samsara, the round of rebirth"), "අවනත": ("adj", "obedient, submissive"),
    "තැනැත්තා": ("noun", "person, the one who"), "ශ්‍රේෂ්ඨ": ("adj", "great, eminent"), "හින්දා": ("postp", "because of (spoken)"),
    "බුදුදහම": ("noun", "Buddhism"), "තුමා": ("noun", "he, the gentleman (honorific)"),
    "ආයුර්වේද": ("noun", "Ayurveda"), "එකිනෙක": ("pron", "each other, one another"), "ආර්ය": ("adj", "noble; Aryan"),
    "සමරු": ("adj", "commemorative"), "එදිනෙදා": ("adj", "daily, everyday"), "නොහොත්": ("conj", "or, otherwise"),
    "කිසිසේත්": ("adv", "at all, in any way"), "කොපමණ": ("adv", "how much, how many"), "සංඝනායක": ("noun", "chief prelate"),
    "මහානායක": ("noun", "chief prelate (mahanayaka)"), "බඳු": ("postp", "like, such as"), "හින්දි": ("noun", "Hindi"),
    "නැඟුම": ("noun", "rise, uplift"), "රිමාන්ඩ්": ("noun", "remand"), "ක්‍රිස්තියානි": ("adj", "Christian"),
    "සෑහෙන": ("adj", "considerable, sufficient"), "අනුශාසනාව": ("noun", "advice, admonition"), "යනාදී": ("det", "and so on, etc."),
    "බුලත්": ("noun", "betel"), "තෙරුන්": ("noun", "monks, theras"), "සම්බුද්ධ": ("adj", "fully enlightened"),
    "අවතැන්": ("adj", "displaced"), "අධ්‍යාපනික": ("adj", "educational"), "මහඟු": ("adj", "precious"),
    "ඥාතියා": ("noun", "relative, kinsman"), "නත්තල්": ("noun", "Christmas"), "නෙට්බෝල්": ("noun", "netball"),
    "ඉස්ලාම්": ("noun", "Islam"), "කඨින": ("noun", "Kathina (the robe offering)"), "ඊනියා": ("adj", "so-called"),
    "නාශක": ("noun", "pesticide, -cide"), "ජාතක": ("noun", "Jataka (a birth story of the Buddha)"), "පව": ("noun", "sin; pity"),
    "මත්කුඩු": ("noun", "drugs, narcotics"), "ඉෂ්ට": ("adj", "fulfilled"), "අනුස්මරණ": ("adj", "commemorative, memorial"),
    "විවිධාකාර": ("adj", "various, of many kinds"), "අඟහරුවාදා": ("noun", "Tuesday"), "මැතිනිය": ("noun", "madam, Mrs. (honorific)"),
    "යටි": ("adj", "lower, under-"), "තරගාවලිය": ("noun", "tournament"), "ශාසනික": ("adj", "of the Buddhist order"),
    "මදි": ("adj", "not enough"), "එහෙනම්": ("conj", "then, in that case"), "ඔහොම": ("adv", "like that (spoken)"),
    "ජනිත": ("adj", "born, generated"), "මෙතැන": ("adv", "here, this place"), "සංඝයා": ("noun", "the Sangha, the monks"),
    "චෛත්‍යය": ("noun", "stupa, chaitya"), "අතිවිශාල": ("adj", "huge, enormous"), "වෙස්": ("noun", "disguise"),
    "මුල්‍ය": ("adj", "financial"), "ඉතුරු": ("adj", "remaining, left over"), "කොයිතරම්": ("adv", "how much"),
    "අතිගරු": ("adj", "His Excellency (honorific)"), "සංස්කෘත": ("noun", "Sanskrit"), "බැඩ්මින්ටන්": ("noun", "badminton"),
    "බස්රථය": ("noun", "bus"), "සාමාන්‍යාධිකාරී": ("noun", "general manager"), "පින්කම": ("noun", "meritorious deed"),
    "අනුන්": ("pron", "others, other people"), "අන්දම": ("noun", "manner, way"),
    "ගණය": ("noun", "category, group"), "නිදසුන": ("noun", "example"), "රහත්": ("noun", "arahant (an enlightened one)"),
}
SINHALA_WORDS.update({word: kind for word, (kind, _) in HAND_ENTRIES.items()})
# Spellings of one word, the second the one listed: නෑ is නැහැ, said.
SPELLINGS = {"නෑ": "නැහැ", "නැද්ද": "නැහැ", "නැත්තේ": "නැත", "නැතත්": "නැත", "ඇත්තේ": "ඇත", "ඇතැයි": "ඇත", "ඇතත්": "ඇත",
             "නැතිව": "නැති", "ඇතිව": "ඇති", "ඕන": "ඕනෑ", "ඕනේ": "ඕනෑ", "ඕනි": "ඕනෑ", "හැක": "හැකි", "ලඟ": "ළඟ",
             "ලඟට": "ළඟ", "යුතුය": "යුතු", "යුතුයි": "යුතු", "යුත්තේ": "යුතු", "ඒව": "ඒවා", "හැකිය": "හැකි", "හැකියි": "හැකි",
             "නොහැක": "නොහැකි", "නොහැකිය": "නොහැකි", "වඩාත්": "වඩා",
             # Two entries of the pack for one word.
             "මරණ": "මරණය", "වර්ග": "වර්ගය", "බල": "බලය", "මතකය": "මතක",
             # Common misspellings (ල for ළ, න for ණ, ද for ඳ, ග for ඟ) and older spellings (ක්‍ෂ, කථා).
             "ලග": "ළඟ", "ලගට": "ළඟ", "ළග": "ළඟ", "ළගට": "ළඟ", "ලඟම": "ළඟ", "ඕනද": "ඕනෑ", "ඔන": "ඕනෑ", "ඕනම": "ඕනෑම",
             "පහල": "පහළ", "පහලට": "පහළ", "ඉහල": "ඉහළ", "ඉහලට": "ඉහළ", "ඊලග": "ඊළඟ", "ඊලඟ": "ඊළඟ", "ඊලඟට": "ඊළඟ",
             "ඊලගට": "ඊළඟ", "ඊළගට": "ඊළඟ", "ඊළග": "ඊළඟ", "පමන": "පමණ", "පිළිබද": "පිළිබඳ", "සදහන්": "සඳහන්",
             "සදහා": "සඳහා", "තුල": "තුළ", "කවදද": "කවදා", "විතරයි": "විතර", "පස්සෙ": "පස්සේ", "ඇගට": "ඇඟ", "ඇග": "ඇඟ",
             "ඔතනම": "ඔතන", "යෑයි": "යැයි", "තත්වය": "තත්ත්වය", "ලක්‍ෂ": "ලක්ෂය", "බරපතළ": "බරපතල", "පොලීසිය": "පොලිසිය",
             "පක්‍ෂය": "පක්ෂය", "පරීක්‍ෂණ": "පරීක්ෂණය", "අමාත්‍යංශය": "අමාත්‍යාංශය", "වේලාව": "වෙලාව", "සහභාගී": "සහභාගි",
             "තරඟය": "තරගය", "කථාව": "කතාව", "කථා": "කතාව", "සහාය": "සහය", "කාලේ": "කාලය", "ඇත්නම්": "ඇත",
             "යුතුව": "යුතු", "අම්ම": "අම්මා", "තරඟ": "තරගය", "පක්‍ෂ": "පක්ෂය",
             "ලිපි": "ලිපිය", "නීති": "නීතිය", "පරීක්ෂණ": "පරීක්ෂණය", "හොඳයි": "හොඳ", "ආච්චී": "ආච්චි",
             "ආච්චීගේ": "ආච්චි", "කවද": "කවදා", "කව්ද": "කවුද", "වාගේ": "වගේ", "ඕනවට": "ඕනෑ", "ඕනෑවට": "ඕනෑ",
             "හැක්කේ": "හැකි", "විසිනි": "විසින්", "වශයෙනි": "වශයෙන්", "සඳහාය": "සඳහා", "පසුවය": "පසුව", "වගෙ": "වගේ",
             "ඕනෙ": "ඕනෑ", "ඕනැ": "ඕනෑ", "සියළු": "සියලු", "සියලූ": "සියලු", "සියළුම": "සියලු", "පිලිබඳ": "පිළිබඳ", "කිසිඳු": "කිසිදු",
             "මුලික": "මූලික", "ඇතුලු": "ඇතුළු", "ආදි": "ආදී", "පරන": "පරණ", "කටහඩ": "කටහඬ", "පුලුවන්": "පුළුවන්",
             "පුළුවන": "පුළුවන්", "අම්මගෙ": "අම්මා", "මෙමඟින්": "මෙමගින්", "එමඟින්": "එමගින්", "යනාදිය": "යනාදී",
             "ඉගන": "ඉගෙන", "සම්පුර්ණ": "සම්පූර්ණ", "අළුත්": "අලුත්", "කාගෙ": "කවුද", "කාගෙන්": "කවුද", "පවුලෙ": "පවුල", "විද්යුත්": "විද්‍යුත්"}
SINHALA_FORMS.update(SPELLINGS)
# Corpus spellings that are no words: letters and endings written apart.
NOT_WORDS = {"ක්", "ට", "ගේ", "ය", "ව", "ක", "ද", "ම", "යි", "ත්", "වල", "වලට", "වලින්", "වලදී", "වලත්", "ගෙන්",
             # English letters spelled out (D, T, K, C) and people's names the parallel dictionary pairs with a word.
             "ඩී", "ටී", "කේ", "සී", "බී", "පී", "ජේ", "එස්", "එල්", "ආර්", "එච්", "ඩබ්ලිව්", "ජී", "එම්", "සිල්වා", "තිස්ස",
             "රනිල්", "වික්‍රමසිංහ", "පෙරේරා", "රාජපක්ෂ", "මහින්ද", "සරත්", "කුමාරය",
             # Pieces of words: ටෙලි of ටෙලි නාට්‍ය, යුත් of යුත්තේ, and a typo.
             "ටෙලි", "යුත්", "ප්‍රමාණයකය",
             # Endings written off a number (5කදී, 10ක්ද).
             "කදී", "ක්ද",
             # A parallel dictionary word that is සටන's indefinite with -ය.
             "සටනකය",
             # කාර of කාර්යය and -කාර compounds, the letter N, and -වරයා written apart.
             "කාර", "එන්", "වරයා",
             # Pieces: ත්‍රී of ත්‍රී රෝද, the prefix ප්‍රති, ඇත එම run together.
             "ත්‍රී", "ප්‍රති", "ඇතඑම", "වරිය", "පි", "වලිනි", "සං"}
# People's and places' names the parallel dictionary pairs with an English name, as names are no words of the list.
NAMES = set("""
පීටර් ලයනල් ජෝ වික්ටර් ජෝශප් ජෝසප් ජෝෂප් සාලිය ටෝනි පෝල් නීල් පිලිප් පීතර එරික් පර්සි බේත් රෝයි ඇලෙක්සැන්ඩර් බර්නාඩ්
හෙක්ටර් ස්ටීවන් මලික් බ්ලේක් ඩැනියෙල් ඩැනියල් කොස්තා මෙල් වින්සන්ට් රොන් කේට් ඇඩම්ස් ශීලා ෂාරුක් බ්‍රයන් වෝනර් පාම ස්ටීව්
රොඩ්නි ඇඩම් ආදම් ඇනා ආනා අන්නා ජේන් කෙලී බ්‍රැඩ් බෙනඩික්ට් ඇන්ඩි හෝම්ස් බෙන්ජමින් ජොනී ඩාවින් රෙජී තෙරේසා කේන් ග්‍රැහැම්
රෙක්ස් සිද් හෙලන් ලෝරා නොයෙල් ක්ලින්ට් බැරැක් ඩේවි අයිරින් ඩේව් නික් ඕමාර් එමා ජිමී පටේල් ජෙෆ් ටෙඩී බේලි ෆ්‍රෑන්ක්ලින්
කාරා මාර්ටින් ලෙස්ලි ජේම්ස් මයිකල් තෝමස් ඩේවිඩ් ජෝර්ජ් විලියම් චාල්ස් ජැක්සන් එඩ්වඩ් හිට්ලර් ගාන්ධි ඩයස් සිරිල් මර්වින්
ජිනීවා ජිනීවාහි නිව්යෝර්ක් නිව්යෝක් යෝර්ක් හොංකොං සිම්බාබ්වේ වොෂින්ටනය ඕලන්ද සුඩානය ටිබෙටය ජෝර්දානය රියෝ මැන්චෙස්ටර්
ඝානාව මොරොක්කෝව ජැමෙයිකාව ජැමෙයිකාවේ ජැමෙයිකා බොලිවියාව අයිස්ලන්තය ලන්ඩන් ලන්ඩනයේ ඩලස් මුම්බායි චෙන්නායි
කන්තලේ නිල්මිණි මඩකළපු මූන් රාජ් ශිව පරණවිතාන බුෂ් කෙහෙළිය බස්නායක
තුෂාරය අබ ලයිෆ් ඉන්ෂුවරන්ස් වික්ටෝරියා නෝමන් සල්මන් සුමි මැදවච්චිය ජාඇල බිබිල ස්මිත් නෙල්සන් අප්පුහාමි මාටින්
ජයවික්‍රම දුෂ්මන්ත චාමින්ද රෝසි
""".split())
# Past rank 5600, by hand: names (people, places, teams, brands) and pieces of words and of English the list had as words.
NAMES |= set("""
තුර්කි ලේක් මැඩෝනා ඊළම ලකී බෝල්ට් සායිෆ් අයින්ස්ටයින් බෙන් කිං කුක් පැලවත්ත වොෂින්ටන් හේවාවිතාරණ දෙහිඅත්තකණ්ඩිය ලයන්ස්
හරීන් වයිස් කෝල්ට්ස් මාර්ක් මොරගහකන්ද චාමික බෙන්ස් රොජර් හිල් මොරිස් හඟුරන්කෙත උපතිස්ස ස්කොට් ෆීල්ඩ් සුඩාන එමිරේට්ස් ලාඩන්
සජින් ටයිටැනික් ගයනා සීසර් අලගියවන්න සෙන්ටර් සැමී ඔස්කාර් අලුත්වැව ටිබෙට් එඩී අයිවන් රාම් නේටෝ කැරොල් නාත්තන්ඩිය සාලි ටොම්
ශංකර් මාදුළුවාවේ පැසිපික් ෂා මෝටර්ස් නකල්ස් බ්ලැක් ලිනක්ස් යක්කල ජෝර්දාන ෂෝන් ඇෆ්ගන් ෂෙල් බ්‍රවුන් මාලි චිලී දේවිකා ග්‍රීන්
හැරිස් කළුගඟ කැපිටල් වොෂිංටනය රයිට් අත්ලාන්තික් ජොනතන් හඳගම ලියෝ කහතුඩුව දඹාන ජාවා ආර්ජන්ටිනාව ඔලිවර් වොරියර්ස් ජෝන්ස්
ට්විටර් මැක් මැනිං මැක්ස් පටෙල් මොනා කලුතර කාලි ලුනාව හර්බට් වෝන් කෙසෙල්වත්ත සෙව්වන්දි කොරිය මේසන් දිගාමඩුල්ල එයාර්ලයින්ස්
රයිස් පාවුළු පේදුරු මුවර්ස් චැලෙන්ජර්ස් ඩෝල්ටන් පුල්ලේ ජිම් ලෝඩ්ස් කාසල් ෆොක්ස් හංගේරියාව නයිල් චේ මිලර් ප්‍රගීත් ගිරිතලේ
අර්ල් කාවින්ද විරා මැක්ස්වෙල් ඉරණමඩු ඩේල් මෝගන් මේන් විලී ඩේවිස් තොටවත්ත ඔස්කා පෙරී ස්ටීල් ශිවා බගවන්තලාව පැස්කුවල් මාෂ්
වෝල්ට් කුසිනාරාව ලේන් රේන් කාටර් තිවංක ඩීන් උදයංග අරංගල හාඩි ඊගල් සික් බින්ලාඩන් කොංගෝ වැලිවත්ත වාකරේ ස්කයි මවුන්ටන්
ප්‍රසිඩන්ට්ස් ෂැංහයි මාඕ ටෙක්සාස් ලෝඩ් රෝයල්ස් පැකර් මිල්ස් හෙල් ස්ටේන් වින්ග් සේමගේ ගිනියාව අරිසෙන් කොලින්ස් එදිරිසූරිය
ෆෝඩ් මුවර් ලියොන් ගෝල්ෆේස් රීඩ් ඩෙල් ග්ලෙන් සනී බ්ලැක්ස් ඇන්ඩ්‍රොයිඩ් ජොං වොයිස් ගගා බ්‍රවුන්ස් තැචර් හයිඩ් ඩ්‍රාකේ
ෆීනික්ස් ලිබර්ටි මයිලෝ ඕලන්දය ඉන්ටෙල් ඩේසි එක්ස්පී ලූක් පොටර් කෙන් වනාතවිල්ලුව හොං කෙන්ට් හෝල්ට් මැගී බාබුල් බෙටි වාද්දූව
මාලිගාතැන්න රෝසා බේකර් වීනස් වෝල් හාපර් ඒබී යැං බොබී බ්‍රෝඩ්වේ ගාඩියන් කිටි ඔබ්සර්වර් ග්‍රෙහැම් ටීනා කල්කුඩා නිව්ගිනියාව
මුලර් ස්කයිප් මනී ලෝටස් ජෙසී හොන්ඩා නිනා කූපර් මැනිලා නිව්යෝර්ක්හි හෝමර් වේඩ් ජුවාම් ඔමාර් අබේවික්‍රමයන් ක්ලෙමන්ට් ක්‍රෙග්
හේවාපතිරණ ජෙනී මොරායස් සමී කොච් ඩෙරික් වොරන් බර්ටන් මරීනා රිඡ්වේ රවීන් යෝක් ස්පෙන්සර් ක්ලෙයාර් ග්‍රැමී ෆ්ලෝරා යූරි
හන්ගේරියාව
""".split())
NOT_WORDS |= set("""
ඩීඑස් කරුවා ගග් දෝත් හන් සැ රේ ජින් ටයිම් දමම ටත් එහ් බයි ඩේ සැන් බලන්නසංස්කරණය මෑන්ස් සයිඩ් සයිස් සැත ගේ් ඩයි සංස් ෂී
ඔස්ට් මනි නිගා යාල් චන් ඩැහැ චි සූ ඇතතවද ලිත ඩෙප් මිස්ට පංෙච්න්ද්‍රිය වොච් ටක් වෝ පේ කොම් බූ හික් ලනිප ෂින් පිප් සෙස් ලීල්
රී චූ හෙඩ් සූර් තී දොං බිං ඩෝ කොළනවා
""".split())
# Past rank 7800, by hand: more names, English words written in Sinhala letters (චීෆ්, ස්කෝර්), pieces and slurs.
NAMES |= set("""
සංයුත්ත අවුකන මධුවන්ති මෙතෝදිස්ත බාබා වැලන්ටයින් බට්ලර් ආලවක මිස්සක කිරිවත්තුඩුව සංඝරක්ඛිත පාදෙනිය කොණ්ඩඤ්ඤ මිරිසවැටිය
බුද්ධිකා සිංඤෝ කුවේරයා විපස්සී මුලතිවු බෝගහවත්ත තමන්කඩුව සිහළ සුලෝචනා හංසිකා ඇමසන් සුභාෂිණි නදීර උමයංගනාව ජුවන් වරාවැව
සුරංගි බ්‍රෙට් බෝයිං ෆයර්ෆොක්ස් නැන්සි පදුමුත්තර කයිල් ක්‍රේග් කැරොලින් චැඩ් ටානියා අයිසිස් ක්ලයිව් ජෝතිය පුෂ්පිකා සැන්ඩි
හැම්ලට් මෝනා දෙල්තොට බොනී තරිදු ඩිකන්ස් මලී දෙයියන්දර ටෙරී රික් ජුවාන් වෙරෝනිකා ගිල්බට් සෝබර්ස් හුණුවටයේ බටලන්ද ජෙරී චාලට්
කොකාකෝලා තිමති පිලිප්ස් අභයාරාම සුලෝචන දුමිඳු කොටියාකුඹුර පින්වත්ත සන්රයිසස් ලුසී රොජර්ස් රීස් හෝලි ඔඩිසි බොතම් වෙබර්
මාර්ෂ් නදිනි සඟබෝ ඥානවිමල හල්මිල්ලෑව ලිලී ගුහසීව කොලරාඩෝ කාර්ල් ජානි චලනි සුසීම ලීමා මර්කරි දෙව්මිණි දිවාගුහාව කදිරේෂන්
ඇබට් මැජෙස්ටික් මැක්ස්වල් ස්ටෙලා බාරොන් දෙව්දතුන් ජිනා ජේඩ් තොටවත්තයන් බෝමන්
""".split())
NOT_WORDS |= set("""
ක්‍රීය චීෆ් ඇල්ෆා දීපං බෝයි කෝක් අරඹය එක්ස්පෝ සෙන්ටි රෝවරය මැට් ස්කෝර් බේස් නෙට් හම්බයා හනි බැසයන ඩවුන්ලෝඩ් වාදීන් බුකී
ස්ටයිල් පොයින්ට් අබා කෑන් සීසන් සුදෝ බ්ලොක් විසිපන් ට්‍රොට් සිහල බේස්ලයින් යොදය ලාෆ් කොළන් පික්චර් තමුසේ කෲස් ලයිව් බීට්
නෙගටිව් රයිඩර් කාරයො කෝන් අප්සෙට් ගර්ල් වේදීන් ගැමා බියුටි ගැළ යුවාන් කැන්ඩි ඉංජිනියරින් රඹෑව මිරර් පුල් සින්න ඩ්‍රයිව්
ලෙදර් හතිය ප්ලොට් ඕෆ් කොමඩි මොළවා උනුන් බූට් සවුන්ඩ් ටෝන් ඇත්තො ෆ්ලෑෂ් ස්ලෑම් දුක්ඛං නේචර් රොටරි ග්ලෝබ් විෂුවල් චැට් අයිවරි
පැක් මාකර් ඩ්‍රයිවර් වීල් ඔන්ලයින් සූට් මැනේජර් කූල් කොස්මික් ස්ක්‍රීන් කොපර් රූට් ෆැක්ටරි පොකට් එන්ටර්ටේන්මන්ට් පික්සෙල්
රජවත්තේ තිරියාය තලෙයි වුඩ් බෲස් පේෂ ට්‍රැක් ඇළහැර හයිබ්‍රිඩ් පැට්‍රල් විරිය ගාමා පෑම් රොඩී හුදී පොළා තළ පීක් හත්තිය ඒස්
ස්ක්‍රිප්ට් ඩීමන් බ්ලූස් පක රැග් නඩුකාරය රිංගින් පික්චර්ස් මූඩි සේල් බෝඩිං චේන් පයිය කොන්සර්වේටිව් පැටී පිළිගැන් අයිල්
අවුරා නත්ථි සපරමාදු බෙරි රෝල්ස් වගුරන පැලස් කඩිති ටයිගර් ස්ට්‍රීට් ඕඩියන්ස් නරගය කේප් පරමං සින් තරා එන්ටර් සේක්වා ලොබි පෝක්
ජෝස් ප්ලාසා වික් බිල්බෝඩ් පරමා පියර් වෝකර් හෙවිවේට් අවිශ්ක රොබ් චිකන් ෆෝමියුලා ගැනුනි ලාස් චිං දුක්ඛා ගොන්නු ෂේක් ආමය හුක්
රීලෝඩ් පෝට්‍රේට් බ්ලඩ් දහනම ෆේරි ඔරේන්ජ් ෆේල් ක්ලැසික් දියෙස් ෆින්ච් මයියා ෂෙඩ් හව් බැලන්ස් ප්ලග් බාන්ස් ස්පීඩ් වෙනවාමම
නෙස් ස්මයිල් ඩිංගි ෆෝම් කේටරින් ද්වන්ධ උපේක්ඛා ලෙවල් ෂේප් විකි බුකිය රෝවර් ක්වීන් මරක්කලය ඔටෝමොබයිල් සැලියුට් හුඩ් බොයිල්
ගාඩ් ට්‍රැවල්ස් බූලි බීන් තමුසෙලා ඔරියන්ට් රෝච් අටියෙනි ලොබිය ස්වීප් සමහන් මංගාව සොලිඩ් එයාර්පෝට් නරග චැසි බුර ස්පේස්
යුනිෆෝම් ඔබ්සවර් බේස කෝඩ් පීස් බර්ත් රෙස්ටුරන්ට් වොෂ් චාජර්ස් ඩෝං ඉම්පීරියල් උවන ස්ටම්ප් රෙස්ට් ගෝඩ් ලාෆ්ස් පෝලෝ ක්‍රිස්ටල්
කෝච් දනවන්නක් හිප් හ්ම් පේමන්ට් ස්ලිප් ඇරෝ පැරඩයිස් බ්‍රදර්ස් ලිත් ලෙමන් ස්වං බොලේ චාර්ටඩ් සිඹ ක්වීන්ස් කරුවෙකි ඊගල්ස්
මේන්තුව වෑකන්ද එජ් ගැනුනේ එම්පයර් වගුරා බයෝග්‍රෆි ලයිනර් විස්ටා දෙදහ පාපං කාවා ඩොක් ලෝන් සින්ග් රෝලර් පෝට් අනූනවයෙන් ආමර්
ටෝක්ස් වයිල්ඩ් හං පූල් චාර්ජර්ස් නෑමං සාග් ටැප් ඩික් මාස්ටර්ස් මන්ගා විකිය ගයිඩ් තුලාන උදු ඩීල් ස්ටෙයින් මෝටර්වේස් ෂිප්
ෆ්ලයි මෙඩිකල් රං මීර් නැංජින් ඉගැන් ඩිෆෙන්ඩර් පිංචක් රුස් ලයින්ස් බග් මොටෝ ඩක් ඩ්‍රොප් හෙයාර් බොං බේකර්ස් පයිලට් හෙළිය සෙමි
ඔමේගා රොදක් වෝක් සුං චෙ විහරති හොප් සෝත මංගා ටිං අගෙයි ජිප්සීස් ඩෙයාර් ලීස් සේන් ට්‍රැෆික් යෝකර් චැලෙන්ජර් කේකේ පේන්
රියලිටි ප්ලේන්ටි ස්පා වේන් සෝන් පන්ක් මූඩ් කියුබික් රැහැ ගැනී බුලට් පිග්
""".split())
NOT_WORDS |= NAMES
# A verbal noun's endings, which take a noun's cases (හැඟීම: හැඟීමක්, රැස්වීම: රැස්වීමේදී).
VERBAL_NOUN_ENDINGS = ("ීම", "ෑම", "ීම්", "ුම")
# Endings only a verb's forms have (a verb's -ා, -ල, -න, -මු forms are often nouns: පුරා, අසල, ඔතන, පළමු).
VERBAL_TAILS = ("මින්", "න්න", "න්නේ", "න්නට", "ද්දී", "නකොට", "ූ", "ුවා", "ුවේ", "ුවේය", "ීම", "ීමට", "ීමේ", "ීමෙන්", "ුණා",
                "ුණු", "ුණේ", "ිලා")
# More endings that make a verb's rule form surely its: the participle and the written past (නැගිටලා, නැටවිය).
SURE_VERB_TAILS = ("ලා", "ිය", "ීය")
# Literary verbs the pack lacks, and the spoken verb they are (ගසනවා: ගහනවා).
LITERARY_VERBS = {"ගසනවා": "ගහනවා", "අසනවා": "අහනවා", "සාදනවා": "හදනවා"}
# One word's spellings and forms the rules keep apart, by hand: spelling or form -> the word.
FOLDS = {
    # A noun's definite, plural, indefinite or case form, an adjective in -ු beside its noun, glossed apart from it.
    "සාමාන්‍යය": "සාමාන්‍ය", "ආරම්භය": "ආරම්භ", "උත්සාහය": "උත්සාහ", "අරමුණු": "අරමුණ", "ටිකක්": "ටික", "දකුණ": "දකුණු",
    "සතුටු": "සතුට", "දස": "දහය", "වහන්සේලා": "වහන්සේ", "නිසයි": "නිසා", "මුහුද": "මුහුදු", "සති": "සතිය",
    "වැරදි": "වැරැද්ද", "වැරැදි": "වැරැද්ද", "කටයුත්ත": "කටයුතු", "බුදුන්": "බුදු", "අයකු": "අය", "නියමිතය": "නියමිත",
    # Verb forms: the literary past, the participle before හැකි and යුතු, the absolutive.
    "යෙදී": "යෙදෙනවා", "සැලකිය": "සලකනවා", "ලැබීය": "ලබනවා", "රැක": "රකිනවා", "පැවැසීය": "පවසනවා", "තියා": "තබනවා",
    "දැකිය": "දකිනවා", "නොවී": "වෙනවා", "වනුයේ": "වෙනවා", "තිබු": "තිබෙනවා", "මියගොස්": "මිය",
    # Spellings and spoken forms.
    "බිරිඳ": "බිරිය", "කාරණාව": "කාරණය", "රහ": "රස", "බෑ": "බැහැ", "කාලෙ": "කාලය", "නෙමෙයි": "නෙවෙයි",
    "නගනවා": "නඟනවා", "ජෙනරාල්": "ජනරාල්", "නිමා": "නිම", "නැතුව": "නැති", "නැතැයි": "නැත", "බැව්": "බව",
    "කොහොමද": "කොහොම", "මාධ්‍යය": "මාධ්‍ය", "රාත්‍රිය": "රාත්‍රී", "භාරය": "භාර", "සම්බන්ධය": "සම්බන්ධ", "කඳු": "කන්ද",
    "සමහරු": "සමහර", "අධිකාරි": "අධිකාරිය", "රජතුමා": "රජ", "තාත්ත": "තාත්තා", "අයිය": "අයියා", "තරහා": "තරහ",
    "හඩ": "හඬ", "මමම": "මම", "අයෙක්": "අය", "ගෙවල්": "ගෙදර", "දේශනය": "දේශනාව", "ගායනය": "ගායනා", "සංචාරකයා": "සංචාරක",
    "මහජනතාව": "මහජන", "දැනටමත්": "දැනට",
    # Spellings the pack glosses apart (ධූරය "office", ධුරය "position"), and spoken ones (අනික, අනිත් of අනෙක).
    "ධූරය": "ධුරය", "අනික": "අනෙක", "අනික්": "අනෙක", "අනිත්": "අනෙක", "නැමැති": "නමැති", "ස්වාභාවික": "ස්වභාවික",
    # Forms the rules leave apart: a compound verb's literary absolutive, a clitic, an indefinite.
    "ලක්ව": "ලක්වූ", "ලස්සනයි": "ලස්සන", "බලපෑමක්": "බලපෑම්", "අවදානමක්": "අවදානම", "පුදුමයක්": "පුදුම",
    "අනිවාර්ය": "අනිවාර්යය", "පණිවිඩය": "පණිවුඩය", "සුවිශේෂ": "සුවිශේෂී", "පේනවා": "පෙනෙනවා", "මුණ": "මුහුණ",
    "මූණ": "මුහුණ", "හඳුනාගත": "හඳුනා", "ඉතිං": "ඉතින්", "වැඩිහිටි": "වැඩිහිටියන්", "තාම": "තව", "විකිණීම": "විකුණනවා",
    "හෙළිවී": "හෙළි", "සඳහන්ය": "සඳහන්", "පාර්ශවය": "පාර්ශ්වය", "අයිති": "අයිතිය", "පහරදී": "පහර", "කැලය": "කැලෑව",
    "අංගය": "අංග", "පිරිසුදු": "පිරිසිදු", "වෙනස්වීම්": "වෙනස", "ඉගෙනුම": "ඉගෙන", "පළමුවැනි": "පළමු",
    # Spoken forms and spellings the writers met as words of their own (නං of නම්, මවු of මව, පාසැල of පාසල).
    "නං": "නම්", "මවු": "මව", "දවල්": "දහවල්", "දවල": "දහවල්", "පාසැල": "පාසල", "සිනහ": "සිනා", "ගෙට": "ගෙය",
    "නිවෙස": "නිවස", "හුඟාක්": "හුඟ", "ගොඩාක්": "ගොඩ", "රගර්": "රග්බි", "ලාංකේය": "ලාංකික", "ලාංකීය": "ලාංකික",
    "ඇමෙරිකානු": "ඇමරිකානු", "අමෙරිකානු": "ඇමරිකානු", "ඇමරිකන්": "ඇමරිකානු", "යුරෝපා": "යුරෝපීය", "ළමය": "ළමයා",
    "දිනෙක": "දිනය", "අයෙකු": "අය", "කිසිවෙකු": "කිසිවෙක්", "කිසිවකු": "කිසිවෙක්", "ශක්ති": "ශක්තිය", "මීටර": "මීටර්",
    "යුධ": "යුද", "තොරතුර": "තොරතුරු", "පාරවල්": "පාර", "ජුලි": "ජූලි", "ප්‍රධානතම": "ප්‍රධාන", "විශිෂ්ටතම": "විශිෂ්ට",
    "ඇතැමුන්": "ඇතැම්", "දමිළ": "දෙමළ", "ආසියාතික": "ආසියානු", "නෙමේ": "නෙවෙයි", "සම්පත": "සම්පත්", "දරුවො": "දරුවා",
    "නිසාවෙන්": "නිසා", "පුරාවට": "පුරා", "ගෙනා": "ගෙනෙනවා", "ගෙනැවිත්": "ගෙනෙනවා", "ඇතුළත්ව": "ඇතුළත්",
    "බැවිනි": "බැවින්", "ඥාති": "ඥාතියා", "ඥාතීන්": "ඥාතියා", "කෘති": "කෘතිය", "ආශා": "ආශාව",
    "රහතන්": "රහත්", "තුර": "තුරු", "මණ්ඩලයීය": "මණ්ඩලීය", "වැහි": "වැසි", "අත්‍යාවශ්‍ය": "අත්‍යවශ්‍ය", "බත": "බත්",
    "වෙළඳාම": "වෙළෙඳාම", "මන": "මනස", "බලවතුන්": "බලවත්", "දෙමවුපියන්": "දෙමව්පියන්", "පිවිස": "පිවිසි",
    "චිත්‍රපටිය": "චිත්‍රපටය", "රැස්ව": "රැස්", "රෑට": "රෑ", "හඳුනාගැනීම්": "හඳුනා", "උයන්": "උයන", "රැජන": "රැජින",
    "හමාරක": "හමාරය", "අත්අඩංගුවට": "අත්අඩංගුව", "සීමාවන": "සීමාව", "තොටුපොළ": "තොටුපළ", "පිං": "පින",
    "ලියවුණු": "ලියැවුණු", "දෙනකුගෙන්": "දෙනා", "යටත්ව": "යටත්", "යුතුමය": "යුතු", "බේර": "බේරා", "ඇතු": "ඇතා",
    "ඉරියව්ව": "ඉරියව්", "අකැමැති": "අකමැති", "ගුරුවරියක්": "ගුරුවරිය", "ප්‍රමුඛතාවය": "ප්‍රමුඛත්වය",
    "රැස්වීමක": "රැස්වෙනවා", "ද්වේෂය": "ද්වේශය", "එකඟත්වය": "එකඟතාවය", "හැඳින්වීම්": "හඳුන්වනවා", "වැඩිමල්": "වැඩිමහල්",
    "සූදානම්ව": "සූදානම", "කොමිසන්": "කොමිෂන්", "නරඹන්නන්": "නරඹනවා", "මිහිර": "මිහිරි",
    "ඉපදුන": "ඉපදෙන", "නිදසුන්": "නිදසුන", "නිදසුනක්": "නිදසුන", "පිළිගැනේ": "පිළිගන්නවා", "ඉදිරිපත්වී": "ඉදිරිපත්",
    "පාක්ෂිකයන්": "පාක්ෂික", "නිකං": "නිකම්", "කුරුලු": "කුරුල්ලා", "දෙව්": "දෙවියා", "හිමිවරුන්": "හිමියා", "ගාණක්": "ගණන",
    "හුදකලාව": "හුදෙකලා", "තණ්හාය": "තණ්හාව", "ගණයට": "ගණය", "දැමිය": "දමනවා", "ඉංගිරිසි": "ඉංග්‍රීසි",
    "හාමුදුරුවො": "හාමුදුරුවෝ", "මවුවරුන්": "මව", "පමා": "ප්‍රමාද", "ගං": "ගඟ", "පැත්තෙ": "පැත්ත", "අවියක්": "අවි",
    "දෙපාර්ශවය": "දෙපාර්ශ්වය", "පරදා": "පරදවා",
    # Spoken forms, spellings and forms the 4100–4300 writers had to skip (පහුගිය of පසුගිය, සමස්ථ of සමස්ත, පෙල of පෙළ).
    "පහුගිය": "පසුගිය", "සමස්ථ": "සමස්ත", "පෙල": "පෙළ", "උපයෝගි": "උපයෝගී", "රජවරු": "රජ", "ගසන": "ගහනවා",
    "බැලු": "බලනවා", "බැහැලා": "බහින්න", "යන්": "යනවා", "ඇඳල": "ඇඳලා", "සොබාදහම": "සොබා", "විඳලා": "විඳිනවා",
    "යොදාගත": "යොදනවා", "කැස්බෑවා": "කැස්බෑ", "දුර්වලතාවය": "දුර්වලතා", "නැන්ද": "නැන්දා", "එළදෙනුන්": "එළ",
    "උසස්වීමක්": "උසස්වීම්",
    # And past rank 4500: spellings (අක්‍රිය of අක්‍රීය, වෙළද of වෙළඳ, හදුනාගන්නවා of හඳුනා), cases and plurals (රජුන්, දේකට,
    # අවස්ථාවන්හිදී), verb forms (වින්ද, ගෙනාවා, ගිහිල්ල) and compound verbs (අයත්වේ, දියුණුවන, ගිනිගන්නවා).
    "හැදින්": "හඳුන්වනවා", "හදුනාගන්නවා": "හඳුනා", "කොල": "කොළ", "අතුරුදහන්": "අතුරුදන්", "අතුරුදන්ව": "අතුරුදන්",
    "කොටුවෙලා": "කොටුව", "කොටුවී": "කොටුව", "නැවැත": "නැවත", "හිමිවරු": "හිමියා", "හිමිය": "හිමියා", "අක්‍රිය": "අක්‍රීය",
    "ඇරඹි": "අරඹනවා", "දැක්වු": "දක්වනවා", "නමිනි": "නම", "හාමුදුරුවනේ": "හාමුදුරුවෝ", "රජුන්": "රජ",
    "මන්ත්‍රි": "මන්ත්‍රී", "වළකිනවා": "වළකා", "වෙළද": "වෙළඳ", "අයැදුම්පත": "අයදුම්පත", "වුනත්": "වෙනවා",
    "ගෙනාවා": "ගෙනෙනවා", "ගිහිල්ල": "යනවා", "දේකට": "දේ", "බලධාරීහු": "බලධාරීන්", "බලධාරීන්ගෙන්": "බලධාරීන්",
    "දෙන්නැයි": "දෙනවා", "පොලි": "පොලී", "අවස්ථාවන්හිදී": "අවස්ථාව", "දෙදහසක": "දෙදහස්", "බේරාගත": "බේරා",
    "වින්ද": "විඳිනවා", "වනාහී": "වනාහි", "ප්‍රවීන": "ප්‍රවීණ", "ත්‍රීරෝද": "ත්‍රිරෝද", "දියුණුවන": "දියුණුව",
    "සිසුහු": "සිසුවා", "හැදෑරූ": "හැදෑරුවා", "කිසිදාක": "කිසිදා", "කෑගසනවා": "කෑගහනවා", "එදත්": "එදා",
    "ගිනිගන්නවා": "ගිනි", "ගොඩනැගී": "ගොඩනැඟෙනවා", "ප්‍රාදේශිය": "ප්‍රාදේශීය", "නිලධාරිවරයා": "නිලධාරියා",
    "බැඳලා": "බඳිනවා", "අයත්වේ": "අය",
    # Spellings past rank 4500 (ණ/න, ළ/ල, ඳ/ද, ී/ි, ැ, ථ/ත: ප්‍රමානය, සැනින්, කථාබහ), the written past in -ිය, -ීය (විමසිය,
    # යැවිය), cases and plurals (තමනට, පහරවල්) and compound verbs (පිටකරනවා).
    "ප්‍රමානය": "ප්‍රමාණය", "පුර්ණ": "පූර්ණ", "කැදවා": "කැඳවා", "වෙළෙද": "වෙළෙඳ", "අඩපන": "අඩපණ", "අළෙවි": "අලෙවි",
    "කානු": "කාණු", "කඩුළු": "කඩුලු", "සැනින්": "සැණින්", "රූපලාවන්‍ය": "රූපලාවණ්‍ය", "සමුහය": "සමූහය",
    "කථාකරනවා": "කතාකරනවා", "කථාබහ": "කතාබහ", "සිගරැට්": "සිගරට්", "ප්‍රභල": "ප්‍රබල", "අයැදුම්": "අයදුම්",
    "ප්‍රතිසංධානය": "ප්‍රතිසන්ධානය", "පිළිඹිබු": "පිළිබිඹු", "මුලදි": "මුල", "කොතන": "කොතැන", "දැං": "දැන්", "දං": "දැන්",
    "එළඹි": "එළැඹි", "ශූරතාවය": "ශූරතාව", "ශුරතාවය": "ශූරතාව", "දන්සැල": "දන්සල", "සන්දේශය": "සංදේශය",
    "සමුහාණ්ඩුව": "සමූහාණ්ඩුව", "ඇතුලට": "ඇතුළ", "ගර්භනී": "ගර්භණී", "මුල්‍යමය": "මූල්‍යමය", "කෙළෙස්": "කෙලෙස්",
    "ළැදි": "ලැදි", "ගැනු": "ගෑනු", "තළනවා": "තලනවා", "අපුරු": "අපූරු", "ස්තූතිවන්ත": "ස්තුතිවන්ත", "ගොඩනැගිය": "ගොඩනැඟිය",
    "ඇරැඹේ": "ඇරඹේ", "ඥාණය": "ඥානය", "පෙරැළිය": "පෙරළිය", "පළිහවඩන": "පලිහවඩන", "සංහිදියාව": "සංහිඳියාව", "සඟයා": "සගයා",
    "ඇවිලී": "ඇවිළී", "මැඬලීමට": "මැඩලීමට", "පැවැතුම්": "පැවතුම්", "ගනණය": "ගණනය", "පිඩනය": "පීඩනය", "පැළෙනවා": "පැලෙනවා",
    "ගොඩනැඟු": "ගොඩනැගූ", "උනු": "උණු", "ප්‍රශස්ථ": "ප්‍රශස්ත", "සැනෙකින්": "සැණෙකින්", "කථාන්දර": "කතාන්දර",
    "තුණුරුවන්": "තුනුරුවන්", "ග්‍රහනය": "ග්‍රහණය", "ඒකළ": "ඒකල", "ඉපැදුණු": "ඉපදුණු", "උඳුන": "උදුන",
    "අලෙවිසැල්": "අලෙවිසල්", "හුනු": "හුණු", "හෙලිදරව්": "හෙළිදරව්", "සබැදි": "සබැඳි", "ලියැවිලා": "ලියවිලා",
    "මඩම්": "මැඩම්", "ඌණ": "ඌන", "විමසිය": "විමසනවා", "විමසීය": "විමසනවා", "දැමීය": "දමනවා", "යැවිය": "යවනවා",
    "විසඳිය": "විසඳනවා", "එවිය": "එවනවා", "තමනට": "තමන්", "නිකමට": "නිකම්", "පහරවල්": "පහර", "කොල්ලන්": "කොල්ලා",
    "දෑසට": "දෑස්", "අත්විඳීම": "අත්විඳිනවා", "ප්‍රතිවාදී": "ප්‍රතිවාදියා", "චූදිත": "චූදිතයා", "යහළු": "යහළුවා",
    "පරීක්‍ෂණවලදී": "පරීක්ෂණය", "මහත්වරුන්ට": "මහතා", "මොකද්ද": "මොකක්", "සිටිනුයේ": "සිටිනවා", "වගේමයි": "වගේ",
    "හඳුන්වාදී": "හඳුන්වනවා", "දුප්පතුන්": "දුප්පත්", "පැවැතීම": "පවතිනවා", "දැනුම්දී": "දැනුම", "ක්‍රමවත්ව": "ක්‍රමය",
    "සම්බන්ධන්": "සම්බන්ධ", "පළවෙනි": "පළමු", "සිසුනට": "සිසුවා", "පරීක්‍ෂාවට": "පරීක්ෂා", "ඈත්ව": "ඈත", "පොළවට": "පොළ",
    "සිදුවන්න": "සිදු", "අවදානමකය": "අවදානම", "ඇතුළුවන": "ඇතුළු", "පියවරුන්": "පියා", "මෙහෙන්": "මෙහෙ",
    "පෙන්වාදී": "පෙන්වනවා", "ගන්ට": "ගන්නවා", "මොනවට": "මොනවා", "මොනවගේ": "මොනවා", "ඇරැයුම": "ඇරයුම",
    "කුකුල්": "කුකුළා", "මියගියාය": "මියගිය", "ඇසීය": "අහනවා", "පොළවේ": "පොළ", "අඩංගුය": "අඩංගු", "අවධානමක්": "අවදානම",
    "දායකවන්න": "දායකයා", "කියව": "කියවනවා", "එකතුවන": "එකතු", "බෙහෙතක්": "බෙහෙත්", "විශ්වවිද්‍යාලයයේ": "විශ්වවිද්‍යාලය",
    "මෙතැනදි": "මෙතැන", "ගැබ්ව": "ගැබ", "ගැබ්වී": "ගැබ", "ඇවිදිය": "ඇවිදිනවා", "අඟලක්": "අඟල්", "බළල්": "බළලා",
    "කොහෙන්ද": "කොහෙන්", "අමුත්තක්": "අමුත්තා", "කරන්නෙමු": "කරනවා", "හරකුන්": "හරක්", "අමතමිනි": "අමතා",
    "කෙල්ලන්": "කෙල්ල", "අල්ලසක්": "අල්ලස්", "බලාපොරොත්තුවන": "බලාපොරොත්තු", "හසුවන": "හසුව", "සලසයි": "සලසා",
    "මායාවක්": "මායා", "නොහඳුනන": "හඳුනන", "සමාවෙන්න": "සමාව", "හිතන්": "හිතනවා", "පිසූ": "පිස",
    "ඇතුළෙ": "ඇතුළ", "එහේ": "එහෙ",
    "ජනප්‍රවාද": "ජනප්‍රවාදය", "මාරුකර": "මාරු", "පිටකරනවා": "පිට", "තැත්කරනවා": "තැත්", "පත්වු": "පත්",
}
# Past rank 5600, by hand: spoken forms, spellings, cases, plurals and verb forms the list had as words of their own
# (ගුවන්යානා of ගුවන්යානය, හැගෙනවා of හැඟෙනවා, ඇසු of අහනවා, තියල of තබනවා).
FOLDS.update({
    "ජෙනරාල්වරයා": "ජනරාල්වරයා", "හැගෙනවා": "හැඟෙනවා", "නැගිටනවා": "නැගිටිනවා", "අඩනවා": "අඬනවා", "ගොඩනංවා": "ගොඩනඟනවා",
    "ගොඩනැඟිය": "ගොඩනඟනවා", "ගුවන්යානා": "ගුවන්යානය", "නොවැළැක්විය": "වළක්වනවා", "තියල": "තබනවා", "බැද": "බදිනවා",
    "ඇඳන්": "ඇඳ", "තේරුම්ගත": "තේරුම්ගන්නවා", "නොරහසකි": "රහස", "මඟහරවා": "මඟහරිනවා", "හැරියා": "හරිනවා",
    "සාමාජිකාවන්": "සාමාජිකයා", "පුතණුවන්": "පුතා", "දමේ": "දමනවා", "මෙටි්‍රක්": "මෙට්‍රික්", "සද්දෙ": "සද්ද",
    "සපුරාලීමට": "සපුරාලනවා", "ඇසු": "අහනවා", "ඉපදිලා": "ඉපදෙන", "අයත්ය": "අය", "බැස්ස": "බහිනවා", "ගිලා": "ගිලිනවා",
    "කැමැත්තෙමි": "කැමැති", "වේදැයි": "වෙනවා", "එසේය": "එසේ", "ලිවිය": "ලියනවා", "ගෑවේ": "ගානවා", "ගනීවි": "ගන්නවා",
    "ගෙනඒම": "ගෙනෙනවා", "නැගලා": "නගිනවා", "කැරගෙන": "කරනවා", "වත්තෙ": "වතු", "කියු": "කියනවා", "වැරැදිය": "වැරැද්ද",
    "නිර්මාන": "නිර්මාණය", "බාරගත": "භාරගන්නවා", "පුතාලා": "පුතා", "කෙරෙනුයේ": "කෙරෙනවා", "එව්වා": "එවනවා",
    "කථානායකතුමනි": "කථානායකතුමා", "කවරකු": "කවරෙක්", "ඉගැන්නුවා": "උගන්වනවා", "ජාතියෙ": "ජාතිය", "කෙල්ලෙ": "කෙල්ල",
    "දෙවිඳුන්": "දෙවියා", "ඇසිය": "අහනවා", "ගැයු": "ගයනවා", "පාලු": "පාළුව", "ඇතිවු": "ඇතිවෙනවා", "ලීවේ": "ලියනවා",
    "දිව්වා": "දුවනවා", "අයියෙ": "අයියා", "ගළපනවා": "ගලපනවා", "කොණ්ඩෙ": "කොණ්ඩය", "සාක්‍ෂිකරු": "සාක්ෂිකරුවා",
    "පිරිනැමුවා": "පිරිනමනවා", "බිදී": "බිඳෙනවා", "හිටනවා": "හිටිනවා", "සෙවිය": "සොයනවා", "ඇහැව්වා": "අහනවා",
    "පන්තියෙ": "පන්ති", "ගෙනැ": "ගෙනෙනවා", "උපන්නා": "උපදිනවා", "ලබාදීලා": "ලබාදෙනවා", "දගලන": "දඟලනවා", "කවුදෝ": "කවුද",
    "තැබෙන": "තබනවා", "කියලවත්": "කියනවා", "දැවැන්තය": "දැවැන්ත", "දෙමාපියෝ": "දෙමාපිය", "ඇනහිට": "ඇනහිටිනවා",
    "මවුවරු": "මව", "ස්වාභාවය": "ස්වභාවය", "ගම්වාසීහු": "ගම්වාසීන්", "සේයාරුව": "සේයාරූ", "සපත්තුව": "සපත්තු",
    "ගානෙ": "ගණන", "බිව්": "බොනවා", "දරති": "දරනවා", "තවරා": "තවරනවා", "විහිදා": "විහිදෙනවා",
    "ශේ්‍රෂ්ඨාධිකරණය": "ශ්‍රේෂ්ඨාධිකරණය", "කෙල්ලො": "කෙල්ල", "මාකට්": "මාර්කට්", "විද්‍යාර්ථීන්": "විද්‍යාර්ථ",
    "ගලවාගෙන": "ගලවනවා", "අම්මාවරුන්": "අම්මා", "අයෑදුම්පත්": "අයදුම්පත", "ඉගැන්නුව": "උගන්වනවා", "අවශ්‍යනම්": "අවශ්‍ය",
    "සාමාජිකාවක්": "සාමාජිකයා", "නැවැත්විය": "නවත්වනවා", "බේදයකින්": "භේදය", "සංඥ": "සංඥාව", "පැළඳි": "පළඳිනවා",
    "පියඹා": "පියාඹනවා", "බැලුවහම": "බලනවා", "පුතාල": "පුතා", "සැළකිල්ලට": "සැලකිල්ල", "කරන්නවත්": "කරනවා",
    "ලුහුබැඳ": "ලුහුබඳිනවා", "නංවාගෙන": "නංවනවා", "ගෙනියන": "ගෙනියනවා", "පුත්තු": "පුතා", "වැඳලා": "වඳිනවා",
    "ඉවසිය": "ඉවසනවා", "හැදෑරිය": "හදාරනවා", "ඇරියා": "ඇර", "බැඳුනු": "බැඳෙනවා", "උගෙන": "ඉගෙන",
    "සම්බන්ධයෙනි": "සම්බන්ධයෙන්", "ඇඳී": "ඇඳෙනවා", "ළිංවල": "ළිං", "බිරින්දෑවරුන්": "බිරිය", "ගෙනිහින්": "ගෙනියනවා",
    "ඉන්දැද්දි": "ඉන්නවා", "හැසිරිය": "හැසිරෙනවා", "ගෙව්වා": "ගෙවනවා", "තවුසන්": "තවුසා", "හැරලා": "හරිනවා",
    "පිදිය": "පුදනවා", "දෙවිඳු": "දෙවියා", "අයියල": "අයියා", "සැරසුන": "සරසනවා", "සිටින්නෙමු": "සිටිනවා",
    "නැවැත්වූ": "නවත්වනවා", "ආඥ": "ආඥාව", "පොළොවෙ": "පොළොව", "ලබාදිම": "ලබාදෙනවා", "නැග්ග": "නගිනවා", "හඩනවා": "අඬනවා",
    "ගෑනියෙක්": "ගෑනි", "හිතුණෙ": "හිතෙනවා", "තාත්තල": "තාත්තා", "දෙමවුපියෝ": "දෙමව්පියන්", "ගැනීමටවත්": "ගන්නවා",
    "ලීයෙන්": "ලී", "කඩේක": "කඩ", "වෙනවානම්": "වෙනවා", "අතහැරිය": "අතහරිනවා", "වූවෙකි": "වෙනවා", "අහුර": "අහුරනවා",
    "හිසකේ": "හිසකෙස්", "ඇරැඹුවේ": "අරඹනවා", "කන්දෙ": "කන්ද", "හොය": "සොයනවා", "වලඳනවා": "වළඳනවා", "විනාස": "විනාශ",
    "නැවැත්තුවා": "නවත්වනවා", "මේසෙ": "මේසය", "බල්ලො": "බල්ලා", "විදිහෙ": "විදිහට", "කියාවි": "කියනවා", "ගෙව්වේ": "ගෙවනවා",
    "පරාදය": "පරාද", "නැගල": "නගිනවා", "ලීවා": "ලියනවා", "හිතන්නවත්": "හිතනවා", "ඇන්ජිම": "එන්ජිම", "අහන්": "අහනවා",
    "වලකිනවා": "වළකනවා", "කාලෙන": "කාලය", "කෙල්ලෝ": "කෙල්ල", "පල්ලියෙ": "පල්ලිය", "පෙන්වාදිය": "පෙන්වනවා",
    "කිරීමටවත්": "කරනවා", "දෙනුයේ": "දෙනවා", "අහන්ඩ": "අහනවා", "තීරන": "තීරණය", "ඇරියේ": "ඇර", "කැමැත්තෙමු": "කැමැති",
    "දෙවියො": "දෙවියා", "පැවැසිය": "පවසනවා", "පිරිනැමිය": "පිරිනමනවා", "සතුනට": "සතා", "ඒමේදී": "එනවා", "මිදුලෙ": "මිදුල",
    "කරන්නෙමි": "කරනවා", "හිතන්ඩ": "හිතනවා", "කියන්නාහු": "කියනවා", "ලෙසකින්වත්": "ලෙස", "වහලෙ": "වහල", "බීගෙන": "බොනවා",
    "ලිං": "ළිං", "ඇසුවාය": "අහනවා", "පිළිගන්නෙ": "පිළිගන්නවා", "ඇසුවෙමි": "අහනවා", "පැහැදිලිවේ": "පැහැදිලි",
    "කුරුල්ලො": "කුරුල්ලා", "හිතාය": "හිතනවා", "දෙපැත්තෙ": "දෙපැත්ත", "පක්‍ෂපාතීව": "පක්ෂපාතී", "ඇරැඹුවා": "අරඹනවා",
    "පොළෝ": "පොළොව", "නංගිල": "නංගි", "ආඥපති": "ආඥාපති", "අක්කෙ": "අක්කා", "ගලවාගත්": "ගලවනවා", "ඇන්දෙ": "අඳිනවා",
    "ලබාගත්හ": "ලබාගන්නවා", "රැුස්වීම": "රැස්වෙනවා", "ගෙනල්ල": "ගෙනෙනවා", "ඉදිකැර": "ඉදි", "බඩගින්නෙ": "බඩගින්න",
    "දෙයියෝ": "දෙවියා", "අක්කල": "අක්කා", "මෑණිවරුන්": "මෑණියන්", "අමාරුවෙ": "අමාරුව", "බබාලා": "බබා", "ලැබිම": "ලබනවා",
    "කැමැතිය": "කැමැති", "ගෑවා": "ගානවා", "සහෝදරියො": "සහෝදරිය", "තබමිනි": "තබනවා", "කෑගැහුවා": "කෑගහනවා",
    "කෑගැසුවාය": "කෑගහනවා", "කරත්තෙ": "කරත්තය", "ඇහැව්වේ": "අහනවා", "ඇසුවොත්": "අහනවා", "සමිබන්ධ": "සම්බන්ධ",
    "ඉගැන්නුවෙ": "උගන්වනවා", "බිරින්දෑවරු": "බිරිය", "පැරදි": "පරදිනවා", "අපායෙ": "අපාය", "විඳගත": "විඳිනවා",
    "විපරිත": "විපරීතය", "ක්‍රිඩාංගණය": "ක්‍රීඩාංගණය", "දියුණූ": "දියුණුව", "පිරිනැමීය": "පිරිනමනවා", "විවධ": "විවිධ",
    "ගොල්ලන්ගෙ": "ගොල්ලන්", "ගොල්ලෝ": "ගොල්ලන්", "ගොල්ලො": "ගොල්ලන්", "නොබෝදාය": "නොබෝදා", "බැදුම": "බැඳුම",
    "දෙකහමාරක": "දෙකහමාර", "වියමෙය": "වියමන", "පෑව": "පායනවා", "වන්නන්": "වෙනවා", "කරන්නීය": "කරනවා",
    "පැවැතෙනවා": "පවතිනවා", "සීමාවෙනවා": "සීමාව", "ගයි": "ගයනවා",
})
# (And the words some of those fold into, which the pack has only as another's form: නොබෝදා of නොබෝදාය.)
SINHALA_WORDS.update({"නොබෝදා": "adv", "බැඳුම": "noun", "දෙකහමාර": "num"})
# Past rank 7800, by hand: more of those (සහෝදරියෝ of සහෝදරිය, කුමාරවරු of කුමාරයා, ඇවිලෙන of ඇවිළෙනවා, දෝස of දෝෂය).
FOLDS.update({
    "දෙයියා": "දෙවියා", "යක්කු": "යකා", "ඇවිලෙන": "ඇවිළෙනවා", "පූජකතුමා": "පූජකයා", "වළදනවා": "වළඳනවා", "උයනක්": "උයනවා",
    "නවතන": "නවතනවා", "පිළිවෙලට": "පිළිවෙළ", "වෑවල": "වැව", "සහෝදරියෝ": "සහෝදරිය", "කළමනාකරුවකු": "කළමනාකරු", "ළංව": "ළං",
    "මුවාවී": "මුවා", "ලෙඩ්ඩු": "ලෙඩා", "අවශ්‍යතාවට": "අවශ්‍යතාවය", "වැරදීමකින්": "වැරැද්ද", "වලස්": "වලසා", "දෝස": "දෝෂය",
    "ඍණාත්මක": "සෘණාත්මක", "යෑපෙනවා": "යැපෙනවා", "අසරණයන්": "අසරණ", "විකාරය": "විකාර", "බඳවාගත": "බඳවා", "තොරා": "තෝරනවා",
    "මිදෙන": "මිදෙනවා", "පැකැට්ටු": "පැකට්ටුව", "ලබන්නන්": "ලබනවා", "කෑගැසීම": "කෑගහනවා", "වංස": "වංශය",
    "සමීපතමයන්": "සමීපතම", "මැඩපැවැත්වීමට": "මැඬ", "පරීක්ෂාවෙන්": "පරීක්ෂා", "සලසාදී": "සලසනවා", "වළක්වාගත": "වළක්වනවා",
    "වෑංජනය": "ව්‍යංජනය", "පාක්ෂිකයින්": "පාක්ෂික", "ගණකාධිකාරී": "ගණකාධිකාරිවරයා", "පණවනවා": "පනවනවා",
    "ප්‍රයෝගික": "ප්‍රායෝගික", "කැරැුල්ල": "කැරැල්ල", "සැළසෙන": "සැලසෙනවා", "විදේශිය": "විදේශීය", "අංගයන්ගෙන්": "අංග",
    "කමාන්ඩෝ": "කොමාන්ඩෝ", "ලංවෙනවා": "ළංවෙනවා", "දැනුණෙ": "දැනෙනවා", "ඇරැඹුම": "අරඹනවා", "උදාරි": "උදාර",
    "රාජකීයයන්": "රාජකීය", "ස්වෙච්ඡාවෙන්": "ස්වේච්ඡාවෙන්", "මරාදමන": "මරනවා", "පුපුරු": "පුපුරනවා",
    "නීතිවේදීන්": "නීතිවේදී", "අභිබවමින්": "අභිබවා", "අභරණ": "ආභරණ", "මුලිකත්ව": "මූලිකත්වය", "කොතැනකවත්": "කොතැන",
    "සිරගෙවල්": "සිරගෙය", "විලසින": "විලස", "මවාගත": "මවනවා", "මහනා": "මහනවා", "පෙරට්ටුව": "පෙරෙට්ටුව", "ළඟාවන": "ළඟා",
    "දූවරුන්": "දුව", "අහිතකරය": "අහිතකර", "ගෙනවුත්": "ගෙනෙනවා", "නුසුදුසුය": "නුසුදුසු", "කල්පනාවක්": "කල්පනා",
    "කරවූයේ": "කරවනවා", "ආදරණිය": "ආදරණීය", "නිෂ්පාදිකාවක": "නිෂ්පාදිකා", "සලකාය": "සලකනවා", "යෑපෙන": "යැපෙනවා",
    "ධර්මයන්ගෙන්": "ධර්මය", "උගැන්වීම": "උගන්වනවා", "සංසිඳී": "සන්සිඳෙනවා", "පැරද": "පරදිනවා", "අසීරුතාවකට": "අසීරුතා",
    "දේවයන්": "දෙවියා", "අපරාදෙ": "අපරාද", "පුරාවෘතය": "පුරාවෘත්තය", "ඇගැයුම": "ඇගයුම", "අපහසුකම්": "අපහසුව",
    "දුක්විඳින": "දුක", "හිංසාවක්": "හිංසා", "බස්සවා": "බස්සවනවා", "ගන්නන්": "ගන්නවා", "ගාගෙන": "ගානවා", "පිදු": "පුදනවා",
    "බේත": "බෙහෙත්", "ගැලවිලා": "ගැලවෙනවා", "අතිමහත්ය": "අතිමහත්", "මිතුන්": "මිතුරා", "පේශීන්": "පේශි",
    "පැරදුණා": "පරදිනවා", "අත්හැරලා": "අත්හරිනවා", "ළංවනවා": "ළංවෙනවා", "රේසිං": "රේස්", "හැකිවේවි": "හැකි",
    "සැරසෙයි": "සැරසෙනවා", "සිත්තරුන්": "සිත්තරා", "පැවිද්දන්": "පැවිද්දා", "ගණනාය": "ගණනාවක", "චෝදනාවෙන්": "චෝදනා",
    "බුලතින්": "බුලත්", "ඇදහැලෙන": "ඇදහැලෙනවා", "තිරිසනුන්": "තිරිසනා", "ඇමැතූ": "අමතනවා", "බෑණනුවන්": "බෑණා",
    "අවශ්‍යතාවලට": "අවශ්‍යතාවය", "ගොල්ල": "ගොල්ලන්", "ආපදාවට": "ආපදා", "ප්‍රසංශාව": "ප්‍රශංසාව", "පිපුරුම": "පිපිරුම",
    "හානිවන": "හානි", "දූවරු": "දුව", "ආලේපය": "ආලේප", "උරුමකර": "උරුමය", "මැණිකෙ": "මැණික", "පැනපු": "පනිනවා",
    "තාලෙට": "තාලය", "වැඬේ": "වැඩ", "හිංසාවට": "හිංසා", "කුමාරවරු": "කුමාරයා", "පැනවිය": "පනවනවා",
    "පෙනීසිටි": "පෙනීසිටිනවා", "සැලැස්විය": "සලස්වා", "අගුල": "අගුළු", "ප්‍රවීණයින්": "ප්‍රවීණ", "සහෝදරවරුන්": "සහෝදරයා",
    "කලල": "කළලය", "ජාතිවාදීන්": "ජාතිවාදී", "මැරනවා": "මරනවා", "රකින්නන්": "රකිනවා", "බිසවුන්": "බිසව",
    "ඇහිරී": "ඇහිරෙනවා", "එපවත්": "එපා", "වරදකරුවකු": "වරදකරු", "තත්ත්වයන්ගෙන්": "තත්ත්වය", "හිමිවු": "හිමිවෙනවා",
    "පිරිසෙයින්": "පිරිස", "ස්පර්ෂය": "ස්පර්ශය", "දිලෙන": "දිලෙනවා", "සමහරදාට": "සමහර", "රසවිඳිය": "රසවිඳිනවා",
    "සහභාගීවෙනවා": "සහභාගි", "මුණුපුරන්": "මුණුපුරා", "මංකොල්ලකරුවන්": "මංකොල්ලය", "නිෂ්චිත": "නිශ්චිත",
    "ඍෂිවරයා": "සෘෂිවරයා", "අගෞරව": "අගෞරවය", "හිතවත්ව": "හිත", "ඇමැතීමට": "අමතනවා", "බිසෝවරුන්": "බිසව",
    "සැරිසැරූ": "සැරිසැරීම", "කාණුවක": "කාණු", "විරෝධීන්": "විරෝධී", "මකාදැමීමට": "මකනවා", "කැළැල්": "කැළල",
    "හඳුන්වාදිය": "හඳුන්වාදෙනවා", "පලඳිනවා": "පළඳිනවා", "වායාම": "ව්‍යායාමය", "දෙන්නකු": "දෙන්නෙක්",
    "දියණිවරුන්": "දියණිය", "ළංකර": "ළං", "පරිපාලකයනි": "පරිපාලකයා", "ගොඩැලි": "ගොඩැල්ල", "පිවිසියාය": "පිවිසෙනවා",
    "වාශ්ප": "වාෂ්ප", "බෑමට": "බානවා", "ජ්‍යොතිෂය": "ජ්‍යෝතිෂය", "කල්පනාවට": "කල්පනා", "අඳාළ": "අදාළ", "ගතවනු": "ගත",
    "වීසිකරනවා": "විසි", "රිලවුන්": "රිළවා", "දියුණුකර": "දියුණුව", "මුහුණදිය": "මුහුණ", "ප්‍රඥ": "ප්‍රඥාව",
    "හදාපු": "හදනවා", "දිස්වේනම්": "දිස්", "ව්‍යාංජන": "ව්‍යංජනය", "සංස්කාරයන්": "සංස්කාර", "කෝපායි": "කෝපය",
    "ක්‍රියාත්මකවී": "ක්‍රියාත්මක", "සැළකෙනවා": "සැලකෙනවා", "කටයුතුකරනවා": "කටයුතු", "දැවැන්තයකු": "දැවැන්ත",
    "රදවන": "රඳවනවා", "කාහටත්": "කවුද", "මැඩගෙන": "මැඬ", "ප්‍රතිඥ": "ප්‍රතිඥාව", "බෙදාහැර": "බෙදාහරිනවා",
    "ශිර්ෂ": "ශීර්ෂය", "ප්‍රමුඛය": "ප්‍රමුඛ", "ඇමැතීමෙන්": "අමතනවා", "සළකුණක්": "සලකුණු", "සපිරේ": "සපිරෙනවා",
    "පෙළෙන්නන්": "පෙළෙනවා", "මුදාහළ": "මුදාහරිනවා", "සැමරිය": "සමරනවා", "උත්කර්ශවත්": "උත්කර්ෂය", "ප්‍රවීණයෝ": "ප්‍රවීණ",
    "හෑරී": "හාරනවා", "හීනෙකින්වත්": "හීන", "කැඩිච්ච": "කැඩෙනවා", "පහසුවන": "පහසුව", "යන්නවත්": "යනවා", "ඉදිකරවා": "ඉදි",
    "වළඳිනවා": "වළඳනවා", "බහිරවයා": "බහිරව", "මඟහැරී": "මගහැරෙනවා", "පෙදරේරු": "පෙදරේරුවා", "සැදුනු": "සෑදෙනවා",
    "නිකුත්වන": "නිකුත්", "යැපෙන්නන්": "යැපෙනවා", "විඳිනා": "විඳිනවා", "සම්ප්‍රධාය": "සම්ප්‍රදාය", "පින්තු": "පින්තූරය",
    "මහණුන්": "මහණ", "ගතවෙන": "ගත", "ගෑවී": "ගානවා", "ලබනා": "ලබනවා", "ඔයගොල්ලො": "ඔයාලා", "ගවේශණය": "ගවේෂණය",
    "මනුස්සකම්": "මනුස්ස", "අතරෙම": "අතර", "ගණිකාවක": "ගණිකා", "ප්‍රශංසනීයය": "ප්‍රශංසනීය", "මුණුපුරු": "මුණුපුරා",
    "බ්‍රව්සරය": "බ්‍රවුසරය", "අයිනෙ": "අයිනේ", "සටන්කරනවා": "සටන", "හංසි": "හංසයා", "තුවාළ": "තුවාල",
    "මිත්‍යාවක්": "මිථ්‍යා", "හැසිර": "හැසිරෙනවා", "බෙදාහරින්නන්": "බෙදාහරිනවා", "සිතිජය": "ක්ෂිතිජය",
    "නින්දාවට": "නින්දා", "මහාද්වීපික": "මහද්වීපික", "වෙන්කරවා": "වෙන්", "පිහිටෙව්වා": "පිහිටුවනවා", "ගුණයන්ගෙන්": "ගුණය",
    "හිනාවෙවී": "හිනාවෙනවා", "ලාබෙට": "ලාභය", "අවරණය": "ආවරණය", "රූපලාවන්‍යාගාර": "රූපලාවණ්‍යාගාරය", "මැඩපවත්වා": "මැඬ",
    "පියතුමන්ලා": "පියතුමා", "නියොන්": "නියෝන්", "පුපුර": "පුපුරනවා", "උයනෙහි": "උයනවා", "මත්ව": "මත", "කොකුන්": "කොකා",
    "තරාදි": "තරාදිය", "අගැයුම": "ඇගයුම", "ගෙවන්නන්": "ගෙවනවා", "හිඟකම්": "හිඟය", "පලඳින": "පළඳිනවා", "සෑහේ": "සෑහෙනවා",
    "කැඳෙව්වා": "කැඳවනවා", "ඇසූහ": "අහනවා", "විදේශයන්ට": "විදේශ", "අබලන්වී": "අබලන්", "පුන්‍ය": "පුණ්‍යා",
    "පෙනෙන්ට": "පෙනෙනවා", "පාර්ශවික": "පාර්ශ්වික", "රංඟන": "රඟන", "මිතු": "මිතුරා", "භාවිතාවන්": "භාවිතා",
    "සාජන්ට්": "සාජන්", "කටකතාවක්": "කටකතා", "ගෙතුන": "ගෙතෙනවා", "ගිළී": "ගිලෙනවා", "පාවෙලා": "පාවෙනවා", "වලහා": "වලසා",
    "වෙනවනේ": "වෙනවා", "ඉගනුම": "ඉගෙන", "සහෝදරයො": "සහෝදරයා", "ක්‍රමෝපායයන්": "ක්‍රමෝපාය", "සිනහා": "සිනා",
    "යාච්ඥාව": "යාච්ඤා", "සිදුවෙතැයි": "සිදු", "සිතුවෙමි": "සිතනවා", "ලැබුවන්": "ලබනවා", "ඔබතුමන්ලා": "ඔබතුමා",
    "හැදැරීමට": "හදාරනවා", "මියෙන": "මියයනවා", "එකකටවත්": "එක", "මනඞකල්පිත": "මනඃකල්පිත", "කිකිළි": "කිකිළිය",
    "ගෝත්‍රිකයින්": "ගෝත්‍රික", "අධිරාජ්‍යා": "අධිරාජ්‍යයා", "දරනුයේ": "දරනවා", "ඡායාවක්": "ඡායා",
    "ප්‍රෙක්ෂකයා": "ප්‍රේක්ෂකයා", "ගී්‍රක": "ග්‍රීක", "විදේශයන්ගෙන්": "විදේශ", "යුවළකගේ": "යුවළ", "රස්නෙ": "රස්නය",
    "වැසියනට": "වැසියා", "බිසෝවරු": "බිසව", "දියණියෝ": "දියණිය", "රජ්ජුරුවො": "රජ්ජුරුවෝ", "කන්නන්": "කනවා",
    "කියෙව්වෙ": "කියවනවා", "හසුරවනවා": "හසුරුවනවා", "මැදුරු": "මැදුර", "විශාදය": "විෂාදය", "වැළලා": "වළලනවා",
    "ආත්මෙ": "ආත්මය", "උගන්නවා": "උගන්වනවා", "වේළනවා": "වේලනවා", "පින්තූරෙ": "පින්තූරය", "හෙමි": "හෙමින්",
    "සහෝදරවරු": "සහෝදරයා", "යාලුවනේ": "යාළුවා", "උදුරාගත": "උදුරනවා", "එළිදැක්විණි": "එළිදක්වා", "යෙදුණහ": "යෙදෙනවා",
    "වැළඳුන": "වැළඳෙනවා", "වගඋත්තරකරුවෝ": "වගඋත්තරකරු", "සොදුරු": "සොඳුරු", "වැඳල": "වඳිනවා", "රැදවියන්": "රැඳවියා",
    "දෙන්නවත්": "දෙනවා", "වැටෙනා": "වැටෙනවා", "විමසුවෙමු": "විමසනවා", "නියෑළෙන": "නියැළෙනවා", "නියෑලෙනවා": "නියැළෙනවා",
    "හැඳින්වුව": "හඳුන්වනවා", "කොහේදැයි": "කොහේ", "නංගියෙ": "නංගි", "ආඥපනත": "ආඥාපනත", "අල්වාගෙන": "අල්ලනවා",
    "නින්දාවක්": "නින්දා", "මැරුණට": "මැරෙනවා", "ගළවා": "ගලවනවා", "වැදුනා": "වදිනවා", "අතහැරල": "අතහරිනවා",
    "ළංවිය": "ළංවෙනවා", "උස්සල": "උස්සනවා", "දුටුවෙ": "දකිනවා", "පෙනුණෙ": "පෙනෙනවා", "අයැදුම්කරුවන්": "අයදුම්කරු",
    "අඩුකරගත": "අඩු", "ගෙඹි": "ගෙම්බා", "ළංවෙලා": "ළංවෙනවා", "නැවතුනේ": "නවතිනවා", "ඇන්ජින්": "එන්ජිම",
    "සංකීරණය": "සංකීර්ණය", "බැන්දෙ": "බඳිනවා", "පහසුවනවා": "පහසුව", "ගලාගිය": "ගලනවා", "සහභාගිවිය": "සහභාගි",
    "අඳන": "අඳිනවා", "හැදැරීම්": "හදාරනවා", "වෙන්නවත්": "වෙනවා", "පේෂි": "පේශි", "තියෙද්දිත්": "තිබෙනවා",
    "පුහුණුකිරීම": "පුහුණුව", "විපාකයන්": "විපාක", "කැරකි": "කැරකෙනවා", "නිහඬතාවක": "නිහඬතාවය", "නළුවො": "නළුවා",
    "ලොක්කො": "ලොක්කා", "දරනා": "දරනවා", "මැව්වා": "මවනවා", "සැදැහැතියන්": "සැදැහැති", "කියන්නන්": "කියනවා",
    "රදලයා": "රදළයා", "පිළිපැද": "පිළිපදිනවා", "නොසැලකිය": "සලකනවා", "ප්‍රවීණයන්ගෙන්": "ප්‍රවීණ", "ශිෂ්ඨ": "ශිෂ්ට",
    "මාමෙ": "මාමා", "නිපැයූ": "නිපදවෙනවා", "සමිඳාණන්": "සමිඳු", "පිඩු": "පිඬු", "සාපෙ": "සාපය", "යැව්වෙ": "යවනවා",
    "පිරිච්ච": "පිරෙනවා", "මුළුතැන්ගෙට": "මුළුතැන්ගෙය", "ඉවසගෙන": "ඉවසනවා", "ළංවූ": "ළංවෙනවා", "බැදපු": "බදිනවා",
    "පිහියා": "පිහි", "සිනාවට": "සිනා", "ශේ්‍රණිගත": "ශ්‍රේණිගත", "අඩදබර": "අඬදබර", "හින්නෝන්මාදය": "භින්නෝන්මාදය",
    "සබඳතාවට": "සබඳතාවය", "වැඩපල": "වැඩපොළ", "ඝණ්ටාර": "ඝණ්ඨාර", "වැව්වා": "වවනවා", "නුවණැත්තන්": "නුවණැත්තා",
    "උගන්වාපු": "උගන්වනවා", "වෙළෙඳුන්ගෙන්": "වෙළෙන්දා", "පාර්ශ්වකරුවකු": "පාර්ශවකරුවා", "බියෙනි": "බිය",
    "බෙදාදුන්": "බෙදාදෙනවා", "අතගසා": "අතගහනවා", "ප්‍රසංසා": "ප්‍රශංසාව", "ඇතුළත්වී": "ඇතුළත", "දිව්රා": "දිවුරා",
    "ගැටුන": "ගැටෙනවා", "නංවාගත": "නංවනවා", "යකුන්ගේ": "යකා", "දැවන්ත": "දැවැන්ත", "පලායෑම": "පලායැම", "වළදා": "වළඳනවා",
    "නිර්මාණයවී": "නිර්මාණය", "ඔයගොල්ලන්ට": "ඔයාලා", "තරගකරන": "තරගය", "බැඳූම්කර": "බැඳුම", "වඳනවා": "වඳිනවා",
    "හොරකමට": "හොර", "ශ්‍රාස්ත්‍රීය": "ශාස්ත්‍රීය", "ඇතිකරවන": "ඇතිකරනවා", "පානිය": "පානීය", "ආඩම්බරයෙනි": "ආඩම්බරය",
    "පූජකතුමන්ලා": "පූජකයා", "නොකිරිම": "කරනවා", "රකින්නකු": "රකිනවා", "කෙඩෙට්": "කැඩෙට්", "මැරුණෙ": "මැරෙනවා",
    "හංගගෙන": "හංගනවා", "මායාවන්": "මායා", "බෙදාදී": "බෙදාදෙනවා", "පිඩක්": "පිඬු", "මුත්තණුවන්": "මුත්තා",
    "ගිලාන": "ගිලන්", "රැජිනි": "රැජින", "ගලනා": "ගලනවා", "ක්‍රියාත්මකවූ": "ක්‍රියාත්මක", "සිත්තරු": "සිත්තරා",
    "ලියෑවෙනවා": "ලියැවෙනවා", "මඟහැරෙනවා": "මගහැරෙනවා", "නොවිඳි": "විඳිනවා",
})
# Words a rule takes for another word's form that are words of their own, glossed apart: form -> the words it is no form of
# (පතල "mine" of පතනවා, කොටුව "box" of කොටනවා, හරක් "cattle" of හරය, වැඩේ "the work" of වැඩෙනවා).
NOT_FORMS = {"පතල": {"පතනවා"}, "කොටුව": {"කොටනවා"}, "හරක්": {"හරය", "හර"}, "ගවුම": {"ගවයා"}, "මාරු": {"මාරයා"},
             "තල්": {"තලය", "තල"}, "බසින්": {"බසින"}, "ළඟින්": {"ළඟා"}, "වැඩේ": {"වැඩෙනවා"},
             "රහත්": {"රස", "රහ"}, "යටත්": {"යට"}, "දහවල්": {"දහ", "දහය"}, "තුරු": {"තුරා"}}
# A case's endings, which the written language's -ය may follow (හමුවකදීය, ඇත්තේය).
CASE_ENDINGS = ("දී", "ේ", "ින්", "ෙන්")
# A word another makes only loosely is a word of its own when its case forms are this common beside it.
CASED_SHARE = 0.3
# The endings that tell such a word: a noun's cases and plural, which no clitic, verb form or bare stem takes.
CASE_TEST_TAILS = ["ක්", "කට", "කින්", "කදී", "ට", "ේ", "ේදී", "ෙන්", "යක්", "යට", "යේ", "යෙන්", "වල", "වලට", "වලින්", "්"]
# A verb's spoken forms that are often a noun of their own (මහල "floor" of මහනවා).
SPOKEN_VERB_TAILS = ("ල", "ලා", "පු")
# A stem is its -ය or -ව noun's when that noun is at least this common beside it.
STEM_SHARE = 0.2
# A word glossed apart from the noun it looks like a form of is a word of its own when it is this many times commoner.
UNRELATED_SHARE = 3


# English words too common in glosses to tell two Sinhala words apart.
GLOSS_STOPS = {"the", "a", "an", "to", "of", "be", "in", "on", "for", "and", "or", "with", "by", "at", "from", "as", "that",
               "this", "it", "which", "who", "not", "no", "so", "up", "out", "into", "than", "then", "also"}


def gloss_lemmas(dictionaries, root):
    """
    Each pack word's glosses as English lemmas (the English list's words its forms belong to, and the en-ru pack's lemma of
    a past or participle the English list has as a word of its own: sent, send), without GLOSS_STOPS.
    """
    lemma_of = {}
    with open(os.path.join(root, "feature", "frequency", "src", "commonMain", "composeResources", "files", "frequency", "en.tsv"),
              encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            head, _, forms = line.rstrip("\n").partition("\t")
            for form in [head] + forms.split():
                lemma_of.setdefault(form.lower(), head.lower())
    pack_lemma = {}
    english = sqlite3.connect(os.path.join(dictionaries, "en-ru.sqlite"))
    for form, lemma in english.execute("SELECT form_lc, lemma FROM forms ORDER BY rowid"):
        pack_lemma.setdefault(form, lemma.lower())
    out = defaultdict(set)
    db = sqlite3.connect(os.path.join(dictionaries, "si-en.sqlite"))
    for word, senses in db.execute("SELECT word_lc, senses FROM entries"):
        for sense in json.loads(senses):
            for gloss in sense.get("glosses", []):
                for token in re.findall("[a-z]+", gloss.lower()):
                    lemma = lemma_of.get(token, token)
                    if lemma not in GLOSS_STOPS and token not in GLOSS_STOPS:
                        out[word].add(lemma)
                        also = pack_lemma.get(token, lemma)
                        if also not in GLOSS_STOPS and re.fullmatch("[a-z]+", also):
                            out[word].add(also)
    return out


def action_glossed(dictionaries):
    """The pack's words glossed as an action: an English -ing form or "to ..." (කරවීම "making"; not බලපෑම "impact")."""
    out = set()
    db = sqlite3.connect(os.path.join(dictionaries, "si-en.sqlite"))
    for word, senses in db.execute("SELECT word_lc, senses FROM entries"):
        for sense in json.loads(senses):
            for gloss in sense.get("glosses", []):
                if gloss.lower().startswith("to ") or any(t.endswith("ing") for t in re.findall("[a-z]+", gloss.lower())):
                    out.add(word)
    return out


def letters(word):
    return sum(1 for c in word if c in CONSONANTS or c in VOWELS)


def with_clitics(forms):
    out = set(forms)
    for form in forms:
        for clitic in CLITICS:
            if form.endswith(ABLATIVES) and clitic != "ම":
                continue
            if form.endswith(AL_LAKUNA) and clitic == "ත්":
                out.add(form[:-1] + "ුත්")
            elif form.endswith("ක්") and clitic == "යි":
                out.add(form[:-1] + "ි")
            else:
                out.add(form + clitic)
    return out


def nominal_forms(word, known=frozenset()):
    """
    A noun's (adjective's, number's) case, indefinite and plural forms, with the clitics on them. A stem whose -ය noun is
    a word of its own ([known]: රජ "king", රජය "government"; මත "on", මතය "opinion") does not take the -ය.
    """
    last = word[-1]
    if last == "ා":
        stem = word[:-1]
        forms = {word + t for t in ANIMATE_TAILS} | {stem + t for t in ANIMATE_STEM_TAILS}
        if stem.endswith(("ය", "ව")):
            forms |= {stem + t for t in N_PLURAL_TAILS}
        if stem.endswith("ය") and len(stem) > 2:
            forms |= {stem[:-1] + t for t in YA_PLURAL_TAILS}
            if stem.endswith("ිය"):
                forms |= {stem[:-2] + t for t in IYA_PLURAL_TAILS + IYA_SHORT_PLURAL_TAILS}
    elif last in CONSONANTS:
        forms = {word + t for t in A_TAILS}
        # (A stem in a conjunct ්ය or ්ව takes the -ය too: විශ්ව: විශ්වය.)
        conjunct = word[-2:-1] == AL_LAKUNA or word[-3:-1] == AL_LAKUNA + ZWJ
        if (not word.endswith(("ය", "ව")) or conjunct) and word + "ය" not in known:
            forms |= {word + t for t in YA_TAILS}
    elif last == AL_LAKUNA:
        forms = {word + t for t in CONSONANT_TAILS}
    else:
        forms = {word + t for t in VOWEL_TAILS}
    if word.endswith("ව"):
        forms |= {word + t for t in VA_TAILS}
    # A learned noun in -ය has a plural in -යන් too (තත්ත්වය: තත්ත්වයන්).
    if word.endswith("ය") and letters(word) >= 3:
        forms |= {word + t for t in ["න්", "න්ට", "න්හි", "න්ගේ"]}
    # A noun in -ුව has its plural in -ූන් (භික්ෂුව: භික්ෂූන්, භික්ෂූන්ට).
    if word.endswith("ුව") and letters(word) >= 3:
        forms |= {word[:-2] + "ූ" + t for t in N_PLURAL_TAILS + ["හු"]}
    # An inanimate noun in -ිය has its plural in -ීන් and -ිවල (ජාතිය: ජාතීන්, ජාතිවල); its bare -ි is plural_stems'.
    if word.endswith("ිය") and letters(word) >= 3:
        forms |= {word[:-2] + t for t in IYA_PLURAL_TAILS} | {word[:-1] + t for t in ["වල", "වලට", "වලින්"]}
    # An animate noun in -ු takes -වන් in the plural (සැකකරු: සැකකරුවන්), and a noun in -ු its definite -ුව's cases (පෙරවරු:
    # පෙරවරුවේ).
    if word.endswith("ු"):
        forms |= {word + "ව" + t for t in N_PLURAL_TAILS + ["ේ", "ේදී", "ට", "ෙන්", "ක්", "කට", "කින්"]}
    return with_clitics(forms | {word}) - {word}


def full_stem_forms(word):
    """
    A noun in -න්, -ස් or -ල්'s cases on the full a (ඉක්මන්: ඉක්මනට, ඉක්මනින්; වෙනස්: වෙනසට), and a noun's spoken plural in -වල්
    (දොර: දොරවල්), with their clitics.
    """
    stem = word[:-1]
    if word[-1:] in CONSONANTS and letters(word) >= 2:
        return with_clitics({word + "වල්"})
    if not word.endswith(AL_LAKUNA) or stem[-1:] not in CONSONANTS or letters(stem) < 2:
        return set()
    return with_clitics({stem + t for t in ["ට", "ින්", "ේ", "ෙන්", "ේදී"]})


def literary_pasts(word):
    """
    A verb's written past in -ිය, -ීය on its fronted a-stem (ගෙවනවා: ගෙවිය; තබනවා: තැබිය) or i-stem (මනිනවා: මැනිය), with the
    clitics.
    """
    if not word.endswith("නවා") or " " in word:
        return set()
    stem = word[:-3]
    if stem.endswith("ි") and letters(stem) >= 2 and stem[-2] in CONSONANTS:
        stem = stem[:-1]
    if not stem or stem[-1] not in CONSONANTS or letters(stem) < 2:
        return set()
    return with_clitics({front(stem) + t for t in LITERARY_PAST_TAILS})


def stem_of(word):
    """The stem a noun in -ය or -ව has as its plural (ප්‍රශ්න of ප්‍රශ්නය, කතා of කතාව), or None."""
    # (An adjective's adverb in -ව keeps its adjective: සරලව is සරල's.)
    before = word[-2:-1]
    if word.endswith("ය") and word[:-1].endswith(CASE_ENDINGS):
        return None
    if letters(word) >= 3 and (word[-1] == "ය" and (before in CONSONANTS or before in VOWEL_SIGNS - {"ි"})
                               or word[-1] == "ව" and before in VOWEL_SIGNS - {"ි"}):
        return word[:-1]
    return None


def front(stem, rounded=True):
    """
    The stem with its first vowel fronted, as a past takes it (බල: බැල, අහ: ඇහ, කාප: කෑප; පුද: පිද, උසුල: ඉසිල, කොට: කෙට, තෝර:
    තේර), a u fronting the u's after it too; only a and ā when not [rounded].
    """
    first = stem[0]
    if first == "අ":
        return "ඇ" + stem[1:]
    if first == "ආ":
        return "ඈ" + stem[1:]
    if first == "උ" and rounded:
        return "ඉ" + stem[1:].replace("ු", "ි")
    if first in ("ඔ", "ඕ") and rounded:
        return {"ඔ": "එ", "ඕ": "ඒ"}[first] + stem[1:]
    if first in CONSONANTS:
        nxt = stem[1:2]
        if nxt == "ා":
            return first + "ෑ" + stem[2:]
        if nxt == "ු" and rounded:
            return first + "ි" + stem[2:].replace("ු", "ි")
        if nxt in ("ො", "ෝ") and rounded:
            return first + {"ො": "ෙ", "ෝ": "ේ"}[nxt] + stem[2:]
        if nxt and nxt not in VOWEL_SIGNS and nxt != AL_LAKUNA and nxt != ZWJ:
            return first + "ැ" + stem[1:]
    return stem


# Verbs whose forms a compound made with them takes (සිදුවෙනවා: සිදුවූ, සිදුවීම; ලබාගන්නවා: ලබාගත්).
COMPOUNDED = ("වෙනවා", "කරනවා", "ගන්නවා", "දෙනවා")


# A compound verb's forms written as one word with a word before them (පත්කළා, ඉදිකිරීම, හඳුනාගෙන, පහරදුන්): -වන, -වේ, -විය,
# -වෙන are rather an ordinal, a locative or a noun's (පළමුවන, පොදුවේ, අඩවිය, පිරිවෙන), -වනවා a causative's (කරවනවා).
# (-වන්නා a causative's agent noun: මෙහෙයවන්නා.)
NOT_JOINED_FORMS = ("වන", "වේ", "විය", "වෙන", "වනු", "වේද", "වනවා", "වන්නා")
JOINED_FORMS = {base: [f for f in [base] + _BY_HAND[base].split() if f not in NOT_JOINED_FORMS] for base in COMPOUNDED}
JOINED_FORMS = {base: sorted(with_clitics(forms), key=lambda f: (-len(f), f)) for base, forms in JOINED_FORMS.items()}
# (Those are the compound's too when the pack glosses it as the word before them: ආරම්භවන "starting" of ආරම්භ.)
LOOSE_JOINED_FORMS = {"වෙනවා": ["වන්නේ", "වෙයි", "වෙති", "විය", "වෙන", "වනු", "වන", "වේ"]}
ORDINALS = {"first", "second", "third"}
# Words spelled as a word and a compound verb's form that are words of their own.
NOT_JOINED = {"හිතකර", "හානිකර", "අහිතකර", "තනිකර", "කරුණාකර", "වැදගත්", "ඇඟවීම", "දැන්වීම"}


def joined_parts(word, loose=False):
    """[word] as (the word before, the compound verb's form), the longest form first, or None."""
    if word in NOT_JOINED:
        return None
    for base, forms in (LOOSE_JOINED_FORMS if loose else JOINED_FORMS).items():
        # (The longest first.)
        for form in forms:
            if word.endswith(form) and letters(word[:-len(form)]) >= 2:
                return word[:-len(form)], base
    return None


def verb_forms(word):
    """
    A verb's forms by rule from its -නවා form: the present's, and the past's of an a-stem or e-stem; a compound's are
    its last verb's (සිදුවෙනවා as වෙනවා; not යෙදෙනවා, an e-stem, as දෙනවා).
    """
    if not word.endswith("නවා") or " " in word:
        return set()
    for base in COMPOUNDED:
        if word.endswith(base) and letters(word[:-len(base)]) >= 2 and word not in _BY_HAND:
            head = word[:-len(base)]
            return with_clitics({head + form for form in _BY_HAND[base].split()} | {head + base}) - {word}
    stem = word[:-3]
    if not stem:
        return set()
    if stem.endswith(AL_LAKUNA):
        forms = {stem + t for t in NASAL_PRESENT_TAILS}
    else:
        forms = {stem + t for t in PRESENT_TAILS}
        if stem[-1] in CONSONANTS and letters(stem) >= 2:
            forms |= {stem + t for t in A_PRESENT_TAILS}
    last = stem[-1]
    if last == "ෙ" and letters(stem) >= 2:
        forms |= {stem[:-1] + t for t in E_PAST_TAILS} | {stem[:-1] + "ේ"}
    elif last in CONSONANTS and letters(stem) >= 2:
        forms |= {front(stem) + t for t in PAST_TAILS} | {stem + "ා"}
        # A causative's past relative on its stem as it is (කරවනවා: කරවූ).
        if last == "ව" and letters(stem) >= 3:
            forms.add(stem + "ූ")
    elif last == "ා" and letters(stem) >= 2:
        # An ā-stem's absolutive and past (බලපානවා: බලපාලා, බලපාපු, බලපෑ, බලපෑවා).
        forms |= {stem + t for t in A_PRESENT_TAILS} | {stem[:-1] + "ෑ" + t for t in AA_PAST_TAILS}
    elif last == "ි":
        forms.add(stem[:-1] + "ී")
        # An i-stem's past and verbal noun on its fronted root (රකිනවා: රැක්කා, රැකීම); its absolutive (රැක) is often a word
        # (නැවත "again", මැද "middle").
        root = front(stem[:-1])
        if letters(root) >= 2 and root[-1] in PRENASALS:
            # (A prenasal consonant's past has the nasal and the stop: අඳිනවා: ඇන්දා, ඇන්ද; බඳිනවා: බැන්දා.)
            past = root[:-1] + PRENASALS[root[-1]]
            forms |= {past + "ා", past + "ේ", past, root + "ීම", root + "ීමට", root + "ීමේ"}
        elif letters(root) >= 2 and root[-1] in CONSONANTS:
            forms |= {root + AL_LAKUNA + root[-1] + "ා", root + AL_LAKUNA + root[-1] + "ේ", root + "ීම", root + "ීමට", root + "ීමේ"}
    return with_clitics(forms) - {word} - verbal_nouns(word)


AA_PAST_TAILS = ["", "වා", "ව", "වේ", "වෙ", "වාම", "වොත්"]
# The prenasal consonants and the nasal and stop an i-stem's past writes them with.
PRENASALS = {"ඳ": "න්ද", "ඬ": "ණ්ඩ", "ඟ": "ංග", "ඹ": "ම්බ"}
NOUN_TAILS = ["ම", "මට", "මේ", "මෙන්", "මක්", "ම්"]


def verbal_nouns(word):
    """
    The verbal nouns of an ā-stem (බලපානවා: බලපෑම, බලපෑමට; යාම) and of a causative on its stem as it is (කරවනවා: කරවීම), which
    the pack often glosses as a noun of their own (බලපෑම "impact"): analyse takes them for the verb's only when glossed as the
    action.
    """
    if not word.endswith("නවා") or " " in word:
        return set()
    stem = word[:-3]
    if stem.endswith("ා") and letters(stem) >= 2:
        forms = {stem[:-1] + "ෑ" + t for t in NOUN_TAILS} | {stem + t for t in NOUN_TAILS}
    elif stem[-1:] == "ව" and letters(stem) >= 3:
        forms = {stem + "ී" + t for t in NOUN_TAILS}
    else:
        return set()
    return with_clitics(forms)


def absolutives(word):
    """A verb's absolutive on its fronted stem (ලබනවා: ලැබ; බසිනවා: බැස), as often a word of its own (නැවත, මැද)."""
    if not word.endswith("නවා") or " " in word:
        return set()
    stem = word[:-3]
    if stem.endswith("ි"):
        stem = stem[:-1]
    if not stem or stem[-1] not in CONSONANTS or letters(stem) < 2:
        return set()
    fronted = front(stem, rounded=False)
    return {fronted} if fronted != stem else set()


def lexicon(dictionaries):
    """(own words by kind, the parallel dictionary's words, names): own words are the Wiktionary's and SINHALA_WORDS."""
    db = sqlite3.connect(os.path.join(dictionaries, "si-en.sqlite"))
    own, weak, names = defaultdict(set), set(), set()
    for word, pos in db.execute("SELECT word_lc, pos FROM entries"):
        if " " in word or "-" in word or not is_word(word):
            continue
        if pos == "name":
            names.add(word)
        elif pos == "unknown":
            weak.add(word)
        elif pos in WORD_KINDS:
            own[word].add(pos)
    for word, kind in SINHALA_WORDS.items():
        own[word].add(kind)
    for form, word in SINHALA_FORMS.items():
        if form != word:
            own.pop(form, None)
            weak.discard(form)
    # (A name the pack has as a noun is a name: රනිල්.)
    for word in sorted(NOT_WORDS & set(own)):
        del own[word]
    # (Their case forms are the names' too: ස්මිත්ගේ.)
    return own, weak - set(own) - set(NOT_WORDS), (names | NAMES) - set(own)


# A spelling the pack lacks is the word of a pack word that is its case form when it is at least this common beside it.
UNPACKED_SHARE = 0.4
# (Or when it is at least this common beside it and, with its other forms, as common as it: ඇගයුම of ඇගයුමට.)
FAMILY_LEAST_SHARE = 0.05


def unpacked_bases(share, own, weak, made, names):
    """
    The spellings the pack lacks that no word makes and that are the noun a pack word no word makes is a case, indefinite or
    plural form of (භවය of භවයේ), not by a clitic alone, nor a verbal noun's (ඇමදීම is no form of ඇම).
    """
    def orphan(base):
        # (Not a verb's past relative, දුටුව of දුටුවා, nor a misspelt past, නොවුන of නොවුණ.)
        return (base + "ා" not in SINHALA_FORMS and base + "ා" not in FOLDS and not spelling_key(base).endswith(("ුන", "ුනු"))
                and base in share and base not in own and base not in weak and not made.get(base) and base not in SINHALA_FORMS
                and is_word(base) and letters(base) >= 3 and not {base, base[:-1], base[:-2]} & (NOT_WORDS | names)
                and not base.endswith("නවා") and not (base.endswith("ය") and (made.get(base[:-1]) or base[:-1] in SINHALA_FORMS)))

    keys = {spelling_key(w) for w in set(own) | weak}

    def family(base, word):
        """
        [base]'s share with its other bare forms that no word makes (ඇගයුම with ඇගයුම් beside ඇගයුමට), when [base] is no
        spelling of a word and no -ය or -ා on one (සැපතය of සැපත), and not too rare beside [word] to be more than a guess.
        """
        if (share[base] < FAMILY_LEAST_SHARE * share[word] or spelling_key(base) in keys
                or base.endswith(("ය", "ා")) and {base[:-1], base[:-2]} & (set(own) | weak)):
            return 0.0
        return share[base] + sum(share.get(f, 0.0) for f in bare_forms(base) if f != word and f not in own and not made.get(f))

    out = {}
    for word in sorted(weak):
        if (word in own or made.get(word) or word in SINHALA_FORMS or word in FOLDS or word.endswith(VERBAL_NOUN_ENDINGS)
                or word.endswith(VERBAL_TAILS) or spelling_key(word).endswith(("ුනා", "ුනු", "ුනේ")) or letters(word) < 3):
            continue
        value = share.get(word, 0.0)
        if not value:
            continue
        candidates = set()
        for cut in range(1, min(6, len(word) - 1)):
            stem = word[:-cut]
            candidates |= {stem, stem + "ය", stem + "ව", stem + "ා", stem + "යා", stem + "වා"}
        for base in sorted(candidates, key=lambda b: (-share.get(b, 0.0), b)):
            if (orphan(base) and (share[base] >= UNPACKED_SHARE * value or family(base, word) >= value) and word in bare_forms(base)
                    and not base.endswith("ේවා") and not (base.endswith("ක") and word == base + AL_LAKUNA)
                    and not (base.endswith(AL_LAKUNA) and word == base + "ට") and not (base.endswith("ා") and word.endswith("ලා"))):
                out.setdefault(base, word)
                break
    return out


def indefinite_forms(word):
    """A noun's indefinite forms (පොතක්, පොතකට; ළමයෙක්, ළමයෙකුට; ප්‍රශ්නයක්, ප්‍රශ්නක්)."""
    out = {word + t for t in ["ක්", "ක", "කට", "කින්", "කදී", "කි", "කුත්", "යක්", "යක", "යකට", "යකින්", "යකි"]}
    if word.endswith("ා"):
        out |= {word[:-1] + t for t in ["ෙක්", "ෙකු", "ෙකුට", "කු", "කුට", "ෙකුගේ", "කුගේ", "ෙකි"]}
    if word.endswith("ය"):
        out |= {word[:-1] + t for t in ["ක්", "ක", "කට", "කින්"]}
    return out


# A spelling the pack lacks is a name when its indefinite forms are less than this share of its forms, and its adverb in -ව
# less than the second.
NAME_INDEFINITE_SHARE = 0.005
NAME_ADVERB_SHARE = 0.05


def unpacked_name(word, share):
    """
    Whether a spelling the pack lacks is a name: a person or a place takes the cases but not the indefinite (කඩුවෙලට, මහේලගේ;
    no කඩුවෙලක්), as a noun does (භවයක), nor the adverb in -ව an adjective takes (නෛතිකව); a plural takes no indefinite
    either (සැදැහැවතුන්, නෝට්ටු).
    """
    if word.endswith(("න්", "ු", "ූ")):
        return False
    total = sum(share.get(f, 0.0) for f in bare_forms(word) | {word})
    return (total > 0 and sum(share.get(f, 0.0) for f in indefinite_forms(word)) < NAME_INDEFINITE_SHARE * total
            and share.get(word + "ව", 0.0) < NAME_ADVERB_SHARE * total)


def bare_forms(word):
    """A noun's case, indefinite and plural forms, and its stem's, without the clitics."""
    global CLITICS
    clitics, CLITICS = CLITICS, []
    try:
        return word_forms(word, {"unknown"})
    finally:
        CLITICS = clitics


def word_forms(word, kinds, known=frozenset()):
    forms = with_clitics({word}) - {word}
    if kinds & NOMINAL_KINDS and letters(word) >= 2:
        forms |= nominal_forms(word, known)
        stem = stem_of(word)
        if stem:
            # And its stem's forms (දිනය: දින, දිනක, දිනට, දිනවල).
            forms |= {stem} | nominal_forms(stem, known) | with_clitics({stem + t for t in ["වල", "වලට", "වලින්", "වලදී"]})
    if "verb" in kinds or word.endswith("නවා"):
        forms |= verb_forms(word)
    return forms


PLURAL_TAILS = ["", "වල", "වලට", "වලින්"]


def plural_stems(word):
    """
    A noun's plurals and adjectives that may be words of their own: ජාති of ජාතිය; on the single consonant of a doubled one,
    -ු or -ි (කටයුතු of කටයුත්ත, ගොඩනැගිලි of ගොඩනැගිල්ල, වැසි of වැස්ස); and -ු on a final consonant (තනතුරු of තනතුර,
    සතුටු of සතුට).
    """
    out = set()
    if word[-1] in CONSONANTS and letters(word) >= 3:
        out.add(word + "ු")
    if word.endswith("ිය") and letters(word) >= 3:
        out.add(word[:-1])
    # A noun in -ය has its plural in -ා too (යානය: යානා, රචනය: රචනා).
    if word.endswith("ය") and letters(word) >= 3 and word[-2] in CONSONANTS:
        out.add(word[:-1] + "ා")
    if len(word) > 3 and word[-1] in CONSONANTS and word[-2] == AL_LAKUNA and word[-3] == word[-1] and letters(word) >= 3:
        out |= {word[:-2] + "ු", word[:-2] + "ි"}
    return out


# Honorific endings of a person's noun (අධ්‍යක්ෂවරයා of අධ්‍යක්ෂ, රජතුමා of රජ).
PERSON_ENDINGS = ("වරයා", "තුමා")


def animate_stems(word):
    """
    An animate noun in -යා or -ුවා's bare stems (ගොවි and ගොවිය of ගොවියා, නිලධාරී of නිලධාරියා, සිසු of සිසුවා), and the noun before an honorific ending
    (සභාපති of සභාපතිවරයා). Not a stem before -ා alone, as a verb's absolutive ends so too (වෙහෙසා).
    """
    if not word.endswith("ා") or not word[-2:-1] in CONSONANTS or letters(word) < 3:
        return set()
    stem = word[:-1]
    out = set()
    if stem.endswith("ය") and letters(stem) >= 3 and stem[-2] != AL_LAKUNA:
        out |= {stem, stem[:-1]}
        if stem.endswith("ිය"):
            out.add(stem[:-2] + "ී")
    for ending in PERSON_ENDINGS:
        if word.endswith(ending) and letters(word[:-len(ending)]) >= 2:
            out.add(word[:-len(ending)])
    # A noun in -ුවා has its stem in -ු (සිසු of සිසුවා, නළු of නළුවා).
    if word.endswith("ුවා") and letters(word) >= 3:
        out.add(word[:-2])
    return out


# Letters written either way in one word: the second the spelling key has.
KEY_LETTERS = str.maketrans({"ඟ": "ග", "ඬ": "ඩ", "ඳ": "ද", "ඹ": "බ", "ළ": "ල", "ණ": "න", "ෑ": "ැ", "භ": "බ", "ථ": "ත"})


def spelling_key(word):
    """
    What [word]'s spellings share: ක්‍ෂ as ක්ෂ, no joiner (ප්රධාන, ප්‍රධාන), ත්ත්ව as ත්ව, ාංශ as ංශ, ං as න්, ඟ as ග, ළ as ල,
    ණ as න, ථ as ත, ී ූ as ි ු, an ordinal's -වැනි and -වෙනි as -වන, and ැ before a consonant and ැ once.
    """
    key = word.replace("ක්" + ZWJ + "ෂ", "ක්ෂ").replace(ZWJ, "")
    key = key.replace("ත්ත්ව", "ත්ව").replace("ාංශ", "ංශ").replace("ං", "න්").translate(KEY_LETTERS)
    key = re.sub("([ැඇ])([ක-ෆ])ැ", "\\1\\2", key)
    # An ordinal's -වැනි, -වෙනි and -වන (තුන්වැනි, තුන්වන).
    key = re.sub("(වැනි|වෙනි)$", "වන", key)
    # (Not -ීය, an adjective's, beside a noun's -ිය: වෘත්තීය "professional", වෘත්තිය "profession".)
    ending = "ීය" if key.endswith("ීය") else ""
    return key[:len(key) - len(ending)].replace("ී", "ි").replace("ූ", "ු") + ending


def same_letters(a, b):
    """Whether [a] and [b] are one spelling but for the joiner (රක්‍ෂිත, රක්ෂිත), which the pack may gloss apart."""
    return a != b and a.replace(ZWJ, "") == b.replace(ZWJ, "")


def tail_cost(word, form):
    """How many endings [form] adds to [word]: one, or two with a clitic."""
    tail = form[len(word):] if form.startswith(word) else form
    return 2 if any(tail.endswith(c) and tail != c for c in CLITICS) or tail.endswith("ුත්") else 1


def _source_counts(download):
    found = {}
    path = download(COUNTS_URL, "sinhala-para-dict-all_counts.txt")
    if path:
        counts = defaultdict(int)
        with open(path, encoding="utf-8") as f:
            for line in f:
                word, _, n = line.rstrip("\n").rpartition(",")
                if n.isdigit():
                    counts[word] += int(n)
        found["written"] = counts
    path = download(SUBTITLES_URL, "frequencywords-si.txt")
    if path:
        counts = defaultdict(int)
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2 and parts[1].isdigit():
                    counts[parts[0]] += int(parts[1])
        found["subtitles"] = counts
    path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{WIKIPEDIA}.tar.gz", f"leipzig-{WIKIPEDIA}.tar.gz")
    if path:
        import io
        import tarfile
        counts = defaultdict(int)
        with tarfile.open(path) as tar:
            member = next(m for m in tar.getmembers() if m.name.endswith("-words.txt"))
            for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 3 and parts[2].isdigit():
                    counts[parts[1]] += int(parts[2])
        found["wikipedia"] = counts
    return found


def blended(found):
    """form -> its share of the blend, the forms as the reader reads them (NFC, no non-joiner, no stray joiner)."""
    share = defaultdict(float)
    for kind, counts in found.items():
        total = sum(counts.values())
        for form, n in counts.items():
            form = clean(form)
            if is_word(form):
                share[form] += WEIGHTS[kind] * n / total
    return share


def build(size, download, dictionaries=None):
    dictionaries = dictionaries or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dictionaries")
    found = _source_counts(download)
    label = " + ".join(LABELS[k] for k in found)
    scores, forms = analyse(blended(found), dictionaries)
    return _rank(scores, forms, size, label)


def analyse(share, dictionaries):
    """Each word's score and its forms' shares: (word -> score, word -> form -> share)."""
    own, weak, names = lexicon(dictionaries)
    glosses = gloss_lemmas(dictionaries, os.path.dirname(dictionaries))
    actions = action_glossed(dictionaries)

    def noun_glossed(form):
        """Whether the pack glosses a verbal noun as a noun of its own, not as the action (බලපෑම "impact")."""
        return bool(glosses.get(form)) and form not in actions and not form.endswith(("මට", "මේ"))

    def unrelated(word, maker):
        """
        Whether [word] is no form of the short noun [maker] it looks like a form of: it is far commoner than the noun, and the
        pack glosses the two with no English word in common (නායක "leader" of නාය "landslide", කෙසේ "how" of කෙස "hair").
        A longer noun's forms are glossed apart often enough (කොටසක් "part", කොටස "section").
        """
        return (letters(maker) <= 2 and not maker.endswith("නවා")
                and share.get(word, 0.0) > UNRELATED_SHARE * share.get(maker, 0.0) and bool(glosses.get(word)) and bool(glosses.get(maker))
                and not glosses[word] & glosses[maker] and word not in verbal)

    def alike(a, b):
        """Whether the pack glosses [a] and [b] with an English word in common, or one the start of another (build, building)."""
        first, second = glosses.get(a, set()), glosses.get(b, set())
        return bool(first & second) or any(len(x) >= 5 and len(y) > len(x) and y.startswith(x) or len(y) >= 5 and len(x) > len(y)
                                           and x.startswith(y) for x in first for y in second)

    kinds = {w: ks for w, ks in own.items()}
    # Every word's forms: form -> the words that make it.
    made = defaultdict(set)
    verbal = defaultdict(set)
    # A word of its own keeps its -ය noun apart (රජ "king", රජය "government"), and so does a stem the pack glosses apart from
    # it (මත "on", මතය "opinion"; දහස "thousand", දහසය "sixteen"); other stems take it (වාහන: වාහනය).
    known = set(own) | {w for w in weak if w.endswith("ය") and glosses.get(w) and glosses.get(w[:-1]) and not alike(w, w[:-1])}
    for word in list(own) + sorted(weak):
        ks = kinds.get(word, {"unknown"})
        for form in word_forms(word, ks, known):
            if form in share or form in weak:
                made[form].add(word)
        for form in verb_forms(word):
            verbal[form].add(word)
        # (These two only when glossed alike or not at all, as they are often words of their own: අනේ of අන්, බිරිය of බුරනවා.)
        for form in (full_stem_forms(word) if ks & NOMINAL_KINDS and word[:-1] not in known else set()) | literary_pasts(word):
            if (form in share or form in weak) and form not in own and (not glosses.get(form) or alike(form, word)):
                made[form].add(word)
                if word.endswith("නවා"):
                    verbal[form].add(word)
        # An animate noun's bare stem, as compounds and speech have it (ගොවි of ගොවියා, ශිෂ්‍ය of ශිෂ්‍යයා, තාත්ත of තාත්තා), when the
        # pack glosses the two alike (not වැසි "rain" of වැසියා "resident").
        for stem in animate_stems(word):
            if (stem in share or stem in weak) and alike(stem, word):
                made[stem].add(word)
        # Another animate noun's plural in -න්, glossed alike (මිතුරන් of මිතුරා; not ඉක්මන් "quick" of ඉක්මා).
        # (And its plural in -ුන්: පුතුන් of පුතා.)
        # (And in -ු: හොරු of හොරා.)
        if word.endswith("ා") and word[-2:-1] in CONSONANTS and letters(word) >= 2:
            # (Not -ුම, a noun's: බෑවුම.)
            plurals = (with_clitics({word[:-1] + t for t in N_PLURAL_TAILS + U_PLURAL_TAILS + ["ුට", "ුගේ"]})
                       | {word[:-1] + "ු" + t for t in ["", "ත්", "ද"]})
            for form in plurals:
                if (form in share or form in weak) and form not in own and alike(form, word):
                    made[form].add(word)
        # A kin noun's plural in -ලා (මල්ලිලා of මල්ලි), and an -ිය noun's in -ින් (ජාතින් of ජාතිය), glossed alike.
        plurals = set()
        if word[-1:] in VOWEL_SIGNS and word[-1] != "ා" and letters(word) >= 2 and ks & NOMINAL_KINDS:
            plurals |= {word + t for t in ["ලා", "ලාට", "ලාගේ", "ලාව"]}
        if word.endswith("ිය") and letters(word) >= 3:
            plurals |= {word[:-2] + t for t in IYA_SHORT_PLURAL_TAILS}
        for form in with_clitics(plurals):
            if (form in share or form in weak) and form not in own and (not glosses.get(form) or alike(form, word)):
                made[form].add(word)
        for form in verbal_nouns(word):
            if (form in share or form in weak) and not noun_glossed(form):
                made[form].add(word)
                verbal[form].add(word)
        # A learned noun's person noun in -යා (විශේෂඥයා, විශේෂඥයෙක් of විශේෂඥ), glossed alike or not at all.
        # (When the pack has the person noun, it is the word, and this one its stem: animate_stems.)
        person = word + "යා"
        if word[-1] in CONSONANTS and not word.endswith(("ය", "ව")) and letters(word) >= 3 and person not in own and person not in weak:
            for form in {f for f in {person} | nominal_forms(person) if f.startswith(person[:-1])}:
                if (form in share or form in weak) and form not in own and (not glosses.get(form) or alike(form, word)):
                    made[form].add(word)
    # A hand fold's forms are its word's (බලපෑමක් of බලපෑම්), and NOT_FORMS are no forms of the words named.
    for variant, word in FOLDS.items():
        for form in word_forms(variant, kinds.get(variant, kinds.get(word, {"unknown"})), known):
            if ((form in share or form in weak) and form not in SINHALA_FORMS and form not in own
                    and (not glosses.get(form) or alike(form, word) or alike(form, variant))):
                made[form].add(word)
    for form, makers in NOT_FORMS.items():
        made[form] -= makers
        verbal[form] -= makers
    # A case form with the written language's -ය on it is that form's (හමුවකදීය "it was at a meeting": හමුවකදී, හමුව's).
    for word in sorted(weak):
        if word.endswith("ය") and word[:-1].endswith(CASE_ENDINGS) and made.get(word[:-1]):
            made[word] |= made[word[:-1]] - {word}

    # A pack word no word makes that is a case, indefinite or plural form of a spelling the pack lacks (භවයේ, භවයක of භවය;
    # ගොන්නක of ගොන්න; මහාචාර්යවරුන් of මහාචාර්යවරයා) is that spelling's, which is a word then, when the spelling is common
    # enough beside it.
    induced = unpacked_bases(share, own, weak, made, names)
    # (One with no indefinite forms is a name, which the list leaves out with its forms: කඩුවෙල, මහේල, එජාප.)
    induced_names = {base for base in induced if unpacked_name(base, share)}
    induced = {base: word for base, word in induced.items() if base not in induced_names}
    for base in sorted(induced):
        weak.add(base)
        for form in word_forms(base, {"unknown"}, known):
            if (form in share or form in weak) and form not in own and form not in SINHALA_FORMS:
                made[form].add(base)

    # A spelling's forms (පක්‍ෂයේ of පක්‍ෂය, පක්ෂය's), and a form by hand with a clitic on it (වීමත් of වීම, වෙනවා's).
    spelled = defaultdict(set)
    for form, word in SINHALA_FORMS.items():
        if form == word:
            continue
        made_forms = with_clitics({form}) - {form}
        if form in SPELLINGS:
            made_forms |= word_forms(form, kinds.get(word, {"unknown"}), known)
        for made_form in made_forms:
            if (made_form in share or made_form in weak) and made_form not in SINHALA_FORMS:
                made[made_form].add(word)
                if form in SPELLINGS:
                    spelled[made_form].add(word)
                if word.endswith("නවා"):
                    verbal[made_form].add(word)
    def cases(word, makers):
        """The share of [word]'s own case forms in the blend (දඬුවම: දඬුවමක්, දඬුවමට, දඬුවමෙන්) that [makers] do not make."""
        tests = {word + t for t in CASE_TEST_TAILS} | full_stem_forms(word)
        return sum(share.get(f, 0.0) for f in tests if f not in own and not made.get(f, set()) & makers)

    def bare(word):
        """[word]'s forms by rule without the clitics."""
        global CLITICS
        clitics, CLITICS = CLITICS, []
        try:
            return word_forms(word, kinds.get(word, {"unknown"}), known) | verb_forms(word)
        finally:
            CLITICS = clitics

    # A word another makes only by a clitic (දඬු + ම), a verb's spoken -ල, -ලා or -පු (මහනවා: මහල) or an animate noun's bare stem
    # (වර්ගයා: වර්ගය) is a word of its own when it takes the cases itself, as no such form does (දඬුවමක්, මහලේ, වර්ගයේ).
    for word in sorted(f for f in made if f in weak and f not in own):
        loose = set()
        for maker in made[word]:
            if maker == word:
                continue
            if (any(word.endswith(c) and (word[:-len(c)] == maker or maker in made.get(word[:-len(c)], ())
                                          or SINHALA_FORMS.get(word[:-len(c)]) == maker) for c in CLITICS)
                    and word not in bare(maker) and word not in SINHALA_FORMS):
                loose.add(maker)
            elif maker.endswith("නවා") and word.endswith(SPOKEN_VERB_TAILS) and word in verb_forms(maker):
                loose.add(maker)
            elif word in animate_stems(maker):
                loose.add(maker)
        if loose and cases(word, loose) >= CASED_SHARE * share.get(word, 0.0):
            made[word] -= loose
            verbal[word] -= loose
    # A pack name's case forms are the name's, which the list leaves out (ගාල්ලේ, ගාල්ලට of ගාල්ල), when the pack glosses them
    # alike or not at all and no word makes them.
    name_forms = {form for base in induced_names for form in bare_forms(base) | {base}
                  if form in weak and form not in own and not made.get(form)}
    for name in sorted(names):
        for form in nominal_forms(name, known):
            if form in weak and form not in own and not made.get(form) and (not glosses.get(form) or alike(form, name)):
                name_forms.add(form)
    # (A name by hand takes its stem's forms and every spelling of them, however glossed: ඊළමක්, වොෂිංටන්, හංගේරියා.)
    hand_keys = {spelling_key(form) for name in NAMES for form in word_forms(name, {"noun"}, known) | {name}}
    name_forms |= {word for word in weak if spelling_key(word) in hand_keys and word not in own and not made.get(word, set()) - {word}}
    # A compound verb's form written as one word, when the list has no such verb (ඉදිකළා, පත්කළා, සිදුකරන): the first word's,
    # or the verb's whose form that is (තෝරාගෙන of තෝරනවා, හොයාගෙන of සොයනවා).
    # (And such a form the pack lacks: සිදුකර, ඉදිකළේ.)
    orphans = {f for f in share if f not in own and f not in weak and not made.get(f) and f not in SINHALA_FORMS}
    for word in sorted(weak | orphans):
        # (ගත of ගන්නවා after a verb's absolutive: දැකගත of දකිනවා; after another word it is a word's: අන්තර්ගත.)
        if word.endswith("ගත") and SINHALA_FORMS.get(word[:-2], "").endswith("නවා"):
            made[word].add(SINHALA_FORMS[word[:-2]])
            verbal[word].add(SINHALA_FORMS[word[:-2]])
            continue
        parts = joined_parts(word)
        loose = False
        if not parts:
            parts, loose = joined_parts(word, loose=True), True
        if not parts or parts[0] + parts[1] in own or parts[0] + parts[1] in weak:
            continue
        first, base = parts
        if loose:
            # (Not a female noun in -විය, සිසුවිය of සිසුවා, nor an ordinal, අටවන of අට.)
            if ((first in own or first in weak) and first not in verbal and alike(word, first)
                    and share.get(first, 0.0) >= share.get(word, 0.0)
                    and not (word.endswith("විය") and (first + "වා" in own or first + "වා" in weak))
                    and not any(g in ORDINALS or g.endswith("th") for g in glosses.get(word, ()))):
                made[word].add(first)
            continue
        # A verb's absolutive before ගන්නවා is that verb's (තෝරාගෙන); before වෙනවා only a word of its own, as a causative's
        # stem is no word (ඉගැන්වීම, හැකිවීම).
        verbs = set()
        if base == "ගන්නවා":
            verbs = {SINHALA_FORMS[first]} if SINHALA_FORMS.get(first, "").endswith("නවා") else set(verbal.get(first, ()))
        if verbs:
            for verb in verbs:
                made[word].add(verb)
                verbal[word].add(verb)
        elif first in own or first in weak and first not in verbal and (
                base != "වෙනවා" or (not glosses.get(word) or alike(word, first)) and share.get(first, 0.0) >= share.get(word, 0.0)):
            made[word].add(first)
        elif base == "කරනවා" and first not in verbal and len({m for m in made.get(first, ()) if m in own or m in weak}) == 1:
            # (A first word that is a word's form is that word's: පූජාකර of පූජා, පූජාව's.)
            made[word] |= {m for m in made[first] if m in own or m in weak}
    # A word only the parallel dictionary has is a word when no shorter word makes it, and when it is no stem of a noun in -ය
    # or -ව that is common enough beside it (ප්‍රශ්න of ප්‍රශ්නය; not ජාතික "national" of the rare ජාතිකය).
    stems = {}
    for word in set(own) | weak:
        stem = stem_of(word)
        if stem in weak and share.get(word, 0.0) >= STEM_SHARE * share.get(stem, 0.0):
            stems[stem] = word
    # A verb first, as its forms are shorter than it (හදන of හදනවා).
    words = set(own) | {w for w in weak if w.endswith("නවා") and not any(m in own for m in made.get(w, ()))}
    def definite_of(form, word):
        """Whether [form] is a case of [word]'s definite form, glossed alike (පාර්ලිමේන්තුවේ of පාර්ලිමේන්තුව of පාර්ලිමේන්තු)."""
        return (not word.endswith("නවා") and alike(form, word)
                and any(w in (word + "ය", word + "ව") and w != form for w in made.get(form, ())))

    def chained(form, word):
        """
        Whether [form] is a case of a form of [word] that is no word, glossed alike or not at all (හැඟීමක් of හැඟීම of හැඟෙනවා,
        ක්‍රියාවට of ක්‍රියාව of ක්‍රියා): of a verb only its verbal noun takes cases.
        """
        # (A verbal noun the verb makes by rule is the verb's however glossed: විමසීමකදී of විමසීම of විමසනවා.)
        return any(w != form and w not in words and word in made.get(w, ()) and (not glosses.get(form) or alike(form, w))
                   and (not glosses.get(w) or not glosses.get(word) or alike(w, word) or word in verbal.get(w, ()))
                   and (not word.endswith("නවා") or w.endswith(VERBAL_NOUN_ENDINGS)) for w in made.get(form, ()))

    def made_by_word(word):
        """Whether a word makes [word], or makes the definite form or the form it is a case of."""
        return (any(w in words and not unrelated(word, w) for w in made.get(word, ()) if w != word)
                or any(definite_of(word, g) or chained(word, g)
                       for w in made.get(word, ()) if w not in words for g in made.get(w, ()) if g in words))

    def negated(word):
        """Whether [word] is a verb's form with the negative prefix the pack has as a word (නොවුණත්, නොවුව of වෙනවා)."""
        rest = word[len(NEGATIVE):]
        if not word.startswith(NEGATIVE) or letters(rest) < 2:
            return False
        # (However glossed when the rest is a verb's form by rule: නොදැනෙන of දැනෙන, දැනෙනවා's.)
        return (SINHALA_FORMS.get(rest, "").endswith("නවා")
                or any(not glosses.get(word) or alike(word, v) or rest in verb_forms(v) for v in verbal.get(rest, ())))

    for word in sorted(weak, key=lambda w: (len(w), w)):
        # (A spelling's form is its word's even when that word is longer and not yet taken: අමාත්‍යංශ of අමාත්‍යාංශය.)
        if (word not in stems and word not in name_forms and not made_by_word(word) and not negated(word)
                and not any(w != word and (w in own or w in weak) for w in spelled.get(word, ()))):
            words.add(word)
    # A plural shorter than its noun, or as long (නිලධාරීන්, නිලධාරින් of නිලධාරියා, ළමයි of ළමයා), is the noun's.
    for word in sorted(words & weak, key=lambda w: (len(w), w)):
        if any(w in words and w.endswith("ා") and len(w) >= len(word) and w != word and not unrelated(word, w) for w in made.get(word, ())):
            words.discard(word)
    # One word in two spellings (ක්‍ෂ and ක්ෂ, ඟ and ග, ළ and ල, කැමැති and කැමති): the rarer is the commoner's when the pack glosses
    # them alike; FOLDS by hand first.
    variant_of = {v: w for v, w in FOLDS.items() if w in words}
    # A compound verb in -කරනවා or -වෙනවා written as one word the pack lacks is its first word's, glossed alike (පළකරනවා,
    # පළවෙනවා: පළ; not සැඟවෙනවා, an e-stem), and
    # one in -ගන්නවා on a verb's absolutive that verb's (දැකගන්නවා: දකිනවා).
    for verb in sorted(words & weak):
        for base in ("කරනවා", "වෙනවා", "ගන්නවා"):
            first = verb[:-len(base)]
            if not verb.endswith(base) or letters(first) < 2 or verb in variant_of:
                continue
            if base == "ගන්නවා":
                if SINHALA_FORMS.get(first, "").endswith("නවා") and SINHALA_FORMS[first] in words:
                    variant_of[verb] = SINHALA_FORMS[first]
            elif first in words and alike(first, verb):
                variant_of[verb] = first
    by_key = defaultdict(list)
    for word in words:
        by_key[spelling_key(word)].append(word)
    for group in by_key.values():
        group.sort(key=lambda w: (-share.get(w, 0.0), w))
        for word in group[1:]:
            # (A spelling the pack lacks, which has no gloss, is its pack spelling's: නඟරය of නගරය.)
            head = next((w for w in group if w != word and w not in variant_of
                         and (alike(w, word) or same_letters(w, word) or word in induced and w not in induced)), None)
            if head and word not in variant_of and share.get(head, 0.0) >= share.get(word, 0.0):
                # (The spelling with the joiner in ්‍ය or ්‍ර is the word, however rare: උද්‍යෝගය, not උද්යෝගය; ක්ෂ is
                # written without it.)
                if (same_letters(head, word) and re.search(AL_LAKUNA + ZWJ + "[රය]", word) and ZWJ not in head
                        and "ක්" + ZWJ + "ෂ" not in word and head not in variant_of):
                    variant_of[head] = word
                else:
                    variant_of[word] = head
    # A spelling of a word folded by hand is that word's too (අධිකාරී as අධිකාරි, අධිකාරිය's).
    folded_keys = {spelling_key(v): w for v, w in FOLDS.items() if v in variant_of}
    for word in sorted(words):
        head = folded_keys.get(spelling_key(word))
        if head and word not in variant_of and word != head and head in words:
            variant_of[word] = head
    # A noun and its shorter plural, glossed alike, are one word, the commoner (කටයුතු: කටයුත්ත; ජාතිය: ජාති).
    for noun in sorted(words):
        # (Any spelling of the plural, but -ු itself: ලක්වූ is a past of ලක්ව.)
        for plural in sorted(w for p in plural_stems(noun) for w in [p] + (by_key.get(spelling_key(p), []) if p != noun + "ු" else [])):
            if plural in words and plural not in variant_of and noun not in variant_of and alike(plural, noun):
                rarer, commoner = sorted((plural, noun), key=lambda w: (share.get(w, 0.0), w))
                variant_of[rarer] = commoner
    # A verb the pack lacks (දරනවා, කැඳවනවා) has its forms the pack has under its commonest one (දරන: දරා, දැරූ, දැරීම), when the
    # pack glosses them alike, and its other forms too.
    # A literary verb the pack lacks is its spoken one's (ගසනවා: ගහනවා, ගසා, ගැසූ).
    for verb in sorted({w for w in share if w.endswith("නවා")} | set(LITERARY_VERBS)):
        if verb in own or verb in weak or verb in NOT_WORDS or verb.startswith(NEGATIVE) or letters(verb) < 4:
            continue
        rule_forms = (verb_forms(verb) | {verb} | absolutives(verb) | literary_pasts(verb)
                      | {f for f in verbal_nouns(verb) if not noun_glossed(f)})
        # (A hand fold stays in its verb's group, which follows it: ලැබිය.)
        group = sorted((w for w in rule_forms if w in words and w in weak and (w not in variant_of or w in FOLDS)),
                       key=lambda w: (-share.get(w, 0.0), w))
        spoken = LITERARY_VERBS.get(verb) or SINHALA_FORMS.get(verb, "")
        if not spoken:
            # Or the verb two of its forms are listed under by hand (පැවැත්වේ, පැවැත්විණ: පවත්වනවා).
            listed = sorted(SINHALA_FORMS[w] for w in verb_forms(verb)
                            if w in HAND_FORMS and SINHALA_FORMS.get(w, "").endswith("නවා"))
            spoken = next((v for v in listed if listed.count(v) >= 2), "")
        if spoken.endswith("නවා") and spoken in words:
            group = [spoken] + group
        # A compound verb some of whose forms written as one word are its first word's has the rest there too (කොටුවී,
        # කොටුවෙලා: කොටුව).
        firsts = set()
        base = next((b for b in COMPOUNDED if verb.endswith(b) and letters(verb[:-len(b)]) >= 2), None)
        if base and any(verb[:-len(base)] in made.get(w, ()) for w in rule_forms):
            stem = verb[:-len(base)]
            firsts = {stem} if stem in words else {w for w in made.get(stem, set()) & words if alike(stem, w)}
            # (A word commoner than the compound's forms, not a causative's stem: ඉගැන් of ඉගැන්වීම.)
            most = max((share.get(g, 0.0) for g in group), default=0.0)
            firsts = {w for w in firsts if w not in verbal and share.get(w, 0.0) >= most}
        if len(firsts) == 1 and not spoken:
            first = next(iter(firsts))
            for w in group:
                if (w != first and w not in NOT_JOINED
                        and (alike(w, first) or not w.endswith(NOT_JOINED_FORMS + tuple(LOOSE_JOINED_FORMS["වෙනවා"])))):
                    variant_of.setdefault(w, first)
            for form in rule_forms:
                if form in share and form not in words:
                    made[form].add(first)
            continue
        # A verb the corpus has in its -නවා form too is the word, with the forms that are surely its (මුණගැහෙනවා: මුණගැහුණා).
        if not spoken and share.get(verb, 0.0) > 0 and verb not in words:
            sure = [w for w in group if w.endswith(VERBAL_TAILS + SURE_VERB_TAILS)]
            if sure:
                words.add(verb)
                for w in group:
                    if w in sure or any(alike(w, o) for o in sure if o != w):
                        variant_of.setdefault(w, verb)
                for form in rule_forms:
                    if form in share and form not in words:
                        made[form].add(verb)
                        verbal[form].add(verb)
                continue
        if len(group) < 2:
            continue
        # The commonest that is surely a form of it (not පුරා "throughout" of පුරනවා).
        head = next((w for w in group if w == spoken or w.endswith(VERBAL_TAILS) or any(alike(w, o) for o in group if o != w)), None)
        if not head:
            continue
        group = [head] + [w for w in group if w != head]
        # (The absolutive in -ා too when the verb is known by hand: ගසා of ගසනවා, ගහනවා's.)
        tails = VERBAL_TAILS + ("ා",) if head == spoken else VERBAL_TAILS
        joined = [w for w in group[1:] if alike(w, head) or w.endswith(tails)]
        if not joined:
            continue
        for w in joined:
            variant_of.setdefault(w, head)
        for form in rule_forms:
            if form in share and form not in words:
                made[form].add(head)
                verbal[form].add(head)
    # A misspelling of a word's form, commoner and glossed alike, is that word's (හදුන්වා of හඳුන්වා, ලැබු of ලැබූ).
    # (A spelling the pack lacks, which has no gloss, is the word's when the form is: පරික්ෂණ of පරීක්ෂණ.)
    form_keys = defaultdict(list)
    for form in made:
        if form not in words and form in share and (glosses.get(form) or form in SINHALA_FORMS):
            form_keys[spelling_key(form)].append(form)
    for form, word in SINHALA_FORMS.items():
        if form not in words and form in share and word in words and not made.get(form):
            made[form] = {word}
            form_keys[spelling_key(form)].append(form)
    for word in sorted(words & weak):
        if word in variant_of:
            continue
        for form in sorted(form_keys.get(spelling_key(word), ())):
            makers = sorted(m for m in made[form] if m in words and m != word)
            if (form != word and len(makers) == 1 and share[form] >= share.get(word, 0.0)
                    and (alike(word, form) or same_letters(word, form) or word in induced)):
                variant_of[word] = makers[0]
                break
    # A verb's stem or absolutive written as a word (ඉල්ල of ඉල්ලනවා, අතුගා of අතුගානවා), glossed alike, is the verb's.
    for word in sorted(words & weak):
        if word in variant_of or letters(word) < 2:
            continue
        verbs = [word + "නවා", word + "ිනවා", word + "ෙනවා"] + ([word[:-1] + "නවා"] if word.endswith("ා") else [])
        verb = next((v for v in verbs if v in words and v not in variant_of and alike(word, v)), None)
        if verb:
            variant_of[word] = verb
    # (And a hand fold whose word is one only since the verbs above: ගළපනවා of ගලපනවා.)
    for variant, word in FOLDS.items():
        if word in words and variant not in variant_of and variant != word:
            variant_of[variant] = word
    words -= set(variant_of)

    def resolved(word):
        for _ in range(3):
            word = variant_of.get(word, word)
        return word

    def heads_of(form):
        """(the word the form is itself, or None; the other words it is a form of)."""
        if form in SINHALA_FORMS:
            return None, {SINHALA_FORMS[form]}
        if form in variant_of:
            return None, {resolved(form)}
        if form in NOT_WORDS or (form in names or form in name_forms) and form not in made:
            return None, set()
        if form.startswith(NEGATIVE) and len(form) > 3 and form not in words:
            rest = form[len(NEGATIVE):]
            if rest in SINHALA_FORMS and SINHALA_FORMS[rest].endswith("නවා"):
                return None, {SINHALA_FORMS[rest]}
            verbs = {w for w in verbal.get(rest, ()) if w in words}
            if verbs:
                return None, verbs
        own_word = form if form in words else None
        makers = {resolved(w) for w in made.get(form, ())} - {form}
        verbs = {resolved(w) for w in verbal.get(form, ())} & makers & words
        if not own_word and not makers & words:
            # A case of a definite form that is no word (පාර්ලිමේන්තුවේ of පාර්ලිමේන්තුව, itself පාර්ලිමේන්තු's).
            makers = {resolved(g) for w in makers for g in made.get(w, ()) if resolved(g) in words and definite_of(form, g)} - {form}
            if not makers:
                # Or a case of a form that is no word (හැඟීමක් of හැඟීම, a form of හැඟෙනවා).
                makers = {resolved(g) for w in made.get(form, ()) for g in made.get(w, ()) if resolved(g) in words and chained(form, g)} - {form}
        makers &= words
        if own_word:
            return own_word, verbs
        nouns = makers - verbs
        if nouns:
            fewest = min(tail_cost(w, form) for w in nouns)
            nouns = {w for w in nouns if tail_cost(w, form) == fewest}
            # Of those, the ones that share the most of it (මහලට is මහල + ට, not මහා's stem මහ + ලට).
            longest = max(len(os.path.commonprefix([w, form])) for w in nouns)
            nouns = {w for w in nouns if len(os.path.commonprefix([w, form])) == longest}
        return None, verbs | nouns

    heads = {form: heads_of(form) for form in share}
    alone = defaultdict(float)
    for form, (own_word, others) in heads.items():
        every = ({own_word} if own_word else set()) | others
        if len(every) == 1:
            alone[next(iter(every))] += share[form]
    scores = defaultdict(float)
    forms = defaultdict(dict)
    for form, value in share.items():
        own_word, others = heads[form]
        if own_word and others and max(alone.get(o, 0.0) for o in others) <= value:
            chosen = {own_word}
        else:
            chosen = others or ({own_word} if own_word else set())
        if not chosen:
            continue
        weights = {h: alone.get(h, 0.0) for h in chosen}
        whole = sum(weights.values())
        for head in chosen:
            part = weights[head] / whole if whole else 1 / len(chosen)
            if part <= 0:
                continue
            scores[head] += value * part
            forms[head][form] = forms[head].get(form, 0.0) + value * part
    return scores, forms


def _rank(scores, forms, size, label):
    ranked = sorted(scores, key=lambda w: (-scores[w], w))[:size]
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        listed = sorted((f for f in forms[word] if forms[word][f] >= LEAST_FORM_SHARE), key=lambda f: (-forms[word][f], f))[:FORMS_LISTED]
        if word not in listed:
            listed = [word] + listed[:FORMS_LISTED - 1]
        lines.append(word + "\t" + " ".join(listed))
    return "\n".join(lines) + "\n", label


def checker_word(word, ranks):
    """
    The listed form [word] is with a clitic written on that the list lacks with it (ගෙදරත් of ගෙදර, පොතෙනුත් of පොතෙන්,
    පොතකි of පොතක්), or None (check_course).
    """
    candidates = []
    if word.endswith("ුත්"):
        candidates.append(word[:-3] + AL_LAKUNA)
    if word.endswith("ත්"):
        candidates.append(word[:-2])
    if word.endswith(("ද", "ම")):
        candidates.append(word[:-1])
    if word.endswith("යි"):
        candidates.append(word[:-2])
    if word.endswith("කි"):
        candidates.append(word[:-1] + AL_LAKUNA)
    return next((c for c in candidates if letters(c) >= 2 and c in ranks), None)
