"""
The Gujarati frequency list (build_frequency_list.py --language gu).

Gujarati writes a noun with its case postposition joined on (ઘરમાં, રામનો, છોકરાને, શાળાએ), after the noun's oblique form
(છોકરો, છોકરાને; છોકરું, છોકરાંને), and a verb's endings on its stem (કરું, કરે, કર્યું, કરશે, કરતો, કરવામાં). The gu-en pack
has tables for some words, many of them wrong for irregular verbs (જવું's જ, જય), and simplemma knows no Gujarati. So each word
of the pack (and GUJARATI_WORDS, everyday words it lacks) is declined or conjugated here by its ending, and a corpus form is
counted for the words it is a form of: by hand (GUJARATI_FORMS, IRREGULAR), by the pack's tables, or by these rules. A form
that is a word of the pack itself keeps its count (જો "if", not જોવું's "look!"), unless the word it is also a form of is
OWN_YIELD times as common by its forms of no other word (કાનો of કાન). A form of several words is shared between them by how
common each is by its forms of no other word.

The pack has some 6,500 words, so a form no word of it explains is the form of a word it lacks, which the corpus shows
(induce): a verb by its telling forms (ચમકવું, ફેલાવું; a causative is a verb of its own: વગાડવું, બેસાડવું), a noun or
adjective by its bare form and cases (ધુમાડો, બાજરી, હલકું). The pack's noise and the corpus's are left out (pack_noise,
corpus_noise, plainly_word, fold_found, drop_loans, NOISE_BY_HAND): names, places, castes, English, Hindi, dialect, pieces,
words written solid, other spellings and forms of words.

The words are counted from Leipzig's Gujarati news and Wikipedia sentences, as the reader cuts them (GUJARATI_WORD). Most of
the 2011 news crawl is Gujarat Samachar's pages, whose legacy-font conversion wrote some letters wrongly: રૂ as રૃ (શરૃ,
જરૃર), ધ before a vowel sign or virama as ઘ (વઘુ, ઘ્યાન), a doubled ા (વિજ્ઞાાન), ુ before ્ર (ગુ્રપ), and a consonant + ્ય as
consonant + ય (ઘટયા), ક્તિ as કિત (વ્યકિત, શકિત), and two vowel signs in a row (સાૃથે). A word of those pages is counted as
its repaired spelling (repaired) when the other sources write that spelling more often than the one the page has. The
pages' િ before a conjunct (ટિ્વટ, which other news pages have too) is put after it, and two vowel signs in a row elsewhere
are the first (broken).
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
from collections import defaultdict
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICTIONARIES = os.path.join(ROOT, "dictionaries")

# As the reader's Gujarati wordCharacters (the Gujarati block), without the Gujarati digits: numbers are no words. The
# reader reads no zero-width joiner as part of a word; the corpora's few (in a half form, અન્‍ય) are dropped before counting.
GUJARATI_LETTERS = "઀-૥૰-૿"
GUJARATI_WORD = re.compile(f"[{GUJARATI_LETTERS}]+")
JOINERS = str.maketrans("", "", "‌‍")
CONSONANTS = {chr(c) for c in range(0x0A95, 0x0ABA)}
NUKTA = "઼"
VIRAMA = "્"
VOWEL_SIGNS = {chr(c) for c in range(0x0ABE, 0x0AC9)} | {"ૉ", "ો", "ૌ", "ે", "ૈ"}
VOWEL_LETTERS = {chr(c) for c in range(0x0A85, 0x0A95)}
WORD_KINDS = {"noun", "adj", "verb", "adv", "pron", "num", "conj", "det", "intj", "particle", "postp", "prep", "phrase"}
NOMINAL_KINDS = {"noun", "adj", "num", "det"}
FORMS_LISTED = 400
# A word must be counted this often (all its forms, in all the corpora) to be listed: below it the corpora's typos.
LEAST_COUNT = 4

LEIPZIG_NEWS = ["guj_newscrawl_2011_300K", "guj_news_2020_30K"]
LEIPZIG_WIKIPEDIA = ["guj_wikipedia_2021_100K"]
# Each kind of text's share of the blend: Gujarat Samachar's pages (two thirds of the news words), the other news pages,
# and Wikipedia, whose articles add their own words (તાલુકો, વસ્તી) and are a quarter.
WEIGHTS = {"samachar": 0.5, "news": 0.25, "wikipedia": 0.25}

# The postpositions a noun takes written on (ઘરમાં, ઘરનો, ઘરથી, ઘરમાંથી), after its oblique form.
CASE_TAILS = ["ને", "નો", "ની", "નું", "ના", "નાં", "થી", "માં", "માંથી", "માંનો", "માંની", "માંનું", "માંના", "નાથી", "નામાં", "નાં"]


ADVERB_TAILS = ["નો", "ની", "નું", "ના", "નાં", "થી", "માં"]


def consonant_final(word):
    last = word[-2] if word.endswith(NUKTA) and len(word) > 1 else word[-1]
    return last in CONSONANTS


def long_i(form):
    """[form] with ઇ after a letter written ઈ, the dictionary's spelling (થઇ as થઈ, કોઇ as કોઈ)."""
    return form[:1] + form[1:].replace("ઇ", "ઈ")


def with_short_i(forms):
    """
    The forms with ઈ after a letter also spelled with ઇ (થઈ, થઇ; કોઈ, કોઇ), as half the texts write them, and a past in
    -યું also without its nasal (કર્યુ, કહ્યુ), as Gujarat Samachar's pages often write it.
    """
    out = set(forms) | {f[:1] + f[1:].replace("ઈ", "ઇ") for f in forms if "ઈ" in f[1:]}
    return out | {f[:-1] for f in out if f.endswith("યું")}



def nominal_forms(word):
    """A noun's (or adjective's used as one) forms: its oblique and plural, each with the postpositions written on."""
    if word.endswith("ો") and len(word) > 2:
        oblique = word[:-1] + "ા"
        bases = [oblique, oblique + "ઓ"]
        forms = {word, word[:-1] + "ે", oblique + "એ", oblique + "ઓએ"}
    elif word.endswith("ું") and len(word) > 2:
        stem = word[:-2]
        bases = [stem + "ા", stem + "ાં", stem + "ાંઓ"]
        forms = {word, stem + "ે", stem + "ાએ", stem + "ાંએ", stem + "ાંઓએ"}
    else:
        plural = word + ("ો" if consonant_final(word) else "ઓ")
        bases = [word, plural]
        forms = {word + ("ે" if consonant_final(word) else "એ"), plural + "એ"}
    return forms | set(bases) | {b + t for b in bases for t in CASE_TAILS}


def adjective_forms(word):
    """An adjective's gender and number forms (સારો, સારી, સારું, સારા, સારાં, સારે) and theirs used as nouns (નાનાને, મોટીઓ)."""
    if word.endswith("ું") and len(word) > 2:
        stem = word[:-2]
        return nominal_forms(word) | nominal_forms(stem + "ો") | nominal_forms(stem + "ી")
    return nominal_forms(word)


# A verb's endings on its stem (કર of કરવું), and on a stem ending in a vowel (ખા of ખાવું, જો of જોવું).
CONSONANT_STEM_TAILS = ["ું", "ે", "ીએ", "ો", "ીશ", "શે", "ીશું", "શો", "શું", "્યો", "્યું", "્યા", "્યાં", "ી", "ીને", "તો", "તી",
                        "તું", "તા", "તાં", "ેલો", "ેલી", "ેલું", "ેલા", "ેલાં", "ેલ", "જે", "જો", "નાર", "નારા", "નારી", "નારો",
                        "નારું", "તાંની"]
VOWEL_STEM_TAILS = ["ઉં", "ઈએ", "ઓ", "ઈશ", "શે", "ઈશું", "શો", "શું", "યો", "યું", "યા", "યાં", "ઈ", "ઈને", "તો", "તી", "તું",
                    "તા", "તાં", "યેલો", "યેલી", "યેલું", "યેલા", "યેલાં", "જે", "જો", "નાર", "નારા", "નારી"]
# The infinitive's (કરવ- of કરવું) forms: its genders, its oblique with the postpositions (કરવામાં, કરવાનું), the passive.
INFINITIVE_TAILS = ["ું", "ો", "ી", "ા", "ાં", "ાનું", "ાનો", "ાની", "ાના", "ાનાં", "ામાં", "ાથી", "ાને", "ાય", "ાયો", "ાયું", "ાયા",
                    "ાઈ", "ાશે", "ાતું", "ાતો", "ાતી", "ાતા", "ાતાં"]
PASSIVE_TAILS = ["ાય", "ાયો", "ાયું", "ાયા", "ાયાં", "ાઈ", "ાશે", "ાતું", "ાતો", "ાતી", "ાતા", "ાતાં", "ાયેલું", "ાયેલા", "ાયેલી", "ાયેલો"]

# The verbs whose forms no rule makes, written out; their infinitive's forms (જવામાં, લેવાનું) are added by rule.
IRREGULAR = {
    "હોવું": "છે છું છો છીએ હતો હતી હતું હતા હતાં હતુ હશે હોઈશ હોઈશું હશો હોય હોઉં હોઈએ હો હોવ હોત હોઈ હોઈને નથી નહોતો નહોતી "
             "નહોતું નહોતા નહોતાં હોતો હોતી હોતું હોતા હોતાં",
    "જવું": "જાઉં જાય જઈએ જાઓ જાવ જા જજે જજો જઈશ જશે જઈશું જશો ગયો ગઈ ગયું ગયા ગયાં ગયેલો ગયેલી ગયેલું ગયેલા ગયેલાં ગયેલ જતો "
            "જતી જતું જતા જતાં જઈ જઈને જનાર જનારા",
    "થવું": "થાઉં થાય થઈએ થાઓ થા થજે થજો થઈશ થશે થઈશું થશો થયો થઈ થયું થયા થયાં થયેલો થયેલી થયેલું થયેલા થયેલાં થયેલ "
            "થતો થતી થતું થતા થતાં થઈને થાત થનાર થનારા",
    "લેવું": "લઉં લે લઈએ લો લેજે લેજો લઈશ લેશે લઈશું લેશો લીધો લીધી લીધું લીધા લીધાં લીધેલો લીધેલી લીધેલું લીધેલા લીધેલાં "
             "લેતો લેતી લેતું લેતા લેતાં લઈ લઈને લેત લેનાર લેનારા",
    "દેવું": "દઉં દે દઈએ દો દેજે દેજો દઈશ દેશે દઈશું દેશો દીધો દીધી દીધું દીધા દીધાં દીધેલો દીધેલી દીધેલું દીધેલા દેતો દેતી "
             "દેતું દેતા દેતાં દઈ દઈને દેત દેનાર",
    "ખાવું": "ખાઉં ખાય ખાઈએ ખાઓ ખા ખાજે ખાજો ખાઈશ ખાશે ખાઈશું ખાશો ખાધો ખાધી ખાધું ખાધા ખાધાં ખાધેલો ખાધેલી ખાધેલું ખાધેલા "
             "ખાતો ખાતી ખાતા ખાતાં ખાઈ ખાઈને ખાત ખાનાર ખવાય ખવાશે ખવાયું",
    "પીવું": "પીઉં પીએ પીઓ પી પીજે પીજો પીશ પીઈશ પીશે પીશું પીશો પીધો પીધી પીધું પીધા પીધાં પીધેલો પીધેલું પીતો પીતી પીતું "
             "પીતા પીતાં પીને પીત પીનાર",
    "જોવું": "જોઉં જુએ જુઓ જોજે જોજો જોઈશ જોશે જોઈશું જોશો જોયો જોઈ જોયું જોયા જોયાં જોયેલો જોયેલું જોયેલી જોયેલા જોતો જોતી "
             "જોતું જોતા જોતાં જોઈને જોત જોનાર જોનારા",
    "બેસવું": "બેસું બેસે બેસીએ બેસો બેસ બેસજે બેસજો બેસીશ બેસશે બેસીશું બેસશો બેઠો બેઠી બેઠું બેઠા બેઠાં બેઠેલો બેઠેલી બેઠેલું "
              "બેઠેલા બેઠેલાં બેસતો બેસતી બેસતું બેસતા બેસતાં બેસી બેસીને બેસત બેસનાર",
    "સૂવું": "સૂઉં સૂએ સૂઈએ સૂઓ સૂ સૂજે સૂજો સૂઈશ સૂશે સૂઈશું સૂશો સૂતો સૂતી સૂતું સૂતા સૂતાં સૂઈ સૂઈને સૂનાર",
    "ધોવું": "ધોઉં ધુએ ધોઈએ ધુઓ ધોજે ધોઈશ ધોશે ધોયો ધોઈ ધોયું ધોયા ધોયાં ધોતો ધોતી ધોતું ધોતા ધોઈને",
    "રોવું": "રોઉં રુએ રોઈએ રુઓ રોજે રોઈશ રોશે રોયો રોઈ રોયું રોયા રોતો રોતી રોતું રોતા રોતાં રોઈને",
    "મરવું": "મરું મરે મરીએ મરો મર મરીશ મરશે મર્યો મરી મર્યું મર્યા મર્યાં મરેલો મરેલી મરેલું મરેલા મરતો મરતી મરતું મરતા "
             "મરતાં મરીને મૂઓ મૂઈ મૂઉં",
}

