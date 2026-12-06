#!/usr/bin/env python3
"""
Builds a word frequency list for the app: the most common words of a language, as dictionary
words ("dizer"), each with the forms counted for it ("diz", "disse", ...).

Word counts come from the first source that has the language (for Korean, the second and third
blended, counted as whole words that are cut into a word and its particles as the reader cuts them):

  1. wordfreq (pip install wordfreq), a blend of subtitles, Wikipedia, books, news and web text
  2. FrequencyWords (hermitdave/FrequencyWords), counts from OpenSubtitles 2018
  3. the Leipzig Corpora Collection, counts from a news or Wikipedia corpus
  4. the language's Wikipedia, counted from its articles dump (for languages none of the others has)

Ancient Greek, which none of them has, is the New Testament: each word of the SBLGNT as MorphGNT gives its lemma by hand
(build_greek).

For Irish, Welsh, Georgian and Yiddish, whose sources are all Wikipedia or news, everyday sentences (Tatoeba's and Common
Voice's) are blended in too, and for Armenian, whose news and Wikipedia leave kitchen and family words far down,
Tatoeba's; weighted by SOURCE_WEIGHTS.

--source forces one of them. The counts are of word forms (in Arabic and Hebrew, of the words left by cutting off
the letters written onto their front, as the reader cuts them); each form is credited to the dictionary
words it is a form of, using the forms table of the language's offline dictionary pack
(dictionaries/<code>-en.sqlite, made by tools/build_dictionary.py; for Arabic, the tagged forms of
the wty dictionary the pack is made from), or for a form the pack does not have, the simplemma lemmatizer (pip install simplemma), whose names are capitalised and left out. A form that is also a word in
its own right ("casa", the noun, and a form of "casar") keeps its count unless the other word is
more common than the form itself ("era" goes to "ser"); a form of several words ("foi", of "ir"
and "ser") is shared between them by how common they are. Forms that are not in the dictionary
(names, foreign words, numbers) and words that are only names, letters or affixes are left out.

The output is a text file with one word per line, most common first:

  # source: wordfreq 3.1 (CC BY-SA 4.0)
  dizer<TAB>diz disse dizer dizendo ...

The word is written as the dictionary writes it ("Haus" in German); its forms are lowercase.

Usage: python3 tools/build_frequency_list.py --language pt|all [--source wordfreq|frequencywords|leipzig]
       [--size 10000] [--out FILE]
"""
import argparse
import html
import io
import json
import math
import re
import os
import sqlite3
import sys
import subprocess
import tarfile
import unicodedata
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dictionary import to_serbian_cyrillic  # noqa: E402
import frequency_kannada  # noqa: E402
import frequency_bengali  # noqa: E402
import frequency_gujarati  # noqa: E402
import frequency_sinhala  # noqa: E402
import frequency_marathi  # noqa: E402
import frequency_swahili  # noqa: E402
import frequency_tamil  # noqa: E402
import frequency_telugu  # noqa: E402
import frequency_nepali  # noqa: E402
import frequency_hausa  # noqa: E402
import frequency_zulu  # noqa: E402
import frequency_amharic  # noqa: E402
import frequency_somali  # noqa: E402
import frequency_yoruba  # noqa: E402
import frequency_yiddish  # noqa: E402
import frequency_latvian  # noqa: E402
import frequency_belarusian  # noqa: E402
import frequency_levantine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICTIONARIES = os.path.join(ROOT, "dictionaries")
CACHE = os.path.join(DICTIONARIES, "frequency-sources")
OUT_DIR = os.path.join(ROOT, "feature", "frequency", "src", "commonMain", "composeResources", "files", "frequency")

# The languages the app teaches, by the codes it files them under.
LANGUAGES = [
    "be", "bg", "ca", "cs", "da", "de", "el", "en", "es", "et", "fi", "fr", "gl", "hr", "hu", "is",
    "it", "la", "lt", "lv", "mk", "nl", "no", "pl", "pt", "ro", "ru", "sk", "sl", "sr", "sv", "tr",
    "uk", "ga", "cy", "gv", "mt", "tl", "hy", "ka", "sq", "eo", "eu", "gd", "kw", "haw", "bs",
    "id", "mn", "vi", "br", "tok", "sga", "grc", "ar", "arz", "he", "fa", "yi", "aii", "hi", "kn", "bn",
    "az",
    "th", "lo", "km", "zh", "yue", "ja", "ko", "ms", "af", "sw", "kk", "ur", "ta", "pa", "te", "ne", "ps", "gu", "ha", "mr", "am", "uz", "my",
    "si",
    "zu",
    "so",
    "yo",
    "apc",
]

# wordfreq's code where it differs from the app's. wordfreq also answers for a language it lacks
# with its nearest one (Russian for Belarusian, Serbo-Croatian for Croatian), which is not wanted.
WORDFREQ_CODES = {"no": "nb", "tl": "fil"}

# Per language: the FrequencyWords folder and the Leipzig corpora to fall back on. Croatian and
# Serbian, which wordfreq only has together, Estonian and Galician come from FrequencyWords;
# Belarusian and Latin, which neither of the others has, from Leipzig.
FALLBACKS = {
    "pt": {"frequencywords": "pt_br", "leipzig": ["por_news_2020_100K"]},
    "be": {"leipzig": ["bel_news_2020_100K", "bel_newscrawl_2017_300K", "bel_wikipedia_2021_300K"]},
    "et": {"leipzig": ["est_news_2020_300K"]},
    "la": {"leipzig": ["lat_wikipedia_2021_100K"]},
    "lt": {"leipzig": ["lit_news_2020_300K"]},
    "lv": {"leipzig": ["lav_news_2020_300K", "lav_newscrawl_2016_1M", "lav-lv_web_2015_1M"]},
    "cy": {"leipzig": ["cym_wikipedia_2021_100K"]},
    "br": {"leipzig": ["bre_wikipedia_2021_100K"]},
    "yi": {"leipzig": ["yid_wikipedia_2021_30K"]},
    "arz": {"leipzig": ["arz_wikipedia_2021_100K"]},
    "kn": {"leipzig": ["kan_wikipedia_2021_300K"]},
    "az": {"leipzig": ["aze_newscrawl_2013_1M"], "wikipedia_sentences": ["aze_wikipedia_2021_1M"]},
    "te": {"leipzig": ["tel_news_2020_100K", "tel_newscrawl_2011_300K"], "wikipedia_sentences": ["tel_wikipedia_2021_300K"]},
    "th": {"leipzig": ["tha_news_2020_30K", "tha_wikipedia_2021_10K"]},
    "ga": {"leipzig": ["gle_wikipedia_2021_30K"]},
    "gv": {"leipzig": ["glv_wikipedia_2021_10K"]},
    "mt": {"leipzig": ["mlt_wikipedia_2021_30K", "mlt_news_2020_30K"], "maltese_web": ["mlt_web_2012_300K"]},
    "mn": {"leipzig": ["mon_wikipedia_2021_100K", "mon_news_2020_100K"]},
    "tl": {"leipzig": ["tgl_wikipedia_2021_100K", "tgl_news_2020_30K"]},
    "hy": {"leipzig": ["hye_news_2020_30K"], "wikipedia_sentences": ["hye_wikipedia_2021_1M"]},
    "ka": {"leipzig": ["kat_wikipedia_2021_300K", "kat_news_2020_100K"]},
    "sq": {"leipzig": ["sqi_news_2019_1M", "sqi_news_2020_1M"]},
    "eu": {"leipzig": ["eus_wikipedia_2021_300K", "eus_news_2020_30K"]},
    "eo": {"leipzig": ["epo_newscrawl_2017_1M"]},
    "vi": {"leipzig": ["vie_news_2022_1M", "vie-vn_web_2015_1M"]},
    "kk": {"leipzig": ["kaz_newscrawl_2016_1M", "kaz_news_2020_30K"], "wikipedia_sentences": ["kaz_wikipedia_2021_300K"]},
    "ko": {"leipzig": ["kor_news_2019_1M"]},
    "ms": {"leipzig": ["msa-my_web_2013_1M"]},
    "af": {"leipzig": ["afr_news_2016_300K", "afr_news_2017_300K", "afr-za_web_2015_1M"],
           "wikipedia_sentences": ["afr_wikipedia_2021_300K"], "frequencywords": "af"},
    "ur": {"leipzig": ["urd_newscrawl_2016_1M", "urd_wikipedia_2021_300K"]},
    "pa": {"leipzig": ["pan_wikipedia_2021_300K", "pan-in_web_2015_100K"]},
    "ps": {"leipzig": ["pus_news_2020_100K", "pus_newscrawl_2011_100K"], "wikipedia_sentences": ["pus_wikipedia_2021_30K"]},
    "mr": {"leipzig": ["mar_newscrawl_2016_1M", "mar_news_2020_300K", "mar_news_2019_100K"],
           "wikipedia_sentences": ["mar_wikipedia_2021_300K"]},
}

# Languages written without spaces: a corpus's runs of letters are cut into words as the app's
# parser cuts them, the longest the dictionary knows first; wordfreq's own lists are cut already.
SEGMENTED = {"zh", "yue", "ja", "th", "lo", "km"}
# Of these, the ones whose letters no word covers make one word together, as in the app.
JOIN_UNKNOWN = {"th", "lo", "km", "my"}

# Korean is counted from whole space-separated words, cut into a word and its particles as the reader
# cuts them (korean_pieces); wordfreq's Korean is counted in morpheme pieces, which no reader shows.
SOURCE_ORDER = {"ko": ["frequencywords", "leipzig"]}
# Romanian is counted from web text and subtitles alone, as its list was first: Wikipedia's adds the words of its
# own pages ("licențiere", "demografie") to the first thousand.
SOURCE_ORDER["ro"] = ["wordfreq", "frequencywords"]
# So is Slovak, whose courses were written against that list.
SOURCE_ORDER["sk"] = ["wordfreq", "frequencywords"]
# And Bulgarian, whose list was first built from them.
SOURCE_ORDER["bg"] = ["wordfreq", "frequencywords"]
# And Slovene, whose shipped list was.
SOURCE_ORDER["sl"] = ["wordfreq", "frequencywords"]
# And Icelandic, whose shipped list was.
SOURCE_ORDER["is"] = ["wordfreq", "frequencywords"]
# And Persian: its Wikipedia, much of it pages on villages and asteroids, adds their words ("دهستان", "سیارک",
# "سرشماری") and its headings' ("منبع", "پیوند", "وابسته") to the first thousand.
SOURCE_ORDER["fa"] = ["wordfreq", "frequencywords"]
# Kannada is counted from its Wikipedia alone, which neither wordfreq nor FrequencyWords has (frequency_kannada).
SOURCE_ORDER["kn"] = ["leipzig"]
# Telugu is counted from subtitles, news and Wikipedia (frequency_telugu): wordfreq has no Telugu. The subtitles are 120,000 words
# of everyday talk, which the news and Wikipedia lack (నేను, మీరు, ధన్యవాదాలు); Wikipedia, much of it village pages, is weighed
# least.
SOURCE_ORDER["te"] = ["frequencywords", "leipzig", "wikipedia_sentences"]
# Languages whose sources are all blended, however many forms the first has.
BLEND = {"ko"}
# Galician is counted from subtitles alone, as its list was first built (wordfreq has no Galician, and the Wikipedia
# dump blended in after FrequencyWords would add encyclopaedic words).
SOURCE_ORDER["gl"] = ["frequencywords"]
# Esperanto is counted from subtitles and news alone: its Wikipedia, much of it pages made by bots, adds their words
# ("municipo", "kantono", "asteroido") and its headings' ("ligilo", "referenco") to the first thousand.
SOURCE_ORDER["eo"] = ["frequencywords", "leipzig"]
# Vietnamese is counted from subtitles and, at 30% of the blend, news and web text: subtitles alone left the written
# language's syllables far down (doanh 1309, triển 1051, chợ 1749) and some of the dictionary's out of the list; half and
# half put doanh, nghiệp and triển in the first 250.
SOURCE_ORDER["vi"] = ["frequencywords", "leipzig"]
# Lithuanian is counted from web text, subtitles and news, as its shipped list was, which its courses are pinned to.
SOURCE_ORDER["lt"] = ["wordfreq", "frequencywords", "leipzig"]
# Latvian is counted from web text, subtitles, news and web pages (Leipzig's news of 2020 and 2016 and its web crawl, 2.3
# million sentences), which bring its rarer words in: its Wikipedia would add its pages' words (iedzīvotājs, novads).
SOURCE_ORDER["lv"] = ["wordfreq", "frequencywords", "leipzig"]
# Of each source, the forms counted (by default the commonest 200,000): all of Latvian's (its Leipzig corpora have 1.1
# million), as its words have many forms each and its rarer words' are spread thin.
SOURCE_FORMS = {"lv": 2_000_000}
# Irish has only Wikipedia (its articles, and Leipzig's sentences from them), where everyday words rank far down (cad
# 1193, inné 6336) and the words of its pages' headings high (tagairt, nasc); everyday sentences are blended in.
SOURCE_ORDER["ga"] = ["leipzig", "wikipedia", "everyday"]
# Each source's weight in the blend, where they are not weighted alike. The Irish everyday sentences are 21,000 words
# against Wikipedia's 11 million: at a quarter of the blend a word they have 25 times (inné, amárach, conas) comes to
# about the 250th, one they have 6 times (anocht) to about the 1000th, one they have 3 times to about the 3000th, and one
# they have once not at all (EVERYDAY_DISCOUNT), while Wikipedia's words keep three quarters of their weight.
SOURCE_WEIGHTS = {"ga": {"leipzig": 0.375, "wikipedia": 0.375, "everyday": 0.25}}
# Welsh has only Leipzig's sentences from its Wikipedia (ci 937, diolch 1821, coffi 2280, no dw or wyt at all, and the
# words of its bots' species pages high: deulu'r, rhywogaeth, perthyn). Its everyday sentences are 160,000 words: at 35%
# of the blend a word they have 10 times (coffi) comes to about the 1000th. Common Voice's covost is a million more, of
# mixed sentences (fiction and news as well as encyclopaedic ones) that steady the words below that.
SOURCE_ORDER["cy"] = ["leipzig", "everyday_mixed", "everyday"]
BLEND.add("cy")
SOURCE_WEIGHTS["cy"] = {"leipzig": 0.4, "everyday_mixed": 0.25, "everyday": 0.35}
# Breton is counted from its Wikipedia: Leipzig's 100,000 sentences (1.8 million words), as its list was first built, and the
# articles (15 million), without which every word past the 8,500th was written once and the list's last thousand was the pack's
# words in the order of the alphabet. Its subtitles are 7,000 forms.
SOURCE_ORDER["br"] = ["leipzig", "breton_wikipedia"]
BLEND.add("br")
SOURCE_WEIGHTS["br"] = {"leipzig": 0.3, "breton_wikipedia": 0.7}
# Georgian is counted from news and Wikipedia alone: FrequencyWords' ka file is Bulgarian subtitles, misdecoded into
# Georgian letters (ეა is да, თმა is има, ნალთ is нали), which put თმა "hair" 24th and ნალი "horseshoe" 140th.
# Everyday words ranked far down in them (შენ 1823, ჭამს 3198, გამარჯობა 4639), so everyday sentences are blended in
# as in Irish: 32,000 words of them at a quarter of the blend put შენ 15th, ჭამს about the 200th, მადლობა the 700th.
SOURCE_ORDER["ka"] = ["leipzig", "wikipedia", "everyday"]
BLEND.add("ka")
SOURCE_WEIGHTS["ka"] = {"leipzig": 0.375, "wikipedia": 0.375, "everyday": 0.25}
# Khmer: its Wikipedia and its subtitles (build_khmer), the everyday words of the one weighed as the other's.
SOURCE_WEIGHTS["km"] = {"wikipedia": 0.5, "opensubtitles": 0.5}
# Burmese too (build_burmese): its Wikipedia and its subtitles, their Unicode lines only.
SOURCE_WEIGHTS["my"] = {"wikipedia": 0.5, "opensubtitles": 0.5}
# Hindi is counted from web text and subtitles: its Wikipedia adds the words of its pages (politics, districts, census
# terms) to the first thousand, where wordfreq's short list alone has fewer than 9,000 words.
SOURCE_ORDER["hi"] = ["wordfreq", "frequencywords"]
# Armenian's Wikipedia is 30 times its news and its subtitles 600 times smaller than that, one drama's worth. Counted alike
# they put the words of the asteroid and village pages (աստերոիդ, խտություն) and the drama's (դայակ, դաշույն) in the first
# thousand. News leads; Wikipedia is counted from Leipzig's sentences, each once (LEIPZIG_DEDUPED); and a word's subtitle
# count is taken at its square root (SOURCE_ROOTED), so what one film repeats weighs little. That left everyday words far
# down (հաց 2429, կատու 1429, ավտոբուս 2598, սուրճ 4583): Tatoeba's 52,000 sentences (EVERYDAY) are a fifth of the blend,
# which brings them to about the 1000th (հաց 1084, կատու 569, ավտոբուս 1327, սուրճ 1061).
SOURCE_ORDER["hy"] = ["leipzig", "wikipedia_sentences", "frequencywords", "everyday"]
SOURCE_WEIGHTS["hy"] = {"leipzig": 0.5, "wikipedia_sentences": 0.3, "frequencywords": 0.2, "everyday": 0.25}
SOURCE_ROOTED = {"hy": {"frequencywords"}}
BLEND.add("vi")
SOURCE_WEIGHTS["vi"] = {"frequencywords": 0.7, "leipzig": 0.3}
BLEND.add("te")
SOURCE_WEIGHTS["te"] = {"frequencywords": 0.25, "leipzig": 0.55, "wikipedia_sentences": 0.2}
# Albanian is counted from subtitles and news (wordfreq has no Albanian). The subtitles alone left a quarter of the pack's
# words that text has uncounted (shqiptar, qytetar, kërkesë, rritje); the news, at a tenth of the blend, counts them without
# bringing its politics (opozitë, kuvend, prokuror) into the first thousand over kitchen and family words, as half did.
SOURCE_ORDER["sq"] = ["frequencywords", "leipzig"]
BLEND.add("sq")
# Past the first 5,000 words the subtitles count each word 2 to 5 times, so one stray form (Vora, Goci, irish) outranked words
# the news write a hundred times (vranët, cungoj, monografi): at three tenths the news rank those first. The list's first
# 4,900 words are pinned with their courses, so the weights only order what comes after them.
SOURCE_WEIGHTS["sq"] = {"frequencywords": 0.7, "leipzig": 0.3}
# Yiddish has no subtitles or news: Leipzig's 30,000 sentences of its Wikipedia alone left a list of 2,800 words. Its articles
# are counted too, and Tatoeba's 27,000 sentences (150,000 words, YIVO spelling, everyday talk) are a third of the blend.
SOURCE_ORDER["yi"] = ["leipzig", "wikipedia", "everyday"]
BLEND.add("yi")
SOURCE_WEIGHTS["yi"] = {"leipzig": 0.3, "wikipedia": 0.4, "everyday": 0.3}
# Urdu is counted from wordfreq's short list (23,000 forms), subtitles and Leipzig's news and Wikipedia sentences.
SOURCE_ORDER["ur"] = ["wordfreq", "frequencywords", "leipzig"]
# Maltese is counted from Leipzig's sentences, cut as the reader cuts them (maltese_counts): its news and Wikipedia, 60,000
# sentences, gave a list of 4,700 words; its web text (blogs, forums, parishes, local councils), 300,000 more, is blended in
# at half the weight, which takes the list towards the 10,000 the dictionary has. The Maltese Wikipedia's articles, at a tenth,
# add the words of nature, places and crafts the two lack (xitwa, muntanja, wiżgħa): 6,000 words become 6,560.
SOURCE_ORDER["mt"] = ["maltese", "maltese_web", "maltese_wikipedia"]
BLEND.add("mt")
SOURCE_WEIGHTS["mt"] = {"maltese": 0.45, "maltese_web": 0.45, "maltese_wikipedia": 0.1}
# Malay is counted from web text, subtitles and Malaysian web pages (Leipzig's crawl of .my sites, a million sentences):
# its Wikipedia would add its pages' words, and Leipzig's news crawls mix in Indonesian.
SOURCE_ORDER["ms"] = ["wordfreq", "frequencywords", "leipzig"]
# Punjabi, which neither wordfreq nor FrequencyWords has, is counted from Leipzig's sentences of its Wikipedia and of
# Indian web pages.
SOURCE_ORDER["pa"] = ["leipzig"]
# Kazakh has no wordfreq list: it is counted from Leipzig's news (a million sentences of 2016, most from Azattyq, and 30,000
# of 2020) and, at a fifth of the blend, its Wikipedia's sentences, each sentence once; its subtitles (FrequencyWords, 14,000
# words) are a tenth, which brings the words of talk up (сен, саған, рахмет).
SOURCE_ORDER["kk"] = ["leipzig", "wikipedia_sentences", "frequencywords"]
BLEND.add("kk")
SOURCE_WEIGHTS["kk"] = {"leipzig": 0.7, "wikipedia_sentences": 0.2, "frequencywords": 0.1}
# Azerbaijani has neither wordfreq nor FrequencyWords: it is counted from Leipzig's news and OPUS's subtitles, half and half.
SOURCE_ORDER["az"] = ["leipzig", "subtitles", "wikipedia_sentences"]
BLEND.add("az")
SOURCE_WEIGHTS["az"] = {"leipzig": 0.45, "subtitles": 0.45, "wikipedia_sentences": 0.1}
SOURCE_FORMS["az"] = 2_000_000
# Afrikaans has no wordfreq list: it is counted from Leipzig's news and web text (1.6 million sentences), its Wikipedia's
# sentences and the subtitles, whose 18,000 forms bring in the spoken words.
SOURCE_ORDER["af"] = ["leipzig", "wikipedia_sentences", "frequencywords"]
BLEND.add("af")
SOURCE_WEIGHTS["af"] = {"leipzig": 0.5, "wikipedia_sentences": 0.2, "frequencywords": 0.3}
# Tamil is counted from web text, subtitles and news (frequency_tamil): its Wikipedia would add its pages' words. The subtitles,
# 19,000 forms much of them spoken Tamil, weigh less than the others.
SOURCE_ORDER["ta"] = ["wordfreq", "frequencywords", "leipzig"]
FALLBACKS["ta"] = {"leipzig": ["tam_newscrawl_2011_1M", "tam_news_2019_100K", "tam_news_2020_100K"]}
BLEND.add("ta")
SOURCE_WEIGHTS["ta"] = {"wordfreq": 0.4, "frequencywords": 0.2, "leipzig": 0.4}
# Pashto has neither wordfreq nor subtitles: it is counted from Leipzig's news (200,000 sentences of 2011 and 2020) and, at a
# fifth of the blend, its Wikipedia's sentences.
SOURCE_ORDER["ps"] = ["leipzig", "wikipedia_sentences"]
BLEND.add("ps")
SOURCE_WEIGHTS["ps"] = {"leipzig": 0.8, "wikipedia_sentences": 0.2}
# Marathi has neither wordfreq nor FrequencyWords (OPUS's few subtitles have their vowel signs lost): it is counted from Leipzig's
# news and its Wikipedia's sentences (frequency_marathi, which weighs them).
SOURCE_ORDER["mr"] = ["leipzig", "wikipedia_sentences"]
BLEND.add("mr")
# Uzbek has neither wordfreq nor FrequencyWords, and OPUS's subtitles are a few hundred lines: it is counted from CC-100's web
# text (44 million words), Leipzig's news (800,000 words in the Latin alphabet) and, at a tenth, Leipzig's Wikipedia sentences,
# each read as the reader reads them (frequency_uzbek).
SOURCE_ORDER["uz"] = ["uzbek_web", "uzbek_news", "uzbek_wikipedia"]
BLEND.add("uz")
SOURCE_WEIGHTS["uz"] = {"uzbek_web": 0.6, "uzbek_news": 0.3, "uzbek_wikipedia": 0.1}
SOURCE_FORMS["uz"] = 2_000_000

# The gloss language of the pack whose forms group a language's words, where English's is small.
DICTIONARY_TARGETS = {"br": "fr"}
# The pack whose forms group a language's words, where its own is worse: the Bosnian pack files ijekavian and
# ekavian words as forms of each other (lijepo of lepo, kat of kad); the Croatian one, from the same entries, does not.
DICTIONARY_SOURCES = {"bs": "hr"}

# Wikipedia editions by the app's code where they differ.
WIKIPEDIAS = {"yue": "zh_yue"}

# A first source with fewer word forms than this (wordfreq keeps only its short list for some
# languages) is blended with every other source that has the language.
ENOUGH_FORMS = 100_000

SOURCE_LICENCES = {
    "morphgnt": "CC BY-SA 3.0; text SBLGNT",
    "wikipedia": "CC BY-SA 4.0",
    "wordfreq": "CC BY-SA 4.0",
    "frequencywords": "CC BY-SA 4.0",
    "leipzig": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "wikipedia_sentences": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "maltese": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "maltese_web": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "maltese_wikipedia": "CC BY-SA 4.0",
    "everyday": "Tatoeba CC BY 2.0 FR, Common Voice CC0 1.0",
    "everyday_mixed": "CC0 1.0",
    "opensubtitles": "terms at https://opus.nlpl.eu/OpenSubtitles/corpus/version/OpenSubtitles",
    "subtitles": "OpenSubtitles via OPUS",
    "uzbek_news": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "uzbek_wikipedia": "terms at https://wortschatz.uni-leipzig.de/en/download",
    "uzbek_web": "CC-100, Common Crawl terms of use",
}
# A source's licence where a language takes only some of it: Armenian's everyday sentences are Tatoeba's alone.
SOURCE_LICENCES[("hy", "everyday")] = "Tatoeba CC BY 2.0 FR"
SOURCE_LICENCES[("yi", "everyday")] = "Tatoeba CC BY 2.0 FR"

# Languages that capitalise their nouns, so a capitalised entry is not taken for a name.
CAPITALISED_NOUNS = {"de"}

# simplemma's code where it differs from the app's; it has no Belarusian.
SIMPLEMMA_CODES = {"hr": "hbs", "sr": "hbs", "bs": "hbs", "no": "nb"}

# Parts of speech a frequency list shows; names, letters, affixes and set phrases are left out.
WORD_POS = {"noun", "adj", "verb", "adv", "pron", "prep", "num", "conj", "det", "article", "intj", "contraction", "particle", "adnominal"}

# Per-language corrections, reviewed by hand.
from frequency_fixes import ARABIC_CUT, ARABIC_WHOLE, DISPLAY, EXCLUDE, KOREAN_APART, KOREAN_CUT, KOREAN_STEMS, KOREAN_WHOLE, OVERRIDES, REFILE, SLOVAK_NEGATIVE_VERBS  # noqa: E402
import frequency_persian  # noqa: E402
import frequency_urdu  # noqa: E402
OVERRIDES["ur"] = frequency_urdu.OVERRIDES
EXCLUDE["ur"] = frequency_urdu.EXCLUDE
import frequency_pashto  # noqa: E402
OVERRIDES["ps"] = frequency_pashto.OVERRIDES
EXCLUDE["ps"] = frequency_pashto.EXCLUDE
DISPLAY["ps"] = frequency_pashto.DISPLAY
import frequency_mongolian  # noqa: E402
import frequency_lao  # noqa: E402
import frequency_km  # noqa: E402
import frequency_burmese  # noqa: E402
import frequency_kazakh  # noqa: E402
import frequency_uzbek  # noqa: E402
import frequency_azerbaijani  # noqa: E402

OVERRIDES["uz"] = frequency_uzbek.OVERRIDES
EXCLUDE["uz"] = frequency_uzbek.EXCLUDE

OVERRIDES["fa"] = frequency_persian.PERSIAN_OVERRIDES
EXCLUDE["fa"] = frequency_persian.PERSIAN_EXCLUDE
import frequency_cornish  # noqa: E402
import frequency_breton  # noqa: E402
import frequency_manx  # noqa: E402

OVERRIDES["br"].update({form: [word] for form, word in frequency_breton.WORDS.items()})
OVERRIDES["kw"] = frequency_cornish.CORNISH_OVERRIDES
EXCLUDE["kw"] = frequency_cornish.CORNISH_EXCLUDE
OVERRIDES["mn"] = frequency_mongolian.MONGOLIAN_OVERRIDES
EXCLUDE["mn"] = frequency_mongolian.MONGOLIAN_EXCLUDE
EXCLUDE["km"] = frequency_km.KHMER_EXCLUDE
EXCLUDE["my"] = frequency_burmese.EXCLUDE
OVERRIDES["kk"] = frequency_kazakh.KAZAKH_OVERRIDES
from frequency_fixes import HEBREW_CUT, HEBREW_WHOLE  # noqa: E402
import frequency_albanian  # noqa: E402
import frequency_punjabi  # noqa: E402
import frequency_maltese  # noqa: E402
import frequency_malay  # noqa: E402

OVERRIDES["pa"] = frequency_punjabi.OVERRIDES
EXCLUDE["pa"] = frequency_punjabi.EXCLUDE
import frequency_afrikaans  # noqa: E402

OVERRIDES["af"] = frequency_afrikaans.OVERRIDES
EXCLUDE["af"] = frequency_afrikaans.EXCLUDE

OVERRIDES["sq"] = frequency_albanian.OVERRIDES
EXCLUDE["sq"] = frequency_albanian.EXCLUDE
DISPLAY["sq"] = frequency_albanian.DISPLAY
from frequency_fixes import YIDDISH_STANDARD, YIDDISH_UNPOINTED  # noqa: E402

# How common another word must be, against the form itself, to take a form that is also a word:
# a more common word ("era" to "ser"), or a less common one of a kind that inflects for
# gender and number ("todos" to "todo", "nova" to "novo").
TAKEOVER = 1.0
INFLECTED_KINDS = {"adj", "pron", "det", "article", "num"}
INFLECTED_TAKEOVER = 0.2
# A form the dictionary ties to more words than this is a helper word copied into their
# inflection tables (German "haben" in every verb's perfect, "ein" in every separable verb's)
# rather than a form of any of them, and is counted as itself.
MAX_LEMMAS_PER_FORM = 6
# Forms considered per word, most common first; the app matches saved words against them.
FORMS_PER_WORD = 40
# Where a word has more: a Welsh word has its mutations and contractions as well (fod, mae'n, sy'n, i'r);
# a Persian verb has its spoken forms as well (میرم, میخوام, میتونی); a Mongolian word its cases, each with the reflexive
# possessive, in the singular and plural (гэр, гэрт, гэртээ, гэрүүдэд), and a verb its tenses, participles and converbs; a
# Basque word its stacked case endings and its verbs' auxiliaries (etxekoekin, zaizkizu, dezakezuela).
FORMS_PER_WORD_OF = {"cy": 120, "fa": 150, "mn": 150, "eu": 1000}
# A Kazakh word's endings stack as a Mongolian one's do (кітаптарымызда, айтылмаған).
FORMS_PER_WORD_OF["kk"] = 150
# And an Uzbek one's (kitoblarimizda, borganimizni), all of those counted: the list has a word's core paradigm besides
# (frequency_uzbek.with_paradigms), and the forms texts have past it are as regular.
FORMS_PER_WORD_OF["uz"] = 5000
# A Punjabi verb has its forms spelled with and without addak, nukta and a subjoined ਹ (ਲੱਗਦਾ, ਲਗਦਾ; ਪੜ੍ਹਨ, ਪੜ੍ਹਣ).
FORMS_PER_WORD_OF["pa"] = 100
# An Azerbaijani word's endings stack too (gəldiyini, gələcəyini, gəlməyi beside gəldi): its regular forms are counted
# (frequency_azerbaijani).
FORMS_PER_WORD_OF["az"] = 100


# Languages whose words are written in Chinese characters or kana.
CJK = {"zh", "yue", "ja"}

# OpenCC's tables, as the app bundles them.
OPENCC = os.path.join(ROOT, "core", "ui", "src", "commonMain", "composeResources", "files", "opencc")
_opencc = {}


def _opencc_table(name):
    if name not in _opencc:
        table = {}
        with open(os.path.join(OPENCC, name), encoding="utf-8") as f:
            for line in f:
                key, _, values = line.rstrip("\n").partition("\t")
                if key and values:
                    table[key] = values.split(" ")[0]
        _opencc[name] = (table, max(map(len, table)))
    return _opencc[name]


def to_traditional(text):
    """[text] in traditional characters as Taiwan writes them (OpenCC's s2tw), each character's usual spelling first."""
    for stage in (("STPhrases.txt", "STCharacters.txt"), ("TWVariantsPhrases.txt", "TWVariants.txt")):
        tables = [_opencc_table(name) for name in stage]
        out, i = [], 0
        while i < len(text):
            for table, longest in tables:
                match = next((text[i:i + n] for n in range(min(longest, len(text) - i), 0, -1) if text[i:i + n] in table), None)
                if match:
                    out.append(table[match])
                    i += len(match)
                    break
            else:
                out.append(text[i])
                i += 1
        text = "".join(out)
    return text


def is_cjk(c):
    return "\u3040" <= c <= "\u30ff" or "\u3400" <= c <= "\u9fff" or "\uf900" <= c <= "\ufaff" or ord(c) >= 0x20000


# The godan endings by the stem's last kana: masu stems in the i row (出し → 出す), and the te and
# ta stems (知っ → 知る, 読ん → 読む, 書い → 書く).
GODAN = {"い": "う", "き": "く", "ぎ": "ぐ", "し": "す", "ち": "つ", "に": "ぬ", "び": "ぶ", "み": "む", "り": "る"}
TE_STEMS = {"っ": "うつる", "ん": "むぶぬ", "い": "くぐ"}
# How common a verb must be, against its stem, to take the stem's count: else a rare verb that only
# looks like the stem (同じる for 同じ) would.
JA_STEM_SHARE = 0.02
# The readings the dictionary's entries give each Japanese word, and the spellings left with no word
# by the related-kanji rule; filled by load_dictionary.
JA_READINGS = {}
JA_ORPHANS = set()
# The Slovene forms the pack files under a name (maja of Maj); see load_dictionary.
SLOVENE_NAMED = set()
# The kinds of word no Slovene verb's present form is taken from (meni of jaz, laže of lahko); see slovene_present.
SLOVENE_LITTLE = {"pron", "conj", "prep", "adv", "particle", "det", "num", "intj"}


def ja_stem_words(form):
    """The verbs and adjectives a stem the dictionary lacks may be of: 帰っ → 帰る, 飲ん → 飲む, 良かっ → 良い."""
    words = [form + "る"]
    if form.endswith("かっ"):
        words.append(form[:-2] + "い")
    words += [form[:-1] + end for end in TE_STEMS.get(form[-1:], "") + GODAN.get(form[-1:], "")]
    if form.endswith("行っ"):
        words.append(form[:-1] + "く")
    return words


def verb_stem_of(form, verb):
    """Whether [form] is a stem of [verb]: 食べ of 食べる, 出し of 出す, 知っ of 知る."""
    if verb == form + "る":
        return True
    if len(form) < 2 or verb[:-1] != form[:-1]:
        return False
    return verb[-1:] == GODAN.get(form[-1]) or verb[-1:] in TE_STEMS.get(form[-1], "")


def is_kana(word):
    """Whether [word] is written in kana alone."""
    return bool(word) and all("\u3040" <= c <= "\u30ff" for c in word)


def kanji_stem(word):
    """The word without the hiragana that end it (食べる → 食, 出し → 出), or empty for a word of kana alone."""
    stem = word.rstrip("".join(chr(c) for c in range(0x3041, 0x3097)))
    return stem if any(is_cjk(c) and not "\u3040" <= c <= "\u30ff" for c in stem) else ""


# Korean particles, as the reader cuts them off a word (KoreanParser.kt in core/domain/.../parse; keep
# the two the same): each with the sound it follows, "C" a final consonant, "V" a vowel, "R" a vowel or
# ㄹ, "K" a consonant but ㄹ, "" any, and its place in a stack (집에도 is 집 + 에 + 도): the plural 들
# first, then particles of place, manner and company (two may stack: 에서부터), then 도, 은/는 and their
# kind, then the case endings 이/가, 을/를, 의. 당 "per" is among the second, right after a counter only
# (시간당, 개당; 부당 "unjust" is no 부 + 당), and so are 쯤 "about", 씩 "each", 째 and 짜리 (세 시쯤에, 두 개씩,
# 사흘째, 천 원짜리), and 에다 "onto" (벽에다가). 엔, 에선, 에겐 and 한텐 are 에, 에서, 에게 and 한테 with 는 (이번엔, 집에선).
KOREAN_PARTICLES = [
    ("들", "", 0),
    ("에", "", 1), ("에서", "", 1), ("에게", "", 1), ("에게서", "", 1), ("한테", "", 1), ("한테서", "", 1),
    ("에다", "", 1), ("에다가", "", 1), ("께", "", 1), ("께서", "", 1), ("로", "R", 1), ("으로", "K", 1), ("로서", "R", 1), ("으로서", "K", 1),
    ("로써", "R", 1), ("으로써", "K", 1), ("와", "V", 1), ("과", "C", 1), ("하고", "", 1), ("랑", "V", 1),
    ("이랑", "C", 1), ("처럼", "", 1), ("보다", "", 1), ("까지", "", 1), ("부터", "", 1), ("마다", "", 1),
    ("만큼", "", 1), ("대로", "", 1), ("만", "", 1), ("밖에", "", 1), ("뿐", "", 1), ("조차", "", 1), ("마저", "", 1),
    ("당", "", 1), ("쯤", "", 1), ("씩", "", 1), ("째", "", 1), ("짜리", "", 1),
    ("엔", "", 2), ("에선", "", 2), ("에겐", "", 2), ("한텐", "", 2), ("도", "", 2), ("은", "C", 2), ("는", "V", 2), ("이나", "C", 2), ("나", "V", 2), ("이라도", "C", 2), ("라도", "V", 2),
    ("이든", "C", 2), ("든", "V", 2), ("이든지", "C", 2), ("든지", "V", 2),
    ("이", "C", 3), ("가", "V", 3), ("을", "C", 3), ("를", "V", 3), ("의", "", 3),
]
# The copula 이다 after a noun (학생이에요, 의사예요), last in a stack and after no particle but those of
# place and manner (때문이에요, 뿐이에요). After a vowel its 이 may drop (의사였어요, 정도면, 고양이다), not in the
# form that would read as another word (고); 면 "if it is" only where the word whole is no other (KOREAN_COPULA_IF).
KOREAN_COPULA = [(form, "") for form in (
    "이다", "입니다", "입니까", "이었다", "이었어", "이었어요", "이었습니다", "이었던", "이고", "이지만", "이라고", "이라서",
    "이라면", "이라는", "이란", "인데", "인데요", "인지", "인가", "인가요", "일까", "일까요", "이죠", "이지", "이지요", "이니까",
    "이네요", "이며", "인", "이었기", "이었는지", "이었는데", "이었고", "이었지만", "이었을", "이구나", "이군요", "이던데", "이던데요",
    "이시라고", "이세요", "이라", "이어서", "이었다고", "이었다면", "이었으면", "이자", "일", "이기", "이라며", "이라니", "이냐",
    "이냐고", "이냐며", "이잖아", "이잖아요", "이네", "이면서", "이시다", "이십니다", "이셨다", "이셨어요", "이신", "이래", "이래요",
)] + [("이에요", "C"), ("이야", "C"), ("이면", "C")] + [(form, "V") for form in (
    "예요", "야", "였다", "였어", "였어요", "였습니다", "였던", "지만", "라고", "라서", "라면", "라는", "란", "죠", "니까", "네요", "면",
    "였기", "였는지", "였는데", "였고", "였지만", "였을", "구나", "군요", "다", "여서", "였다고", "였다면", "였으면", "라며", "라니",
    "냐", "냐고", "냐며", "잖아", "잖아요", "면서", "래", "래요", "시라고", "십니다", "셨다", "셨어요",
)]
# Forms after a vowel that a verb's stem takes too (가냐, 하잖아, 보면서): after a stem that makes a verb with 다 or 시다,
# ends a verb's ending (가려다) or is honorific (아시잖아요), they are the verb's.
KOREAN_COPULA_VOWEL_VERBAL = {
    "다", "여서", "였다고", "였다면", "였으면", "라며", "라니", "냐", "냐고", "냐며", "잖아", "잖아요", "면서", "래", "래요",
    "시라고", "십니다", "셨다", "셨어요",
}
KOREAN_HONORIFIC_STEM = "시"
# Forms a verb in 이다 takes too (보이자, 먹일, 보이기): after a stem that makes such a verb, they are its.
KOREAN_COPULA_VERBAL_I = {
    "이라", "이어서", "이었다고", "이었다면", "이었으면", "이자", "일", "이기", "이라며", "이라니", "이냐", "이냐고", "이냐며",
    "이잖아", "이잖아요", "이네", "이면서", "이시다", "이십니다", "이셨다", "이셨어요", "이신", "이래", "이래요",
}
# Forms of the copula that are words of their own too (다 "all", 일 "work", 이자 "interest"): they stay whole as a word, and
# follow no word that comes before a noun (무슨일 is 무슨 일) or the particle 에 (벽에다 is 벽 + 에다), and those of
# KOREAN_COPULA_LONG a word of two syllables or more only (한일, 위다 are no copula's); cut off a noun, they count for 이다
# without being listed under it (KOREAN_COPULA_FORMS).
KOREAN_COPULA_WORDS = {
    "다", "일", "이자", "이기", "래", "이래", "이래요", "여서", "이어서", "십니다", "이십니다", "셨다", "이셨다", "셨어요",
    "이셨어요", "이신",
}
KOREAN_COPULA_LONG = {"다", "일", "이자", "래", "이래", "이래요"}
KOREAN_DETERMINERS = {"아무", "무슨", "그런", "이런", "저런", "어떤", "다른", "모든"}
# Forms a verb ends in too (가세요, 크구나, 보이던데요): after a stem that makes a verb with 다 or 이다, they are its.
KOREAN_COPULA_VERBAL = {"이구나", "이군요", "이던데", "이던데요", "이시라고", "이세요", "구나", "군요"}
KOREAN_COPULA_IF = {"이면", "면"}
KOREAN_COPULA_VOWEL_IF = "면"
KOREAN_NOT_BEFORE_IF = set("다려라자")
# The polite 요, after a particle only (학교에서요): after a verb it is part of the verb (먹었어요). Nor does
# it follow 와 or 과, which are of writing: 도와요 and 나와요 are forms of 돕다 and 나오다.
KOREAN_POLITE = "요"
KOREAN_NOT_BEFORE_POLITE = {"와", "과"}
KOREAN_PER = "당"
# The copula's past and 여서 after a vowel (였어요) are no copula after a stem that makes a verb in 이다 (모이다):
# 모였어요 and 조여서 are 모이다's and 조이다's.
KOREAN_COPULA_PAST = ("였", "여")
KOREAN_STACK = 4
# 가 does not follow these: before it they are 내, 제 (내가), so 나가 is a form of 나가다.
KOREAN_NOT_BEFORE_GA = {"나", "저"}
# Nor does the copula follow 아니, being 아니다's own (아니라고 is a form of 아니다), or 할, 하다's (할인 is no 할 + 인).
KOREAN_NOT_BEFORE_COPULA = {"아니", "할"}
# As SegmentingParser weighs Chinese words: a piece costs the log of its frequency rank plus this; a
# word the lexicon has without a rank counts as rank KOREAN_UNRANKED.
KOREAN_WORD_COST = 4.0
KOREAN_UNRANKED = 50_000


def korean_follows(previous, sound):
    """Whether a particle that follows [sound] may come after the syllable [previous]."""
    code = ord(previous) - 0xAC00
    if not 0 <= code < 11172:
        return False
    final = code % 28
    return sound == "" or {"C": final != 0, "V": final == 0, "R": final in (0, 8), "K": final not in (0, 8)}[sound]


def korean_stacks(rest, stem, known=None, rank=None):
    """
    Every way [rest] is a stack of particles after [stem], each a list of pieces; [known] is the lexicon's test and
    [rank] its frequency ranks.
    """
    out = []
    verb_in_i = known is not None and known(stem + "이다")

    def go(at, last, slot, pieces, place):
        if at == len(rest):
            out.append(pieces)
            return
        if len(pieces) == KOREAN_STACK:
            return
        if pieces and pieces[-1] not in KOREAN_NOT_BEFORE_POLITE and rest.endswith(KOREAN_POLITE) and at + len(KOREAN_POLITE) == len(rest):
            out.append(pieces + [KOREAN_POLITE])
        if slot <= 1 and (pieces or stem not in KOREAN_NOT_BEFORE_COPULA):
            for form, sound in KOREAN_COPULA:
                if not pieces and verb_in_i and form.startswith(KOREAN_COPULA_PAST):
                    continue
                # 면 "if it is" (정도면, 학생이면) only where the word whole is no other (먹이면 of 먹이다), nor after a
                # verb's stem (받아들이면) or ending (한다면, 가려면, 아니라면, 하자면), which take 면 too.
                before = stem + rest[:len(rest) - len(form)]
                if form in KOREAN_COPULA_IF and known is not None and rest.endswith(form) and (
                        known(stem + rest) or known(before + "다") or before[-1] in KOREAN_NOT_BEFORE_IF and known(before[:-1] + "다")):
                    continue
                if form in KOREAN_COPULA_VERBAL and known is not None and rest.endswith(form) and (
                        known(before + "다") or form[0] == "이" and known(before + "이다")):
                    continue
                if known is not None and rest.endswith(form) and korean_copula_is_verbs(form, sound, before, stem + rest, known):
                    continue
                if form in KOREAN_COPULA_WORDS and pieces and pieces[-1] == "에":
                    continue
                # A verb's command quoted (익히라고, 보내라는) where the verb is commoner than the word its stem spells.
                if form[0] == "라" and sound == "V" and rank is not None and rest.endswith(form) and rank(before + "다") and (
                        not rank(before) or rank(before + "다") < rank(before)):
                    continue
                if rest.endswith(form) and at + len(form) == len(rest) and korean_follows(last, sound):
                    out.append(pieces + [form])
        for form, sound, next_slot in KOREAN_PARTICLES:
            if not rest.startswith(form, at) or not korean_follows(last, sound):
                continue
            if form == "가" and not pieces and stem in KOREAN_NOT_BEFORE_GA:
                continue
            if form == KOREAN_PER and (pieces or stem not in KOREAN_COUNTERS):
                continue
            # Two particles of place and manner may stack (에서부터, 까지만); otherwise each comes later than the last.
            if next_slot > slot or (next_slot == slot == 1 and place == 1):
                go(at + len(form), form[-1], next_slot, pieces + [form], place + (next_slot == 1))

    go(0, stem[-1], -1, [], 0)
    return out


def korean_copula_is_verbs(form, sound, before, word, known):
    """
    Whether the copula's [form] after [before] is a verb's instead, by the lexicon's test [known]: one a verb in 이다
    takes too after a stem that makes one (보이자, 먹일); one in 라 after a vowel where 라 ends a verb's stem (모자라서,
    자라고); one verbs end in after a vowel (KOREAN_COPULA_VOWEL_VERBAL) after a stem that makes a verb with 다 or 시다,
    ends a verb's ending or is honorific (가냐, 가려다, 아시잖아요); and a form that is a word itself (KOREAN_COPULA_WORDS)
    in a [word] the lexicon has (개다, 기념일), after a word that comes before a noun (무슨일), or, for KOREAN_COPULA_LONG,
    after a word of one syllable (한일).
    """
    if form in KOREAN_COPULA_VERBAL_I and known(before + "이다"):
        return True
    if sound == "V" and form[0] == "라" and known(before + "라다"):
        return True
    if form in KOREAN_COPULA_VOWEL_VERBAL and (known(before + "다") or known(before + "시다") or before[-1] == KOREAN_HONORIFIC_STEM
                                               or before[-1] in KOREAN_NOT_BEFORE_IF and known(before[:-1] + "다")):
        return True
    return form in KOREAN_COPULA_WORDS and (known(word) or before in KOREAN_DETERMINERS or form in KOREAN_COPULA_LONG and len(before) < 2)


# The final consonants a verb's stem may lose or change (none, ㄷ, ㄹ, ㅂ, ㅅ, ㅎ), as Hangul numbers them.
KOREAN_SOFT_FINALS = {0, 7, 8, 17, 19, 27}


def korean_stem_of(lemma, word, strict=True):
    """
    Whether [lemma], a dictionary form, can be what [word] inflects: its stem begins the word, the
    stem's last syllable in its first letter only (갔어요 of 가다, 몰라 of 모르다, 해 of 하다). The rules
    also give words no reading would (다 of 학교에서). Only [strict]ly, the stem's last syllable changes as a
    verb's does (땄다 is no 뜨다's, 끄라고 no 끌다's), and no particle follows the stem (비키의).
    """
    stem = lemma[:-1]
    if not lemma.endswith("다") or not stem or len(stem) > len(word):
        return False
    for i, (a, b) in enumerate(zip(stem, word)):
        x, y = ord(a) - 0xAC00, ord(b) - 0xAC00
        if not (0 <= x < 11172 and 0 <= y < 11172):
            return False
        if (x // 588 != y // 588) if i == len(stem) - 1 else (x // 28 != y // 28):
            return False
    # A stem in ㄹ takes no ending in 으 (길다: 길면, 긴, 길), which the rules allow: 길을 is 길 + 을.
    after = ord(word[len(stem)]) - 0xAC00 if len(word) > len(stem) else -1
    final = (ord(stem[-1]) - 0xAC00) % 28
    if final == 8 and 0 <= after < 11172 and after // 28 == 11 * 21 + 18:
        return False
    # Only a stem in ㄷ, ㄹ, ㅂ, ㅅ or ㅎ loses or changes its last consonant (들어 of 듣다, 사는 of 살다, 도와 of
    # 돕다); the rules, which read the letters apart, also take 부터요 for 붙어요.
    if not (final in KOREAN_SOFT_FINALS or word[len(stem) - 1] == stem[-1]):
        return False
    if not strict:
        return True
    # Nor does a verb's form end in a particle after its stem (비키의, 졸리와 are names').
    rest = word[len(stem):]
    if word.startswith(stem) and (rest in KOREAN_NO_VERB_ENDINGS or rest == "을" and not final):
        return False
    return korean_last_syllable_fits(stem, word[len(stem) - 1], word[len(stem):len(stem) + 1])


# A verb's stem's last vowel as its 아/어 ending changes it, by Hangul's numbering of the vowels: ㅗ to ㅘ (봐), ㅜ to ㅝ
# (줘), ㅣ to ㅕ (마셔), ㅚ to ㅙ (돼), ㅡ to ㅓ (써), or to ㅏ after ㅏ or ㅗ (바빠, 몰라).
KOREAN_VOWEL_CHANGES = {8: {9}, 13: {14}, 20: {6}, 11: {10}, 18: {4}}
KOREAN_BRIGHT_VOWELS = {0, 2, 8, 9, 12}
# Particles no verb's form ends in after its stem.
KOREAN_NO_VERB_ENDINGS = {"의", "를", "와", "과", "가", "에", "에서", "에게", "로", "처럼", "까지", "부터", "만", "랑"}
# The ㄹ of a stem drops before ㄴ, ㅂ and ㅅ (사는, 사세요 of 살다) or turns into ㄴ or ㅂ (산다, 삽니다), keeping it
# before 라 (살라고): 끄라고 is 끄다's, not 끌다's.
KOREAN_L_DROPS_BEFORE = {2, 7, 9}
KOREAN_L_BECOMES = {4, 17, 10}


def korean_last_syllable_fits(stem, got, after):
    """Whether [got] may be the last syllable of a verb's [stem] in a form, [after] the syllable after it, if any."""
    last = stem[-1]
    if got == last:
        return True
    x, y = ord(last) - 0xAC00, ord(got) - 0xAC00
    vowel, now, final, end = x // 28 % 21, y // 28 % 21, x % 28, y % 28
    if vowel != now:
        changes = set(KOREAN_VOWEL_CHANGES.get(vowel, ()))
        if vowel == 18 and len(stem) > 1 and (ord(stem[-2]) - 0xAC00) // 28 % 21 in KOREAN_BRIGHT_VOWELS:
            changes.add(0)
        # 하다 and a stem in ㅎ (해, 그래, 빨개, 하얘), and 그러다, 이러다 (그래, 이래).
        if last == "하" or final == 27 or last in ("러", "쩌"):
            changes |= {1, 3, 7}
        if now not in changes:
            return False
    if final == 8 and end != 8:
        if end in KOREAN_L_BECOMES:
            return True
        code = ord(after) - 0xAC00 if after else -1
        return end == 0 and 0 <= code < 11172 and code // 588 in KOREAN_L_DROPS_BEFORE
    return True


def korean_reu_doubling(lemmas):
    """
    The verbs in 르 of the pack, each with whether its 아/어 forms double the ㄹ (자르다: 잘라, 잘랐다) or not (따르다:
    따라), by the most of the forms the pack files under it; [lemmas] maps a form to the words it is a form of.
    """
    votes = defaultdict(int)
    for form, of in lemmas.items():
        for lemma in of:
            doubled = korean_reu_doubled(lemma, form)
            if doubled is not None:
                votes[lemma] += 1 if doubled else -1
    return {lemma: n > 0 for lemma, n in votes.items() if n}


def korean_reu_doubled(lemma, word):
    """For a verb in 르 and its form in 아/어 (잘라 or 자라 of 자르다), whether the form doubles the ㄹ; None for any other."""
    stem = lemma[:-1]
    if len(stem) < 2 or not stem.endswith("르") or len(word) < len(stem) or not lemma.endswith("다"):
        return None
    at, before = ord(word[len(stem) - 1]) - 0xAC00, ord(word[len(stem) - 2]) - 0xAC00
    if not (0 <= at < 11172 and 0 <= before < 11172) or at // 588 != 5 or at // 28 % 21 not in (0, 4):
        return None
    return before % 28 == 8


def korean_reu_fits(lemma, word, doubling):
    """Whether [word] may be a form of [lemma] as its 르 takes 아/어 ([doubling], of korean_reu_doubling): 자랐고 is no 자르다's."""
    doubled = korean_reu_doubled(lemma, word)
    return doubled is None or lemma not in doubling or doubled == doubling[lemma]


# A Korean form goes to a verb at least as common as it with its other forms, the pack and the rules tying
# many forms to rare verbs that only look alike (미니, a name, to 미다); failing that, to one the rules make it
# of that is KOREAN_LOOKALIKE times less common, as a verb whose commonest form is this one may be (그래요, 긴).
KOREAN_LOOKALIKE = 10.0
# The endings of a polite or formal sentence (부탁해요, 감사합니다), which make no word but the verb's form.
KOREAN_SENTENCE_ENDINGS = ("요", "니다")
KOREAN_NOMINAL = {"noun", "pron", "num"}
# A form shared by verbs is listed only under those it goes to at least a KOREAN_LISTED-th as much as the most.
KOREAN_LISTED = 3.0
# The syllables 하다's stem takes (확보해요, 확보했다, 확보합니다, 확보할, 확보한).
KOREAN_HADA = set("하해했합할한함")
# Verbs a noun makes a verb with (운동하다, 출시되다, 피난시키다, 기만당하다), each with the beginnings its forms take after
# the noun: a reader who knows the noun reads them.
KOREAN_LIGHT_VERBS = {
    "하다": tuple(KOREAN_HADA),
    "되다": tuple("되돼됐됩될된됨"),
    "시키다": ("시키", "시켜", "시켰", "시킨", "시킬", "시킵", "시킴"),
    "당하다": ("당하", "당해", "당했", "당할", "당한", "당합", "당함"),
}
# Of those, the ones whose verbs the pack has are counted for their noun where it is the commoner.
KOREAN_MERGED_LIGHT_VERBS = ("하다", "되다")


def korean_light_noun(lemma, form):
    """The noun of a verb of a noun and a light verb (출시 of 출시되다) that [form] spells as such, or None."""
    for light, beginnings in KOREAN_LIGHT_VERBS.items():
        noun = lemma[:-len(light)]
        if lemma.endswith(light) and len(noun) > 1 and form.startswith(noun) and form.startswith(beginnings, len(noun)):
            return noun
    return None


# Endings joined to a verb's stem as they are (하자, 보지, 알리고, 가면), and those after which a stem ending
# in a vowel swallows the 아/어 of the ending (가도, 서서, 내야; and the stem alone: 지내).
KOREAN_PLAIN_ENDINGS = ("지", "자", "고", "면", "게")
KOREAN_VOWEL_ENDINGS = ("", "도", "서", "야")


def korean_verb_readings(form, verbs):
    """The [verbs] whose stem with one of the commonest endings spells [form]: 하자 of 하다, 써 of 쓰다, 봐도 of 보다."""
    out = set()
    for ending in KOREAN_PLAIN_ENDINGS:
        if form.endswith(ending) and len(form) > len(ending):
            out.add(form[:-len(ending)] + "다")
    for ending in KOREAN_VOWEL_ENDINGS:
        if not form.endswith(ending) or len(form) == len(ending):
            continue
        base = form[:len(form) - len(ending)]
        code = ord(base[-1]) - 0xAC00
        if not 0 <= code < 11172 or code % 28:
            continue
        lead, vowel, head = code // 588, code // 28 % 21, base[:-1]
        # 가 of 가다, 내 of 내다; 써 of 쓰다, but not 라 of a stem in 르 (오르다 is 올라); 봐 of 보다, 줘 of
        # 주다, 모여 of 모이다; 해 of 하다.
        stems = [base] if vowel in (0, 1, 4, 5) and base[-1] != "하" else []
        if vowel in (0, 4) and lead != 5:
            stems.append(head + chr(0xAC00 + lead * 588 + 18 * 28))
        stems += [head + chr(0xAC00 + lead * 588 + to * 28) for of, to in ((9, 8), (14, 13), (6, 20)) if vowel == of]
        if base[-1] == "해":
            stems.append(head + "하")
        out.update(stem + "다" for stem in stems)
    return out & verbs


# The humble 드리다 after a noun that makes a verb with 하다 (부탁드립니다 of 부탁하다), which the pack lacks.
KOREAN_HUMBLE = ("드리", "드려", "드렸", "드립", "드릴", "드린", "드림")
# The vowels of a verb's 아/어 form (쉬워, 빨라, 해, 돼), before 지다 "become" (쉬워지다 of 쉽다).
KOREAN_INFINITIVE_VOWELS = {0, 1, 4, 6, 9, 10, 14}


def korean_humble_verb(form, is_verb):
    """The verb in 하다 a form in 드리다 is humble for (부탁드립니다 of 부탁하다), by [is_verb]; None for any other."""
    for at in range(len(form) - 2, 1, -1):
        if form.startswith(KOREAN_HUMBLE, at) and is_verb(form[:at] + "하다"):
            return form[:at] + "하다"
    return None


def korean_become_stem(lemma):
    """The 아/어 form a verb in 지다 "become" is made of (쉬워 of 쉬워지다, 빨라 of 빨라지다), or None."""
    if not lemma.endswith("지다") or len(lemma) < 4:
        return None
    code = ord(lemma[-3]) - 0xAC00
    return lemma[:-2] if 0 <= code < 11172 and not code % 28 and code // 28 % 21 in KOREAN_INFINITIVE_VOWELS else None


def korean_become_verbs(verb):
    """The verbs in 지다 "become" a verb makes, as dictionaries spell them (이루어지다 of 이루다, 만들어지다 of 만들다)."""
    return [verb[:-1] + "어지다", verb[:-1] + "아지다"]


# Endings of spoken Korean that Yomitan's rules do not undo, longest first.
KOREAN_SPOKEN_ENDINGS = ["잖습니까", "잖아요", "잖니", "잖아"]

# 거 "thing" with the copula, written as one (거라고요, 거냐고, 거니깐).
KOREAN_THING_COPULA = ("거라", "거냐", "거니까", "거니깐")

# How the dictionary glosses a word written with its particle.
KOREAN_FUSED = re.compile(r"(topic-marked form of|allomorph of .* before -가|plural of)")
# How it glosses a form it has as a word of its own: 화려한 "attributive form of 화려하다", 먹기 "verbal noun of 먹다",
# 아빤 "topic-marked form of 아빠", 해요 "informal polite present exclamatory form of 하다"; and a verb's noun in -기 glossed
# as the English one in -ing (만나기 "meeting", 걷기 "walking").
KOREAN_INFLECTION_GLOSS = re.compile(
    r"(?:an? )?(?:(?:informal|formal|polite|plain|present|past|future|declarative|interrogative|imperative|exclamatory|"
    r"realis|irrealis|attributive|adnominal|conjunctive|sequential|infinitive|nominal|verbal|topic-marked)\s+)*"
    r"(?:form|noun|adnominal|determiner|infinitive|topic-marked)\s+of\s+([가-힣]+)", re.I)
KOREAN_VERBAL_NOUN_GLOSS = re.compile(r"(?:verbal noun|action noun|[a-z]+ing\b(?! [a-z]))", re.I)
# The forms the pack has as words, each with the word it is the form of where there is one; filled by load_dictionary.
KOREAN_GLOSSED = {}


def korean_glossed(rows, verbs):
    """
    The pack's entries ([rows] of word, part of speech and senses) that are another word's forms (KOREAN_INFLECTION_GLOSS),
    each with that word where all name one, else None; and nouns in -기 of [verbs] glossed as a verb's noun, with the verb.
    Words with their particle (korean_fused) are not among them.
    """
    glosses, first = defaultdict(list), {}
    for word, p, senses in rows:
        if p not in WORD_POS or korean_fused(word, senses):
            continue
        found = [g for sense in json.loads(senses) for g in sense.get("glosses", [""])]
        glosses[word] += found
        if p == "noun" and found:
            first.setdefault(word, found[0])
    out = {}
    for word, found in glosses.items():
        matches = [KOREAN_INFLECTION_GLOSS.match(g) for g in found]
        if found and all(matches):
            of = {m.group(1) for m in matches}
            out[word] = of.pop() if len(of) == 1 else None
        elif word.endswith("기") and len(word) > 1 and word[:-1] + "다" in verbs and KOREAN_VERBAL_NOUN_GLOSS.match(first.get(word, "")):
            out[word] = word[:-1] + "다"
    return out


def korean_fused(word, senses):
    """
    Whether a pack entry is a word with its particle (나는, "topic-marked form of 나"; 내가) or with the
    plural 들 (아이들, "plural of 아이"), which the reader cuts.
    """
    return word[-1:] in ("는", "은", "가", "들") and all(
        KOREAN_FUSED.match(gloss) for sense in json.loads(senses) for gloss in sense.get("glosses", [""]))

# The particles the list counts as words of their own, the dictionary having them only as affixes
# ("-에서"); the copula's forms are counted for 이다. 하고 "with" is a form of 하다 too, which it goes to.
KOREAN_OWN = {form for form, _, _ in KOREAN_PARTICLES} - {"하고"} | {KOREAN_POLITE}
KOREAN_COPULA_FORMS = {form for form, _ in KOREAN_COPULA} - {KOREAN_COPULA_VOWEL_IF} - KOREAN_COPULA_WORDS

_korean_inflections = {}


def korean_dictionary_forms(word, bare=True):
    """
    The dictionary forms Yomitan's rules give for [word], nearest first, with how many rules each took;
    without [bare], not those that only take the word for a bare stem (사과 of 사과다).
    """
    if word not in _korean_inflections:
        from korean_inflection import dictionary_forms
        _korean_inflections[word] = [(lemma, len(trace), trace != ("어간",)) for lemma, trace in dictionary_forms(word)]
    return [(lemma, steps) for lemma, steps, more in _korean_inflections[word] if bare or more]


def korean_pieces(word, known, rank):
    """
    A Korean word cut as the reader cuts it: the word and the particles after it (친구가 is 친구 + 가), when
    the word before them is one the lexicon [known] knows. Of the cuts and the word left whole, the one
    whose pieces are together the most common wins, by the costs SegmentingParser gives Chinese words
    ([rank] is a word's frequency rank): a word the frequency list has (나가, a form of 나가다; 사과) stays
    whole; one only the dictionary has never does against a cut after a word of the list (집은 is 집 + 은,
    though the dictionary has it as a form of 집다).
    """
    if KOREAN_NATIVE_NUMBER.fullmatch(word) or korean_whole_number(word):
        return [word]
    best, cut = None, [word]
    after_listed = False
    for end in range(len(word), 0, -1):
        stem = word[:end]
        head = [stem]
        if not known(stem):
            # A word with the honorific 님 the lexicon lacks is the word and 님 (사장님 is 사장 + 님, 사장님께 사장 + 님 + 께).
            if not (stem.endswith(KOREAN_HONORIFIC) and end > 1 and known(stem[:-1])):
                continue
            head = [stem[:-1], KOREAN_HONORIFIC]
        elif end == len(word):
            continue
        for stack in korean_stacks(word[end:], stem, known, rank):
            cost = sum(math.log(rank(piece) or KOREAN_UNRANKED) + KOREAN_WORD_COST for piece in head + stack)
            if rank(stem):
                after_listed = True
            if best is None or cost < best:
                best, cut = cost, head + stack
    if best is None:
        return [word]
    whole = rank(word) or (KOREAN_UNRANKED if known(word) and not after_listed else None)
    return [word] if whole is not None and math.log(whole) + KOREAN_WORD_COST <= best else cut


def korean_counter_cut(word, known, rank, previous):
    """
    A Korean word after [previous], the word before it, cut as a counter and its particles when [previous] is
    a number (한 대가 is 대 + 가, not 대가 "price"; 열한 시야 is 시 + 야) or a word of time before one (다음 주로
    is 주 + 로, not 주로 "mainly"); None otherwise, or when the word is a counter itself.
    """
    if previous is None:
        return None
    counters = KOREAN_COUNTERS if korean_number(previous) or previous == "몇" else KOREAN_TIME_COUNTERS if previous in KOREAN_TIME_WORDS else ()
    best, cut = None, None
    for counter in sorted((c for c in counters if word.startswith(c)), key=len, reverse=True):
        if counter == word:
            return None
        # A counter's stack may hold the copula's past: 다섯 개였어요 is 개 + 였어요, though 개이다 is a verb.
        for stack in korean_stacks(word[len(counter):], counter):
            cost = sum(math.log(rank(piece) or KOREAN_UNRANKED) for piece in stack)
            if best is None or cost < best:
                best, cut = cost, [counter] + stack
        if cut:
            return cut
    return None


def korean_number(word):
    """Whether [word] is a number: in digits, or written out, native (세, 열한, 여든) or Sino-Korean (오, 삼십, 이천이십)."""
    return word.isdigit() or bool(KOREAN_NATIVE_NUMBER.fullmatch(word) or KOREAN_SINO_NUMBER.fullmatch(word))


# Number words before a counter (세 명, 두 시, 열두 개, 여든 살), which stay whole: 여든 is no 여 + 든.
KOREAN_NATIVE_NUMBER = re.compile("(?:열|스물|스무|서른|마흔|쉰|예순|일흔|여든|아흔)(?:한|두|세|석|네|넉|다섯|여섯|일곱|여덟|아홉)?|한|두|세|석|네|넉|다섯|여섯|일곱|여덟|아홉")
# Sino-Korean numbers (오 분, 만 원, 삼십 분), digits between their tens, hundreds, thousands and ten thousands;
# but not 이 "this", 사 or 구 alone, which are more often words.
KOREAN_SINO_NUMBER = re.compile("(?:[이삼사오육칠팔구]?[십백천만])+[일이삼사오육칠팔구]?|[일삼오육칠팔]")


def korean_whole_number(word):
    """
    Whether [word] is a Sino-Korean number that stays whole (이십만, 십만, 삼십오): of three syllables or more, or two
    from 십, 백 or 천, and not ending in 이, which is as often the particle (백이, 만이); 이만 "this much" is cut.
    """
    return bool(KOREAN_SINO_NUMBER.fullmatch(word)) and (len(word) > 2 or len(word) == 2 and word[0] in "십백천") and word[-1] != "이"


# The honorific 님 after a word (사장님께 is 사장님 + 께 though the lexicon lacks 사장님).
KOREAN_HONORIFIC = "님"
KOREAN_COUNTERS = {
    "개", "명", "분", "시", "시간", "살", "번", "마리", "잔", "병", "권", "장", "대", "층", "원", "년", "월", "일", "주",
    "주일", "주년", "개월", "달", "가지", "그릇", "벌", "켤레", "송이", "번째", "째", "쪽", "초", "세", "인분", "칸", "줄",
    "통", "곡", "편", "채", "군데", "학년", "반", "호", "점", "퍼센트", "도", "배", "박", "박스", "봉지", "상자", "조각",
    "컵", "접시", "바퀴", "정거장", "킬로", "킬로미터", "미터", "킬로그램", "그램", "리터", "센티미터", "호선", "등", "사람",
    "인", "건", "회",
}
# Words of time before a unit of time (다음 주, 지난 달, 이번 해), and those units.
KOREAN_TIME_WORDS = {"다음", "이번", "지난", "저번", "매"}
KOREAN_TIME_COUNTERS = {"주", "달", "해", "번"}


# Arabic: the letters written onto the front of a word, as the reader cuts them off (ArabicParser.kt in
# core/domain/.../parse; keep the two the same): the conjunction و or ف first, then a preposition ب, ك or ل, the
# article ال, the two together (بال, كال; ل with ال is لل, its alif dropped, and stays one piece), or the future's
# س before a verb's imperfect (سيكتب). What is left is a word of two letters or more.
ARABIC_CONJUNCTIONS = ("و", "ف")
ARABIC_PREPOSITIONS = ("ب", "ك", "ل")
ARABIC_ARTICLE = "ال"
ARABIC_FOR_THE = "لل"
ARABIC_FUTURE = "س"
ARABIC_IMPERFECT = "يتنأ"
# The letters the future's س comes before: the imperfect's, and آ, the first person's أ on a verb in أ (سآخذ, سآتي).
ARABIC_FUTURE_BEFORE = ARABIC_IMPERFECT + "آ"
ARABIC_CLITICS = {*ARABIC_CONJUNCTIONS, *ARABIC_PREPOSITIONS, ARABIC_ARTICLE, ARABIC_FOR_THE, ARABIC_FUTURE}
# The pronouns joined to the end of a word (كتابه, عليها, كتبوه), longest first, but كن, seldom one and the end of many
# a word (يمكن, أماكن, لنكن is ل + نكن). Before one, a word may write its ة as
# ت (مدرستي), its ى as ي or ا (عليه, بناها) and its وا as و (كتبوه); ب and ل take them as well (به, لك).
ARABIC_SUFFIXES = ("هما", "كما", "هم", "هن", "كم", "ها", "نا", "ني", "ه", "ك", "ي")
ARABIC_SUFFIXED_PREPOSITIONS = ("ب", "ل")
# The vowel signs, shadda, sukun, the dagger alif and the tatweel, which are not written in the words they are in.
ARABIC_MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")
ARABIC_WORD_COST = 4.0
ARABIC_UNRANKED = 50_000


def arabic_analyses(word):
    """Every way [word] is the letters in front and a word of two letters or more: والكتاب is و + ال + كتاب, للبيت لل + بيت."""
    out = []
    for conjunction in ("",) + ARABIC_CONJUNCTIONS:
        if not word.startswith(conjunction):
            continue
        rest = word[len(conjunction):]
        head = [conjunction] if conjunction else []
        options = [([], rest)] if conjunction else []
        if rest.startswith(ARABIC_FOR_THE):
            options.append(([ARABIC_FOR_THE], rest[2:]))
        for preposition in ARABIC_PREPOSITIONS:
            if rest.startswith(preposition):
                options.append(([preposition], rest[1:]))
                if preposition != "ل" and rest.startswith(ARABIC_ARTICLE, 1):
                    options.append(([preposition, ARABIC_ARTICLE], rest[3:]))
        if rest.startswith(ARABIC_ARTICLE):
            options.append(([ARABIC_ARTICLE], rest[2:]))
        if rest.startswith(ARABIC_FUTURE) and rest[1:2] and rest[1] in ARABIC_FUTURE_BEFORE:
            options.append(([ARABIC_FUTURE], rest[1:]))
        out.extend((head + clitics, stem) for clitics, stem in options if len(stem) >= 2)
    return out


def arabic_bases(word):
    """
    The words [word] may be with a pronoun after it, as they are written before one: كتاب of كتابه, مدرسة of مدرستي, على
    of عليه, أصدقاء of أصدقائه.
    """
    out = []
    for suffix in ARABIC_SUFFIXES:
        base = word[:-len(suffix)]
        if not word.endswith(suffix) or not base or len(base) == 1 and base not in ARABIC_SUFFIXED_PREPOSITIONS:
            continue
        out.append(base)
        if base.endswith("ت"):
            out.append(base[:-1] + "ة")
        elif base.endswith(("ي", "ا")):
            out.append(base[:-1] + "ى")
        elif base.endswith("و"):
            out.append(base + "ا")
        elif base.endswith(("ئ", "ؤ")):
            # A hamza on its own is written on a seat before a pronoun (أصدقائه, أصدقاؤه of أصدقاء).
            out.append(base[:-1] + "ء")
    return out


# Two words the frequency list has whole that are as often the conjunction ف and a word, told apart by the word after
# them (ArabicParser's contextCut; keep the two the same). فقد "lost" takes a noun, the ف + قد "so ... has" of the news a
# verb: before a word with the article, or with none after it, فقد is whole, else ف + قد. فهم "understanding,
# understood" is ف + هم "so they" only before what only follows a pronoun: a negation, قد, في, or a verb's plural in
# -ون (فهم لا يعرفون, فهم يعملون).
# The list counts each as whole for the share of it the reader leaves whole, as the forms of the verb suggest (فقدت,
# يفقد: some tenth of فقد is "lost"; يفهم, الفهم: over half of فهم is the word), and the rest for ف and the other word.
ARABIC_CONTEXT_WORDS = {"فقد": ("قد", 0.1), "فهم": ("هم", 0.65)}
ARABIC_THEY_BEFORE = {"لا", "لم", "لن", "قد", "في", "ليسوا", "كانوا", "أيضا", "جميعا"}
ARABIC_THEY_VERB = re.compile("^[يتس].{2,}ون$")


def arabic_context_cut(word, following):
    """فقد and فهم cut by the word after them ([following], None when none follows in the sentence), or None for any other word."""
    if word not in ARABIC_CONTEXT_WORDS:
        return None
    stem = ARABIC_CONTEXT_WORDS[word][0]
    if word == "فقد":
        whole = following is None or following.startswith(ARABIC_ARTICLE)
    else:
        whole = following is None or not (following in ARABIC_THEY_BEFORE or ARABIC_THEY_VERB.match(following))
    return [word] if whole else ["ف", stem]


def arabic_pieces(word, known, rank, following=None, head=None):
    """
    An Arabic word cut as the reader cuts it: the letters in front of it and the word they are on (والعالم is و + ال +
    عالم), when that word is one the lexicon [known] knows, or such a word with a pronoun after it (وكتابهم). A word the
    frequency list has ([rank] is a word's rank in it) stays whole (ولد, كان, لكن), and so may a headword of the list
    ([head] is its rank as one) with a pronoun after it (كلنا of كل, بابي of باب), and a form of the list with one where
    no cut leaves a word of the list (كلفانا of كلفا, not ك + لفانا). Of the cuts and that, the one whose
    word is the most common wins, by the costs SegmentingParser gives Chinese words, the letters in front costing the
    log of their rank alone. After the conjunction, a word of the list is left as the reader leaves it alone (ولأن is
    و + لأن, as لأن is whole), and after لل a word of the list is the article's (للبنك is لل + بنك) unless ل is on a word
    of the list (للجنة is ل + لجنة, by the costs). A word only a
    dictionary has stays whole unless a cut leaves a word of the list (لبنان is no ل + بنان; the dictionary's forms with
    ال, العالم, are cut). فقد and فهم go by the word after them ([following]; arabic_context_cut).
    """
    context = arabic_context_cut(word, following)
    if context:
        return context
    if rank(word):
        return [word]
    best, cut, after_listed = None, [word], False
    # A headword, not another's form (فعليك is ف + عليك, no فعلي + ك of فعل + ي + ك), nor a word with the article, which is
    # cut off (الفهم is ال + فهم, no الف + هم).
    owned = min((head(b) for b in arabic_bases(word) if head and head(b) and not b.startswith(ARABIC_ARTICLE)), default=None)
    if owned:
        best, after_listed = math.log(owned) + ARABIC_WORD_COST, True
    for clitics, stem in arabic_analyses(word):
        if len(clitics) > 1 and clitics[0] in ARABIC_CONJUNCTIONS and rank(word[1:]):
            continue
        # After لل, a word of the list is the article's (للبنك is لل + بنك, not ل + لبنك "for your milk"), unless what
        # follows ل is a word of the list itself, when the commoner reading wins (للجنة is ل + لجنة, not لل + جنة).
        if clitics[-1:] == ["ل"] and stem.startswith("ل") and rank(stem[1:]) and not rank(stem):
            continue
        bases = [stem] + arabic_bases(stem)
        ranked = next((rank(b) for b in bases if rank(b)), None)
        if ranked is None and not any(known(b) for b in bases):
            continue
        if ranked:
            after_listed = True
        cost = sum(math.log(rank(c) or ARABIC_UNRANKED) for c in clitics) + math.log(ranked or ARABIC_UNRANKED) + ARABIC_WORD_COST
        if best is None or cost < best:
            best, cut = cost, clitics + [stem]
    if best is None or known(word) and not after_listed:
        return [word]
    # Nor is a form of the list with a pronoun after it cut where no cut leaves a word of the list (كلفانا of كلفا, not
    # ك + لفانا), unless it is a word with a pronoun itself.
    if not after_listed and any(rank(b) and not b.startswith(ARABIC_ARTICLE) and not any(rank(c) for c in arabic_bases(b))
                                for b in arabic_bases(word)):
        return [word]
    return cut


# The pack's forms table loses wty's tags, and without its vowels a verbal noun, a participle or a derived verb is
# spelled as some word's form (تعليم and عالم under علم, أمن under من): the Arabic list's forms come from wty's own
# dictionary instead, a form whose tags are all of these (case, state, number, gender, person, tense, mood, voice).
ARABIC_INFLECTION_TAGS = set("""
    nominative genitive accusative genitive/accusative nominative/genitive nominative/genitive/accusative accusative/genitive
    informal genitive/accusative/informal oblique definite indefinite construct long-construct definite/indefinite singular
    dual plural paucal collective singulative masculine feminine masculine/feminine common female equivalent triptote diptote
    invariable sound-form broken-form first-person second-person third-person second/third-person past non-past perfective
    imperfective indicative subjunctive jussive imperative active passive active/passive
""".split())
ARABIC_VERB_TAGS = {"first-person", "second-person", "third-person", "second/third-person", "past", "non-past", "perfective",
                    "imperfective", "indicative", "subjunctive", "jussive", "imperative"}
ARABIC_NUMBER_TAGS = {"plural", "dual", "paucal", "collective", "singulative"}
ARABIC_DERIVED_TAGS = {"verbal", "noun-from-verb", "participle", "elative"}
# How a form is its word's, for the forms the Arabic list counts (filled by build_arabic): a verb's form (True), a noun's
# or adjective's (False), or another spelling of it (None: الى of إلى, ان of أن, فى of في).
ARABIC_FORMS = {}
# The verbal nouns, participles and elatives wty has as forms only, words of their own unless a commoner word's plural
# too (قيام, but مدارس is مدرسة's), and the dictionary's words that are a plural, each sense of them so tagged (أيام);
# filled by build_arabic.
ARABIC_LEXEMES = set()
ARABIC_PLURALS = set()
# How common each verb is by its forms that are no other word's (filled by build_arabic): a form several verbs share is
# shared by this (يصل is وصل's more than صلى's, يبني بنى's, not بن's).
ARABIC_VERB_MASS = {}
# The words wty tags each form a plural of (طلاب of طالب, مرات of مرة), and the feminine singular of (صغيرة of صغير), but
# as no verb's form; filled by build_arabic.
ARABIC_PLURAL_OF = defaultdict(set)
ARABIC_FEMININE_OF = defaultdict(set)
# The duals of each word and the feminine plurals of each verb, as wty has them (نقطتين, واسعتان; يأخذان, قلن), which
# texts seldom write: listed after a word's counted forms, however rare, as the reader finds no word of the list for them
# otherwise; filled by build_arabic.
ARABIC_RARE = defaultdict(list)
# Every form wty has as a verbal noun, a participle or an elative (مساعدة, مشاركة), the dictionary's words among them.
ARABIC_DERIVED = set()
# The forms read as two words, a word and another with a pronoun (يومي "daily" and "my day"), listed under both.
ARABIC_SHARED = set()
# How sure arabic_moved must be: "my X" must be at least this share of the count; the feminine at most so many times as
# common as the adjective; the singular at least this share of the plural; a verb's own forms at most this share of the
# other verb's; that verb's forms as common as this share of the form (the more for an elative).
ARABIC_MINE_SHARE = 0.15
ARABIC_FEMININE_SHARE = 3.0
ARABIC_PLURAL_SHARE = 0.3
ARABIC_VERB_OWN = 0.1
ARABIC_VERB_TAKES = 0.5
ARABIC_ELATIVE_VERB = 0.3
# How much commoner a noun with a pronoun must be than the verbs whose form it is spelled as, to be read as that noun.
ARABIC_NOUN_OVER_VERB = 10.0
# A form shared by words is listed only under those it goes to at least an ARABIC_LISTED-th as much as the most (يضع is
# listed under وضع, not under ضاع, whose jussive it is too), but for the forms read as two words (ARABIC_SHARED). The
# shares of verbs are rough (by their forms no other verb has), so only a far smaller share is left out, and only where
# the word it goes to most lists it.
ARABIC_LISTED = 10.0
# The words a misspelt form (انا, الى) is, each as common as its spellings that are that word.
ARABIC_SPELLED = {}
# The little words: a verb spelled as one has its forms counted for nothing (تمني is no form of من); and a word spelled
# as a pronoun or particle with letters in front is read whole only when much commoner than the two (وهم is و + هم,
# not "illusion").
ARABIC_FUNCTION = {"pron", "prep", "conj", "particle", "det", "article", "adv"}
ARABIC_LITTLE = {"pron", "conj", "particle", "det", "article"}
# The little words that are verbs as well, whose forms are theirs: ليس "is not" (ليست, لست, ليسوا).
ARABIC_LITTLE_VERBS = {"ليس"}
# The words that take a pronoun after them: nouns, adjectives, verbs and prepositions, and إن and its kind (أنه, لكنها).
ARABIC_SUFFIXED_KINDS = {"noun", "adj", "verb", "prep", "num"}
ARABIC_SUFFIXED_PARTICLES = {"أن", "إن", "لكن", "كأن", "لعل", "ليت", "لأن"}
# The determiners, which take a pronoun even where wty spells the two as another word's form (كلنا, not كال's).
ARABIC_DETERMINERS = {"كل", "بعض", "جميع", "نفس", "غير"}


def arabic_tagged_forms():
    """
    Each form of wty's Arabic dictionary without its vowels, with the words it is an inflection of (ARABIC_FORMS' kinds:
    True for a verb's, "number" for a plural, dual or singulative, False for another noun's or adjective's); the forms
    that are a verbal noun, a participle or an elative, which are words of their own (قيام, عالم, أكبر); and each form's
    tags for each of its words.
    """
    path = os.path.join(DICTIONARIES, "wty", "wty-ar-en.zip")
    if not os.path.exists(path):
        sys.exit(f"{path} is missing; fetch it with: python3 tools/build_yomitan_dictionary.py --source ar --target en")
    import zipfile
    forms, lexemes, tagged = defaultdict(dict), set(), defaultdict(set)
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if not name.startswith("term_bank"):
                continue
            for row in json.loads(z.read(name)):
                term, _, entry, _, _, glosses = row[:6]
                if entry != "non-lemma" or " " in term:
                    continue
                term = ARABIC_MARKS.sub("", term)
                for gloss in glosses:
                    if not (isinstance(gloss, list) and len(gloss) == 2 and isinstance(gloss[1], list)):
                        continue
                    lemma = ARABIC_MARKS.sub("", gloss[0])
                    tags = " ".join(gloss[1]).split()
                    if " " in lemma:
                        continue
                    if any(t in ARABIC_DERIVED_TAGS for t in tags):
                        lexemes.add(term)
                    if lemma == term or not tags or not all(t in ARABIC_INFLECTION_TAGS or t.startswith("ar-infl-") for t in tags):
                        continue
                    # The article is cut off by the reader, as it is here (العالم is ال + عالم).
                    if term.startswith(ARABIC_ARTICLE) and not lemma.startswith(ARABIC_ARTICLE):
                        continue
                    kind = True if any(t in ARABIC_VERB_TAGS for t in tags) else "number" if any(t in ARABIC_NUMBER_TAGS for t in tags) else False
                    tagged[term, lemma].update(tags)
                    # A form that is a noun's as well as a verb's is the noun's.
                    earlier = forms[term].get(lemma, True)
                    forms[term][lemma] = kind if earlier is True else "number" if "number" in (earlier, kind) else False
    return forms, lexemes, tagged


def arabic_spellings(word, hamza_only=False):
    """
    [word] written with the hamza on or under an alif it lacks (ان: أن, إن, آن; الان: الآن), and unless [hamza_only], ى
    for its last ي and ة for its last ه (الى, مدرسه).
    """
    out = []
    for i, c in enumerate(word):
        if c == "ا":
            out.extend(word[:i] + h + word[i + 1:] for h in "أإآ")
    if hamza_only:
        return out
    if word.endswith("ي"):
        out.append(word[:-1] + "ى")
    if word.endswith("ه") and len(word) > 2:
        out.append(word[:-1] + "ة")
    return out


# How much commoner than the letters in front and the word after them, by how often those letters come before words
# (ال before nearly half), a word the dictionary has that can be read as them must be to be read whole: after ال, a
# word is all but always the noun it is on (الشمس, الموت, not words of their own); a word after which a pronoun or
# particle is spelled (وهم "and they", فلم "so not") is much more often the two than a dictionary's look-alike.
ARABIC_WHOLE_MARGIN = 3.0
ARABIC_FUNCTION_MARGIN = 15.0
ARABIC_ARTICLE_MARGIN = 50.0
ARABIC_DEFINITE_SHARE = 0.3
ARABIC_DEFINITE_LEAST = 2e-6
ARABIC_ROUNDS = 4


def build_arabic(found, size):
    db = sqlite3.connect(os.path.join(DICTIONARIES, "ar-en.sqlite"))
    # As the reader's lexicon has them with the pack installed (Dictionary.sq's selectWords).
    pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    pos = defaultdict(set)
    plural, glosses = defaultdict(list), defaultdict(list)
    for word, p, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        pos[word].add(p)
        if p in WORD_POS:
            plural[word] += ["plural" in sense.get("tags", []) for sense in json.loads(senses)]
            glosses[word] += [g for sense in json.loads(senses) for g in sense.get("glosses", [""])]
    ARABIC_PLURALS.clear()
    ARABIC_PLURALS.update(w for w, tagged in plural.items() if tagged and all(tagged))
    bound = {w for w, found in glosses.items() if found and all(g.startswith("only used in") for g in found)}
    forms, lexemes, tagged = arabic_tagged_forms()
    ARABIC_PLURAL_OF.clear()
    ARABIC_FEMININE_OF.clear()
    for (form, lemma), tags in tagged.items():
        if tags & ARABIC_VERB_TAGS:
            continue
        if "plural" in tags:
            ARABIC_PLURAL_OF[form].add(lemma)
        elif {"feminine", "singular"} <= tags and "dual" not in tags:
            ARABIC_FEMININE_OF[form].add(lemma)
    ARABIC_RARE.clear()
    for (form, lemma), tags in sorted(tagged.items()):
        verbal = bool(tags & ARABIC_VERB_TAGS)
        # A form with the article is cut, but not one of a verb in ال (التقتا of التقى).
        if form.startswith(ARABIC_ARTICLE) and not lemma.startswith(ARABIC_ARTICLE) or form in pos or form in ARABIC_CUT:
            continue
        if "dual" in tags or verbal and {"plural", "feminine"} <= tags and "masculine" not in tags:
            ARABIC_RARE[lemma].append(form)
    ARABIC_DERIVED.clear()
    ARABIC_DERIVED.update(lexemes)
    ARABIC_SHARED.clear()
    ARABIC_SPELLED.clear()
    ARABIC_LEXEMES.clear()
    ARABIC_LEXEMES.update(lexemes - pos.keys())
    for word in ARABIC_LEXEMES:
        pos[word].add("noun")
    words = {w for w, kinds in pos.items() if kinds & WORD_POS} - EXCLUDE.get("ar", set()) - ARABIC_CUT - bound
    function = {w for w in words if pos[w] & ARABIC_FUNCTION}
    # A verb spelled as a little word (أن "to moan", من "to bestow", عن "to appear") has its forms counted for nothing:
    # تمني and أنت are no forms of من and أن; but ليست and لست are ليس's.
    forms = {f: {l: kind for l, kind in of.items() if not (kind is True and l in function and l not in ARABIC_LITTLE_VERBS)}
             for f, of in forms.items()}
    share = defaultdict(float)
    for _, counts, _ in found:
        total = sum(counts.values())
        for token, count in counts.items():
            token = ARABIC_MARKS.sub("", token)
            if is_wordlike(token):
                share[token] += count / total / len(found)
    # The feminine of an adjective or a participle the dictionary lacks (مؤكدة, شاملة) is its form.
    for t in share:
        base = t[:-1]
        if t.endswith("ة") and t not in pack and not forms.get(t) and base in words and (
                "adj" in pos[base] or base.startswith("م") and base in lexemes):
            forms[t] = {base: False}

    def spelled(t, hamza_only=False):
        """
        The words [t] is another spelling of, as ARABIC_FORMS has them, each as common as the spellings that are it (انا is
        أنا, as أنا is commoner than إنا): words of the dictionary (انا of أنا) and the words of forms (الى of إلى).
        """
        out = defaultdict(float)
        for v in arabic_spellings(t, hamza_only):
            of = [v] if v in words else [l for l in forms.get(v, ()) if l in words]
            # A spelling that is several words' form is shared by how common they are (أمور is أمر's, not مار's).
            whole = sum(share.get(l, 0.0) for l in of) or 1.0
            for l in of:
                out[l] += share.get(v, 0.0) * (share.get(l, 0.0) / whole if len(of) > 1 else 1.0)
        ARABIC_SPELLED[t] = dict(out)
        return {l: None for l in out}

    def takes_pronouns(word):
        return bool(pos[word] & ARABIC_SUFFIXED_KINDS) or word in ARABIC_SUFFIXED_PARTICLES

    def suffixed(t, little=False):
        """
        The words [t] is a form of with a pronoun after it, as ARABIC_FORMS has them: of its commonest base that is a word or
        a word's form, written as it is or with a hamza (لانه of لأن), and that takes a pronoun (not هو, أو, لا); a
        preposition's own forms with one take none (بنا is ب's, so بناها is بنى's). With [little], only a preposition's or
        إن's and its kind's (عليه, أنه).
        """
        best, out = -1.0, {}
        bases = arabic_bases(t)
        # A word's ى is written ا before a pronoun (معناه of معنى, not of معنا "with us").
        bases = [b for b in bases if not (b.endswith("ا") and b[:-1] + "ى" in words)]
        for base in bases:
            for b in [base] + arabic_spellings(base):
                own = {l: kind for l, kind in forms.get(b, {}).items() if l in words and takes_pronouns(l) and l not in function}
                # A word that is another's dual or plural too is that with a pronoun as well (عينيك of عيني and عين).
                of = {b: "suffix", **{l: kind for l, kind in own.items() if kind == "number"}} if b in words and takes_pronouns(b) else own
                if little:
                    of = {l: kind for l, kind in of.items() if "prep" in pos[l] or l in ARABIC_SUFFIXED_PARTICLES}
                if of and share.get(b, 0.0) > best:
                    best, out = share.get(b, 0.0), of
        return out

    readings = {}
    # The determiners that take a pronoun (كلنا "all of us", not كال's verb form).
    determiners = {w for w in ARABIC_DETERMINERS if w in words}

    def homograph_nouns(t, verbs):
        """
        The nouns [t] is with a pronoun, where it is spelled as rarer verbs' form too ([verbs]): يده "his hand", not دهي's
        jussive; يدك, not دك's. Each noun is much commoner than every verb (ARABIC_NOUN_OVER_VERB).
        """
        nouns = {l: kind for l, kind in suffixed(t).items() if kind == "suffix" and l not in verbs and pos[l] & {"noun", "adj"}}
        most = max(share.get(v, 0.0) for v in verbs)
        return {l: kind for l, kind in nouns.items() if share.get(l, 0.0) >= ARABIC_NOUN_OVER_VERB * most and share.get(l, 0.0)}

    def reading(t):
        """
        The words [t] read whole is: itself, the words it is a form of, another spelling of, or one of those with a pronoun.
        A form is a little word's with a pronoun too (به is ب's, أنه أن's), and a word's only where it is no form itself.
        """
        if t not in readings:
            own = {l: kind for l, kind in forms.get(t, {}).items() if l in words}
            if t in ARABIC_CUT:
                readings[t] = {}
            elif t in words or t in ARABIC_WHOLE:
                # A word spelled as a little word with a pronoun is that (لها "to her", not "to amuse oneself"); but لكن is
                # no ل + كن.
                readings[t] = {t: False, **own, **({} if t in function else suffixed(t, little=True))}
            elif own and all(kind is True for kind in own.values()) and homograph_nouns(t, own):
                readings[t] = homograph_nouns(t, own)
            elif own:
                hamza = {l: kind for l, kind in spelled(t, hamza_only=True).items() if l in arabic_spellings(t, hamza_only=True)}
                # A determiner's with a pronoun too (كلنا, not only كال's).
                little = {**suffixed(t, little=True), **{l: kind for l, kind in suffixed(t).items() if l in determiners}}
                readings[t] = {**own, **little, **hamza}
            else:
                readings[t] = {**spelled(t), **suffixed(t)}
        return readings[t]

    def dictionary_word(t):
        return bool(reading(t))

    # The words left out, and those only written with ال (صين, only in الصين), are no words the letters in front are on:
    # الصين stays whole.
    unwritten = EXCLUDE.get("ar", set()) | bound

    def stem_known(stem):
        return stem not in unwritten and (stem in pack or dictionary_word(stem) or any(b in pack for b in arabic_bases(stem)))

    analyses = {t: [(c, s) for c, s in arabic_analyses(t) if stem_known(s)] for t in share}
    # How often each run of letters in front comes before the dictionary's words, as the counts of the words written
    # with them against those of the words alone.
    joined, alone = defaultdict(float), defaultdict(float)
    for t, found_cuts in analyses.items():
        if found_cuts and not dictionary_word(t):
            clitics, stem = max(found_cuts, key=lambda cut: share.get(cut[1], 0.0))
            joined["+".join(clitics)] += share[t]
            alone["+".join(clitics)] += share.get(stem, 0.0)
    rate = {k: joined[k] / alone[k] for k in joined if alone[k]}

    def function_word(stem):
        return any(pos.get(b, set()) & ARABIC_LITTLE for b in [stem] + arabic_spellings(stem))

    def kept_whole(t):
        """Whether the builder reads [t] whole: a dictionary's word that is more often itself than what it can be cut into."""
        if t in ARABIC_WHOLE or not analyses[t] or any(b in ARABIC_WHOLE for b in arabic_bases(t)):
            return True
        if not dictionary_word(t):
            return False
        # A preposition with its pronoun (بها, لهم) is one word, as a noun with its pronoun is.
        if t[0] in ARABIC_SUFFIXED_PREPOSITIONS and t[1:] in ARABIC_SUFFIXES:
            return True
        # A noun often written with the article is that noun (البرد, اللبن): برد is "cold", لبن "milk", no ب + رد or ل + بن.
        definite = share.get(ARABIC_ARTICLE + t, 0.0)
        if pos[t] & {"noun", "adj"} and definite >= ARABIC_DEFINITE_SHARE * share[t] and definite >= ARABIC_DEFINITE_LEAST:
            return True
        for clitics, stem in analyses[t]:
            margin = ARABIC_ARTICLE_MARGIN if ARABIC_ARTICLE in clitics or ARABIC_FOR_THE in clitics else (
                ARABIC_FUNCTION_MARGIN if function_word(stem) else ARABIC_WHOLE_MARGIN)
            if share[t] < margin * rate.get("+".join(clitics), 0.0) * share.get(stem, 0.0):
                return False
        return True

    whole = {t for t in share if kept_whole(t)}
    lemmas = {t: {l: kind for l, kind in reading(t).items() if l != t} for t in share}
    for form, of in forms.items():
        lemmas.setdefault(form, {l: kind for l, kind in of.items() if l in words})
    # A word of the dictionary that is another's spelling too (الان of الآن) is it where that is commoner.
    for t in share:
        if t in words:
            lemmas[t].update({v: None for v in arabic_spellings(t, hamza_only=True) if v in words})
    lemmas = {t: of for t, of in lemmas.items() if of}
    ARABIC_FORMS.clear()
    ARABIC_FORMS.update(lemmas)
    # A verb is as common as its forms that are no other word's: بنى's (بنيت, يبني), not بن's spelling.
    ARABIC_VERB_MASS.clear()
    for t, of in lemmas.items():
        if len(of) == 1 and t not in words and next(iter(of.values())) is True:
            lemma = next(iter(of))
            ARABIC_VERB_MASS[lemma] = ARABIC_VERB_MASS.get(lemma, 0.0) + share.get(t, 0.0)

    # The reader leaves whole the words the list has (rank), and cuts the rest as arabic_pieces does: the first cut
    # is by wordfreq's ranks, of the words kept whole only, the letters in front taken as the commonest.
    ordered = sorted(share, key=lambda w: -share[w])
    ranks = {w: i + 1 for i, w in enumerate(ordered) if w in whole}
    ranks.update({c: 1 for c in ARABIC_CLITICS})
    # The words of the dictionary among them are the headwords to be.
    heads = {w: r for w, r in ranks.items() if w in words}
    lexicon = pack | whole
    text = label = None
    cuts = {}
    for round_ in range(ARABIC_ROUNDS + 1):
        known, rank = lexicon.__contains__, ranks.get
        changed = 0.0
        pieces = []
        for name, counts, source_label in found:
            out = defaultdict(int)
            total = sum(counts.values())
            for token, count in counts.items():
                token = ARABIC_MARKS.sub("", token)
                if not is_wordlike(token):
                    continue
                cut = [token] if token in whole else arabic_pieces(token, known, rank, head=heads.get)
                if cuts.get(token, cut) != cut:
                    changed += count / total
                cuts[token] = cut
                if token in ARABIC_CONTEXT_WORDS:
                    # The reader cuts فقد and فهم by the word after them; counted whole for the share it leaves whole.
                    stem, kept = ARABIC_CONTEXT_WORDS[token]
                    out[token] += count * kept
                    out["ف"] += count * (1 - kept)
                    out[stem] += count * (1 - kept)
                    continue
                for piece in cut:
                    out[piece] += count
            pieces.append((name, dict(out), source_label))
        print(f"ar round {round_}: {changed / len(found):.2%} of words cut otherwise", file=sys.stderr)
        if round_ and changed / len(found) < 0.0005 or round_ == ARABIC_ROUNDS:
            break
        # A word kept whole that the reader could cut must be in the list for the reader to leave it whole.
        required = {t for t in whole if analyses.get(t)}
        text, label = build_list("ar", pieces, size, required=required, cut={t for t, c in cuts.items() if c != [t]} | bound)
        listed, ranks = list_ranks(text)
        heads = list_heads(text)
        lexicon = pack | listed
    return text, label


# Hebrew: the letters written onto the front of a word, as the reader cuts them off (HebrewParser.kt in
# core/domain/.../parse; keep the two the same): the conjunction ו first, then ש, כש, מש or לכש ("that", "when"), then
# a preposition ב, כ, ל or מ, then the article ה, which is not written after ב, כ and ל (בבית is "in the house").
# Each may be missing, one at least is there, and what is left is a word of two letters or more. A word in ו doubles
# it after them (הוועדה is ה + וועדה), and the doubled spelling is looked up as the word (ועדה).
HEBREW_CONJUNCTION = "ו"
HEBREW_RELATIVES = ("ש", "כש", "מש", "לכש")
HEBREW_PREPOSITIONS = ("ב", "כ", "ל", "מ")
HEBREW_ARTICLE = "ה"
HEBREW_CLITICS = {HEBREW_CONJUNCTION, *HEBREW_RELATIVES, *HEBREW_PREPOSITIONS, HEBREW_ARTICLE}
# The pronouns joined to the end of a word (ביתו, דרכי, עבודתה, ספריהם), longest first. Before one, a word's last letter
# is not written in its final shape (דרכי of דרך) and its ה is written ת (עבודתו of עבודה).
HEBREW_SUFFIXES = ("יהם", "יהן", "יכם", "יכן", "ינו", "הם", "הן", "כם", "כן", "נו", "ני", "יו", "יה", "יך", "ו", "ה", "ך", "י")
HEBREW_FINALS = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף", "צ": "ץ"}
HEBREW_NONFINALS = {final: letter for letter, final in HEBREW_FINALS.items()}
# The vowel points and cantillation, which unvocalised text leaves out and the reader matches without.
HEBREW_MARKS = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]")
# An apostrophe after a Hebrew letter is the geresh (ג'ינס, פרופ'), a double quote between two the gershayim (צה"ל).
HEBREW_GERESH = re.compile("(?<=[\u05d0-\u05ea])['\u2019]")
HEBREW_GERSHAYIM = re.compile('(?<=[\u05d0-\u05ea])"(?=[\u05d0-\u05ea])')
HEBREW_WORD_COST = 4.0
HEBREW_UNRANKED = 50_000


def hebrew_spelled(text):
    """[text] as the reader matches it: without points, with the geresh and gershayim as the Hebrew signs (ג׳ינס, צה״ל)."""
    return HEBREW_GERSHAYIM.sub("\u05f4", HEBREW_GERESH.sub("\u05f3", HEBREW_MARKS.sub("", text)))


# Yiddish points and rafe (פֿ, אַ, ײַ, שׂ), but not the maqaf; and the ligatures, which unpointed text writes as two letters.
YIDDISH_MARKS = re.compile("[\u05b0-\u05bd\u05bf-\u05c7]")
YIDDISH_LIGATURES = str.maketrans({"\u05f0": "\u05d5\u05d5", "\u05f1": "\u05d5\u05d9", "\u05f2": "\u05d9\u05d9"})
YIDDISH_UNPOINTED_GLOSS = re.compile("[Uu]npointed form of ([\u05b0-\u05f4]+)")


def yiddish_unpointed(word):
    """[word] as unpointed text writes it: פֿון as פון, זײַן as זיין."""
    return YIDDISH_MARKS.sub("", word).translate(YIDDISH_LIGATURES)


def yiddish_spellings(freq, overrides, is_word, lemmas, found=None):
    """
    The YIVO word each unpointed spelling of the counts is, for OVERRIDES: one the pack calls the unpointed form of a word
    and has no sense of its own for (פון of פֿון, וואס of וואָס), or one it lacks whose pointed spelling it has (האט of האָט,
    האבן of האָבן). Of several, YIDDISH_UNPOINTED's or the commonest; an unpointed spelling the pack has as a word or form
    (זיי, די, קען) is standard and stays. Only a word of the list's kinds or a form of one is gone to, not a name (ישׂראל).
    """
    db = sqlite3.connect(os.path.join(DICTIONARIES, "yi-en.sqlite"))
    own, unpointed_of, pointed = set(), defaultdict(set), defaultdict(set)
    for word, senses in db.execute("SELECT word_lc, senses FROM entries"):
        for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
            spelled = YIDDISH_UNPOINTED_GLOSS.match(gloss)
            if spelled:
                unpointed_of[word].add(spelled.group(1))
            else:
                own.add(word)
        if yiddish_unpointed(word) != word:
            pointed[yiddish_unpointed(word)].add(word)
    forms = set()
    for (form,) in db.execute("SELECT form_lc FROM forms"):
        forms.add(form)
        if yiddish_unpointed(form) != form:
            pointed[yiddish_unpointed(form)].add(form)
    # And the unpointed spellings of the forms frequency_yiddish found, which no pointed word of the pack has.
    for form, to in (found or {}).items():
        pointed[form].add(to)
    moved = {}
    for form in freq:
        if form in overrides or form in YIDDISH_STANDARD:
            continue
        # A spelling pointed in part (פאַר) the pack may call unpointed too.
        if yiddish_unpointed(form) != form and not (form in unpointed_of and form not in own):
            continue
        if form in YIDDISH_UNPOINTED:
            moved[form] = [YIDDISH_UNPOINTED[form]]
            continue
        if form in unpointed_of and form not in own:
            options = unpointed_of[form]
        elif form in own or form in forms:
            continue
        else:
            options = pointed.get(form)
        options = [o for o in sorted(options or ()) if is_word(o) or lemmas.get(o) or o in overrides]
        if options:
            moved[form] = [max(options, key=lambda o: freq.get(o, 0))]
    return moved


def hebrew_wordlike(text):
    """Hebrew letters, with the geresh and gershayim inside or after them."""
    return bool(re.fullmatch("[\u05d0-\u05ea][\u05d0-\u05ea\u05f3\u05f4]*", text))


def hebrew_analyses(word):
    """Every way [word] is the letters in front and a word of two letters or more: ובבית is ו + ב + בית, מהבית מ + ה + בית."""
    out = []
    for conjunction in ("", HEBREW_CONJUNCTION):
        if not word.startswith(conjunction):
            continue
        after = word[len(conjunction):]
        for relative in ("",) + HEBREW_RELATIVES:
            if not after.startswith(relative):
                continue
            rest = after[len(relative):]
            for preposition in ("",) + HEBREW_PREPOSITIONS:
                if not rest.startswith(preposition):
                    continue
                stem = rest[len(preposition):]
                clitics = [c for c in (conjunction, relative, preposition) if c]
                options = [(clitics, stem)]
                if preposition in ("", "מ") and stem.startswith(HEBREW_ARTICLE):
                    options.append((clitics + [HEBREW_ARTICLE], stem[1:]))
                out.extend((c, s) for c, s in options if c and len(s) >= 2)
    return out


def hebrew_bases(word):
    """The words [word] may be with a pronoun after it: דרך of דרכי, ארץ of ארצו, עבודה of עבודתו, בית of ביתה."""
    out = []
    for suffix in HEBREW_SUFFIXES:
        base = word[:-len(suffix)]
        if not word.endswith(suffix) or len(base) < 2:
            continue
        base = base[:-1] + HEBREW_FINALS.get(base[-1], base[-1])
        out.append(base)
        if base.endswith("ת"):
            out.append(base[:-1] + "ה")
    return out


def hebrew_spellings(stem):
    """[stem] as written after the letters in front, and as the word it is when that doubles its first ו (וועדה, ועדה)."""
    return [stem, stem[1:]] if stem.startswith("וו") and len(stem) > 3 else [stem]


def hebrew_pieces(word, known, rank, head=None):
    """
    A Hebrew word cut as the reader cuts it: the letters in front of it and the word they are on (ובבית is ו + ב + בית),
    when that word is one the lexicon [known] knows, as it is, with its ו doubled, or with a pronoun after it (לביתו).
    A word the frequency list has ([rank] is a word's rank in it) stays whole (הלך, לפני, שלום, להיות), and so may a
    headword of the list ([head] is its rank as one) with a pronoun after it (שלה of של, ביתה of בית), and a form of
    the list with one where no cut leaves a word of the list. Of the cuts and that, the one whose word is the most
    common wins, by the costs SegmentingParser gives Chinese words, the letters in front costing the log of their rank
    alone. After the conjunction a word of the list is cut no further (ולפני is ו + לפני). A word only a dictionary has
    stays whole unless a cut leaves a word of the list (לייבא is no ל + ייבא).
    """
    if rank(word):
        return [word]
    best, cut, after_listed = None, [word], False
    owned = min((head(b) for b in hebrew_bases(word) if head and head(b)), default=None)
    if owned:
        best, after_listed = math.log(owned) + HEBREW_WORD_COST, True
    for clitics, stem in hebrew_analyses(word):
        if len(clitics) > 1 and clitics[0] == HEBREW_CONJUNCTION and rank(word[1:]):
            continue
        spellings = hebrew_spellings(stem)
        bases = spellings + [b for s in spellings for b in hebrew_bases(s)]
        ranked = next((rank(b) for b in bases if rank(b)), None)
        if ranked is None and not any(known(b) for b in bases):
            continue
        if ranked:
            after_listed = True
        cost = sum(math.log(rank(c) or HEBREW_UNRANKED) for c in clitics) + math.log(ranked or HEBREW_UNRANKED) + HEBREW_WORD_COST
        if best is None or cost < best:
            best, cut = cost, clitics + [stem]
    if best is None or known(word) and not after_listed:
        return [word]
    # Nor is a form of the list with a pronoun after it cut where no cut leaves a word of the list.
    if not after_listed and any(rank(b) and not any(rank(c) for c in hebrew_bases(b)) for b in hebrew_bases(word)):
        return [word]
    return cut


# The pack's entries glossed as another word's form: "to-infinitive of", "plural indefinite form of", "present participle
# and present tense of", "singular form of ... with ... as possessor" (HEBREW_FORM_GLOSS), each of the word it names
# (HEBREW_FORMS_OF). An entry with a sense of its own (HEBREW_OWN) is a word too, but for a participle's verb senses
# (יודע "is informed" beside "knows"); one glossed only as a word with the article (הבית, הדבר) is that word cut
# (HEBREW_DEFINITE). Filled by hebrew_glossed.
HEBREW_FORM_GLOSS = re.compile(
    r"\b(?:form|infinitive|participle|tense|conjugation\)?|imperative|cohortative|spelling|construct|plural|singular|definite)"
    r"\b[^:;.]*?\bof\s+([\u05d0-\u05ea][\u05d0-\u05ea\u0591-\u05c7\u05be\u05f3\u05f4]*)", re.I)
HEBREW_NO_FORM_GLOSS = re.compile(r"\b(?:synonym|verbal noun|equivalent|abbreviation|diminutive|acronym)\b", re.I)
HEBREW_FORMS_OF = defaultdict(set)
HEBREW_OWN = set()
HEBREW_DEFINITE = set()
HEBREW_PARTICIPLES = set()
# The pack's forms (its forms table and the entries glossed as forms) that begin as the letters in front do, filed under
# each word, which texts seldom write but the reader must find whole (למדה, לעשות); the doubled ו's spellings counted
# (וועדה of ועדה); and the forms build_hebrew cuts. Filled by build_hebrew.
HEBREW_RARE = defaultdict(list)
HEBREW_DOUBLED = {}
# The words the pack has only with the article, as forms (הבתים of בית): without it they are that word's forms too (בתים).
HEBREW_INFERRED = defaultdict(set)
# The kinds of word the article goes on, and a preposition.
HEBREW_ARTICLE_KINDS = {"noun", "adj", "num", "pron", "det"}
HEBREW_PREPOSITION_KINDS = {"noun", "adj", "num", "pron", "det", "prep", "adv", "name"}
HEBREW_ROUNDS = 4
# How common the word simplemma names for a form must be, against the word a cut leaves, for the form to be read whole;
# and how much more common the form than the letters in front and that word make it (kept_whole in build_hebrew).
HEBREW_LEMMA_SHARE = 0.2
HEBREW_WHOLE_MARGIN = 3.0


def hebrew_glossed(db):
    """Fills HEBREW_FORMS_OF, HEBREW_OWN, HEBREW_DEFINITE and HEBREW_PARTICIPLES from the pack's glosses, once."""
    if HEBREW_FORMS_OF or HEBREW_OWN:
        return
    rows = [(w, p, json.loads(s)) for w, p, s in db.execute("SELECT word_lc, pos, senses FROM entries")]
    entries = {w for w, _, _ in rows}
    for word, p, senses in rows:
        if p not in WORD_POS:
            continue
        for gloss in (g for s in senses for g in s.get("glosses", [])):
            form_of = None if HEBREW_NO_FORM_GLOSS.search(gloss) else HEBREW_FORM_GLOSS.search(gloss)
            target = hebrew_spelled(form_of.group(1)).rstrip("\u05be") if form_of else None
            if not form_of or target == word or not (target in entries or target in HEBREW_CLITICS):
                HEBREW_OWN.add(word)
                continue
            HEBREW_FORMS_OF[word].add(target)
            if "definite" in gloss[:form_of.start(1)] and "indefinite" not in gloss[:form_of.start(1)]:
                HEBREW_DEFINITE.add(word)
            if "participle" in gloss[:form_of.start(1)] and p == "verb":
                HEBREW_PARTICIPLES.add(word)
    # A participle's verb senses are its passive's or another verb's spelled alike (יודע "is informed"): it is the verb's.
    for word in HEBREW_PARTICIPLES:
        if not any(p != "verb" and any(not HEBREW_FORM_GLOSS.search(g) for s in senses for g in s.get("glosses", []))
                   for w, p, senses in rows if w == word):
            HEBREW_OWN.discard(word)
    HEBREW_DEFINITE.difference_update(HEBREW_OWN)


def hebrew_inflects(word, form):
    """
    Whether [form] can be [word] inflected, by their letters without ו and י: the word's begin the form's (מקומות of מקום,
    לילות of לילה, הלכנו of הלך), or follow the ל of an infinitive or the מ of a participle (לקבל and מקבל of קיבל, which
    is a hif'il's ה: מרגיש of הרגיש). The same letters spelled otherwise are a look-alike (ביום, not ביים's; שהם, not
    שוהם's), but for the word itself with letters after it (בעלי of בעל).
    """
    word = word[:-1] + HEBREW_NONFINALS.get(word[-1], word[-1])
    bare, letters = re.sub("[וי]", "", word), re.sub("[וי]", "", form)
    if bare == letters:
        return form.startswith(word)
    stem = bare[:-1] if bare.endswith("ה") and len(bare) > 2 else bare
    if letters.startswith(stem):
        return True
    if letters[:1] in "למ" and (letters[1:].startswith(stem) or stem[:1] == "ה" and letters[1:].startswith(stem[1:])):
        return "verbal"
    return False


def build_hebrew(found, size):
    db = sqlite3.connect(os.path.join(DICTIONARIES, "he-en.sqlite"))
    # As the reader's lexicon has them with the pack installed (Dictionary.sq's selectWords).
    pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    hebrew_glossed(db)
    pos = defaultdict(set)
    for word, p in db.execute("SELECT word_lc, pos FROM entries"):
        pos[word].add(p)
    table = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        table[form].add(hebrew_spelled(lemma))
    HEBREW_INFERRED.clear()
    for form, of in table.items():
        if form.startswith(HEBREW_ARTICLE) and len(form) > 3 and form[1:] not in pack:
            HEBREW_INFERRED[form[1:]] |= of
    known_stems = pack | set(HEBREW_INFERRED)
    # simplemma's words for the counted forms the pack lacks (בתים of בית), which the letters in front may be on (הבתים).
    lemmatizer = simplemma_for("he")
    guessed = {}

    def guess(w):
        if w not in guessed:
            lemma = lemmatizer.lemmatize(w) if lemmatizer and w in share and lemmatizer.is_known(w) else None
            guessed[w] = {lemma} if lemma in pos or lemma == w else set()
        return guessed[w]
    share = defaultdict(float)
    for _, counts, _ in found:
        total = sum(counts.values())
        for token, count in counts.items():
            token = hebrew_spelled(token)
            if hebrew_wordlike(token):
                share[token] += count / total / len(found)

    def words_of(w):
        """The words [w] is, itself and those it is a form of."""
        return ({w} if w in pos else set()) | table.get(w, set()) | HEBREW_FORMS_OF.get(w, set()) | HEBREW_INFERRED.get(w, set()) | guess(w)

    def fits(clitics, stem):
        """Whether the letters in front go on [stem]: the article on a noun, an adjective or a pronoun, a preposition on no verb."""
        kinds = {k for s in hebrew_spellings(stem) for w in words_of(s) for k in pos.get(w, ())}
        if not kinds:
            return True
        if clitics[-1] == HEBREW_ARTICLE:
            return bool(kinds & HEBREW_ARTICLE_KINDS) or stem in HEBREW_PARTICIPLES
        if clitics[-1] in HEBREW_PREPOSITIONS:
            return bool(kinds & HEBREW_PREPOSITION_KINDS)
        return True

    def analyses(t):
        return [(c, s) for c, s in hebrew_analyses(t)
                if any(v in known_stems or guess(v) for v in hebrew_spellings(s)) and fits(c, s)]

    # How often each run of letters in front comes before the words, as the counts of the forms the pack lacks written with
    # them against those of the words alone.
    joined, alone = defaultdict(float), defaultdict(float)
    for t in share:
        found_cuts = [] if t in pack else analyses(t)
        if found_cuts:
            clitics, stem = max(found_cuts, key=lambda cut: share.get(cut[1], 0.0))
            joined["+".join(clitics)] += share[t]
            alone["+".join(clitics)] += share.get(stem, 0.0)
    rate = {k: joined[k] / alone[k] for k in joined if alone[k]}

    def kept_whole(t):
        """
        Whether the builder reads [t] whole: a word of the dictionary, or a form of it but its word with letters in front
        (הזיכרון of זיכרון is ה + זיכרון), or a word no letters in front can be cut off; not a word glossed only as
        another with the article (הבית). A form the pack lacks is whole where simplemma knows it as the form of a word
        that no cut leaves (hebrew_inflects), not much rarer than the cut's word, and it is more common than the letters
        in front and that word make it (rate): מקומות of מקום, no מ + קומות; but ביום is ב + יום, not ביים's, שכתבתי
        ש + כתבתי, not שכתב's, and הבנים ה + בנים, not הבנה's. A verb's infinitive is ל and the verb's form (לבוא, בוא
        of בא), not ל and a word. The words read otherwise by hand are HEBREW_WHOLE and HEBREW_CUT.
        """
        if t in HEBREW_CUT:
            return False
        found_cuts = analyses(t)
        if t in HEBREW_WHOLE or not found_cuts:
            return True
        if t in HEBREW_DEFINITE:
            return False
        if t in HEBREW_OWN or t in HEBREW_FORMS_OF:
            return True
        if t in table:
            return not any(c == [HEBREW_ARTICLE] or words_of(v) & table[t] for c, s in found_cuts for v in hebrew_spellings(s))
        lemmas = {l for l in guess(t) if hebrew_inflects(l, t)}
        verbs = {l for l in lemmas if "verb" in pos.get(l, ()) and hebrew_inflects(l, t) == "verbal"}
        same = {(c[-1], s): lemmas & {w for v in hebrew_spellings(s) for w in words_of(v)} for c, s in found_cuts}
        # An infinitive is ל and its verb's form (לבוא, בוא of בא; לדבר, דבר of דיבר; להרגיש, no ל + ה + רגיש): the verb's.
        # But ל and the verb spelled as a noun (לצבא, לנהג, לזכר) is ל and the noun.
        if any(clitic == "ל" and any(l != stem or stem.startswith(HEBREW_ARTICLE) or "noun" not in pos[l] for l in of & verbs)
               for (clitic, stem), of in same.items()):
            return True
        if not lemmas or any(same.values()):
            return False
        return all(max(share.get(l, 0.0) for l in lemmas) >= HEBREW_LEMMA_SHARE * share.get(s, 0.0)
                   and share[t] >= HEBREW_WHOLE_MARGIN * rate.get("+".join(c), 0.0) * share.get(s, 0.0) for c, s in found_cuts)

    whole = {t for t in share if kept_whole(t)}
    cut_forms = {f for f in pack if hebrew_wordlike(f) and not kept_whole(f)}
    # The forms of the pack in letters that the reader may take for those in front, under each word they are of.
    HEBREW_RARE.clear()
    for form in sorted(set(table) | set(HEBREW_FORMS_OF)):
        if form[:1] in "והבכלמש" and form not in cut_forms and hebrew_wordlike(form) and not (form in HEBREW_OWN and form in pos):
            for lemma in sorted(table.get(form, set()) | HEBREW_FORMS_OF.get(form, set())):
                if lemma != form:
                    HEBREW_RARE[lemma].append(form)

    ordered = sorted(share, key=lambda w: -share[w])
    ranks = {w: i + 1 for i, w in enumerate(ordered) if w in whole}
    ranks.update({c: 1 for c in HEBREW_CLITICS})
    heads = {w: r for w, r in ranks.items() if w in pos}
    lexicon = pack | whole
    text = label = None
    cuts = {}
    for round_ in range(HEBREW_ROUNDS + 1):
        known, rank = lexicon.__contains__, ranks.get
        changed = 0.0
        pieces = []
        HEBREW_DOUBLED.clear()
        for name, counts, source_label in found:
            out = defaultdict(int)
            total = sum(counts.values())
            for token, count in counts.items():
                token = hebrew_spelled(token)
                if not hebrew_wordlike(token):
                    continue
                cut = [token] if token in whole else hebrew_pieces(token, known, rank, head=heads.get)
                if cuts.get(token, cut) != cut:
                    changed += count / total
                cuts[token] = cut
                for piece in cut:
                    out[piece] += count
                stem = cut[-1]
                if len(cut) > 1 and len(hebrew_spellings(stem)) > 1 and stem not in pack and stem[1:] in lexicon:
                    HEBREW_DOUBLED[stem] = stem[1:]
            pieces.append((name, dict(out), source_label))
        print(f"he round {round_}: {changed / len(found):.2%} of words cut otherwise", file=sys.stderr)
        if round_ and changed / len(found) < 0.0005 or round_ == HEBREW_ROUNDS:
            break
        # A word kept whole that the reader could cut must be in the list for the reader to leave it whole.
        required = {t for t in whole if any(any(known(v) for v in hebrew_spellings(s)) for _, s in hebrew_analyses(t))}
        text, label = build_list("he", pieces, size, required=required,
                                 cut={t for t, c in cuts.items() if c != [t]} | cut_forms | HEBREW_CUT)
        listed, ranks = list_ranks(text)
        heads = list_heads(text)
        lexicon = pack | listed
    return text, label


# The kinds of word (noun, verb...) each Romanian word of the dictionary is with senses of its own, not only as another
# word's form ("am", first-person form of avea; "fu", simple perfect of fi).
# A Bulgarian verb is cited with its reflexive pronoun when it takes one ("нуждая се", "to need"): the reader
# reads the pronoun as a word of its own, so the verb is the word before it.
BULGARIAN_REFLEXIVE = re.compile(" (?:се|си)$")
# The Bulgarian verbs the pack has as verbs of their own ("to stop"), not as another verb's participle.
BULGARIAN_VERBS = set()


# A Macedonian verb is cited with its reflexive pronoun when it takes one ("се сеќава", "to remember"; "смеј се"): the
# reader reads the pronoun as a word of its own, so the verb is the word beside it.
MACEDONIAN_REFLEXIVE = re.compile("^(?:се|си) | (?:се|си)$")
# The kinds of word (noun, verb, adj) each Macedonian word of the dictionary is, filled by load_dictionary.
MACEDONIAN_KINDS = defaultdict(set)
# The endings of a Macedonian verb's person forms after its stem (чека: чекам, чекаш, чекаме, чекаат; чекав, чекаше).
MACEDONIAN_PERSON_ENDINGS = {"ам", "аш", "аме", "ате", "аат", "ем", "еш", "еме", "ете", "ат", "им", "иш", "име", "ите", "ев", "ав",
                             "ив", "вме", "вте", "ше", "еше", "аше", "а", "е", "и", "ј", "јте"}


ROMANIAN_KINDS = {}
# The same for Albanian, whose pack files words under look-alikes' declension tables (liri "freedom" under li, qesh
# "to laugh" under ka "ox").
ALBANIAN_KINDS = {}
# An Albanian word with senses of its own keeps its count from a word whose form it is spelled as when text has its own
# forms (lirinë, lirisë of liri) at least this share of it, or when it is a little word of a kind the other is not (nga).
ALBANIAN_OWN_FORMS = 0.05
ALBANIAN_UNINFLECTED = {"adv", "prep", "conj", "particle", "intj"}
ROMANIAN_FORM_GLOSS = re.compile(r"\bof ([^\W\d_]+)")
# A noun or verb the other kind's form is spelled as (fiu "son" and să fiu; cost and the verb costa) keeps its count when
# text has its own forms (fiul, costul) at least this share of it.
ROMANIAN_OWN_FORMS = 0.05
# A verb spelled as a noun's articled form (urma, the trace and to follow; lupta) gives the noun this share of it.
ROMANIAN_ARTICLED_SHARE = 0.8
# A word spelled as a verb's past participle is the verb's in text when the verb's own spelling is at least this share as
# common (lucra and lucrat); an adjective whose verb is rare (potrivit, obișnuit, fericit) keeps it.
ROMANIAN_PARTICIPLE_VERB = 0.1


def romanian_kinds(db, lemmas):
    """Each Romanian word's kinds whose senses are not all glossed as a form of a word its forms rows name."""
    senses = defaultdict(list)
    for word, p, text in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if p in WORD_POS:
            senses[word, p] += [" ".join(s.get("glosses", [])) for s in json.loads(text)]
    kinds = defaultdict(set)
    for (word, p), glosses in senses.items():
        kinds.setdefault(word, set())
        if not all(set(ROMANIAN_FORM_GLOSS.findall(g)) & set(lemmas.get(word, ())) for g in glosses):
            kinds[word].add(p)
    return kinds


# Finnish: a word of the dictionary spelled as a commoner word's form (muisti "memory" and muisti "remembered", kerros
# "floor" and kerro+s, sataa "rains" and sata's partitive, seinä, lähde, tuki) keeps its own forms (muistiin, kerroksen,
# satoi), and its spelling is shared by how common each word's own forms are when its own are at least this share of it.
FINNISH_KINDS = {}
FINNISH_OWN_FORMS = 0.05
# A word known only as a colloquial or dialectal pronoun (mä, sä, mää), an interjection, or in archaic or rare senses
# (anne, "gift") never takes the spelling of a word that has senses of its own (musta "black", anteeksi, suksi).
FINNISH_PLAIN = {}
FINNISH_MARGINAL_TAGS = {"colloquial", "dialectal", "archaic", "obsolete", "rare", "nonstandard"}
# A verb's participles and verbal noun (tehtävä, tuleva, tehnyt, tehty, uskomaton, tekeminen) and an adjective's or
# adverb's comparative and superlative (vanhempi, korkein, enemmän) stay their word's, whatever senses of their own the
# dictionary gives them.
FINNISH_VERB_DERIVED = ("va", "vä", "nut", "nyt", "neet", "ttu", "tty", "tu", "ty", "maton", "mätön", "minen")
FINNISH_GRADED = ("mpi", "mmin", "mmän", "iten")
# Estonian goes by the same rule (looma "to create" and loom's genitive, hool "care" and hoog's adessive, kanal "channel"
# and kana's, kuul "bullet", joon "line", varas "thief", alus, vanus, lihas). Its participles and verbal noun (elav,
# olnud, tehtud, uskumatu, tegemine) and comparatives and superlatives (parem, suurim, kõrgemale) stay their word's, but
# the comparatives with senses of their own (vanem "parent", enam "anymore") are words. Icelandic keeps a word's own
# forms by the rule too (sumarið, sumrin of sumar "summer", whose spelling sumir shares), though icelandic_shares shares
# its spellings.
FINNIC_OWN_SENSES = ("fi", "et", "is")
ESTONIAN_VERB_DERIVED = ("v", "nud", "tud", "dud", "nu", "tu", "du", "matu", "mata", "mine")
ESTONIAN_GRADED = ("m", "mini", "malt")
ESTONIAN_OWN_GRADED = {"vanem", "enam"}
# The reflexive pronoun's stems the pack has as nouns of their own (enda, enese) are ise's, with their forms; surnu "a
# dead person" is surnud's, and tõtt ("a hurry" to the pack) tõsi's partitive.
ESTONIAN_NOT_OWN = {"enda", "enese", "surnu", "tõtt"}
# simplemma gives an Estonian participle the pack lacks (lõppenud, relvastatud) as a noun in -nu or -tu (lõppenu,
# relvastatu): it is its verb's (lõppema, relvastama), found by the regular stem or, for these, by hand.
ESTONIAN_PARTICIPLE_VERBS = {
    "neetu": "needma", "kaetu": "katma", "laetu": "laadima", "praetu": "praadima", "pakitu": "pakkima",
    "topitu": "toppima", "kästu": "käskima", "lõhutu": "lõhkuma", "töödeldu": "töötlema", "taibanu": "taipama",
    "puhanu": "puhkama", "vestelnu": "vestlema", "suhelnu": "suhtlema", "tüüdanu": "tüütama", "lakanu": "lakkama",
    "kistu": "kiskuma",
}
# Caritive adjectives in -tu that the regular stem would take for a verb's participle (armutu "merciless", not armuma's;
# kohatu, valutu, piiritu).
ESTONIAN_CARITIVES = {
    "kohatu", "hambutu", "valutu", "vallatu", "piiritu", "armutu", "vääritu", "nurjatu", "sõnatu", "riivatu",
    "maitsetu", "kaitsetu", "värvitu",
}
# A participle of a verb written as two words (lugu pidama, maha jätma) is its adjective in -nud or -tud (lugupeetud).
ESTONIAN_PARTICIPLE_ADJECTIVES = {
    "lugupeetu", "väljaarvatu", "mahajäetu", "kokkulepitu", "allesjäänu", "järelejäänu", "tõestisündinu", "esmasündinu",
    "ülestõusnu", "väljasurnu", "isehakanu", "vastuvõetu", "ettevalmistatu",
}


# Icelandic: the pack's Wiktionary tables give a verb its past and participles only (14 of its 3,399 verbs have a
# present), so byrjar, hjálpar, leggur and á went to nouns spelled so (byr, hjálp, leggur) or were lost. An Icelandic
# word's forms come from BÍN instead, the Árni Magnússon Institute's Database of Modern Icelandic Inflection (CC BY-SA
# 4.0): every form of the words of its core vocabulary (DMII Core), with its grammatical tags, but not names (they are
# capitalised), the forms it grades obsolete or rare (0) nor the bare imperative (far, kom, ráð, tak: old and literary,
# and spelled as nouns). A word of the pack that BÍN lacks keeps the pack's forms. A form of several of BÍN's words is
# shared by how common each word is and how common its tags are in text (icelandic_shares): sumar "summer" against
# sumir's feminine, gata "street" against geta's dative, borða against borð's genitive, staða against staður's.
ICELANDIC_BIN_URL = "https://repository.clarin.is/repository/xmlui/bitstream/handle/20.500.12537/162/DMII-comprensive-21.10.zip"
ICELANDIC_BIN = os.path.join("bin-dmii", "DMII-comprensive-21.10.zip")
ICELANDIC_BIN_KINDS = {
    "kk": "noun", "kvk": "noun", "hk": "noun", "lo": "adj", "so": "verb", "ao": "adv", "fs": "prep", "fn": "pron",
    "pfn": "pron", "afn": "pron", "st": "conj", "uh": "intj", "to": "num", "rt": "adj", "gr": "article", "nhm": "particle",
}
ICELANDIC_BIN_WORDS = {}
# Each form's BÍN words, with the tags it has as each ({form: {word: {(class, tag)}}}), once load_dictionary has
# placed the middle voice.
ICELANDIC_TAGS = {}
# The little words, whose one spelling is all their uses (gegn, milli, vegna, rétt "just"): they keep it.
ICELANDIC_LITTLE = {"prep", "adv", "conj", "intj", "particle"}
# FrequencyWords' Icelandic subtitles were read as ISO 8859-4, which puts đ, ū, ķ, ũ where Latin-1 has ð, þ, ó, ý
# ("ūađ" for "það", "fķlk" for "fólk"): over a quarter of its words.
ICELANDIC_MOJIBAKE = str.maketrans("đūķũĐŪĶŨ", "ðþóýÐÞÓÝ")

# Latin: the pack's verbs (not the participles it gives entries of their own, dictus, natus). A verb spelled as a commoner
# word's form (ludo, the dative of ludus; eo, is's; libero, numero, regno, loco; visito, viso's imperative) gives that word
# its spelling, but its own forms (ludit, ire, liberavit, numeratur, visitavit) stay its: they are no forms of the other.
LATIN_VERBS = set()

# Tagalog. The pack gives a verb's aspect forms (naging, nangyari, gumagamit, ibinigay) and a word's ligatured forms
# (ating, iyong) entries of their own, glossed only as that ("complete aspect of maging", "ligatured form of atin"):
# they are forms of the word the gloss names (TAGALOG_FORMS_OF), not words. TAGALOG_LIGATURED has every entry's
# "ligatured form" words, TAGALOG_ASPECTS the words with an aspect gloss.
TAGALOG_FORM_GLOSS = re.compile(r"^(?:((?:complete|progressive|contemplative|recently complete) aspect)|ligatured form) of ([^\W\d_][\w'-]*)")
TAGALOG_FORMS_OF = {}
TAGALOG_LIGATURED = defaultdict(set)
TAGALOG_ASPECTS = set()
# The linker -ng (-g after n) is written onto the word before it (isang, walang, kanyang, akong; taong of tao and of
# taon, ating of atin), and counts for that word; but these, spelled so, are words of their own ("only", "while",
# "like", "probably", "to become", "as ... as").
TAGALOG_LINKER_OWN = {"lamang", "habang", "parang", "malamang", "maging", "kasing"}
# And these, which the pack has as rare words (batang "log", kang and pong mahjong sets, silang "birth", bang the
# sound), are mostly the linked word in texts.
TAGALOG_LINKER_FORMS = {"batang", "bang", "kang", "pong", "silang"}
TAGALOG_LINKER_SHARE = 0.1
TAGALOG_VOWELS = "aeiou"
# The words a verb missing from the pack may be made from (sigaw for sumigaw, sumisigaw, sisigaw).
TAGALOG_ROOT_KINDS = {"noun", "adj", "verb", "adv"}
# An infinitive the pack lacks heads its verb only if texts write it as often as this share of its forms (sumigaw, not
# maggawa, which paggawa "making" would take).
TAGALOG_INFINITIVE_SHARE = 0.02


def tagalog_reduplicated(root):
    """The first syllable a Tagalog verb repeats for its progressive and contemplative aspects (si of sigaw, a of
    alis, ta of trabaho), or None."""
    if root[0] in TAGALOG_VOWELS:
        return root[0]
    if root[1] in TAGALOG_VOWELS:
        return root[:2]
    if len(root) > 2 and root[2] in TAGALOG_VOWELS:
        return root[0] + root[2]
    return None


def tagalog_infixed(infix, stem):
    """-um- or -in- put after a stem's first consonant (sumigaw, ginamit), or before it begins with a vowel (umalis)."""
    return infix + stem if stem[0] in TAGALOG_VOWELS else stem[0] + infix + stem[1:]


def tagalog_suffixed(root, suffix):
    """A root's spellings with -in or -an: after a vowel also with h (basahin, but piliin), and with its last o as u
    before a final consonant (tukuyin of tukoy)."""
    stems = [root]
    if root[-1] not in TAGALOG_VOWELS and root[-2:-1] == "o":
        stems.append(root[:-2] + "u" + root[-1])
    out = []
    for stem in stems:
        out.append(stem + suffix)
        if stem[-1] in TAGALOG_VOWELS:
            out.append(stem + "h" + suffix)
    return out


def tagalog_paradigms(root):
    """
    A Tagalog root's verbs by their affixes, each as its infinitive's spellings, its other aspect forms and the word they
    are without a verb (or None): -um- (sumigaw, sumisigaw, sisigaw), mag- (nagsimula, nagsisimula, magsisimula), ma-,
    maka-, magpa-, maki-, -in (ginamit, ginagamit, gagamitin of gamitin), -an (tinandaan of tandaan), i- (ibinigay,
    ibinibigay, ibibigay) and ipa-; the adjectives in nakaka- (nakakatawa "funny"), which are words; the root's
    superlative (pinakamahusay) and its adjective's intensive (napakahusay of mahusay); and its noun in pag- (paggamit,
    pagsisimula), its verb's. Where two take a form alike, the earlier.
    """
    again = tagalog_reduplicated(root)
    if not again:
        return []
    twice = again + root
    vowel = root[0] in TAGALOG_VOWELS
    hyphen = ["-", ""] if vowel else [""]
    out = [([tagalog_infixed("um", root)], [tagalog_infixed("um", twice), twice])]
    for prefix in ("mag", "ma", "maka", "magpa", "maki"):
        done = "n" + prefix[1:]
        # mag- is written with a hyphen before a vowel (mag-aral, nag-aaral), and often without.
        joins = hyphen if prefix == "mag" else [""]
        out.append(([prefix + j + root for j in joins], [f for j in joins for f in (done + j + root, done + j + twice, prefix + j + twice)]
                    + ([prefix + "ka" + root] if prefix == "maka" else []) + (["napaka" + root] if prefix == "ma" else [])))
    out.append((["nakaka" + root], []))
    infinitives = tagalog_suffixed(root, "in")
    done = [tagalog_infixed("in", root)] + (["ni" + root] if root[0] in "lyw" else [])
    out.append((infinitives, done + [tagalog_infixed("in", twice)] + [again + f for f in infinitives]))
    infinitives = tagalog_suffixed(root, "an")
    out.append((infinitives, [f for i in infinitives for f in (tagalog_infixed("in", i), tagalog_infixed("in", again + i), again + i)]))
    done = ["i" + tagalog_infixed("in", root)] + (["ini" + root] if vowel or root[0] in "hlyw" else [])
    out.append((["i" + root], done + ["i" + tagalog_infixed("in", twice), "i" + twice]
                + (["ini" + twice] if vowel or root[0] in "hlyw" else [])))
    out.append((["ipa" + root], ["ipina" + root, "ipinapa" + root, "ipapa" + root]))
    out.append(([root], ["pinaka" + root, "napaka" + root]))
    # The noun in pag- is its verb's: with the first syllable twice, mag-'s (pagtatayo of magtayo), and else mag-'s or
    # -um-'s (pagbuo of bumuo); without a verb, the root's.
    out.append((["mag" + j + root for j in hyphen], ["pag" + j + twice for j in hyphen], root))
    out.append((["mag" + j + root for j in hyphen] + [tagalog_infixed("um", root)], ["pag" + j + root for j in hyphen], root))
    return [paradigm if len(paradigm) == 3 else (*paradigm, None) for paradigm in out]


# Irish. The pack has entries for some forms, glossed only as that (tá "present indicative ... of bí", bhí, beidh, táim;
# ba "past/conditional affirmative of is"; cuir the noun, "vocative/genitive singular of cur"): such an entry is a form of
# the word its gloss names (IRISH_FORMS_OF) and, without a sense of its own, no word. IRISH_VERBS has the verbs with a
# sense of their own.
IRISH_FORM_TERMS = (r"(?:first|second|third)-person|singular|plural|masculine|feminine|present|past|future|conditional|"
                    r"imperative|indicative|subjunctive|habitual|analytic|synthetic|autonomous|independent|dependent|"
                    r"relative|direct|indirect|affirmative|negative|interrogative|progressive|genitive|vocative|dative|"
                    r"nominative|lenited|eclipsed|(?:[th]-)?prothesized|form|emphatic|verbal noun|participle|comparative|"
                    r"superlative|alternative|dated|superseded|obsolete|archaic|nonstandard|spelling|tense|mood|and|or")
IRISH_FORM_GLOSS = re.compile(rf"^\s*(?:(?:{IRISH_FORM_TERMS})\b[\s,/;]*)+of ([^\W\d_][\w'-]*)")
IRISH_FORMS_OF = {}
# Armenian's postpositions are words of the list (վրա, դիմաց, մասին), as prepositions are of others'.
ARMENIAN_POS = {"postp"}
# The pack's words with a sense that is no form of another word, as its glosses say.
ARMENIAN_OWN = set()
ARMENIAN_FORM_GLOSS = re.compile(r"^(?:(?:first|second|third)-person|singular|plural|future|perfect|subjunctive/optative|present|participle|"
                                 r"subject|I|II|converb|simultaneous|negative|conjugation|accusative|genitive|dative|passive|voice|"
                                 r"Western Armenian|traditional orthography|spelling|form|syncopic|[\s,/;])+\s*of ([^\W\d_]+)")
# The words sharing an Armenian word's spelling, with their shares (որոշում: the noun and որոշել's participle).
ARMENIAN_SHARED = {}
# Latvian. The pack has thousands of forms as entries of their own, each glossed with its meaning and then the word it is a
# form of: participles ("having plowed; indefinite past active participle of art"), comparatives and superlatives ("blacker;
# indefinite comparative degree of melns"), negated verbs ("to not know; negative form of zināt"), person forms
# ("first-person singular present/past indicative of nespēt") and old spellings. A verb, adjective or noun glossed only so
# is a form of that word (LATVIAN_FORMS_OF), not a word of the list; and so is an adverb or verbal noun made from such a
# form (LATVIAN_MADE_OF: labāk "adverbial form of labāks", neredzēšana "verbal noun of neredzēt"). Adverbs and verbal
# nouns of words (labi of labs, lasīšana of lasīt), reflexive verbs and pronouns stay words.
LATVIAN_FORM_GLOSS = re.compile(r"(?:^|; )[^;]*?\b(?:participle|comparative degree|superlative degree|negative form|alternative form|"
                                r"obsolete form|alternative spelling|indicative|imperative|conjunctive|conditional|debitive)"
                                r"(?: \([^)]*\))? of ([^\W\d_]+)$")
LATVIAN_MADE_GLOSS = re.compile(r"(?:^|; )[^;]*?\b(?:adverbial form|verbal noun) of ([^\W\d_]+)$")
LATVIAN_FORM_KINDS = {"verb", "adj", "noun", "adv"}
LATVIAN_FORMS_OF = {}
LATVIAN_MADE_OF = {}
LATVIAN_OWN = set()
IRISH_VERBS = set()
# The initial mutations, whose form is the word's (bhfear, gcarr, n-am, t-uisce, hÉireann, d'fhan, mo chara): eclipsis
# and the letters put before a vowel, then lenition.
IRISH_ECLIPSIS = (("bhf", "f"), ("mb", "b"), ("gc", "c"), ("nd", "d"), ("ng", "g"), ("bp", "p"), ("dt", "t"), ("ts", "s"),
                  ("n-", ""), ("t-", ""), ("h-", ""), ("d'", ""), ("b'", ""), ("m'", ""))
IRISH_VOWELS = "aeiouáéíóú"


def irish_unmutated(form):
    """The spellings a form may be of a word with an initial mutation: bhfuil of fuil, chuir of cuir, hiad of iad."""
    out = set()
    for prefix, rest in IRISH_ECLIPSIS:
        if form.startswith(prefix) and len(form) > len(prefix) + 1:
            out.add(rest + form[len(prefix):])
    if form[:1] == "h" and form[1:2] in IRISH_VOWELS:
        out.add(form[1:])
    for word in list(out) + [form]:
        if len(word) > 2 and word[1] == "h" and word[0] in "bcdfgmpst":
            out.add(word[0] + word[2:])
    return out - {form}


# Welsh. The pack files forms under words by their spelling alone (da under dod, dyn under bod, llyn under felly, wy under
# hir) and has no entry for the preposition i or the article's yr. A word with a sense of its own (WELSH_OWN) is a form of
# another only when it is that word mutated (gael of cael), glossed as its form (WELSH_FORMS_OF: iddo of i, gallai of gallu)
# or a plural (WELSH_PLURALS: merched of merch, plant of plentyn).
WELSH_FORM_GLOSS = re.compile(r"^\s*(?:\([^)]*\)\s*)?(?:(?:first|second|third)-person|impersonal|present|imperfect|preterite|"
                              r"pluperfect|future|plural)\b[^:“\"]*?\bof ([^\W\d_][\w'-]*)")
WELSH_FORMS_OF = {}
WELSH_OWN = set()
WELSH_PLURALS = set()
# The Maltese pack files nouns and verbs under other words they are no form of: a masculine's feminine counterpart (mara
# "woman" of raġel, omm "mother" of missier, oħt "sister" of ħu) and look-alikes (suq "market" of saq, tul "length" of tal,
# qattus "cat" of qaddis). A noun or verb with a sense that is no other word's form (MALTESE_OWN) keeps its count.
MALTESE_FORM_GLOSS = re.compile(r"^[^,;:()]{0,60}?\b(?:form|spelling|equivalent|noun|participle|plural|singulative|paucal|dual|"
                                r"diminutive|mediopassive|synonym|degree|singular|unit) of \S")
MALTESE_OWN = set()
# A word with these written onto it after an apostrophe is that word and this one (mae'n, i'r, a'i, wedi'u, i'w, a'm, o'th,
# i'ch): the reader keeps it whole, so it stays a form of the first and adds to the second.
WELSH_CLITICS = {"n": "yn", "r": "y", "i": "ei", "u": "eu", "w": "ei", "m": "fy", "th": "dy", "ch": "eich"}
# The initial mutations, as (written, radical): soft, nasal and aspirate, with the g soft mutation drops.
WELSH_MUTATIONS = (("ngh", "c"), ("mh", "p"), ("nh", "t"), ("ng", "g"), ("ph", "p"), ("th", "t"), ("ch", "c"), ("dd", "d"),
                   ("b", "p"), ("d", "t"), ("g", "c"), ("f", "b"), ("f", "m"), ("l", "ll"), ("r", "rh"), ("m", "b"), ("n", "d"))
WELSH_VOWELS = "aeiouwyâêîôûŵŷ"
# How common a word in -yn or -en must be, against its plural, to head it (plentyn plant; not dilledyn dillad).
WELSH_SINGULATIVE_SHARE = 0.1


# The pack glosses a Hindi spelling without the nukta, or another spelling, as a form of the usual one ("nuqtaless form of
# ज़्यादा"): such an entry is a form of that word.
HINDI_VARIANT_GLOSS = re.compile(r"^(?:a )?(?:(?:nuqtaless|alternative|hyperforeign|prothetic) (?:form|spelling)|hyperforeignism) of "
                                 r"(?:Hindi )?(\S+)", re.I)
HINDI_NASAL_CONJUNCT = re.compile("ङ्(?=[कखगघ])|ञ्(?=[चछजझ])|ण्(?=[टठडढ])|न्(?=[तथदध])|म्(?=[पफबभ])")
# The letters the reader reads Hindi words in (PredefinedLanguages.kt): Urdu spellings in web text (میں) are none.
HINDI_LETTERS = re.compile("[a-zA-Z\u0900-\u0963\u0966-\u097f\u200c\u200d]+")
# The Arabic-script letters Malay is also written in (Jawi).
# Gurmukhi letters, vowel signs, tippi and addak, without the digits.
PUNJABI_LETTERS = re.compile("[\u0a01-\u0a65\u0a70-\u0a75]+")
JAWI_LETTERS = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


def hindi_folded(word):
    """A Hindi spelling as written without nukta, with anusvara for chandrabindu and for a nasal consonant before its own
    class (पांच, पाँच; हिन्दी, हिंदी; फिल्म, फ़िल्म; बडा, बड़ा), which texts write either way."""
    return HINDI_NASAL_CONJUNCT.sub("ं", word.replace("\u093c", "").replace("ँ", "ं"))


def hindi_standard(word):
    """How near a Hindi spelling is to the standard one: with nukta and chandrabindu, anusvara for a nasal consonant."""
    return word.count("\u093c") + word.count("ँ") - len(HINDI_NASAL_CONJUNCT.findall(word))


def hindi_glosses(gloss):
    return {g.strip() for g in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", gloss.lower())) if g.strip()}


def hindi_spellings(db, pos, lemmas, common):
    """
    A Hindi entry glossed only as another spelling of a word (ज्यादा of ज़्यादा, फिल्म of फ़िल्म) is that word's form; so is
    a word spelled alike but for nukta, chandrabindu or anusvara that shares a sense with it (यहां of यहाँ), under the more
    standard spelling. Words spelled so with senses apart stay apart (राज "rule", राज़ "secret").
    """
    own, variant_of = defaultdict(set), defaultdict(set)
    for word_lc, p, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if p not in WORD_POS and p != "postp":
            continue
        for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
            variant = HINDI_VARIANT_GLOSS.match(gloss)
            if variant:
                variant_of[word_lc].add(variant.group(1))
            else:
                own[word_lc] |= hindi_glosses(gloss)
    words = {w for w in common if pos[w] & WORD_POS}
    spelled = defaultdict(list)
    for word in words:
        spelled[hindi_folded(word)].append(word)
    standard = lambda group: max(group, key=lambda w: (hindi_standard(w), w))  # noqa: E731
    for word, targets in variant_of.items():
        # The spelling named may be no headword of the pack, which has the word spelled otherwise (बन्दूक़, as बंदूक़).
        targets = {t if t in words else standard(spelled[hindi_folded(t)]) for t in targets if t in words or spelled.get(hindi_folded(t))}
        targets.discard(word)
        if word not in own and targets:
            common.pop(word, None)
            lemmas[word] += sorted(targets - set(lemmas[word]))
    for group in spelled.values():
        group = [w for w in group if w in common]
        best = standard(group) if group else None
        for word in group:
            if word != best and own[word] & own[best]:
                common.pop(word, None)
                lemmas[word].append(best)


# Breton. The pack writes c'h with the modifier apostrophe (lecʼh, cʼhoazh), texts and the reader with the plain one.
def breton_apostrophe(text):
    return text.replace("\u02bc", "'").replace("\u2019", "'")


# The initial mutations, as (written, radical): soft, spirant, hard and mixed. The pack files a mutated spelling under any word
# it may come from (viz under biz, not miz; vont under pont) and words of their own under words they look like mutated (du
# "black" under tu, forzh under porzh, ker "dear" under ger).
BRETON_MUTATIONS = (("c'h", "g"), ("c'h", "k"), ("kw", "gw"), ("w", "gw"), ("g", "k"), ("d", "t"), ("b", "p"), ("v", "b"),
                    ("v", "m"), ("z", "d"), ("z", "t"), ("f", "p"), ("p", "b"), ("t", "d"), ("k", "g"))
# Each word's glosses: a word spelled as another's mutation with a gloss of that word's (gelaouenn of kelaouenn) is its form.
BRETON_GLOSSES = defaultdict(set)
# The days and months, which the pack has only as names (Meurzh, Genver) and texts write with a capital.
BRETON_CALENDAR = ("lun", "meurzh", "merc'her", "yaou", "gwener", "sadorn", "sul", "genver", "c'hwevrer", "ebrel", "mae",
                   "mezheven", "gouere", "eost", "gwengolo", "here", "du", "kerzu")


# A short word written onto the next with an apostrophe (d'ar, n'eo, m'en, p'edo; ma'z, pa'z), which the reader keeps whole:
# the form is the first word's, and adds to the other.
BRETON_ELIDED = {"d": "da", "n": "ne", "m": "ma", "p": "pa"}
BRETON_ELIDED_EZ = {"ma'z": "ma", "pa'z": "pa", "ne'z": "ne"}


def breton_elided(form):
    """The two words an elided Breton form is ((da, ar) for d'ar, (ma, ez) for ma'z), or None."""
    if form in BRETON_ELIDED_EZ:
        return BRETON_ELIDED_EZ[form], "ez"
    first, apostrophe, rest = form.partition("'")
    if apostrophe and first in BRETON_ELIDED and rest[:1].isalpha():
        return BRETON_ELIDED[first], rest
    return None


def breton_unmutated(form):
    """The spellings a form may be of a word with an initial mutation: viz of miz or biz, c'hoar of goar, wech of gwech."""
    return {radical + form[len(written):] for written, radical in BRETON_MUTATIONS
            if form.startswith(written) and len(form) > len(written)} - {form}


def welsh_unmutated(form):
    """The spellings a form may be of a word with an initial mutation: ddefnyddio of defnyddio, wlad of gwlad, hysgol of ysgol."""
    out = {radical + form[len(written):] for written, radical in WELSH_MUTATIONS if form.startswith(written) and len(form) > len(written)}
    if form[:1] in WELSH_VOWELS or form[:1] in ("l", "r"):
        out.add("g" + form)
    if form[:1] == "h" and form[1:2] in WELSH_VOWELS and form[1:2]:
        out.add(form[1:])
    return out - {form}


def icelandic_bin():
    """
    BÍN's core words, lowercase (no names), each with its kinds, its forms with their tags, and for a verb its middle
    voice's forms by the middle infinitive (gerast: gerist, gerðist of gera):
    {word: (kinds, {form: {(class, tag)}}, {middle: {form: {(class, tag)}}})}. A tag's variant number is left out.
    """
    if ICELANDIC_BIN_WORDS:
        return ICELANDIC_BIN_WORDS
    import zipfile
    os.makedirs(os.path.join(CACHE, os.path.dirname(ICELANDIC_BIN)), exist_ok=True)
    path = download(ICELANDIC_BIN_URL, ICELANDIC_BIN)
    if path is None:
        sys.exit(f"Could not download {ICELANDIC_BIN_URL}")
    folder = os.path.splitext(os.path.basename(ICELANDIC_BIN))[0]
    core = {}
    words = {}
    with zipfile.ZipFile(path) as z:
        with z.open(f"{folder}/Storasnid_ord.csv") as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                field = line.rstrip("\n").split(";")
                if len(field) > 8 and field[8] == "K" and field[0] == field[0].lower() and field[2] in ICELANDIC_BIN_KINDS:
                    core[field[1]] = (field[0], field[2])
                    words.setdefault(field[0], (set(), {field[0]: set()}, defaultdict(dict)))[0].add(ICELANDIC_BIN_KINDS[field[2]])
        middle_forms, middle_of = defaultdict(dict), {}
        with z.open(f"{folder}/Storasnid_beygm.csv") as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                field = line.rstrip("\n").split(";")
                if len(field) <= 5 or field[1] not in core or field[5] == "0" or field[4].endswith("BH-ST"):
                    continue
                form = field[3].lower()
                if not is_wordlike(form):
                    continue
                word, word_class = core[field[1]]
                cell = (word_class, field[4].rstrip("0123456789"))
                if "MM-" in field[4]:
                    middle_forms[field[1]].setdefault(form, set()).add(cell)
                    if field[4] == "MM-NH":
                        middle_of[field[1]] = form
                else:
                    words[word][1].setdefault(form, set()).add(cell)
    for word_id, forms in middle_forms.items():
        word = core[word_id][0]
        middle = words[word][2].setdefault(middle_of.get(word_id, word), {})
        for form, cells in forms.items():
            middle.setdefault(form, set()).update(cells)
    ICELANDIC_BIN_WORDS.update(words)
    return ICELANDIC_BIN_WORDS


def finnish_kinds(db, lemmas, language="fi"):
    """Each Finnish (or Estonian) word's kinds with a sense that is not glossed as a form of a word its forms rows name,
    and its kinds (not counting interjections) with such a sense in plain standard use."""
    own, plain = defaultdict(set), defaultdict(set)
    kinds = defaultdict(set)
    for word, p in db.execute("SELECT word_lc, pos FROM entries"):
        kinds[word].add(p)

    def derived(word, of):
        # BÍN files an Icelandic word's comparatives, superlatives and participles under it already.
        if language == "is":
            return False
        if language == "et":
            return word in ESTONIAN_NOT_OWN or word not in ESTONIAN_OWN_GRADED and any(
                "verb" in kinds[l] and word[:2] == l[:2] and word.endswith(ESTONIAN_VERB_DERIVED)
                or kinds[l] & {"adj", "adv"} and word.endswith(ESTONIAN_GRADED) for l in of if l != word)
        return any("verb" in kinds[l] and word[:2] == l[:2] and word.endswith(FINNISH_VERB_DERIVED)
                   or kinds[l] & {"adj", "adv"} and (word.endswith(FINNISH_GRADED) or word.endswith("in") and word[:2] == l[:2])
                   for l in of if l != word)

    for word, p, text in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if p not in WORD_POS:
            continue
        of = set(lemmas.get(word, ()))
        if derived(word, of):
            continue
        for sense in json.loads(text):
            if set(ROMANIAN_FORM_GLOSS.findall(" ".join(sense.get("glosses", [])))) & of:
                continue
            own[word].add(p)
            if p != "intj" and not set(sense.get("tags", [])) & FINNISH_MARGINAL_TAGS:
                plain[word].add(p)
    return own, plain


def slovene_unstressed(text):
    """A Slovene word without the stress and tone marks dictionaries give it (imẹ́ti, bȋł, səm: imeti, bil, sem)."""
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn" or c == "\u030c")
    return unicodedata.normalize("NFC", bare).replace("ł", "l").replace("ə", "e")


# Lithuanian: the pack gives many forms and the words they are filed under with their accent marks (merginõs, yrà of
# bū́ti), which text never writes; without them the forms are found and filed (merginos of mergina, yra of būti).
LITHUANIAN_ACCENTS = {"\u0300", "\u0301", "\u0303"}


def lithuanian_unaccented(text):
    """A Lithuanian word without the accent marks (grave, acute, tilde, and the dot kept over an accented i)."""
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if c not in LITHUANIAN_ACCENTS)
    # And the dot over an accented į (grį̇žti, for grįžti).
    bare = bare.replace("i\u0328\u0307", "i\u0328")
    return unicodedata.normalize("NFC", bare.replace("i\u0307", "i").replace("j\u0307", "j")).replace("ý", "y")


# The Lithuanian packs glossed in other languages. The English one has 9,000 entries and lacks visata, liepti, skųstis,
# kvepalai, mąstyti, vienodas and nebe, which these have: their words are added, with their forms, where the English pack
# does not know the spelling at all, so that its words keep their own forms.
LITHUANIAN_PACKS = ["lt-ru", "lt-pl", "lt-zh", "lt-fr", "lt-de", "lt-pt"]


def lithuanian_more_packs(pos, lemmas, common):
    """Adds the other Lithuanian packs' words and forms the English pack has not (LITHUANIAN_PACKS)."""
    known = set(pos) | set(lemmas)
    added = LITHUANIAN_ADDED
    lemmatizer = simplemma_for("lt")
    for name in LITHUANIAN_PACKS:
        path = os.path.join(DICTIONARIES, f"{name}.sqlite")
        if not os.path.exists(path):
            continue
        db = sqlite3.connect(path)
        for word, word_lc, p in db.execute("SELECT word, word_lc, pos FROM entries"):
            word, word_lc = lithuanian_unaccented(word), lithuanian_unaccented(word_lc)
            if p not in WORD_POS or word != word_lc or word_lc in known or not is_wordlike(word_lc) or len(word_lc) < 2:
                continue
            # The Russian pack has some genitives as adjectives (liepos "July's", rinkimų, pietų), which are case forms.
            if p in ("adj", "noun") and word_lc.endswith(LITHUANIAN_GENITIVES) and lemmatizer and lemmatizer.is_known(word_lc) and (
                    lithuanian_unaccented(lemmatizer.lemmatize(word_lc).lower()) != word_lc):
                continue
            # A verb the news never write is none (the Russian pack has akti, roti, pyti, bukti, which text has not).
            if p == "verb" and not lithuanian_case().get(word_lc, (0, 0))[0]:
                continue
            pos[word_lc].add(p)
            common.setdefault(word_lc, word_lc)
            added.add(word_lc)
        for form_lc, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
            form_lc, lemma = lithuanian_unaccented(form_lc), lithuanian_unaccented(lemma.lower())
            if lemma in added and form_lc not in known and lemma not in lemmas[form_lc]:
                lemmas[form_lc].append(lemma)
        db.close()


# Basque. The English pack has 5,400 entries and lacks words as common as uste, geratu, itxi, arazo, ideia and gutxi, which
# the packs glossed in other languages have (BASQUE_PACKS): their words are added where no pack word or form is spelled so,
# with the forms basque_inflections makes. The pack's tables also file whole words under others (hau "this" under izan,
# gau "night" under hau, begi "eye" under egin, oin "foot" under orain, zabal "wide" under zabaldu): a word with a sense of
# its own is no other word's form. And no pack has the synthetic verbs' commonest forms (da, naiz, zen, dago, nago, dela,
# daiteke, dezaket, nuke), which BASQUE_VERBS gives by hand, with their relative (-n), complement (-la, -lako) and ba- forms.
BASQUE_PACKS = ["eu-pl", "eu-fr", "eu-ru", "eu-es", "eu-pt"]
# Glosses that make an entry another word's form: hobeto, comparative degree of ondo; egite, verbal noun of egin.
BASQUE_FORM_GLOSS = re.compile(r"^(?:(?:excessive|comparative|superlative) degree|verbal noun|proscribed spelling|alternative "
                               r"(?:form|spelling)|Soule form|(?:\w+ )*form) of ", re.IGNORECASE)
# By verb: finite forms, which take the relative and complement endings (dut: dudan, dudala), with "ba-" those marked "+"
# (badakit, bada); forms marked "=" take neither (ezazu, dadin, balitz).
BASQUE_VERBS = {
    # izan, with the forms of the auxiliaries dictionaries give under it: ukan's (dut), edin's (daiteke), ezan's
    # (dezaket), and the dative and ditransitive ones (zait, dizut). The pack files dut and ezazu under izan already.
    "izan": """
        +naiz +haiz +da +gara +zara +zarete +dira +nintzen +hintzen +zen +ginen +zinen +zineten +ziren
        nintzateke zinateke litzateke ginateke zinatekete lirateke nintzatekeen zinatekeen litzatekeen ginatekeen liratekeen
        =banintz =bazina =balitz =bagina =bazinete =balira
        naiteke haiteke daiteke gaitezke zaitezke zaitezkete daitezke ninteke liteke ginteke zintezke litezke nintekeen
        zitekeen gintezkeen zintezkeen zitezkeen
        =nadin =hadin =dadin =gaitezen =zaitezen =zaitezten =daitezen =nendin =zedin =gintezen =zintezen =zitezen =nadila
        =dadila =gaitezela =zaitezela =daitezela =zaitez =zaitezte =hadi =bedi =bitez
        +zait +zaizu +zaio +zaigu +zaizue +zaie +zaizkit +zaizkizu +zaizkio +zaizkigu +zaizkizue +zaizkie zitzaidan zitzaizun
        zitzaion zitzaigun zitzaizuen zitzaien zitzaizkidan zitzaizkizun zitzaizkion zitzaizkigun zitzaizkien litzaidake
        litzaizuke litzaioke litzaiguke litzaieke
        +dut +duzu +du +dugu +duzue +dute +ditut +dituzu +ditu +ditugu +dituzue +dituzte +nau +nauzu +naute +nauzue +gaitu
        +gaituzu +gaituzte +gaituzue +zaitut +zaitu +zaitugu +zaituzte +zaituztet +zaituztegu +nuen +zenuen +zuen +genuen
        +zenuten +zuten +nituen +zenituen +zituen +genituen +zenituzten +zituzten +ninduen +ninduzun +ninduten +gintuen
        +gintuzun +gintuzten +zintudan +zintuen +zintugun +zintuzten
        nuke zenuke luke genuke zenukete lukete nituzke zenituzke lituzke genituzke lituzkete nukeen zenukeen lukeen genukeen
        luketen nituzkeen lituzkeen
        =banu =bazenu =balu =bagenu =bazenute =balute =banitu =bazenitu =balitu =bagenitu =balituzte
        dezaket dezakezu dezake dezakegu dezakezue dezakete ditzaket ditzakezu ditzake ditzakegu ditzakezue ditzakete nazake
        nazakezu nazakete zaitzaket gaitzake gaitzakezu nezake zenezake lezake genezake zenezakete lezakete nitzake litzake
        genitzake nezakeen zenezakeen zezakeen genezakeen zezaketen
        =dezadan =dezazun =dezan =dezagun =dezazuen =dezaten =ditzadan =ditzazun =ditzan =ditzagun =ditzaten =dezadala
        =dezazula =dezala =dezagula =dezatela =ditzala =ditzagula =ditzatela =nezan =zezan =genezan =zezaten =ezazu =ezazue
        =itzazu =itzazue =ezak =ezan =beza =bitza =bezate =nazazu =nazazue =nazak =gaitzazu =gaitzazue
        +dizut +dizu +dizugu +dizute +dizuet +dizue +dizuegu +dizuete +dit +didazu +didate +didazue +digu +diguzu +digute
        +diguzue +diet +diezu +die +diegu +diezue +diete +dizkiot +dizkiozu +dizkio +dizkiogu +dizkiote +dizkit +dizkidazu
        +dizkidate +dizkizut +dizkizu +dizkizute +dizkigu +dizkigute +dizkiet +dizkie +dizkiete nion zenion zion genion
        zenioten nizun zizun genizun zizuten nizuen zizuen zidan zenidan zidaten zigun zenigun ziguten nien zenien zien genien
        zieten nizkion zizkion zizkidan zizkigun zizkien nioke zenioke lioke genioke liokete nizuke lizuke lidake liguke lieke
        diezaioket diezaiokezu diezaioke diezaiokegu diezaiokete diezazuket diezazuke diezadakezu diezadake diezaguke
        diezaieket diezaieke
        =iezaiozu =iezaiozue =iezadazu =iezadazue =iezaguzu =iezaguzue =iezaiezu =iezaiezue =iezaiok =diezaiodan
        =diezaiozun =diezaion =diezaiogun =diezazudan =diezazuten =diezadazun =diezadan =diezagun =baliteke =balitzateke
    """,
    "egon": """
        +nago +hago +dago +gaude +zaude +zaudete +daude +nengoen +hengoen +zegoen +geunden +zeunden +zeundeten +zeuden
        nengoke zeundeke legoke geundeke leudeke =banengo =bazeunde =balego =bageunde =baleude =bego
    """,
    "joan": """
        +noa +hoa +doa +goaz +zoaz +zoazte +doaz +nindoan +hindoan +zihoan +gindoazen +zindoazen +zindoazten +zihoazen
        =goazen =bijoa
    """,
    "etorri": """
        +nator +hator +dator +gatoz +zatoz +zatozte +datoz +nentorren +hentorren +zetorren +gentozen +zentozen +zentozten
        +zetozen =betor
    """,
    "ibili": """
        +nabil +habil +dabil +gabiltza +zabiltza +zabiltzate +dabiltza +nenbilen +henbilen +zebilen +genbiltzan
        +zenbiltzan +zenbiltzaten +zebiltzan
    """,
    "jakin": """
        +dakit +dakizu +daki +dakigu +dakizue +dakite +nekien +zenekien +zekien +genekien +zenekiten +zekiten
        =baneki =bazeneki =baleki =bageneki
    """,
    "eduki": """
        +daukat +daukazu +dauka +daukagu +daukazue +daukate +dauzkat +dauzkazu +dauzka +dauzkagu +dauzkazue +dauzkate +naukazu
        +nauka +naukate +neukan +zeneukan +zeukan +geneukan +zeneukaten +zeukaten +neuzkan +zeneuzkan +zeuzkan +geneuzkan
        +zeuzkaten
    """,
    # esan's own present and past (zer diozu? "what do you say?"), as the pack files them.
    "esan": "+diot +diozu +dio +diogu +diozue +diote nioen zenioen zioen genioen zenioten zioten",
    "ekarri": "dakart dakarzu dakar dakargu dakarzue dakarte dakartzat dakartza nekarren zekarren",
    "eraman": "daramat daramazu darama daramagu daramazue daramate daramatzat daramatza neraman zeraman",
    "erabili": "darabilt darabilzu darabil darabilgu darabilte nerabilen zerabilen",
    "iruditu": "+dirudi +dirudite dirudizu dirudit dirudizue zirudien ziruditen",
}
# dena "everything, all" (guztia), with its case forms: a word of its own, though spelled as den, izan's relative, with -a.
BASQUE_DENA = "dena denak denek denok denei denen denekin denentzat denetan denetarik denari denaren denarekin"
# The pronouns' case forms the pack lacks or files under others (hark under hau, hori and hura; haren under hori; niri
# under 22 verbs), and the possessive pronouns (nirea "mine").
BASQUE_PRONOUNS = {
    "hau": "hau honek honi honen honekin honentzat honetaz honetan honetara honetatik honetako honengatik hauek hauei hauen "
           "hauekin hauentzat hauetan hauetara hauetatik hauetako hauengatik hauxe honexek honexetan hauexek honetarako",
    "hori": "hori horrek horri horren horrekin horrentzat horretaz horretan horretara horretatik horretako horregatik horrengatik "
            "horretarako horiek horiei horien horiekin horientzat horietan horietara horietatik horietako horiengatik horixe "
            "horrexek horrexegatik horrexetan horiexek hoiek",
    "hura": "hura hark hari haren harekin harentzat hartaz hartan hartara hartatik hartako harengatik haiek haiei haien haiekin "
            "haientzat haietan haietara haietatik haietako haiengatik huraxe haiexek",
    "hor": "hortik horko horra",
    "hemen": "hemendik hemengo",
    "han": "handik hango",
    "ni": "niri nirea nireak nirearekin nireari nirearen nigana nigandik",
    "bera": "beraiek beraien beraiekin beraiei beraientzat",
    "zu": "zuri zurea zureak zurearekin zureari zurearen",
    "gu": "guri gurea gureak gurearekin gureari gurearen",
    "zuek": "zuei zuena zuenak zuetako",
    "zer": "zerk zeri zertan zertaz zertarako zerekin zergatik",
    "inor": "inork inori inoren inorekin inorentzat",
    "norbait": "norbaitek norbaiti norbaiten norbaitekin norbaitentzat",
    "zerbait": "zerbaitek zerbaiti zerbaiten zerbaitekin zerbaitetan zerbaitegatik",
    "ezer": "ezerk ezeri ezeren ezertan ezertaz ezerekin ezergatik ezertarako",
    "beste": "besterik bestea besteak besteek besteei besteen besteekin besteentzat besteari bestearen bestearekin",
}
# Case forms the packs give as words of their own that are their word's in text (batean "in one" of bat, aurrean
# "in front" of aurre, mina "the pain" of min, guztiak "all" of guzti).
BASQUE_FOLD = {
    "batean": "bat", "aurrean": "aurre", "atzean": "atze", "azpian": "azpi", "azkenean": "azken", "guztietan": "guzti",
    "guztiak": "guzti", "guztia": "guzti", "guztiok": "guzti", "batzuetan": "batzuk", "askotan": "asko", "aldean": "alde",
    "gaurko": "gaur", "oraingo": "orain", "hildako": "hil", "jateko": "jan", "hartzeko": "hartu", "jota": "jo",
    "ordainduko": "ordaindu", "mina": "min", "gozoa": "gozo", "gutxiago": "gutxi", "anderea": "andre", "hobea": "on",
    "hobeak": "on", "beharko": "behar", "ezingo": "ezin", "jainkoarren": "jainko", "arraioa": "arraio", "edateko": "edan",
    "komuna": "komun", "biharko": "bihar", "hiriko": "hiri", "kanpoko": "kanpo", "aldetik": "alde", "inora": "inor",
    "nongo": "non", "aspaldiko": "aspaldi", "aspalditik": "aspaldi", "gehienak": "asko", "gehiagorik": "asko",
    "betirako": "beti", "batzutan": "batzuk", "denoi": "dena", "nekatuta": "nekatu",
}
# Common words of the subtitles no pack has (hain "so", ezta "nor", tira "come on", libre "free").
BASQUE_WORDS = {
    "hain": "adv", "hainbeste": "adv", "tira": "intj", "beno": "intj", "ezta": "conj", "behintzat": "adv", "dagoeneko": "adv",
    "nahiago": "adv", "konforme": "adj", "libre": "adj", "parte": "noun", "isilik": "adv", "batere": "adv", "ordea": "conj",
    "milesker": "intj", "espero": "noun", "kontra": "prep", "aritu": "verb", "hortaz": "conj", "ederto": "adv",
    "egoki": "adj", "buruzko": "adj", "arraio": "intj", "benga": "intj", "hara": "adv", "arren": "conj", "posible": "adj",
    "buelta": "noun", "bueltatu": "verb", "izorratu": "verb", "akabo": "intj", "behingoz": "adv", "lanpetuta": "adj",
    "pena": "noun", "serio": "adj", "suposatu": "verb", "erokeria": "noun", "bururatu": "verb", "deika": "adv",
    "ziurrenik": "adv", "goxo": "adj", "itzel": "adj", "zeozer": "pron", "trago": "noun", "zeharo": "adv", "traba": "noun",
    "lehengo": "adj", "inola": "adv", "nolatan": "adv", "seguruenik": "adv", "txikitu": "verb", "txorakeria": "noun",
    "moldatu": "verb", "geldiarazi": "verb", "ikaratu": "verb", "berreskuratu": "verb", "luzaroan": "adv",
    "zeharkatu": "verb", "kontxo": "intj", "inportante": "adj", "hainbat": "det", "zenbait": "det", "akats": "noun",
    "bahitu": "verb", "horrenbeste": "adv", "kito": "intj", "zehazki": "adv", "urduri": "adj", "txoko": "noun", "sumatu": "verb",
    "ordez": "prep", "bonboi": "noun",
    "okertu": "verb", "sakatu": "verb", "aurreratu": "verb", "imajinatu": "verb", "inolaz": "adv", "nolanahi": "adv",
    "zaintza": "noun", "harago": "adv", "estimatu": "verb", "komeni": "adj", "ezkero": "conj", "sendo": "adj", "inozo": "adj",
    "babo": "adj", "epa": "intj", "apuntatu": "verb",
}
# Verbs the Polish pack calls nouns (aurkeztu "prezentować"), whose forms are made as a verb's.
BASQUE_VERB_KIND = {"aurkeztu", "engainatu", "aspertu", "hunkitu", "trukatu", "txukundu", "eskiatu", "armagabetu"}
# Forms that stay with a second word as well: zuen is ukan's past and zuek's genitive "your"; zuri "to you" and "white",
# hari "to him" and "thread".
BASQUE_SHARED = {"zuen": ["izan", "zuek"], "zuri": ["zu", "zuri"], "hari": ["hura", "hari"]}
# esan's present is also the auxiliary with a dative (esan diot "I told him", eman dio "he gave him"): diot, diodan, badiozu.
BASQUE_DATIVE_AUXILIARY = re.compile(r"^(?:ba)?dio")
# The relative of izan's present in -a is in -en (da: den, dela; dira: diren, direla).
BASQUE_IZAN_A = {"da", "dira", "gara", "zara"}
# What a relative form (dudan, den) takes as a noun or adverb would: dudana, dudanean "when I have", dudanik.
BASQUE_RELATIVE_ENDINGS = ("", "ean", "ik", "a", "ak", "ek", "ei", "ari", "aren", "arekin", "etik", "ez", "etan", "entzat")


def basque_subordinate(form, verb):
    """A finite verb form's relative (-n) and complement (-la, -lako) forms, with the endings a relative form takes."""
    if form.endswith("n"):
        pairs = [(form, form[:-1] + "la")]
    elif form.endswith("t"):
        pairs = [(form[:-1] + "dan", form[:-1] + "dala")]
    elif form.endswith(("z", "l")):
        pairs = [(form + "en", form + "ela")]
    elif form.endswith("r"):
        pairs = [(form + "ren", form + "rela")]
    elif form.endswith("a"):
        pairs = [(form[:-1] + "en", form[:-1] + "ela")] if verb == "izan" and form in BASQUE_IZAN_A else [(form + "n", form + "la")]
    elif form[-1] in "eiou":
        # dute: duten, du: duen; dago: dagoen, zaio: zaion; daki: dakien. Both are made; text has the right one.
        pairs = [(form + "n", form + "la"), (form + "en", form + "ela")]
    else:
        return []
    made = []
    for relative, complement in pairs:
        made += [relative + ending for ending in BASQUE_RELATIVE_ENDINGS] + [complement, complement + "ko"]
    return made


def basque_verb_table():
    """Each form of BASQUE_VERBS with the verb it goes to, the made forms after the ones given (which win)."""
    given, made = {}, {}
    for verb, text in BASQUE_VERBS.items():
        for item in text.split():
            form = item.lstrip("+=")
            given.setdefault(form, verb)
            if item.startswith("="):
                continue
            if item.startswith("+"):
                made.setdefault("ba" + form, verb)
            for variant in basque_subordinate(form, verb):
                made.setdefault(variant, verb)
    dena = set(BASQUE_DENA.split())
    return {form: verb for form, verb in {**made, **given}.items() if form not in dena}


# Case endings after a stem, as -a nouns (neska), other vowel stems (etxe) and consonant stems (gizon) take them.
BASQUE_A_ENDINGS = ("", "k", "ri", "ren", "rekin", "rentzat", "z", "rengatik", "n", "ra", "tik", "ko", "raino", "rantz", "rako",
                    "rik", "tan", "tara", "tatik", "tako", "tzat", "koa", "koak")
BASQUE_A_PLURAL = ("ak", "ek", "ei", "en", "ekin", "entzat", "ez", "engatik", "etan", "etara", "etatik", "etako", "ok")
BASQUE_VOWEL_ENDINGS = ("a", "ak", "ari", "aren", "arekin", "arentzat", "az", "agatik", "arengatik", "an", "ra", "tik", "ko",
                        "raino", "rantz", "rako", "ek", "ei", "en", "ekin", "entzat", "ez", "engatik", "etan", "etara", "etatik",
                        "etako", "ok", "rik", "tan", "tara", "tatik", "tako", "tzat", "z", "ri", "ren", "rekin", "koa", "koak")
BASQUE_CONSONANT_ENDINGS = ("a", "ak", "ari", "aren", "arekin", "arentzat", "az", "agatik", "arengatik", "ean", "era", "etik",
                            "eko", "eraino", "erantz", "erako", "ek", "ei", "en", "ekin", "entzat", "ez", "engatik", "etan",
                            "etara", "etatik", "etako", "ok", "ik", "tzat", "ekoa", "ekoak")
BASQUE_GRADED = ("ago", "agoa", "agoak", "egi", "egia", "egiak", "ena", "enak")
# A verb's imperfective (aldatzen), verbal noun (aldatze) with its cases, future, and participle forms.
BASQUE_NOUN_ENDINGS = ("", "n", "a", "ak", "ko", "ra", "an", "rik", "az", "ari", "aren", "arekin", "agatik")


def basque_inflections(word, kinds):
    """The regular forms of a Basque noun, adjective or verb, made from its citation form (etxe, polit, aldatu)."""
    made = set()
    if kinds & {"noun", "adj"} and len(word) > 1:
        if word.endswith("a"):
            made.update(word + e for e in BASQUE_A_ENDINGS)
            made.update(word[:-1] + e for e in BASQUE_A_PLURAL)
            stems = [word]
        elif word[-1] in "eiou":
            made.update(word + e for e in BASQUE_VOWEL_ENDINGS)
            stems = [word]
        else:
            # A stem in -r doubles it before a vowel (lur: lurra), though some do not (ur: ura): both are made.
            stems = [word] + ([word + "r"] if word.endswith("r") else [])
            for stem in stems:
                made.update(stem + e for e in BASQUE_CONSONANT_ENDINGS)
            made.update((word + "rik", word + "z"))
        if "adj" in kinds:
            for stem in stems:
                made.update(stem + e for e in BASQUE_GRADED)
    if "verb" in kinds and len(word) > 2:
        if word.endswith(("tu", "du")) and len(word) > 3:
            radical, nouns = word[:-2], [word[:-2] + ("te" if word[:-2].endswith(("s", "z", "x")) else "tze")]
        elif word.endswith("n"):
            radical, nouns = word, [word[:-1] + "te"]
        elif word.endswith(("tsi", "tzi")):
            radical, nouns = word[:-1], [word[:-3] + ("s" if word.endswith("tsi") else "z") + "te"]
        elif word.endswith("i") and word[-2] in "rl":
            # jarri: jar, jartzen; ekarri: ekar; erabili: erabil.
            radical = word[:-2] if word.endswith("rri") else word[:-1]
            nouns = [radical + "tze"]
        elif word.endswith("i") and word[-2] in "szx":
            radical, nouns = word[:-1], [word[:-1] + "te", word + "tze"]
        else:
            radical, nouns = word, [word + "tze"]
        made.add(radical)
        # The imperative with a dative (emaidazu "give me", utziozu "leave him", barkaidazu "forgive me").
        stem = word[:-1] + "i" if word.endswith("n") else word if word.endswith("i") else radical + "i"
        made.update(stem + e for e in ("dazu", "dazue", "ozu", "ozue", "guzu", "guzue", "ezu", "ezue"))
        for noun in nouns:
            made.update(noun + e for e in BASQUE_NOUN_ENDINGS)
        made.update(word + e for e in (("go", "da", "ik", "dako", "a", "ak", "dakoa", "ez") if word.endswith("n")
                                       else ("ko", "da", "ik", "dako", "a", "ak", "dakoa", "ez") if word.endswith("l")
                                       else ("ko", "ta", "rik", "tako", "a", "ak", "z", "takoa")))
    made.discard(word)
    return made


def basque_relink(db, pos, lemmas, common):
    """Cuts the pack's links from words with senses of their own, adds the other packs' words, and the made forms."""
    verbs = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos = 'verb'")}
    pronouns = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('pron', 'det')")}
    for word, p, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        p = "prep" if p == "postp" else p
        if p in WORD_POS and any(not BASQUE_FORM_GLOSS.match(g) for s in json.loads(senses) for g in s.get("glosses", []) or [""]):
            BASQUE_OWN.add(word)
            # Its spelling stays a verb's radical (har of hartu, zabal of zabaldu), which the counts settle; its forms
            # stay its own (BASQUE_OWN in targets_of).
            if word in lemmas:
                lemmas[word] = [lemma for lemma in lemmas[word] if lemma == word or lemma in verbs and basque_radical(lemma) == word]
    # The pronouns' case forms are in every verb's tables too (niri under egon, esan and 20 others): they are the pronoun's.
    for form, of in lemmas.items():
        if set(of) & pronouns and set(of) & verbs:
            lemmas[form] = [lemma for lemma in of if lemma not in verbs]
    for word, p in BASQUE_WORDS.items():
        pos[word].add(p)
        common.setdefault(word, word)
    known = set(pos) | {form for form, of in lemmas.items() if of}
    # The kinds the other packs give a word, for the forms made for it (seguru, an adverb to the English pack, is an adjective).
    kinds_of = defaultdict(set)
    for name in BASQUE_PACKS:
        path = os.path.join(DICTIONARIES, f"{name}.sqlite")
        if not os.path.exists(path):
            continue
        other = sqlite3.connect(path)
        for word, word_lc, p in other.execute("SELECT word, word_lc, pos FROM entries"):
            p = "prep" if p == "postp" else p
            if p not in WORD_POS or word != word_lc or not is_wordlike(word_lc) or len(word_lc) < 2:
                continue
            kinds_of[word_lc].add("verb" if word_lc in BASQUE_VERB_KIND else p)
            # A noun or adjective the English pack has only as a verb's radical (zati of zatitu) is a word, as zabal is.
            radical = word_lc not in pos and p in ("noun", "adj") and lemmas.get(word_lc) and all(
                l in verbs and basque_radical(l) == word_lc for l in lemmas[word_lc])
            if radical:
                BASQUE_OWN.add(word_lc)
            elif word_lc in known and word_lc not in BASQUE_ADDED:
                continue
            BASQUE_ADDED.add(word_lc)
            pos[word_lc].add(p)
            common.setdefault(word_lc, word_lc)
        other.close()
    # The made forms go to their words where no pack has the spelling.
    for word, kinds in list(pos.items()):
        kinds = kinds | kinds_of.get(word, set())
        if word not in common or not kinds & {"noun", "adj", "verb"}:
            continue
        for form in basque_inflections(word, kinds):
            if form not in known and form not in pos and word not in lemmas[form]:
                lemmas[form].append(word)
    pos["dena"].add("pron")
    common.setdefault("dena", "dena")
    overrides = OVERRIDES.setdefault("eu", {})
    for form in BASQUE_DENA.split():
        overrides.setdefault(form, ["dena"])
    for form, verb in basque_verb_table().items():
        both = verb == "esan" and BASQUE_DATIVE_AUXILIARY.match(form)
        overrides.setdefault(form, BASQUE_SHARED.get(form, ["izan", "esan"] if both else [verb]))
    for word, text in BASQUE_PRONOUNS.items():
        for form in text.split():
            overrides.setdefault(form, BASQUE_SHARED.get(form, [word]))
    for form, word in BASQUE_FOLD.items():
        BASQUE_OWN.discard(form)
        overrides.setdefault(form, [word])
    for word in BASQUE_WORDS:
        overrides.setdefault(word, [word])


# The words basque_relink added from BASQUE_PACKS, and the English pack's words with a sense of their own.
BASQUE_ADDED = set()
BASQUE_OWN = set()


def basque_radical(verb):
    """A verb's radical, the form its imperative and potential are made with (alda of aldatu, ikus of ikusi), or None."""
    if verb.endswith(("tu", "du")) and len(verb) > 4:
        return verb[:-2]
    if verb.endswith("rri") and len(verb) > 4:
        return verb[:-2]
    if verb.endswith("i") and len(verb) > 3 and verb[-2] in "rlszx":
        return verb[:-1]
    return None


# An infinitive of no pack is a verb when its future and imperative forms are this common beside it.
LITHUANIAN_FINITE_SHARE = 0.02
# And, when the news do not write it, when it is this common itself (a share of all words): stray pieces of text written
# without the marked letters (asti, koti, of as for aš, kos for kas) are rarer.
LITHUANIAN_UNSEEN_VERB = 1e-6
# A participle the other packs give as an adjective goes to its verb when the verb is this common beside it.
LITHUANIAN_PARTICIPLE_SHARE = 0.1
# The words lithuanian_more_packs added.
LITHUANIAN_ADDED = set()
# Such a word is the one a case form goes to by its endings only when it is this common beside the form: the packs have rare
# words spelled like other words' forms (laimas of laimi, patas of patiems, kokas of kokiems).
LITHUANIAN_ADDED_SHARE = 0.05
# A form in -a or -ė whose stem the counts give the case endings of a noun (paklausos, siuntoje, išvykoje, kartomis) is the
# noun, no verb's present or past, when they are this common beside it.
LITHUANIAN_NOUN_CASES = {"a": ("ą", "os", "oje", "omis", "oms", "ose"), "ė": ("ės", "ėje", "ėmis", "ėms", "ėse")}
LITHUANIAN_NOUN_SHARE = 0.2
LITHUANIAN_GENITIVES = ("ų", "os", "ės", "io", "o", "ui", "ą", "ę", "į", "oje", "ėje", "yje", "uose", "ose", "ėse")


# How often Leipzig's Lithuanian news write each word form in lower case, and in all (it keeps the case text writes):
# names are written capitalised (Tomas 303 times, tomas once), words in lower case but at the start of a sentence.
LITHUANIAN_CASE = {}


def lithuanian_case():
    """LITHUANIAN_CASE, read from the cached Leipzig corpus (empty without it)."""
    if not LITHUANIAN_CASE:
        for corpus in FALLBACKS["lt"]["leipzig"]:
            path = os.path.join(CACHE, f"leipzig-{corpus}.tar.gz")
            if not os.path.exists(path):
                continue
            with tarfile.open(path) as tar:
                member = next(m for m in tar.getmembers() if m.name.endswith("-words.txt"))
                for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) < 3 or not parts[2].isdigit():
                        continue
                    word, n = parts[1], int(parts[2])
                    low, total = LITHUANIAN_CASE.get(word.lower(), (0, 0))
                    LITHUANIAN_CASE[word.lower()] = (low + (n if word == word.lower() else 0), total + n)
    return LITHUANIAN_CASE


# A form neither the packs nor simplemma know is a word of its own when the news write it in lower case at least this
# many times and this share of the times (netoli, nepaisant, šįkart, aplinkui, kadaise, vietinis); and it is the base
# that case forms the packs lack are filed under (vietinių of vietinis) at the lower count. Names stay out (Tomas).
LITHUANIAN_OWN_COUNT = 20
LITHUANIAN_BASE_COUNT = 3
LITHUANIAN_LOWER_SHARE = 0.3
# Endings no word's dictionary form has, the oblique cases: such a form is a case of a word the counts lack, no word.
# A participle's endings: one the endings do not lead to its verb (atliekantys of atlikti, norintieji of norėti) is no word.
LITHUANIAN_PARTICIPLES = ("antis", "anti", "antys", "ančių", "ančios", "antieji", "intis", "intys", "inčių", "inčios",
                          "intieji", "ęs", "usi", "usios", "usių", "usieji", "damas", "dama", "dami", "damos")
# The endings of Lithuanian dictionary forms.
LITHUANIAN_HEADS = ("as", "is", "ys", "us", "a", "ė", "uo", "ai", "os", "ės", "ti", "tis")
LITHUANIAN_OBLIQUE = ("ų", "ą", "ę", "į", "oje", "ėje", "yje", "uose", "ose", "ėse", "ams", "oms", "ėms", "iems", "ais",
                      "omis", "ėmis", "imis", "ajai", "ajam")

# A Lithuanian verb's endings, with the infinitive endings their stem takes: liep-ė, liep-ia of liep-ti, sak-ė, sak-o of
# sak-yti, žin-ojo of žin-oti, tur-i of tur-ėti, važi-avo of važi-uoti, pamirš-k, pamirš-tų of pamirš-ti. A reflexive form
# (tikimasi, mokomės, jaudinkis) is its plain form's with -s on the infinitive, a present passive (sakoma, planuojama)
# its present's. The infinitive must be a verb the packs or the counts have (lithuanian_verb in build_list).
LITHUANIAN_VERB_ENDINGS = [
    (("ojo", "ojau", "ojai", "ojome", "ojom", "ojote", "ojot", "ojus", "ojęs", "ojusi", "ojusios", "ojusių", "ojusį",
      "ojusiam"), ("oti",)),
    (("ėjo", "ėjau", "ėjai", "ėjome", "ėjom", "ėjote", "ėjot", "ėjus", "ėjęs", "ėjusi", "ėjusios", "ėjusių", "ėjusį",
      "ėjusiam"), ("ėti",)),
    (("avo", "avau", "avai", "avome", "avom", "avote", "avot", "avus", "avęs", "avusi", "avusios", "avusių", "avusį"),
     ("uoti", "auti")),
    (("uoja", "uoju", "uoji", "uojame", "uojam", "uojate", "uojat", "uojant", "uojantis", "uojančių", "uojančios",
      "uojantys", "uojanti", "uojantį"), ("uoti",)),
    (("auja", "auju", "auji", "aujame", "aujam", "aujate", "aujat", "aujant", "aujantis", "aujančių", "aujantys"),
     ("auti",)),
    (("oja", "oju", "oji", "ojame", "ojam", "ojate", "ojat", "ojant", "ojantis", "ojančių", "ojantys"), ("oti",)),
    (("ė", "iau", "ei", "ėme", "ėm", "ėte", "ėt", "ius", "iusi", "iusios", "iusių", "ię"), ("ti", "yti")),
    (("o", "au", "ai", "ome", "om", "ote", "ot"), ("ti", "yti", "oti")),
    (("ia", "iu", "iame", "iam", "iate", "iat", "iant", "iantis", "iančių", "iančios", "iantys", "ianti", "iantį", "iančia",
      "iančią", "iančias", "iančiai", "iančio", "iančiu", "iančius", "iančiam", "iančiame", "iančioje", "iančiomis"), ("ti",)),
    (("a", "u", "ame", "am", "ate", "at", "ant", "antis", "ančių", "ančios", "antys", "anti", "antį", "ančia", "ančią", "ančias",
      "ančiai", "ančio", "ančiu", "ančius", "ančiam", "ančiame", "ančioje", "ančiomis"), ("ti",)),
    (("sta", "stu", "stame", "stam", "state", "stat"), ("ti",)),
    (("i", "ime", "im", "ite", "it", "int", "intis", "inčių", "inčios", "intys", "intį"), ("ėti", "yti")),
    (("s", "siu", "si", "sime", "sim", "site", "sit"), ("ti",)),
    (("tų", "čiau", "tum", "tume", "tumėme", "tumėte", "tute"), ("ti",)),
    (("k", "kite", "kit", "kim", "kime"), ("ti",)),
    (("davo", "davau", "davai", "davome", "davom", "davote"), ("ti",)),
    (("us", "ęs", "usi", "usios", "usių", "usį", "usiam", "usią", "ę", "usieji", "usias", "usia", "usiai", "usiomis",
      "usioje", "usiame", "usio", "usiu", "usius", "usiose", "usiuose", "usiems"), ("ti",)),
    (("damas", "dama", "dami", "damos"), ("ti",)),
    (("tas", "ta", "tą", "to", "tos", "tų", "tam", "tame", "tai", "tus", "tomis", "toje", "tiems", "tieji"), ("ti",)),
]
LITHUANIAN_PASSIVE = ("mas", "ma", "mi", "mos", "mą", "mo", "mų", "miems", "mus")
LITHUANIAN_PRESENT = ("a", "ia", "o", "i", "uoja", "auja", "oja", "sta")
LITHUANIAN_FUTURE = ("s", "siu", "si", "sime", "sim", "site", "sit")
LITHUANIAN_REFLEXIVE = [("iesi", "i"), ("uosi", "u"), ("osi", "o"), ("asi", "a"), ("isi", "i"), ("ėsi", "ė"), ("ausi", "au"),
                        ("kis", "k"), ("kitės", "kite"), ("amės", "ame"), ("omės", "ome"), ("ėmės", "ėme"), ("imės", "ime"),
                        ("atės", "ate"), ("otės", "ote"), ("ėtės", "ėte"), ("itės", "ite"), ("damasis", "damas")]


LITHUANIAN_MARKED = {"a": "ą", "c": "č", "e": "ęė", "i": "įy", "s": "š", "u": "ųū", "z": "ž"}


def lithuanian_marked(word):
    """The spellings of a Lithuanian word with one of its letters marked (padeti: padėti, padęti, ...)."""
    return {word[:i] + m + word[i + 1:] for i, c in enumerate(word) for m in LITHUANIAN_MARKED.get(c, "")}


def lithuanian_infinitives(form, present_only=False):
    """The infinitives a Lithuanian verb form may be of, by its endings, unchecked."""
    out = []
    for endings, infinitives in LITHUANIAN_VERB_ENDINGS:
        for ending in endings:
            stem = form[:-len(ending)]
            if (present_only and ending not in LITHUANIAN_PRESENT) or not form.endswith(ending) or len(stem) < 2:
                continue
            stems = [stem]
            if stem.endswith("č"):
                stems.append(stem[:-1] + "t")
            if stem.endswith("dž"):
                stems.append(stem[:-2] + "d")
            for st in stems:
                for infinitive in infinitives:
                    out.append(st + infinitive)
                    # A stem in t or d takes -sti (ved-ė, paliet-ė of vesti, paliesti).
                    if infinitive == "ti" and st[-1] in "td":
                        out.append(st[:-1] + "sti")
                    # So does the future's stem in s (leis, leisiu of leisti).
                    if infinitive == "ti" and ending in LITHUANIAN_FUTURE:
                        out.append(st + "sti")
    if not present_only:
        for ending in LITHUANIAN_PASSIVE:
            if form.endswith(ending) and len(form) - len(ending) > 3:
                out += lithuanian_infinitives(form[:-len(ending)], True)
    return out


def lithuanian_verbal_nouns(verb):
    """The nouns a Lithuanian verb makes in -mas (gydyti gydymas, pirkti pirkimas, planuoti planavimas, tikėti tikėjimas)."""
    if verb.endswith(("uoti", "auti")):
        return {verb[:-4] + "avimas"}
    if verb.endswith("yti"):
        return {verb[:-2] + "mas"}
    if verb.endswith(("ėti", "oti")):
        return {verb[:-2] + "jimas"}
    if verb.endswith("sti"):
        return {verb[:-3] + "timas", verb[:-3] + "dimas", verb[:-3] + "simas"}
    if verb.endswith("ti"):
        return {verb[:-2] + "imas"}
    return set()


LITHUANIAN_MAS_ENDINGS = ("as", "o", "ui", "ą", "u", "e", "ai", "ų", "ams", "us", "ais", "uose")


# A Lithuanian word the English Wiktionary gives as a diminutive or other word made from another (berniukas of
# bernas, upelis of upė, žvaigždutė of žvaigždė) is a word of its own, not that word's form: only inflections group.
LITHUANIAN_DERIVED_TAGS = {"diminutive", "augmentative", "endearing", "pejorative", "derogatory"}
LITHUANIAN_KINDS = {"noun", "verb", "adj", "adv"}
LITHUANIAN_DUMP = os.path.join(DICTIONARIES, "kaikki.org-dictionary-Lithuanian.jsonl.gz")


# The case endings of Lithuanian nouns and adjectives, with the nominative endings of the words that take them.
LITHUANIAN_CASE_ENDINGS = [
    ("iams", ["ys", "is", "ias", "ius"]), ("iais", ["ys", "is", "ias", "ius"]), ("iuose", ["ys", "is", "ias", "ius"]),
    ("iai", ["ys", "is", "ias", "ius"]), ("ių", ["ys", "is", "ias", "ius", "ė"]), ("ius", ["ys", "is", "ias"]),
    ("iui", ["ys", "is", "ias", "ius"]), ("iu", ["ys", "is", "ias"]), ("io", ["ys", "is", "ias"]),
    ("ams", ["as"]), ("ais", ["as"]), ("uose", ["as"]), ("ai", ["as", "a"]), ("ui", ["as", "us"]), ("ų", ["as", "a", "ė", "us"]),
    ("us", ["as"]), ("ą", ["as", "a"]), ("o", ["as"]), ("e", ["as", "ė"]), ("u", ["as"]),
    ("oms", ["a"]), ("omis", ["a"]), ("ose", ["a"]), ("oje", ["a"]), ("os", ["a"]), ("as", ["a"]),
    ("ėms", ["ė"]), ("ėmis", ["ė"]), ("ėse", ["ė"]), ("ėje", ["ė"]), ("ės", ["ė"]), ("ei", ["ė"]), ("es", ["ė"]), ("ę", ["ė", "ęs"]),
    ("iems", ["as", "is", "us"]), ("i", ["as", "is", "us"]),
    # An -us adjective's soft endings (virtualios, stambių, gražią of virtualus, stambus, gražus).
    ("ių", ["us"]), ("ios", ["us"]), ("ioje", ["us"]), ("iomis", ["us"]), ("ioms", ["us"]), ("iose", ["us"]), ("ią", ["us"]),
    ("ias", ["us"]), ("iu", ["us"]), ("ius", ["us"]),
]


def lithuanian_derived():
    """
    The Lithuanian words the dump gives as made from another, with that word and their parts of speech; and the
    masculine nouns a feminine one's table names (mokytojas in mokytoja's), which are no forms of it.
    """
    import gzip
    derived, masculine = defaultdict(set), defaultdict(set)
    if not os.path.exists(LITHUANIAN_DUMP):
        return derived, masculine
    with gzip.open(LITHUANIAN_DUMP, "rt", encoding="utf-8") as dump:
        for line in dump:
            entry = json.loads(line)
            if entry.get("pos") == "noun":
                word = lithuanian_unaccented(entry["word"].lower())
                for form in entry.get("forms", []):
                    tags = set(form.get("tags") or [])
                    named = lithuanian_unaccented(form.get("form", "").lower())
                    if "masculine" in tags and "canonical" not in tags and named != word:
                        masculine[named].add(word)
            for sense in entry.get("senses", []):
                if set(sense.get("tags", [])) & LITHUANIAN_DERIVED_TAGS:
                    for target in sense.get("form_of", []) + sense.get("alt_of", []):
                        if target.get("word"):
                            word = lithuanian_unaccented(entry["word"].lower())
                            derived[word].add((lithuanian_unaccented(target["word"].lower()), entry.get("pos", "")))
    return derived, masculine


def is_wordlike(text):
    """Letters, hyphens and apostrophes; and the vowel signs and other marks of the scripts that write them apart."""
    return all(c.isalpha() or unicodedata.category(c)[0] == "M" or c in "-'ʻ\u200c" for c in text)


def english_share(form):
    """How common a form is in English, as a share of all English words, or 0 without wordfreq."""
    try:
        import wordfreq
    except ImportError:
        return 0.0
    return wordfreq.word_frequency(form, "en")


# Galician joins a verb's pronouns to its end (díxolle, chámase, vémonos, fíxeno, facelo, déuno), and the pack lists
# few such forms: the checker (check_course.py's galician_clitics) cuts them by the same rules.
GALICIAN_PRONOUNS = ("me", "te", "che", "lle", "lles", "nos", "vos", "se", "o", "a", "os", "as", "lo", "la", "los", "las",
                     "no", "na", "nas", "mo", "ma", "mos", "mas", "cho", "cha", "chos", "chas", "llo", "lla", "llos", "llas",
                     "llelo", "llela", "llelos", "llelas", "nolo", "nola", "nolos", "nolas", "volo", "vola", "volos", "volas")
GALICIAN_ENDINGS = sorted(set(GALICIAN_PRONOUNS) | {"se" + p for p in GALICIAN_PRONOUNS if p != "se"}, key=lambda p: (-len(p), p))
GALICIAN_INFINITIVES = ("ar", "er", "ir", "ír", "ór")
GALICIAN_VOWELS = "aeiouáéíóú"
GALICIAN_UNACCENTED = str.maketrans("áéíóú", "aeiou")


def galician_infinitive(word):
    """Whether a word ends as a Galician infinitive does: falar, saír, pór, and supor, but not the preposition por."""
    return word.endswith(GALICIAN_INFINITIVES) or word.endswith("por") and len(word) > 3


def galician_joined(form, verb_of, count):
    """
    The verb a Galician form is, with pronouns joined to it (díxolle: dicir; chámase: chamar; facelo: facer; vémonos:
    ver), or None; [verb_of] gives the verbs a form without pronouns is a form of. The verb's form alone must be the
    commoner, so a noun that looks so is no verb (crime is no cri + me, debate no deba + te, video no vide + o).
    """
    for ending in GALICIAN_ENDINGS:
        if not form.endswith(ending) or len(form) <= len(ending) + 1:
            continue
        stem = form[: -len(ending)]
        last = ending[2:] if ending.startswith("se") and ending != "se" else ending
        diphthong = stem[-1] in "iu" and len(stem) > 1 and stem[-2] in GALICIAN_VOWELS
        bases = [stem, stem.translate(GALICIAN_UNACCENTED)]
        candidates = bases
        if last in ("lo", "la", "los", "las"):
            candidates = [base + end for base in bases for end in ("r", "s")]
        elif last in ("no", "na", "nas") and not diphthong:
            continue
        elif last in ("o", "a", "os", "as") and (stem.endswith(("r", "s")) or diphthong):
            continue
        if last == "nos" and stem.endswith(("mo", "mó")):
            candidates = candidates + [base + "s" for base in bases]
        for candidate in candidates:
            if verb_of(candidate) and count(candidate) >= count(form):
                return verb_of(candidate)
    return None


# Armenian writes ՞ ՛ ՜ over a word's stressed vowel, inside the word (ինչո՞ւ, ո՞վ, գնա՛նք), and ՟ in abbreviations.
ARMENIAN_WORD_MARKS = str.maketrans("", "", "\u055b\u055c\u055e\u055f")
# Leipzig's corpora leave these on their words, with the full stop, comma and apostrophe (է։, համար։, է՝).
ARMENIAN_MARKS = str.maketrans("", "", "\u055a\u055b\u055c\u055d\u055e\u055f\u0589")
# The subtitles lost the marks and cut the word there (ի՞նչ is ի + նչ). The words most often cut, with their pieces,
# in the order they are taken (ո goes to ով before որ, as ր to որ before ուր).
ARMENIAN_CUT = [("ինչ", "ի", "նչ"), ("ինչու", "ինչո", "ւ"), ("ով", "ո", "վ"), ("որ", "ո", "ր"), ("ուր", "ու", "ր"),
                ("որտեղ", "որտե", "ղ"), ("ինչպես", "ինչպե", "ս"), ("երբ", "ե", "րբ")]


def armenian_unmarked(form):
    """A form as the reader matches it: no marks, and և written as one letter (some text has եւ: նաեւ, կարեւոր)."""
    return form.translate(ARMENIAN_MARKS).replace("եւ", "և")


def armenian_rejoin(counts):
    """Gives the subtitles' pieces of a word (ARMENIAN_CUT) back to the word."""
    for word, first, second in ARMENIAN_CUT:
        joined = min(counts.get(first, 0), counts.get(second, 0))
        if joined:
            counts[first] -= joined
            counts[second] -= joined
            counts[word] = counts.get(word, 0) + joined


def normalise(language, form):
    """A form as the reader writes it: Romanian text has ş, ţ turned into ș, ț, and Icelandic subtitles have ð, þ, ó, ý
    misread (ICELANDIC_MOJIBAKE)."""
    if language == "ro":
        return form.replace("ş", "ș").replace("ţ", "ț")
    if language == "is":
        return form.translate(ICELANDIC_MOJIBAKE)
    # Subtitles write some Hindi letters with nukta as one character (ड़ as U+095C), which NFC writes as two, as the pack does.
    if language == "hi":
        return unicodedata.normalize("NFC", form)
    # Latvian web pages write some letters with their marks apart (l + U+0327 for ļ), which the reader and pack join.
    if language == "lv":
        return unicodedata.normalize("NFC", form)
    # Punjabi text writes ਸ਼ ਖ਼ ਗ਼ ਜ਼ ਫ਼ ਲ਼ as one character or two; NFC writes them as two, as the pack does.
    if language == "pa":
        return unicodedata.normalize("NFC", form)
    if language == "fa":
        return frequency_persian.persian_fold(form)
    if language == "ur":
        return frequency_urdu.urdu_fold(form)
    if language == "ps":
        return frequency_pashto.pashto_fold(form)
    if language == "hy":
        return armenian_unmarked(form)
    # Some Vietnamese subtitles write a tone mark as a letter of its own, which the reader and the pack join to the vowel.
    if language == "vi":
        return unicodedata.normalize("NFC", form)
    # Cornish text writes the apostrophe of y'n, dhe'n, ha'y curly too.
    if language == "kw":
        return form.replace("’", "'")
    # Yiddish as the list writes it: וו and וי as two letters, ey as two yods, ay as the ligature with its patah (ײַ).
    if language == "yi":
        return re.sub("\u05f2(?!\u05b7)", "\u05d9\u05d9", form.replace("\u05d9\u05d9\u05b7", "\u05f2\u05b7")).replace(
            "\u05f0", "\u05d5\u05d5").replace("\u05f1", "\u05d5\u05d9")
    if language == "br":
        return breton_apostrophe(form)
    # Kazakh text writes і as the Latin i in many words (едi, кейiн), and some other letters as their Latin look-alikes.
    if language == "kk":
        return frequency_kazakh.normalise(form)
    if language == "af":
        return frequency_afrikaans.normalised(form)
    if language == "uz":
        return frequency_uzbek.normalise(form)
    if language == "be":
        return frequency_belarusian.normalise(form)
    return form


# Vietnamese is written a syllable at a time, and the reader shows each syllable as a word; nothing inflects. The pack's
# forms table links syllables that are other words (người under bạn, thời under thì, ba under hoa: dialect spellings,
# Sino-Vietnamese readings, Nôm characters, classifiers under their nouns), so the list counts each syllable for itself,
# one word for the spellings of a syllable that differ only in where the tone mark sits (hoà, hòa) or in y for i (lý, lí).
VIETNAMESE_TONES = "\u0300\u0301\u0303\u0309\u0323"
VIETNAMESE_SYLLABLE = re.compile(r"(?:ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdđghklmnprstvx])?[aăâeêioôơuưy]{1,3}(?:ch|ng|nh|[cmnpt])?")
VIETNAMESE_FINAL_Y = re.compile(r"(?:ch|kh|ph|qu|th|tr|[bdđhklmnstvx])y")
# A syllable the pack has only as these is a word of the list only as a part of its words of several syllables.
VIETNAMESE_NAMES = {"name", "character", "phrase", "proverb"}
# The syllables of the pack's words of several syllables that are no names.
VIETNAMESE_COMPOUNDS = set()


def vietnamese_spelling(syllable):
    """A syllable's letters without its tone mark, with a final y after a consonant written i, and its tone mark; or None."""
    letters = unicodedata.normalize("NFD", syllable)
    tones = [c for c in letters if c in VIETNAMESE_TONES]
    base = unicodedata.normalize("NFC", "".join(c for c in letters if c not in VIETNAMESE_TONES))
    if len(tones) > 1 or not VIETNAMESE_SYLLABLE.fullmatch(base):
        return None
    return (base[:-1] + "i" if VIETNAMESE_FINAL_Y.fullmatch(base) else base), "".join(tones)


def vietnamese_syllables(freq, pos, compounds):
    """The words of a Vietnamese list, and the other spellings of each with the word they are counted for.

    A syllable is a word when the pack has it, in any of its spellings, as more than a name, or in a word of several
    syllables ([compounds]): many are only parts of such words (bất, nhiên, khả, quốc), which the reader shows as words.
    A syllable's spellings count for its commonest one.
    """
    spellings = defaultdict(list)
    for form in freq:
        spelling = vietnamese_spelling(form)
        if spelling is not None:
            spellings[spelling].append(form)
    words, spelled = set(), {}
    for forms in spellings.values():
        if not any(pos.get(f, set()) - VIETNAMESE_NAMES or f in compounds for f in forms):
            continue
        word = max(forms, key=lambda f: (freq[f], f in pos, f))
        words.add(word)
        spelled.update({f: word for f in forms if f != word})
    return words, spelled


def eszett_spellings(form):
    """The spellings of a form with ss written as ß: every ss at once, and each one alone."""
    spots = [i for i in range(len(form) - 1) if form[i:i + 2] == "ss"]
    if not spots:
        return []
    variants = {form.replace("ss", "ß")}
    for i in spots:
        variants.add(form[:i] + "ß" + form[i + 2:])
    return sorted(variants)


def lower(language, text):
    """Lowercase as the language does: Turkish and Azerbaijani dotted and dotless i keep apart."""
    if language in ("tr", "az"):
        text = text.replace("I", "ı").replace("İ", "i")
    if language == "ps":
        return frequency_pashto.pashto_fold(text)
    return text.lower()


def wordfreq_counts(language, limit):
    import wordfreq
    language = WORDFREQ_CODES.get(language, language)
    if language not in wordfreq.available_languages("best"):
        return None
    # The list's own frequencies: word_frequency would tokenize each word again, which needs MeCab
    # for Japanese and Korean.
    frequencies = wordfreq.get_frequency_dict(language, wordlist="best")
    words = sorted(frequencies, key=lambda w: -frequencies[w])[:limit]
    from importlib.metadata import version as installed
    version = installed("wordfreq")
    counts = {}
    for w in words:
        # wordfreq folds Greek final ς to σ ("τησ"); the dictionary and texts write ς.
        key = w[:-1] + "ς" if language == "el" and w.endswith("σ") else w
        counts[key] = counts.get(key, 0) + frequencies[w]
    return counts, f"wordfreq {version}".strip()


def download(url, name):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        print(f"Downloading {url}", file=sys.stderr)
        # curl uses the system's certificates, which a python.org Python on macOS does not.
        result = subprocess.run(["curl", "-fsSL", "-o", path + ".part", "-w", "%{http_code}", url], capture_output=True, text=True)
        if result.stdout.strip() == "404":
            return None
        if result.returncode != 0:
            sys.exit(f"Could not download {url}: {result.stderr.strip()}")
        os.rename(path + ".part", path)
    return path


def frequencywords_counts(language, limit):
    folder = FALLBACKS.get(language, {}).get("frequencywords", language)
    path = download(f"https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/{folder}/{folder}_full.txt", f"frequencywords-{folder}.txt")
    if path is None:
        return None
    counts = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) == 2:
                word = lower(language, parts[0])
                counts[word] = counts.get(word, 0) + int(parts[1])
            if len(counts) >= limit:
                break
    if language == "hy":
        armenian_rejoin(counts)
    if language == "vi":
        vietnamese_lost_letters(counts)
    return counts, f"FrequencyWords {folder} (OpenSubtitles 2018)"


def vietnamese_lost_letters(counts):
    """
    FrequencyWords' Vietnamese lacks the syllables that are one precomposed letter (ở, ạ, ừ, ồ: ở is 4,236 a million words
    of news, 126 of its subtitles), keeping only their spellings with the tone mark apart, which its subtitles use for
    about one in 58 of a syllable's uses; such a syllable is counted as that spelling scaled by that share, as it is over
    the syllables the list has both ways (ổn, ốm).
    """
    nfc = {w: unicodedata.normalize("NFC", w) for w in counts}
    both = [(counts[nfc[w]], c) for w, c in counts.items() if nfc[w] != w and nfc[w] in counts]
    scale = sum(whole for whole, _ in both) / sum(apart for _, apart in both)
    for w, letter in nfc.items():
        if letter != w and len(letter) == 1 and "\u1e00" <= letter <= "\u1eff" and letter not in counts:
            counts[letter] = round(counts.pop(w) * scale)


def leipzig_counts(language, limit, source="leipzig"):
    corpora = FALLBACKS.get(language, {}).get(source, [])
    counts = {}
    used = []
    for corpus in corpora:
        path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
        if path is None:
            continue
        used.append(corpus)
        if language == "vi":
            for word, n in vietnamese_sentence_counts(path).items():
                counts[word] = counts.get(word, 0) + n
            continue
        if language == "ps":
            for word, n in frequency_pashto.sentence_counts(path).items():
                counts[word] = counts.get(word, 0) + n
            continue
        if language in LEIPZIG_DEDUPED:
            for word, n in leipzig_deduped_counts(language, path).items():
                counts[word] = counts.get(word, 0) + n
            continue
        with tarfile.open(path) as tar:
            member = next(m for m in tar.getmembers() if m.name.endswith("-words.txt"))
            for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 3 and parts[2].isdigit():
                    word = lower(language, parts[1])
                    counts[word] = counts.get(word, 0) + int(parts[2])
    if not used:
        return None
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), f"Leipzig Corpora Collection {', '.join(used)}"


# Corpora counted from their sentences once each, numbers and names aside: Latin Wikipedia's has its asteroid pages' "Qua
# epocha N per dies circa solem movebatur" 5,686 times, which put epocha, sol and moveo in the first twenty, its towns'
# "Incolae X appellantur" over 3,000 times (incola) and its footballers' "X inter alia cum turma X lusit" 300 (turma).
LEIPZIG_DEDUPED = {"la", "cy", "hy"}
# And Kazakh's, whose news pages repeat their share buttons and headings ("Facebook-те бөлісіңіз", "Navigation").
LEIPZIG_DEDUPED.add("kk")
LEIPZIG_NAME = re.compile(r"[^\W\d_]+")


def leipzig_deduped_counts(language, path):
    """A Leipzig corpus's word counts over its sentences that differ in more than their digits and capitalised words (the
    first of each), as the corpus cuts them into words (its -inv_w.txt places each of its words in its sentences)."""
    with tarfile.open(path) as tar:
        members = {m.name.rsplit("-", 1)[-1]: m for m in tar.getmembers() if m.isfile()}
        seen, kept = set(), set()
        for line in io.TextIOWrapper(tar.extractfile(members["sentences.txt"]), encoding="utf-8"):
            number, _, sentence = line.rstrip("\n").partition("\t")
            key = re.sub(r"\d", "0", LEIPZIG_NAME.sub(lambda m: m.group() if m.group().islower() else "X", sentence))
            if key not in seen:
                seen.add(key)
                kept.add(int(number))
        words = {}
        for line in io.TextIOWrapper(tar.extractfile(members["words.txt"]), encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[2].isdigit():
                words[int(parts[0])] = lower(language, parts[1])
        counts = defaultdict(int)
        for line in io.TextIOWrapper(tar.extractfile(members["inv_w.txt"]), encoding="utf-8"):
            word_id, sentence_id, _ = line.split("\t")
            if int(sentence_id) in kept and int(word_id) in words:
                counts[words[int(word_id)]] += 1
    return counts


# Vietnamese names are written with capitals and made of syllables that are words too (Hà Nội, Nguyễn Văn Minh: nội,
# văn, minh), which a corpus's word counts fold into the words; so the sentences are counted here, a capitalised
# syllable only where a sentence or a quote starts.
VIETNAMESE_STARTS = set(".!?:…\"“(")


def vietnamese_sentence_counts(path):
    """A Vietnamese Leipzig corpus's syllables, counted over its sentences without the capitalised ones inside them."""
    counts = defaultdict(int)
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            sentence = unicodedata.normalize("NFC", line.rstrip("\n").partition("\t")[2])
            end = 0
            for match in WIKI_WORD.finditer(sentence):
                word = match.group()
                starts = end == 0 or any(c in VIETNAMESE_STARTS for c in sentence[end:match.start()])
                end = match.end()
                if word.islower() or starts and word[0].isupper() and (len(word) == 1 or word[1:].islower()):
                    counts[word.lower()] += 1
    return counts
# Maltese is counted from Leipzig's sentences, cut into words as the reader cuts them (letters and the apostrophe, no hyphen):
# Leipzig's own words keep the article with its noun (il-kelb, tad-dar, fl-aħħar), a fifth of the text, which no dictionary
# has. The article and a preposition joined to it (il, it, tal, tad, fis, mill) are counted before a hyphen as "il-",
# "tad-" (MALTESE_JOINED), which go to the article and the preposition and are listed without the hyphen; a word cut short
# before another (f'Malta, b'mod, m'hemmx, x'inhu) is cut after its apostrophe, as the reader cuts it; and an apostrophe
# ending a word is kept where the word has it (ta', ma', seta'), not where it closes a quotation.
MALTESE_WORD = re.compile("[a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ']+")
MALTESE_ELIDED = re.compile("^([fbmxst]')(?=[^\\W\\d_])")
MALTESE_APOSTROPHES = str.maketrans({"´": "'", "`": "'", "’": "'", "‘": "'"})
# The article's spellings before a hyphen, and the prepositions written onto it.
MALTESE_ARTICLE = ("il", "l", "it", "id", "is", "ir", "iż", "ix", "iċ", "in", "iz", "t", "d", "s", "r", "ż", "x", "ċ", "n", "z")
MALTESE_ARTICLE_TAILS = ("l", "t", "d", "s", "ż", "x", "ċ", "n", "r", "z")
MALTESE_JOINED_STEMS = {"ta": "ta'", "fi": "fi", "bi": "bi", "ma": "ma'", "għa": "għal", "li": "lil", "mi": "minn", "sa": "sa",
                        "ġo": "ġo", "bħa": "bħal"}
MALTESE_JOINED = {**{a + "-": "il" for a in MALTESE_ARTICLE}, "fl-": "fi", "bl-": "bi"}
for _stem, _preposition in MALTESE_JOINED_STEMS.items():
    for _tail in MALTESE_ARTICLE_TAILS:
        # The l doubles after għa, li, mi and bħa (għall-, lill-, mill-, bħall-), not after ta, fi, bi, ma, sa, ġo (tal-, fil-).
        MALTESE_JOINED[_stem + _tail + ("l" if _tail == "l" and _stem in ("għa", "li", "mi", "bħa") else "") + "-"] = _preposition
# The words cut short before another, by the word they stand for.
MALTESE_SHORT = {"f'": "fi", "b'": "bi", "m'": "ma", "s'": "sa", "t'": "ta'", "x'": "xi", "'l": "lejn", "'il": "lejn"}
OVERRIDES.setdefault("mt", {}).update({
    **{joined: [word] for joined, word in MALTESE_JOINED.items()}, **{short: [word] for short, word in MALTESE_SHORT.items()},
    **{word: [word] for word in set(MALTESE_JOINED.values()) | set(MALTESE_SHORT.values())}, "l": ["il"]})
# The months and the days the pack has only capitalised, as Maltese writes them; the other days are spelled as numbers
# (Tnejn, Tlieta, Erbgħa), ġimgħa "week" and ħadd "nobody", and share their entries.
MALTESE_CAPITALISED = {"jannar", "frar", "marzu", "april", "mejju", "ġunju", "lulju", "awwissu", "settembru", "ottubru", "novembru",
                       "diċembru", "ħamis", "sibt"}
# And the nationalities and continents, which it has only capitalised, some only as names (Malti, Taljan, Afrika, Asja), and
# Ċina, which it lacks: words, shown capitalised.
MALTESE_CAPITALISED_WORDS = {"malti", "franċiż", "taljan", "għarbi", "afrika", "asja"}
MALTESE_NAMED_WORDS = {"ċina": "Ċina"}


MALTESE_VOWELS = set("aeiouàèìòù")


def maltese_generated_forms(db):
    """
    The forms the Maltese pack lacks, by the words they are forms of. A word starting with two consonants takes an i before
    it after a consonant or at the start of a sentence (ikun of jkun, isir of jsir, insibu of nsibu, issir of ssir,
    iskejjel of skejjel; the j and w of jC and wC become that vowel: ikun, uħud), which the pack leaves out; and the forms
    of the verbs whose stem ends in għ, written with an apostrophe (jista', jibqa', jerġa'), which it has only in the
    negative (jistax, jibqax), and which text also writes without the apostrophe.
    """
    lemmas = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        lemmas[form].add(lower("mt", lemma))
    for (word,) in db.execute("SELECT word_lc FROM entries"):
        lemmas[word].add(word)
    out = defaultdict(set)
    for form, of in list(lemmas.items()):
        # A form sent to other words by hand (jgħin to għen, not għan) sends its spellings with them.
        of = set(OVERRIDES.get("mt", {}).get(form, of))
        letters = form.replace("għ", "\x01")
        if len(letters) >= 2 and letters[0] not in MALTESE_VOWELS | {"\x01"} and letters[0].isalpha() and (
                letters[1] == "\x01" or letters[1].isalpha() and letters[1] not in MALTESE_VOWELS):
            out["i" + form[1:] if form[0] == "j" else "u" + form[1:] if form[0] == "w" else "i" + form].update(of)
        if form.endswith("ax") and any(l.endswith("'") for l in of):
            for spelled in (form[:-1] + "'", form[:-1]):
                out[spelled].update(l for l in of if l.endswith("'"))
    return {form: of for form, of in out.items() if form not in lemmas}


def maltese_pieces(word, known):
    """The words a run of letters and apostrophes is, as the reader cuts it; [known] holds the words spelled with an apostrophe."""
    lowered = lower("mt", word)
    elided = MALTESE_ELIDED.match(lowered)
    if elided:
        return [elided.group(1)] + maltese_pieces(word[2:], known)
    if lowered in ("'l", "'il"):
        return [lowered]
    lowered = lowered.lstrip("'")
    while lowered.endswith("'") and lowered not in known:
        lowered = lowered[:-1]
    return [lowered] if lowered else []


# Much Maltese web text is typed without its letters' marks (ghandu for għandu, hafna for ħafna, zgur for żgur). A sentence
# with no marked letter and a word that is none but one with marks (MALTESE_MARKS) is left out; its words, read as written,
# would add to look-alikes (hu for ħu, dar, hares) and drop the words they stand for.
MALTESE_MARKED = re.compile("[ħġċżĦĠĊŻ]")
MALTESE_MARKS = {"h": "ħ", "z": "ż", "c": "ċ", "g": "ġ"}


def maltese_unmarked(word, known):
    """Whether [word] (lowercase) is a word of [known] typed without its marks."""
    if "gh" in word:
        return True
    if word in known:
        return False
    slots = [i for i, letter in enumerate(word) if letter in MALTESE_MARKS]
    if not slots or len(slots) > 6:
        return False
    for marked in range(1, 1 << len(slots)):
        letters = list(word)
        for bit, i in enumerate(slots):
            if marked >> bit & 1:
                letters[i] = MALTESE_MARKS[letters[i]]
        if "".join(letters) in known:
            return True
    return False


def maltese_leipzig_sentences(language, source):
    """The sentences of a language's Leipzig corpora for [source], with the names of those on disk."""
    used = []

    def sentences():
        for corpus, path in found:
            with tarfile.open(path) as tar:
                member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
                for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
                    yield line.rstrip("\n").partition("\t")[2]

    found = []
    for corpus in FALLBACKS[language][source]:
        path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
        if path is not None:
            found.append((corpus, path))
            used.append(corpus)
    return (sentences(), f"Leipzig Corpora Collection {', '.join(used)}") if used else None


# The Maltese Wikipedia's articles (namespace 0), cut into sentences: lists, tables and headings are left out, and a sentence
# is counted once by its shape (its capitalised words and numbers as placeholders), as the stubs a bot wrote for every town or
# year repeat one sentence with another name.
MALTESE_WIKI_LISTED = re.compile(r"(?m)^[*#:;|!{].*$")
MALTESE_WIKI_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


def maltese_wikipedia_sentences(language):
    import bz2
    path = download("https://dumps.wikimedia.org/mtwiki/latest/mtwiki-latest-pages-articles.xml.bz2", "wikipedia-mt.xml.bz2")
    if path is None:
        return None

    def sentences():
        seen, page, in_text, namespace = set(), [], False, None
        with bz2.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                if "<ns>" in line:
                    namespace = line.strip()
                if "<text" in line:
                    in_text = True
                    line = line[line.index(">", line.index("<text")) + 1:]
                if not in_text:
                    continue
                end = line.find("</text>")
                page.append(line if end < 0 else line[:end])
                if end < 0:
                    continue
                in_text = False
                text, page = "".join(page), []
                if namespace != "<ns>0</ns>" or text.lstrip().lower().startswith("#"):
                    continue
                text = html.unescape(strip_templates(WIKI_HEADING.sub(" ", text)))
                for noise in WIKI_NOISE:
                    text = noise.sub(" ", text)
                text = MALTESE_WIKI_LISTED.sub(" ", WIKI_LINK.sub(r"\1", text))
                text = re.sub(r"'{2,}", " ", text)
                for sentence in MALTESE_WIKI_SENTENCE.split(text):
                    shape = re.sub(r"\d+", "0", " ".join("X" if w[:1] != w[:1].lower() else w for w in sentence.split()))
                    if shape.strip() and shape not in seen:
                        seen.add(shape)
                        yield sentence

    return sentences(), "mt.wikipedia.org articles"


# Some news sentences are UTF-8 read as Windows-1252 (gÄ§andha for għandha, Å»ied for Żied, Ä and a space for Ġ) and some
# web pages write ħ as the Cyrillic ћ (gћandha): they are mended before they are cut, as their pieces (andha, ied, izzjoni)
# are no words. Links and HTML entities (&nbsp;) are left out.
MALTESE_MOJIBAKE = re.compile("Ä[§¡‹¦ ]|Å[¼»]|â€")
MALTESE_MOJIBAKE_PAIR = re.compile("â€.|[ÂÃÄÅ].")
MALTESE_CYRILLIC = str.maketrans({"ћ": "ħ", "Ћ": "Ħ"})
MALTESE_LINK = re.compile(r"https?://\S*|www\.\S*|&[a-z]+;|\bnbsp\b")
# The marks of text left damaged next to a word.
MALTESE_DAMAGE = set("ÂÃÄÅ§¡‹¦¼»€\ufffd")


def maltese_mended(sentence):
    """[sentence] with its Windows-1252 misreadings read as UTF-8 again, ћ as ħ, and without links and entities."""
    sentence = sentence.translate(MALTESE_CYRILLIC)
    if MALTESE_MOJIBAKE.search(sentence):
        def mend(match):
            raw = bytearray()
            for c in match.group(0):
                try:
                    raw += b"\xa0" if c == " " else c.encode("cp1252")
                except UnicodeEncodeError:
                    if ord(c) > 255:
                        return match.group(0)
                    raw.append(ord(c))
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return match.group(0)

        sentence = MALTESE_MOJIBAKE_PAIR.sub(mend, sentence)
    return MALTESE_LINK.sub(" ", sentence)


def maltese_counts(language, limit, source="leipzig"):
    db = sqlite3.connect(os.path.join(DICTIONARIES, f"{language}-en.sqlite"))
    words = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms")} | set(maltese_generated_forms(db))
    known = {w for w in words if "'" in w}
    counts = defaultdict(int)
    found = maltese_wikipedia_sentences(language) if source == "maltese_wikipedia" else maltese_leipzig_sentences(language, source)
    if found is None:
        return None
    sentences, label = found
    for sentence in sentences:
        sentence = maltese_mended(sentence).translate(MALTESE_APOSTROPHES)
        if not MALTESE_MARKED.search(sentence) and any(
                maltese_unmarked(piece, words) for match in MALTESE_WORD.finditer(sentence)
                for piece in maltese_pieces(match.group(0), known)):
            continue
        cut, end = [], 0
        for match in MALTESE_WORD.finditer(sentence):
            pieces = maltese_pieces(match.group(0), known)
            if pieces and sentence[match.end():match.end() + 1] == "-" and pieces[-1] + "-" in MALTESE_JOINED:
                pieces[-1] += "-"
            elif pieces and sentence[match.end():match.end() + 1] == "-":
                # A word written before a hyphen and another word is a compound's first piece (kontro-eżami, Kon-Katidral);
                # not a number before its article (ħdax-il sena), nor this one assimilated (daż-żmien).
                after = MALTESE_WORD.match(sentence, match.end() + 1)
                if after and after.group(0).lower() != "il" and after.group(0)[:1].lower() != pieces[-1][-1:]:
                    frequency_maltese.HYPHENED[pieces[-1]] += 1
            for piece in pieces:
                counts[piece] += 1
            if pieces:
                starts = not cut or any(c in VIETNAMESE_STARTS for c in sentence[end:match.start()])
                written = match.group(0)[2 * (len(pieces) - 1):]
                # A word written after a capitalised one and a space, capitalised itself (George Bush, Glasgow Rangers): a
                # name's later piece if the first is a name (frequency_maltese).
                if cut and not starts and written[:1].isupper() and cut[-1][1][:1].isupper() and (
                        sentence[end:match.start()] == " "):
                    frequency_maltese.AFTER[cut[-1][0], pieces[-1]] += 1
                if {sentence[match.start() - 1:match.start()], sentence[match.end():match.end() + 1]} & MALTESE_DAMAGE or (
                        MALTESE_DAMAGE & set(match.group(0))):
                    frequency_maltese.DAMAGED[pieces[-1]] += 1
                cut.append((pieces[-1], written, starts))
            end = match.end()
        # And how often each word is written in lowercase where no sentence starts, which tells a word from a name, and in a
        # sentence the pack knows most words of, which tells it from English (frequency_maltese).
        maltese = 2 * sum(p in words or p in MALTESE_JOINED or p in MALTESE_SHORT for p, _, _ in cut) >= len(cut)
        for piece, written, starts in cut:
            frequency_maltese.AMONG_MALTESE[piece] += maltese
            frequency_maltese.SEEN_IN[piece] += 1
            if not starts:
                frequency_maltese.WRITTEN[piece] += 1
                frequency_maltese.LOWER[piece] += written == written.lower()
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), label


# A Thai letter alone (จ of อบจ., ด of ริชาร์ด): the dictionary has every one, but they are no words, ก็ and ณ aside.
THAI_LETTER = re.compile("[ก-ฮ][็-ํ]*")
THAI_LETTER_WORDS = {"ก็", "ณ"}


def thai_counts(path, segment, words):
    """
    A Thai Leipzig corpus's words, counted over its sentences as [segment] cuts them by the lexicon [words], but those touching a
    point (พล.อ., ครม., อ.ประยุทธ์: abbreviations), letters alone or letters no word covers (names, foreign words: their other
    pieces are words to the dictionary, ริ, ชา of ริ|ชา|ร์|ด), which the corpus's own word counts cannot tell apart.
    """
    counts = defaultdict(int)
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-sentences.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            sentence = line.rstrip("\n").partition("\t")[2]
            for match in THAI_RUN.finditer(sentence):
                pieces = segment(match.group(0))
                known = [p in words and (p in THAI_LETTER_WORDS or not THAI_LETTER.fullmatch(p)) for p in pieces]
                for i, piece in enumerate(pieces):
                    if not known[i] or i > 0 and not known[i - 1] or i + 1 < len(pieces) and not known[i + 1]:
                        continue
                    if i == 0 and sentence[match.start() - 1:match.start()] == "." or i + 1 == len(pieces) and sentence[match.end():match.end() + 1] == ".":
                        continue
                    counts[piece] += 1
    return counts


# Wikipedia markup that is not running text: templates, tables, references, files and comments.
WIKI_NOISE = [
    re.compile(r"<!--.*?-->", re.S),
    re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", re.S),
    re.compile(r"\{\|.*?\|\}", re.S),
    re.compile(r"\[\[(?:[^\]|:]+):[^\]]*\]\]"),
    re.compile(r"<[^>]+>"),
    re.compile(r"https?://\S+"),
]
WIKI_LINK = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]")
# A letter, or a combining mark of the scripts whose vowel signs Python does not count as letters.
WIKI_LETTER = r"[^\W\d_]|[\u0300-\u036f\u0591-\u05c7\u064b-\u065f\u0670\u0730-\u074a\u0900-\u0dff\u0e31\u0e34-\u0e3a\u0e47-\u0e4e\u0eb1\u0eb4-\u0ebc\u0ec8-\u0ecd\u17b4-\u17d3]"
WIKI_WORD = re.compile(rf"(?:{WIKI_LETTER})+(?:['’ʻ\u200c-](?:{WIKI_LETTER})+)*")
# Lao Wikipedia writes a zero-width space (or a soft hyphen) between the syllables of many words (ປະ\u200bເທດ), where no word
# ends: they are dropped, and the text cut into words as any Lao text is.
WIKI_JOINED = {"lo": re.compile("[\u200b\u00ad]")}

# A Wikipedia's own word for a redirect page, which is no article ("#athsheoladh [[Baile Átha Cliath]]", 15,000 pages).
WIKI_REDIRECTS = {"ga": "#athsheoladh"}
# Wikipedias whose section headings are left out: nearly every Irish page ends "Tagairtí" (references), "Féach
# freisin" (see also), "Naisc sheachtracha" (external links), which put tagairt, nasc and seachtrach in the first 250.
# Georgian pages end the same way: "სქოლიო" (footnotes), "რესურსები ინტერნეტში" (internet resources), "იხილეთ აგრეთვე".
# And Cornish ones "Devynnow" (sources).
WIKI_HEADINGLESS = {"ga", "ka", "kw"}
# Wikipedias of which only the articles count: the Cornish dump's Lua modules, templates and talk pages are a quarter of its
# words, in English (frequency_cornish).
WIKI_ARTICLES_ONLY = {"kw"}
# How often a Cornish form is written in the articles, and how often in lower case: names are capitalised (frequency_cornish).
CORNISH_COUNT, CORNISH_LOWER = defaultdict(int), defaultdict(int)
WIKI_HEADING = re.compile(r"^=+[^\n]*=+[ \t]*$", re.M)


def strip_templates(text):
    """The text without {{templates}}, which nest."""
    out, depth, i = [], 0, 0
    while i < len(text):
        if text.startswith("{{", i):
            depth += 1
            i += 2
        elif text.startswith("}}", i) and depth:
            depth -= 1
            i += 2
        else:
            if not depth:
                out.append(text[i])
            i += 1
    return "".join(out)


def wikipedia_counts(language, limit, separated=None, joined=None):
    """
    The counts of the words of a language's Wikipedia articles, the [limit] commonest; with [separated], a dict, that counts
    besides how often each was written with a zero-width space before or after it, as Khmer's are where an editor separated
    its words; with [joined], a dict, that counts too the words of the articles with their zero-width spaces dropped.
    """
    wiki = WIKIPEDIAS.get(language, language)
    name = f"wikipedia-{wiki}.xml.bz2"
    path = download(f"https://dumps.wikimedia.org/{wiki}wiki/latest/{wiki}wiki-latest-pages-articles.xml.bz2", name)
    if path is None:
        return None
    import bz2
    counts = defaultdict(int)
    page = []
    in_text = False
    namespace = None
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if language in WIKI_ARTICLES_ONLY and "<ns>" in line:
                namespace = line.strip()
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if in_text:
                end = line.find("</text>")
                page.append(line if end < 0 else line[:end])
                if end >= 0:
                    in_text = False
                    text = "".join(page)
                    page = []
                    if text.lstrip().lower().startswith("#redirect"):
                        continue
                    if language in WIKI_REDIRECTS and text.lstrip().lower().startswith(WIKI_REDIRECTS[language]):
                        continue
                    if language in WIKI_ARTICLES_ONLY and namespace != "<ns>0</ns>":
                        continue
                    if language in WIKI_HEADINGLESS:
                        text = WIKI_HEADING.sub(" ", text)
                    text = html.unescape(strip_templates(text))
                    for noise in WIKI_NOISE:
                        text = noise.sub(" ", text)
                    text = WIKI_LINK.sub(r"\1", text)
                    if language in WIKI_JOINED:
                        text = WIKI_JOINED[language].sub("", text)
                    if separated is None:
                        for word in WIKI_WORD.findall(text):
                            counts[lower(language, word)] += 1
                            if language == "kw":
                                CORNISH_COUNT[normalise(language, lower(language, word))] += 1
                                CORNISH_LOWER[normalise(language, word)] += word == lower(language, word)
                        continue
                    for match in WIKI_WORD.finditer(text):
                        word = lower(language, match.group(0))
                        counts[word] += 1
                        if text[match.start() - 1:match.start()] == ZWSP or text[match.end():match.end() + 1] == ZWSP:
                            separated[word] += 1
                    if joined is not None:
                        for word in WIKI_WORD.findall(text.replace(ZWSP, "")):
                            joined[lower(language, word)] += 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), f"{wiki}.wikipedia.org articles"


def breton_wikipedia_counts(language, limit):
    """
    The Breton Wikipedia's articles counted as wikipedia_counts counts them, the [limit] commonest, and how they write each
    word: with a capital, in headings, beside foreign words (frequency_breton.USAGE).
    """
    path = download("https://dumps.wikimedia.org/brwiki/latest/brwiki-latest-pages-articles.xml.bz2", "wikipedia-br.xml.bz2")
    if path is None:
        return None
    import bz2
    counts = defaultdict(int)
    frequency_breton.USAGE.clear()
    page = []
    in_text = False
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if in_text:
                end = line.find("</text>")
                page.append(line if end < 0 else line[:end])
                if end >= 0:
                    in_text = False
                    text = "".join(page)
                    page = []
                    if text.lstrip().lower().startswith("#redirect"):
                        continue
                    text = html.unescape(strip_templates(text))
                    for noise in WIKI_NOISE:
                        text = noise.sub(" ", text)
                    text = WIKI_LINK.sub(r"\1", text)
                    frequency_breton.count_page(text, counts, WIKI_WORD, lambda w: lower(language, w))
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), "br.wikipedia.org articles"


# Ancient Greek is the New Testament as MorphGNT parses the SBLGNT, each word with its lemma given by hand; MorphGNT writes a
# name's lemma with a capital. A lemma written with a letter in brackets (οὕτω(ς), ἔξεστι(ν)) is cited without it, or as
# GREEK_LEMMAS has it.
MORPHGNT_URL = "https://github.com/morphgnt/sblgnt/archive/refs/heads/master.zip"
GREEK_LEMMAS = {"οὕτω(ς)": "οὕτως"}
GREEK_ACCENTS = "\u0301\u0342"


def greek_folded(form):
    """
    An Ancient Greek form as the reader matches it (AncientGreekParser): the grave a final syllable takes before another
    word is the acute, and the second accent an enclitic throws back onto the word before it (ἄνθρωπός τις, εἶπέν μοι) is
    left out. The apostrophe of an elided word (κατ’, δι’) is the straight one, as the reader's substitutions make it.
    """
    decomposed = unicodedata.normalize("NFD", form.replace("\u2019", "'")).replace("\u0300", "\u0301")
    accents = [i for i, c in enumerate(decomposed) if c in GREEK_ACCENTS]
    if len(accents) > 1 and decomposed[accents[-1]] == "\u0301":
        decomposed = decomposed[:accents[-1]] + decomposed[accents[-1] + 1:]
    return unicodedata.normalize("NFC", decomposed)


def build_greek(size):
    """
    The Ancient Greek list: MorphGNT's lemmas, as the Koine of the New Testament cites them (γίνομαι, θέλω), by how often
    the text has them, each with the forms it is written in there, folded as the reader matches them; names are left out.
    """
    path = download(MORPHGNT_URL, "morphgnt.zip")
    if path is None:
        sys.exit("No frequency source has grc")
    import zipfile
    counts = defaultdict(int)
    forms = defaultdict(lambda: defaultdict(int))
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            if not name.endswith("-morphgnt.txt"):
                continue
            for line in z.read(name).decode("utf-8").splitlines():
                parts = line.split()
                if len(parts) != 7 or parts[6][0].isupper():
                    continue
                lemma = GREEK_LEMMAS.get(parts[6]) or re.sub(r"\(.\)", "", parts[6])
                counts[lemma] += 1
                forms[lemma][greek_folded(lower("grc", parts[4]))] += 1
    ranked = sorted(counts, key=lambda w: (-counts[w], w))[:size]
    label = f"MorphGNT lemmas of the SBLGNT ({SOURCE_LICENCES['morphgnt']})"
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        counted = sorted(forms[word], key=lambda f: (-forms[word][f], f))[:FORMS_PER_WORD]
        lines.append(word + "\t" + " ".join(counted))
    return "\n".join(lines) + "\n", label


# Everyday sentences, for a language whose other sources are all Wikipedia: Tatoeba's sentences in it (by Tatoeba's
# code) and the sentences Common Voice offers its speakers to read (by its locale, at a commit of its repository, whose
# server/data/<locale> folder has them in these files). Each folder in CACHE has a README with the licence. Of the Irish
# files, the President's speeches (uachtaran) and the Acts (achtanna) are left out: they are no everyday text, and one
# file's set phrases (fíorchaoin fáilte, ar an bhfichiú lá) would lift its words alone.
EVERYDAY = {
    # Of the Welsh files, paldaruo is lists of words chosen for their sounds, teitlau_wicipedia and cwestiynau_wicipedia
    # are names of people and pages, and singleword-benchmark is the digits; covost is EVERYDAY_MIXED's.
    "cy": {"tatoeba": "cym", "commonvoice": ("cy", "70dde553e48d7d0da452ba4ba070c001f65db88c", [
        "brawddegauindeg", "cwestiynau_addysg", "cwestiynau_amrywiol", "macsen", "newyddion", "sentence-collector",
        "ymadroddion"])},
    "ga": {"tatoeba": "gle", "commonvoice": ("ga-IE", "70dde553e48d7d0da452ba4ba070c001f65db88c", [
        "aesop", "ancomhgar", "anmhathair", "ceisteanna", "freagrai", "graimear_na_gaedhilge", "minimal_pairs",
        "seananocoistin", "seanfhocail", "sentence-collector"])},
    # Of the Georgian files, wiki.ka is sentences from its Wikipedia, which the list has already, and
    # singleword-benchmark is the digits.
    "ka": {"tatoeba": "kat", "commonvoice": ("ka", "70dde553e48d7d0da452ba4ba070c001f65db88c", ["sentence-collector"])},
    # Common Voice's Armenian (hy-AM) has only hy_wiki, sentences of Wikipedia, which the list counts already: it is left out.
    "hy": {"tatoeba": "hye"},
    "yi": {"tatoeba": "yid"},
}
# The names of the people in Tatoeba's sentences (Tom, Mary) with their case endings, where the language writes them
# without a capital: Georgian ტომი is a book's "volume" as well, and Tom is in one Georgian sentence of ten.
EVERYDAY_NAMES = {"ka": {
    "ტომ", "ტომი", "ტომს", "ტომმა", "ტომის", "ტომთან", "ტომზე", "ტომიც", "ტომა", "ტომას", "ტომისაა", "ტომისთვის",
    "ტომისგან", "ტომით", "ტომია", "მერი", "მერის", "მერიმ", "მერისთან", "მერისგან"}}
# Common Voice sentences left out by the beginnings of their words: a tenth of the Georgian sentence-collector is
# arithmetic lessons ("ორს დამატებული სამი უდრის ხუთს"), which lifted რიცხვი, უდრის and ათეული into the first 600.
EVERYDAY_SKIP = {"ka": ("რიცხვ", "უდრის", "ტოლი", "ტოლია", "ათეულ", "ასეულ", "ერთეულ", "ასიან", "დამატებულ", "გამოკლებულ",
                        "მინუს", "პლუს", "მივუმატ", "დავუმატ", "გამოვაკელ", "გამოვაკლ", "კვადრატ")}
# Sentences of everyday and other text together, weighted apart from those (SOURCE_WEIGHTS).
EVERYDAY_MIXED = {"cy": {"commonvoice": ("cy", "70dde553e48d7d0da452ba4ba070c001f65db88c", ["covost"])}}
# What is taken off each word's count in them: a word they have once is no evidence, in so few sentences.
EVERYDAY_DISCOUNT = 1


def everyday_counts(language, limit, sources=None):
    """
    The word counts of a language's everyday sentences (EVERYDAY, or the [sources] given), each sentence once, or None. A
    word written only with a capital, and with one inside a sentence (Tom, Máire), is a name and left out; a sentence's
    first word counts as lowercase.
    """
    sources = sources or EVERYDAY.get(language)
    if not sources:
        return None
    paths, used = [], []
    code = sources.get("tatoeba")
    if code:
        name = os.path.join(f"tatoeba-{code}", f"{code}_sentences.tsv.bz2")
        os.makedirs(os.path.join(CACHE, os.path.dirname(name)), exist_ok=True)
        path = download(f"https://downloads.tatoeba.org/exports/per_language/{code}/{code}_sentences.tsv.bz2", name)
        if path:
            paths.append(path)
            used.append(f"Tatoeba {code}")
    voiced = []
    if "commonvoice" in sources:
        locale, commit, files = sources["commonvoice"]
        os.makedirs(os.path.join(CACHE, f"commonvoice-{locale}"), exist_ok=True)
        got = [download(f"https://raw.githubusercontent.com/common-voice/common-voice/{commit}/server/data/{locale}/{f}.txt",
                        os.path.join(f"commonvoice-{locale}", f"{f}.txt")) for f in files]
        if any(got):
            voiced = [p for p in got if p]
            paths += voiced
            used.append(f"Common Voice {locale} sentences")
    if not paths:
        return None
    import bz2
    sentences = {}
    skip = EVERYDAY_SKIP.get(language)
    for path in paths:
        with (bz2.open(path, "rt", encoding="utf-8") if path.endswith(".bz2") else open(path, encoding="utf-8")) as f:
            for line in f:
                text = line.rstrip("\n").split("\t")[-1].strip()
                if skip and path in voiced and any(w.startswith(skip) for w in WIKI_WORD.findall(lower(language, text))):
                    continue
                if text:
                    sentences.setdefault(text.replace("’", "'"), None)
    words, capital, plain = defaultdict(int), set(), set()
    names = EVERYDAY_NAMES.get(language, set())
    for text in sentences:
        if language == "hy":
            text = text.translate(ARMENIAN_WORD_MARKS)
        for i, word in enumerate(WIKI_WORD.findall(text)):
            key = lower(language, word)
            if key in names:
                continue
            words[key] += 1
            if word[0] != key[0]:
                if i:
                    capital.add(key)
            else:
                plain.add(key)
    counts = {w: n - EVERYDAY_DISCOUNT for w, n in words.items()
              if n > EVERYDAY_DISCOUNT and not (w in capital and w not in plain)}
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), " and ".join(used)


AZERBAIJANI_SUBTITLES = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/mono/az.txt.gz"
# A word as the reader takes it: letters, and an apostrophe between them (Qur'an); a hyphen parts words (ola-ola).
AZERBAIJANI_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def azerbaijani_subtitle_counts(language, limit):
    """
    The word counts of OPUS's Azerbaijani subtitles (OpenSubtitles v2024; FrequencyWords has none), or None. Two lines in
    five are in the Arabic alphabet (South Azerbaijani, as written in Iran) and left out. A word written only with a
    capital, and with one inside a line (Tim, Bakı), is a name and left out too; a line's first word counts as lowercase.
    """
    if language != "az":
        return None
    path = download(AZERBAIJANI_SUBTITLES, "opus-opensubtitles-v2024-az.txt.gz")
    if path is None:
        return None
    import gzip
    words, capital, plain = defaultdict(int), set(), set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if any("\u0600" <= c <= "\u06ff" for c in line):
                continue
            for i, word in enumerate(AZERBAIJANI_WORD.findall(line.replace("’", "'"))):
                key = lower(language, word)
                words[key] += 1
                if word[0] != key[0]:
                    if i:
                        capital.add(key)
                else:
                    plain.add(key)
    counts = {w: n for w, n in words.items() if not (w in capital and w not in plain)}
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), "OPUS OpenSubtitles v2024 az"


def uzbek_counts(language, limit, source):
    """The word counts of Uzbek news, Wikipedia or web text, read as the reader reads them (frequency_uzbek.count_lines)."""
    if language != "uz":
        return None
    if source == "uzbek_web":
        path = download(frequency_uzbek.CC100, "cc100-uz.txt.xz")
        if path is None:
            return None
        counts = frequency_uzbek.count_lines(frequency_uzbek.cc100_lines(path), frequency_uzbek.USAGE.setdefault(source, {}))
        label = "CC-100 uz"
    else:
        used, lines = [], []
        for corpus in frequency_uzbek.LEIPZIG_NEWS if source == "uzbek_news" else frequency_uzbek.LEIPZIG_WIKIPEDIA:
            path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            if path is not None:
                used.append(corpus)
                lines.append(frequency_uzbek.leipzig_sentences(path))
        if not used:
            return None
        counts = frequency_uzbek.count_lines((line for corpus in lines for line in corpus), frequency_uzbek.USAGE.setdefault(source, {}))
        label = f"Leipzig Corpora Collection {', '.join(used)}"
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), label


SOURCES = {"wordfreq": wordfreq_counts, "frequencywords": frequencywords_counts, "leipzig": leipzig_counts, "wikipedia": wikipedia_counts,
           "everyday": everyday_counts, "everyday_mixed": lambda language, limit: everyday_counts(language, limit, EVERYDAY_MIXED.get(language)),
           "wikipedia_sentences": lambda language, limit: leipzig_counts(language, limit, "wikipedia_sentences"),
           "maltese": maltese_counts, "maltese_web": lambda language, limit: maltese_counts(language, limit, "maltese_web"),
           "maltese_wikipedia": lambda language, limit: maltese_counts(language, limit, "maltese_wikipedia"),
           "subtitles": azerbaijani_subtitle_counts,
           "uzbek_news": lambda language, limit: uzbek_counts(language, limit, "uzbek_news"),
           "uzbek_web": lambda language, limit: uzbek_counts(language, limit, "uzbek_web"),
           "uzbek_wikipedia": lambda language, limit: uzbek_counts(language, limit, "uzbek_wikipedia")}


class Lemmatizer:
    def __init__(self, code):
        import simplemma
        self.simplemma = simplemma
        self.code = code

    def is_known(self, form):
        return self.simplemma.is_known(form, lang=self.code)

    def lemmatize(self, form):
        return self.simplemma.lemmatize(form, lang=self.code)


def simplemma_for(language):
    """simplemma for the language, or None when it is not installed or lacks the language."""
    # Albanian's forms the pack lacks are in frequency_albanian's table instead.
    if language == "sq":
        return None
    try:
        lemmatizer = Lemmatizer(SIMPLEMMA_CODES.get(language, language))
        lemmatizer.is_known("a")
        return lemmatizer
    except (ImportError, ValueError):
        return None


# Scottish Gaelic. Its only text is its Wikipedia: mostly stubs made to a pattern (towns, years, chemists) and lists of links,
# whose words (iomradh, ceanglaiche, cilemeatair, ceimigear) ranked above tapadh (2808) and orm (3120). Three things mend that.
# Of the Wikipedia only articles count, without their headings and list lines, each sentence once, numbers and names aside,
# and without capitalised words inside a sentence, which are pieces of names (Baile Àtha Cliath, Rìgh na h-Alba).
# And the everyday sentences that exist are blended in at half the weight: Tatoeba's (1,059 sentences, 6,900 words) and the
# examples in the dictionary pack (Common Voice has no Gaelic). So few words at half the blend make a word they have 5 times
# about the 500th and one they have 3 times about the 1500th.
# What Wikipedia has only in lists and names (GAELIC_REST) just fills the end of the list.
SOURCE_ORDER["gd"] = ["gaelic_wikipedia", "gaelic_everyday", "gaelic_rest"]
BLEND.add("gd")
SOURCE_WEIGHTS["gd"] = {"gaelic_wikipedia": 0.495, "gaelic_everyday": 0.495, "gaelic_rest": 0.01}
SOURCE_LICENCES["gaelic_wikipedia"] = SOURCE_LICENCES["wikipedia"]
SOURCES["breton_wikipedia"] = breton_wikipedia_counts
SOURCE_LICENCES["breton_wikipedia"] = SOURCE_LICENCES["wikipedia"]
SOURCE_LICENCES["gaelic_rest"] = SOURCE_LICENCES["wikipedia"]
GAELIC_REST = {}
SOURCE_LICENCES["gaelic_everyday"] = "Tatoeba CC BY 2.0 FR, Wiktionary CC BY-SA 4.0"
# Gaelic writes a dropped sound with an apostrophe at a word's edge: these are words, as the reader keeps them (a' dol, b' urrainn,
# 's e, m' athair, th' agam). Any other apostrophe at an edge is a quotation mark.
GAELIC_ELIDED_END = {"a", "b", "m", "d", "th", "bh", "dh", "de", "fo", "o"}
GAELIC_ELIDED_START = {"s", "n", "m", "ga", "gam", "gad", "gan", "gar", "gur", "na", "nam", "nad", "nan", "nar", "nur", "san", "sa", "sna"}
GAELIC_WORD = re.compile(r"(?<![^\W\d_])'?[^\W\d_]+(?:['-][^\W\d_]+)*'?")
GAELIC_SENTENCE = re.compile(r"(?<=[.!?…:;])\s+|\n+")
GAELIC_ACUTE = str.maketrans("áéíóú", "àèìòù")
GAELIC_MARKS = str.maketrans("àèìòùáéíóú", "aeiouaeiou")
GAELIC_VOWELS = "aeiouàèìòùáéíóú"
GAELIC_FORM_GLOSS = re.compile(
    r"^\s*(?:(?:first|second|third)-person|singular|plural|masculine|feminine|emphatic|independent|dependent|relative|present|"
    r"past|future|conditional|imperative|habitual|interrogative|negative|vocative|genitive|dative|nominative|lenited|slender|"
    r"broad|(?:[htn]|dh)-prothesi[sz]ed|(?:comparative|superlative)(?: degree)?|alternative|obsolete|dated|nonstandard|"
    r"superseded|archaic|misspelling|spelling|form|forms|degree|and|or|[\s,/;])+of ([^\W\d_][\w'-]*)", re.I)


def gaelic_words(text):
    """The words of a Gaelic text with each one's place in its sentence, the edge apostrophes kept only on elided words."""
    out = []
    for word in GAELIC_WORD.findall(text):
        key = word.lower()
        if key.startswith("'") and key[1:] not in GAELIC_ELIDED_START:
            word = word[1:]
        if word.endswith("'") and word[:-1].lower() not in GAELIC_ELIDED_END:
            word = word[:-1]
        if word and word != "'":
            out.append(word)
    return out


def gaelic_counts(sentences, counts, capital, plain, rest=None):
    """Adds each sentence's words to [counts]: a capitalised word inside a sentence is a piece of a name and counts for none."""
    for sentence in sentences:
        for i, word in enumerate(gaelic_words(sentence)):
            key = word.lower()
            if word.lstrip("'")[:1] != key.lstrip("'")[:1]:
                if i:
                    capital.add(key)
                    if rest is not None:
                        rest[key] += 1
                    continue
            else:
                plain.add(key)
            counts[key] += 1


def gaelic_wikipedia_counts(language, limit):
    """The Gaelic Wikipedia's articles, as the block above says."""
    import bz2
    path = download("https://dumps.wikimedia.org/gdwiki/latest/gdwiki-latest-pages-articles.xml.bz2", "wikipedia-gd.xml.bz2")
    if path is None:
        return None
    seen, counts, capital, plain, rest = set(), defaultdict(int), set(), set(), defaultdict(int)
    page, in_text, namespace = [], False, None
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<ns>" in line:
                namespace = line.strip()
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if not in_text:
                continue
            end = line.find("</text>")
            page.append(line if end < 0 else line[:end])
            if end < 0:
                continue
            in_text = False
            text, page = "".join(page), []
            if namespace != "<ns>0</ns>" or text.lstrip().lower().startswith("#redirect"):
                continue
            text = html.unescape(strip_templates(WIKI_HEADING.sub(" ", text)))
            for noise in WIKI_NOISE:
                text = noise.sub(" ", text)
            text = WIKI_LINK.sub(r"\1", text)
            text = re.sub(r"'{2,}", " ", text.replace("’", "'").replace("ʼ", "'"))
            listed = re.findall(r"(?m)^[*#:;|!].*$", text)
            gaelic_counts(listed, rest, capital, plain)
            text = re.sub(r"(?m)^[*#:;|!].*$", " ", text)
            sentences = []
            for sentence in GAELIC_SENTENCE.split(text):
                shape = re.sub(r"\d+", "0", " ".join("X" if w[:1] != w[:1].lower() else w for w in sentence.split()))
                if shape not in seen:
                    seen.add(shape)
                    sentences.append(sentence)
            gaelic_counts(sentences, counts, capital, plain, rest)
    db = sqlite3.connect(os.path.join(DICTIONARIES, "gd-en.sqlite"))
    entries = {w for (w, kind) in db.execute("SELECT word, pos FROM entries") if kind in WORD_POS and w == w.lower()}
    GAELIC_REST.update({w: c for w, c in rest.items() if w in plain or w in entries})
    top = sorted(((w, c) for w, c in counts.items() if w in plain), key=lambda kv: -kv[1])[:limit]
    return dict(top), "gd.wikipedia.org articles"


def gaelic_rest_counts(language, limit):
    """What gaelic_wikipedia_counts, which must run first, left out as lists and names: no sentences, but the words are real."""
    return dict(GAELIC_REST), "its lists and names"


def gaelic_examples():
    """The dictionary pack's example sentences in plain Gaelic."""
    db = sqlite3.connect(os.path.join(DICTIONARIES, "gd-en.sqlite"))
    out = {}
    for (senses,) in db.execute("SELECT senses FROM entries"):
        for sense in json.loads(senses):
            for example in sense.get("examples", []):
                text = example.get("text", "").strip().strip('"“”')
                if text and not re.search(r"[\d→+=()“”]|\b(?:the|of|and|in|is a|Library)\b", text):
                    out.setdefault(text.replace("’", "'"), None)
    return out


def gaelic_everyday_counts(language, limit):
    """Everyday sentences, each once; a word they have only once is no evidence (EVERYDAY_DISCOUNT), nor one only capitalised."""
    import bz2
    os.makedirs(os.path.join(CACHE, "tatoeba-gla"), exist_ok=True)
    path = download("https://downloads.tatoeba.org/exports/per_language/gla/gla_sentences.tsv.bz2",
                    os.path.join("tatoeba-gla", "gla_sentences.tsv.bz2"))
    sentences = gaelic_examples()
    if path:
        with bz2.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                text = line.rstrip("\n").split("\t")[-1].strip()
                if text:
                    sentences.setdefault(text.replace("’", "'"), None)
    counts, capital, plain = defaultdict(int), set(), set()
    gaelic_counts(sentences, counts, capital, plain)
    kept = {w: n - EVERYDAY_DISCOUNT for w, n in counts.items() if n > EVERYDAY_DISCOUNT and w in plain}
    return dict(sorted(kept.items(), key=lambda kv: -kv[1])[:limit]), ("Tatoeba gla and the dictionary pack's examples" if path else "the dictionary pack's examples")


SOURCES["gaelic_wikipedia"] = gaelic_wikipedia_counts
SOURCES["gaelic_everyday"] = gaelic_everyday_counts
SOURCES["gaelic_rest"] = gaelic_rest_counts


# Hawaiian. Its only text is its Wikipedia, and its dictionary pack (Wiktionary's 2,900 words) lacks many of its commonest
# words (i, nei, laila, wahi, inā, moʻolelo, hoʻokahi), which the general rules leave out. So of the Wikipedia only articles
# count, each sentence once, and a word the pack lacks is a word of its own where it is spelled as Hawaiian words are (each
# consonant and ʻokina before a vowel), seen HAWAIIAN_MIN_COUNT times and mostly in lower case (not a name: Honolulu, Maui).
# A spelling without the ʻokina and kahakō (lakou, kela, makuakane) is the marked word's where that is the commoner, and the everyday words an
# encyclopedia hardly has (wau, ʻolua, nehinei, the months) are given a rank (HAWAIIAN_EVERYDAY).
# Many articles carry paragraphs of generated word salad (hakakā maikaʻi, paʻlaʻalshai, wāʻkalama, mea paʻakikī kona); an
# article with any is left out (hawaiian_salad).
# The words of the pack that only the rest of the Wikipedia has (lists, the salad's articles) fill the end of the list.
SOURCE_ORDER["haw"] = ["hawaiian_wikipedia", "hawaiian_rest"]
BLEND.add("haw")
SOURCE_WEIGHTS["haw"] = {"hawaiian_wikipedia": 0.999, "hawaiian_rest": 0.001}
SOURCE_LICENCES["hawaiian_wikipedia"] = SOURCE_LICENCES["wikipedia"]
SOURCE_LICENCES["hawaiian_rest"] = SOURCE_LICENCES["wikipedia"]
HAWAIIAN_VOWELS = "aeiouāēīōū"
HAWAIIAN_SHAPE = re.compile("(?:[hklmnpwʻ]?[aeiouāēīōū])+")
HAWAIIAN_BARE = str.maketrans("āēīōū", "aeiou", "ʻ")
# The ʻokina typed as an apostrophe or quotation mark, before a vowel.
HAWAIIAN_OKINA = re.compile("['‘’`ʼ](?=[aeiouāēīōūAEIOUĀĒĪŌŪ])")
HAWAIIAN_SENTENCE = re.compile(r"(?<=[.!?…:;])\s+|\n+")
# The salad's own words, and its pairs of real ones.
HAWAIIAN_SALAD_WORDS = {"maʻikaʻika", "wāʻana", "hoikehonui", "amākiuia", "nekele", "wokele", "wokel", "hauʻalka"}
HAWAIIAN_SALAD_PAIRS = {("paʻakikī", "kona"), ("hakakā", "maikaʻi"), ("hakakā", "inā"), ("ma", "pukalani"), ("helu", "piha")}
HAWAIIAN_FOREIGN = re.compile("[bcdfgjqrstvxyz]")
HAWAIIAN_MIN_COUNT = 3
# The particles older text joins to a word with an ʻokina (ua ʻike as uaʻike, hana ʻia as hanaʻia): pieces of two words. Before
# a word, with the length that word needs at least (kaʻana "to share" is a word, not ka ʻana).
HAWAIIAN_JOINED_BEFORE = {"ua": 4, "nā": 4, "ka": 5, "ke": 5}
HAWAIIAN_JOINED_AFTER = ("ia", "ana", "o")
# How often each word is in the articles, and written capitalised inside a sentence, and in lower case.
HAWAIIAN_COUNTS, HAWAIIAN_CAPITAL, HAWAIIAN_LOWER = defaultdict(int), defaultdict(int), defaultdict(int)
# The everyday words, with the rank each is given at least.
HAWAIIAN_EVERYDAY = {
    "wau": 100, "ʻolua": 300, "ʻehia": 300, "nehinei": 300, "ʻānō": 300, "makuakāne": 200, "hoaaloha": 300,
    "lāpule": 700, "pōʻakahi": 700, "pōʻalua": 700, "pōʻakolu": 700, "pōʻahā": 700, "pōʻalima": 700, "pōʻaono": 700,
    "ianuali": 800, "pepeluali": 800, "malaki": 800, "ʻapelila": 800, "mei": 800, "iune": 800, "iulai": 800, "ʻaukake": 800,
    "kepakemapa": 800, "ʻokakopa": 800, "nowemapa": 800, "kekemapa": 800,
}


def hawaiian_salad(words):
    """Whether a paragraph's words (as written) are generated salad: its own words, an ʻokina before a consonant, two words
    with a kahakō and a letter Hawaiian has not (sīawanainā, zahāumāba), or a pair the salad repeats."""
    lowered = [w.lower() for w in words]
    if any(w in HAWAIIAN_SALAD_WORDS or re.search("[^\\W\\d_]ʻ[^aeiouāēīōū]", w) for w in lowered):
        return True
    if len({w for w in lowered if re.search("[āēīōū]", w) and HAWAIIAN_FOREIGN.search(w)}) >= 2:
        return True
    return any(pair in HAWAIIAN_SALAD_PAIRS for pair in zip(words, words[1:]))


def hawaiian_wikipedia_counts(language, limit):
    """The Hawaiian Wikipedia's articles without the salad, each sentence once, as the block above says."""
    import bz2
    path = download("https://dumps.wikimedia.org/hawwiki/latest/hawwiki-latest-pages-articles.xml.bz2", "wikipedia-haw.xml.bz2")
    if path is None:
        return None
    seen, counts = set(), defaultdict(int)
    page, in_text, namespace = [], False, None
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<ns>" in line:
                namespace = line.strip()
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if not in_text:
                continue
            end = line.find("</text>")
            page.append(line if end < 0 else line[:end])
            if end < 0:
                continue
            in_text = False
            text, page = "".join(page), []
            if namespace != "<ns>0</ns>" or text.lstrip().lower().startswith("#redirect"):
                continue
            text = html.unescape(strip_templates(WIKI_HEADING.sub("\n\n", text)))
            for noise in WIKI_NOISE:
                text = noise.sub(" ", text)
            text = WIKI_LINK.sub(r"\1", text)
            text = HAWAIIAN_OKINA.sub("ʻ", re.sub(r"'{2,}", " ", text))
            text = re.sub(r"(?m)^[*#:;|!].*$", " ", text)
            if any(hawaiian_salad(WIKI_WORD.findall(p)) for p in re.split(r"\n\s*\n", text)):
                continue
            for sentence in HAWAIIAN_SENTENCE.split(text):
                shape = re.sub(r"\d+", "0", " ".join("X" if w.lstrip("ʻ")[:1] != w.lstrip("ʻ")[:1].lower() else w for w in sentence.split()))
                if shape in seen:
                    continue
                seen.add(shape)
                for i, word in enumerate(WIKI_WORD.findall(sentence)):
                    key = word.lower()
                    counts[key] += 1
                    if word != key:
                        if i:
                            HAWAIIAN_CAPITAL[key] += 1
                    else:
                        HAWAIIAN_LOWER[key] += 1
    HAWAIIAN_COUNTS.update(counts)
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), "haw.wikipedia.org articles"


def hawaiian_rest_counts(language, limit):
    """All of the Hawaiian Wikipedia, counted as wikipedia_counts counts it."""
    counts, _ = wikipedia_counts(language, limit)
    return counts, "the rest of haw.wikipedia.org"


SOURCES["hawaiian_wikipedia"] = hawaiian_wikipedia_counts
SOURCES["hawaiian_rest"] = hawaiian_rest_counts


def hawaiian_words(freq, pos, lemmas, common, overrides, excluded):
    """
    The overrides and exclusions build_list uses for Hawaiian, with the words the pack lacks added and the unmarked spellings
    sent to their words, as the block above says; gives the everyday words their counts in [freq].
    """
    overrides, excluded = dict(overrides), set(excluded)
    known = lambda w: bool(pos.get(w, set()) & WORD_POS) and w in common and w not in excluded  # noqa: E731
    marks = lambda w: sum(1 for c in w if c in "āēīōūʻ")  # noqa: E731
    added = set()
    for form in list(freq):
        if form in overrides or form in excluded or form in pos or form in lemmas or not HAWAIIAN_SHAPE.fullmatch(form):
            continue
        if HAWAIIAN_COUNTS.get(form, 0) >= HAWAIIAN_MIN_COUNT and HAWAIIAN_LOWER.get(form, 0) > HAWAIIAN_CAPITAL.get(form, 0):
            added.add(form)

    def joined(word):
        for i in [i for i, c in enumerate(word) if c == "ʻ" and i]:
            head, tail = word[:i], word[i:]
            if HAWAIIAN_JOINED_BEFORE.get(head, 99) <= len(tail) and (known(tail) or tail in added):
                return True
            if tail[1:] in HAWAIIAN_JOINED_AFTER and len(head) >= 3 and (known(head) or head in added):
                return True
        return False

    added = {w for w in added if not joined(w)}
    for word in HAWAIIAN_EVERYDAY:
        if not known(word):
            added.add(word)
    spelled = defaultdict(list)
    for word in [w for w in common if known(w)] + sorted(added):
        spelled[word.translate(HAWAIIAN_BARE)].append(word)
    for form in sorted(added):
        richer = [w for w in spelled[form.translate(HAWAIIAN_BARE)] if marks(w) > marks(form) and freq.get(w, 0) >= freq.get(form, 0)]
        overrides[form] = [max(richer, key=lambda w: (freq.get(w, 0), w))] if richer and form not in HAWAIIAN_EVERYDAY else [form]
    shares = sorted(freq.values(), reverse=True)
    for word, rank in HAWAIIAN_EVERYDAY.items():
        freq[word] = max(freq.get(word, 0), shares[min(rank, len(shares)) - 1])
    return overrides, excluded


def gaelic_unmutated(form):
    """The spellings a form may be of a word with an initial mutation: mhòr of mòr, t-uisge of uisge, dh'fhàg of fàg, m'athair of athair."""
    out = set()
    rest = form
    for prefix in ("dh'", "b'", "m'", "d'", "t-", "h-", "n-"):
        if form.startswith(prefix) and len(form) > len(prefix):
            rest = form[len(prefix):]
            out.add(rest)
            break
    for word in {form, rest}:
        if len(word) > 2 and word[1] == "h" and word[0] in "bcdfgmpst":
            out.add(word[0] + word[2:])
    return out - {form}


def gaelic_relink(freq, pos, lemmas, common, overrides, excluded, guessed, lemmatizer, is_word, count):
    """
    Mends the Gaelic pack's links before they are followed. An entry glossed only as another word's form is that word's form
    (agam of aig, bhiodh of bi). A word with a sense of its own is no other's form unless it is that word mutated, or glossed so,
    or simplemma says so: gràdh is no form of ràdh, dùin none of dùn, ruinn none of rinn. A spelling with an acute accent is the
    word with the grave, and one without its accent the word with it (mór, ard, steidhich), unless it has a sense of its own (bata
    "stick", bàta "boat"). A form that is no word goes to simplemma's word, or the word it is a mutation of.
    """
    db = sqlite3.connect(os.path.join(DICTIONARIES, "gd-en.sqlite"))
    forms_of, own = defaultdict(set), set()
    for word_lc, p, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if p not in WORD_POS:
            continue
        for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
            form_of = GAELIC_FORM_GLOSS.match(gloss)
            if form_of and form_of.group(1).lower() != word_lc:
                forms_of[word_lc].add(form_of.group(1).lower())
            else:
                own.add(word_lc)
    for word, targets in forms_of.items():
        if word not in own:
            common.pop(word, None)
            lemmas[word] = sorted(targets)
    pos["i"].add("pron")
    common["i"] = "i"
    # A form is no form of a spelling sent elsewhere by hand (garadh of gar, which is ag's), unless it is that spelling mutated.
    for form, of in list(lemmas.items()):
        if form not in overrides:
            lemmas[form] = [l for l in of if overrides.get(l, [l]) == [l] or l in gaelic_unmutated(form)]
    for form, of in list(lemmas.items()):
        if any("/" in l or " " in l for l in of):
            lemmas[form] = [l for l in of if "/" not in l and " " not in l]
    bare = defaultdict(list)
    for word in common:
        if word.translate(GAELIC_MARKS) != word:
            bare[word.translate(GAELIC_MARKS)].append(word)
    for form in list(freq):
        if form in overrides or form in excluded or form in forms_of and form not in own:
            continue
        spelled = form.translate(GAELIC_ACUTE)
        if spelled != form and (spelled in pos or spelled in lemmas):
            common.pop(form, None)
            lemmas[form] = [spelled]
            continue
        links = [l for l in dict.fromkeys(lemmas.get(form, [])) if l != form]
        bases = gaelic_unmutated(form)
        lemma = lemmatizer.lemmatize(form).lower() if lemmatizer and lemmatizer.is_known(form) else form
        if is_word(form):
            lemmas[form] = [l for l in links if l in bases or l in forms_of.get(form, ()) or l == lemma]
            continue
        accented = [w for b in bases | {form} for w in bare.get(b, ()) if is_word(w) and count(w) >= count(form)]
        if form.translate(GAELIC_MARKS) == form and accented:
            lemmas[form] = [max(accented, key=count)]
        elif lemma != form and is_word(lemma):
            lemmas[form] = [lemma]
        elif not links:
            words = [b for b in bases if is_word(b)]
            if words:
                lemmas[form] = [max(words, key=count)]


# Manx. Its only text is its Wikipedia, Leipzig's 10,000 sentences of it and the dump, counted with these mends:
# - Of the dump, only articles count: its modules (Lua), project, template and category pages are English and code, a third of
#   its words, which put end (as fend), date, link, list, use and key in the first 400.
# - A word is cut as the reader cuts it (ManxParser): t', v', s', b', d', dt' and m' written onto the word after them (t'eh,
#   v'ayn, s'mie, dt'ennym) and 'n ("the") and 's ("and") onto the word before (ta'n, jeh'n, chammah's) are words of their own,
#   which the pack has not whole: ta'n alone is written 4,400 times. An apostrophe at a word's edge is a quotation mark or the
#   a- of ayns ('sy, 'syn "in the", 37,000 times), h-, n- and t- before a vowel (ny h-ellanyn) are the mutations of the word
#   after them, and a hyphen parts two words (ry-akin, ard-valley), as the reader has it.
# - The pack has 2,501 words and simplemma has no more: a word neither has is a word of its own where texts write it in lower
#   case often enough, Leipzig's sentences too, and English not as much (y, sy, syn, lurg, mastey, seose, sheese, neesht).
#   So are the names of the days, months and languages, which Manx writes with a capital (Jelune, Boaldyn, Gaelg, Baarle).
# - A spelling goes to a word it is a mutation of only where that word is the pack's or texts write it: simplemma's tables
#   make radicals no text has of the words they mutate (bollagh "road" of pollagh, meer "piece" of beer, lieh "half" of slieh).
#   And a word of the pack with a sense of its own is no mutation of another (giare "short" of kiare "four", jeer of çheer).
SOURCE_ORDER["gv"] = ["manx_leipzig", "manx_wikipedia"]
SOURCE_LICENCES["manx_leipzig"] = SOURCE_LICENCES["leipzig"]
SOURCE_LICENCES["manx_wikipedia"] = SOURCE_LICENCES["wikipedia"]
MANX_PREFIXES = ("dt'", "t'", "v'", "s'", "b'", "d'", "m'")
MANX_SUFFIXES = ("'n", "'s")
# The reader's word characters (Manx.yaml) and the apostrophes its character substitutions make straight.
MANX_WORD = re.compile("[a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ']+")
MANX_APOSTROPHES = str.maketrans("´`’‘", "''''")
MANX_VOWELS = "aeiouyàáâèéêìíîòóôùúû"
MANX_MUTATION_HYPHEN = re.compile(f"(?<![a-zA-ZÀ-ÖØ-öø-ÿĀ-ſ'])[hntHNT]-(?=[{MANX_VOWELS}{MANX_VOWELS.upper()}])")
# Per lowercased word: how often each source writes it, and how often in lower case.
MANX_CASE = {}
# The words of their own the counts found (manx_relink).
MANX_OWN = set()
# How often texts must write a word in lower case, against all its spellings, for it to be a word of its own; a letter alone
# (y "the") must be far commoner, in Leipzig's sentences too.
MANX_OWN_COUNT = 20
MANX_LOWER_SHARE = 0.5
MANX_LETTER_COUNT = 1000
# How often texts must write a radical, or how common it must be against its mutated spelling, to take it when the pack has no
# such word (keddin, 14 times, takes cheddin, 594; pollagh, never written, takes no bollagh).
MANX_RADICAL_COUNT = 10
MANX_RADICAL_SHARE = 0.02
# The days, months and languages, which Manx capitalises.
MANX_NAMED_WORDS = {
    "jelune", "jemayrt", "jecrean", "jerdein", "jeheiney", "jesarn", "jedoonee",
    "mart", "averil", "boaldyn", "luanistyn", "houney", "nollick",
    "gaelg", "baarle", "frangish", "germaanish", "spaainish", "yernish", "bretnish", "rooshish", "sheenish", "greagish",
    "italish", "shapaanish", "ladjyn", "arabish", "portiugeeish", "ollanish", "cornish",
}
# The initial mutations, as (written, radical): lenition, then nasalisation (eclipsis).
MANX_MUTATIONS = (("ch", "c"), ("ch", "k"), ("gh", "d"), ("gh", "g"), ("ph", "p"), ("wh", "qu"), ("v", "b"), ("v", "m"),
                  ("v", "f"), ("y", "j"), ("h", "s"), ("h", "sh"), ("h", "t"), ("h", "th"), ("h", "çh"), ("l", "sl"), ("n", "sn"),
                  ("m", "b"), ("g", "c"), ("g", "k"), ("j", "çh"), ("n", "d"), ("ng", "g"), ("b", "p"), ("d", "t"), ("dh", "th"),
                  ("t", "s"))


def manx_pieces(word):
    """The words a run of letters and apostrophes is, as ManxParser cuts it, without the apostrophes at its edges."""
    word = word.translate(MANX_APOSTROPHES).strip("'")
    if not word:
        return []
    low = word.lower()
    for prefix in MANX_PREFIXES:
        if low.startswith(prefix) and len(word) > len(prefix):
            return [word[:len(prefix)]] + manx_pieces(word[len(prefix):])
    for suffix in MANX_SUFFIXES:
        if low.endswith(suffix) and len(word) > len(suffix):
            return manx_pieces(word[:-len(suffix)]) + [word[-len(suffix):]]
    return [word]


def manx_words(text):
    """The words of a Manx text as ManxParser reads them: runs of its word characters (so a hyphen parts two words), cut as
    manx_pieces, a mutation's h-, n- or t- before a vowel left out."""
    out = []
    for token in MANX_WORD.findall(MANX_MUTATION_HYPHEN.sub(" ", text.translate(MANX_APOSTROPHES))):
        out.extend(manx_pieces(token))
    return out


def manx_count(counts, source, word, n=1):
    key = word.lower()
    counts[key] += n
    seen = MANX_CASE.setdefault(key, {})
    lower, total = seen.get(source, (0, 0))
    seen[source] = (lower + (n if word == key else 0), total + n)


def manx_leipzig_counts(language, limit):
    """Leipzig's Manx sentences, their words cut as manx_words."""
    corpus = FALLBACKS["gv"]["leipzig"][0]
    path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
    if path is None:
        return None
    counts = defaultdict(int)
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-words.txt"))
        for line in io.TextIOWrapper(tar.extractfile(member), encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[2].isdigit():
                for word in manx_words(parts[1]):
                    manx_count(counts, "leipzig", word, int(parts[2]))
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), f"Leipzig Corpora Collection {corpus}"


def manx_wikipedia_counts(language, limit):
    """The Manx Wikipedia's articles, as wikipedia_counts reads them, their words cut as manx_words."""
    import bz2
    path = download("https://dumps.wikimedia.org/gvwiki/latest/gvwiki-latest-pages-articles.xml.bz2", "wikipedia-gv.xml.bz2")
    if path is None:
        return None
    counts = defaultdict(int)
    page, in_text, namespace, pages = [], False, None, 0
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<ns>" in line:
                namespace = line.strip()
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if not in_text:
                continue
            end = line.find("</text>")
            page.append(line if end < 0 else line[:end])
            if end < 0:
                continue
            in_text = False
            text, page = "".join(page), []
            if namespace != "<ns>0</ns>" or text.lstrip().lower().startswith("#redirect"):
                continue
            text = html.unescape(strip_templates(text))
            for noise in WIKI_NOISE:
                text = noise.sub(" ", text)
            text = WIKI_LINK.sub(r"\1", text)
            for word in manx_words(text):
                manx_count(counts, "wikipedia", word)
            pages += 1
            frequency_manx.note_page(text, pages, manx_words)
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return dict(top), "gv.wikipedia.org articles"


SOURCES["manx_leipzig"] = manx_leipzig_counts
SOURCES["manx_wikipedia"] = manx_wikipedia_counts


def manx_unmutated(form):
    """The radicals a Manx spelling may be a mutation of: vlein of blein, chooid of cooid, hie of thie, nellan of ellan, ellan of fellan."""
    out = {radical + form[len(written):] for written, radical in MANX_MUTATIONS if form.startswith(written) and len(form) > len(written) + 1
           and not (written == "t" and form[1] == "h")}
    if len(form) > 2 and form[0] in "hn" and form[1] in MANX_VOWELS:
        out.add(form[1:])
    if len(form) > 1 and form[0] in MANX_VOWELS:
        out.add("f" + form)
    return out - {form}


def manx_relink(freq, pos, lemmas, common, overrides, excluded, guessed, lemmatizer, count):
    """
    Mends the Manx pack's and simplemma's links before they are followed, as the block above says: a word of the pack with a sense
    of its own is no other's mutation; a mutation goes to a radical the pack has or texts write; a word neither the pack nor
    simplemma has goes to the radical it is a mutation of, or is a word of its own (MANX_OWN) if texts write it so.
    """
    def pack_word(w):
        return bool(pos.get(w, set()) & WORD_POS) and w in common

    def written(w):
        return sum(t for _, t in MANX_CASE.get(w, {}).values())

    def attested(radical, form):
        return pack_word(radical) or written(radical) >= MANX_RADICAL_COUNT or count(radical) >= MANX_RADICAL_SHARE * count(form)

    def english(form):
        return english_share(form) >= freq.get(form, 0)

    def known(w):
        return pack_word(w) or w in MANX_OWN or bool(lemmatizer and lemmatizer.is_known(w) and attested(lower("gv", lemmatizer.lemmatize(w)), w))

    def own(form):
        if form in excluded or "'" in form or not is_wordlike(form):
            return False
        seen = MANX_CASE.get(form, {})
        lower_leipzig, _ = seen.get("leipzig", (0, 0))
        lowered = sum(n for n, _ in seen.values())
        total = sum(t for _, t in seen.values())
        if form in MANX_NAMED_WORDS:
            return total > 0
        if len(form) == 1:
            lowered = lower_leipzig
        least = MANX_LETTER_COUNT if len(form) == 1 else MANX_OWN_COUNT
        return lowered >= least and lowered >= MANX_LOWER_SHARE * total and lower_leipzig > 0 and not english(form)

    for form in MANX_NAMED_WORDS:
        if form in freq and form not in overrides and own(form):
            MANX_OWN.add(form)
            guessed[form] = form.capitalize()
    unknown = []
    for form in sorted(freq):
        if form in overrides or form in excluded or form in MANX_OWN:
            continue
        bases = manx_unmutated(form)
        links = [l for l in dict.fromkeys(lemmas.get(form, [])) if l != form]
        if pack_word(form):
            kept = [l for l in links if l not in bases]
            if kept != links:
                lemmas[form] = kept
            continue
        if links:
            kept = [l for l in links if l not in bases or attested(l, form)]
            if kept != links:
                lemmas[form] = kept
                if not kept:
                    unknown.append(form)
            continue
        if lemmatizer and len(form) > 1 and lemmatizer.is_known(form):
            lemma = lower("gv", lemmatizer.lemmatize(form))
            if lemma == form or lemma not in bases or attested(lemma, form):
                continue
        unknown.append(form)
    later = []
    for form in unknown:
        if english(form):
            lemmas[form] = []
            continue
        radicals = [r for r in manx_unmutated(form) if known(r) and attested(r, form)]
        if radicals:
            lemmas[form] = [max(radicals, key=lambda r: (count(r), r))]
        elif own(form):
            MANX_OWN.add(form)
            guessed.setdefault(form, form)
        else:
            later.append(form)
    for form in later:
        radicals = [r for r in manx_unmutated(form) if r in MANX_OWN and attested(r, form)]
        lemmas[form] = [max(radicals, key=lambda r: (count(r), r))] if radicals else []


# Georgian. A verb's preverb makes another verb of it (იცავს "defends", მოიცავს "includes"; ადგენს "sets", წარმოადგენს
# "represents"), and a preverbless form (იღებდა) is in the table of every verb made from it (იღებს, მიიღებს). So a verb's form
# goes to the verb with its preverb: the pack's tables name them all, and simplemma strips the preverb.
GEORGIAN_PREVERB = re.compile("^(?:გადმო|გადა|გამო|ამო|აღმო|შემო|ჩამო|წამო|წარმო|მიმო|გან|აღ|მი|მო|შე|ჩა|წა|გა|და|ა(?=[იაე]|ვი|ვა))(?=.{2})")
# A sense that only names another word, which the entry is a form of (ავტობუსში, უკეთესი, ავსება "verbal noun of აავსებს").
GEORGIAN_FORM_GLOSS = re.compile(
    r"^(?:(?:plural )?postpositional (?:suffixed|form)|(?:\w+/)?(?:dative|genitive|ergative|instrumental|adverbial|vocative|plural)\b|"
    r"(?:first|second|third)-person\b|verbal noun\b|comparative\b|superlative\b|colloquial hypocoristic\b)[^:(]*? of ([\u10d0-\u10ff]+)")
# Common words the pack has only as names, which would be left out: the months (მაისი alone has a noun's entry), the sun.
GEORGIAN_NAMED_WORDS = {"იანვარი", "თებერვალი", "მარტი", "აპრილი", "ივნისი", "ივლისი", "აგვისტო", "სექტემბერი", "ოქტომბერი", "ნოემბერი",
                        "დეკემბერი", "მზე"}
# Georgian words with a sense of their own, which no table's link makes another word's form (ცხოვრება "life", not ცხოვრობს's;
# ერი "nation", not ერთი's; დინება "current", not დის's), and the words the pack has only as forms (word: the words they are of).
GEORGIAN_OWN = set()
GEORGIAN_FORMS_OF = {}
# The endings written after a hyphen onto a number, a Latin word or an abbreviation (მე-19, 1990-იანი, აშშ-ის, კმ²-ზე, 2-ჯერ).
GEORGIAN_HYPHEN_ENDINGS = {"ე", "ი", "ს", "მ", "მა", "ის", "ისა", "ით", "ად", "ზე", "ში", "თან", "სა", "სთან", "იდან", "დან", "მდე", "ამდე",
                           "ია", "ა", "ლი", "იან", "იანი", "იანები", "იანებში", "იანების", "იანებიდან", "იანებამდე", "იანელი"}


# Azerbaijani. The pack has entries for some verb forms and copular forms whose only sense names their word (verir "third-person
# singular present simple of vermək", yoxdur "third-person present copular of yox"): they are forms of it, no words of their own.
AZERBAIJANI_FORM_GLOSS = re.compile(
    r"^(?:negative )?(?:(?:first|second|third)-person )?(?:(?:singular|plural) )?"
    r"(?:present simple|past simple|second present perfect|present copular|converb|"
    r"(?:nominative|accusative|dative|locative|ablative|genitive|instrumental) (?:singular|plural) (?:first|second|third)-person "
    r"(?:single|multiple)-possession) of ([^\W\d_]+)$")
AZERBAIJANI_PRONOUNS = {"mən", "sən", "o", "biz", "siz", "onlar"}
AZERBAIJANI_OWN = set()
AZERBAIJANI_FORMS_OF = {}


def georgian_preverb(word):
    found = GEORGIAN_PREVERB.match(word)
    return found.group() if found else ""


def georgian_links(pos, common, lemmas):
    """A Georgian word with a sense of its own is no other word's form, and a form goes to the words with its preverb, if any."""
    for word, of in GEORGIAN_FORMS_OF.items():
        common.pop(word, None)
        lemmas[word] = list(dict.fromkeys(lemmas.get(word, []) + sorted(of)))
    for form in list(lemmas):
        if form in GEORGIAN_OWN:
            lemmas[form] = []
            continue
        same = [lemma for lemma in lemmas[form] if georgian_preverb(lemma) == georgian_preverb(form)]
        # Or to the verb its preverb makes of the one it is filed under (წერენ, filed under დაწერს, is წერს's).
        swapped = [georgian_preverb(form) + lemma[len(georgian_preverb(lemma)):] for lemma in lemmas[form] if "verb" in pos.get(lemma, ())]
        swapped = [verb for verb in swapped if "verb" in pos.get(verb, ())]
        if same or swapped:
            lemmas[form] = same or swapped


def load_dictionary(language):
    path = os.path.join(DICTIONARIES, f"{DICTIONARY_SOURCES.get(language, language)}-{DICTIONARY_TARGETS.get(language, 'en')}.sqlite")
    if not os.path.exists(path):
        sys.exit(f"{path} is missing; build it with: python3 tools/build_dictionary.py --source {language} --target en")
    db = sqlite3.connect(path)
    pos = defaultdict(set)
    # Words whose common-word entries are all capitalised ("China", the noun) are names too,
    # except the nouns of a language that capitalises them; those keep their capital ("Haus").
    common = {}
    # The Tagalog words with a sense that is no form of another word.
    tagalog_own = set()
    # And the Irish ones.
    irish_own = set()
    if language == "cy":
        # The preposition i ("to") and pronoun i ("I"), which the pack has only as a letter.
        pos["i"].update({"prep", "pron"})
        common["i"] = "i"
    armenian_forms_of = {}
    if language == "ko":
        verbs = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('verb', 'adj')")}
        KOREAN_GLOSSED.update(korean_glossed(db.execute("SELECT word_lc, pos, senses FROM entries"), verbs))
    for word, word_lc, p, senses in db.execute("SELECT word, word_lc, pos, senses FROM entries"):
        if language == "ko" and (korean_fused(word_lc, senses) or word_lc in KOREAN_GLOSSED):
            continue
        if language == "bg":
            word, word_lc = BULGARIAN_REFLEXIVE.sub("", word), BULGARIAN_REFLEXIVE.sub("", word_lc)
            if p == "verb" and any(g.startswith("to ") for s in json.loads(senses) for g in s.get("glosses", [])):
                BULGARIAN_VERBS.add(word_lc)
        if language == "mk":
            word, word_lc = MACEDONIAN_REFLEXIVE.sub("", word), MACEDONIAN_REFLEXIVE.sub("", word_lc)
            if p in ("noun", "verb", "adj"):
                MACEDONIAN_KINDS[word_lc].add(p)
        if language == "lt":
            word, word_lc = lithuanian_unaccented(word), lithuanian_unaccented(word_lc)
        if language == "br":
            word, word_lc = breton_apostrophe(word), breton_apostrophe(word_lc)
            if p in WORD_POS and word == word_lc:
                BRETON_GLOSSES[word_lc].update(g.strip(" .").lower() for s in json.loads(senses) for g in s.get("glosses", []))
        if language == "la" and p == "verb" and any("participle" not in s.get("tags", []) for s in json.loads(senses)):
            LATIN_VERBS.add(word_lc)
        if language == "tl" and p in WORD_POS:
            for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
                form_of = TAGALOG_FORM_GLOSS.match(gloss)
                if not form_of:
                    tagalog_own.add(word_lc)
                    continue
                target = lower(language, form_of.group(2))
                TAGALOG_FORMS_OF.setdefault(word_lc, set()).add(target)
                if form_of.group(1):
                    TAGALOG_ASPECTS.add(word_lc)
                else:
                    TAGALOG_LIGATURED[word_lc].add(target)
        if language == "ga" and p in WORD_POS:
            for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
                form_of = IRISH_FORM_GLOSS.match(gloss)
                if form_of and lower(language, form_of.group(1)) != word_lc:
                    IRISH_FORMS_OF.setdefault(word_lc, set()).add(lower(language, form_of.group(1)))
                else:
                    irish_own.add(word_lc)
                    if p == "verb":
                        IRISH_VERBS.add(word_lc)
        if language == "mt" and p in ("noun", "verb") and any(
                not MALTESE_FORM_GLOSS.match(g) for s in json.loads(senses) for g in s.get("glosses", [])):
            MALTESE_OWN.add(word_lc)
        if language == "cy" and p in WORD_POS:
            parsed = json.loads(senses)
            for gloss in (g for s in parsed for g in s.get("glosses", [])):
                form_of = WELSH_FORM_GLOSS.match(gloss)
                if form_of and lower(language, form_of.group(1)) != word_lc:
                    WELSH_FORMS_OF.setdefault(word_lc, set()).add(lower(language, form_of.group(1)))
                else:
                    WELSH_OWN.add(word_lc)
            if p == "noun" and word == word_lc and parsed and all("plural" in s.get("tags", []) for s in parsed):
                WELSH_PLURALS.add(word_lc)
        if language == "ka":
            # A postposition is a word as a preposition is (მიერ, გამო, შესახებ).
            p = "prep" if p == "postp" else "noun" if word_lc in GEORGIAN_NAMED_WORDS else p
            if p in WORD_POS:
                glosses = [g for s in json.loads(senses) for g in s.get("glosses", [])]
                named = [GEORGIAN_FORM_GLOSS.match(g) for g in glosses]
                if glosses and all(named):
                    GEORGIAN_FORMS_OF.setdefault(word_lc, set()).update(lower(language, f.group(1)) for f in named)
                else:
                    GEORGIAN_OWN.add(word_lc)
        # Azerbaijani's postpositions (ilə, kimi, üçün) are its prepositions, no forms of il and kim.
        if language == "az" and p == "postp":
            p = "prep"
        if language == "az" and p in WORD_POS:
            for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
                form_of = AZERBAIJANI_FORM_GLOSS.match(gloss)
                if form_of and lower(language, form_of.group(1)) != word_lc:
                    AZERBAIJANI_FORMS_OF.setdefault(word_lc, set()).add(lower(language, form_of.group(1)))
                else:
                    AZERBAIJANI_OWN.add(word_lc)
        # Hindi's postpositions (का, को, से, ने) are its prepositions, and Mongolian's (тухай, хооронд, төлөө).
        if language in ("hi", "mn", "kk", "ur", "pa", "ps", "uz") and p == "postp":
            p = "prep"
        # And Basque's (ondoren, aurka, gabe).
        if language == "eu" and p == "postp":
            p = "prep"
        if language == "hy" and p in WORD_POS | ARMENIAN_POS:
            for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])):
                form_of = ARMENIAN_FORM_GLOSS.match(gloss)
                if form_of and lower(language, form_of.group(1)) != word_lc:
                    armenian_forms_of.setdefault(word_lc, set()).add(lower(language, form_of.group(1)))
                else:
                    ARMENIAN_OWN.add(word_lc)
        if language == "lv" and p in WORD_POS:
            for gloss in (g for s in json.loads(senses) for g in s.get("glosses", [])) if p in LATVIAN_FORM_KINDS else [None]:
                form_of = gloss and p != "adv" and LATVIAN_FORM_GLOSS.search(gloss)
                made_of = gloss and not form_of and LATVIAN_MADE_GLOSS.search(gloss)
                if form_of and lower(language, form_of.group(1)) != word_lc:
                    LATVIAN_FORMS_OF.setdefault(word_lc, set()).add(lower(language, form_of.group(1)))
                elif made_of and lower(language, made_of.group(1)) != word_lc:
                    LATVIAN_MADE_OF.setdefault(word_lc, set()).add(lower(language, made_of.group(1)))
                else:
                    LATVIAN_OWN.add(word_lc)
        # Khmer's classifiers, which the pack files under no part of speech (នាក់, ក្បាល), and its set phrases, which the
        # reader reads as one word, the pack having them (មិនអីទេ, លាហើយ), are its words.
        if language == "km" and p in ("unknown", "phrase"):
            p = "noun" if p == "unknown" else "intj"
        # Burmese's postpositions (ကို, မှာ, နဲ့) and classifiers (ယောက်, ခု, ကောင်) are its words.
        if language == "my" and p in ("postp", "classifier"):
            p = "prep" if p == "postp" else "noun"
        if language == "mt" and p == "name" and word_lc in MALTESE_CAPITALISED_WORDS:
            p = "noun"
        pos[word_lc].add(p)
        if p not in WORD_POS and not (language == "ko" and p == "counter") and not (language == "hy" and p in ARMENIAN_POS):
            continue
        if word == word_lc:
            common[word_lc] = word_lc
        elif language in CAPITALISED_NOUNS and p == "noun" and lower(language, word) == word_lc:
            common.setdefault(word_lc, word)
        elif language == "mt" and p == "noun" and word_lc in MALTESE_CAPITALISED and lower(language, word) == word_lc:
            common.setdefault(word_lc, word)
        elif language == "mt" and p in ("noun", "adj") and word_lc in MALTESE_CAPITALISED_WORDS and (
                lower(language, word) == word_lc):
            common.setdefault(word_lc, word)
        # A Pashto word is matched folded (چي) and shown as spelled, in its Afghan spelling where the pack has several (چې, not
        # چي or چی).
        elif language == "ps":
            if word_lc not in common or frequency_pashto.spelling_rank(word) > frequency_pashto.spelling_rank(common[word_lc]):
                common[word_lc] = word
    # A noun the dictionary also lists as a rare lowercase word ("zeit") keeps its capital.
    common.update(DISPLAY.get(language, {}))
    if language == "br":
        for word in BRETON_CALENDAR:
            pos[word].add("noun")
            common[word] = word
    if language == "mt":
        for word, shown in MALTESE_NAMED_WORDS.items():
            pos[word].add("noun")
            common.setdefault(word, shown)
    if language == "my":
        # And the Burmese words the pack lacks that the texts use most (frequency_burmese.WORDS).
        for word, kind in frequency_burmese.WORDS.items():
            pos[word].add(kind)
            common[word] = word
    # The Khmer words the pack lacks that its texts write whole (build_khmer, khmer_whole_words).
    if language == "km":
        for word in KHMER_LISTED:
            pos[word].add("noun")
            common.setdefault(word, word)
    lemmas = defaultdict(list)
    # Spellings the 1996 German reform replaced ("daß" for "dass"), whose other links are noise ("daß" to "das").
    outdated = set()
    if language == "vi":
        VIETNAMESE_COMPOUNDS.update(syllable for (word,) in db.execute("SELECT word_lc FROM entries WHERE pos != 'name'")
                                    if " " in word for syllable in word.split())
    for form_lc, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        # The Vietnamese pack's links are to other words (vietnamese_syllables).
        if language == "vi":
            continue
        if "deprecated in the spelling reform" in lemma:
            outdated.add(form_lc)
        # The Slovene pack files the forms of thousands of names, which lowercased are common words' or stand for them:
        # roke and roki of Rok (not rok "deadline", but roka "hand"), vidi of Vid (videti "sees"), maja of Maj. They are
        # left out, and a form they alone were filed under is simplemma's to place (SLOVENE_NAMED).
        if language == "sl" and lemma != lower(language, lemma):
            SLOVENE_NAMED.add(form_lc)
            continue
        lemma = lower(language, lemma)
        if language == "bg":
            # Some of the pack's links name the word with its stress mark (къщата of къ́ща).
            lemma = BULGARIAN_REFLEXIVE.sub("", lemma.replace("\u0301", ""))
        # Some of its forms name their word with stress marks (imel of imẹ́ti, pil of píti), which no headword has.
        if language == "sl":
            lemma = slovene_unstressed(lemma)
        if language == "lt":
            form_lc, lemma = lithuanian_unaccented(form_lc), lithuanian_unaccented(lemma)
        if language == "br":
            form_lc, lemma = breton_apostrophe(form_lc), breton_apostrophe(lemma)
        if language == "mk":
            form_lc, lemma = MACEDONIAN_REFLEXIVE.sub("", form_lc), MACEDONIAN_REFLEXIVE.sub("", lemma)
        if is_wordlike(lemma):
            lemmas[form_lc].append(lemma)
    if language == "mt":
        for form_lc, of in maltese_generated_forms(db).items():
            lemmas[form_lc].extend(sorted(l for l in of if is_wordlike(l)))
        # And the other packs' words, the regular and suffixed forms and the loanwords the pack lacks (frequency_maltese).
        frequency_maltese.load(pos, lemmas, common, DICTIONARIES, WORD_POS, OVERRIDES.get("mt", {}), EXCLUDE.get("mt", set()))
    if language == "ur":
        frequency_urdu.mend(db, pos, lemmas, common)
    # Pashto's verb paradigms, its nouns' regular endings and its hand words, which the pack's tables mostly lack (frequency_pashto).
    if language == "ps":
        frequency_pashto.mend(pos, lemmas, common)
    # A Korean verb's form the pack files under other verbs too (가는 of 가다, 갈다 and 가늘다) goes as its forms table says.
    for form_lc, of in KOREAN_GLOSSED.items() if language == "ko" else ():
        if of and set(lemmas.get(form_lc, [of])) - {of} and pos.get(of, set()) & {"verb", "adj"}:
            KOREAN_GLOSSED[form_lc] = None
    if language == "ja":
        # The pack files a kanji word's kana reading as a form of it, so the reader finds the word written
        # in kana ("ところ" for 所). A reading that is a word of its own is counted for itself: else "ます",
        # the polite ending, would go to 増す "to increase".
        try:
            aliases = {(reading, lower(language, word)) for reading, word in db.execute("SELECT reading, word FROM readings")}
        except sqlite3.OperationalError:
            aliases = set()
        for form_lc, of in lemmas.items():
            if form_lc in pos:
                lemmas[form_lc] = [lemma for lemma in of if (form_lc, lemma) not in aliases]
        # The pack also files a kanji word under words it can be read as (秋 under 時, 彼 under あれ, 美しい
        # under 厳しい): a kanji form belongs to a word sharing a kanji with it, or to a reading its entries give.
        readings = defaultdict(set)
        for word, reading in db.execute("SELECT e.word_lc, r.reading FROM entries e JOIN entry_readings r ON r.entry_id = e.id"):
            readings[word].add(reading)
        kun = {c: k.split() for c, k in db.execute("SELECT character, kunyomi FROM kanji")}
        # A kana form belongs to a kanji word it is a reading of, or to a verb or adjective it may be a form of
        # (おり of 降りる, not of 俺).
        for form_lc, of in lemmas.items():
            kanji = {c for c in form_lc if is_cjk(c) and not is_kana(c)}
            if not kanji:
                lemmas[form_lc] = [l for l in of if is_kana(l) or form_lc in readings[l] or pos.get(l, set()) & {"verb", "adj"}]
                continue
            # A verb or adjective of one kanji is read as its kun reading with the same kana (居る as いる).
            tail = form_lc[1:] if len(kanji) == 1 and form_lc[0] in kanji and is_kana(form_lc[1:]) else None
            own = readings[form_lc] | ({r.replace(".", "") for r in kun.get(form_lc[0], []) if r.partition(".")[2] == tail} if tail else set())
            kept = [l for l in of if kanji & set(l) or (is_kana(l) and l in own)]
            # A spelling whose only links were to words read alike (超える, filed under 越える) is a word itself.
            if of and not kept:
                JA_ORPHANS.add(form_lc)
            lemmas[form_lc] = kept
        JA_READINGS.update(readings)
    if language in ("zh", "yue"):
        # A simplified spelling is a form of every traditional word written with it, variant and dialect
        # spellings among them (我们 of 我們 and of 姆們); its count goes to the main word: the most common
        # one, as wordfreq counts a traditional spelling under its simplified one, or else the one with the most senses.
        senses = dict(db.execute("SELECT word_lc, SUM(json_array_length(senses)) FROM entries GROUP BY word_lc"))
        try:
            from wordfreq import word_frequency
            weight = lambda lemma: (word_frequency(lemma, "zh"), senses.get(lemma, 0))  # noqa: E731
        except ImportError:
            weight = lambda lemma: (0, senses.get(lemma, 0))  # noqa: E731
        for form_lc, of in lemmas.items():
            # A character goes to its usual traditional spelling, as OpenCC writes it, or stays itself when it is
            # one (了, not 瞭; 只, not 隻): wordfreq counts every spelling of a character alike.
            if len(form_lc) == 1 and "character" in pos.get(form_lc, set()):
                usual = to_traditional(form_lc)
                lemmas[form_lc] = [] if usual == form_lc else [usual] if usual in of else of
                continue
            if len(set(of)) > 1:
                best = max(weight(lemma) for lemma in of)
                lemmas[form_lc] = [lemma for lemma in of if weight(lemma) == best]
    if language == "az":
        for word, of in AZERBAIJANI_FORMS_OF.items():
            if word not in AZERBAIJANI_OWN:
                common.pop(word, None)
                lemmas[word] = list(dict.fromkeys(lemmas.get(word, []) + sorted(of)))
        # A rare noun spelled as a personal pronoun's form (məni "sperm", sənə "year") is that form, and has no forms.
        homographs = {form for form, of in lemmas.items() if set(of) & AZERBAIJANI_PRONOUNS and pos.get(form) == {"noun"}}
        for word in homographs:
            common.pop(word, None)
            pos.pop(word, None)
        for form, of in lemmas.items():
            if set(of) & homographs:
                lemmas[form] = [lemma for lemma in of if lemma not in homographs]
    if language == "ka":
        for word in GEORGIAN_OWN:
            GEORGIAN_FORMS_OF.pop(word, None)
        georgian_links(pos, common, lemmas)
    if language == "bg":
        # A Bulgarian verb's forms table names its aspect partner (спирам in спра's, давам in дам's): the partner is a
        # word of its own, which the reader shows apart, and so are its forms.
        for form_lc, of in lemmas.items():
            if form_lc in BULGARIAN_VERBS:
                lemmas[form_lc] = [lemma for lemma in of if lemma == form_lc or lemma not in BULGARIAN_VERBS]
    if language == "mk":
        # A Macedonian word's forms table names its aspect partner (враќа in врати's, доаѓа in дојде's) and the words
        # made from it (годишен of година, барање of бара, важност of важен): each is a word of its own, which the
        # dictionary has as such. A verb is no other verb's form, an adjective no noun's or verb's, a noun no verb's
        # or adjective's, unless it is that kind of word too (игра, the noun and the verb).
        def macedonian_form_of(form, lemma):
            kinds, of = MACEDONIAN_KINDS.get(form), MACEDONIAN_KINDS.get(lemma)
            if not kinds or not of or lemma == form:
                return True
            # A verb may be a noun's plural too (води of вода, мисли of мисла), which the counts settle.
            if "verb" in kinds:
                return "verb" not in of
            # A noun spelled as a verb's person form (имам "imam" and "I have") is that form as well.
            if "verb" in of and form.startswith(lemma[:-1]) and form[len(lemma) - 1:] in MACEDONIAN_PERSON_ENDINGS:
                return True
            return bool(of & kinds)

        for form_lc, of in lemmas.items():
            lemmas[form_lc] = [lemma for lemma in of if macedonian_form_of(form_lc, lemma)]
    if language == "eu":
        basque_relink(db, pos, lemmas, common)
    if language == "lt":
        lithuanian_more_packs(pos, lemmas, common)
        # A verbal noun is no form of its verb (gydymas, gydymo of gydyti; pirkimo of pirkti; planavimo of planuoti), as the
        # pack's tables make it, but a noun of its own.
        nouns = {w for w, kinds in pos.items() if "noun" in kinds}
        for form_lc, of in lemmas.items():
            for i, lemma in enumerate(of):
                if lemma.endswith(("ti", "tis")) and lemma != form_lc:
                    for noun in lithuanian_verbal_nouns(lemma.removesuffix("s") if lemma.endswith("tis") else lemma):
                        # Not a first person plural spelled as the locative of an -imas noun no pack has (rasime, leisime,
                        # tikime; susirinkime is susirinkimas's).
                        if form_lc.startswith(noun[:-2]) and form_lc[len(noun) - 2:] in LITHUANIAN_MAS_ENDINGS and not (
                                noun.endswith("imas") and form_lc.endswith("ime") and noun not in nouns):
                            of[i] = noun
                            pos[noun].add("noun")
                            common.setdefault(noun, noun)
        # A diminutive or other derived word is no form of its base word, but a word of its own; a masculine noun is no
        # form of its feminine.
        derived, masculine = lithuanian_derived()
        for word, feminines in masculine.items():
            if word in lemmas:
                lemmas[word] = [lemma for lemma in lemmas[word] if lemma not in feminines]
        for word, made_from in derived.items():
            bases = {base for base, _ in made_from}
            if word in lemmas:
                lemmas[word] = [lemma for lemma in lemmas[word] if lemma not in bases]
            for _, p in made_from:
                if p in WORD_POS:
                    pos[word].add(p)
                    common.setdefault(word, word)
        # A word of the pack is a form only of a word of its own kind: an adjective (žinomas, baltas) is no verb's or
        # noun's form, a verb no noun's, a noun no adjective's, as the pack's links between them now and then make them.
        for form_lc, of in lemmas.items():
            kinds = pos.get(form_lc, set()) & LITHUANIAN_KINDS
            if kinds:
                lemmas[form_lc] = [lemma for lemma in of if lemma == form_lc or not pos.get(lemma, set()) & LITHUANIAN_KINDS
                                   or pos[lemma] & kinds]
    unlisted = {}
    if language == "is":
        # BÍN's words have BÍN's forms only, and a form BÍN has is only its words'; its words the pack lacks are words.
        # A verb's middle voice is the pack's middle verb where the pack has one (gerist, gerðist of gerast, finnst of
        # finnast, kynnist of kynnast), as dictionaries give it apart, and else the verb's.
        bin_words = icelandic_bin()
        unlisted = {word: kinds for word, (kinds, _, _) in bin_words.items() if word not in pos}
        middle_verbs = {word for word, kinds in pos.items() if "verb" in kinds and word.endswith("st")}
        for word, (kinds, word_forms, middle) in bin_words.items():
            pos[word] |= kinds
            common.setdefault(word, word)
            for form_lc, cells in word_forms.items():
                ICELANDIC_TAGS.setdefault(form_lc, {}).setdefault(word, set()).update(cells)
            for infinitive, middle_forms in middle.items():
                verb = infinitive if infinitive in middle_verbs else word
                for form_lc, cells in middle_forms.items():
                    ICELANDIC_TAGS.setdefault(form_lc, {}).setdefault(verb, set()).update(cells)
        for form_lc in list(lemmas):
            lemmas[form_lc] = [lemma for lemma in lemmas[form_lc] if lemma not in bin_words]
        for form_lc, of in ICELANDIC_TAGS.items():
            lemmas[form_lc] = sorted(of)
    if language == "tl":
        # A Tagalog entry glossed only as another word's aspect or ligatured form is that word's form (naging of maging).
        for word, targets in TAGALOG_FORMS_OF.items():
            if word not in tagalog_own:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in targets if t != word and t not in lemmas[word])
    if language == "ga":
        # An Irish entry glossed only as another word's form is that word's form (tá, bhí, beidh of bí).
        for word, targets in IRISH_FORMS_OF.items():
            if word not in irish_own:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in targets if t not in lemmas[word])
    if language == "cy":
        # A Welsh entry glossed only as another word's form is that word's form (iddo of i, gallai of gallu).
        for word, targets in WELSH_FORMS_OF.items():
            if word not in WELSH_OWN:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in targets if t not in lemmas[word])
    if language == "hi":
        hindi_spellings(db, pos, lemmas, common)
    if language == "he":
        # A Hebrew entry glossed only as another word's form is that word's form (להיות of היה, שנים of שנה, יודע of ידע); the
        # pack's forms name their word with its points (HEBREW_FORMS_OF); and a word in ו doubles it after the letters in
        # front (וועדה of ועדה).
        hebrew_glossed(db)
        for form_lc in list(lemmas):
            lemmas[form_lc] = [hebrew_spelled(lemma) for lemma in lemmas[form_lc]]
        for word, targets in HEBREW_FORMS_OF.items():
            if word not in HEBREW_OWN:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in targets if t not in lemmas[word])
        for form, words in HEBREW_INFERRED.items():
            lemmas.setdefault(form, sorted(words))
        for form, word in HEBREW_DOUBLED.items():
            lemmas[form] = [word]
    if language == "hy":
        # An Armenian entry glossed only as another word's form is that word's form (լինի of լինել, գալիս of գալ).
        for word, targets in armenian_forms_of.items():
            if word not in ARMENIAN_OWN:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in targets if t not in lemmas[word])
    if language == "lv":
        # A Latvian entry glossed only as another word's form is that word's form (nezināt and zināms of zināt, lielāks of liels),
        # and so is one made only from such forms (labāk of labāks, neredzēšana of neredzēt).
        forms = {word for word in LATVIAN_FORMS_OF if word not in LATVIAN_OWN and word not in LATVIAN_MADE_OF}
        for word in set(LATVIAN_FORMS_OF) | set(LATVIAN_MADE_OF):
            made_of = LATVIAN_MADE_OF.get(word, set())
            if word not in LATVIAN_OWN and made_of <= forms:
                common.pop(word, None)
                lemmas[word] += sorted(t for t in LATVIAN_FORMS_OF.get(word, set()) | made_of if t not in lemmas[word])
        # And the reflexive and prefixed verbs, the other packs' words and the regular forms the English pack lacks
        # (justies's jūtos, noņemt, kilometrs, pakalpojumu of pakalpojums: frequency_latvian).
        frequency_latvian.load(db, pos, lemmas, common, DICTIONARIES, WORD_POS)
    if language == "ro":
        ROMANIAN_KINDS.update(romanian_kinds(db, lemmas))
    if language == "sq":
        ALBANIAN_KINDS.update(romanian_kinds(db, lemmas))
    if language == "fa":
        frequency_persian.load(db, pos, lemmas, common)
    if language == "mn":
        frequency_mongolian.load(db, pos, lemmas, common, DICTIONARIES)
    if language == "kk":
        frequency_kazakh.load(db, pos, lemmas, common, DICTIONARIES)
    if language == "uz":
        frequency_uzbek.load(db, pos, lemmas, common, download(frequency_uzbek.APERTIUM, "apertium-uzb.uzb.lexc"))
    if language == "af":
        frequency_afrikaans.load(pos, lemmas, common, DICTIONARIES)
    if language == "br":
        frequency_breton.french_lemmas(pos, lemmas)
        frequency_breton.load(DICTIONARIES)
    if language in FINNIC_OWN_SENSES:
        own, plain = finnish_kinds(db, lemmas, language)
        for word, kinds in unlisted.items():
            own[word] |= kinds
            plain[word] |= kinds - {"intj"}
        FINNISH_KINDS.update(own)
        FINNISH_PLAIN.update(plain)
    if language == "ar" and ARABIC_FORMS:
        lemmas = defaultdict(list, {form: list(of) for form, of in ARABIC_FORMS.items()})
        for word in ARABIC_LEXEMES - pos.keys():
            pos[word].add("noun")
            common[word] = word
    for form_lc, of in lemmas.items():
        if len(set(of)) > MAX_LEMMAS_PER_FORM:
            # A kana spelling of many kanji words read alike (かかる of 掛かる, 係る, 罹る ...) stays with them.
            ja_reading = language == "ja" and is_kana(form_lc) and len(form_lc) > 2 and not set(form_lc) & set("ゃゅょ") and any(form_lc in JA_READINGS.get(l, ()) for l in of)
            lemmas[form_lc] = of if ja_reading else []
    return pos, lemmas, common, outdated


# As ThaiParser has them: the reader's Thai letters (its word characters, ก-๛, but ๆ and the digits), and the vowels and marks
# written after their letter and before it, between which and the letter no word ends.
THAI_RUN = re.compile("[\u0e01-\u0e45\u0e47-\u0e4f\u0e5a\u0e5b]+")
THAI_FOLLOWING = set("ะัาำิีึืฺุูๅ็่้๊๋์ํ๎")
THAI_LEADING = set("เแโใไ")
# The letters a silent ห leads (ไหร่, เหล่า), which a vowel written before the ห goes with.
THAI_LED = set("งญนมยรลว")


def thai_break(run, at):
    """Whether a Thai word may end before [at] in [run] (ThaiParser.canBreak): never inside a syllable."""
    return at <= 0 or at >= len(run) or run[at] not in THAI_FOLLOWING and run[at - 1] not in THAI_LEADING and not (
        run[at] in THAI_LED and run[at - 1] == "ห" and at >= 2 and run[at - 2] in THAI_LEADING)


# As ThaiParser has them: the grammatical words that join no word after them (ไม่ดี is ไม่ + ดี), and those that join none
# before them (คิดว่า is คิด + ว่า).
THAI_BEFORE = ("ไม่", "ก็", "ตอน")
THAI_AFTER = ("ว่า", "อยู่", "เรา", "ฉัน", "เธอ")


def thai_word(word, words):
    """
    Whether the reader reads [word] of the lexicon [words] as a word (ThaiParser.matches): not where it is one of THAI_BEFORE
    and words of the lexicon after it, or such words and one of THAI_AFTER, cut between syllables.
    """
    if word not in words:
        return False

    def cut(start_at, to):
        reached = [False] * (to + 1)
        reached[start_at] = True
        for start in range(start_at, to):
            if not reached[start]:
                continue
            for end in range(start + 1, to + 1):
                piece = word[start:end]
                if thai_break(word, end) and piece in words and (piece in THAI_LETTER_WORDS or not THAI_LETTER.fullmatch(piece)):
                    reached[end] = True
        return reached[to]

    n = len(word)
    return not (any(n > len(g) and word.startswith(g) and thai_break(word, len(g)) and cut(len(g), n) for g in THAI_BEFORE) or
                any(n > len(g) and word.endswith(g) and thai_break(word, n - len(g)) and cut(0, n - len(g)) for g in THAI_AFTER))


# As LaoParser has them: the reader's Lao letters (its word characters, ກ-ໟ, but ໆ and the digits), the vowels and marks
# written after their letter and before it, the letters a ຫ leads, the letters that are vowels too, and today's spelling.
LAO_RUN = re.compile("[\u0e81-\u0ec5\u0ec7-\u0ecf\u0eda-\u0edf]+")
LAO_FOLLOWING = set("ະັາຳິີຶື຺ຸູົຼຽ່້໊໋໌ໍ໎")
LAO_LEADING = set("ເແໂໃໄ")
LAO_LED = set("ງຍນມລວຣ")
LAO_VOWEL_LETTERS = set("ວອ")
LAO_CLUSTERING = set("ຂຄຕທປຜຝພຟ")
LAO_SPLIT_AM = re.compile("\u0ecd([\u0ec8-\u0ecb]?)\u0eb2")
# The app's own Lao word list (ICU's Lao word-break dictionary), which the reader cuts with besides the list and the packs.
LAO_LEXICON = os.path.join(ROOT, "feature", "frequency", "src", "commonMain", "composeResources", "files", "lexicon", "lo.txt")


def lao_normalise(text):
    """LaoParser.normalise: ໍ + າ as ຳ (the tone mark first), ຫນ, ຫມ, ຫລ as ໜ, ໝ, ຫຼ."""
    return LAO_SPLIT_AM.sub("\\1\u0eb3", text).replace("ຫນ", "ໜ").replace("ຫມ", "ໝ").replace("ຫລ", "ຫຼ")


def lao_letter(c):
    return "\u0e81" <= c <= "\u0eae" or "\u0edc" <= c <= "\u0edf"


def lao_cluster(run, at):
    """Whether the letter at [at] leads ຣ with a vowel after it, one syllable (LaoParser.leadsCluster): ຝຣັ່ງ, ອາຟຣິກາ."""
    return run[at] in LAO_CLUSTERING and run[at + 1:at + 2] == "ຣ" and run[at + 2:at + 3] in LAO_FOLLOWING


def lao_break(run, at):
    """
    Whether a Lao word may end before [at] in [run] (LaoParser.canBreak): never inside a syllable, nor before a letter with no
    vowel after it (but ວ or ອ, or one ຫ leads, or the ຣ of a cluster), nor after a letter that begins a syllable and has no
    vowel yet.
    """
    if at <= 0 or at >= len(run):
        return True
    c, before = run[at], run[at - 1]
    if c in LAO_FOLLOWING or before in LAO_LEADING or (before == "ຫ" and c in LAO_LED):
        return False
    if lao_letter(c):
        nxt = run[at + 1] if at + 1 < len(run) else ""
        if not (nxt and (nxt in LAO_FOLLOWING or nxt in LAO_VOWEL_LETTERS or (c == "ຫ" and nxt in LAO_LED)) or lao_cluster(run, at)):
            return False
    if lao_letter(before):
        j = at - 1
        if j == 0 or lao_cluster(run, j) or (lao_letter(run[j - 1]) and run[j - 1] not in LAO_VOWEL_LETTERS and run[j - 1] != "ຍ"
                                            and (j < 2 or run[j - 2] not in LAO_LEADING)):
            return False
    return True


# As LaoParser has them: the words that join no word after them (ບໍ່ດີ is ບໍ່ + ດີ, ຢູ່ຂ້າງ ຢູ່ + ຂ້າງ, ຕອນເຊົ້າ ຕອນ + ເຊົ້າ,
# ປະເທດລາວ ປະເທດ + ລາວ), but the words after them each names, which make a word with them (ຢູ່ໃນ, ຢູ່ແລ້ວ, ປະເທດຊາດ),
# and those that join none before them (ຄິດວ່າ is ຄິດ + ວ່າ).
LAO_BEFORE = {"ບໍ່": (), "ຢູ່": ("ໃນ", "ແລ້ວ"), "ຕອນ": (), "ປະເທດ": ("ຊາດ",)}
LAO_AFTER = ("ວ່າ", "ຢູ່")


def lao_word(word, words, own_only=frozenset(), ranks=None):
    """
    Whether the reader reads [word] of the lexicon [words] as a word (LaoParser.matches): not a letter alone, nor one of
    LAO_BEFORE and words of the lexicon after it (but the word it makes with those named with it), or such words and one of
    LAO_AFTER, cut between syllables. Nor a word of [own_only], which only the app's own word list has (ICU's, which lists
    phrases as words: ຮັງນົກ, ຄົນຮັ່ງມີ), that words of the list ([ranks]) make up: ຮັງ + ນົກ.
    """
    if word not in words or len(word) == 1 and lao_letter(word):
        return False

    def cut(start_at, to, known=words):
        reached = [False] * (to + 1)
        reached[start_at] = True
        for start in range(start_at, to):
            if not reached[start]:
                continue
            for end in range(start + 1, to + 1):
                piece = word[start:end]
                if lao_break(word, end) and piece in known and not (len(piece) == 1 and lao_letter(piece)):
                    reached[end] = True
        return reached[to]

    n = len(word)
    if word in own_only and ranks and cut(0, n, ranks):
        return False
    return not (any(n > len(g) and word.startswith(g) and word[len(g):] not in joined and lao_break(word, len(g)) and cut(len(g), n)
                    for g, joined in LAO_BEFORE.items()) or
                any(n > len(g) and word.endswith(g) and lao_break(word, n - len(g)) and cut(0, n - len(g)) for g in LAO_AFTER))


def lao_lexicon():
    """The words the reader cuts Lao into with the lo-en pack installed, besides the list's: the pack's and the app's own list's."""
    return lao_pack_words() | lao_own_words()


def lao_pack_words():
    """The lo-en pack's words and forms, in today's spelling."""
    db = sqlite3.connect(os.path.join(DICTIONARIES, "lo-en.sqlite"))
    return {lao_normalise(w) for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}


def lao_own_words():
    """The app's own Lao word list (LAO_LEXICON), in today's spelling."""
    own = {l.strip() for l in open(LAO_LEXICON, encoding="utf-8") if l.strip() and not l.startswith("#")}
    return {lao_normalise(w) for w in own if w and " " not in w}


# As KhmerParser has them: the reader's Khmer letters (its word characters, ក-៹, but the punctuation U+17D4–U+17DB, ៗ among
# it, and the digits), the coeng, after which no word ends, and the zero-width space Khmer text may separate its words with.
KHMER_RUN = re.compile("[\u1780-\u17d3\u17dc\u17dd]+")
KHMER_COENG = "\u17d2"
ZWSP = "\u200b"


def khmer_break(run, at):
    """Whether a Khmer word may end before [at] in [run] (KhmerParser.canBreak): not before a sign, nor after a coeng."""
    return at <= 0 or at >= len(run) or not ("\u17b6" <= run[at] <= "\u17d3" or run[at] == "\u17dd") and run[at - 1] != KHMER_COENG


# A subscript រ written before the subscript after it (សាស្រ្ត), which looks the same as after it (សាស្ត្រ).
KHMER_RO_FIRST = re.compile("\u17d2\u179a\u17d2([\u1780-\u1799\u179b-\u17a2])")


def khmer_ro_last(text):
    """[text] with each subscript រ after the subscript it is written before (សាស្រ្ត as សាស្ត្រ), as the dictionaries write it."""
    return KHMER_RO_FIRST.sub("\u17d2\\1\u17d2\u179a", text)


def khmer_fold(text):
    """
    Khmer as the reader matches it (KhmerParser.fold): subscript ដ written as the subscript ត it looks like, and a subscript រ
    after the subscript it is written before (khmer_ro_last).
    """
    return khmer_ro_last(text.replace("\u17d2\u178a", "\u17d2\u178f"))


def khmer_word(word, words):
    """Whether the reader reads [word] as a word of the folded lexicon [words] (KhmerParser.matches): a consonant alone is none."""
    return not (len(word) == 1 and "\u1780" <= word <= "\u17a2") and word in words


def khmer_spellings(word):
    """[word] with each subscript ត or ដ written either way, as the reader finds it in the lexicon (KhmerParser.spellings)."""
    out = [""]
    i, folded = 0, khmer_fold(word)
    while i < len(folded):
        if folded.startswith("\u17d2\u178f", i):
            out = [o + v for o in out for v in ("\u17d2\u178f", "\u17d2\u178a")]
            i += 2
        else:
            out = [o + folded[i] for o in out]
            i += 1
    return list(dict.fromkeys([word] + out))


def segmenter(language, words=None, ranks=None):
    """
    Cuts a run of letters into the longest words of the language's dictionary (or of [words]), as SegmentingParser does
    (Thai's as ThaiParser does), or with [ranks] into its likeliest words (likeliest).
    """
    if words is None:
        db = sqlite3.connect(os.path.join(DICTIONARIES, f"{language}-{DICTIONARY_TARGETS.get(language, 'en')}.sqlite"))
        words = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    longest = min(16, max((len(w) for w in words), default=1))
    join = language in JOIN_UNKNOWN
    can_break = (thai_break if language == "th" else lao_break if language == "lo" else khmer_break if language == "km"
                 else frequency_burmese.my_break if language == "my" else lambda run, at: True)
    is_word = (lambda word: thai_word(word, words)) if language == "th" else words.__contains__
    if language == "lo":
        # The reader's lexicon tells it the words only the app's own list has: neither the list's nor a pack's.
        own_only = frozenset((lao_own_words() & words) - lao_pack_words() - set(ranks)) if ranks else frozenset()
        is_word = lambda word: lao_word(word, words, own_only, ranks)
    if language == "km":
        # Khmer is cut folded (khmer_fold), the runs as the lexicon, and a spelling takes its commonest word's rank.
        words = {khmer_fold(w) for w in words}
        is_word = lambda word: khmer_word(word, words)
        longest = min(16, max((len(w) for w in words), default=1))
        if ranks is not None:
            folded = {}
            for word, rank in ranks.items():
                folded[khmer_fold(word)] = min(rank, folded.get(khmer_fold(word), rank))
            ranks = folded

    def likeliest(run):
        """
        As SegmentingParser.likeliest (its Chinese measure words aside): the cut whose words cost least, each the log of its
        rank plus 4, a word with no rank 50,000, the letters no word covers up to where a word may begin 100,000; letters no
        word covers make one word together where the language joins them.
        """
        n = len(run)
        best, start_of, known = [0.0] + [math.inf] * n, [0] * (n + 1), [False] * (n + 1)
        for start in range(n):
            if best[start] == math.inf:
                continue
            for end in range(start + 1, min(n, start + max(longest, 2)) + 1):
                word = run[start:end]
                if can_break(run, end) and is_word(word):
                    cost = best[start] + math.log(ranks.get(word, 50_000)) + 4.0
                    if cost < best[end]:
                        best[end], start_of[end], known[end] = cost, start, True
            unit = start + 1
            while not can_break(run, unit):
                unit += 1
            if not is_word(run[start:unit]):
                cost = best[start] + math.log(100_000) + 4.0
                if cost < best[unit]:
                    best[unit], start_of[unit], known[unit] = cost, start, False
        ends, end = [], n
        while end > 0:
            ends.append(end)
            end = start_of[end]
        ends.reverse()
        out, begin = [], 0
        for index, stop in enumerate(ends):
            if join and not known[stop] and index + 1 < len(ends) and not known[ends[index + 1]]:
                continue
            out.append(run[begin:stop])
            begin = stop
        return out

    if ranks is not None:
        return likeliest

    def segment(run):
        out, unknown, i = [], "", 0
        while i < len(run):
            end = next((j for j in range(min(len(run), i + longest), i, -1) if can_break(run, j) and is_word(run[i:j])), None)
            if end is None:
                step = i + 1
                while not can_break(run, step):
                    step += 1
                if join:
                    unknown += run[i:step]
                else:
                    out.append(run[i:step])
                i = step
                continue
            if unknown:
                out.append(unknown)
                unknown = ""
            out.append(run[i:end])
            i = end
        if unknown:
            out.append(unknown)
        return out

    return segment


def resegment(language, counts):
    segment = segmenter(language)
    out = defaultdict(int)
    for text, count in counts.items():
        for word in segment(text):
            out[word] += count
    return dict(out)


def build(language, source, size):
    if language == "th":
        return build_thai(size)
    if language == "grc":
        return build_greek(size)
    if language == "lo":
        return build_lao(size)
    if language == "km":
        return build_khmer(size)
    if language == "my":
        return build_burmese(size)
    if language == "sw":
        return frequency_swahili.build(size, download)
    if language == "ne":
        return frequency_nepali.build(size, download)
    # Gujarati is counted from Leipzig's news and Wikipedia sentences, Gujarat Samachar's misspellings repaired (frequency_gujarati).
    if language == "gu":
        return frequency_gujarati.build(size, download, SOURCE_LICENCES["leipzig"])
    # Sinhala is counted from its written and spoken word counts and its Wikipedia, blended (frequency_sinhala).
    if language == "si":
        return frequency_sinhala.build(size, download)
    if language == "ha":
        return frequency_hausa.build(size, download)
    if language == "zu":
        return frequency_zulu.build(size, download)
    if language == "am":
        return frequency_amharic.build(size, download)
    if language == "so":
        return frequency_somali.build(size, download)
    if language == "yo":
        return frequency_yoruba.build(size, download)
    # Levantine Arabic is counted from colloquial sentences and posts, by the words of its pack (frequency_levantine).
    if language == "apc":
        return frequency_levantine.build(size, download)
    order = [source] if source else SOURCE_ORDER.get(language, ["wordfreq", "frequencywords", "leipzig", "wikipedia"])
    found = []
    for name in order:
        result = SOURCES[name](language, SOURCE_FORMS.get(language, 200_000))
        if result and language in SEGMENTED and name != "wordfreq":
            result = (resegment(language, result[0]), result[1])
        if result:
            found.append((name, *result))
            if len(found) == 1 and len(result[0]) >= ENOUGH_FORMS and language not in BLEND:
                break
    if not found:
        sys.exit(f"No frequency source has {language}")
    if language == "ko":
        return build_korean(found, size)
    if language == "ar":
        return build_arabic(found, size)
    if language == "he":
        return build_hebrew(found, size)
    if language == "kn":
        label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
        return frequency_kannada.build(found, size, label)
    if language == "bn":
        label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
        return frequency_bengali.build(found, size, label)
    if language == "ta":
        label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
        # The news sentences tell how a word is used: beside titles and initials, or spread over the pages (frequency_tamil).
        return frequency_tamil.build(found, size, label, SOURCE_WEIGHTS["ta"], [
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            for corpus in FALLBACKS["ta"]["leipzig"]])
    if language == "te":
        label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
        return frequency_telugu.build(found, size, label, SOURCE_WEIGHTS["te"])
    if language == "mr":
        label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
        # The sentences tell the names (frequency_marathi.corpus_names).
        return frequency_marathi.build(found, size, label, [
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            for corpus in FALLBACKS["mr"]["leipzig"] + FALLBACKS["mr"]["wikipedia_sentences"]])
    if language == "az":
        # How the texts write each word (in lowercase, as a name, joined by a hyphen), and the subtitles' single uses left out
        # (frequency_azerbaijani.prepare).
        leipzig = lambda name: [download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")  # noqa: E731
                                for corpus in FALLBACKS["az"][name]]
        found = frequency_azerbaijani.prepare(found, {
            "leipzig": leipzig("leipzig"), "wikipedia_sentences": leipzig("wikipedia_sentences"),
            "subtitles": download(AZERBAIJANI_SUBTITLES, "opus-opensubtitles-v2024-az.txt.gz")})
    return build_list(language, found, size)


# The reader cuts Thai by how common its words are, as the list it ships with ranks them (ThaiParser), so the Thai list is built
# again from cuts made with the last one's ranks until they no longer change it, at most THAI_ROUNDS times; the first cut is the
# longest words first, as the reader's without a list.
THAI_ROUNDS = 6


def build_thai(size):
    """
    The Thai list, from its Leipzig corpora alone, as the list first shipped was: Wikipedia's articles add their own words to the
    first thousand and none of the everyday ones the news lacks (ฉัน, ข้าว, ขอบคุณ). Words are counted as the reader cuts
    them with the th-en pack installed (thai_counts).
    """
    db = sqlite3.connect(os.path.join(DICTIONARIES, "th-en.sqlite"))
    pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    corpora = []
    for corpus in FALLBACKS["th"]["leipzig"]:
        path = download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
        if path is not None:
            corpora.append((corpus, path))
    if not corpora:
        sys.exit("No frequency source has th")
    source = f"Leipzig Corpora Collection {', '.join(c for c, _ in corpora)}"
    words, ranks, text, label = pack, None, None, None
    for round_ in range(THAI_ROUNDS + 1):
        segment = segmenter("th", words, ranks)
        counts = defaultdict(int)
        for _, path in corpora:
            for word, n in thai_counts(path, segment, words).items():
                counts[word] += n
        built, label = build_list("th", [("leipzig", dict(counts), source)], size)
        print(f"th round {round_}: {'unchanged' if built == text else 'changed'}", file=sys.stderr)
        if built == text:
            break
        text = built
        listed, ranks = list_ranks(text)
        words = pack | {w for w in listed if " " not in w}
    return text, label


# The reader cuts Lao by how common its words are, as the list it ships with ranks them (LaoParser), so the Lao list is built
# again from cuts made with the last one's ranks until they no longer change it, at most LAO_ROUNDS times, as Thai's is.
LAO_ROUNDS = 6
# Lao Wikipedia is small: below ten uses a word's rank says nothing (from rank 5,000 on), so rarer words are left out.
LAO_MIN_COUNT = 10
# Lao Wikipedia's own words and the pieces of its names and markup, which no learner reads in a text.
LAO_EXCLUDE = {
    "ວິກິພີເດຍ", "ແມ່ແບບ", "ບົດຄວາມ", "ເວັບໄຊ", "ເວັບໄຊຕ໌", "ເວັບໄຊທ໌", "ໝວດໝູ່", "ກມ", "ອ້າງອີງ",
}
# What the pack has a word as that makes it no word of a text: a name or a letter, unless it is something else too.
LAO_NOT_WORDS = {"name", "character", "symbol", "abbrev", "abbreviation", "prefix", "suffix", "affix", "unknown", "punct"}
# The months and the languages, which the pack has as names only: everyday words.
LAO_NAMED_WORDS = {
    "ມັງກອນ", "ກຸມພາ", "ມີນາ", "ເມສາ", "ພຶດສະພາ", "ມິຖຸນາ", "ກໍລະກົດ", "ສິງຫາ", "ກັນຍາ", "ຕຸລາ", "ພະຈິກ", "ທັນວາ",
    "ອັງກິດ", "ຈີນ", "ຍີ່ປຸ່ນ", "ຫວຽດນາມ", "ຂະເໝນ", "ເກົາຫຼີ", "ລັດເຊຍ", "ເຢຍລະມັນ", "ເອັສປາຍ", "ອິຕາລີ",
}


def build_lao(size):
    """
    The Lao list, from Lao Wikipedia's articles, the only source with Lao: counted as the reader cuts them with the lo-en pack
    installed (lao_lexicon), in today's spelling. Words do not inflect, so each word is its own: a classifier (ລຳ, ດວງ) and a
    noun made with ການ or ຄວາມ are words of their own; a spelling with ຣ where the commoner one has ລ (ເອີລົບ, ເອີຣົບ) is the
    commoner one's. Letters no word covers (names, foreign words) are not counted, nor names, letters and Wikipedia's own words.
    """
    runs, label = wikipedia_counts("lo", 10 ** 9)
    label = f"{label} ({SOURCE_LICENCES['wikipedia']})"
    text_runs = defaultdict(int)
    for token, n in runs.items():
        for match in LAO_RUN.finditer(lao_normalise(token)):
            text_runs[match.group(0)] += n
    lexicon = lao_lexicon()
    db = sqlite3.connect(os.path.join(DICTIONARIES, "lo-en.sqlite"))
    kinds = defaultdict(set)
    for word, p in db.execute("SELECT word_lc, pos FROM entries"):
        kinds[lao_normalise(word)].add(p)
    noise = {w for w, k in kinds.items() if k <= LAO_NOT_WORDS and w not in LAO_NAMED_WORDS} | LAO_EXCLUDE
    ranks, text = None, None
    for round_ in range(LAO_ROUNDS + 1):
        segment = segmenter("lo", lexicon, ranks)
        counts = defaultdict(int)
        for run, n in text_runs.items():
            pieces = segment(run)
            known = [lao_word(p, lexicon) and p not in frequency_lao.FRAGMENTS for p in pieces]
            for i, piece in enumerate(pieces):
                # As Thai's: not a piece next to letters no word covers (a name, a foreign word), whose other pieces are
                # words to the dictionary (ອິນ, ເຕີ of ອິນເຕີເນຊັນແນລ), nor next to a syllable of one (FRAGMENTS).
                if known[i] and (i == 0 or known[i - 1]) and (i + 1 == len(pieces) or known[i + 1]):
                    counts[piece] += n
        built = lao_list(counts, noise, size, label)
        print(f"lo round {round_}: {'unchanged' if built == text else 'changed'}", file=sys.stderr)
        if built == text:
            break
        text = built
        _, ranks = list_ranks(text)
    return text, label


def lao_list(counts, noise, size, label):
    """
    The list from Lao counts: the commonest words met LAO_MIN_COUNT times or more, a spelling with ຣ under the commoner one
    with ລ, and a misspelling or an older spelling under the word it spells (frequency_lao.SPELLINGS).
    """
    under = dict(frequency_lao.SPELLINGS)
    for word in counts:
        other = word.replace("ຣ", "ລ")
        if other != word and other in counts and word not in under:
            low, high = sorted((word, other), key=lambda w: (counts[w], w))
            under[low] = high
    scores = defaultdict(int)
    forms = defaultdict(list)
    for word, n in counts.items():
        head = under.get(word, word)
        if head in noise or word in noise:
            continue
        scores[head] += n
        forms[head].append(word)
    ranked = [w for w in sorted(scores, key=lambda w: (-scores[w], w)) if scores[w] >= LAO_MIN_COUNT][:size]
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        lines.append(word + "\t" + " ".join(sorted(forms[word], key=lambda f: (f != word, -counts[f], f))))
    return "\n".join(lines) + "\n"


# A run of Khmer letters Wikipedia's editors wrote with a zero-width space before or after it this often is a word to the
# list's cut, where the pack lacks it and its words do not make it up (កម្រិត, ចម្រើន, កណ្តាល): without it, its beginning,
# a word of the pack (កម "scabies", ចម "summit"), would be counted.
KHMER_SEPARATED_MIN = 5
# Khmer's everyday words come from its film and television subtitles, which its Wikipedia lacks (បាទ, ចាស, អរគុណ).
KHMER_SUBTITLES = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/mono/km.txt.gz"
# A word the pack lacks that the texts write this often, with ម្ before a consonant where a word of the pack has ំ (ចម្រើន,
# ចំរើន "to prosper") or ំ where it has ម្ (កំលាំង, កម្លាំង "strength"), is that word's other spelling.
KHMER_NASAL_SWAP_MIN = 20
KHMER_NASAL = re.compile("\u17c6(?=[\u1780-\u17a2])|\u1798\u17d2(?=[\u1780-\u17a2])")


def khmer_subtitle_runs():
    """
    The runs of Khmer letters in OPUS's Khmer subtitles (OpenSubtitles v2024), their zero-width spaces dropped, how often
    each, or None without them.
    """
    import gzip
    path = download(KHMER_SUBTITLES, "opus-opensubtitles-v2024-km.txt.gz")
    if path is None:
        return None
    runs = defaultdict(int)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            for match in KHMER_RUN.finditer(line.replace(ZWSP, "")):
                runs[match.group(0)] += 1
    return runs


def build_khmer(size):
    """
    The Khmer list, from its Wikipedia and its subtitles (KHMER_SUBTITLES), blended by SOURCE_WEIGHTS: each run of letters cut
    as KhmerParser cuts it (never inside a syllable, subscript ដ as ត), by the words of the km-en pack and those the articles
    separate with zero-width spaces (KHMER_SEPARATED_MIN). A word is counted in each of its spellings, and listed in the
    commoner one the pack has, with the other as its form.
    """
    db = sqlite3.connect(os.path.join(DICTIONARIES, "km-en.sqlite"))
    pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    separated, joined = defaultdict(int), defaultdict(int)
    found = wikipedia_counts("km", 10 ** 9, separated, joined)
    if not found:
        sys.exit("No frequency source has km")
    chunks, wiki_label = found
    known = {khmer_fold(w) for w in pack}
    by_pack = segmenter("km", pack)
    alone = defaultdict(int)
    for chunk, n in chunks.items():
        if KHMER_RUN.fullmatch(chunk):
            alone[chunk] += separated.get(chunk, 0)
    # The texts write a zero-width space where an editor or a tool separated words, but also between the syllables of a word
    # (ទាក់\u200bទង, រួប\u200bរួម), which would count its pieces as words: they are counted without them, as the reader cuts
    # the same text written without them, as the courses are; the subtitles too (khmer_subtitle_runs).
    runs = defaultdict(int)
    for chunk, n in joined.items():
        for match in KHMER_RUN.finditer(chunk):
            runs[match.group(0)] += n
    extra = set()
    for run, n in alone.items():
        folded = khmer_fold(run)
        if n < KHMER_SEPARATED_MIN or len(run) > 16 or folded in known or "\u17b6" <= run[0] <= "\u17dd":
            continue
        pieces = by_pack(folded)
        if len(pieces) == 1 or any(not khmer_word(p, known) for p in pieces):
            extra.add(folded)
    # And the words the pack lacks that the reader cut where the courses' writers met them (frequency_km.KHMER_WORDS), and
    # the stems of the pack's words written with ៗ, which the reader reads apart (នីមួយ of នីមួយៗ).
    extra |= {khmer_fold(w) for w in frequency_km.KHMER_WORDS}
    extra |= {khmer_fold(w[:-1]) for w in pack if w.endswith("\u17d7") and len(w) > 2} - known
    sources = [("wikipedia", runs, wiki_label)]
    subtitles = khmer_subtitle_runs()
    if subtitles:
        sources.append(("opensubtitles", subtitles, "OPUS OpenSubtitles v2024 km"))
    # The other spellings of the pack's words (KHMER_SPELLINGS, and those with ម្ and ំ swapped), which the list has as their
    # forms: the texts are cut with them, as the reader cuts them with the list.
    spellings = dict(frequency_km.KHMER_SPELLINGS)

    bound, parts = set(), {}
    written = defaultdict(int)
    for run, n in alone.items():
        written[khmer_fold(run)] += n
    # How often each run of letters is written whole, between zero-width spaces or as a run of its own in either text.
    seen = defaultdict(int, written)
    for _, source_runs, _ in sources:
        for run, n in source_runs.items():
            seen[khmer_fold(run)] += n

    def cut(ranks):
        words = known | extra | {khmer_fold(s) for s in spellings}
        segment = segmenter("km", words | bound, ranks)
        cache = {}
        spelled = []
        uses, pairs, threes = defaultdict(int), defaultdict(int), defaultdict(int)
        for _, source_runs, _ in sources:
            out = defaultdict(int)
            for run, n in source_runs.items():
                # Each word as the reader saves it, its subscript រ after the subscript beside it.
                run = khmer_ro_last(run)
                folded = khmer_fold(run)
                if folded not in cache:
                    cache[folded] = segment(folded)
                at = 0
                pieces = cache[folded]
                for i, piece in enumerate(pieces):
                    out[run[at:at + len(piece)]] += n
                    at += len(piece)
                    uses[piece] += n
                    if i:
                        pairs[pieces[i - 1], piece] += n
                    if i > 1:
                        threes[pieces[i - 2], pieces[i - 1], piece] += n
            spelled.append(out)
        together = defaultdict(int)
        for out in spelled:
            for word, n in out.items():
                together[word] += n
        # A word written next to the same word in KHMER_BOUND_SHARE of its uses, the two of them a word to Wikipedia's editors
        # (KHMER_SEPARATED_MIN), is mostly a piece of a compound the pack lacks (រួប of រួបរួម, វត្ស of ទសវត្ស, លូត of
        # លូតលាស់): the two are counted as one word from the next round on, which the list leaves out as the pack lacks it.
        for (a, b), n in pairs.items():
            if n >= KHMER_BOUND_MIN and written.get(a + b, 0) >= KHMER_SEPARATED_MIN and a + b not in words and any(
                    khmer_word(p, words) and n >= KHMER_BOUND_SHARE * uses[p] for p in (a, b)):
                bound.add(a + b)
                parts[a + b] = (a, b)
        # A word written in KHMER_COMPOUND_SHARE of its uses inside compounds of two or three pieces, each written whole (seen)
        # and holding KHMER_COMPOUND_EACH of its uses, is a piece of them (ធ្លាយ of បែកធ្លាយ and ធ្លុះធ្លាយ, គន់ of គយគន់ and
        # គន់គូរ, ឆោត of ឆោតល្ងង់, បឺត of អាល់បឺត and រ៉ូបឺត, ដាម of អាដាម, ល្ហែ of ផ្អែមល្ហែម): they are counted as one word,
        # its uses in those already joined counted with it. A word beside one more than KHMER_COMPOUND_PARTNER times as common
        # is a piece only where the two are written whole in KHMER_COMPOUND_WHOLE of their uses: else it is a word of a phrase
        # (ផ្អែក of ផ្អែកលើ, ឆ្ពោះ of ឆ្ពោះទៅ, ទំនោរ of មានទំនោរ).
        inside = defaultdict(int)
        for word, pieces in parts.items():
            for p in set(pieces):
                inside[p] += uses[word]
        halves = defaultdict(list)
        for span, n in [*pairs.items(), *threes.items()]:
            whole = "".join(span)
            if n < KHMER_BOUND_MIN or whole in words or whole in bound or seen.get(whole, 0) < KHMER_SEPARATED_MIN:
                continue
            for i, p in enumerate(span):
                if khmer_word(p, words) and (seen[whole] >= KHMER_COMPOUND_WHOLE * n or all(
                        uses[q] <= KHMER_COMPOUND_PARTNER * uses[p] for q in span[:i] + span[i + 1:] if khmer_word(q, words))):
                    halves[p].append((span, n))
        for p, found in halves.items():
            total = uses[p] + inside[p]
            found = [(span, n) for span, n in found if n >= KHMER_COMPOUND_EACH * total]
            if found and sum(n for _, n in found) + inside[p] >= KHMER_COMPOUND_SHARE * total:
                for span, _ in found:
                    bound.add("".join(span))
                    parts["".join(span)] = span
        # A word written next to the same word in KHMER_PAIR_SHARE of its uses, the two together in KHMER_PAIR_OTHER of the
        # other's, is half of a couplet or compound the pack lacks, however its texts write it (ផ្គត់ of ផ្គត់ផ្គង់, ក្លាស់
        # of ក្លាស់សិច, ជុល of ជុលជុស, ស្កប់ of ស្កប់ស្កល់): the two are counted as one word, which the list leaves out, so
        # the half keeps only its uses apart.
        for (a, b), n in pairs.items():
            if n < KHMER_PAIR_MIN or a + b in words or a + b in bound:
                continue
            if any(khmer_word(p, words) and n >= KHMER_PAIR_SHARE * uses[p] and n >= KHMER_PAIR_OTHER * uses[q]
                   for p, q in ((a, b), (b, a))):
                bound.add(a + b)
                parts[a + b] = (a, b)
        return spelled, together, uses, pairs

    spelled, together, _, _ = cut(None)
    by_folded = {khmer_fold(w): w for w in sorted(pack)}
    swapped = {}
    for word, n in together.items():
        if n < KHMER_NASAL_SWAP_MIN or khmer_fold(word) in known or word in spellings:
            continue
        for match in KHMER_NASAL.finditer(word):
            other = word[:match.start()] + ("\u17c6" if match.group(0) != "\u17c6" else "\u1798\u17d2") + word[match.end():]
            if khmer_fold(other) in known:
                swapped[word] = by_folded[khmer_fold(other)]
                break
    spellings.update(swapped)
    # The reader cuts Khmer by how common its words are, as the list it ships with ranks them (KhmerParser), so the list is
    # built again from cuts made with the last one's ranks until they no longer change it, at most KHMER_ROUNDS times.
    listed = khmer_whole_words(extra - known, written, spelled, spellings, known)
    ranks, text, label, pieces = None, None, None, set()
    for round_ in range(KHMER_ROUNDS + 1):
        joined = len(bound)
        spelled, together, uses, pairs = cut(ranks)
        # A piece stays one once found, and so does a spelling, so that the rounds settle.
        words = known | extra | bound | {khmer_fold(s) for s in spellings}
        pieces |= khmer_pieces(uses, pairs, written, words)
        pieces |= khmer_name_pieces(uses, pairs, words, known)
        if text is not None:
            spellings.update(khmer_variants(uses, pairs, text, spellings))
        built, label = khmer_list(sources, spelled, together, pack, spellings, size, listed, pieces)
        print(f"km round {round_}: {'unchanged' if built == text else 'changed'}, {len(bound) - joined} compounds joined", file=sys.stderr)
        if built == text and len(bound) == joined:
            break
        text = built
        _, ranks = list_ranks(text)
    return text, label


KHMER_ROUNDS = 10
# The words the pack lacks that the Khmer list has (khmer_whole_words), as the list writes them.
KHMER_LISTED = set()
# How much of a word's uses must be next to the same word, and how many at least, for the two to be counted as one.
KHMER_BOUND_SHARE = 0.5
KHMER_BOUND_MIN = 20
# How much of a word's uses must be inside compounds the pack lacks for it to be counted as their piece, and how much each
# of them must hold: a piece makes up a few, a word as common as ធ្វើ or ទៅ is written beside many others, each a small share.
KHMER_COMPOUND_SHARE = 0.3
KHMER_COMPOUND_EACH = 0.1
# How much commoner a word beside it may be, unless the two are written whole in this share of their uses.
KHMER_COMPOUND_PARTNER = 16
KHMER_COMPOUND_WHOLE = 0.1
# How much of a word's uses must be next to the same word, and how much of the other's, for the two to be a couplet's halves
# (cut), and how many times at least.
KHMER_PAIR_SHARE = 0.45
KHMER_PAIR_OTHER = 0.05
KHMER_PAIR_MIN = 10


def khmer_inside(words, counts, holders=None):
    """
    How often each of [words] is written inside a longer one of [counts], where a word may end, by the counts; and in
    [holders], if given, the commonest longer one holding it, with how often it is written.
    """
    inside = defaultdict(int)
    for longer, n in counts.items():
        held = set()
        for i in range(len(longer)):
            if not khmer_break(longer, i):
                continue
            for j in range(i + 1, min(len(longer), i + 16) + 1):
                if (i, j) != (0, len(longer)) and longer[i:j] in words and khmer_break(longer, j):
                    inside[longer[i:j]] += n
                    held.add(longer[i:j])
        if holders is not None:
            for word in held:
                holders[word] = max(holders.get(word, (0, "")), (n, longer))
    return inside


# A word the pack lacks is listed (khmer_whole_words) when the articles write it between zero-width spaces this often, in this
# share of the times they write it at all (inside longer runs too), and the subtitles have this share of its uses, by the
# two texts' sizes: else it is a syllable editors split a word at (សា, វិ, ណ៍), or a name or a word of the Pali scriptures
# (នរោត្តម, តថាគត, អាបត្តិ), which the subtitles hardly use.
KHMER_LISTED_WRITTEN = 10
KHMER_LISTED_WHOLE = 0.3
KHMER_LISTED_SPOKEN = 0.03


def khmer_whole_words(candidates, written, spelled, spellings, known):
    """
    The words of [candidates] (folded: those the articles separate, which the pack lacks) the list has as words, as their
    texts write them whole (KHMER_LISTED_WRITTEN, KHMER_LISTED_WHOLE) and say them (KHMER_LISTED_SPOKEN), with those of
    frequency_km.KHMER_WORDS: not the other spellings of the pack's words, nor a phrase of the pack's words and these
    (ដឹងថា, ស្រដៀងគ្នា), which the reader reads as its words.
    """
    # And the stems of the pack's words written with ៗ, which the reader reads apart (នីមួយ of នីមួយៗ).
    own = {khmer_fold(w) for w in frequency_km.KHMER_WORDS} | {w[:-1] for w in known if w.endswith("\u17d7") and len(w) > 2} - known
    other = {khmer_fold(s) for s in spellings}
    inside = khmer_inside(candidates, written)
    texts = []
    for out in spelled:
        counts = defaultdict(int)
        for word, n in out.items():
            counts[khmer_fold(word)] += n
        texts.append((counts, sum(counts.values()) or 1))
    found = set()
    for word in candidates - other:
        shares = [counts.get(word, 0) / total for counts, total in texts]
        if written.get(word, 0) >= KHMER_LISTED_WRITTEN and written[word] >= KHMER_LISTED_WHOLE * (written[word] + inside[word]) \
                and len(shares) > 1 and shares[1] >= KHMER_LISTED_SPOKEN * sum(shares):
            found.add(word)
    words = known | other | found | own
    return {w for w in found if not khmer_phrase(w, words)} | own


def khmer_phrase(word, words):
    """
    Whether [word] is two or more of [words] (ដឹងថា, ខែកក្កដា), or a consonant and one or more (តទៅ, កកើត): listed, it would
    take a name's last letter where one is written before it (ម៉ានីត ទៅ read as ម៉ានី តទៅ).
    """
    ends = [False] * (len(word) + 1)
    ends[0] = True
    for start in range(len(word)):
        if not ends[start]:
            continue
        for end in range(start + 1, len(word) + 1):
            piece = word[start:end]
            if (start, end) != (0, len(word)) and khmer_break(word, end) and (
                    khmer_word(piece, words) or start == 0 and len(piece) == 1 and "\u1780" <= piece <= "\u17a2"):
                ends[end] = True
    return ends[len(word)]


# A word the list would have is a piece of longer ones and left out (khmer_pieces) when the cut finds it, as a word, in less
# than KHMER_PIECE_WHOLE of the places it is written, the rest inside longer words it found (សំណ of សំណង់ and សំណល់, សុភ of
# សុភមង្គល), and the articles write it whole in less than KHMER_PIECE_WRITTEN of the times they write it; or when
# KHMER_PIECE_BESIDE of its uses are next to letters no word covers, the rest of a word the cut lacks (រតិ, ង៉ា, កម); or
# when one longer word the cut found holds it KHMER_PIECE_ONE times as often as it is found alone: the half of a couplet or
# compound written whole (ជ្រាវ of ស្រាវជ្រាវ, ខ្ចាយ of ខ្ចាត់ខ្ចាយ, រំលំ of ផ្ដួលរំលំ, អាថ៌ of អាថ៌កំបាំង), which a learner
# meets in it. Not when that word is the name of a kind of thing with the word for the kind before it (ផ្លែប៉ោម "apple",
# ថ្ងៃពុធ "Wednesday", សួនច្បារ "garden", ទឹកជំនន់ "flood"): the word says the same alone.
KHMER_PIECE_WHOLE = 0.05
KHMER_PIECE_WRITTEN = 0.1
KHMER_PIECE_BESIDE = 0.3
KHMER_PIECE_ONE = 3
KHMER_KINDS = ("ផ្លែ", "ផ្កា", "ថ្ងៃ", "ខែ", "ឆ្នាំ", "ទឹក", "សួន", "ភព", "ភាសា", "ត្រី", "សត្វ", "ដើម", "គ្រឿង", "ស្លឹក", "ជំងឺ",
               "ទេព", "ពណ៌", "ឈើ", "នំ")


def khmer_held(word, n, holders):
    """Whether the commonest longer word holding [word] ([holders]) holds it KHMER_PIECE_ONE times as often as its [n] uses."""
    held, longer = holders.get(word, (0, ""))
    return held >= KHMER_PIECE_ONE * n and not any(longer == kind + word for kind in KHMER_KINDS)


def khmer_pieces(uses, pairs, written, words):
    """The words the cut ([uses], [pairs]) found that are pieces of others (KHMER_PIECE_WHOLE, KHMER_PIECE_BESIDE), folded."""
    found = {w for w in uses if khmer_word(w, words)}
    holders = {}
    inside = khmer_inside(found, uses, holders)
    beside = defaultdict(int)
    for (a, b), n in pairs.items():
        if not khmer_word(b, words):
            beside[a] += n
        if not khmer_word(a, words):
            beside[b] += n
    inside_written = khmer_inside(found, written)
    pieces = set()
    for word in found:
        n = uses[word]
        alone = written.get(word, 0)
        if n < KHMER_PIECE_WHOLE * (n + inside[word]) and alone < KHMER_PIECE_WRITTEN * (alone + inside_written[word]) \
                or beside[word] >= KHMER_PIECE_BESIDE * n or khmer_held(word, n, holders):
            pieces.add(word)
    return pieces - {khmer_fold(w) for w in frequency_km.KHMER_WORDS}


# A word is a piece of foreign names and loanwords (khmer_name_pieces) when KHMER_NAME_BESIDE of the words written next to it
# are such pieces too: words with the signs that write foreign sounds (៉, ៊) or a ហ្ cluster (ហ្គ, ហ្វ), short ones the pack
# lacks, the list's left-out pieces, and letters no word covers (តាន់ of ម៉ាន់តាន់, ឡូស and អាន់ of ឡូសអាន់ជឺឡេស, ជនី of
# ភោជនីយ, ម៉ាញ៉េ of ត្រូម៉ាញ៉េទិច).
KHMER_NAME_BESIDE = 0.4
KHMER_NAME_SHORT = 4
# How many times at least the cut must find a word for it to be judged so: fewer are too few to tell.
KHMER_NAME_MIN = 20


def khmer_foreign(word):
    """Whether [word] has a sign that writes a foreign sound (៉, ៊) or a ហ្ cluster (ហ្គ, ហ្វ, ហ្ស)."""
    return "\u17c9" in word or "\u17ca" in word or "\u17a0\u17d2" in word


def khmer_name_pieces(uses, pairs, words, known):
    """The words the cut ([uses], [pairs]) found that are pieces of foreign names and loanwords (KHMER_NAME_BESIDE), folded."""
    left_out = {khmer_fold(w) for w in frequency_km.KHMER_EXCLUDE}

    def piece(q):
        return khmer_foreign(q) or q not in known and len(q) <= KHMER_NAME_SHORT or q in left_out or not khmer_word(q, words)
    beside, total = defaultdict(int), defaultdict(int)
    for (a, b), n in pairs.items():
        total[a] += n
        total[b] += n
        if piece(b):
            beside[a] += n
        if piece(a):
            beside[b] += n
    own = {khmer_fold(w) for w in frequency_km.KHMER_WORDS}
    return {w for w, n in uses.items() if n >= KHMER_NAME_MIN and w in total and beside[w] >= KHMER_NAME_BESIDE * total[w]
            and khmer_word(w, words)} - own


# A word of the list is another's spelling (khmer_variants) when the two differ by one of KHMER_VARIANT_SWAPS, a sign of
# KHMER_VARIANT_SIGNS more or less, or an ending of KHMER_VARIANT_ENDS more or less; the other is KHMER_VARIANT_COMMONER times as
# common; and the words written next to the two are alike, by the cosine of how often each is (KHMER_VARIANT_CONTEXT), the
# KHMER_VARIANT_COMMONEST commonest words left out. These are the texts' misspellings and older spellings (អំនាច for អំណាច,
# ភ័ស្តុតាង for ភស្តុតាង, ក្លិប for ក្លឹប, ឆត្រ for ឆ័ត្រ, កូត for កូដ, ស្តង់ដា for ស្តង់ដារ, អ៊ីស្លាម for ឥស្លាម).
KHMER_VARIANT_SWAPS = [("\u17b7", "\u17b8"), ("\u17b7", "\u17b9"), ("\u17b9", "\u17ba"), ("\u178e", "\u1793"),
                       ("\u178f", "\u178a"), ("\u1791", "\u178f"), ("\u1785", "\u1786"), ("\u1780", "\u1781"),
                       ("\u1794", "\u1795"), ("\u1796", "\u1797"), ("\u17c6", "\u1798\u17d2"),
                       ("\u17a5", "\u17a2\u17ca\u17b8"), ("\u17a5", "\u17a2\u17b8"), ("\u17a7", "\u17a2\u17ca\u17bb"),
                       ("\u1780\u17d2\u179f", "\u1780\u17d2\u1781")]
KHMER_VARIANT_SIGNS = "\u17d0\u17cb\u17cd"
KHMER_VARIANT_ENDS = ["\u179a", "\u1793\u17cd", "\u178e\u17cd", "\u17cd"]
KHMER_VARIANT_COMMONER = 2
KHMER_VARIANT_CONTEXT = 0.18
KHMER_VARIANT_COMMONEST = 60


def khmer_respellings(word):
    """The spellings [word] may be written in for another (KHMER_VARIANT_SWAPS, _SIGNS, _ENDS)."""
    out = set()
    for x, y in KHMER_VARIANT_SWAPS:
        for p, q in ((x, y), (y, x)):
            i = word.find(p)
            while i >= 0:
                out.add(word[:i] + q + word[i + len(p):])
                i = word.find(p, i + 1)
    for c in KHMER_VARIANT_SIGNS:
        out |= {word[:i] + word[i + 1:] for i in range(len(word)) if word[i] == c}
        out |= {word[:i] + c + word[i:] for i in range(1, len(word) + 1)}
    for end in KHMER_VARIANT_ENDS:
        out.add(word + end)
        if word.endswith(end):
            out.add(word[:-len(end)])
    out.discard(word)
    return out


def khmer_variants(uses, pairs, text, spellings):
    """
    The headwords of the list [text] that are another's spelling (KHMER_VARIANT_*) by the cut ([uses], [pairs]), folded, each
    with the word it spells; not the spellings [spellings] has, nor the words it spells.
    """
    heads = [khmer_fold(line.split("\t")[0]) for line in text.splitlines() if line.strip() and not line.startswith("#")]
    heads = list(dict.fromkeys(heads))
    forms, spelt = {khmer_fold(s) for s in spellings}, {khmer_fold(w) for w in spellings.values()}
    commonest = {w for w, _ in sorted(uses.items(), key=lambda kv: (-kv[1], kv[0]))[:KHMER_VARIANT_COMMONEST]}
    context = defaultdict(dict)
    for (a, b), n in pairs.items():
        if a not in commonest:
            context[b]["<" + a] = n
        if b not in commonest:
            context[a][">" + b] = n
    norm = {}

    def cosine(a, b):
        for w in (a, b):
            if w not in norm:
                norm[w] = math.sqrt(sum(n * n for n in context[w].values()))
        if not norm[a] or not norm[b]:
            return 0
        small, large = sorted((context[a], context[b]), key=len)
        return sum(n * large.get(k, 0) for k, n in small.items()) / (norm[a] * norm[b])
    listed = set(heads)
    found = {}
    # The commonest first, so that the word one spells is no other's spelling.
    for word in heads:
        if word in forms or word in spelt or len(word) < 3:
            continue
        best = None
        for other in sorted(khmer_respellings(word) & listed):
            if other in forms or other in found or uses.get(other, 0) < KHMER_VARIANT_COMMONER * uses.get(word, 0):
                continue
            c = cosine(word, other)
            if c >= KHMER_VARIANT_CONTEXT and (best is None or c > best[0]):
                best = (c, other)
        if best:
            found[word] = best[1]
    return found


def khmer_list(sources, spelled, together, pack, spellings, size, listed=frozenset(), pieces=frozenset()):
    """
    The Khmer list from the words each source was cut into ([spelled]), each in the spelling the pack has, with the words
    the pack lacks that [listed] has (folded), without the pieces of longer words [pieces] has (folded).
    """
    # Each word in the spelling the pack has, the commoner in the texts where it has both.
    best = {}
    for word, n in sorted(together.items(), key=lambda kv: -kv[1]):
        key = khmer_fold(word)
        if key not in best or best[key] not in pack and word in pack:
            best[key] = word
    for key in list(best):
        if best[key] not in pack:
            best[key] = next((s for s in khmer_spellings(best[key]) if s in pack), best[key])
    found = []
    for (name, _, label), out in zip(sources, spelled):
        counts = defaultdict(int)
        for word, n in out.items():
            counts[best[khmer_fold(word)]] += n
        found.append((name, dict(counts), label))
    # Each other spelling is its word's form, the word written as the list has it.
    OVERRIDES["km"] = {best.get(khmer_fold(s), s): [best.get(khmer_fold(w), w)] for s, w in spellings.items()}
    KHMER_LISTED.clear()
    KHMER_LISTED.update(best[w] for w in listed if w in best)
    EXCLUDE["km"] = frequency_km.KHMER_EXCLUDE | {best[w] for w in pieces if w in best}
    text, label = build_list("km", found, size)
    lines = []
    for line in text.splitlines(keepends=True):
        if line.startswith("#") or not line.strip():
            lines.append(line)
            continue
        word, _, forms = line.rstrip("\n").partition("\t")
        forms = [f for f in forms.split(" ") if f]
        forms += [s for f in list(forms) for s in khmer_spellings(f) if s not in forms]
        lines.append(f"{word}\t{' '.join(dict.fromkeys(forms))}\n")
    return "".join(lines), label


# Burmese's everyday words come from its film and television subtitles (OPUS OpenSubtitles v2024), the written language's from
# its Wikipedia; most of the subtitles are in Zawgyi, which is left out (frequency_burmese.zawgyi_lines).
MY_SUBTITLES = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/mono/my.txt.gz"
MY_ROUNDS = 6
# Burmese Wikipedia's articles of fewer letters than this are left out: 122,000 of its 147,000 are stubs, 52,000 of them a
# bot's village tracts ("X ကျေးရွာအုပ်စု ... မြို့နယ် ... ခရိုင်၌ တည်ရှိသည်"), which put their words in the first hundred.
MY_WIKI_MIN_LETTERS = 500
# A word the pack has as a name too is a name if the subtitles use it less than this share of how often the articles do.
MY_NAME_SUBTITLES = 0.03


# A run of letters written after a title and a space (ဦး ဘဆွေ) is counted under MY_TITLED and the run: its first words are a
# name's (frequency_burmese.name_words).
MY_TITLED = "\x01"


def burmese_runs(lines):
    """
    The runs of Burmese letters of the Unicode lines of [lines], read as the reader reads them (my_normalise), how often each;
    one written after a title and a space under MY_TITLED and the run.
    """
    runs = defaultdict(int)
    for line in frequency_burmese.zawgyi_lines(lines):
        line = frequency_burmese.my_normalise(line)
        last, end = None, 0
        for match in frequency_burmese.MY_RUN.finditer(line):
            run = match.group(0)
            titled = last in frequency_burmese.TITLES and line[end:match.start()].isspace()
            runs[MY_TITLED + run if titled else run] += 1
            last, end = run, match.end()
    return runs


def burmese_wikipedia_lines():
    """
    The lines of running text of Burmese Wikipedia's articles of MY_WIKI_MIN_LETTERS letters or more: no templates, tables,
    references, links' targets or headings.
    """
    import bz2
    path = download("https://dumps.wikimedia.org/mywiki/latest/mywiki-latest-pages-articles.xml.bz2", "wikipedia-my.xml.bz2")
    if path is None:
        sys.exit("No frequency source has my")
    page, in_text = [], False
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if "<text" in line:
                in_text = True
                line = line[line.index(">", line.index("<text")) + 1:]
            if not in_text:
                continue
            end = line.find("</text>")
            page.append(line if end < 0 else line[:end])
            if end < 0:
                continue
            in_text = False
            text = "".join(page)
            page = []
            if text.lstrip().lower().startswith("#redirect") or text.lstrip().startswith("#ပြန်ညွှန်း"):
                continue
            text = html.unescape(strip_templates(WIKI_HEADING.sub(" ", text)))
            for noise in WIKI_NOISE:
                text = noise.sub(" ", text)
            text = WIKI_LINK.sub(r"\1", text)
            if sum(len(run) for run in frequency_burmese.MY_RUN.findall(text)) >= MY_WIKI_MIN_LETTERS:
                yield from text.split("\n")


def build_burmese(size):
    """
    The Burmese list, from its Wikipedia and its subtitles (MY_SUBTITLES), blended by SOURCE_WEIGHTS, their Unicode lines only:
    each run of letters cut as BurmeseParser cuts it with the my-en pack installed (never inside a syllable, by the pack's
    words and the app's own list's, files/lexicon/my.txt), into its likeliest words by the last round's ranks. Words do not
    inflect: each is its own, but for the induced creaky tone of a noun or pronoun (frequency_burmese.creaky), its form. A
    word is counted only between words, as Lao's: not next to letters no word covers, nor next to a syllable of a foreign
    word or name (frequency_burmese.FRAGMENTS), nor such a syllable itself; nor as a name's (frequency_burmese.name_words),
    nor as a piece of a longer word of the pack or of ICU's list that the cut reads as its pieces (frequency_burmese.inside).
    A word the texts use as a name's frequency_burmese.NAMED_SHARE of the times is left out, and so is one the pack has as a
    name too that the subtitles use less than MY_NAME_SUBTITLES as often as the articles (frequency_burmese.named), and one
    the pack glosses as a piece of other words; one it glosses as another's spelling is that word's (gloss_words).
    """
    normalise = frequency_burmese.my_normalise
    pack = frequency_burmese.pack_words()
    lexicon = pack | frequency_burmese.lexicon_words()
    # A noun's or pronoun's induced creaky tone (ဘုရင့်, ကမ္ဘာ့) is its form, unless the pack has it as a word of its own; and
    # a spelling of frequency_burmese.SPELLINGS is its word's.
    db = sqlite3.connect(os.path.join(DICTIONARIES, "my-en.sqlite"))
    # A word the pack glosses as a piece of words is left out, and one it glosses as another's spelling is that word's.
    spellings, pieces = frequency_burmese.gloss_words(db, pack)
    EXCLUDE["my"] = frequency_burmese.EXCLUDE | pieces
    fragments = frequency_burmese.FRAGMENTS
    creaky = {}
    for (word,) in db.execute("SELECT DISTINCT word_lc FROM entries WHERE pos IN ('noun', 'pron')"):
        form = frequency_burmese.creaky(normalise(word))
        # Not a left-out word's nor a syllable's (ယာ့, အေ့, ကေဒါ့), which would bring it back.
        if form and form not in pack and normalise(word) not in EXCLUDE["my"] | fragments:
            creaky.setdefault(form, [normalise(word)])
    creaky.update({form: [word] for form, word in frequency_burmese.SPELLINGS.items()})
    creaky.update({form: [word] for form, word in spellings.items() if form not in creaky})
    OVERRIDES["my"] = creaky
    lexicon |= set(creaky)
    verbs = {normalise(w) for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('verb', 'adj')")}
    compounds = lexicon | frequency_burmese.icu_words(
        download(frequency_burmese.ICU_DICT, f"icu-{frequency_burmese.ICU_VERSION}-burmesedict.txt"), pack)
    named_too = frequency_burmese.named(db)
    sources = [("wikipedia", burmese_runs(burmese_wikipedia_lines()), "my.wikipedia.org articles")]
    import gzip
    path = download(MY_SUBTITLES, "opus-opensubtitles-v2024-my.txt.gz")
    if path is not None:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            sources.append(("opensubtitles", burmese_runs(f), "OPUS OpenSubtitles v2024 my"))
    ranks, text, label = None, None, None
    for round_ in range(MY_ROUNDS + 1):
        segment = segmenter("my", lexicon, ranks)
        counted = {}
        found = []
        as_name = defaultdict(int)
        for name, runs, source_label in sources:
            counts = defaultdict(int)
            for key, n in runs.items():
                if key not in counted:
                    titled = key.startswith(MY_TITLED)
                    pieces = segment(key[len(MY_TITLED):] if titled else key)
                    known = [p in lexicon and p not in fragments for p in pieces]
                    names = frequency_burmese.name_words(pieces, titled, verbs)
                    lost = names | frequency_burmese.inside(pieces, compounds)
                    between = [i for i in range(len(pieces))
                               if known[i] and (i == 0 or known[i - 1]) and (i + 1 == len(pieces) or known[i + 1])]
                    counted[key] = ([pieces[i] for i in between if i not in lost], [pieces[i] for i in between if i in names])
                words, named = counted[key]
                for piece in words:
                    counts[piece] += n
                for piece in named:
                    as_name[piece] += n
            found.append((name, counts, source_label))
        totals = {name: sum(counts.values()) for name, counts, _ in found}
        share = {name: {w: c / totals[name] for w, c in counts.items()} for name, counts, _ in found}
        left_out = {w for w, c in as_name.items() if c >= frequency_burmese.NAMED_SHARE * (c + sum(
            counts.get(w, 0) for _, counts, _ in found))}
        left_out |= {w for w in named_too if share["wikipedia"].get(w, 0) and share.get("opensubtitles", {}).get(w, 0)
                     < MY_NAME_SUBTITLES * share["wikipedia"][w]}
        found = [(name, {w: c for w, c in counts.items() if w not in left_out}, source_label)
                 for name, counts, source_label in found]
        built, label = build_list("my", found, size)
        print(f"my round {round_}: {'unchanged' if built == text else 'changed'}", file=sys.stderr)
        if built == text:
            break
        text = built
        _, ranks = list_ranks(text)
    return text, label


# The reader cuts a Korean word by how common its pieces are, as the list it ships with ranks them, so
# the Korean list is built again from cuts made with the last one's ranks until they no longer change
# it, at most KOREAN_ROUNDS times.
KOREAN_ROUNDS = 6
KOREAN_LETTERS = re.compile("[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]+")


def list_heads(text):
    """The headwords of a built list, each with its rank."""
    heads, rank = {}, 0
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        rank += 1
        heads.setdefault(line.partition("\t")[0].lower(), rank)
    return heads


def list_ranks(text):
    """The words of a built list, with their forms, and each one's rank, as LexiconService gives the reader them."""
    words, ranks = set(), {}
    rank = 0
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        rank += 1
        word, _, forms = line.partition("\t")
        forms = [f for f in forms.split(" ") if f]
        key = word.lower()
        words.update(forms + [key])
        for form in forms + [key]:
            ranks.setdefault(form, rank)
    return words, ranks


# How much commoner a word must be than its beginning with any other particle to be read as a verb's form
# that ends like a particle: 가는 (가다) is far commoner than 가에, 가를; 나는 is not than 나한테. A word
# the dictionary has needs only be as common.
KOREAN_VERB_MARGIN = 3.0
KOREAN_WORD_MARGIN = 1.0
# A noun spelled as a verb's form is the verb's when it is KOREAN_CASELESS times as common alone as with
# all of KOREAN_CASES together, and the verb KOREAN_VERB_SHARE times as common as it.
KOREAN_CASES = ["이", "가", "을", "를", "의", "에", "에서", "에게", "로", "으로", "와", "과"]
KOREAN_CASELESS = 10.0
KOREAN_VERB_SHARE = 2.0


def build_korean(found, size):
    db = sqlite3.connect(os.path.join(DICTIONARIES, "ko-en.sqlite"))
    # As the reader's lexicon has them with the pack installed (Dictionary.sq's selectWords).
    pack = {w for (w,) in db.execute("SELECT word_lc FROM entries UNION SELECT form_lc FROM forms") if w and " " not in w}
    verbs = {w for (w,) in db.execute("SELECT word_lc FROM entries WHERE pos IN ('verb', 'adj')")} - {"이다"}
    lemmas = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        if lemma in verbs:
            lemmas[form].add(lemma)
    share = defaultdict(float)
    for _, counts, _ in found:
        total = sum(counts.values())
        for token, count in counts.items():
            for run in KOREAN_LETTERS.findall(token):
                share[run] += count / total / len(found)

    def first_cut(run):
        """The cut with the longest word the dictionary knows, before the list's ranks can choose among them."""
        for end in range(len(run) - 1, 0, -1):
            if run[:end] in pack:
                stacks = korean_stacks(run[end:], run[:end], pack.__contains__)
                if stacks:
                    return run[:end], stacks[0]
        return None

    # A word that may be a verb's form or a noun with a particle (가는: 가다, or 가 + 는; 나는: 나다, or 나 + 는)
    # is the verb's when it is KOREAN_VERB_MARGIN times as common as the noun with any other particle (one
    # that makes no verb's form), as a noun takes many. These are kept whole when the first list is made;
    # the list then has them as forms, by which the reader keeps them whole too. KOREAN_WHOLE and
    # KOREAN_CUT correct it word by word.
    entries = {w for (w,) in db.execute("SELECT word_lc FROM entries")}
    cuttable = {run: cut for run in share if (cut := first_cut(run))}
    with_particle = defaultdict(list)
    particles = {form for form, _, _ in KOREAN_PARTICLES}
    for run, (stem, stack) in cuttable.items():
        if len(stack) == 1 and stack[0] in particles and run not in entries:
            with_particle[stem].append((share[run], run))

    def verbal(run):
        """Whether [run] may be a verb's form: by the pack, or by Yomitan's rules past the bare stem, which any word is."""
        return bool(lemmas.get(run)) or any(
            lemma in verbs and steps and korean_stem_of(lemma, run, strict=False) for lemma, steps in korean_dictionary_forms(run, bare=False))

    def reads_as_verb(run, stem):
        # 하고 after a noun that makes a verb with 하다 is that verb's (공부하고), not "with" (친구하고).
        if run == stem + "하고" and stem + "하다" in verbs:
            return True
        if not verbal(run):
            return False
        rival = max((x for x, other in with_particle[stem] if other != run and not verbal(other)), default=0.0)
        return share[run] >= KOREAN_VERB_MARGIN * rival

    # The reader leaves a word the dictionary has whole only when the list has it, so the first cut keeps
    # whole the dictionary's words that are as common as their beginning with any other particle (바로, not
    # 바 + 로; 개인, not 개 + 인), and cuts its look-alikes (길이, "length", is mostly 길 + 이).
    def reads_as_word(run, stem):
        if run not in entries or not pos_of.get(run, set()) & WORD_POS:
            return False
        rival = max((x for x, other in with_particle[stem] if other != run and not verbal(other)), default=0.0)
        return share[run] >= KOREAN_WORD_MARGIN * rival

    pos_of = defaultdict(set)
    for word, p, senses in db.execute("SELECT word_lc, pos, senses FROM entries"):
        if not korean_fused(word, senses):
            pos_of[word].add(p)
    seeds = {run for run, (stem, _) in cuttable.items() if reads_as_verb(run, stem) or reads_as_word(run, stem)}
    # A noun of the pack spelled as a common verb's form (하자 of 하다, 보지 of 보다, 가도 of 가다, 알리고 of
    # 알리다) is the verb's when it seldom takes a case particle, which a noun takes and a verb's form never
    # does, and the verb's other forms are KOREAN_VERB_SHARE times as common as it.
    left_out = EXCLUDE.get("ko", set()) | KOREAN_CUT
    mass = defaultdict(float)
    for run, x in share.items():
        for lemma in lemmas.get(run, ()) if run not in left_out else ():
            mass[lemma] += x
    verbal_nouns = {}
    for run, x in share.items():
        kinds = pos_of.get(run, set()) & WORD_POS
        if not kinds or kinds - {"noun"}:
            continue
        readings = [v for v in korean_verb_readings(run, verbs) if mass[v] - (x if v in lemmas.get(run, ()) else 0) >= KOREAN_VERB_SHARE * x]
        cased = sum(share.get(run + p, 0.0) for p in KOREAN_CASES if korean_stacks(p, run))
        if readings and x >= KOREAN_CASELESS * cased:
            verbal_nouns[run] = max(readings, key=mass.get)
    seeds = (seeds | KOREAN_WHOLE) - KOREAN_CUT
    # The first cut is by wordfreq's ranks, whose Korean is counted in pieces: particles and nouns, few verbs.
    import wordfreq
    frequencies = wordfreq.get_frequency_dict("ko", wordlist="best")
    ranks = {w: i + 1 for i, w in enumerate(sorted(frequencies, key=lambda w: -frequencies[w]))}
    # Only the seeds are left whole by rank: wordfreq has some words with a particle as one piece (나야).
    for run in cuttable:
        ranks.pop(run, None)
    ranks.update({run: 1 for run in seeds})
    # Nor does the first cut leave whole the others the dictionary has (나야, a form of 나다 to it).
    lexicon = pack - (cuttable.keys() - seeds)
    cuts = {}
    text = label = None
    for round_ in range(KOREAN_ROUNDS + 1):
        known, rank = lexicon.__contains__, ranks.get
        changed = 0.0
        pieces = []
        for name, counts, source_label in found:
            out = defaultdict(int)
            whole = sum(counts.values())
            for token, count in counts.items():
                for run in KOREAN_LETTERS.findall(token):
                    cut = korean_pieces(run, known, rank)
                    if cuts.get(run, cut) != cut:
                        changed += count / whole
                    cuts[run] = cut
                    for piece in cut:
                        out[piece] += count
                    # The copula's 면 after a vowel (정도면) counts as 이면, for 이다; a 면 alone is the noun. Its forms that
                    # are words too (고양이 + 다, 결과 + 일) count for 이다.
                    if len(cut) > 1 and cut[-1] == KOREAN_COPULA_VOWEL_IF:
                        out[KOREAN_COPULA_VOWEL_IF] -= count
                        out["이" + KOREAN_COPULA_VOWEL_IF] += count
                    elif len(cut) > 1 and cut[-1] in KOREAN_COPULA_WORDS:
                        out[cut[-1]] -= count
                        out["이다"] += count
            pieces.append((name, dict(out), source_label))
        print(f"ko round {round_}: {changed / len(found):.2%} of words cut otherwise", file=sys.stderr)
        if round_ and changed / len(found) < 0.0005 or round_ == KOREAN_ROUNDS:
            break
        # A word left whole that the reader could cut must be in the list for the reader to leave it whole.
        whole_words = {run for run in cuttable if cuts.get(run) == [run]} - KOREAN_CUT
        text, label = build_list("ko", pieces, size, required=whole_words, verbal_nouns=verbal_nouns)
        words, ranks = list_ranks(text)
        # The words cut by hand stay out of the list (build_list leaves them out), so the reader cuts them.
        lexicon = pack | words
    return text, label


def build_list(language, found, size, required=frozenset(), verbal_nouns=None, cut=frozenset()):
    """The list from the sources' counts of the words as the reader cuts them."""
    # Each source's share of its own total, averaged; a form a source does not list counts as 0 there.
    freq = defaultdict(float)
    for name, counts, _ in found:
        total = sum(counts.values())
        if language in SOURCE_WEIGHTS:
            # Or by SOURCE_WEIGHTS, made to add up to 1 over the sources found.
            part = SOURCE_WEIGHTS[language][name] / sum(SOURCE_WEIGHTS[language][n] for n, _, _ in found)
            if name in SOURCE_ROOTED.get(language, ()):
                counts = {w: c ** 0.5 for w, c in counts.items()}
                total = sum(counts.values())
            for w, c in counts.items():
                freq[normalise(language, w)] += c / total * part
            continue
        for w, c in counts.items():
            freq[normalise(language, w)] += c / total / len(found)
    if language == "ms":
        # Malay written in Jawi, which the app does not read as Malay.
        for w in [w for w in freq if JAWI_LETTERS.search(w)]:
            del freq[w]
    if language in ("ro", "ka", "ms"):
        # The reader cuts Romanian at hyphens (s-a is s + a, dintr-o is dintr + o), and Georgian (ერთ-ერთი is ერთ + ერთი), and so is each count.
        # So it does Malay's (kanak-kanak is kanak + kanak, rumah-rumahnya is rumah + rumahnya).
        for w in [w for w in freq if "-" in w]:
            share = freq.pop(w)
            for i, piece in enumerate(w.split("-")):
                # The case ending written after a number or abbreviation (2020-ში, აშშ-ის, კმ²-ია) is no word of the text.
                if piece and not (language == "ka" and i and piece in GEORGIAN_HYPHEN_ENDINGS):
                    freq[piece] += share
    if language == "hi":
        for w in [w for w in freq if not HINDI_LETTERS.fullmatch(w)]:
            del freq[w]
    if language == "ur":
        for w in [w for w in freq if not frequency_urdu.LETTERS.fullmatch(w)]:
            del freq[w]
    if language == "pa":
        # Punjabi words in Gurmukhi letters alone: its Shahmukhi, English and digits are no words of the list.
        for w in [w for w in freq if not PUNJABI_LETTERS.fullmatch(w)]:
            del freq[w]
    if language == "ps":
        for w in [w for w in freq if not frequency_pashto.LETTERS.fullmatch(w)]:
            del freq[w]
    if language == "mn":
        # Leipzig counts a set phrase (Засгийн газар, уур амьсгал) besides its words, which the reader reads one by one.
        for w in [w for w in freq if " " in w]:
            del freq[w]
    label = " + ".join(f"{label} ({SOURCE_LICENCES.get((language, name), SOURCE_LICENCES[name])})" for name, _, label in found)
    if language == "mt":
        # And the Maltese words and forms made for the pack (frequency_maltese).
        frequency_maltese.SEEN = dict(freq)
    if language == "kk":
        # The Kazakh paradigms are made for the forms the counts have (frequency_kazakh).
        frequency_kazakh.SEEN = set(freq)
    if language == "uz":
        # And the Uzbek ones, whose counts also settle which verbs are folded into others (frequency_uzbek).
        frequency_uzbek.SEEN = freq
    if language == "lv":
        # And the Latvian forms made for the words, whose counts also settle which verbs are made (frequency_latvian).
        frequency_latvian.SEEN = set(freq)
        frequency_latvian.COUNTS = freq
    if language == "ur":
        # The Urdu rules read how the news and Wikipedia sentences use each word (frequency_urdu.read_usage).
        frequency_urdu.SENTENCES = [
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            for corpus in FALLBACKS["ur"]["leipzig"]]
    pos, lemmas, common, outdated = load_dictionary(language)
    overrides = OVERRIDES.get(language, {})
    excluded = EXCLUDE.get(language, set())
    if language == "be":
        frequency_belarusian.mend(freq, pos, lemmas, common, DICTIONARIES, overrides, excluded, FALLBACKS["be"]["leipzig"])
    verbal_nouns = verbal_nouns or {}
    if language == "haw":
        overrides, excluded = hawaiian_words(freq, pos, lemmas, common, overrides, excluded)
    if language == "ko":
        # Listed, a word cut by hand would be left whole by the reader.
        excluded = excluded | KOREAN_CUT
    # So would the words the counts were cut from ([cut]: والعالم, and وفي, a word of the dictionary too).
    excluded = excluded | cut
    vietnamese_words, vietnamese_spelled = vietnamese_syllables(freq, pos, VIETNAMESE_COMPOUNDS) if language == "vi" else (set(), {})

    # The words simplemma found for forms the dictionary lacks, as they are written.
    guessed = {}
    lemmatizer = simplemma_for(language)

    # Croatian verbs whose forms the dictionary names but which it has no entry for (vraćati of vraća): words, as the
    # aspect partner the dictionary files them under (vratiti) is another. So are those it gives only as a partner's
    # form (pokušavati of pokušati), which simplemma finds for their forms.
    croatian_verbs = set()
    if language in ("hr", "bs"):
        named = {l for of in lemmas.values() for l in of if l.endswith("ti") and l not in pos}
        # Not a verb's imperative or present in -ti (vrati of vratiti, šuti of šutjeti, vrišti of vrištati).
        partners = {f for f in freq if f.endswith("ti") and f not in pos and lemmas.get(f)
                    and all(l.endswith(("ti", "ći")) and "verb" in pos.get(l, set()) and not l.startswith(f[:-1]) for l in lemmas[f])}
        for verb in named | partners:
            if verb not in excluded and verb not in overrides and len(verb) > 3:
                croatian_verbs.add(verb)
                guessed.setdefault(verb, verb)

    # How common a Korean word is with its forms that are no other word's: a verb's dictionary form is
    # rare in text, so a form of several verbs (가는, of 가다 and 갈다) is shared by this. So is an Azerbaijani one: a verb's
    # -maq/-mək is rare beside its present (gəlir "comes", spelled as gəlir "income").
    mass = {}

    def weight(word):
        if language not in ("ko", "az", "uz"):
            return count(word)
        if not mass:
            for form, share in freq.items():
                mass[form] = mass.get(form, 0) + share
                # A word left out (the name 김) is no verb's form, and a verb left out (긷다) shares no form; nor is
                # a form sent elsewhere by hand or as a particle (겁니다 of 거, not 걸다; 든 of 뭐든, not 들다).
                of = set(overrides[form] if form in overrides else [] if language == "ko" and form in KOREAN_OWN | KOREAN_COPULA_FORMS
                         else lemmas.get(form, [])) - {form} - excluded
                if len(of) == 1 and not is_word(form) and form not in excluded:
                    lemma = of.pop()
                    mass[lemma] = mass.get(lemma, 0) + share
        return mass.get(word, 0)

    def guess(form):
        """simplemma's word for a form the dictionary does not have, or None for a name or an unknown form."""
        if language == "ko":
            return korean_guess(form)
        # simplemma takes Arabic words for others of their root (انت for آن); the Arabic list knows its forms itself.
        if language in ("ar", "fa"):
            return None
        nominal = lithuanian_nominal(form) if language == "lt" and not form.endswith(("ti", "tis")) else None
        if lemmatizer is None or len(form) < 2 or not is_wordlike(form) or not lemmatizer.is_known(form):
            return nominal
        # Web text in every language is full of English, and simplemma knows English loanwords.
        if language != "en" and english_share(form) >= freq.get(form, 0):
            return None
        lemma = lemmatizer.lemmatize(form)
        key = lower(language, lemma)
        # simplemma strips a Georgian verb's preverb (მოიცავს to იცავს, წარმოადგენს to ადგენს), which makes another verb of it,
        # and makes up words (იყენებაა of გამოიყენება): the verb is the preverb's, with the form it is written in.
        if language == "ka" and georgian_preverb(form) != georgian_preverb(key):
            whole = georgian_preverb(form) + key[len(georgian_preverb(key)):]
            key = lemma = whole if freq.get(whole) else form
            guessed.setdefault(key, lemma)
            return key
        # simplemma gives a Bulgarian reflexive verb's forms as the pronoun (нуждаеш of се).
        if language == "bg" and key in ("се", "си") and form != key:
            return None
        # A Lithuanian noun's or adjective's case form the pack lacks (merginos, kariai, žaidėjai) is its word's, by the
        # regular endings, where simplemma makes up a word for it (mergintis, karė, žaidėja) or names a rarer one; and a word
        # simplemma makes up that neither the pack nor text has (aplinkti, susyti, vaikinti) is none.
        if language == "lt":
            # An infinitive is no other kind of word's form (užimti, not užimtas; patirti, not patirtis).
            if key != form and form.endswith(("ti", "tis")) and pos.get(key, set()) & {"noun", "adj"} and "verb" not in pos[key]:
                guessed.setdefault(form, form)
                return form
            if nominal and (key not in pos or count(nominal) > count(key)):
                return nominal
            if key not in pos and not count(key) and key not in overrides:
                return None
        if language == "et" and not pos.get(key) and key not in overrides:
            verb = estonian_participle_verb(key)
            if verb:
                if not pos.get(verb):
                    guessed.setdefault(verb, verb)
                return verb
        if (lemma != key and language not in CAPITALISED_NOUNS) or (key in pos and key not in common) or key in excluded:
            return None
        # simplemma gives a negated Slovak verb as a word of its own (neurobil of neurobiť).
        if language == "sk" and slovak_positive(key):
            return slovak_positive(key)
        guessed.setdefault(key, lemma)
        return key

    def cornish_unknown(form):
        """
        The word a Cornish form the pack lacks is (frequency_cornish): the pack's form it mutates or respells, the
        commonest; else itself, when the articles write it in lower case, often enough, and English not more.
        """
        written = CORNISH_COUNT.get(form, 0)
        if len(form) < 2 or not is_wordlike(form) or CORNISH_LOWER.get(form, 0) < frequency_cornish.OWN_LOWER * written:
            return {}
        if len(form) > 2:
            found = [c for c in frequency_cornish.candidates(form) if (c in lemmas or c in pos) and c not in excluded
                     and (is_word(c) or any(is_word(l) for l in lemmas.get(c, ())))]
            if found:
                return {max(found, key=lambda c: (count(c), c)): 1.0}
            found = [(tier, -count(c), c) for c, kind, tier in frequency_cornish.inflected(form)
                     if kind in pos.get(c, ()) and is_word(c) and c not in excluded]
            if found:
                return {min(found)[2]: 1.0}
        if written < frequency_cornish.OWN_COUNT or len(form) < frequency_cornish.OWN_LETTERS or (
                english_share(form) >= frequency_cornish.OWN_ENGLISH * freq.get(form, 0)):
            return {}
        guessed.setdefault(form, form)
        return {form: 1.0}

    def tagalog_pack_word(word):
        """Whether a Tagalog word is a word of the pack (as is_word, but not counting simplemma's or tagalog_verb's)."""
        return bool(pos.get(word, set()) & WORD_POS) and word in common and word not in excluded and len(word) > 1

    def tagalog_linked(form):
        """
        The words a Tagalog form is with the linker joined to them (isang of isa, kanyang of kanya, ating of atin, taong
        of tao and taon), with their shares, or None: the word before -ng after a vowel, or before -g after n, that is
        a word or a form, shared by how common each is. A form the pack has as a word is linked only if it is glossed
        as a ligatured form (or is in TAGALOG_LINKER_FORMS); an aspect form (magiging) is its verb's.
        """
        if not form.endswith("ng") or len(form) < 4 or form in TAGALOG_LINKER_OWN or form in TAGALOG_ASPECTS:
            return None
        if tagalog_pack_word(form) and form not in TAGALOG_LIGATURED and form not in TAGALOG_LINKER_FORMS:
            return None
        if english_share(form) >= count(form):
            return None
        bases = [form[:-1]] + ([form[:-2]] if form[-3] in TAGALOG_VOWELS else [])
        # A base that is a word or form only by its affixes or simplemma is taken only for a form that is nothing else: a
        # verb's form in -ng (tumutulong of tumulong) is no tumutulo + ng.
        unknown = not tagalog_pack_word(form) and not lemmas.get(form) and not tagalog_verb(form)
        bases = [b for b in bases if b not in excluded and (tagalog_pack_word(b) or lemmas.get(b) or unknown and targets_of(b))]
        if not bases:
            return None
        # Not a base a tenth as common as the other (ati, not of ating; isan, not of isang).
        weights = {b: count(b) or 1e-12 for b in bases}
        weights = {b: w for b, w in weights.items() if w >= TAGALOG_LINKER_SHARE * max(weights.values())}
        return {b: w / sum(weights.values()) for b, w in weights.items()}

    tagalog_verbs = {}

    def tagalog_verb(form):
        """
        The verb a Tagalog form the pack lacks is, by tagalog_paradigms, or None: of a root that is a word of the pack,
        by an affix whose infinitive texts write (or the pack has) and whose forms are commonest in all. The infinitive
        is the pack's word or form where it has it, and else a word of its own.
        """
        if not tagalog_verbs:
            tagalog_verbs[None] = None
            found = defaultdict(list)
            roots = [w for w in pos if tagalog_pack_word(w) and pos[w] & TAGALOG_ROOT_KINDS and len(w) > 2 and w.isalpha()]
            for root in sorted(roots):
                for order, (infinitives, aspects, fallback) in enumerate(tagalog_paradigms(root)):
                    known = [i for i in infinitives if tagalog_pack_word(i) or lemmas.get(i)]
                    group = [f for f in dict.fromkeys(infinitives + aspects)
                             if count(f) and not tagalog_pack_word(f) and not lemmas.get(f) and f not in excluded]
                    mass = sum(count(f) for f in group)
                    written = [i for i in infinitives if count(i) >= TAGALOG_INFINITIVE_SHARE * mass and i not in pos and i not in excluded]
                    if not known and not written and not fallback:
                        continue
                    head = known[0] if known else max(written, key=count) if written else fallback
                    for f in group:
                        found[f].append((mass, -order, head))
            for f, heads in found.items():
                tagalog_verbs[f] = max(heads)[2]
            # An infinitive texts write is its own verb's.
            for head in set(tagalog_verbs.values()):
                if head in tagalog_verbs:
                    tagalog_verbs[head] = head
        if english_share(form) >= count(form):
            return None
        return tagalog_verbs.get(form)

    def estonian_participle_verb(word):
        """The verb an Estonian participle simplemma gives as a noun (lõppenu, relvastatu) is a form of, or None; a
        caritive adjective in -tu (kasutu, abitu, võimatu) is a word."""
        if word in ESTONIAN_CARITIVES:
            return None
        if word in ESTONIAN_PARTICIPLE_ADJECTIVES:
            return word + "d"
        if word in ESTONIAN_PARTICIPLE_VERBS:
            verb = ESTONIAN_PARTICIPLE_VERBS[word]
        elif word.endswith(("nu", "tu", "du")) and not word.endswith(("matu", "mata")) and len(word) > 4:
            verb = word[:-2] + "ma"
        else:
            return None
        if verb in excluded:
            return None
        if "verb" in pos.get(verb, set()) and verb in common:
            return verb
        if not pos.get(verb) and lemmatizer.is_known(verb) and lower(language, lemmatizer.lemmatize(verb)) == verb:
            return verb
        return None

    def lithuanian_nominal(form):
        """The commonest noun or adjective of the pack a Lithuanian form is a regular case form of, or None."""
        found = []
        for ending, bases in LITHUANIAN_CASE_ENDINGS:
            if not form.endswith(ending) or len(form) - len(ending) < 2:
                continue
            stem = form[:-len(ending)]
            stems = {stem}
            if ending.startswith("i") or ending in ("ių",):
                stems |= {stem[:-1] + "t"} if stem.endswith("č") else set()
                stems |= {stem[:-2] + "d"} if stem.endswith("dž") else set()
            for st in stems:
                for base in bases:
                    word = st + base
                    if word != form and word in common and pos.get(word, set()) & {"noun", "adj"} and word not in excluded and (
                            word not in LITHUANIAN_ADDED or count(word) >= LITHUANIAN_ADDED_SHARE * count(form)):
                        found.append(word)
        return max(found, key=count) if found else None

    def lithuanian_nominal_base(form):
        """The word of no pack a Lithuanian case form the packs lack is a regular form of (vietinių of vietinis), or None."""
        found = []
        for ending, bases in LITHUANIAN_CASE_ENDINGS:
            stem = form[:-len(ending)]
            if form.endswith(ending) and len(stem) >= 2:
                stems = [stem] + ([stem[:-1] + "t"] if stem.endswith("č") else []) + ([stem[:-2] + "d"] if stem.endswith("dž") else [])
                found += [st + base for st in stems for base in bases if st + base != form and st + base in lithuanian_bases
                          and not (st + base).endswith(("ti", "tis"))]
        return max(found, key=count) if found else None

    def lithuanian_case_of(form, word):
        """Whether a Lithuanian form is a regular case form of a noun or adjective (tėčio, tėti of tėtis)."""
        for ending, bases in LITHUANIAN_CASE_ENDINGS:
            stem = form[:-len(ending)]
            if form.endswith(ending) and len(stem) >= 2:
                stems = [stem] + ([stem[:-1] + "t"] if stem.endswith("č") else []) + ([stem[:-2] + "d"] if stem.endswith("dž") else [])
                if any(st + base == word for st in stems for base in bases):
                    return True
        return False

    def lithuanian_is_verb(word):
        """Whether a word is a Lithuanian verb of a pack, or an infinitive the counts have that no pack files elsewhere."""
        if word in excluded or not word.endswith(("ti", "tis")):
            return False
        if pos.get(word):
            # The other packs' verbs only where the news write them (not the Russian pack's akti, roti, bukti).
            return "verb" in pos[word] and word in common and (
                word not in LITHUANIAN_ADDED or lithuanian_case().get(word, (0, 0))[0] >= LITHUANIAN_BASE_COUNT)
        if not count(word) or any(not word_is_verb_form(l) for l in lemmas.get(word, ())):
            return False
        # Not a spelling without the letters with marks (buti, padeti of būti, padėti), as text without them has: the news
        # write it, or no such letter would make it a commoner word.
        low, total = lithuanian_case().get(word, (0, 0))
        if 2 * low < total or low < LITHUANIAN_BASE_COUNT and (count(word) < LITHUANIAN_UNSEEN_VERB or any(
                v in common or count(v) >= count(word) for v in lithuanian_marked(word))):
            return False
        # A verb's future and imperative are written too (pamirš, pamiršiu, pamiršk; lieps, liepk), as an adjective's plural
        # spelled like an infinitive is not (kiti, of kitas; tėti, tėtis's vocative).
        stem = word[:-3] if word.endswith("tis") else word[:-2]
        if stem[-1:] in ("s", "š", "z", "ž"):
            finite = [stem, stem + "iu", stem + "ime", stem + "k"]
        else:
            finite = [stem + "s", stem + "siu", stem + "sime", stem + "k", stem + "site"]
        if word.endswith("tis"):
            finite = [f + ("is" if f.endswith(("k", "s")) else "uosi" if f.endswith("iu") else "s") for f in finite]
        attested = [count(f) for f in finite if count(f)]
        return len(attested) >= 2 and sum(attested) >= LITHUANIAN_FINITE_SHARE * count(word)

    def word_is_verb_form(lemma):
        return lemma.endswith(("ti", "tis")) or "verb" in pos.get(lemma, set())

    def lithuanian_infinitives_of(form):
        """The infinitives a Lithuanian form may be of by its endings, its reflexive endings too (tikimasi of tikėtis)."""
        out = list(lithuanian_infinitives(form))
        for ending, plain in LITHUANIAN_REFLEXIVE:
            if form.endswith(ending) and len(form) - len(ending) >= 2:
                out += [v + "s" for v in lithuanian_infinitives(form[:-len(ending)] + plain)]
        # A nasal stem before -sti (kenčia, skundžia of kęsti, skųsti), and -n- before k or g in the present (tinka of tikti).
        for verb in list(out):
            for stem_end, plain in (("ensti", "ęsti"), ("insti", "įsti"), ("unsti", "ųsti"), ("ansti", "ąsti")):
                if verb.endswith(stem_end) or verb.endswith(stem_end + "s"):
                    out.append(verb.replace(stem_end, plain))
                    out.append(verb.replace(stem_end, stem_end[0] + "sti"))
            for infix in ("nkti", "ngti"):
                if verb.endswith(infix) or verb.endswith(infix + "s"):
                    out.append(verb.replace(infix, infix[1:]))
        return out

    def lithuanian_verb(form):
        """The commonest verb a Lithuanian form the packs lack is a form of, by its endings, or None."""
        cases = LITHUANIAN_NOUN_CASES.get(form[-1:], ())
        # Not a passive participle's feminine, which declines so too (vykdoma, grąžinta of vykdyti, grąžinti).
        if form.endswith("ma") or form.endswith("ta") and count(form[:-1] + "i") >= count(form):
            cases = ()
        if cases and sum(count(form[:-1] + c) for c in cases) >= LITHUANIAN_NOUN_SHARE * count(form):
            return None
        found = [v for v in dict.fromkeys(lithuanian_infinitives_of(form)) if v != form and count(v) and lithuanian_is_verb(v)]
        return max(found, key=lambda v: (v in common, count(v))) if found else None

    def lithuanian_only_verbs(targets):
        return bool(targets) and all(lithuanian_is_verb(t) or "verb" in pos.get(t, set()) for t in targets)

    def lithuanian_guess(form):
        """
        The words a Lithuanian form neither pack has goes to: a negated verb form the positive's (nereikia, nebegaliu,
        nesijaudink), a clipped infinitive the infinitive's (pasakyt, daryt), a case form its word's, an adverb its
        adjective's (aktyviai of aktyvus), simplemma's word where the endings allow it (not vėliau of velti), a verb form
        its verb's (liepė, pamiršau, sakoma, tikimasi), a case form a word of no pack's (vietinių of vietinis), and the form
        itself if the news write it in lower case (netoli, nepaisant, šįkart).
        """
        # A negated adjective or participle the packs or simplemma know (netikėta of netikėtas, nemokamų of nemokamas) is a
        # word of its own, as the pack's nesvarbus and nemažas are: only verb forms go to the positive verb.
        if form.startswith("ne"):
            negated = lithuanian_nominal(form) or guess(form)
            # Not a rare one spelled like a verb's form (negausus of negausi, gauti's future).
            if negated and negated != form and negated.startswith("ne") and not negated.endswith(("ti", "tis")) and (
                    count(negated) >= LITHUANIAN_PARTICIPLE_SHARE * count(form)):
                guessed.setdefault(negated, negated)
                return {negated: 1.0}
        for prefix in ("nebe", "ne"):
            rest = form[len(prefix):]
            if not form.startswith(prefix) or len(rest) < 3:
                continue
            if rest.startswith("si") and len(rest) > 4:
                verbs = [v + "s" for v in lithuanian_infinitives(rest[2:]) if lithuanian_is_verb(v + "s")]
                if verbs:
                    verb = max(verbs, key=count)
                    guessed.setdefault(verb, verb)
                    return {verb: 1.0}
            targets = targets_of(rest)
            if lithuanian_only_verbs(targets):
                return dict(targets)
        if form.endswith("t") and len(form) > 3:
            targets = targets_of(form + "i")
            if lithuanian_only_verbs(targets):
                return dict(targets)
        # An infinitive is its verb, though spelled as a participle's plural (paskelbti, pripažinti, not paskelbtas's).
        if form.endswith(("ti", "tis")) and lithuanian_is_verb(form):
            guessed.setdefault(form, form)
            return {form: 1.0}
        # A case form's word (guess weighs it against simplemma's: laimi is laimėti's, not laimas's; bandai bandyti's).
        nominal = lithuanian_nominal(form)
        # An adverb the packs lack is its adjective's (aktyviai of aktyvus, atvirai of atviras), as the pack files ramiai; a
        # feminine dative is its noun's (veiklai of veikla, not veiklus).
        for ending, adjectives in (("iai", ("us", "is")), ("ai", ("as", "us"))):
            stem = form[:-len(ending)]
            if not nominal and form.endswith(ending) and len(stem) > 2:
                found = [stem + a for a in adjectives if "adj" in pos.get(stem + a, set()) and stem + a in common
                         or stem + a in lithuanian_bases]
                if found:
                    adjective = max(found, key=count)
                    guessed.setdefault(adjective, adjective)
                    return {adjective: 1.0}
        word = guess(form)
        # guess does not weigh it for a form in -ti (kieti is kietas's, not simplemma's kietis).
        if nominal and (word is None or word not in pos and count(nominal) > count(word)):
            return {nominal: 1.0}
        # simplemma's form for itself is a word, unless it is a verb's form by its endings (trūko of trūkti), the verb not much
        # rarer than it (vis is no form of viti).
        if word == form and form not in pos:
            verb = lithuanian_verb(form)
            # Or a case form of a word of no pack (tėčio of tėtis), unless it may be a dictionary form (būtinas, atsargus).
            base = lithuanian_nominal_base(form) if not form.endswith(LITHUANIAN_HEADS) else None
            # A case form of the pack's words is theirs (paprasti, plati of paprastas, platus) unless the verb is the commoner.
            if nominal and (not verb or count(nominal) >= count(verb)):
                verb = None
            word = verb if verb and count(verb) >= LITHUANIAN_PARTICIPLE_SHARE * count(form) else nominal or base or form
            guessed.setdefault(word, word)
        if word and word not in pos:
            if word.endswith(("ti", "tis")) and (word.endswith("ti") or lithuanian_is_verb(word)):
                # simplemma's verb of no pack for a form its endings cannot be of: the verb the endings give (privertė of
                # priversti, not priverti), none for a case form (atliekų of atlikti), else simplemma's, as the endings do
                # not know every verb's stems (prasideda of prasidėti, ėmėsi of imtis). Where they can be of it, a commoner
                # verb of the packs they give too (palies of paliesti, not palieti). A noun in -tis keeps its forms (tėtį).
                fits = word in lithuanian_infinitives_of(form) or lithuanian_case_of(form, word)
                verb = lithuanian_verb(form)
                if verb and (not fits or verb in common and count(verb) > count(word)):
                    word = verb
                elif not fits and form.endswith(LITHUANIAN_OBLIQUE):
                    word = None
            elif word.endswith(("tas", "us", "ęs", "mas", "antis", "intis", "damas")):
                # A participle simplemma gives as the word (pamirštas, verkus, paveikus, patyrus) is its verb's form.
                verb = lithuanian_verb(word)
                word = verb if verb and count(verb) >= LITHUANIAN_PARTICIPLE_SHARE * count(word) else word
                guessed.setdefault(word, word)
        if word:
            return {word: 1.0}
        verb = lithuanian_verb(form)
        if verb:
            guessed.setdefault(verb, verb)
            return {verb: 1.0}
        base = lithuanian_nominal_base(form)
        if base:
            guessed.setdefault(base, base)
            return {base: 1.0}
        if form in lithuanian_own:
            guessed.setdefault(form, form)
            return {form: 1.0}
        return {}

    def slovak_positive(word):
        """
        The verb a negated Slovak verb (neurobiť, netrápiť) is the form of, as the dictionary or simplemma knows the verb,
        or None: for other words, and for the verbs that mean more than "not" (nenávidieť, neznášať).
        """
        positive = word[2:]
        if not word.startswith("ne") or not word.endswith("ť") or word in SLOVAK_NEGATIVE_VERBS or positive in excluded:
            return None
        if "verb" in pos.get(positive, set()) and positive in common:
            return positive
        if not pos.get(positive) and lemmatizer and lemmatizer.is_known(positive) and lemmatizer.lemmatize(positive) == positive:
            guessed.setdefault(positive, positive)
            return positive
        return None

    croatian_glosses = {}

    def croatian_gloss(word):
        """The English glosses of a Croatian entry, cut at commas, without what brackets add."""
        if word not in croatian_glosses:
            db = sqlite3.connect(os.path.join(DICTIONARIES, f"{DICTIONARY_SOURCES.get(language, language)}-en.sqlite"))
            items = set()
            for (senses,) in db.execute("SELECT senses FROM entries WHERE word_lc = ?", (word,)):
                for sense in json.loads(senses):
                    for gloss in sense.get("glosses", []):
                        items.update(i.strip() for i in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", gloss.lower())) if i.strip())
            db.close()
            croatian_glosses[word] = items
        return croatian_glosses[word]

    def croatian_ijekavian(word):
        """
        The ijekavian word a Croatian entry is the ekavian (Serbian) spelling of, as the dictionary has both with a
        gloss in common (cijena of cena, pjevati of pevati, prijevod of prevod), or None.
        """
        for i in (i for i, c in enumerate(word) if c == "e"):
            for jat in ("je", "ije"):
                twin = word[:i] + jat + word[i + 1:]
                # Bosnian subtitles are half ekavian, so there an ijekavian twin need only be a fourth as common.
                if is_word(twin) and count(twin) >= count(word) * (0.25 if language == "bs" else 1) and pos[word] & pos[twin] & WORD_POS and croatian_gloss(word) & croatian_gloss(twin):
                    return twin
        return None

    def croatian_infinitive(word):
        """Whether a Croatian word is a verb's infinitive: a word of its own, never another verb's form."""
        return word.endswith(("ti", "ći")) and len(word) > 3 and ("verb" in pos.get(word, set()) or word in croatian_verbs) and is_word(word)

    def croatian_variant(verb, other):
        """Whether two Croatian verbs are one spelled two ways (stići and stignuti, dići and dignuti)."""
        stem = lambda v: re.sub(r"(gnuti|knuti|nuti|ći)$", "", v)  # noqa: E731
        return verb != other and stem(verb) == stem(other)

    reu = {}

    def korean_guess(form):
        """The verb or adjective a Korean form the dictionary lacks inflects, by Yomitan's rules: the nearest, then the commonest."""
        if not reu:
            reu.update(korean_reu_doubling(lemmas))
        # The polite 요 after a word (사람요, 다시요), before the rules take it for a verb's (살다, 달다); but 되요, 돼요
        # misspelt, is of 되다, a verb commoner than the word 되 that its stem spells.
        base = form[:-1]
        if form.endswith(KOREAN_POLITE) and is_word(base) and not (
                is_word(base + "다") and pos[base + "다"] & {"verb", "adj"} and weight(base + "다") >= weight(base)):
            return base
        humble = korean_humble_verb(form, lambda verb: is_word(verb) and pos[verb] & {"verb", "adj"})
        if humble:
            return humble
        # A verb whose forms begin like a shorter verb's (모셨는데 of 모시다, not 몰다; 달았고 of 달다, not 닫다).
        stems = [verb for verb, beginnings in KOREAN_STEMS.items() if form.startswith(beginnings) and is_word(verb)]
        if stems:
            return stems[0]
        found = [(steps, -weight(lemma), lemma) for lemma, steps in korean_dictionary_forms(form)
                 if korean_stem_of(lemma, form) and korean_reu_fits(lemma, form, reu) and pos.get(lemma, set()) & {"verb", "adj"}
                 and lemma in common and lemma not in excluded]
        # Failing that, a verb a tenth as common whose stem the form is with a plain ending (길게 of 길다, 쉽지 of 쉽다).
        # A verb in 하다 is no look-alike when the form spells its 하 out (확보했습니다 of 확보하다).
        found = [f for f in found if -f[1] >= count(form)] or [
            f for f in found if -KOREAN_LOOKALIKE * f[1] >= count(form) and any(form == f[2][:-1] + e for e in KOREAN_PLAIN_ENDINGS)
            or f[2].endswith("하다") and form[len(f[2]) - 2:len(f[2]) - 1] in KOREAN_HADA]
        if not found:
            # A verb of a noun and 하다, 되다, 시키다 or 당하다 the pack lacks is the noun's (출시했어요, 출시됐어요 of 출시), as
            # one it has may be (운동하다).
            for lemma, _ in [(form, 0)] + korean_dictionary_forms(form):
                noun = korean_light_noun(lemma, form)
                if noun and lemma not in pos and lemma not in KOREAN_APART and is_word(noun) and "noun" in pos[noun]:
                    return noun
            # A verb in 지다 "become" the pack lacks is its verb's (자연스러워졌어요 of 자연스럽다, 빨라졌고 of 빠르다), or
            # that verb's own in 지다 as the pack spells it (이뤄졌다 of 이루어지다).
            for lemma, _ in korean_dictionary_forms(form):
                stem = korean_become_stem(lemma)
                verb = stem and not is_word(lemma) and korean_guess(stem)
                if verb:
                    return next((v for v in korean_become_verbs(verb) if is_word(v)), verb)
            # Spoken endings the rules lack: 있잖아 "you know, there is" of 있다.
            stem = next((form[:-len(ending)] for ending in KOREAN_SPOKEN_ENDINGS if form.endswith(ending) and len(form) > len(ending)), None)
            if stem and stem + "다" in common and pos.get(stem + "다", set()) & {"verb", "adj"}:
                return stem + "다"
            # After a verb's form in 다 without it (했잖아요 of 했다, 하다's).
            if stem and len(stem) > 1:
                verb = korean_guess(stem + "다")
                if verb:
                    return verb
            # The polite 요 after an ending the rules know without it (같네요, 있나요, 할게요).
            if form.endswith(KOREAN_POLITE) and len(form) > 2:
                base = form[:-1]
                verbs = [l for l in lemmas.get(base, []) if pos.get(l, set()) & {"verb", "adj"} and l in common]
                return max(verbs, key=weight) if verbs else korean_guess(base)
        return min(found)[2] if found else None

    def is_word(w):
        if language == "vi":
            return w in vietnamese_words and w not in excluded
        # Chinese and Japanese text quotes Latin words, and Wikipedia's leaves markup; the dictionaries have some.
        if language in CJK and not any(is_cjk(c) for c in w):
            return False
        if w in guessed and w not in pos:
            return True
        # The Arabic clitics are words of the reader's, and so are the words read whole by hand (الله, a name to the dictionary).
        if language == "ar" and (w in ARABIC_CLITICS or w in ARABIC_WHOLE and w in pos and w not in excluded):
            return True
        if language == "he" and w in HEBREW_CLITICS:
            return True
        # The dictionary files a Chinese character under "character", not as a word; one that wordfreq
        # counts on its own, as jieba cuts text, is a word (的, 是, 吃).
        if language in ("zh", "yue") and len(w) == 1 and "character" in pos.get(w, set()):
            return w not in excluded
        # Korean counts with counters, words of their own (세 마리, three animals).
        kinds = pos.get(w, set()) & (WORD_POS | ({"counter"} if language == "ko" else ARMENIAN_POS if language == "hy" else set()))
        if not kinds or w not in common or w in excluded:
            return False
        # Korean has words written with Chinese characters too (眞짜 for 진짜), which texts write in Hangul.
        if language == "ko" and not KOREAN_LETTERS.fullmatch(w):
            return False
        # Single letters are kept only as the little words they can be ("a", "e", "o"; Mongolian's particle л); a Khmer
        # independent vowel can be any word (ឮ "to hear", ឪ "father"), as the reader reads it, but not a Khmer consonant alone.
        if language == "km" and len(w) == 1:
            return not "\u1780" <= w <= "\u17a2"
        # A Burmese letter alone is a syllable, and so a word of any kind: မ "not", ရ "to get", လ "moon, month".
        if language == "my":
            return True
        return len(w) > 1 or language in ("ja", "ko") or bool(kinds & {"prep", "conj", "article", "pron", "det"}) or (
            language == "mn" and "particle" in kinds)

    yiddish_spelled = {}
    if language == "yi":
        # The forms the pack's table lacks: plurals, participles, a verb's present, an adjective's endings (frequency_yiddish).
        added, yiddish_spelled = frequency_yiddish.forms(freq, pos, lemmas, is_word, overrides, excluded, yiddish_unpointed,
                                                          os.path.join(DICTIONARIES, "wty", "wty-yi-en.zip"),
                                                          lambda w: normalise(language, w))
        for form, word in added.items():
            lemmas[form] = [word]
        overrides = {**yiddish_spellings(freq, overrides, is_word, lemmas, yiddish_spelled), **overrides}

    try:
        from wordfreq import word_frequency
    except ImportError:
        word_frequency = None

    def count(word):
        """
        How common a word's own spelling is; wordfreq has German ß words under ss ("heissen"), and
        Chinese under its simplified spelling, which it finds for a traditional one (我們 as 我们).
        """
        if language in ("zh", "yue") and word not in freq and word_frequency:
            return word_frequency(word, "zh")
        return freq.get(word, 0) or (freq.get(word.replace("ß", "ss"), 0) if language == "de" else 0)

    def spellings(form):
        """The form and, in German, its current spellings with ß: wordfreq writes "aß" and "Ass" alike as "ass"."""
        if language != "de":
            return [form]
        # A ß spelling the dictionary files as another spelling of the form ("Obergeschoß") adds nothing.
        return [form] + [v for v in eszett_spellings(form) if v not in outdated and form not in lemmas.get(v, [])]

    # The words arabic_moved sent to another, whose other spellings (تقرا, اعرف) follow them.
    moved = set()

    def arabic_moved(form, others):
        """
        The words an Arabic word of the dictionary is a form of after all, with their shares, or None: as the reader reads
        it, it is that word inflected, however common (ARABIC_MINE_SHARE and the rest say how sure each rule must be).
        """
        own = count(form)
        if not own:
            return None
        # "My X" spelled as the adjective of X (يومي "daily" and "my day", هاتفي): the two share its count, X for as much
        # as X is written with "your" and "his" (يومك, يومه), and it is listed under both.
        if form.endswith("ي") and "adj" in pos[form]:
            stem = form[:-1]
            noun = next((b for b in [stem] + ([stem[:-1] + "ة"] if stem.endswith("ت") else []) if is_word(b) and "noun" in pos[b]), None)
            if noun:
                mine = min(count(stem + "ك"), count(stem + "ه"))
                part = min(1.0, mine / own)
                if part >= ARABIC_MINE_SHARE:
                    ARABIC_SHARED.add(form)
                    if part == 1.0:
                        moved.add(form)
                        return {noun: 1.0}
                    return {form: 1.0 - part, noun: part}
        # The feminine of an adjective (صغيرة of صغير, عالمية of عالمي) that is no adverb (خاصة "especially") nor verbal noun
        # (مساعدة "help"), and not much commoner than it (جامعة "university", طائرة "aeroplane", which are nouns).
        feminine = [l for l in ARABIC_FEMININE_OF.get(form, ()) if is_word(l) and "adj" in pos[l] and ARABIC_FEMININE_SHARE * count(l) >= own]
        if feminine and "adv" not in pos[form] and form not in ARABIC_DERIVED:
            moved.add(form)
            return {feminine[0]: 1.0}
        # A plural that is no verb's form (طلاب of طالب, مرات of مرة): a sound one, or one the dictionary has only as that,
        # and not much commoner than its singular (قيام "rising" is more than قائم's).
        if "verb" not in pos[form]:
            plurals = [l for l in ARABIC_PLURAL_OF.get(form, ()) if is_word(l) and ARABIC_PLURAL_SHARE * own <= count(l) and (
                form in (l + "ات", l + "ون", l + "ين") or l.endswith("ة") and form == l[:-1] + "ات"
                or form in ARABIC_PLURALS or form in ARABIC_LEXEMES)]
            if plurals:
                moved.add(form)
                weights = {l: count(l) or 1e-12 for l in plurals}
                return {l: w / sum(weights.values()) for l, w in weights.items()}
        # A verb's present that the dictionary has as a verb or an interjection of its own (ترى, تقرأ, تعرف), or a first
        # person spelled as an elative (أعرف, أفعل, but not أكثر, أكبر): the verb's, when its other persons are as common
        # (يعرف, تعرف) and its own forms are few.
        if form[:1] in ARABIC_IMPERFECT and len(form) > 2:
            elative = "adj" in pos[form] and form[0] == "أ"
            if elative and pos[form] & WORD_POS <= {"adj", "verb"} or pos[form] & WORD_POS <= {"verb", "intj"}:
                persons = max(count(p + form[1:]) for p in "يت" if p != form[0])
                verbs = [l for l in others if ARABIC_FORMS.get(form, {}).get(l) is True
                         and ARABIC_VERB_MASS.get(form, 0.0) <= ARABIC_VERB_OWN * ARABIC_VERB_MASS.get(l, 0.0)
                         and ARABIC_VERB_MASS.get(l, 0.0) >= (ARABIC_ELATIVE_VERB if elative else ARABIC_VERB_TAKES) * own]
                if verbs and (not elative or persons >= own / 2):
                    moved.add(form)
                    weights = {l: ARABIC_VERB_MASS[l] for l in verbs}
                    return {l: w / sum(weights.values()) for l, w in weights.items()}
        return None

    def galician_verb(form):
        """The commonest verb a Galician form is a form of (or is), or None."""
        verbs = [l for l in ([form] if form in pos else []) + lemmas.get(form, []) if galician_infinitive(l) and is_word(l)]
        return max(verbs, key=count) if verbs else None

    # Lithuanian forms of no pack that the news write in lower case: the bases case forms the packs lack are filed under,
    # and the words of their own (LITHUANIAN_OWN_COUNT).
    lithuanian_bases, lithuanian_own = set(), set()
    if language == "lt":
        case = lithuanian_case()
        for form in freq:
            if form in pos or lemmas.get(form) or form in excluded or form in overrides or len(form) < 3 or not is_wordlike(form):
                continue
            low, total = case.get(form, (0, 0))
            if low < LITHUANIAN_BASE_COUNT or low < LITHUANIAN_LOWER_SHARE * total or english_share(form) >= freq[form]:
                continue
            lithuanian_bases.add(form)
            if low >= LITHUANIAN_OWN_COUNT and not form.endswith(LITHUANIAN_OBLIQUE + LITHUANIAN_PARTICIPLES):
                lithuanian_own.add(form)
    # The other packs give some participles as adjectives (pripažintas, paskelbtas, pasirašytas), which the list files
    # under their verbs, as the English pack's are (sukurtas of sukurti), with their forms.
    lithuanian_participles = {}

    def direct(form):
        """The words a form's count goes to, with their shares, before following words that are forms themselves."""
        compared = False
        if language == "vi":
            word = vietnamese_spelled.get(form, form)
            return {word: 1.0} if is_word(word) else {}
        if language == "lt" and form in lithuanian_participles and form not in overrides:
            return {lithuanian_participles[form]: 1.0}
        if form in overrides:
            others = overrides[form]
            if others == [form]:
                return {form: 1.0}
        elif language == "ko" and form in KOREAN_OWN:
            return {form: 1.0}
        elif language == "gv" and form in MANX_OWN:
            return {form: 1.0}
        elif language == "th" and is_word(form) and not any(form in ("การ" + l, "ความ" + l) for l in lemmas.get(form, [])):
            # Thai words do not inflect: the pack files classifiers and other words under a word (ไหม under ม้า, จาน under
            # อาหาร, วน under วัน), which are words of their own. A noun made with การ or ความ (การศึกษา, ความสุข) is its word's
            # as the general rule has it.
            return {form: 1.0}
        elif language == "hy" and form in ARMENIAN_SHARED:
            return ARMENIAN_SHARED[form]
        elif language == "ar" and form in ARABIC_CLITICS:
            return {form: 1.0}
        elif language == "fa":
            return frequency_persian.shares(form, is_word, count, freq, pos)
        elif language == "he" and form in HEBREW_CLITICS:
            return {form: 1.0}
        elif language == "sk" and "verb" in pos.get(form, set()) and slovak_positive(form):
            return {slovak_positive(form): 1.0}
        elif language in ("hr", "bs") and is_word(form) and form in pos and croatian_ijekavian(form):
            return {croatian_ijekavian(form): 1.0}
        elif language == "ko" and KOREAN_GLOSSED.get(form) and is_word(KOREAN_GLOSSED[form]):
            # A form the pack has as a word (화려한, 먹기, 아빤) is the word it is the form of.
            return {KOREAN_GLOSSED[form]: 1.0}
        elif language == "ko" and form.startswith(KOREAN_THING_COPULA) and form not in pos:
            # 거 with the copula (거라고요, 거냐고, 거니깐), which the rules make 걸다's.
            return {"거": 1.0}
        elif language == "ko" and form in verbal_nouns and is_word(verbal_nouns[form]):
            return {verbal_nouns[form]: 1.0}
        elif language == "ko" and any(form.startswith(KOREAN_STEMS[verb]) and verb in lemmas.get(form, []) for verb in KOREAN_STEMS):
            return {next(verb for verb in KOREAN_STEMS if form.startswith(KOREAN_STEMS[verb])): 1.0}
        elif language == "ko" and form in KOREAN_COPULA_FORMS:
            return {"이다": 1.0}
        elif language == "ko" and form in pos and form.endswith(KOREAN_SENTENCE_ENDINGS) and not pos[form] & KOREAN_NOMINAL and (
                verbs := [l for l in dict.fromkeys(lemmas.get(form, [])) if l != form and is_word(l) and pos[l] & {"verb", "adj"} and korean_stem_of(l, form)]):
            # A verb's polite or formal form that the pack has as a word too (부탁해요 "please", 감사합니다 "thank you") is the verb's.
            weights = {l: weight(l) or 1e-12 for l in verbs}
            return {l: w / sum(weights.values()) for l, w in weights.items()}
        elif language == "ko" and form.endswith("게") and "adv" in pos.get(form, set()) and is_word(form[:-1] + "다") and pos[form[:-1] + "다"] & {"verb", "adj"}:
            # An adverb in -게 is its adjective's form (짧게 of 짧다, 크게 of 크다); the pro-forms (어떻게, 그렇게) are overrides.
            return {form[:-1] + "다": 1.0}
        elif language == "ko" and (noun := korean_hada_noun(form)):
            # A verb or adjective of a noun and 하다 or 되다 (운동하다, 요리하다, 발표되다) is the noun's where the noun is the
            # commoner: a reader who knows 운동 reads 운동해요. KOREAN_APART keeps those whose noun means another thing (이상하다).
            merged[noun].append(form)
            merged_verbs.add(form)
            return {noun: 1.0}
        elif language == "ko" and form.endswith("다") and is_word(form) and pos[form] & {"verb", "adj"} and not any(
                steps and korean_stem_of(lemma, form) and lemma in lemmas.get(form, []) for lemma, steps in korean_dictionary_forms(form)):
            # A dictionary form is no form of another word, as the pack has some (들다 of 먹다, 다르다 of 다른),
            # unless it inflects it (없었다 of 없다).
            return {form: 1.0}
        else:
            # A simplified character (说) is no word in the dictionary but a form of its traditional one (說).
            if len(form) == 1 and not is_word(form) and language not in ("zh", "yue", "ko"):
                return {}
            known = [s for s in spellings(form) if s in lemmas or s in pos]
            if not known and language == "ja" and len(form) > 1:
                verbs = [v for v in ja_stem_words(form) if pos.get(v, set()) & {"verb", "adj"} and is_word(v)]
                if verbs:
                    weights = {v: count(v) or 1e-12 for v in verbs}
                    return {v: w / sum(weights.values()) for v, w in weights.items()}
            if language == "tl":
                # A word with ay or at written onto it ('y, 't: iba't, isa't, ako'y) is that word.
                if form[-2:] in ("'y", "'t") and len(form) > 3 and not tagalog_pack_word(form) and not lemmas.get(form):
                    base = form[:-2]
                    if base not in excluded and (tagalog_pack_word(base) or lemmas.get(base) or targets_of(base)):
                        return {base: 1.0}
                linked = tagalog_linked(form)
                if linked:
                    return linked
                # A verb's form the pack has not (sumigaw, ginamit, tinutukoy, natagpuan) is its verb's, by the affixes.
                if not tagalog_pack_word(form) and not lemmas.get(form):
                    verb = tagalog_verb(form)
                    if verb:
                        if verb not in pos and not lemmas.get(verb):
                            guessed.setdefault(verb, verb)
                        return {verb: 1.0}
            if not known and language == "gl" and not guess(form):
                # A verb with its pronouns joined (díxolle, chámase) is the verb's, unless simplemma knows the word (dano
                # "harm", not dan + o); an adverb in -mente the pack lacks (realmente, seguramente) is a word of its own,
                # made from an adjective (real, seguro), when written as the norm writes it, unaccented (not básicamente).
                verb = galician_joined(form, galician_verb, count)
                if verb:
                    return {verb: 1.0}
                if form.endswith("mente") and len(form) > 8 and not set(form) & set("áéíóú") and any(
                        s in lemmas or s in pos or count(s) for s in (form[:-5], form[:-6] + "o")):
                    return {form: 1.0}
            if not known and language == "lt":
                return lithuanian_guess(form)
            if not known and language == "kw":
                return cornish_unknown(form)
            if not known:
                word = guess(form)
                return {word: 1.0} if word else {}
            candidates = [l for s in known for l in ([s] if s != form else []) + lemmas.get(s, [])]
            if language == "lt":
                # A Lithuanian form filed under a participle that is no word (esančių of esąs, turinčių of turintis) is the
                # participle's verb's (būti, turėti).
                candidates = [m for l in candidates for m in ([l] if is_word(l) or not lemmas.get(l) else
                                                              [x for x in lemmas[l] if x != l] or [l])]
            if language == "lv" and not is_word(form):
                # So is a Latvian form filed under an entry that is another word's form (nevar of nevarēt, labākais of labāks,
                # bijusi of bijis): varēt's, labs's, būt's. Counted for no word, nevar, nezinu and nebūtu were left out. A word
                # stays itself (braukt, which the pack files under nesākt too).
                candidates = [m for l in candidates for m in ([l] if is_word(l) or not lemmas.get(l) else
                                                              [x for x in lemmas[l] if x != l] or [l])]
            # A Chinese or Japanese name ("日本", "美国") is filed with its poetic synonyms (神国, 金山) as their form.
            # A word filed under a name too (円 under the surname 円谷) keeps its count; only the name is left out.
            if language in CJK:
                is_name = lambda l: bool(pos.get(l)) and pos[l] <= {"name"}  # noqa: E731
                if is_name(form) or (candidates and all(is_name(l) for l in candidates)):
                    return {}
                candidates = [l for l in candidates if not is_name(l)]
            others = list(dict.fromkeys(l for l in candidates if l != form and is_word(l)))
            # A Croatian infinitive is no other verb's form, as the dictionary files aspect partners (dolaziti of doći).
            if language in ("hr", "bs") and croatian_infinitive(form):
                others = [l for l in others if "verb" not in pos.get(l, set()) or croatian_variant(form, l)]
            if language == "sl" and not others and form in SLOVENE_NAMED and not lemmas.get(form) and not is_word(form):
                word = guess(form)
                return {word: 1.0} if word else {}
            # A simplified word whose traditional entries are all variant spellings (哪里 of 哪裏) goes to the
            # spelling Taiwan writes (哪裡), when that is a word.
            if language in ("zh", "yue") and not others and not is_word(form):
                usual = to_traditional(form)
                if usual != form and is_word(usual):
                    others = [usual]
        # A Japanese verb or adjective stem (食べ, 出し, 見) goes to its word (食べる, 出す, 見る), the same
        # kanji with other kana after them, as the reader looks the stem up, however common the stem is.
        # A noun made from a verb (考え "idea", 終わり "end") stays a word of its own, sharing its count below.
        if language == "ja" and is_kana(form):
            # A kana piece (しよ of しよう) gives its count only to a kanji word written with it that is common itself.
            others = [l for l in others if is_kana(l) or count(l) >= JA_STEM_SHARE * count(form) or (len(form) > 2 and not set(form) & set("ゃゅょ") and form in JA_READINGS.get(l, ()))]
            # A kana spelling of several kanji words read alike counts for the commonest (かかる for 掛かる);
            # two kana are more often a piece of a longer word (しさ of らしさ) than a word written in kana.
            if not is_word(form) and len(others) > 1 and not any(is_kana(l) for l in others):
                # まつ is 待つ, not 末: a kana spelling ending as a verb ends goes to a verb.
                verbs = [l for l in others if form[-1] in "うくぐすつぬぶむる" and "verb" in pos.get(l, set())]
                others = [max(verbs or others, key=count)]
        stem_of = [] if language != "ja" or form in overrides or pos.get(form, set()) & {"adj"} or (len(form) > 1 and "noun" in pos.get(form, set())) else [
            l for l in others
            if "verb" in pos.get(l, set()) and kanji_stem(l) and verb_stem_of(form, l) and count(l) >= JA_STEM_SHARE * count(form)
        ]
        # A noun that is also a verb's stem (教え "teaching" and the 教え of 教えて) is mostly the verb in
        # wordfreq's pieces, which the reader joins into the verb: the two share its count.
        if language == "ja" and not stem_of and form not in overrides and len(form) > 1 and "noun" in pos.get(form, set()) and is_word(form):
            verbs = [
                l for l in others
                if "verb" in pos.get(l, set()) and kanji_stem(l) and verb_stem_of(form, l) and count(l) >= JA_STEM_SHARE * count(form)
            ]
            if verbs:
                return {form: 0.5, **{verb: 0.5 / len(verbs) for verb in verbs}}
        if stem_of:
            others = stem_of
        # A form whose only entry is an interjection ("foi", "nossa") is counted for the word it is a form of.
        # Japanese files a set phrase under its variants (ありがとう under ありがと), so there it counts for itself.
        elif is_word(form) and form not in overrides and not (others and pos[form] & WORD_POS <= {"intj"} and language not in ("ja", "ar", "az")
                                                              and not (language in FINNIC_OWN_SENSES and FINNISH_KINDS.get(form)
                                                                       and not any(FINNISH_PLAIN.get(l) for l in others))):
            # A form that is a word itself keeps its count ("casa", not "casar") unless [TAKEOVER] says otherwise.
            # Korean's forms tables are full of nouns spelled as some verb's form (사실 of 사다, 우려 of 우리다),
            # so there a word keeps its count, and the few that are a verb's form are overrides (해 of 하다).
            if language == "ko" and not pos[form] & {"verb", "adj"}:
                return {form: 1.0}
            # A Romanian noun spelled as a commoner verb's form keeps its count and forms (fiu "son", not fi's; stea
            # "star", not sta's), and a verb spelled as a noun's form shares it (urma, lupta).
            if language == "ro":
                shares = romanian_shares(form, others)
                if shares:
                    return shares
            # An Azerbaijani adverb, conjunction or interjection spelled as a verb's form keeps its count (deyəsən "apparently",
            # baxmayaraq "despite", salam); a noun or adjective so spelled goes by weight, or by OVERRIDES (gül, yataq).
            if language == "az" and pos[form] & WORD_POS and not pos[form] & {"noun", "adj", "verb"} and \
                    all("verb" in pos.get(l, set()) for l in others):
                return {form: 1.0}
            if language == "sq" and albanian_apart(form, others):
                return {form: 1.0}
            if language == "is":
                shares = icelandic_shares(form, [form] + others)
                if shares:
                    return shares
            elif language in FINNIC_OWN_SENSES:
                shares = finnish_shares(form, others)
                if shares:
                    return shares
            if language == "mk":
                shares = macedonian_shares(form, others)
                if shares:
                    return shares
            # Without its vowels, an Arabic word is often spelled as another's verb form too (أنت as a form of أن "to
            # moan"): it keeps its count.
            if language == "ar":
                shares = arabic_moved(form, others)
                if shares:
                    return shares
                # Nor is it a noun's form because it is spelled so (أمة "nation", not عبد's feminine; حوالي, not حال's): only
                # another spelling (علي of على), a little word's with a pronoun (لها of ل), a verb's form that is only a verb
                # itself (أرى of رأى), a plural the dictionary has as such (أيام of يوم), or a form of a word that inflects as it
                # does (هذه of هذا).
                def arabic_form_of(l):
                    kind = ARABIC_FORMS.get(form, {}).get(l, False)
                    return kind in (None, "suffix") or kind is True and pos[form] & WORD_POS == {"verb"} or (
                        kind == "number" and (form in ARABIC_PLURALS or form in ARABIC_LEXEMES)) or (
                        kind is not True and pos[form] & INFLECTED_KINDS and pos.get(l, set()) & INFLECTED_KINDS)
                others = [l for l in others if arabic_form_of(l)]
            if language == "mt" and form in MALTESE_OWN:
                return {form: 1.0}
            inflected = bool(pos[form] & INFLECTED_KINDS)
            mine = weight(form)
            others = [
                l for l in others
                if weight(l) >= TAKEOVER * mine or (inflected and pos[l] & INFLECTED_KINDS and weight(l) >= INFLECTED_TAKEOVER * mine)
            ]
            if not others:
                return {form: 1.0}
            compared = True
        if language == "ko" and form not in overrides and not compared:
            # A form that is a word itself went to its verb above by [TAKEOVER]; others go by KOREAN_LOOKALIKE.
            near = [l for l in others if weight(l) >= count(form)]
            if not near:
                rules = {lemma for lemma, steps in korean_dictionary_forms(form) if steps and korean_stem_of(lemma, form)}
                near = [l for l in others if l in rules and KOREAN_LOOKALIKE * weight(l) >= count(form)]
            others = near
        if not others:
            return {form: 1.0} if form in JA_ORPHANS else {}
        if language == "is" and form not in overrides:
            shares = icelandic_shares(form, others)
            if shares:
                return shares
        if language == "ar" and len(others) > 1:
            kinds = ARABIC_FORMS.get(form, {})
            weights = {l: (ARABIC_VERB_MASS.get(l, 0.0) if kinds.get(l) is True else ARABIC_SPELLED.get(form, {}).get(l, 0.0) if kinds.get(l, 0) is None
                           else weight(l)) or 1e-12 for l in others}
        elif language == "sq" and len(others) > 1 and any(albanian_own(l) for l in others) and not set.intersection(
                *(ALBANIAN_KINDS.get(l) or pos.get(l, set()) for l in others)):
            # A form of several Albanian words of different kinds goes to them by how common each one's own forms are: a
            # rare noun whose spelling is a common word's (ka "ox", "has") lends no weight to the forms it shares (qeshi).
            weights = {l: albanian_own(l) or 1e-12 for l in others}
        else:
            weights = {l: weight(l) or 1e-12 for l in others}
        whole = sum(weights.values())
        return {l: w / whole for l, w in weights.items()}

    albanian_forms = defaultdict(set)

    def albanian_own(word):
        """How common an Albanian word's forms are that are no other word's nor a word themselves (lirinë of liri)."""
        if not albanian_forms:
            for form, of in lemmas.items():
                if len(set(of)) == 1 and form not in pos:
                    albanian_forms[of[0]].add(form)
        return sum(count(f) for f in albanian_forms.get(word, ()))

    def albanian_apart(form, others):
        """Whether an Albanian word with senses of its own keeps its count from the words it is spelled as a form of."""
        kinds = ALBANIAN_KINDS.get(form, set())
        if not kinds or not others:
            return False
        if albanian_own(form) >= ALBANIAN_OWN_FORMS * count(form):
            return True
        return kinds <= ALBANIAN_UNINFLECTED and not any(kinds & ALBANIAN_KINDS.get(l, set()) for l in others)

    macedonian_forms = defaultdict(set)

    def macedonian_own(word):
        """How common a Macedonian word's forms are that are no other word's nor a word themselves (затворам of затвори)."""
        if not macedonian_forms:
            for form, of in lemmas.items():
                if len(set(of)) == 1 and form not in pos:
                    macedonian_forms[of[0]].add(form)
        return sum(count(f) for f in macedonian_forms.get(word, ()))

    def macedonian_shares(form, others):
        """
        The words a Macedonian verb spelled as a noun's plural goes to (затвори "closes" and "prisons", цени "values" and
        "prices"), or None for the general rule: the verb and the nouns share it by how common each one's own forms are.
        """
        if "verb" not in MACEDONIAN_KINDS.get(form, ()):
            return None
        nouns = [l for l in others if "noun" in MACEDONIAN_KINDS.get(l, ()) and "verb" not in MACEDONIAN_KINDS[l]]
        if not nouns:
            return None
        weights = {form: macedonian_own(form), **{l: macedonian_own(l) for l in nouns}}
        whole = sum(weights.values())
        return {l: w / whole for l, w in weights.items()} if whole else None

    icelandic_profile, icelandic_mass = {}, {}

    def icelandic_weights():
        """
        How common each tag of BÍN's is in text, as a share of its word class's words, and how common each of BÍN's words
        is in each class it has (sá the pronoun and sá "to sow"): its forms that are no other word's nor of another class,
        against how common their tags are (a word seen 100 times in tags that are a tenth of a word's use is a word of
        1,000). A word with no such forms (búinn, the adjective, has only búa's participles) counts as none.
        """
        classes = defaultdict(float)
        alone = [(form, *next(iter(of.items()))) for form, of in ICELANDIC_TAGS.items() if len(of) == 1]
        for form, _, cells in alone:
            if len({c for c, _ in cells}) == 1:
                for cell in cells:
                    icelandic_profile[cell] = icelandic_profile.get(cell, 0.0) + count(form) / len(cells)
                    classes[cell[0]] += count(form) / len(cells)
        for cell in icelandic_profile:
            icelandic_profile[cell] = icelandic_profile[cell] / classes[cell[0]] if classes[cell[0]] else 0.0
        # A form of one word in two classes (annað of annar, the pronoun and the ordinal) is shared between them by
        # how common its tags are in each.
        seen, expected = defaultdict(float), defaultdict(float)
        for form, word, cells in alone:
            parts = defaultdict(float)
            for cell in cells:
                parts[cell[0]] += icelandic_profile.get(cell, 0.0)
            whole = sum(parts.values())
            for word_class, part in parts.items():
                seen[word, word_class] += count(form) * part / whole if whole else 0.0
                expected[word, word_class] += part
        for unit, part in expected.items():
            icelandic_mass[unit] = seen[unit] / part if part else 0.0

    def icelandic_shares(form, words):
        """
        The shares of BÍN's words an Icelandic form of several goes to, by how common each word is and how common the
        tags are that the form has as each (icelandic_weights): sumar "summer" and sumir's feminine plural, staða and
        staður's genitive plural, verð "price" and verða's first person, daga "dawn" and dagur's plural, sást of sjá and
        sá "to sow". A little word (gegn, milli, vegna, rétt "just", nú), whose one spelling is all its uses, keeps the
        form. None when a word is not BÍN's: the general rule takes those.
        """
        tags = ICELANDIC_TAGS.get(form, {})
        if len(words) < 2 or any(word not in tags for word in words):
            return None
        if not icelandic_profile:
            icelandic_weights()
        weights = {word: count(form) if any(ICELANDIC_BIN_KINDS[c] in ICELANDIC_LITTLE for c, _ in tags[word]) else
                   sum(icelandic_mass.get((word, c), 0.0) * icelandic_profile.get((c, tag), 0.0) for c, tag in tags[word])
                   for word in words}
        whole = sum(weights.values())
        return {word: w / whole for word, w in weights.items() if w} if whole else None

    finnish_forms = defaultdict(set)

    def finnish_own(word):
        """How common a Finnish word's forms are that are no other word's nor a word of their own (kerroksen of kerros);
        a name the form is filed under too (aidan of aita and Aida) is no word."""
        if not finnish_forms:
            for form, of in lemmas.items():
                words = {l for l in of if is_word(l)}
                if len(words) == 1 and (form in words or not FINNISH_KINDS.get(form)):
                    finnish_forms[words.pop()].add(form)
        return sum(count(f) for f in finnish_forms.get(word, ()))

    def finnish_shares(form, others):
        """
        The words a Finnish word of the dictionary spelled as other words' forms goes to, or None for the general rule. A
        word whose own forms are common (sataa: satoi; kerros: kerroksen) shares its spelling with the others by how common
        each one's own forms are, and one whose own forms are rare (noita "witch", for tuo's noita) goes by the general rule.
        Words known only as colloquial pronouns or in archaic senses (mä, anne) take no share of a word with senses of its
        own (musta "black", anteeksi); an uninflected word that plain words would take (tässä of tämä) goes by the general
        rule.
        """
        if not FINNISH_KINDS.get(form):
            return None
        # Only the words the general rule would give the spelling to ([TAKEOVER]) share it.
        inflected, spelled = bool(pos[form] & INFLECTED_KINDS), weight(form)
        takers = [l for l in others if weight(l) >= TAKEOVER * spelled
                  or (inflected and pos[l] & INFLECTED_KINDS and weight(l) >= INFLECTED_TAKEOVER * spelled)]
        if not takers:
            return None
        mine = finnish_own(form)
        inflects = bool(finnish_forms.get(form, set()) - {form})
        if inflects and mine < FINNISH_OWN_FORMS * count(form):
            return None
        kept = [l for l in takers if FINNISH_PLAIN.get(l)]
        if not kept:
            return {form: 1.0}
        if not inflects:
            return None
        weights = {form: mine, **{l: finnish_own(l) for l in kept}}
        whole = sum(weights.values())
        return {l: w / whole for l, w in weights.items() if w} if whole else None

    romanian_forms = defaultdict(set)

    def romanian_own(word):
        """How common a Romanian word's forms are that are no other word's nor a noun themselves (fiul of fiu)."""
        if not romanian_forms:
            for form, of in lemmas.items():
                if len(set(of)) == 1 and "noun" not in ROMANIAN_KINDS.get(form, set()):
                    romanian_forms[of[0]].add(form)
        return sum(count(f) for f in romanian_forms.get(word, ()))

    def romanian_participle(form, verb):
        """Whether a Romanian word is spelled as a verb's past participle (lucrat of lucra, hotărât of hotărî, cerut of cere)."""
        return form in (verb[:-1] + "at", verb[:-1] + "ât", verb[:-2] + "ut", verb + "t") or (
            verb.endswith("e") and form[-1] in "ts" and form[0] == verb[0])

    def romanian_shares(form, others):
        """
        The words a Romanian word goes to by its kind, or None for the general rule. A word the dictionary has only as
        another's form is that word's (uită of uita). A noun spelled as a verb's form keeps its count when text has its
        own forms (fiul of fiu), or its articled form is the verb (cină and cina), but not the verb's participle (dus of
        duce). A verb spelled as a noun's or adjective's form shares that spelling with it (lupta with luptă), or gives
        it to it when text has few forms of the verb (griji, worries, not "to take care").
        """
        kinds = ROMANIAN_KINDS.get(form, set())
        if form in ROMANIAN_KINDS and not kinds and others:
            weights = {l: weight(l) or 1e-12 for l in others}
            return {l: w / sum(weights.values()) for l, w in weights.items()}
        nominal = lambda word: bool(ROMANIAN_KINDS.get(word, set()) & {"noun", "adj"})  # noqa: E731
        verbal = lambda word: "verb" in ROMANIAN_KINDS.get(word, set()) <= {"verb", "intj"}  # noqa: E731
        common_forms = lambda word: romanian_own(word) >= ROMANIAN_OWN_FORMS * count(word)  # noqa: E731
        if verbal(form):
            nouns = [l for l in others if nominal(l)]
            if not nouns:
                return None
            if not common_forms(form):
                return {l: 1.0 / len(nouns) for l in nouns}
            # The articled noun is the commoner reading; an adjective takes its article seldom (continua, to continue).
            articled = [l for l in nouns if "noun" in ROMANIAN_KINDS[l] and form in (l[:-1] + "a", l + "a")]
            if articled:
                return {form: 1.0 - ROMANIAN_ARTICLED_SHARE, **{l: ROMANIAN_ARTICLED_SHARE / len(articled) for l in articled}}
            # A noun's plural (munci, works and to work) is shared alike; an adjective's form (prezenta) by how common
            # each word's own forms are.
            weights = {l: romanian_own(form) if "noun" in ROMANIAN_KINDS[l] else romanian_own(l) for l in nouns}
            weights[form] = romanian_own(form)
            whole = sum(weights.values())
            return {l: w / whole for l, w in weights.items()} if whole else None
        if kinds & {"noun", "adj"} and "verb" not in kinds:
            verbs = [l for l in others if verbal(l)]
            articled = any(l in (form[:-1] + "a", form + "a") and form in lemmas.get(l, ()) for l in verbs)
            participle_of = [l for l in verbs if romanian_participle(form, l) and count(l) >= ROMANIAN_PARTICIPLE_VERB * count(form)]
            if verbs and (articled or common_forms(form) and not participle_of):
                return {form: 1.0}
            # A verb's past participle (lucrat, căutat, răspuns) is mostly the verb in text, in its perfect (am lucrat) and
            # passive: the adjective or noun shares it by how common each word's own forms are (lucrată; răspunsul).
            # A verb whose own spelling is the commoner takes it whole by the general rule (făcut of face).
            if participle_of and not any(weight(l) >= TAKEOVER * weight(form) for l in participle_of):
                weights = {form: romanian_own(form), **{l: romanian_own(l) - (count(form) if form in romanian_forms[l] else 0) for l in participle_of}}
                whole = sum(weights.values())
                return {l: w / whole for l, w in weights.items()} if whole else None
        return None

    merged = defaultdict(list)
    merged_verbs = set()
    # The forms that reached their word through a verb merged into it (생각되지 through 생각되다 to 생각).
    via = {}

    def korean_hada_noun(form):
        light = next((v for v in KOREAN_MERGED_LIGHT_VERBS if form.endswith(v)), None)
        noun = form[:-len(light)] if light else ""
        if len(noun) < 2 or form in KOREAN_APART or not is_word(form) or not pos[form] & {"verb", "adj"}:
            return None
        # The noun must keep its count, not be sent to a verb whose form it spells (보고 of 보다, 작고 of 작다).
        if not is_word(noun) or "noun" not in pos[noun] or overrides.get(noun, [noun]) != [noun] or noun in verbal_nouns:
            return None
        return noun if weight(noun) >= weight(form) else None

    def slovene_verb(word):
        """Whether a Slovene word is a verb, by the dictionary or by its infinitive's ending (simplemma's words have no kind)."""
        return "verb" in pos.get(word, set()) or word.endswith(("ti", "či"))

    def slovene_present(form, shares):
        """
        A Slovene verb's present third person (and imperative) is spelled as a noun's case often (misli "thinks" and
        "thoughts", pozabi, kupi, sledi), and simplemma gives it to the noun. It goes to the verb whose first and second
        persons it spells with -m and -š (mislim, misliš) for as much as those are common against it, the noun keeping
        the rest: leti stays leto's, igra mostly igra's, prosi and upa are the verbs'.
        """
        if not shares or form in overrides or not form.endswith(("a", "e", "i")) or any(
                slovene_verb(l) or pos.get(l, set()) & SLOVENE_LITTLE for l in shares):
            return shares
        first, second = direct(form + "m"), direct(form + "š")
        verbs = [v for v in first if slovene_verb(v) and first[v] >= 0.5 and second.get(v, 0.0) >= 0.5]
        if len(verbs) != 1 or not count(form):
            return shares
        part = min(1.0, (count(form + "m") + count(form + "š")) / count(form))
        out = {l: share * (1.0 - part) for l, share in shares.items()}
        out[verbs[0]] = out.get(verbs[0], 0.0) + part
        return {l: share for l, share in out.items() if share > 0.0}

    def irish_relink():
        """
        Mends the Irish pack's links before they are followed, where simplemma disagrees with it. A word of the pack that
        simplemma has as a word itself is no other word's form: the pronouns mé, tú, sé, siad are no forms of the article
        an, nor nathair of athair, cad of gad, bia of bí. A form that is no word goes to simplemma's word for it, where that
        is a word of the pack: to that one of the pack's words (fuair to faigh, not fuar; rinne to déan, not rinn; chuaigh to
        téigh), or to it instead (bhfuil to bí, not fuil "blood"; níl to bí; dom to do), unless the pack has it as a plain
        mutation of its word (gcló of cló) or simplemma names an adjective for a noun's plural (ainmneacha of ainm, not
        ainmneach). Last, a verb is no form of a noun when texts write its forms (cuireann, chuireadh) more than the noun:
        cuir is no form of cur (the verbal noun), caill none of call, síl none of síol.
        """
        if lemmatizer is None:
            return
        for form in list(freq):
            if form in overrides or form in excluded or not lemmatizer.is_known(form):
                continue
            lemma = lower(language, lemmatizer.lemmatize(form))
            known = [l for l in dict.fromkeys(lemmas.get(form, [])) if l != form]
            if lemma == form:
                if known and is_word(form):
                    lemmas[form] = []
                continue
            if is_word(form) or not is_word(lemma) or lemma in excluded:
                continue
            if lemma in known:
                if not (pos[lemma] & WORD_POS <= {"adj"} and any("noun" in pos.get(l, ()) for l in known)):
                    lemmas[form] = [lemma]
            elif not irish_unmutated(form) & set(known):
                lemmas[form] = [lemma]
        forms_of = defaultdict(set)
        for form, of in lemmas.items():
            for lemma in of:
                if lemma != form:
                    forms_of[lemma].add(form)
        for verb in IRISH_VERBS:
            nouns = [l for l in lemmas.get(verb, []) if "verb" not in pos.get(l, ())]
            if not nouns or verb in overrides:
                continue
            used = sum(count(f) for f in forms_of[verb])
            lemmas[verb] = [l for l in lemmas[verb] if l not in nouns or count(l) > used]

    if language == "lt":
        for word in LITHUANIAN_ADDED:
            if "adj" in pos.get(word, set()) and word.endswith(("tas", "ęs", "antis", "intis", "amas", "omas")) and word not in overrides:
                verb = lithuanian_verb(word)
                if verb and count(verb) >= LITHUANIAN_PARTICIPLE_SHARE * count(word):
                    lithuanian_participles[word] = verb
                    guessed.setdefault(verb, verb)
    def welsh_relink():
        """
        Mends the Welsh pack's links before they are followed. A word with an apostrophe (mae'n) is the word before it, and adds
        to the word it stands for after it (yn). A plural is its singular's form, whichever texts write more
        (plant of plentyn, though the pack has plentyn of plant), unless the singular is rare (dillad, not of dilledyn). A
        word with a sense of its own keeps only the links that are a mutation or a glossed form of the word linked to; a
        spelling that is no word goes to the word it is a mutation of, if the pack has it under one that is no such (dda of
        da, not na; fwy of mwy, not mawr); and one the pack has not at all to the word it is a mutation of (ddefnyddiodd of
        defnyddiodd, of defnyddio).
        """
        # The pack's phrases (iechyd da, oes yr iâ, ysgol uwchradd) take no word's forms and no count: their words are counted
        # apart.
        for form in [f for f in freq if " " in f]:
            del freq[form]
        for form, of in lemmas.items():
            if any(" " in l for l in of):
                lemmas[form] = [l for l in of if " " not in l]
        for form in [f for f in freq if "'" in f]:
            host, _, clitic = form.rpartition("'")
            if host and clitic in WELSH_CLITICS:
                freq[WELSH_CLITICS[clitic]] += freq[form]
                lemmas[form] = [host]
        singular = defaultdict(list)
        for form, of in lemmas.items():
            for lemma in of:
                if lemma in WELSH_PLURALS and form.endswith(("yn", "en")) and form != lemma and form not in excluded:
                    singular[lemma].append(form)
        for plural in WELSH_PLURALS:
            if plural in overrides or plural in excluded:
                continue
            ones = singular.get(plural)
            if ones:
                one = max(ones, key=count)
                if count(one) >= WELSH_SINGULATIVE_SHARE * count(plural):
                    for form in ones:
                        lemmas[form] = [l for l in lemmas[form] if l != plural]
                    lemmas[plural] = [one]
                    common.pop(plural, None)
                    # The pack has the plural as a word and many singulars only as its forms (plentyn, aderyn).
                    if not is_word(one):
                        guessed.setdefault(one, one)
            elif any(is_word(l) and "noun" in pos.get(l, ()) for l in lemmas.get(plural, ())):
                common.pop(plural, None)
        for form in list(lemmas):
            if form in overrides or form in excluded or "'" in form:
                continue
            radicals = welsh_unmutated(form)
            known = [l for l in dict.fromkeys(lemmas[form]) if l != form]
            if is_word(form):
                lemmas[form] = [l for l in known if l in radicals or l in WELSH_FORMS_OF.get(form, ())]
            elif not radicals & set(known):
                words = [r for r in radicals if is_word(r)]
                if words:
                    lemmas[form] = [max(words, key=count)]
        for form in list(freq):
            if form not in pos and not lemmas.get(form) and form not in overrides and form not in excluded:
                found = [r for r in welsh_unmutated(form) if is_word(r) or lemmas.get(r)]
                if found:
                    lemmas[form] = [max(found, key=count)]

    def breton_relink():
        """
        Mends the Breton pack's links before they are followed. A short word written onto the next (d'ar, n'eo, ma'z), which
        the reader keeps whole, is the first word's form and adds to the other. A word of its own spelled as another word
        mutated is that word's form if the two share a gloss, and else keeps none of its links to it (du "black" is no form of
        tu, nor ker "dear" of ger); a name keeps none at all (Breizh, not of preizh). A spelling that is no word and that the
        pack files under a word it may be a mutation of stays with the other words it is filed under (zo of bezañ, not of to;
        ganet of genel, not of kanet), or else goes to the commonest word or form it may be a mutation of (viz to miz, not biz;
        vont to mont, not pont). One filed only under spellings that are no words goes to their words (voe of boe, of bezañ;
        dud of tud, of den), and one the pack has not at all, of four letters or more, to the commonest word or form it may be
        a mutation of.
        """
        def words_of(spelling):
            return [spelling] if is_word(spelling) else [l for l in dict.fromkeys(lemmas.get(spelling, [])) if is_word(l)]

        for form in [f for f in freq if "'" in f.replace("c'h", "")]:
            elided = breton_elided(form)
            if elided and form not in pos and form not in overrides and form not in excluded:
                first, rest = elided
                freq[rest] += freq[form]
                lemmas[form] = [first]

        for form in list(lemmas):
            if form in overrides or form in excluded:
                continue
            radicals = breton_unmutated(form)
            known = [l for l in dict.fromkeys(lemmas[form]) if l != form]
            if is_word(form):
                same = [l for l in known if l in radicals and is_word(l) and BRETON_GLOSSES[form] & BRETON_GLOSSES[l]]
                if same:
                    common.pop(form, None)
                    lemmas[form] = same
                    for l in same:
                        lemmas[l] = [x for x in lemmas.get(l, []) if x != form]
                else:
                    lemmas[form] = [l for l in known if l not in radicals]
                continue
            if "name" in pos.get(form, ()):
                lemmas[form] = []
                continue
            if radicals & set(known):
                others = [l for l in known if l not in radicals and is_word(l)]
                found = [r for r in radicals if words_of(r)]
                if others:
                    lemmas[form] = list(dict.fromkeys(others))
                elif found:
                    lemmas[form] = words_of(max(found, key=lambda r: (count(r), r)))
            elif known and not any(is_word(l) for l in known):
                lemmas[form] = list(dict.fromkeys(w for l in known for w in words_of(l))) or known
        breton_mutated()

    def breton_mutated():
        """
        Files a spelling the pack has not at all, of four letters or more, under the commonest word or form it may be a
        mutation of.
        """
        def words_of(spelling):
            return [spelling] if is_word(spelling) else [l for l in dict.fromkeys(lemmas.get(spelling, [])) if is_word(l)]

        for form in list(freq):
            if (form not in pos and not lemmas.get(form) and form not in overrides and form not in excluded and len(form) > 3
                    and "'" not in form.replace("c'h", "")):
                found = [r for r in breton_unmutated(form) if words_of(r)]
                if found:
                    lemmas[form] = words_of(max(found, key=lambda r: (count(r), r)))

    def breton_paradigms(tables):
        """
        Files the regular forms the pack lacks (frequency_breton.made_forms: divizet, meneg, krogas, mennozhioù) under their
        word, after breton_relink, so only the forms it left with no word: a spelling the pack has as no word and that is no
        word's by its links, which the corpus writes mostly in lower case. A verb's stem alone (meneg) is its form only if
        the corpus has the verb's other spellings BARE_SHARE as often (not kamp of kampiñ). A form two words may be is the
        one's the other is no spelling of, else the one's whose own spelling is commoner. Then a mutated spelling the pack
        lacks of a verb's form (zivizet, a gemmas) goes as its radical does. [tables] are the pack's forms of each word, as
        it files them before breton_relink.
        """
        table = defaultdict(set)
        named = defaultdict(set)
        for form, of in lemmas.items():
            for lemma in of:
                table[lemma].add(form)
                named[lemma].add(form)
        made, bare, verbal = frequency_breton.made_forms({w: k for w, k in pos.items() if is_word(w)}, tables,
                                                         frequency_breton.LIST_VERB_ENDINGS)
        corpus = FALLBACKS["br"]["leipzig"][0]
        lowercase = frequency_breton.lower_shares(
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz"))

        def placed(form, depth=0):
            """Whether a spelling's count goes to a word: it is one, or the pack files it under one, as far as targets_of goes."""
            return is_word(form) or depth < 3 and any(placed(l, depth + 1) for l in lemmas.get(form, ()) if l != form)

        def free(form):
            # A spelling the pack files only under spellings that are no words (krogas of krogout, lamet of lemiñ) is free
            # too, unless a spelling it names has its count go elsewhere already.
            return (form not in pos and not placed(form) and not any(placed(n) for n in named.get(form, ()))
                    and form not in overrides and form not in excluded and "'" not in form.replace("c'h", ""))

        def word_of(form):
            words = made[form]
            words = {w for w in words if not set(lemmas.get(w, ())) & words}
            word = max(words, key=lambda w: (count(w), w)) if words else None
            # Of two spellings the pack files under each other (doganañ, doganiñ), which one the list keeps is a near thing
            # unless the one is SPELLING_SHARE times as common as the other.
            if word is None or any(word in lemmas.get(l, ()) and count(word) < frequency_breton.SPELLING_SHARE * count(l)
                                   for l in lemmas.get(word, ())):
                return None
            return word

        def fits(form):
            return form in freq and free(form) and lowercase.get(form, 0) >= frequency_breton.LOWER_SHARE

        filed = {form: [word_of(form)] for form in made if form not in bare and fits(form) and word_of(form)}
        seen = defaultdict(float)
        for form, (word,) in filed.items():
            seen[word] += count(form)

        def spelled(word):
            """How often the corpus has a word's spelling and its forms, the ones filed here too."""
            return count(word) + sum(count(f) for f in table.get(word, ())) + seen[word]

        bare_ok = {form for form in bare if word_of(form) and spelled(word_of(form)) >= frequency_breton.BARE_SHARE * count(form)}
        for form in bare_ok:
            if fits(form):
                filed[form] = [word_of(form)]
        for form in list(freq):
            if form in filed or len(form) <= 3 or not fits(form):
                continue
            found = [r for r in breton_unmutated(form)
                     if r in verbal and free(r) and word_of(r) and (r not in bare or r in bare_ok)]
            if found:
                filed[form] = [word_of(max(found, key=lambda r: (count(r), r)))]
        lemmas.update(filed)

    def breton_more(tables):
        """
        The words the pack lacks (frequency_breton): the other packs', the verbs the corpus shows and the corpus's own, once the
        pack's words have their forms, then their mutated and regular forms the same way. [tables] are breton_paradigms'.
        """
        corpus = FALLBACKS["br"]["leipzig"][0]
        counts, lowercase = frequency_breton.corpus_counts(
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz"))

        def placed(form, depth=0):
            return form in overrides or is_word(form) or depth < 3 and any(
                placed(l, depth + 1) for l in lemmas.get(form, ()) if l != form)

        made = frequency_breton.regular(pos, common, WORD_POS, tables)
        added = frequency_breton.more_words(pos, lemmas, common, WORD_POS, placed, made, BRETON_MUTATIONS)
        added |= frequency_breton.corpus_verbs(freq, counts, lowercase, pos, lemmas, common, is_word, placed, excluded,
                                                BRETON_MUTATIONS)
        frequency_breton.regular_of_added(pos, common, added)
        made = frequency_breton.regular(pos, common, WORD_POS, tables)
        frequency_breton.own_words(counts, lowercase, pos, lemmas, common, placed, made, excluded, overrides, BRETON_MUTATIONS)
        breton_mutated()
        breton_paradigms(tables)

    def hindi_relink():
        """
        A Hindi form the pack lacks is its verb's if it is an imperative in -ो; else the word simplemma gives (जाती of जाना) where the pack has that word or form; else, as
        simplemma's words are often written without nukta (पकडना for पकड़ना), the word or form of the pack spelled as that
        word or the form itself but for nukta, chandrabindu or anusvara (hindi_folded: बडी of बड़ा, पांच of पाँच), the
        commonest where there are several.
        """
        known = defaultdict(list)
        for w in set(pos) | set(lemmas):
            if is_word(w) or lemmas.get(w):
                known[hindi_folded(w)].append(w)
        for form in list(freq):
            if form in pos or lemmas.get(form) or form in overrides or form in excluded:
                continue
            # An imperative (मारो, बोलो, समझो) is its verb's, where simplemma gives the stem, a noun too (मार "beating").
            verb = form[:-1] + "ना"
            if form.endswith("ो") and is_word(verb) and "verb" in pos[verb]:
                lemmas[form] = [verb]
                continue
            lemma = lower(language, lemmatizer.lemmatize(form)) if lemmatizer and lemmatizer.is_known(form) else form
            if lemma != form and (is_word(lemma) or lemmas.get(lemma)):
                lemmas[form] = [lemma]
                continue
            spelled = [w for w in known.get(hindi_folded(lemma), ()) if w != form] or [
                w for w in known.get(hindi_folded(form), ()) if w != form]
            if spelled:
                lemmas[form] = [max(spelled, key=lambda w: (count(w), w))]

    resolved = {}

    def targets_of(form, depth=0):
        """[direct], following a word that is itself a form of another ("essas" to "essa" to "esse")."""
        if form in resolved:
            return resolved[form]
        result = defaultdict(float)
        shares = direct(form)
        if language == "sl":
            shares = slovene_present(form, shares)
        for word, part in shares.items():
            if word != form and depth < 3:
                onward = targets_of(word, depth + 1)
                # A Finnish word with senses of its own keeps the forms that are its alone (noidan of noita "witch", whose
                # spelling is mostly tuo's), though its spelling goes to another word.
                # So does an Estonian one whose spelling is sent to another word by hand (tuld of tuli "fire", whose spelling is
                # mostly tulema's).
                if language in FINNIC_OWN_SENSES and FINNISH_KINDS.get(word) and (word not in overrides or language == "et") and {
                        l for l in lemmas.get(form, ()) if is_word(l)} == {word}:
                    onward = None
                # A Latin verb keeps its forms though its spelling goes, by rule or by hand, to another word (LATIN_VERBS):
                # ire is eo's, not is's; visitavit visito's and considerabat considero's, not viso's and consido's.
                if language == "la" and word in LATIN_VERBS:
                    onward = None
                # And a Basque word with a sense of its own (zabala of zabal "wide", whose spelling may go to zabaldu).
                if language == "eu" and word in BASQUE_OWN:
                    onward = None
                # So does an Irish verb (chuir, cuireann of cuir, though cuir is also cur's genitive; d'fhan of fan).
                if language == "ga" and word in IRISH_VERBS:
                    onward = None
                # A Welsh form sent to a word by hand stays with it (meini of maen "stone", whose spelling is mostly bod's).
                if language == "cy" and form in overrides:
                    onward = None
                # So do the Albanian ones listed (retë of re "cloud", whose spelling is mostly ri's).
                if language == "sq" and form in frequency_albanian.STAY:
                    onward = None
                # An Arabic word spelled as another's verb form keeps its own forms (يتكون of تكون, not of كان), and a verb
                # spelled as another word keeps its own (لن of لان "to soften", not of لأن); but not one sent to its word by
                # rule or by hand (تبقى to بقي), whose spellings go with it.
                if language == "ar" and word not in moved and word not in overrides and (
                        any(ARABIC_FORMS.get(word, {}).get(t) is True for t in onward) or ARABIC_FORMS.get(form, {}).get(word) is True):
                    onward = None
                # A Macedonian verb sharing its spelling with a noun's plural (macedonian_shares) passes the forms spelled as
                # both (жените, затворите) on by its shares, and keeps its own (затворам).
                if onward and (word not in onward or language == "mk" and onward[word] < 1.0
                               and set(lemmas.get(form, ())) & (set(onward) - {word})):
                    if word in merged_verbs:
                        via[form] = word
                    for final, share in onward.items():
                        result[final] += part * share
                    continue
            result[word] += part
        resolved[form] = dict(result)
        return resolved[form]

    if language == "ga":
        irish_relink()
    if language == "cy":
        welsh_relink()
    if language == "br":
        breton_tables = defaultdict(set)
        for form, of in lemmas.items():
            for lemma in of:
                breton_tables[lemma].add(form)
        breton_relink()
        breton_paradigms(breton_tables)
        breton_more(breton_tables)
    if language == "hi":
        hindi_relink()
    if language == "pa":
        overrides = {**overrides, **frequency_punjabi.relink(freq, pos, lemmas, is_word, count, overrides, excluded, DICTIONARIES, common)}
    if language == "ms":
        # The Indonesian packs' Malay words, and a root's verb forms under it (menggunakan of guna: frequency_malay).
        overrides = {**overrides, **frequency_malay.relink(freq, pos, lemmas, is_word, overrides, excluded, DICTIONARIES, common, found, WORD_POS)}
    if language == "az":
        # A word's regular forms and the endings written onto any word, which the pack lacks (verdiyi, yaxşıdır: frequency_azerbaijani).
        frequency_azerbaijani.relink(freq, pos, lemmas, common, is_word, overrides, excluded, WORD_POS, SOURCE_WEIGHTS["az"],
                                     DICTIONARIES, os.path.join(OUT_DIR, "en.tsv"))

    def armenian_relink():
        """
        Mends the Armenian pack's links, whose declension tables file words under look-alikes: չորս of չոր, ապրիլ of ապրել,
        մասին of մաս, վաղը of վաղ. A word with a sense of its own keeps its count unless simplemma has it as one of those
        words' forms (ինձ of ես), and a form that is no word goes to simplemma's word where the pack has that too (անում to
        անել, not անուն). A noun in -ում shares its spelling with the verb whose participle it is (որոշում, որոշել).
        """
        for form in list(freq):
            known = [l for l in dict.fromkeys(lemmas.get(form, [])) if l != form and is_word(l)]
            if form in overrides or form in excluded or not known:
                continue
            lemma = lower(language, lemmatizer.lemmatize(form)) if lemmatizer and lemmatizer.is_known(form) else None
            if form not in ARMENIAN_OWN or not is_word(form):
                if lemma in known:
                    lemmas[form] = [lemma]
                continue
            verbs = [l for l in known if "verb" in pos.get(l, ()) and l[:-2] == form[:-3]] if form.endswith("ում") else []
            if verbs:
                ARMENIAN_SHARED[form] = {form: 0.5, verbs[0]: 0.5}
            else:
                lemmas[form] = [lemma] if lemma in known else []

    if language == "hy":
        armenian_relink()

    scores = defaultdict(float)
    forms = defaultdict(dict)
    if language == "gd":
        gaelic_relink(freq, pos, lemmas, common, overrides, excluded, guessed, lemmatizer, is_word, count)
    if language == "gv":
        manx_relink(freq, pos, lemmas, common, overrides, excluded, guessed, lemmatizer, count)
    for form, share in list(freq.items()):
        if form in excluded:
            continue
        targets = targets_of(form)
        for lemma, part in targets.items():
            scores[lemma] += share * part
            forms[lemma][form] = forms[lemma].get(form, 0) + share * part

    if language == "gv":
        # Names, other spellings and words too seldom written to tell their sense (frequency_manx).
        frequency_manx.fold(scores, forms, pos, MANX_CASE, MANX_NAMED_WORDS, DICTIONARIES, manx_unmutated,
                            lambda w: english_share(w) >= max(freq.get(w, 0), 1e-9))
    if language == "kw":
        # A Cornish word written mutated, in another spelling, or as a plural or verb form of a word of the list is that word's.
        frequency_cornish.fold(scores, forms, pos, DICTIONARIES)
    if language == "ur":
        # An Urdu word's count is only its own uses; names and other spellings go (frequency_urdu.fold).
        frequency_urdu.fold(scores, forms, pos)
    if language == "br":
        # A Breton word's count is only its uses as that word: not in names, headings or foreign titles (frequency_breton.fold).
        frequency_breton.fold(scores, forms)
    if language == "sq":
        # An Albanian word's count is only its own uses: names, dialect words and noise go, forms join their word (frequency_albanian.fold).
        frequency_albanian.fold(scores, forms, DICTIONARIES, CACHE, FALLBACKS["sq"]["leipzig"])
    if language == "ps":
        # A Pashto word's count is only its uses as that word: not as a piece, beside a name or joined (frequency_pashto.fold).
        frequency_pashto.fold(scores, forms, set(pos) | {f for f, of in lemmas.items() if of},
                              os.path.join(DICTIONARIES, "ps-en.sqlite"))
    if language == "pa":
        # A Punjabi word's count is only its uses as that word, spread over the pages: not beside names or as a piece;
        # its spellings and its forms the pack has as words go to it (frequency_punjabi.fold).
        frequency_punjabi.fold(scores, forms, pos, lemmas, DICTIONARIES, [
            download(f"https://downloads.wortschatz-leipzig.de/corpora/{corpus}.tar.gz", f"leipzig-{corpus}.tar.gz")
            for corpus in FALLBACKS["pa"]["leipzig"]])
    if language == "be":
        # A Belarusian word's count is only its uses as that word, and the words the courses take for its forms, partners
        # or spellings go to it (frequency_belarusian.fold).
        frequency_belarusian.fold(scores, forms, pos, lemmas, DICTIONARIES, FALLBACKS["be"]["leipzig"])
    if language == "uz":
        # An Uzbek word's count is only its uses as that word: not as half of a pair or a name; its variants, plural-subject
        # verbs and forms filed as words go to it, and misspellings and loans Uzbek has a commoner word for go (frequency_uzbek.fold).
        frequency_uzbek.fold(scores, forms, pos, SOURCE_WEIGHTS["uz"])
    if language == "az":
        # An Azerbaijani word's count is only its uses as that word (frequency_azerbaijani.fold).
        frequency_azerbaijani.fold(scores, forms, pos, SOURCE_WEIGHTS["az"], DICTIONARIES)
    if language == "mt":
        # A Maltese word of the counts that is a listed word's participle, verb form, passive, plural or other spelling is that
        # word's; names and compounds' first pieces are no words (frequency_maltese.fold).
        frequency_maltese.fold(scores, forms, pos, os.path.join(DICTIONARIES, "mt-en.sqlite"),
                               os.path.join(ROOT, "tools", "glosses", "mt-en.tsv"))
    ranked = sorted(scores, key=lambda w: -scores[w])[:size]
    listed, listed_as = set(ranked), set()
    if language == "fa":
        # A Persian verb's forms with a preverb (برمی‌گردد) and کشیدن's (میکشد) under it, once the list is ranked.
        frequency_persian.relist(ranked, forms, freq, is_word, count, pos, excluded)
    # A Korean form shared by verbs (산다 of 살다 and 사다, 준다 of 주다 and 줄다) is listed under one it goes to
    # KOREAN_LISTED times less than to another only for its share of the count: a course counts 산다 as no use of 사다.
    main = {}
    if language in ("ko", "ar", "fa"):
        for word in ranked:
            for form, share in forms[word].items():
                if form not in main or share > forms[main[form]][form]:
                    main[form] = word
    if language == "ar":
        # An Arabic form is left out under a word only where the word it goes to most lists it (يعطوا, past أعطى's
        # first forms, stays under the other), or where the reader finds it as a listed form with a pronoun (أضعها of
        # أضع, not ضاع's).
        first = {word: set(sorted(forms[word], key=lambda f: -forms[word][f])[:FORMS_PER_WORD]) for word in ranked}
        anywhere = set().union(*first.values())
        for word in ranked:
            for form in forms[word]:
                if main.get(form) == word and form not in first[word] and not any(b in anywhere for b in arabic_bases(form)):
                    del main[form]
    # Forms listed under another word than their count went to (REFILE); the ranks stay as the counts made them.
    refile = REFILE.get(language, {})
    unlisted = sorted(set(refile.values()) - listed)
    if unlisted:
        raise SystemExit(f"{language}: REFILE names words the list lacks: {' '.join(unlisted)}")
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    # The forms counted for some word of the list, which no other word's rare forms may take.
    rare_taken = {f for word in ranked for f in forms[word]} if language in ("ar", "he") else set()
    for word in ranked:
        # A form sent by hand to several words is listed under each (끈다 of 끄다 and 끌다).
        least = ARABIC_LISTED if language == "ar" else KOREAN_LISTED
        counted = sorted((f for f in forms[word] if f not in main or least * forms[word][f] >= forms[main[f]][f]
                          or word in overrides.get(f, ()) or language == "ar" and f in ARABIC_SHARED), key=lambda f: -forms[word][f])
        # A Korean form of a word sent to another by hand (해야할 of 해야하다, 해야 하다 written as one) is listed
        # however many forms come before it: the reader finds no word of the list for it otherwise.
        everything = counted
        if language == "fa":
            # The reader matches a Persian word without its non-joiners: one form for both spellings.
            counted = frequency_persian.bare_forms(word, counted)
        cap = FORMS_PER_WORD_OF.get(language, FORMS_PER_WORD)
        counted = counted[:cap] + [f for f in counted[cap:] if f in required or (language == "ar" and f in ARABIC_SHARED) or (
            language == "ko" and lemmas.get(f) and all(overrides.get(l, [l]) != [l] for l in lemmas[f]))]
        if refile:
            counted = [f for f in counted if refile.get(f, word) == word]
            counted += [f for f, to in refile.items() if to == word and f not in counted and f != word]
        if language == "ar":
            # The duals and feminine plurals texts seldom write, no other word's (ARABIC_RARE).
            rare = [f for f in ARABIC_RARE.get(word, ()) if f not in counted and (f in forms[word] or f not in rare_taken)
                    and f not in excluded and f not in listed]
            rare_taken.update(rare)
            counted += rare
        if language == "he":
            # The pack's forms that begin as the letters in front do, which the reader must find whole (HEBREW_RARE).
            rare = [f for f in HEBREW_RARE.get(word, ()) if f not in counted and (f in forms[word] or f not in rare_taken)
                    and f not in excluded and f not in listed]
            rare_taken.update(rare)
            counted += rare
        if language == "ja" and any(is_cjk(c) and not is_kana(c) for c in word):
            # A kanji spelling reached through a kana word read alike (枯れる through かれる to 狩る, 湧く through
            # わく to 分ける) is another word: a kanji word's forms share a kanji with it.
            counted = [f for f in counted if not any(is_cjk(c) and not is_kana(c) for c in f) or set(f) & set(word)]
        # The verbs in 하다 and 되다 sent to their noun, which texts seldom write in their dictionary form, are listed for the
        # reader to find, with as many of each one's forms as it would have had listed under it (생각되지 of 생각되다, under 생각).
        for verb in merged.get(word, []):
            own = [f for f in everything if via.get(f) == verb][:FORMS_PER_WORD]
            counted = list(dict.fromkeys(counted + [verb] + own))
        if word == "이다" and language == "ko":
            # The reader reads the copula's 면 (정도 + 면) as 이다's, which the list counts as 이면, and cuts every
            # form of the copula it knows, however seldom (사람이었기), as a word of the list.
            counted += [f for f, _ in KOREAN_COPULA if f not in counted and f not in KOREAN_COPULA_WORDS]
        if language == "mt":
            # The article and the prepositions joined to it were counted before their hyphen (tad-); the reader finds them
            # without it (tad), under the word they are mostly counted for (sar "became" more than sa + ir-).
            joined = [f for f, to in MALTESE_JOINED.items() if to == word]
            counted = list(dict.fromkeys(
                f[:-1] if f in MALTESE_JOINED else f for f in counted + joined
                if f not in MALTESE_JOINED or count(f) >= count(f[:-1])))
        if language == "sr":
            # The counts are of Latin-script text; Serbian is read in Cyrillic too.
            counted = list(dict.fromkeys(counted + [to_serbian_cyrillic(f) for f in counted]))
        if language == "de":
            # wordfreq writes ß as ss ("weisst"); texts write "weißt", which the dictionary knows.
            counted = list(dict.fromkeys(counted + [v for f in counted for v in eszett_spellings(f) if v in lemmas or v in pos]))
        if language in ("ru", "be"):
            # Most texts write ё as е ("идет" for "идёт").
            counted = list(dict.fromkeys(counted + [f.replace("ё", "е") for f in counted if "ё" in f]))
        if language == "be":
            # A word starts with ў after a vowel ("і ўсе") and with у elsewhere.
            counted = list(dict.fromkeys(counted + [{"у": "ў", "ў": "у"}[f[0]] + f[1:] for f in counted if f[:1] in ("у", "ў")]))
        shown = common.get(word) or guessed.get(word) or word
        if language == "yi":
            # A word the pack writes with a ligature (אױסגאַבע) is written as the list writes its forms.
            shown = normalise(language, shown)
            # A form counted in unpointed spelling alone (קאנטינענטן) is listed in YIVO's too, as courses write it.
            counted = list(dict.fromkeys(f for c in counted for f in (c, yiddish_spelled.get(c)) if f))
        if language == "ar":
            # The commonest spelling heads the word (أن, not ان), of those mostly counted for it and no word of the list.
            spelled = [f for f in counted if word in arabic_spellings(f) and count(f) > count(word) and forms[word][f] >= count(f) / 2
                       and f not in listed and f not in listed_as]
            shown = max(spelled, key=count) if spelled else shown
            listed_as.add(shown)
        lines.append(shown + "\t" + " ".join(counted))
    if language == "fa":
        # And a Persian verb's standard forms, which subtitles and web text seldom write (نمی‌نویسید, خوانده‌اند).
        lines = frequency_persian.with_conjugations(lines)
    if language == "uz":
        # And an Uzbek word's regular forms that the counts seldom have (koʻrasizlar, oʻrnagimda; frequency_uzbek).
        lines = frequency_uzbek.with_paradigms(lines)
    return "\n".join(lines) + "\n", label


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--language", required=True, help="a language code, or all")
    parser.add_argument("--source", choices=sorted(SOURCES))
    parser.add_argument("--size", type=int, default=10_000)
    parser.add_argument("--out", help="the output file, or folder with --language all")
    args = parser.parse_args()
    for language in LANGUAGES if args.language == "all" else [args.language]:
        text, label = build(language, args.source, args.size)
        out = os.path.join(args.out, f"{language}.tsv") if args.out and args.language == "all" else args.out or os.path.join(OUT_DIR, f"{language}.tsv")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"{out}: {text.count(chr(10)) - 2} words from {label}", file=sys.stderr)


if __name__ == "__main__":
    main()