# The personal and other pronouns' forms (the pack files the possessives મારું, તારું, તમારું under હું, તું, તમે): word -> forms.
PRONOUNS = {
    "હું": "મને મેં મારું મારો મારી મારા મારાં મારે મારાથી મારામાં મારૂં",
    "અમે": "અમને અમારું અમારો અમારી અમારા અમારાં અમારે અમારાથી અમારામાં",
    "આપણે": "આપણને આપણું આપણો આપણી આપણા આપણાં આપણાથી આપણામાં",
    "તું": "તને તેં તારું તારો તારી તારા તારાં તારે તારાથી તારામાં",
    "તમે": "તમને તમારું તમારો તમારી તમારા તમારાં તમારે તમારાથી તમારામાં",
    "આપ": "આપને આપનું આપનો આપની આપના આપનાં આપશ્રી",
    "તે": "તેમાંથી તેને તેણે તેનું તેનો તેની તેના તેનાં તેમાં તેનાથી તેનામાં",
    "તેઓ": "તેમને તેમણે તેમનું તેમનો તેમની તેમના તેમનાં તેઓએ તેમનામાં તેમનાથી તેઓને તેઓનું તેઓની તેઓના",
    "એ": "એમાંથી એને એણે એનું એનો એની એના એનાં એમાં એનાથી એનામાં એમને એમણે એમનું એમનો એમની એમના એમનાં એમનામાં "
         "એમનાથી એઓ",
    "આ": "આમાંથી આને આણે આનું આનો આની આના આનાં આમાં આનાથી આનામાં આમને આમણે આમનું આમનો આમની આમના આમનાં આમનામાં",
    "જે": "જેમાંથી જેને જેણે જેનું જેનો જેની જેના જેનાં જેમાં જેનાથી જેનામાં જેમને જેમણે જેમનું જેમનો જેમની જેમના જેમનાં જેઓ",
    "કોણ": "કોને કોણે કોનું કોનો કોની કોના કોનાં",
    "કોઈ": "કોઈને કોઈનું કોઈનો કોઈની કોઈના કોઈએ કોઈમાં કોઈથી",
    "પોતે": "પોતાને પોતાનું પોતાનો પોતાની પોતાના પોતાનાં પોતાથી પોતામાં પોતાનામાં",
    "શું": "શો શી શા શાં શાનું શાની શાનો શાના શાથી શામાં",
    "કશું": "કશો કશી કશા કશાનું કશાની કશાનો કશાના કશામાં",
}
GUJARATI_FORMS = {form: word for word, forms in PRONOUNS.items() for form in [word] + forms.split()}
GUJARATI_FORMS.update({
    # કેટલુંક "some" changes inside (કેટલાક, કેટલીક, કેટલાંક).
    "કેટલાક": "કેટલુંક", "કેટલીક": "કેટલુંક", "કેટલાંક": "કેટલુંક", "કેટલાકે": "કેટલુંક", "કેટલાકને": "કેટલુંક",
    # લોકો "people" is લોક's plural.
    # બધા "all (people)" is બધું's plural, which the pack has as a phrase of its own.
    "બધા": "બધું", "બધાને": "બધું", "બધાએ": "બધું", "બધાની": "બધું", "બધાના": "બધું", "બધાનો": "બધું", "બધાનું": "બધું",
    "લોકો": "લોક", "લોકોને": "લોક", "લોકોનો": "લોક", "લોકોની": "લોક", "લોકોનું": "લોક", "લોકોના": "લોક", "લોકોએ": "લોક",
    "લોકોમાં": "લોક", "લોકોથી": "લોક",
    # કહેવું's past as speech has it (કીધું for કહ્યું).
    "કીધું": "કહેવું", "કીધો": "કહેવું", "કીધી": "કહેવું", "કીધા": "કહેવું", "કીધેલું": "કહેવું",
})
# Spellings the pack has the other way, or lacks: each is declined as the word it is a spelling of, and its forms counted
# for it.
SPELLINGS = {
    "બન્ને": "બંને", "દરમ્યાન": "દરમિયાન", "હજી": "હજુ", "કાંઈ": "કંઈ", "નહિ": "નહીં", "નહી": "નહીં", "છતા": "છતાં",
    "ઉભું": "ઊભું", "ઉંચું": "ઊંચું", "દુર": "દૂર", "જુનું": "જૂનું", "રાજય": "રાજ્ય", "સામાજીક": "સામાજિક", "મંજુરી": "મંજૂરી",
    "નુકશાન": "નુકસાન", "વિરૂદ્ધ": "વિરુદ્ધ", "વિરુધ્ધ": "વિરુદ્ધ", "ગુરૂ": "ગુરુ", "રજુઆત": "રજૂઆત", "રજુ": "રજૂ", "શરુ": "શરૂ",
    "ખુબ": "ખૂબ", "દ્રારા": "દ્વારા", "જયારે": "જ્યારે", "મહત્વ": "મહત્ત્વ", "બેન્ક": "બેંક", "ઈચ્છા": "ઇચ્છા",
    "નાંખવું": "નાખવું", "મુકવું": "મૂકવું", "રેલ્વે": "રેલવે", "વસતી": "વસ્તી", "હંમેશા": "હંમેશાં", "મહત્વપૂર્ણ": "મહત્ત્વપૂર્ણ",
    "મંજુર": "મંજૂર", "ઈજા": "ઇજા", "દ્રશ્ય": "દૃશ્ય", "ઉતરવું": "ઊતરવું",
}
# Everyday words the pack lacks, by the kind the rules decline them as: Leipzig's commonest words it has no entry for, names,
# English words and abbreviations aside.
GUJARATI_WORDS = {word: kind for kind, words in {
    "pron": "તેઓ કંઈ કંઈક એકબીજા",
    "particle": "ન",
    "det": "એવું તેવું જેટલું આટલું સૌ કેટલાય એકાદ",
    "postp": "વડે બદલ સાથે દ્વારા અંગે દરમિયાન ઉપરાંત મુજબ હેઠળ અનુસાર સહિત પ્રમાણે બદલે તરફથી વિના ઉપર ખાતે પૈકી મારફતે થકી દીઠ "
             "નિમિત્તે અંતર્ગત પ્રતિ",
    "conj": "છતાં તેમજ જેથી જેમ કેમકે કારણકે",
    "adv": "આથી એથી સૌથી ફરી ત્યારબાદ ત્યાર અત્યાર ફક્ત સાથોસાથ છેક ક્યાંય ક્યારેક ક્યારેય હંમેશાં ઘણીવાર એકવાર વાસ્તવમાં "
           "મોટાભાગે પુનઃ અત્રે અનુક્રમે ભાગરૂપે કારણોસર ઘેર પરત સાવ વાગ્યે રાત્રે આવતીકાલે ગઈકાલે અતિ અલબત્ત ઠેર માંડ "
           "સરળતાથી",
    "noun": "ઉપયોગ ટકા વિરોધ આયોજન કાર્યવાહી ચર્ચા વિકાસ અભ્યાસ જરૂર સ્થિતિ સારવાર કામગીરી કેન્દ્ર રોડ શાળા રમત ભરતી ઝડપ "
            "વધારો ઘટાડો દર જાહેરાત ખર્ચ સંખ્યા સેવા આધાર ઘટના વ્યવસ્થા જાણ લાભ ઉત્પાદન બેઠક યોજના રચના ભૂમિકા મેચ આવક "
            "પ્રયાસ નેતા સફળતા અધિકારી રાહત તક સ્થળ આદેશ વિજય તંત્ર ભગવાન સત્તા મંજૂરી વેચાણ સમસ્યા કાર માગણી નિર્માણ "
            "સામનો સજા અંત પસંદગી પ્રદેશ કોર્ટ મુખ્યમંત્રી માનવ ટન પ્રયત્ન વડો ભોગ કાર્યક્રમ પક્ષ વિભાગ યુનિવર્સિટી નાણું "
            "માંગ રજૂઆત રોકાણ મંત્રી ફેરફાર પાત્ર દેખાવ વિવાદ સંસ્થા ફોર્મ પ્રતિબંધ ક્ષમતા સંશોધન કાયદો દર્શન કૃષિ પાર રાહ "
            "સ્વરૂપ પ્રજા આરોપી ડિગ્રી મધ્ય કાર્ડ સંપર્ક રેકોર્ડ અમલ સરેરાશ સપાટી જોખમ બનાવ કપ લાગણી આક્ષેપ સુવિધા ગ્રામ "
            "પ્રારંભ વાહન મીટર શાસન અભિનય મોબાઈલ એવોર્ડ નાશ સોસાયટી સલામતી પદ્ધતિ સંભાવના ખાતરી ઉજવણી મુદ્દો પ્રોજેક્ટ "
            "રક્ષણ અબજ બજેટ નીતિ સૂચના ગેસ કામકાજ કર્મચારી માન્યતા અધ્યક્ષ ઉદ્યોગ શેર હેતુ અવસાન પ્રદર્શન સમર્થન દ્રષ્ટિ "
            "નિવેદન વલણ ટીકા પાલન કેપ્ટન સંચાલન નેટવર્ક જનતા સુનાવણી શંકા અપીલ ઓફિસ સિસ્ટમ નોંધ નિયમ માસ તેજી ઓપરેશન "
            "આતંકવાદી વિનંતી મથક આંદોલન કોર્પોરેશન નાગરિક જથ્થો કિસ્સો શ્રેણી આરોપ રિપોર્ટ કૌભાંડ સેન્ટર ભાર વેપારી ઉકેલ "
            "એરપોર્ટ ટોચ ઈંચ ફૂટ ભય આદર્શ ટેક્સ સાથ વિકલ્પ કારકિર્દી સંગ્રહ કેન્સર કવિતા પાર્ક વર્ણન ટ્રાફિક ટેકનોલોજી "
            "પ્રચાર કિલો કથા સ્પષ્ટતા કિલોમીટર સંબંધી લોન ફેશન કમિશનર જરૂરિયાત દરખાસ્ત સંરક્ષણ સ્પર્ધા સ્ટાફ સૂત્ર સંકેત "
            "સત્ય સચિવ ચેતવણી અપેક્ષા ગ્રુપ પ્રયોગ જોડાણ જામીન સહકાર પોસ્ટ પુરસ્કાર પર્યાવરણ કન્યા અંતર ભૂલ નફો પદ જીત "
            "ધારાસભ્ય જૂથ માર્કેટ વિચારણા ઇજા હાલત પાલિકા વિતરણ આકર્ષણ ભલામણ પરાજય માલ ધમકી માહોલ વર્તન પ્રવૃત્તિ "
            "કોમ્પ્યુટર માલિક દિગ્દર્શક સર્વે સુધારો આશ્ચર્ય નોટિસ સંતાન કાળ દૃશ્ય ક્રમ દાન છૂટ અકસ્માત લાઇન કમાણી ધારણા "
            "કોચ લક્ષણ અભાવ વૃદ્ધિ નિકાલ પ્રેરણા દિવાળી તત્ત્વ પ્રદાન યુવક સંઘ પ્રોફેસર સાંસદ પ્રશંસા ચેપ માર ગાળો પત્રકાર "
            "ડેટા મીડિયા પ્રતિનિધિ રોષ એજન્સી નિર્માતા ઊર્જા આહાર કાળજી સામગ્રી આગમન વોર્ડ સંપત્તિ ગોલ વસ્ત્ર મેડલ અભિપ્રાય "
            "વચન યોગદાન જોગવાઈ સમયગાળો આમંત્રણ મુક્તિ માત્રા ભંડોળ સૂચન જજ શાસક સ્કોર આક્રમણ ખુલાસો કદ ગૌરવ કબજો સૌંદર્ય "
            "આઝાદી હિંમત વિલંબ પાયો દાગીનો ભીડ રાજકારણ મેનેજર આચાર્ય લક્ષ્ય પંચાયત ટ્રક પરિવહન ઓર્ડર કાર્યકર વિસ્ફોટ વસવાટ "
            "મતલબ પડદો આત્મહત્યા મંત્રાલય પ્રસારણ ઘાટ અભિયાન સભા અભિગમ ક્રિયા સત્ર લૂંટ મૂલ્ય કટોકટી ચેનલ રાજકારણી મંડળ "
            "ગુણવત્તા વિદાય સરખામણી મોટાભાગ તત્વ બોર્ડ સંદર્ભ ધારણ અનામત ભંગ પ્રભાવ સર્જન બિલ હવામાન દલીલ બચાવ "
            "સન્માન કલ્યાણ પ્રોત્સાહન સૈન્ય બોમ્બ વિધાનસભા રૂમ સરળતા રાત્રિ તપાસ સમજ શોધ સહાય ટેકો નાયક "
            "અભિનેત્રી",
    "adj": "મુખ્ય અનેક ખાસ કુલ સમગ્ર ચાલુ આગામી પ્રાપ્ત ગંભીર આર્થિક રાજકીય સરકારી સ્થાનિક હાજર વ્યક્ત સ્પષ્ટ રાષ્ટ્રીય ચોક્કસ ગત "
           "સમાન આધારિત સંપૂર્ણ પૂર્ણ ઉચ્ચ ઉલ્લેખનીય વિશેષ પ્રાથમિક વિદેશી વિશાળ સામાજિક શ્રેષ્ઠ માનસિક જવાબદાર મજબૂત શક્ય "
           "ભૂતપૂર્વ સાબિત નોંધપાત્ર મુક્ત સંયુક્ત ખાલી વૈશ્વિક સક્રિય નિષ્ફળ લાગુ કુદરતી અંગત કેન્દ્રીય શારીરિક સંબંધિત "
           "વિરોધી રદ નિયમિત ગેરકાયદે સત્તાવાર મહાન પરંપરાગત આંતરિક જારી ઉત્પન્ન પ્રગટ ઉપયોગી કાર્યરત ઉપસ્થિત વ્યસ્ત આખરી "
           "લશ્કરી અસરકારક મર્યાદિત શૈક્ષણિક નાણાકીય સ્થાપિત એકમાત્ર મહત્ત્વપૂર્ણ ઉત્તમ સ્થિર શુભ શહેરી વિશિષ્ટ તબીબી "
           "સાંસ્કૃતિક નિશ્ચિત ઉગ્ર તાત્કાલિક વાસ્તવિક ભવ્ય વહીવટી કાયમી વરિષ્ઠ આકર્ષક સ્થાયી ઝેરી મહત્તમ મંજૂર પ્રભાવિત કાનૂની "
           "જંગી સક્ષમ ગ્રામ્ય અનુભવી સલામત પ્રચલિત સ્વાભાવિક મૂળભૂત નિવૃત્ત પ્રારંભિક નારાજ સઘન જીવંત ગુપ્ત જોખમી પશ્ચિમી "
           "નિવાસી હળવું બાહ્ય વિપરીત માધ્યમિક જાતીય સહકારી આક્રમક માન્ય દૈનિક ફરજિયાત સંભવિત પરેશાન શુદ્ધ કૃત્રિમ ભાવિ સર્વ "
           "જાગૃત સંવેદનશીલ સ્વસ્થ રસપ્રદ અધિક કેન્દ્રિત ભૌતિક શક્તિશાળી શંકાસ્પદ ઘાયલ ગાઢ નકારાત્મક જપ્ત ખાદ્ય તોફાની દેશી "
           "યથાવત આકસ્મિક વિસ્તૃત કિંમતી તેજ યુવાન યુવા ઉપરોક્ત તરફી લગતું પાસ જમા વીજ અમેરિકન મહત્ત્વનું અંતિમ "
           "ઝડપી મેડિકલ વ્યાપક પુરવાર સાજું હિન્દુ સંખ્યાબંધ હાંસલ રવાના નિર્દોષ વરસાદી એકત્ર",
    "verb": "ધરાવવું મેળવવું પાડવું મૂકવું કરાવવું ગુમાવવું ભજવવું અટકાવવું વધારવું નોંધવું ઉઠાવવું દર્શાવવું ઉમેરવું તોડવું ઊતરવું "
            "લગાવવું યોજવું ફટકારવું રોકવું ચલાવવું સૂચવવું ગણાવવું ફગાવવું ચૂકવું ટકવું ફાટવું ભાગવું નાસવું ધસવું મચવું "
            "અનુભવવું નોંધાવવું સંકળાવું માગવું",
}.items() for word in words.split()}
# Links of the pack's tables that are wrong: its template conjugates the irregular verbs as regular ones (જ "indeed" and જય
# "victory" as જવું's, સ as હોવું's).
WRONG_LINKS = {("જ", "જવું"), ("જય", "જવું"), ("જયું", "જવું"), ("જઓ", "જવું"), ("જઉં", "જવું"), ("જત", "જવું"), ("સ", "હોવું"),
               ("ખાયું", "ખાવું"), ("ખાવાય", "ખાવું"), ("લેઉં", "લેવું"), ("દેઉં", "દેવું"),
               ("ભરત", "ભરવું"), ("રવિ", "રવિવાર"), ("નાયક", "નાયિકા"), ("અભિનેત્રી", "અભિનેતા")}
# A word of the pack that another word's form is spelled as keeps its count (ફરી "again", not ફરવું's "having turned"; રમત
# "game", ગાય "cow", બદલે "instead"), but for these, which texts use mostly as the other word's form: પડી "fell" (not
# "packet"), છો "you are", પૂરી "complete" (not the bread), નાની "small".
FORM_FIRST = {"પડી", "છો", "છોડી", "મરી", "ખસી", "છૂટી", "જોતી", "આપો", "પૂરી", "નાની", "નાનો", "કાળી"}
# Corpus spellings that are no words: letters, English words in Gujarati letters.
NOT_WORDS = {"ઓફ", "એન્ડ", "ધ", "ઃ", "ઇન", "ટુ", "ફોર", "ઓન", "બી", "સી", "ડી", "તા", "ડૉ", "શ્રી", "મિ",
             # The abbreviation of rupees (રૂ. 500), not રૂ "cotton"; surnames and places the pack has as nouns.
             "રૂ", "પટેલ", "ગાંધી", "મોદી", "શાહ", "ખાન", "લંડન", "કાશ્મીર", "કચ્છ"}


# A passive shortens the stem's first long vowel (માન: મનાય, જાણ: જણાય, મૂક: મુકાય, આપ: અપાય, બાંધ: બંધાય).
SHORTER = {"ા": "", "ી": "િ", "ૂ": "ુ", "આ": "અ", "ઈ": "ઇ", "ઊ": "ઉ"}


def shortened(stem):
    """[stem] with its first long vowel short, as a passive has it."""
    for i, c in enumerate(stem[:-1]):
        if c in SHORTER and (i == 0 or c not in "આઈઊ"):
            return stem[:i] + SHORTER[c] + stem[i + 1:]
    return stem


def verb_forms(word, table):
    """A verb's (-વું) forms: its table's, IRREGULAR's or the rules', and its infinitive's."""
    if not word.endswith("વું") or len(word) < 4:
        return set(table)
    base = word[:-2]
    forms = {base + t for t in INFINITIVE_TAILS}
    if word in IRREGULAR:
        return forms | set(IRREGULAR[word].split())
    stem = word[:-3]
    if stem.endswith("હે"):
        # રહેવું, કહેવું: the consonant stem's endings (રહું, રહ્યું, રહીશ, રહીને) and the -e stem's (રહેશે, રહેતો, રહેલું).
        short = stem[:-1]
        forms |= {short + t for t in CONSONANT_STEM_TAILS if not t.startswith(("શ", "ત", "ે", "જ", "ન"))} - {short}
        forms |= {stem, stem + "શે", stem + "શો", stem + "જે", stem + "જો", stem + "નાર", stem + "નારા"}
        forms |= {stem + t for t in ("તો", "તી", "તું", "તા", "તાં", "લો", "લી", "લું", "લા", "લાં", "લ")}
        forms |= {short + t for t in PASSIVE_TAILS}
    elif consonant_final(stem):
        forms |= {stem + t for t in CONSONANT_STEM_TAILS}
        forms |= {stem + t for t in PASSIVE_TAILS} | {shortened(stem) + t for t in PASSIVE_TAILS}
    else:
        forms |= {stem + t for t in VOWEL_STEM_TAILS}
        forms.add(stem + ("ય" if stem.endswith("ા") else "એ"))
    return forms | set(table)


def lexicon(dictionaries=DICTIONARIES):
    """The pack's words by kind, its forms tables (form -> words), and the words that are only names."""
    db = sqlite3.connect(os.path.join(dictionaries, "gu-en.sqlite"))
    kinds = defaultdict(set)
    names = set()
    for word, pos, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if " " in word or "-" in word or not GUJARATI_WORD.fullmatch(word):
            continue
        # A language's name is an everyday word (ગુજરાતી); other names are left out.
        if pos == "name" and any("language" in g for s in json.loads(senses) for g in s.get("glosses", [])):
            pos = "noun"
        # An infinitive glossed "to ..." is a verb, whatever the entry calls it (ફોડવું).
        if word.endswith("વું") and pos in NOMINAL_KINDS and all(
                g.startswith("to ") for s in json.loads(senses) for g in s.get("glosses", [])[:1]):
            pos = "verb"
        if pos == "name":
            names.add(word)
        elif pos in WORD_KINDS and word not in NOT_WORDS:
            kinds[word].add(pos)
    for word, kind in GUJARATI_WORDS.items():
        kinds[word].add(kind)
    folded = {variant: word for variant, word in SPELLINGS.items() if variant in kinds and word in kinds and variant != word}
    for variant in folded:
        del kinds[variant]
    table = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        lemma = folded.get(lemma, lemma)
        if (" " in lemma or "-" in lemma or lemma not in kinds or form == lemma or (form, lemma) in WRONG_LINKS
                or lemma in PRONOUNS or form in GUJARATI_FORMS or not GUJARATI_WORD.fullmatch(form)):
            continue
        table[form].add(lemma)
    return kinds, table, names - set(kinds)


def word_forms(word, ks, table_of):
    """[word]'s forms by its kinds [ks]: a verb's, an adjective's, a noun's (numbers' and determiners' as nouns')."""
    forms = set()
    if word in PRONOUNS:
        return set(PRONOUNS[word].split())
    if "verb" in ks:
        forms |= verb_forms(word, table_of.get(word, ()))
    if "adj" in ks or "det" in ks or "pron" in ks and word.endswith("ું"):
        forms |= adjective_forms(word)
    elif ks & NOMINAL_KINDS:
        forms |= nominal_forms(word)
    # A postposition or adverb takes the genitive, થી and માં after it too (માટેની, પરથી, પાસેથી, ત્યાંથી, સુધીમાં).
    if ks & {"postp", "adv", "prep"}:
        forms |= {word + t for t in ADVERB_TAILS}
    return forms | table_of.get(word, set())


# Gujarat Samachar's misspellings (see the module's doc), as the spellings they may stand for: what is always wrong, and
# what is wrong where the other sources write the repaired spelling more often.
ALWAYS = [("ાા", "ા"), ("ુ્ર", "્રુ"), ("ૂ્ર", "્રૂ")]
SAMACHAR_REPAIRS = [(re.compile("રૃ"), ("રૂ", "રુ")), (re.compile(f"ઘ(?=[ુૂ{VIRAMA}])"), ("ધ",)),
                    (re.compile(f"(?<=[ક-હ])ય(?=[ાુેો])"), (VIRAMA + "ય",)), (re.compile("(?<=[કશ])િત"), (VIRAMA + "તિ",))]


TWO_SIGNS = re.compile("[ા-ૌ](?=[ા-ૌ])")
# And િ written before a conjunct's virama (ટિ્વટ for ટ્વિટ), as the news pages often have it too, and two vowel signs
# outside Gujarat Samachar's pages (સાૃથે).
SIGN_BEFORE_VIRAMA = re.compile(f"િ{VIRAMA}([ક-હ])")
TWO_SIGNS_OUTSIDE = re.compile("([ા-ૌ])[ા-ૌ]+")
# And ં written before the vowel sign it follows (નર્સંિગ for નર્સિંગ).
NASAL_BEFORE_SIGN = re.compile("ં([ા-ૌ])")


def repaired(word, clean):
    """[word] of a Gujarat Samachar page as its spelling: the repair the other sources' counts [clean] have most, if more."""
    for wrong, right in ALWAYS:
        word = word.replace(wrong, right)
    best, best_count = word, clean.get(word, 0)
    candidates = {word}
    for pattern, rights in SAMACHAR_REPAIRS:
        candidates |= {pattern.sub(right, c) for c in candidates for right in rights if pattern.search(c)}
    # Two vowel signs in a row (સાૃથે, તોે) are one too many: either may be the stray one.
    for c in list(candidates):
        for m in TWO_SIGNS.finditer(c):
            candidates |= {c[:m.start()] + c[m.start() + 1:], c[:m.start() + 1] + c[m.start() + 2:]}
    for c in sorted(candidates):
        if clean.get(c, 0) > best_count:
            best, best_count = c, clean[c]
    return best


def _leipzig_sentences(path):
    """A Leipzig corpus's sentences, each with the site it is from (its sources' host, when the corpus has them)."""
    with tarfile.open(path) as tar:
        members = {m.name.rsplit("-", 1)[-1]: m for m in tar.getmembers() if m.isfile()}
        hosts = {}
        if "sources.txt" in members and "inv_so.txt" in members:
            source_host = {}
            for line in io.TextIOWrapper(tar.extractfile(members["sources.txt"]), encoding="utf-8"):
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2:
                    source_host[parts[0]] = re.sub(r"^https?://(www\.)?", "", parts[1]).split("/")[0]
            for line in io.TextIOWrapper(tar.extractfile(members["inv_so.txt"]), encoding="utf-8"):
                parts = line.split()
                if len(parts) == 2:
                    hosts[parts[1]] = source_host.get(parts[0], "")
        for line in io.TextIOWrapper(tar.extractfile(members["sentences.txt"]), encoding="utf-8"):
            number, _, sentence = line.rstrip("\n").partition("\t")
            yield sentence, hosts.get(number, "")


def tokens(text):
    """Gujarati words as the reader cuts them: in NFC, without joiners, runs of the block's letters and signs."""
    return GUJARATI_WORD.findall(unicodedata.normalize("NFC", text).translate(JOINERS))


def broken(word, outside):
    """[word] with the pages' broken signs put right (SIGN_BEFORE_VIRAMA, NASAL_BEFORE_SIGN; [outside] Gujarat Samachar's,
    of two vowel signs in a row the first)."""
    if "િ" + VIRAMA in word:
        word = SIGN_BEFORE_VIRAMA.sub(VIRAMA + r"\1િ", word)
    if "ં" in word:
        word = NASAL_BEFORE_SIGN.sub(r"\1ં", word)
    return TWO_SIGNS_OUTSIDE.sub(r"\1", word) if outside and TWO_SIGNS.search(word) else word


def _sentences(download, used=None):
    """Each sentence's words, with the kind of text it is of (WEIGHTS); the corpora read are added to [used]."""
    for kind, corpora in (("news", LEIPZIG_NEWS), ("wikipedia", LEIPZIG_WIKIPEDIA)):
        for corpus in corpora:
            path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            if path is None:
                continue
            if used is not None:
                used.append(corpus)
            seen = set()
            for sentence, host in _leipzig_sentences(path):
                # Wikipedia's village and town pages repeat their sentences with other numbers.
                if kind == "wikipedia":
                    key = re.sub(r"[\d૦-૯]+", "0", sentence)
                    if key in seen:
                        continue
                    seen.add(key)
                kind_of = "samachar" if host.endswith("gujaratsamachar.com") else kind
                yield kind_of, [broken(w, kind_of != "samachar") for w in tokens(sentence)]


def corpus_counts(download):
    """Each kind of text's word counts (Gujarat Samachar's repaired), the corpora counted, and the repairs made."""
    counts = {kind: defaultdict(int) for kind in WEIGHTS}
    used = []
    for kind, words in _sentences(download, used):
        into = counts[kind]
        for word in words:
            into[word] += 1
    clean = defaultdict(int)
    for kind in ("news", "wikipedia"):
        for word, n in counts[kind].items():
            clean[word] += n
    samachar = defaultdict(int)
    spelling = {}
    for word, n in counts["samachar"].items():
        right = repaired(word, clean)
        samachar[right] += n
        if right != word:
            spelling[word] = right
    counts["samachar"] = samachar
    return counts, used, spelling


# Past the courses written (list fix 1) the pack's and the corpus's noise is left out by rule: the pack's words it glosses as
# another's form or spelling (VARIANT_OF: ઈંડા, ચકલું) or as letters, pieces, dialect, names, places and castes; the loans
# Gujarati has a commoner word for (ફેમીલી, not પરિવાર); two spellings of one word (ઊપર of ઉપર, પરદો of પડદો); and the names,
# places, Hindi, English letters, pieces and phrases written solid the sentences show (corpus_context).
VARIANT_OF = re.compile(r"^(?:an? )?(?:[઀-૿]+ \([^)]*\) form|neuter equivalent|truncated form|Parsi form|nuqta form|"
                        r"dated spelling|variant(?: spelling)?|misspelling|alternative (?:form|spelling)|"
                        r"(?:(?:masculine|feminine|neuter) )?(?:(?:singular|plural) )?"
                        r"(?:vocative/oblique|oblique/vocative|oblique)|"
                        r"instrumental/locative singular) of ([઀-૿]+)")
PLACE = re.compile(r"^[A-Z][^(]*\((?:an? |the )?(?:[\w-]+ )*?(?:city|town|village|district|state|province|region|capital|"
                   r"taluka|river|suburb|neighbou?rhood|princely state|union territory|island|port|area)\b")
PERSON = re.compile(r"\b(?:given name|surname|patronymic)\b")
COMMUNITY = re.compile(r"^(?:[A-Z][\w-]*|a member of)\b.*\b(?:caste|tribe|community|clan|sect)\b")
LETTER = re.compile(r"\b(?:consonant|vowel|matra|ligature|alphasyllabic|diacritic)\b")
PIECE = re.compile(r"\b(?:in compounds|suffix|prefix|combining form)\b", re.I)
DIALECT_TAGS = {"dialectal", "archaic", "obsolete", "Lisan-ud-Dawat", "rare", "uncommon"}
# A loan is left out when a word of the pack glossed alike, not a loan itself, is at least LOAN_SYNONYM times as common.
LOAN_SYNONYM = 3.0
# Letters Gujarati writes no English with: the aspirates English has not, the dental ત, દ, ધ (English t and d are ટ, ડ), and
# the Sanskrit ણ, ષ, ૃ, ક્ષ, જ્ઞ, ળ and visarga.
NATIVE_LETTERS = re.compile("[ઘઢણષૃઃળભખછઠતદ]|ક્ષ|જ્ઞ")
# A loan of three sounds has a letter of English loans (ટ, ડ, ફ, ઝ, ઑ, ૉ, ઍ, ૅ): માન, પાન, કાપ are no "man", "pan", "cup".
ENGLISH_LETTERS = re.compile("[ટડફઝઑૉઍૅ]")
# Loans that are the everyday word, though the pack has a word glossed alike.
LOANS_KEPT = set()
# Names of the pack that are words first.
NAMES_KEPT = set()
# How Gujarati letters sound, as frequency_marathi.ipa_sounds has English: t, d as ટ, ડ; θ as થ, ð as દ or ધ (મધર, ફાધર).
GUJARATI_SOUNDS = {ch: sound for letters, sound in [
    ("ક", "k"), ("ખ", "kh"), ("ગ", "g"), ("ઘ", "gh"), ("ચ", "c"), ("છ", "ch"), ("જ", "j"), ("ઝ", "z"), ("ટ", "T"), ("ઠ", "Th"),
    ("ડ", "D"), ("ઢ", "Dh"), ("ત", "t"), ("થ", "θ"), ("દધ", "ð"), ("નણઞઙ", "n"), ("પ", "p"), ("ફ", "f"), ("બ", "b"),
    ("ભ", "bh"), ("મ", "m"), ("ય", "y"), ("ર", "r"), ("લળ", "l"), ("વ", "v"), ("શષસ", "s"), ("હ", "h")] for ch in letters}
GUJARATI_SIGN_SOUNDS = {"ા": "a", "િ": "i", "ી": "i", "ુ": "u", "ૂ": "u", "ે": "e", "ૈ": "ay", "ો": "o", "ૌ": "au", "ૅ": "a",
                        "ૉ": "o", "ૃ": "ru"}
GUJARATI_VOWEL_SOUNDS = {"અ": "a", "આ": "a", "ઇ": "i", "ઈ": "i", "ઉ": "u", "ઊ": "u", "એ": "e", "ઐ": "ay", "ઓ": "o", "ઔ": "au",
                         "ઑ": "o", "ઍ": "a", "ં": "N", "ઁ": "N"}
# An English plural or gerund as Gujarati writes it on the word (પ્લેયર્સ, ટ્રેનિંગ).
ENGLISH_ENDINGS = {"્સ": ("s", "z"), "્ઝ": ("z",), "િંગ": ("ing",), "ીંગ": ("ing",)}


def gujarati_sounds(word):
    """How [word] sounds, as ipa_sounds has English (વ્હ as w, જ્હ as j; each inherent a between consonants also left out:
    ફિલ્મ, ડિઝાઇનર; ઇ and ઈ after a vowel as y: ઓઇલ; see english_spellings)."""
    from frequency_marathi import squashed
    word = word.replace(NUKTA, "").replace("વ્હ", "વ").replace("જ્હ", "જ")
    spots = [i for i in range(1, len(word) - 1) if word[i] in GUJARATI_SOUNDS and word[i + 1] in GUJARATI_SOUNDS]
    out = set()
    for drop in itertools.product((False, True), repeat=min(len(spots), 4)):
        letters = list(word)
        for i, d in zip(spots, drop):
            if d:
                letters[i] += VIRAMA
        spelled, sounds, i = "".join(letters), "", 0
        while i < len(spelled):
            ch, after = spelled[i], spelled[i + 1] if i + 1 < len(spelled) else ""
            if ch in GUJARATI_SOUNDS:
                sounds += GUJARATI_SOUNDS[ch]
                if after == VIRAMA:
                    i += 1
                elif after and after in GUJARATI_SIGN_SOUNDS:
                    sounds += GUJARATI_SIGN_SOUNDS[after]
                    i += 1
                elif after:
                    sounds += "a"
            elif ch in GUJARATI_VOWEL_SOUNDS:
                sounds += "y" if ch in "ઇઈ" and sounds[-1:] in ("a", "e", "o", "u") else GUJARATI_VOWEL_SOUNDS[ch]
            i += 1
        out.add(squashed(re.sub("N(?=[pbm])", "m", sounds).replace("N", "n")))
    return {v for sounds in out for v in english_spellings(sounds)}


# The English sounds Gujarati writes alike: the a of cat as ે (ફેમિલી, મેરેજ), z as સ (પ્રેસિડેન્ટ), and the y of "tune"
# not at all (સ્ટુડન્ટ).
SPELLED_FOR = [("e", ("e", "a")), ("s", ("s", "z")), ("Tu", ("Tu", "Tyu")), ("Du", ("Du", "Dyu")), ("nu", ("nu", "nyu"))]


def english_spellings(sounds):
    """[sounds] (gujarati_sounds) as English may have them (SPELLED_FOR), at the first three places each may differ."""
    parts = [sounds]
    for written, said in SPELLED_FOR:
        out = []
        for part in parts:
            pieces = part.split(written)
            if len(pieces) > 4:
                out.append(part)
                continue
            for choice in itertools.product(said, repeat=len(pieces) - 1):
                out.append(pieces[0] + "".join(c + p for c, p in zip(choice, pieces[1:])))
        parts = out
    return set(parts)


def english_sounds(dictionaries):
    """The words of the English list and their forms (best, of good) by their sounds, as the English dictionary pronounces
    them (frequency_marathi.ipa_sounds)."""
    from frequency_marathi import EN_LIST, ipa_sounds
    common = set()
    with open(EN_LIST, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                common.update(w for w in line.split() if re.fullmatch("[a-z]+", w))
    out = defaultdict(set)
    db = sqlite3.connect(os.path.join(dictionaries, "en-en.sqlite"))
    for word, ipa in db.execute("SELECT word_lc, ipa FROM entries WHERE ipa != '' ORDER BY id"):
        if word in common:
            for sound in ipa_sounds(ipa):
                out[sound].add(word)
    return out


def english_words(word, by_sound):
    """The words of the English list [word] sounds as ([by_sound]: frequency_marathi.english_sounds), or their plural or
    gerund."""
    out = set()
    tails = next((t for end, t in ENGLISH_ENDINGS.items() if word.endswith(end)), ())
    for sounds in gujarati_sounds(word):
        out |= by_sound.get(sounds, set())
        for tail in tails:
            if sounds.endswith(tail) and len(sounds) - len(tail) >= 3:
                out |= by_sound.get(sounds[:-len(tail)], set())
    return out


def gloss_phrases(gloss):
    """A gloss's meanings, one per comma, semicolon or slash, without notes in brackets or a leading article or "to"."""
    out = []
    for phrase in re.split(r"[;,/]", re.sub(r"\([^)]*\)", "", gloss)):
        phrase = re.sub(r"^(?:a|an|the|to)\s+", "", phrase.strip().lower())
        if phrase:
            out.append(phrase)
    return out


# Spellings of one word: a long vowel for a short one, a doubled consonant for one, ર for ડ (પરદો, પડદો), a nasal or none,
# a vowel between two consonants or none (તસ્વીર, તસવીર), ક્ષ for ક્સ (ટેક્ષ, ટેક્સ), ઈ after a vowel for ય (વાઈરસ, વાયરસ).
ALIKE = str.maketrans({"ઊ": "ઉ", "ઈ": "ઇ", "ી": "િ", "ૂ": "ુ", "ડ": "ર"})
DOUBLED = re.compile(f"([ક-હ]){VIRAMA}(?=\\1)")
SPELLED_ALIKE = str.maketrans({"ઊ": "ઉ", "ઈ": "ઇ", "ી": "િ", "ૂ": "ુ"})
AFTER_VOWEL_I = re.compile("(?<=[ાેોૈૌઆએઓ])[ઈઇ]")
# And the open o and e of English loans (ડૉક્ટર, કૉલેજ, ચૅક), ધ્ધ for દ્ધ (પધ્ધતિ, યુધ્ધ), સ્ત્ર for સ્ર (સ્ત્રોત) and ઢ for ડ after ચ
# (ચઢાવવું, ચડાવવું).
SPELLED_AS = [("ૉ", "ો"), ("ઑ", "ઓ"), ("ૅ", "ે"), ("ઍ", "એ"), ("ધ્ધ", "દ્ધ"), ("સ્ત્રો", "સ્રો"), ("ચઢ", "ચડ")]
# The open vowels Gujarati writes English loans with.
OPEN_VOWELS = re.compile("[ૉઑૅઍ]")
# And a nasal consonant before a stop for ં (સિદ્ધાન્ત, સિદ્ધાંત).
NASAL_BEFORE_STOP = re.compile(f"[નમણઙઞ]{VIRAMA}(?=[કખગઘચછજઝટઠડઢતથદધપફબભ])")


def spelling_key(word, nasals=True):
    """
    [word] as alike_key has it but for ર and ડ: a found word's other spellings (પહોચાડવું of પહોંચાડવું); without [nasals],
    a nasal only at the end left out (કરવામા of કરવામાં).
    """
    word = AFTER_VOWEL_I.sub("ય", word.replace("ક્ષ", "ક્સ"))
    for written, alike in SPELLED_AS:
        word = word.replace(written, alike)
    word = NASAL_BEFORE_STOP.sub("ં", word)
    word = DOUBLED.sub("", word.translate(SPELLED_ALIKE)).replace(VIRAMA, "")
    return word.replace("ં", "") if nasals else word.rstrip("ં")


def alike_key(word):
    word = AFTER_VOWEL_I.sub("ય", word.replace("ક્ષ", "ક્સ"))
    return DOUBLED.sub("", word.translate(ALIKE)).replace("ં", "").replace(VIRAMA, "")


def pack_entries(dictionaries=DICTIONARIES):
    """The pack's entries: word -> [(kind, senses)], names too."""
    db = sqlite3.connect(os.path.join(dictionaries, "gu-en.sqlite"))
    out = defaultdict(list)
    for word, pos, senses in db.execute("SELECT word_lc, pos, senses FROM entries ORDER BY id"):
        out[word].append((pos, json.loads(senses)))
    return out


def hand_made(word):
    return word in GUJARATI_WORDS or word in GUJARATI_FORMS or word in IRREGULAR or word in SPELLINGS or word in SPELLINGS.values()


def pack_noise(kinds, entries, raw):
    """
    The pack's words that are no words to teach by their glosses ([entries]: word -> its entries; [raw]: the corpus's counts):
    (variant -> word, the spellings and forms the pack glosses as another word's or spells alike; word -> why it is left out;
    the words a 'name' entry says are names too, for corpus_noise to weigh).
    """
    spelled, noise, named = {}, {}, set()
    phrases = defaultdict(list)
    for word in sorted(kinds):
        rows = entries.get(word, [])
        senses = [s for pos, ss in rows if pos != "name" for s in ss]
        for s in senses:
            for g in s.get("glosses", ()):
                phrases[word] += gloss_phrases(g)
        if hand_made(word) or not senses:
            continue
        first = " ".join(senses[0].get("glosses", []))
        variant = VARIANT_OF.search(first)
        name_glosses = [g for pos, ss in rows if pos == "name" for s in ss for g in s.get("glosses", ())]
        if variant:
            spelled[word] = variant.group(1)
        elif all(DIALECT_TAGS & set(s.get("tags", ())) for s in senses):
            noise[word] = "dialect"
        elif LETTER.search(first):
            noise[word] = "letter"
        elif PIECE.search(first):
            noise[word] = "piece"
        elif PERSON.search(first):
            noise[word] = "name"
        elif PLACE.match(first) or any(PLACE.match(g) for g in name_glosses[:1]):
            noise[word] = "place"
        elif COMMUNITY.match(first):
            noise[word] = "caste"
        elif name_glosses and word not in NAMES_KEPT:
            named.add(word)
    # Two spellings of one word the pack has as two, glossed alike: the rarer is the commoner's.
    by_key = defaultdict(list)
    for word in sorted(kinds):
        if word not in noise and word not in spelled:
            by_key[alike_key(word)].append(word)
    for key, words in by_key.items():
        for word in words:
            others = [o for o in words if o != word and set(phrases[word]) & set(phrases[o])
                      and (raw.get(o, 0), o) > (raw.get(word, 0), word)]
            if others and not hand_made(word):
                spelled[word] = max(others, key=lambda o: (raw.get(o, 0), o))
    # A chain of spellings ends at its last; one that ends at a word left out is left out too.
    out = {}
    for variant, word in spelled.items():
        seen = {variant}
        while word in spelled and word not in seen:
            seen.add(word)
            word = spelled[word]
        word = SPELLINGS.get(word, word)
        if word in noise:
            noise[variant] = noise[word]
        elif word in kinds and word != variant:
            out[variant] = word
    return out, noise, named


# The sentences tell names (corpus_context): a word NAME_SEEN times written or more is a name when it is written with a
# personal honorific on it (ઉષાબેન, રમેશભાઈ) NAME_HONOURED of its times (a word of the pack, which may be a word and a name
# alike, NAME_HONOURED_WORD of them), after a title (શ્રી, ડૉ.) NAME_AFTER_TITLE of them, after a name NAME_AFTER of them and
# before one less than NAME_BETWEEN (a surname: પટેલ after વિજય); one the pack has a name of (પ્રીતિ, મનીષા) at NAME_NAMED of
# its times in all. A word before a word of place (PLACE_AFTER: હજીરા ગામ, ડાંગ જિલ્લામાં) NAME_PLACE of its times is a place.
NAME_SEEN = 8
NAME_HONOURED = 0.15
NAME_HONOURED_WORD = 0.3
NAME_AFTER_TITLE = 0.2
NAME_AFTER = 0.25
NAME_BETWEEN = 0.15
NAME_NAMED = 0.25
NAME_PLACE = 0.12
HONORIFICS = ("ભાઈ", "ભાઇ", "બેન", "બહેન")
HONORIFIC_TAILS = ("", "ને", "ના", "ની", "નો", "નું", "એ")
TITLES = {"શ્રી", "શ્રીમતી", "ડૉ", "ડો", "સ્વ", "કુ", "પ્રો", "મિસ", "મિસ્ટર", "શેઠ", "મહંત", "સંત"}
PLACE_AFTER = {w + t for w in ("જિલ્લા", "તાલુકા", "ગામ", "શહેર") for t in ("", "ના", "ની", "નું", "નો", "માં", "થી", "ે")}
# And the words a place is before, as an office or a building may be too (ગોંડલ ખાતે, બારડોલી પંથક): telling a name (proper).
PLACE_NEAR = PLACE_AFTER | {w + t for w in ("ખાતે", "પંથક", "નગરપાલિકા", "નગર", "વિસ્તાર")
                             for t in ("", "ના", "ની", "નું", "નો", "માં", "થી", "ે")}
# Words of Hindi that Gujarati has not: a sentence with two of them is Hindi (a song, a quote), and a word the sentences have in
# Hindi ones HINDI_SHARE of its times is Hindi.
HINDI_MARKS = {"હૈ", "હૈં", "ઔર", "યહ", "થા", "મૈં", "ભી", "લિએ", "હુઆ", "કિયા", "અપને", "ઉન્હોંને", "ઇસ", "ઉસ", "વહ", "હમ",
               "કુછ", "બહુત", "મેરા", "મેરી", "તુમ", "ક્યા", "કહા", "કરતે", "રહે", "જાતા", "હોતા", "દિયા", "ગઈ", "તેરા", "તેરી",
               "હોગા", "હોગી", "બનેગા", "જાયેગા", "દેગા", "લેગા", "મુઝે", "મુજે", "તુઝે", "હમારા", "હમારી", "ઉનકા", "ઉનકી"}
HINDI_SHARE = 0.4
# A word found in the corpus written as a noun (with a case CASES_SEEN of its times) but after a determiner or another's genitive
# (આ, એક, તેની: PROPER_AFTER) less than PROPER_MODIFIED of its times, and in the plural less than PROPER_PLURAL of them, is a
# name (પદુકોણ, કાર્લ, ગોંડલ) when names or words of place (PLACE_NEAR) are beside it, or it has a title or honorific,
# PROPER_NAMED of its times in all.
PROPER_SEEN = 15
CASES_SEEN = 0.15
PROPER_MODIFIED = 0.05
PROPER_PLURAL = 0.02
PROPER_NAMED = 0.08
PROPER_AFTER = set("""
આ એ તે એક કોઈ કોઇ દરેક આવી આવો આવું આવા તેવી તેવો તેવું તેવા જે કયો કઈ કયું કયા કેટલાક કેટલીક અનેક ઘણા ઘણી ઘણો ઘણું બધા બધી
સારી સારો સારું સારા મોટી મોટો મોટું મોટા નાની નાનો નાનું નાના નવી નવો નવું નવા પોતાની પોતાના પોતાનો પોતાનું
""".split())
GENITIVE_TAILS = ("નો", "ની", "નું", "ના", "નાં")
# A word written solid is two (આતો, મોડીરાત્રે) when the sentences write its two words apart SOLID_APART times as often.
SOLID_APART = 2.5
SOLID_PART = 20
# Each spelling key's words written SOLID_PART times or more, as the last build found them (for solid_apart).
SOLID_SPELLINGS = {}
# A word written apart from the next one, which the sentences also write solid with it (આદાન પ્રદાન, આદાનપ્રદાન; સેમિ
# ફાઇનલ, સુપ્રીમ કોર્ટ), PIECE_JOINED of its times and cased less than PIECE_CASES of them, is a piece of compounds. A
# word of the pack TITLE_SEEN times written or more before a name TITLE_BEFORE of its times is a title (મુખ્યમંત્રી,
# બાબા); a word found in the corpus before a surname NAME_BEFORE of its times, cased CASES_FIRST of them (રાકેશે; an
# adjective is not: અખૂટ), never plural and seldom after a determiner or genitive (PROPER_MODIFIED_FIRST), is a first
# name (રાકેશ before પટેલ, a surname: the pack's, or found in the corpus after a name).
PIECE_JOINED = 0.5
PIECE_CASES = 0.1
TITLE_SEEN = 30
TITLE_BEFORE = 0.3
NAME_BEFORE = 0.2
PROPER_MODIFIED_FIRST = 0.15
CASES_FIRST = 0.05
# The kinds of words that are words of their own after a word of no case (સુપ્રીમ કોર્ટ is none): verbs, pronouns, postpositions.
GRAMMAR_KINDS = {"verb", "postp", "conj", "particle", "pron", "adv", "det", "prep", "num"}
# And the particles written after a word (ભાગ્યે જ, આ તો, એક પણ).
CLITICS = {"જ", "તો", "પણ", "ય", "યે"}
SIGNS = {chr(c) for c in range(0x0ABC, 0x0AD0)} | {"ં", "ઁ", "ઃ"}


def honorific_counts(raw):
    """How often each word is written with an honorific on it (ઉષાબેન, ઉષાબેનને, માણેકલાલ): word -> times."""
    ends = {h + t for h in HONORIFICS for t in HONORIFIC_TAILS}
    lengths = sorted({len(e) for e in ends})
    out = defaultdict(int)
    for form, n in raw.items():
        for length in lengths:
            if len(form) > length + 1 and form[-length:] in ends:
                out[form[:-length]] += n
    return out


def splits(word):
    """[word]'s cuts into two words, each of two letters and signs at least, between letters."""
    return [(word[:i], word[i:]) for i in range(1, len(word)) if word[i] not in SIGNS and i >= 1 and len(word) - i >= 2]


def corpus_context(download, spelling, wanted, names, pairs, titles=frozenset(), grammar=frozenset(), raw=None,
                   twins=frozenset(), surnames=frozenset()):
    """
    For each word [wanted], how often the sentences have it: in all; after a title (TITLES, and the [titles] the sentences
    show), after or before one of [names] (and before one of [surnames]), before a word of place (PLACE_AFTER), in a Hindi
    sentence, before a word of [grammar] or at the end; and how often they have each of [pairs] (first -> seconds) apart,
    each word of [wanted] before a word it is also written solid with (by the counts [raw]: આદાન પ્રદાન, આદાનપ્રદાન), and
    what is before and after [twins].
    """
    keys = ("seen", "after_title", "after_name", "before_name", "before_place", "before_place_near", "hindi", "after_modifier",
            "after_learned", "before_grammar", "before_surname")
    out = {key: defaultdict(int) for key in keys}
    apart, joined = defaultdict(int), defaultdict(int)
    around = defaultdict(lambda: defaultdict(int))
    for kind, words in _sentences(download):
        if kind == "samachar":
            words = [spelling.get(w, w) for w in words]
        hindi = len(HINDI_MARKS.intersection(words)) >= 2
        last = len(words) - 1
        for i, word in enumerate(words):
            if i and words[i - 1] in pairs and word in pairs[words[i - 1]]:
                apart[(words[i - 1], word)] += 1
            if word not in wanted:
                continue
            before, after = words[i - 1] if i else "", words[i + 1] if i < last else ""
            out["seen"][word] += 1
            out["after_title"][word] += before in TITLES
            out["after_learned"][word] += before in titles
            out["after_name"][word] += before in names
            out["before_name"][word] += after in names
            out["before_surname"][word] += after in surnames
            out["before_place"][word] += after in PLACE_AFTER
            out["before_place_near"][word] += after in PLACE_NEAR
            out["hindi"][word] += hindi
            out["after_modifier"][word] += before in PROPER_AFTER or before.endswith(GENITIVE_TAILS)
            out["before_grammar"][word] += not after or after in grammar
            if (raw is not None and after and after != word and after not in CASE_TAILS and after not in grammar
                    and raw.get(word + after, 0) >= 2):
                joined[(word, after)] += 1
            if word in twins:
                around[word]["<" + before] += 1
                around[word][">" + after] += 1
    out["apart"] = apart
    out["joined"] = joined
    out["around"] = around
    return out


def name_bases(word):
    """The forms of [word] a name is written in bare: itself and its oblique (ચંપા of ચંપો, વાડિયા of વાડિયો)."""
    if word.endswith("ો") and len(word) > 2:
        return [word, word[:-1] + "ા"]
    if word.endswith("ું") and len(word) > 2:
        return [word, word[:-2] + "ા"]
    return [word]


def proper(word, raw, context, modified=None, cased=CASES_SEEN):
    """Whether [word] is written as a name: with cases ([cased] of its times: CASES_SEEN), seldom after a determiner or
    genitive ([modified] of its times at most: PROPER_MODIFIED), seldom plural."""
    cases = sum(raw.get(f, 0) for f in name_forms(word) if f != word)
    plural = word + ("ો" if consonant_final(word) else "ઓ")
    plurals = sum(raw.get(f, 0) for f in {plural, plural + "એ"} | {plural + t for t in CASE_TAILS})
    whole = raw.get(word, 0) + cases
    seen = context["seen"].get(word, 0)
    return (whole and cases >= cased * whole and plurals < PROPER_PLURAL * whole and seen
            and context["after_modifier"].get(word, 0) < (modified or PROPER_MODIFIED) * seen)


def corpus_noise(word, context, honoured, raw, induced=False, named=False):
    """
    Why the sentences show [word] (found in the corpus, or the pack has a name of) is no word to teach (a name, a place, Hindi,
    written solid), or None.
    """
    bases = name_bases(word)
    seen = sum(context["seen"].get(b, 0) for b in bases)
    if seen >= NAME_SEEN:
        def share(key):
            return sum(context[key].get(b, 0) for b in bases) / seen
        hon = sum(honoured.get(b, 0) for b in bases) / seen
        if hon >= (NAME_HONOURED if induced else NAME_HONOURED_WORD):
            return "name with an honorific"
        if share("after_title") >= NAME_AFTER_TITLE or induced and share("after_learned") >= NAME_AFTER_TITLE:
            return "name after a title"
        if share("after_name") >= NAME_AFTER and share("before_name") < NAME_BETWEEN:
            return "name after a name"
        if named and hon + share("after_title") + share("after_name") + share("before_name") >= NAME_NAMED:
            return "name"
        if share("before_place") >= NAME_PLACE:
            return "place"
        if share("hindi") >= HINDI_SHARE:
            return "Hindi"
        named_by = hon + share("after_title") + share("after_name") + share("before_name") + share("before_place_near")
        if (induced and not word.endswith("વું") and seen >= PROPER_SEEN and named_by >= PROPER_NAMED
                and proper(word, raw, context)):
            return "name"
        if (induced and not word.endswith("વું") and seen >= PROPER_SEEN and share("before_surname") >= NAME_BEFORE
                and proper(word, raw, context, PROPER_MODIFIED_FIRST, CASES_FIRST)):
            return "first name"
    n = raw.get(word, 0)
    if n and any(solid_apart(cut, context) >= SOLID_APART * n for cut in splits(word)):
        return "written solid"
    return None


def solid_apart(cut, context):
    """How often the sentences write the two words [cut] apart, in any of their spellings (SOLID_SPELLINGS) when of two
    syllables (ખુબજ: ખૂબ જ, ખુબ જ)."""
    first, second = cut
    firsts = SOLID_SPELLINGS.get(spelling_key(first, nasals=False), ()) if syllables(first) >= 2 else ()
    seconds = SOLID_SPELLINGS.get(spelling_key(second, nasals=False), ()) if syllables(second) >= 2 else ()
    return sum(context["apart"].get((a, b), 0) for a in sorted(set(firsts) | {first}) for b in sorted(set(seconds) | {second}))


def piece(word, context, raw):
    """Whether [word] is a piece of compounds the sentences write apart (PIECE_JOINED)."""
    seen = context["seen"].get(word, 0)
    cases = sum(raw.get(f, 0) for f in name_forms(word) if f != word)
    if seen < NAME_SEEN or cases >= PIECE_CASES * (cases + raw.get(word, 0)):
        return False
    joined = context["joined"]
    apart = sum(n for (w, after), n in joined_after(word, joined) if raw.get(word + after, 0) >= max(2, 0.05 * n))
    return apart >= PIECE_JOINED * seen


def joined_after(word, joined):
    """The (word, next word) counts of [joined] (corpus_context) for [word]."""
    index = JOINED_INDEX.get(id(joined))
    if index is None:
        index = defaultdict(list)
        for (w, after), n in sorted(joined.items()):
            index[w].append(((w, after), n))
        JOINED_INDEX.clear()
        JOINED_INDEX[id(joined)] = index
    return index.get(word, ())


JOINED_INDEX = {}


# A word the corpus has and the pack lacks (induce): a verb when INDUCED_FORMS of its telling forms by rule (VERB_TELLING:
# its infinitive's, past's, participles', conjunctive's and future's, which no noun has), one of them its infinitive's, are
# written INDUCED_VERB times in all; a noun (or an adjective, when its -ો and -ી forms are written too) when written bare
# INDUCED_BARE times, of two syllables and INDUCED_LENGTH letters and signs at least (or of two consonants when common and
# declined: દળ, હદ).
# A causative (ફેલાવવું, વગાડવું, બેસાડવું) is a verb of its own.
INDUCED_FORMS = 3
INDUCED_VERB = 8
INDUCED_BARE = 5
INDUCED_LENGTH = 3
# An -ો or -ું word the corpus writes OBLIQUE_HEAD as often as its oblique in -ા at least is the oblique's word; a noun whose
# cases are NOUN_CASES of its bare count is a noun, though a verb may have its bare form (છેડતી of છેડવું).
OBLIQUE_HEAD = 0.1
NOUN_CASES = 0.2
INFINITIVE_TELLING = ("વું", "વા", "વાનું", "વાની", "વાનો", "વાના", "વાનાં", "વામાં", "વાથી", "વાને", "વાય", "વાયું", "વાશે")
CONSONANT_TELLING = INFINITIVE_TELLING + ("ીને", "્યું", "્યો", "્યા", "્યાં", "્યુ", "શે", "ીશ", "ીશું", "ેલું", "ેલા", "ેલી",
                                          "ેલો", "ેલાં", "તાં", "તો", "તી", "તું", "તા", "નાર", "નારા")
VOWEL_TELLING = INFINITIVE_TELLING + ("ઈને", "ઇને", "યું", "યો", "યા", "યાં", "યુ", "શે", "યેલું", "યેલા", "યેલી", "યેલો", "તાં",
                                      "તો", "તી", "તું", "તા", "નાર", "નારા")
NOT_NOUN = tuple(t for t in CONSONANT_TELLING + VOWEL_TELLING if len(t) >= 3 and t not in ("વાય", "તાં"))
# The honorifics a name is written with as one word (ઉષાબેન, માણેકલાલ, ગાંધીજી): a word the corpus shows so is a name.
NAME_ENDINGS = ("ભાઈ", "ભાઇ", "બેન", "બહેન", "કુમાર", "કુમારી", "લાલ", "ચંદ", "સિંહ", "રાય", "દાસ", "જી", "ભાઈએ", "ભાઇએ",
                "બેને", "બહેને")
# The endings of a place's name (ભરતનગર, માધવપુર, જુહાપુરા, મુવાડા): a word found in the corpus so is a place.
PLACE_ENDINGS = ("નગર", "પુર", "પુરા", "વાડા")
# English letters as Gujarati spells them (બીજેપી, એસટી): a word of two or more of them is an abbreviation.
LETTER_NAMES = ("એ બી સી ડી ઈ ઇ એફ જી એચ આઈ આઇ જે કે એલ એમ એન ઓ પી ક્યુ ક્યૂ આર એસ ટી યુ યૂ વી ડબલ્યુ ડબ્લ્યુ એક્સ વાય "
                "ઝેડ").split()


def letter_names(word):
    """Whether [word] is two or more English letters as Gujarati spells them (બીજેપી, એસટી)."""
    ends = {0: 0}
    for i in range(len(word)):
        if i in ends:
            for name in LETTER_NAMES:
                if word.startswith(name, i):
                    ends[i + len(name)] = max(ends.get(i + len(name), 0), ends[i] + 1)
    return ends.get(len(word), 0) >= 2


# Nor is one telling form most of a verb's (VERB_ONE_FORM: વાઘેલા, a surname, is no વાઘવું's).
VERB_ONE_FORM = 0.75


def verb_shown(stem, telling, raw):
    """Whether the telling forms [telling] of [stem] (found in the corpus) show a verb (see INDUCED_FORMS)."""
    mass = sum(raw.get(f, 0) for f in telling)
    return (len(telling) >= INDUCED_FORMS and any(f[len(stem):] in INFINITIVE_TELLING for f in telling)
            and mass >= INDUCED_VERB and max(raw.get(f, 0) for f in telling) <= VERB_ONE_FORM * mass)


def syllables(word):
    """How many syllables [word] has: its letters but those before a virama (સ્ટ has one)."""
    return sum(1 for i, c in enumerate(word) if (c in CONSONANTS or c in VOWEL_LETTERS) and word[i + 1:i + 2] != VIRAMA)


def declined(word, raw):
    """Whether the corpus declines [word] as a noun (દળના, દળમાં): its genitive, locative and ablative NOUN_CASES as often."""
    cases = sum(raw.get(word + t, 0) for t in ("નો", "ની", "નું", "ના", "નાં", "માં", "થી", "માંથી"))
    return cases >= INDUCED_BARE and cases >= NOUN_CASES * raw.get(word, 0)


def induced_verb_forms(word):
    return with_short_i(verb_forms(word, ()))


def induced_nominal_forms(word, left):
    """A word the corpus shows's forms: an adjective's when its -ો and -ી forms are written too, else a noun's."""
    if word.endswith("ું") and len(word) > 2 and word[:-2] + "ો" in left and word[:-2] + "ી" in left:
        return with_short_i(adjective_forms(word) | {word})
    return with_short_i(nominal_forms(word) | {word})


def induce(unexplained, raw, claimed):
    """
    The words the corpus's forms no word of the pack explains ([unexplained]: form -> share; [raw]: their counts) are of:
    word -> its forms. The forms in [claimed] (names') are no word's. Each form goes to one word, the one with the most forms'
    count of those left.
    """
    left = {f: n for f, n in unexplained.items() if f not in claimed}
    paradigms, verbs, obliques = {}, set(), {}
    for form in sorted(left):
        # A word begins with a letter: a sign first is a broken page's (ાૃથવું).
        if form[0] in SIGNS:
            continue
        if (raw.get(form, 0) >= INDUCED_BARE and not form.endswith(NOT_NOUN) and not form.endswith(NAME_ENDINGS)
                and syllables(form) >= 2 and (len(form) >= INDUCED_LENGTH or len(form) == 2 and raw[form] >= INDUCED_PLAIN
                                              and consonant_final(form) and form not in LETTER_NAMES and declined(form, raw))):
            paradigms[form] = {f for f in induced_nominal_forms(form, left) if f in left}
            # An oblique in -ા (વારસા, કોથળા, કુમળા) is the -ો or -ું word's, when the corpus writes that too.
            stem = form[:-1]
            heads = [w for w in (stem + "ો", stem + "ું") if raw.get(w, 0) >= max(2, OBLIQUE_HEAD * raw[form])]
            genitive = form.endswith("ના") and raw.get(form[:-2], 0) >= INDUCED_BARE
            if form.endswith("ા") and not form.endswith("વા") and not genitive and len(stem) >= 2 and heads:
                head = max(heads, key=lambda w: (raw[w], w))
                paradigms[head] = {f for f in induced_nominal_forms(head, left) | {head} if f in left}
                obliques[head] = form
        for tails, vowel in ((CONSONANT_TELLING, False), (VOWEL_TELLING, True)):
            for tail in tails:
                stem = form[:-len(tail)]
                if not form.endswith(tail) or len(stem) < 2 or stem[-1] == VIRAMA:
                    continue
                if vowel != (stem[-1] == "ા") or not vowel and not consonant_final(stem):
                    continue
                word = stem + "વું"
                if word in paradigms:
                    continue
                forms = {f for f in induced_verb_forms(word) if f in left}
                telling = {f for f in forms if f.startswith(stem) and f[len(stem):] in tails}
                # A stem the corpus writes bare is a noun (દળ, not દળવું's "grind!"): its forms that may be the noun's
                # (દળો, દળે) are the noun's, and the verb has only its telling ones.
                if raw.get(stem, 0) >= INDUCED_BARE and stem in left and declined(stem, raw):
                    forms = telling
                if verb_shown(stem, telling, raw):
                    paradigms[word] = forms
                    verbs.add(word)
    # A verb's form the corpus also declines as a noun (છેડતી, છેડતીની, છેડતીમાં) is the noun.
    verbs_of = defaultdict(set)
    for verb in verbs:
        for form in paradigms[verb]:
            verbs_of[form].add(verb)
    for word in sorted(verbs_of):
        if word not in paradigms or word in verbs or word in obliques:
            continue
        cases = sum(raw.get(f, 0) for f in paradigms[word] if f != word and f not in verbs_of)
        if cases >= INDUCED_BARE and cases >= NOUN_CASES * raw.get(word, 0):
            for verb in verbs_of[word]:
                paradigms[verb].discard(word)
    # Lazy greedy: a word's count only falls as others take its forms, so one popped with its count unchanged is the best left.
    chosen = {}
    taken = set()
    heap = [(-sum(left[f] for f in forms), word) for word, forms in paradigms.items()]
    heapq.heapify(heap)
    while heap:
        negative, word = heapq.heappop(heap)
        forms = paradigms[word] - taken
        mass = sum(left[f] for f in sorted(forms))
        if mass < -negative:
            paradigms[word] = forms
            if mass > 0:
                heapq.heappush(heap, (-mass, word))
            continue
        if word in verbs:
            stem = word[:-3]
            tails = VOWEL_TELLING if stem.endswith("ા") else CONSONANT_TELLING
            telling = {f for f in forms if f.startswith(stem) and f[len(stem):] in tails}
            if not verb_shown(stem, telling, raw):
                continue
        elif word in obliques:
            if raw.get(obliques[word], 0) < INDUCED_BARE or obliques[word] in taken:
                continue
        elif word in taken or raw.get(word, 0) < INDUCED_BARE:
            continue
        chosen[word] = forms
        taken |= forms | {word}
    return chosen


GENDER_EVIDENCE = 0.1
# A verb of the pack is a word when its telling forms (its infinitive's, past's and conjunctive's: PACK_TELLING, of no other
# word) are VERB_EVIDENCE of its count: else its count is other words' forms (કવવું, ગીરવવું, લખોટવું). A modal's or a stative's
# present outnumbers them by far (શકે, ગમે), so the share is small.
VERB_EVIDENCE = 0.01
PACK_TELLING = set(INFINITIVE_TELLING) | {"ીને", "્યું", "્યો", "્યા", "્યાં", "્યુ", "શે", "યું", "યો", "યા", "યાં", "ઈને", "ઇને"}
# A word of the pack that is a commoner word's form (કાનો of કાન, બતાવું of બતાવવું) is that word's when the word is
# OWN_YIELD times as common by its forms of no other word.
OWN_YIELD = 3.0
# The rest by hand: names, places, English, Hindi, dialect, pieces and forms the rules miss.
NOISE_BY_HAND = set("""
અક્ષરધામ અખો અત્રિ અમરનાથ અલ્સ્ટર આતો આદિત્યનાથ આપો આર્યન આશાપુરા ઇન્ડ ઇસરો ઉર્ફ ઉષા એક્ટિવા એડોબ એનસીડેક્સ એન્ટી ઓવલ
ઓહિયો કડિયો કરાચી કવોટ્રોચ્ચી કાદુ કાનો કાલાવડ કું કેગ કોગ્રેસ કોરેગાંવ કૌસરબી ક્રિસ ક્વીન્સલેન્ડ ખડો ખોજો ગાંધીધામ
ગારિયાધાર ગીર ગોંડલ ગોતવું ગોત્રી ગોસ્વામી ગ્રીષ્મા ગ્રેમી ચંપો ચકલું ચક્રવર્તી જમિયત જયલલિતા જલવું જામિયા જીવરાજ જૂતા
જ્હોન ટ્વિટર ઠાકુર તબુ દાણ દાર દૂરદર્શન નરહરિ નવાનગર નાથ નારણપુરા નાલાસોપારા નાશિક નિજવું નીટ નીલું નેક નેચરલ નેમ
નેમિનાથ પણું પદુકોણ પાટીદાર પાણીગેટ પિયુષ પૂરાવું પૂર્વક પ્રિ પ્રીતિ ફેડએક્સ ફેમીલી બતાવું બનેગા બાબર બારડોલી બિડેને બિન
બેસ્ટ બોઈંગ બ્રા ભવનાથ ભાજપા ભારું ભૂ ભૈયો ભોજ મધર મનીષા મહા મહાબળેશ્વર મહાર માણેક માતું માધુરી માલા માવું મિલર મિસ્ત્રી
મિહીર મું મુગ્ધા મુજ મુનશી મુરલીધરન મેઈન મેક મેકમોહન મેઘાણી મેટાડોર મેર મેરજા મેવાડો મોડીરાત્રે મ્યુનિ રામગોપાલ રાયપુર
રિતુ રોજર રોજો લાગ લિંબાયત વાડિયો વાણિયો વાય વિકિલીક્સ વિન્ડિઝ વિમ્બલ્ડન વિલાસરાવ વિસાવદર વીણા વેંગણ વેલેન્ટાઇન્સ
વેલેન્ટાઈન વોટ્સએપ વ્હાઈટ શાંઘાઈ શાહઆલમ શાહીન શ્વાર્ઝેનેગર સંજીવ સંતરામપુર સંપન્ન સહવું સાંઘાઈ સાંડ સાઈ સાન સાબરમતી
સુઓમોટો સુદર્શન સુવા સૂજવું સેલવાસ સેલ્ફ સોપોર સોરઠ સોરાબ સોહરાબ સ્ટેનફોર્ડ સ્મિતા સ્વીટી હજીરો હર્ષવર્ધન હીન હેમચંદ્ર
""".split())
# And those past the courses list fix 2 found (bands 4600-10000), the rules have not.
NOISE_BY_HAND |= set("""
અંબાલા અકરમ અઝહર અડાજણ અધ્યતન અનિતા અનુ અપર અભિ અભ્યર્થ અમરોલી અમૂલ અરૂપ અર્નેસ્ટ અર્લ અલ્યોશા અવરોહનું અશરફ અસિન આંજણા
આંતર આઈપેડ આઈસ આકા આઝમ આઝમી આન્દ્રે આયેશા આર્કષણ આલા આસિ આસ્ટોડિયા ઇન્ટર ઇન્ડિકા ઇમ્તિયાઝ ઇવન ઇશા ઇસ્કોન ઈસાઈ ઉત્કૃષ્ઠ
ઉધોગ ઉમિયા એનરોન એન્જલ એન્ડી એફએન્ડઓ એમી એલિસન એલીન એલીફન્ટ એલ્ફિન્સ્ટન એહસાસ ઐસી ઐસો ઓપ્ટ ઓફલોડીંગ ઓરત ઓરવીલ ઓવરબોટ
ઔધોગિક ઔરત કંડલા કણબી કલચુરી કવાટર્સ કસાબ કસ્તુરબા કાંકરિયા કાંધલ કારર્કિદી કારેલીબાગ કાર્લ કાલિકા કાવું કાસિમ કિંગફિશર
કિંજલ કિટ્સ કીન કીમ કુતિયાણા કુર્નિકોવા કુલદીપ કૈંક કૈલાશ કોંગ કોંગી કોઝિકોડ કોટડા કોથળા કોનકોર્ડ કોન્ટ્રેક્ટસ કોર્પ
કોર્ષ કોલાબા ક્રમશ ખય્યામ ખાવ ખિલાડી ખુમાણ ગર્ગ ગર્વનર ગલત ગવર્નિંગ ગવાય ગાંધીગ્રામ ગાયકવાડ ગીલ ગુલઝાર ગુલબર્ગ ગુલામનબી
ગૂંચવાય ગેઈમ ગેર ગોકુલ ગોમતીપુર ગોવિંદા ગોહેલ ગૌતમ ગ્રામદીઠ ઘરઆંગણાનો ઘેડ ઘોઘારી ચરક ચહલ ચાવલા ચિત્તાગોંગ ચિત્રલેખા
ચિત્રા ચુપ ચોલા છત્રપતિ છાણી જખૌ જનતાદળ જનસંઘ જમાલપુર જશન જીમી જીવીત જેઠવા જેન જોન્સ જોસ ઝાલા ટર્નર ટાઈટન ટેક્સાસ ટેડી
ટેમ્પ્લર ટેલેન્ટેડ ટોપટેન ટ્યુરિંગ ટ્રિનિટી ડાઉ ડાયનેસ્ટી ડાયર ડીસા ડેઈલી ડેઝિગ્નેટેડ ડેન ડોગરા તપન તાજમહેલ તુલસા તૃણમુલ
તોઈબા થએલું થકવી દરજજો દરબારગઢ દાંતા દાઈશ દાણીધાર દાણીલીમડા દાલ દાલમિયા દિગ્વિજય દેખ દેન દેવગણ દેવબંદ દ્રષ્ય દ્વારકાધીશ
દ્વાવણ ધણું ધરોઈ ધારાવી ધુવડ ધૂંટણ નંદીગ્રામ નઝીર નયા નરોડા નાણાવટી નાનક નાયડુ નારદ નિક નિશ્વિત નિસાર નેઈમ પંડયો પછીય
પટિયાલા પબુભા પર્ફોમન્સ પહલ પાંડેસરા પાંડ્ય પાટેકર પામતેલ પાર્કંિગ પાર્ટસ પીપી પીસ પુત્રપૌત્રાદિક પુલીસ પેરી પેરેન્ટ્સ
પોર્ટલેન્ડ પોસઈ પૌત્રાદિક પ્રતિનિધિદ્વારા પ્રભાસ પ્રશ્વ્ન પ્રાચી પ્રિન્સ પ્રિયદર્શન પ્લેઈંગ પ્લેયર્સ ફફડી ફર્શ ફાલ્ગુની
ફિલ્મફેર ફેંગ ફ્રાંક ફ્રેન્ક ફ્રેન્કલિન ફ્લેમિંગ બજાજ બધાજ બના બયાન બલવું બલ્ક બસંતી બહાદૂર બહેરામ બાત બાયર બારૈયા
બાલવું બાળાસાહેબ બાહર બિગબુલ બીગ બીગલ બુદ્ધદેવ બૂરી બેઈઝ બેઝડ બેટી બેનઝીર બેન્જામિન બેબીલોન બેર્ડિચ બોઇંગ બોન બોય બોયઝ
બોરીવલી બ્રાહ્નણ બ્રોડવે ભગવંત ભાગ્યેજ ભાજપવાળા ભાજપી ભાટ ભાટી ભાભર ભાભા ભીમાશંકર ભુવન મદુરાઈ મનમાડ મરદ મર્સિડિઝ મલવું
મલ્ટી મલ્લિકા મહિન્દ્રા માંધાતા માણેકચોક માનસરોવર માર્કેટબ્રેડથ માર્સ માલવું માહૌલ મિતવું મિલાદ મિલી મિશિગન મિસ મીસીસ
મુઝફ્ફર મુવાડા મુશર્રફ મૂન મૂળરાજ મેઘા મેન્ડીસ મેમ મોડસ મોઢેરા મોમ મોર્કેલ મૌસમ યુથ યુલિપ યોકોવિચ યોર્કશાયર રજપૂત રણદીપ
રાજૌરી રાડિયા રાણાવત રાણીપ રાધિકા રાયમા રિયલ રિયો રીઅલ રીપબ્લિક રેકોર્ડઝ રેન રેન્કિગ રોડ્ડિક રોન રોયલ ર્ડાક્ટર લધુમતી
લાઉડ લૂંટારૃ લેક લેગબિફોર લોઅર વક્ત વજિતા વપિક્ષ વરાછા વસ્તનવી વાંગ વાઈસ વાઘેર વાનખેડે વિદ્યાનગર વિધાર્થીઓ વિન વિન્ડોઝ
વિમેન્સ વિરમગામ વિલ વિવર્સ વિશિષ્ઠ વિશ્વકમૉ વિશ્વ્લેષણ વીક વીસા વૃઘ્ધો વેચ વેચાવા વેણુગોપાલ વેલ્યુબાઈંગ વેવ વૈષ્ણોદેવી
વોન વોરિયર્સ શખ્શ શત્રુંજય શહર શાંતિનિકેતન શાયદ શાહીનબાગ શેન શોન શોલે શ્રીકૃષ્ણ શ્રીજીચરણ શ્વ્લોક સંગઠીત સંતરામ સલોની
સવાઈ સાંઈબાબા સાંગલી સાનિયા સિંઘુ સિંધિયા સિઘ્ધિ સિટીગ્રુપ સીદી સુછંદ સુઝલોન સુદીપ સુન સુનંદા સુશાંત સેઈલ સેગ્મેન્ટ સેઝ
સેન્સસ સેબી સોંગા સોક્રેટિસ સોડરલિંગ સોમદેવ સોહરાબુદ્દીન સ્કુટી સ્ટાર્ક સ્ટીવન સ્ટેટીન સ્ટોપલોસ સ્થાનકવાસી સ્પધૉ
સ્પોર્ટસ સ્લમડોગ સ્લેમ હળપતિ હાઈએસ્ટ હાટકેશ્વર હાલોલ હિજરીસન હિમાચલ હૂડ હેંગસેંગ હેનરી હેમ્બર્ગ હેર હેવીવેઈટ
""".split())
# Spellings of the pack's words the pack has as words of their own (ઊપર of ઉપર), by hand.
SPELLED_BY_HAND = {"ઊપર": "ઉપર", "જુઠ્ઠું": "જૂઠું", "પરદો": "પડદો", "ઉભવું": "ઊભવું"}


def assign(kinds, table, names, counts, raw, spellings):
    """
    The words' counts: (word -> score, word -> times, word -> form -> share, the forms no word explains -> share). [spellings]:
    variant -> word, each declined as the word it is a spelling of and its forms counted for it.
    """
    table_of = defaultdict(set)
    for form, lemmas in table.items():
        for lemma in lemmas:
            if lemma in kinds:
                table_of[lemma].add(form)
    # A verb's forms (its table's and the rules') and a noun's, adjective's or pronoun's, apart: form -> words.
    verbal, nominal = defaultdict(set), defaultdict(set)

    def add(word, as_word, ks):
        made = with_short_i(word_forms(word, ks, table_of) | {word})
        # An -ું word the corpus has in -ું and -ો GENDER_EVIDENCE as often as in -ી at most has no -ી forms: they are
        # another word's (ભારું's ભારી, સવારું's સવારી, ચકલું's ચકલી).
        if word.endswith("ું") and len(word) > 2 and ks & NOMINAL_KINDS and "verb" not in ks:
            stem = word[:-2]
            if raw.get(word, 0) + raw.get(stem + "ો", 0) < GENDER_EVIDENCE * raw.get(stem + "ી", 0):
                made -= with_short_i(nominal_forms(stem + "ી"))
        verb_made = with_short_i(verb_forms(word, table_of.get(word, ()))) if "verb" in ks else set()
        # A verb's bare stem (શણગાર of શણગારવું), its imperative, is written as a noun mostly.
        if verb_made and word.endswith("વું") and len(word) >= 6 and word[:-3] not in kinds:
            made -= with_short_i({word[:-3]})
        for form in made:
            if form in counts and form != as_word:
                (verbal if form in verb_made else nominal)[form].add(as_word)

    for word, ks in kinds.items():
        add(word, word, ks)
    for variant, word in spellings.items():
        if word in kinds and variant != word:
            add(variant, word, kinds[word])
    for form, word in GUJARATI_FORMS.items():
        if form != word:
            for f in with_short_i({form}):
                if f in counts:
                    nominal[f] = {word}

    def candidates(form):
        """(the word the form is itself, or None; the other words it is a form of)."""
        if form in GUJARATI_FORMS and GUJARATI_FORMS[form] != form:
            return None, {GUJARATI_FORMS[form]}
        if form in NOT_WORDS or form in names and not table.get(form):
            return None, set()
        own = form if form in kinds else long_i(form) if long_i(form) in kinds else None
        verbs = verbal.get(form, set()) - {form}
        nouns = nominal.get(form, set()) - {form}
        # A verb's form is no one-syllable word with an ending (છે is હોવું's, not છ "six" + ે).
        if verbs:
            nouns = {w for w in nouns if len(w) > 2}
        # A noun's form goes to the longest words it is a form of (રાતે is રાત + ે, not રા + તે), a letter's difference aside
        # (છોકરાને is છોકરો's and છોકરું's alike).
        if nouns:
            longest = max(len(w) for w in nouns)
            nouns = {w for w in nouns if len(w) >= longest - 1}
        if own and own not in FORM_FIRST:
            return own, (verbs | nouns) - {own}
        return None, verbs | nouns

    found_heads = {form: candidates(form) for form in counts}
    alone = defaultdict(float)
    for form, (own, others) in found_heads.items():
        heads = ({own} if own else set()) | others
        if len(heads) == 1:
            alone[next(iter(heads))] += counts[form]
    scores = defaultdict(float)
    totals = defaultdict(int)
    forms = defaultdict(dict)
    unexplained = {}
    for form, share in counts.items():
        own, others = found_heads[form]
        yield_to = OWN_YIELD if own and own not in FORM_FIRST else 1.0
        if own and others and max(alone.get(o, 0.0) for o in others) <= yield_to * share:
            heads = {own}
        else:
            heads = others or ({own} if own else set())
        if not heads:
            unexplained[form] = share
            continue
        weights = {h: alone.get(h, 0.0) for h in sorted(heads)}
        whole = sum(weights.values())
        for head in weights:
            part = weights[head] / whole if whole else 1 / len(heads)
            if part <= 0:
                continue
            scores[head] += share * part
            totals[head] += raw[form]
            forms[head][form] = forms[head].get(form, 0.0) + share * part
    telling = defaultdict(float)
    for form, (own, others) in found_heads.items():
        if not own and len(others) == 1 and form in verbal and form not in nominal:
            verb = next(iter(others))
            stem = verb[:-3]
            if form.startswith(stem) and form[len(stem):] in PACK_TELLING:
                telling[verb] += counts[form]
    return scores, totals, forms, unexplained, telling


def gujarati_letters(devanagari):
    """[devanagari] in Gujarati letters (the blocks are laid out alike), its nukta left out; None for a letter Gujarati lacks."""
    out = []
    for ch in devanagari.replace("\u093c", ""):
        if "\u0900" <= ch <= "\u097f":
            ch = chr(ord(ch) + 0x180)
            if unicodedata.category(ch) == "Cn":
                return None
        out.append(ch)
    word = unicodedata.normalize("NFC", "".join(out))
    return word if GUJARATI_WORD.fullmatch(word) else None


def foreign_names(dictionaries):
    """
    The names the Hindi and Marathi packs have, in Gujarati letters (જયલલિતા, સ્મિતા, મહાબળેશ્વર), and the English pack's
    names by their sounds (frequency_marathi.ipa_sounds: Stanford, Wimbledon, Queensland).
    """
    from frequency_marathi import ipa_sounds
    indian = set()
    for code in ("hi", "mr"):
        path = os.path.join(dictionaries, f"{code}-en.sqlite")
        if os.path.exists(path):
            for (word,) in sqlite3.connect(path).execute("SELECT word_lc FROM entries WHERE pos = 'name' ORDER BY id"):
                word = gujarati_letters(word)
                if word:
                    indian.add(word)
    by_sound = defaultdict(set)
    path = os.path.join(dictionaries, "en-en.sqlite")
    if os.path.exists(path):
        query = "SELECT word, ipa FROM entries WHERE pos = 'name' AND ipa != '' ORDER BY id"
        for word, ipa in sqlite3.connect(path).execute(query):
            if re.fullmatch("[A-Z][a-z]+", word):
                for sound in ipa_sounds(ipa):
                    by_sound[sound].add(word)
    return indian, by_sound


# A noun or adjective found in the corpus counted less than INDUCED_PLAIN times is listed only when the corpus shows it is a word
# and no name: in the plural COMMON_PLURAL of its times, after a determiner or genitive COMMON_MODIFIED of them, in an
# adjective's gender forms, or made of the pack's words (built_of: નજરઅંદાજ, ફરજિયાતપણે, ગતિશીલતા). The rare ones that are not
# are names and places mostly (વિલાસરાવ, કુમાઉ, મેરજા); so are short ones however common (પ્રિ, વાય).
INDUCED_PLAIN = 100
COMMON_PLURAL = 0.03
COMMON_MODIFIED = 0.12
PREFIXES = set("અ અન અણ અપ અભિ અવ ઉપ પરિ પ્ર પ્રતિ વિ સુ દુ દુર દુષ્ નિ નિર નિઃ પુનઃ પુનર સહ સ્વ સમ સર્વ મહા અતિ બિન ના બે ગેર "
               "કુ ઉત્ ઉદ્ આંતર".split())
SUFFIXES = set("તા ત્વ પણ પણું પણે ી ીય િક કાર દાર વાળું વાળો વાળી વાળા મય હીન પૂર્ણ જનક કારક કારી ભર્યું ભેર પૂર્વક રૂપ લક્ષી ગત "
               "શીલ ાઈ ઈ ાત્મક વાદ વાદી ગીરી ગીરી ખોર બાજ નામું દાન ગૃહ કેન્દ્ર".split())


def built_of(word, known):
    """Whether [word] is made of words of [known]: two of them (નજરઅંદાજ), or one with a prefix or suffix (અસમર્થ, ગતિશીલતા)."""
    for i in range(1, len(word)):
        if word[i] in SIGNS:
            continue
        head, tail = word[:i], word[i:]
        head_known = len(head) >= 2 and head in known
        tail_known = len(tail) >= 2 and tail in known
        if head_known and (tail_known or tail in SUFFIXES) or tail_known and head in PREFIXES:
            return True
    return False


def plainly_word(word, raw, context, known):
    """Whether the corpus shows [word], a noun or adjective found in it, is a word (see INDUCED_PLAIN)."""
    cases = sum(raw.get(f, 0) for f in name_forms(word) if f != word)
    whole = raw.get(word, 0) + cases
    plural = word + ("ો" if consonant_final(word) else "ઓ")
    plurals = sum(raw.get(f, 0) for f in {plural, plural + "એ"} | {plural + t for t in CASE_TAILS})
    seen = context["seen"].get(word, 0)
    stem = word[:-2] if word.endswith("ું") else word[:-1] if word.endswith("ો") else None
    modified = context["after_modifier"].get(word, 0)
    return (plurals >= COMMON_PLURAL * max(whole, 1) or seen and modified >= COMMON_MODIFIED * seen
            or stem and raw.get(stem + "ી", 0) and raw.get(stem + "ા", 0) or built_of(word, known))


# Spellings of the pack's words the corpus shows as words of their own, which spelling_key does not tell.
INDUCED_SPELLINGS = {"રહવું": "રહેવું", "ધૂસવું": "ઘૂસવું", "ઉભવું": "ઊભવું", "પુરા": "પૂરું", "સુકાવું": "સૂકાવું",
                     "નીકાળવું": "નિકાળવું"}
# The tails a word found in the corpus may be another's form with (fold_found), longest first; those of place and from.
FOLD_TAILS = sorted(set(CASE_TAILS) | {"એ", "ે", "ઓ", "ો", "ઓએ", "ોએ", "ઓને", "ોને"}, key=lambda t: (-len(t), t))
LOCATIVE_TAILS = {"માં", "માંથી", "થી", "નાથી", "નામાં", "માંનો", "માંની", "માંનું", "માંના"}


# A spelling differing by a nasal is another word's when it is less than NASAL_SPELLING as common, unless it writes the nasal
# as a letter (પેન્ટ is no પેટ).
NASAL_SPELLING = 0.1
NASAL_AROUND = 0.3
# A name's spelling is a name unless the name is written less than NAME_SPELLING as often (ડૉલર, a name; ડોલર "dollar").
NAME_SPELLING = 0.25


def misspelt_as(word):
    """The spellings a Gujarat Samachar misspelling [word] may stand for (repaired's candidates)."""
    for wrong, right in ALWAYS:
        word = word.replace(wrong, right)
    out = {word}
    for pattern, rights in SAMACHAR_REPAIRS:
        out |= {pattern.sub(right, c) for c in out for right in rights if pattern.search(c)}
    return sorted(out)


# A word found in the corpus a word MISSPELT_COMMONER times as common is written as, but for letters often mistaken for each
# other (CONFUSED: ઘ્યાન, ધ્યાન; સંસોધન, સંશોધન) or a sign swapped with the letter beside it (ચેહરો, ચહેરો), is its
# misspelling, when of MISSPELT_LENGTH letters and signs.
MISSPELT_COMMONER = 30
MISSPELT_LENGTH = 5
CONFUSED = str.maketrans({"ઘ": "ધ", "શ": "સ", "ૈ": "ે", "ઔ": "ઐ", "ઁ": "ં", "ૃ": VIRAMA})


def one_off(word, own=False):
    """The keys a misspelling of [word] shares with it: [word] with the CONFUSED letters alike, or with a sign swapped with
    the letter beside it (and with [own], [word] itself)."""
    if len(word) < MISSPELT_LENGTH:
        return []
    keys = ["~" + word.translate(CONFUSED)]
    if own:
        return keys + ["=" + word]
    return keys + ["=" + word[:i] + word[i + 1] + word[i] + word[i + 2:] for i in range(len(word) - 1)
                   if word[i] in SIGNS or word[i + 1] in SIGNS]


def alike_around(a, b, around):
    """How alike the words before and after [a] and [b] are ([around]: corpus_context's), as a cosine."""
    x, y = around.get(a, {}), around.get(b, {})
    dot = sum(n * y[k] for k, n in x.items() if k in y)
    norm = math.sqrt(sum(n * n for n in x.values()) * sum(n * n for n in y.values()))
    return dot / norm if norm else 0.0


def fold_found(induced, scores, totals, forms, noise, names, raw, around=None, same_loan=None):
    """
    A word found in the corpus that is a pack word's spelling, or a commoner word's or its form's (spelling_key: ઉંઘ of ઊંઘ,
    હોસ્પીટલ of હોસ્પિટલ, કરવામા of કરવું's કરવામાં; INDUCED_SPELLINGS), or a word's (or its form's) case form (પગમાં of
    પગ, વાગ્યાની of વાગવું's વાગ્યા) goes to that word, its forms with it; a name's spelling or case form (of [names]) is left
    out. A spelling that differs by a nasal is the word's only when rare (NASAL_SPELLING) or written where the word is
    (NASAL_AROUND, by the words [around] them); a loan's open vowel (ૉ, ૅ) only when [same_loan] says the word is the loan
    (કૉલેજ, કોલેજ; but લૉક is no લોક "people").
    """
    by_key = defaultdict(list)
    for word in sorted(scores):
        by_key[spelling_key(word)].append(word)
    named = defaultdict(int)
    for name in sorted(names):
        if len(name) >= 3:
            key = spelling_key(name, nasals=False)
            named[key] = max(named[key], raw.get(name, 0))
    holder, spelled_holder = {}, {}
    for word in sorted(scores, key=lambda w: (-scores[w], w)):
        for form in forms[word]:
            holder.setdefault(form, word)
            spelled_holder.setdefault(spelling_key(form, nasals=False), word)
    # A rare word spelled as a commoner one but for letters often mistaken or two swapped is its misspelling (one_off).
    off_by_one = defaultdict(set)
    for w in sorted(scores):
        for k in one_off(w, own=True):
            off_by_one[k].add(w)
    # A passive written as a verb of its own (યોજાવું, રમાવું, લેવાવું, ખવાવું) is the verb's.
    passive_of = {}
    for verb in sorted(scores):
        if verb.endswith("વું") and len(verb) >= 4:
            stem = verb[:-3]
            if consonant_final(stem):
                passives = {stem + "ાવું", shortened(stem) + "ાવું"}
            else:
                passives = {stem + "વાવું", stem[:-1] + SHORTER.get(stem[-1], stem[-1]) + "વાવું"}
            for passive in passives:
                passive_of.setdefault(passive, verb)
    for word in sorted(induced, key=lambda w: (scores.get(w, 0.0), w)):
        if word not in scores:
            continue
        # A word of the pack spelled alike is the word, however rare its spelling (but a nasal, which tells words apart:
        # ગાડું, ગાંડું; બંદર, બદર, unless the spelling is rare); else a commoner word found, or its form.
        key = spelling_key(word)
        own = spelling_key(word, nasals=False)
        alike = [w for w in by_key[key] if w != word and w in scores and (w not in induced or scores[w] > scores[word])
                 and (same_loan is None or same_loan(word, w))
                 and (spelling_key(w, nasals=False) == own
                      or scores[word] < NASAL_SPELLING * scores[w] and not NASAL_BEFORE_STOP.search(word)
                      or around is not None and alike_around(word, w, around) >= NASAL_AROUND)]
        target = INDUCED_SPELLINGS.get(word) if INDUCED_SPELLINGS.get(word) in scores else None
        target = target or max(alike, key=lambda w: (w not in induced, scores[w], w), default=None)
        other = spelled_holder.get(own)
        if (target is None and other and other != word and other in scores and scores[other] > scores[word]
                and (same_loan is None or same_loan(word, other))):
            target = other
        # A Gujarat Samachar misspelling the other pages write too (વ્યકિત, શકિત) is the word it stands for.
        if target is None:
            target = max((w for c in misspelt_as(word) if c != word for w in by_key[spelling_key(c)] + [c]
                          if w != word and w in scores and scores[w] > scores[word]
                          and spelling_key(w, nasals=False) == spelling_key(c, nasals=False)),
                         key=lambda w: (scores[w], w), default=None)
        if target is None and passive_of.get(word, word) != word:
            target = passive_of[word]
        if target is None:
            target = max((w for k in one_off(word) for w in off_by_one.get(k, ()) if w != word and w in scores
                          and scores[w] >= MISSPELT_COMMONER * scores[word]), key=lambda w: (scores[w], w), default=None)
        # A participle's stem (લીધેલ of લેવું's લીધેલા) is the verb's.
        if target is None and word.endswith("ેલ"):
            target = next((holder[word + t] for t in ("ા", "ો", "ું", "ી") if holder.get(word + t) not in (None, word)), None)
        if target is None and own in named and named[own] >= NAME_SPELLING * raw.get(word, 0):
            noise[word] = "a name's spelling"
            continue
        if target is None:
            for tail in FOLD_TAILS:
                stem = word[:-len(tail)]
                if not word.endswith(tail) or len(stem) < 2:
                    continue
                if stem in names or stem.endswith(NAME_ENDINGS) and len(stem) > 4:
                    noise[word] = "a name's form"
                    break
                other = stem if stem in scores else holder.get(stem)
                # A pronoun's forms are its own (PRONOUNS): શોમાં "in the show" is no શું's.
                if other and other != word and other in scores and other not in PRONOUNS:
                    target = other
                    break
                # A locative or ablative (ભારતભરમાં, ધામધૂમથી) is a form, of a word the list has or not; a genitive or
                # dative (શિવજીનું) is when the corpus has the word without it as often.
                if tail in LOCATIVE_TAILS or raw.get(stem, 0) >= raw.get(word, 0) or len(forms[word]) <= 1:
                    noise[word] = "a form"
                    break
        if target is None or word in noise:
            continue
        scores[target] += scores.pop(word)
        totals[target] += totals.pop(word)
        for form, share in forms.pop(word).items():
            forms[target][form] = forms[target].get(form, 0.0) + share
            holder[form] = target


# English sounds as loose_key has them: Gujarati writes ʃ as શ્ય or શિય (સોશિયલ) and e and a alike (ડેવલપમેન્ટ). Only a
# word with a letter of English loans (ENGLISH_LETTERS) or શ્ય, શિય, and none of no English loan, ધ or થ, sounds so.
LOOSE_CONSONANTS = 3
NOT_LOOSE = re.compile("[ઘઢણષૃઃળભખછઠતદધથ]|ક્ષ|જ્ઞ")
LOOSE_LETTERS = re.compile("[ટડફઝઑૉઍૅ]|શિય|શ્ય")


def loose_key(sounds):
    """[sounds] (gujarati_sounds, ipa_sounds) with e as a, y after s, j, c and doubled letters left out."""
    sounds = re.sub(r"(?<=[sjc])y(?=[aeiou])", "", sounds)
    sounds = re.sub(r"y(?![aeiou])", "i", sounds).replace("e", "a")
    return re.sub(r"(.)\1", r"\1", sounds)


LOOSE_INDEX = {}


def english_loose(word, by_sound, consonants=LOOSE_CONSONANTS):
    """The words of the English list [word] sounds as by loose_key, when the key has [consonants] consonants at least."""
    index = LOOSE_INDEX.get(id(by_sound))
    if index is None:
        index = defaultdict(set)
        for sounds, english in by_sound.items():
            index[loose_key(sounds)] |= english
        LOOSE_INDEX.clear()
        LOOSE_INDEX[id(by_sound)] = index
    out = set()
    if NOT_LOOSE.search(word) or not LOOSE_LETTERS.search(word) or word.endswith("વું"):
        return out
    for sounds in gujarati_sounds(word):
        key = loose_key(sounds)
        if len(re.sub("[aeiou]", "", key)) >= consonants:
            out |= index.get(key, set())
    return out


# Two loans that sound as one English word (ડાયરેક્ટર, ડિરેક્ટર; પાઈલોટ, પાયલટ), each with a letter of English loans, are
# one word, when each one's sound has LOAN_SPELLING_SOUNDS letters at least (કપ and કેપ, કટાર and કટ્ટર are not) or its
# loose_key four consonants.
LOAN_SPELLING_SOUNDS = 6


def fold_loans(induced, scores, totals, forms, noise, by_sound):
    """A loan found in the corpus that sounds as a commoner loan's English word is that loan's spelling: its forms go there."""
    def sounded(word):
        if (NATIVE_LETTERS.search(word) or not ENGLISH_LETTERS.search(word) or word.endswith("ું") or word in noise
                or hand_made(word)):
            return set()
        out = {e for s in gujarati_sounds(word) if len(s) >= LOAN_SPELLING_SOUNDS for e in by_sound.get(s, ())}
        return out | english_loose(word, by_sound, 4)
    by_english = defaultdict(set)
    for word in sorted(scores):
        for e in sounded(word):
            by_english[e].add(word)
    for word in sorted(induced, key=lambda w: (scores.get(w, 0.0), w)):
        if word not in scores:
            continue
        others = {o for e in sounded(word) for o in by_english[e] if o != word and o in scores and scores[o] > scores[word]}
        if not others:
            continue
        target = max(others, key=lambda o: (scores[o], o))
        scores[target] += scores.pop(word)
        totals[target] += totals.pop(word)
        for form, share in forms.pop(word).items():
            forms[target][form] = forms[target].get(form, 0.0) + share


# A loan the sentences write mostly before another word, uncased (LOAN_BOUND_HEAD of its times or less it is a word of its own:
# cased, or before a verb, postposition or the end), is a word of English phrases (નેશનલ હાઈવે, સેન્ટ્રલ બેંક, ડેપ્યુટી
# મેયર): left out when a word of the pack glossed so is LOAN_SYNONYM_BOUND times as common.
LOAN_BOUND_HEAD = 0.3
LOAN_SYNONYM_BOUND = 1.6


def head_share(word, context, raw):
    """How much of [word] the corpus writes as a word of its own: cased, or bare before a word of grammar or at the end."""
    cases = sum(raw.get(f, 0) for f in name_forms(word) if f != word)
    bare = raw.get(word, 0)
    seen = context["seen"].get(word, 0)
    if not bare + cases or not seen:
        return 1.0
    return (cases + bare * context["before_grammar"].get(word, 0) / seen) / (bare + cases)


def drop_loans(words, induced, scores, entries, noise, by_sound, context=None, raw=None):
    """
    Leaves out the loans Gujarati has a commoner word for: a word of the pack glossed as the English word it sounds as, or one
    found in the corpus that sounds as an English word, when a word of the pack glossed so in its first two senses (not a loan
    itself) is LOAN_SYNONYM times as common (ફેમીલી: પરિવાર, ડ્યુટી: ફરજ, રીસર્ચ: સંશોધન), or LOAN_SYNONYM_BOUND times when
    the loan is a word of English phrases (LOAN_BOUND_HEAD: નેશનલ, રાષ્ટ્રીય; વર્લ્ડ, વિશ્વ).
    """
    glossed = defaultdict(set)
    for word in words:
        for pos, senses in entries.get(word, ()):
            if pos == "name":
                continue
            for s in senses[:2]:
                for g in s.get("glosses", ()):
                    for phrase in gloss_phrases(g):
                        if re.fullmatch("[a-z]+", phrase):
                            glossed[phrase].add(word)
    loans = {}
    for word in sorted(set(words) | set(induced)):
        # A neuter in -ું is Gujarati's (ગાડું is no "garden").
        if (word not in scores or word in LOANS_KEPT or hand_made(word) or NATIVE_LETTERS.search(word)
                or word.endswith("ું")):
            continue
        if max(map(len, gujarati_sounds(word))) <= 3 and not ENGLISH_LETTERS.search(word):
            continue
        bound = context is not None and head_share(word, context, raw) <= LOAN_BOUND_HEAD
        sounded = english_words(word, by_sound) or (english_loose(word, by_sound) if bound else set())
        if word in words:
            sounded = {e for e in sounded if word in glossed.get(e, ())}
        if sounded:
            loans[word] = sounded
    for word, english in sorted(loans.items()):
        native = [w for e in english for w in glossed.get(e, ()) if w != word and w not in loans and w in scores]
        best = max(native, key=lambda w: (scores[w], w), default=None)
        bound = context is not None and head_share(word, context, raw) <= LOAN_BOUND_HEAD
        if best and scores[best] >= (LOAN_SYNONYM_BOUND if bound else LOAN_SYNONYM) * scores[word]:
            noise[word] = f"loan{' in phrases' if bound else ''} ({'/'.join(sorted(english))}: {best})"


def build(size, download, licence, dictionaries=DICTIONARIES):
    """The list: the lexicon's words and those the corpus shows (induce) by their forms' counts, each kind of text weighted by
    WEIGHTS, the noise left out (pack_noise, corpus_noise)."""
    kinds, table, names = lexicon(dictionaries)
    entries = pack_entries(dictionaries)
    by_kind, used, spelling = corpus_counts(download)
    label = f"Leipzig Corpora Collection {', '.join(used)} ({licence})"
    counts = defaultdict(float)
    raw = defaultdict(int)
    for kind, kind_counts in by_kind.items():
        total = sum(kind_counts.values())
        for form, n in kind_counts.items():
            counts[form] += WEIGHTS[kind] * n / total
            raw[form] += n

    spelled, noise, named = pack_noise(kinds, entries, raw)
    spelled.update({v: w for v, w in SPELLED_BY_HAND.items() if v in kinds and w in kinds})
    noise.update({w: "by hand" for w in NOISE_BY_HAND if w in kinds})
    spellings = dict(SPELLINGS)
    for variant, word in spelled.items():
        if variant not in noise and word in kinds:
            spellings[variant] = word
    words = {w: ks for w, ks in kinds.items() if w not in noise and w not in spellings or w in SPELLINGS.values()}
    # The pack's verbs whose count is others' forms are left out, and the counts assigned again.
    scores, _, _, _, telling = assign(words, table, names, counts, raw, spellings)
    weak = {w for w, ks in words.items() if ks == {"verb"} and w not in IRREGULAR and not hand_made(w)
            and scores.get(w, 0) > 0 and telling.get(w, 0) < VERB_EVIDENCE * scores[w]}
    noise.update({w: "others' forms" for w in weak})
    words = {w: ks for w, ks in words.items() if w not in weak}
    scores, totals, forms, unexplained, _ = assign(words, table, names, counts, raw, spellings)

    # The names' forms (the pack's names', and the words left out as names') are no word's.
    left_out = names | NOT_WORDS | NOISE_BY_HAND | {w for w, why in noise.items() if why in ("name", "place", "caste")}
    claimed = {f for name in left_out for f in name_forms(name) | {name}}
    induced = induce(unexplained, raw, claimed)
    # What the sentences show of the words and of those the corpus may show (any form it has bare often enough): names,
    # places, Hindi, phrases written solid.
    honoured = honorific_counts(raw)
    name_words = set(names) | NOT_WORDS | {w for w, n in honoured.items() if raw.get(w, 0) >= 3 and n >= NAME_HONOURED * raw[w]}
    name_words |= {w for w in raw if w.endswith(NAME_ENDINGS) and len(w) > 4 and w not in words}
    heads = set(words) | set(induced)
    maybe = {f for f in unexplained if raw.get(f, 0) >= INDUCED_BARE}
    wanted = {b for w in heads | maybe for b in name_bases(w)}
    # The two words a word may be written solid of, in any of their spellings (ખુબજ: ખૂબ જ, ખુબ જ).
    spelled_as = defaultdict(list)
    for w in sorted(raw):
        if raw[w] >= SOLID_PART:
            spelled_as[spelling_key(w, nasals=False)].append(w)
    pairs = defaultdict(set)
    for w in sorted(heads | maybe):
        if "verb" not in words.get(w, ()) and not w.endswith("વું"):
            for a, b in splits(w):
                for a2 in spelled_as.get(spelling_key(a, nasals=False), ()):
                    for b2 in spelled_as.get(spelling_key(b, nasals=False), ()):
                        pairs[a2].add(b2)
    SOLID_SPELLINGS.clear()
    SOLID_SPELLINGS.update(spelled_as)
    # The words a word of no case is before when it is a word of its own: the verbs', pronouns', postpositions' and
    # conjunctions' forms.
    grammar = {f for w, ks in words.items() if ks & GRAMMAR_KINDS and not ks & {"noun", "adj"} for f in forms.get(w, ())}
    grammar |= {w for w, ks in words.items() if ks & GRAMMAR_KINDS and not ks & {"noun", "adj"}} | CLITICS
    # Words a nasal tells apart from another, or not (ગાડું, ગાંડું; નિમણૂંક, નિમણૂક): what is around them tells.
    by_nasal = defaultdict(set)
    for w in sorted(heads | maybe):
        by_nasal[spelling_key(w)].add(w)
    twins = {w for group in by_nasal.values() if len({spelling_key(v, nasals=False) for v in group}) > 1 for w in group}
    context = corpus_context(download, spelling, wanted, name_words, pairs, grammar=grammar, raw=raw, twins=twins)
    english_common = english_sounds(dictionaries)
    indian, english_names = foreign_names(dictionaries)
    indian_keys = {spelling_key(w) for w in indian if len(w) >= 3}

    def judged(candidates, context):
        """Why each of [candidates] is no word, of those that are none: word -> why."""
        out = {}
        for w in sorted(candidates):
            if hand_made(w):
                continue
            found = w not in words
            why = corpus_noise(w, context, honoured, raw, induced=found, named=w in named)
            if not why and "verb" not in words.get(w, ()) and not w.endswith("વું") and piece(w, context, raw):
                why = "piece of a compound"
            if found and not why and letter_names(w):
                why = "letters"
            if found and not why and (w in indian or spelling_key(w) in indian_keys):
                why = "name (Hindi, Marathi)"
            if (found and not why and not w.endswith("વું") and not NATIVE_LETTERS.search(w)
                    and (max(map(len, gujarati_sounds(w))) > 3 or ENGLISH_LETTERS.search(w))
                    and english_words(w, english_names) and not english_words(w, english_common)):
                why = "name (English)"
            if found and not why and w.endswith(NAME_ENDINGS) and len(w) > 4:
                why = "name with an honorific"
            if found and not why and any(w.endswith(e) and syllables(w[:-len(e)]) >= 2 for e in PLACE_ENDINGS):
                why = "place"
            if why:
                out[w] = why
        return out

    # The names found so (and the pack's words it has names of) tell more names: those after and before them, and after
    # the words of the pack the names are after most (મુખ્યમંત્રી, ગૃહમંત્રી, બાબા: titles).
    seen_noise = judged(heads, context)
    name_words |= set(named) | {b for w, why in seen_noise.items() if why.startswith("name") for b in name_bases(w)}
    titles = {w for w in words if context["seen"].get(w, 0) >= TITLE_SEEN and w not in named and w not in seen_noise
              and context["before_name"].get(w, 0) >= TITLE_BEFORE * context["seen"][w]}
    # Surnames: those the pack glosses so, the names found in the corpus after a name or with an honorific, and the other
    # names but places and countries, those that are words too (પ્રેમ, સુદ) and the abbreviations (રૂ).
    surnames = {w for w, rows in entries.items() for _, senses in rows for sense in senses[:1]
                if any("surname" in g for g in sense.get("glosses", ()))}
    surnames |= {b for w, why in seen_noise.items() if w not in words and why in ("name after a name", "name with an honorific")
                 for b in name_bases(w)}
    places = {w for w in names for pos, senses in entries.get(w, ()) if pos == "name" for sense in senses[:1]
              for g in sense.get("glosses", ()) if PLACE.match(g) or "country" in g}
    places |= {w for w, why in list(noise.items()) + list(seen_noise.items()) if why == "place"}
    surnames |= name_words - set(words) - set(named) - NOT_WORDS - places
    context = corpus_context(download, spelling, wanted, name_words, pairs, titles=titles, grammar=grammar, raw=raw,
                             twins=twins, surnames=surnames)
    seen_noise = judged(heads, context)
    CONTEXT.clear()
    CONTEXT.update({k: v for k, v in context.items() if k != "around"}, honoured=honoured, named=named)
    noise.update(seen_noise)
    if seen_noise.keys() & words.keys():
        words = {w: ks for w, ks in words.items() if w not in seen_noise}
        scores, totals, forms, unexplained, _ = assign(words, table, names, counts, raw, spellings)
    left_out |= {w for w, why in seen_noise.items() if why.startswith(("name", "place"))}
    claimed = {f for name in left_out for f in name_forms(name) | set(name_bases(name))}
    induced = induce(unexplained, raw, claimed)
    noise.update(judged(set(induced) - heads, context))
    induced = {w: made for w, made in induced.items() if w not in noise and w not in NOISE_BY_HAND}
    # The words left out by hand are still words a word may be made of (અનુસૂચિત, મિલીમીટર).
    known = set(words) | set(induced) | NOISE_BY_HAND
    for word, made in sorted(induced.items()):
        if (not word.endswith("વું") and (sum(raw.get(f, 0) for f in made) < INDUCED_PLAIN or len(word) <= 3)
                and not plainly_word(word, raw, context, known)):
            noise[word] = "rare, no sign of a word"
            del induced[word]
    for word, made in induced.items():
        for form in sorted(made, key=lambda f: (-counts[f], f)):
            scores[word] += counts[form]
            totals[word] += raw[form]
            forms[word][form] = forms[word].get(form, 0.0) + counts[form]
    glosses = defaultdict(set)
    for w in words:
        for pos, senses in entries.get(w, ()):
            for sense in senses:
                for g in sense.get("glosses", ()):
                    glosses[w].update(gloss_phrases(g))

    def same_loan(word, target):
        """Whether [word], with a loan's open vowel, may be [target], without: a word the pack glosses as the loan, or as
        the English word it sounds as itself."""
        if not OPEN_VOWELS.search(word) or OPEN_VOWELS.search(target) or target not in words:
            return True
        english = english_words(word, english_common) | english_loose(word, english_common)
        return bool((english | english_words(target, english_common)) & glosses[target])

    fold_found(induced, scores, totals, forms, noise, left_out, raw, context["around"], same_loan)
    fold_loans(induced, scores, totals, forms, noise, english_common)
    drop_loans(words, induced, scores, entries, noise, english_common, context, raw)
    for word in noise:
        scores.pop(word, None)
    NOISE.clear()
    NOISE.update(noise)
    INDUCED.clear()
    INDUCED.update(w for w in induced if w in scores)

    ranked = sorted((w for w in scores if totals[w] >= LEAST_COUNT), key=lambda w: (-scores[w], w))[:size]
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        listed = sorted(forms[word], key=lambda f: (-forms[word][f], f))[:FORMS_LISTED]
        if word not in listed:
            listed = [word] + listed[:FORMS_LISTED - 1]
        lines.append(word + "\t" + " ".join(listed))
    return "\n".join(lines) + "\n", label


# The last build's words left out (word -> why), found in the corpus, and what the sentences showed, for looking into a build.
NOISE = {}
INDUCED = set()
CONTEXT = {}



# The checker's reading of a word the list lacks: the rules' forms of the list's words, built once per list.
_CHECKER = {}


@lru_cache(maxsize=1)
def _kinds():
    return lexicon()[0]


def name_forms(name):
    """A name's forms with the postpositions written on (રામનો, મીનાને, અમદાવાદમાં, સુરતથી), as a noun's."""
    forms = {name + t for t in CASE_TAILS} | {name + ("ે" if consonant_final(name) else "એ")}
    return with_short_i(forms)


def checker_word(token, words, ranks, names=frozenset()):
    """
    The list's word [token] is a form of by the rules, as a key of [words] (the checker's list: key -> (rank, word, forms)),
    the commonest when it may be several; "\\0name" when it is a case form of one of the course's [names]; or None.
    """
    for name in names:
        if not name.startswith("\u0000") and token.startswith(name) and token in name_forms(name):
            return "\u0000name"
    index = _CHECKER.get(id(words))
    if index is None:
        kinds = _kinds()
        index = {}
        for key, (rank, _, _) in words.items():
            # A word the corpus showed (induce), which the pack lacks, by its ending: a verb's -વું, else a noun's.
            ks = kinds.get(key) or ({"verb"} if key.endswith("વું") and len(key) >= 4 else {"noun"})
            for form in with_short_i(word_forms(key, ks, {}) | {key}):
                if form not in index or rank < index[form][0]:
                    index[form] = (rank, key)
        _CHECKER.clear()
        _CHECKER[id(words)] = index
    hit = index.get(token)
    return hit[1] if hit else None
