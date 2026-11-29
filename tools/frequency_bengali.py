"""
The Bengali frequency list (build_frequency_list.py --language bn).

Bengali writes a noun with its case ending, classifier and plural joined on (দেশের, বইটা, ছেলেরা, বাড়িতে) and the clitics
-ই "only" and -ও "also" after them (দেশেও, আমিই). The pack's tables give the verbs' forms (করি, করছে, করেছিলেন) and some
nouns' and pronouns', but most nouns have none, nor does simplemma know Bengali. So each word of the pack is declined here by
its ending, and a corpus form is counted for the words it is a form of: by hand (BENGALI_FORMS: the pronouns, spellings the
pack lacks), by the pack's tables, or by these rules. A form that is a word of the pack itself keeps its count (থেকে
"from", not থাকা's "having stayed"), unless the word it is also a form of is more common than the form (করে goes to করা).
A form of several words is shared between them by how common each is by its forms of no other word.

A form no word of the pack explains may be a word's other spelling (variants: শ্রেণি, শ্রেণির of শ্রেণী), a slip of a form
spelled right (SLIPS: আক্রমন of আক্রমণ), or the form of a word the pack lacks, which the corpus shows (induce: চারপাশ,
চারপাশে; ভিড়); names and English of names are left out by hand (INDUCED_NOT_WORDS).

Past the courses written the pack's and the corpus's noise is left out by rule too (pack_noise, induced_noise): English loans
Bengali has a word for, the pack's variants and forms glossed as such, names, places, English letters, dialect, phrases written
solid and pieces of words; and a rare word the corpus shows only when it is made of the pack's words (built_of). Past rank
7900 (list fix 2) also names, titles, peoples, religious figures, slurs, Greek letters and the loans Wiktionary's English
translations give a commoner Bengali word for; spellings glossed alike are folded, a noun's plural and collective forms
(সদস্যগণ, তথ্যাদি) are its own, and a verb the corpus barely writes gets no forms by rule (হামাস is no form of হামানো).
"""
import heapq
import json
import math
import os
import re
import sqlite3
import unicodedata
from collections import defaultdict

# As the reader's Bengali wordCharacters, without the Bengali digits (numbers are no words).
BENGALI_LETTERS = re.compile("[ঀ-৥ৰৱ‌‍]+")
# A joiner belongs only after a virama (র‍্যাব); elsewhere it is a typing slip (ক‌রে).
STRAY_JOINER = re.compile("(?<!্)[‌‍]")
VOWEL_SIGNS = set("ািীুূৃেৈোৌ")
VOWELS = set("অআইঈউঊঋএঐওঔ")
WORD_KINDS = {"noun", "adj", "verb", "adv", "pron", "num", "conj", "det", "intj", "particle", "postp", "prep", "classifier"}
FORMS_LISTED = 400
# A name's gloss that makes it a word: a month's (বৈশাখ "the first month of the Bengali calendar") or a festival's.
OCCASION = re.compile(r"\bmonth\b|\bEid\b|Christmas|festival", re.I)

# A noun's endings after a consonant (দেশ: দেশের, দেশকে, দেশে) and after a vowel (মা: মার, মায়ের, মাকে; বাড়ি: বাড়িতে;
# ঢাকা: ঢাকায়), with the classifiers and plurals that take the cases in turn.
CLASSIFIERS = ["টা", "টি", "টো", "খানা", "খানি", "গুলো", "গুলি", "গুলা", "টুকু", "জন"]
CLASSIFIER_CASES = ["", "র", "কে", "তে", "য়", "ও", "ই", "রই", "রও", "কেও", "কেই", "তেও", "তেই"]
CONSONANT_TAILS = ["ের", "কে", "ে", "েও", "েই", "েরা", "রা", "দের", "দেরকে", "েরও", "েরই", "কেও", "কেই", "দেরও", "দেরই", "রাও", "রাই",
                   "েতে"]
VOWEL_TAILS = ["র", "য়ের", "কে", "তে", "য়", "য়ে", "রা", "দের", "দেরকে", "রও", "রই", "য়েরও", "য়েরই", "কেও", "কেই", "তেও", "তেই",
               "য়ও", "য়ই", "দেরও", "দেরই", "রাও", "রাই"]
CLITICS = ["ই", "ও"]
# A verbal noun's (করা, যাওয়া) cases: করার, করাতে, করায়, করাটা.
VERBAL_NOUN_TAILS = ["র", "রই", "রও", "তে", "য়", "টা", "টাই", "টাও", "কে", "ই", "ও"]

# Forms the rules make wrongly or not at all, and spellings the pack lacks, by hand: form -> word.
PRONOUNS = {
    "আমি": "আমার আমাকে আমায়",
    "আমরা": "আমাদের আমাদেরকে",
    "তুমি": "তোমার তোমাকে তোমায়",
    "তোমরা": "তোমাদের তোমাদেরকে",
    "তুই": "তোর তোকে",
    "তোরা": "তোদের তোদেরকে",
    "আপনি": "আপনার আপনাকে",
    "আপনারা": "আপনাদের আপনাদেরকে",
    "সে": "তার তাকে",
    "তারা": "তাদের তাদেরকে",
    "তিনি": "তাঁর তাঁকে",
    "তাঁরা": "তাঁদের তাঁদেরকে",
    "এ": "এর একে",
    "এরা": "এদের এদেরকে",
    "ও": "ওর ওকে",
    "ওরা": "ওদের ওদেরকে",
    "উনি": "ওঁর ওঁকে ওনার ওনাকে উনার উনাকে",
    "উনারা": "উনাদের উনাদেরকে ওনারা ওনাদের",
    "ইনি": "এঁর এঁকে এনার এনাকে",
    "কে": "কার কাকে",
    "কারা": "কাদের কাদেরকে",
    "কেউ": "কারো কারও কাউকে",
    "যে": "যার যাকে",
    "যারা": "যাদের যাদেরকে",
    "যিনি": "যাঁর যাঁকে",
    "নিজে": "নিজের নিজেকে নিজেদের নিজেরা নিজেদেরকে",
    "সবাই": "সবার সবাইকে",
    "এটা": "এটার এটাকে এটাতে এটায়",
    "এটি": "এটির এটিকে এটিতে",
    "সেটা": "সেটার সেটাকে সেটাতে সেটায়",
    "সেটি": "সেটির সেটিকে সেটিতে",
    "ওটা": "ওটার ওটাকে ওটাতে ওটায়",
    "এগুলো": "এগুলোর এগুলোকে এগুলোতে এগুলি এগুলা",
    "সেগুলো": "সেগুলোর সেগুলোকে সেগুলোতে সেগুলি সেগুলা",
    "ওগুলো": "ওগুলোর ওগুলোকে ওগুলোতে",
}
BENGALI_FORMS = {form: word for word, forms in PRONOUNS.items() for form in [word] + forms.split()}
BENGALI_FORMS.update({
    # কোনটা "which one" is কোন's, not কি's.
    "কোনটা": "কোন", "কোনটার": "কোন", "কোনটায়": "কোন", "কোনটি": "কোন", "কোনটির": "কোন", "কোনগুলো": "কোন",
    # The perfect of যাওয়া as it is spoken and written (গেছে for গিয়েছে).
    "গেছে": "যাওয়া", "গেছি": "যাওয়া", "গেছ": "যাওয়া", "গেছো": "যাওয়া", "গেছেন": "যাওয়া", "গেছিল": "যাওয়া",
    "গেছিলাম": "যাওয়া", "গেছিলেন": "যাওয়া",
    # আসা's past and imperative, which its table lacks (এল, এসো).
    "এল": "আসা", "এলো": "আসা", "এলাম": "আসা", "এলেন": "আসা", "এলি": "আসা", "এসো": "আসা", "এসেছিল": "আসা",
    # আছে's forms, which the pack files under its root আছ- with থাকা's.
    "আছি": "আছে", "আছ": "আছে", "আছো": "আছে", "আছিস": "আছে", "আছেন": "আছে", "ছিলাম": "আছে", "ছিলি": "আছে", "ছিলে": "আছে",
    "ছিল": "আছে", "ছিলো": "আছে", "ছিলেন": "আছে", "ছিলুম": "আছে",
    # নয় "is not" in each person (নই, নন), and নেই "there is not" and নাই, words of their own, not নেওয়া's.
    "নই": "নয়", "নও": "নয়", "নস": "নয়", "নন": "নয়", "নেই": "নেই", "নাই": "নাই",
    # Imperatives the tables lack.
    "নিন": "নেওয়া", "নাও": "নেওয়া", "দাও": "দেওয়া", "দিও": "দেওয়া", "থেকো": "থাকা", "কোরো": "করা",
    "হোন": "হওয়া", "হও": "হওয়া", "হোক": "হওয়া", "বোসো": "বসা",
    # যাওয়া's future imperative, made on the participle যেয়ে its table lacks.
    "যেয়ো": "যাওয়া", "যেও": "যাওয়া",
    # Spoken and dialect forms (দিছে for দিয়েছে, আমারে for আমাকে, এইডা for এটা), and মা's and লোক's plurals the rules lack.
    "দিছে": "দেওয়া", "দিছি": "দেওয়া", "দিমু": "দেওয়া", "করবা": "করা", "যাইতে": "যাওয়া", "হয়া": "হওয়া",
    "হইছে": "হওয়া", "এইডা": "এটা", "ঐটা": "ওটা", "ওইসব": "ওসব", "তুমার": "তুমি", "তোমারে": "তুমি", "আমারে": "আমি",
    "তোরে": "তুই", "আমারা": "আমরা", "ক্যামন": "কেমন", "মায়েরা": "মা", "মায়েদের": "মা", "লোকেদের": "লোক",
    "খুবি": "খুব", "নিজেরে": "নিজে", "তুমিতো": "তুমি", "এটাতো": "এটা", "সেতো": "সে", "আসতেছি": "আসা", "করতেছি": "করা",
    "পাইছি": "পাওয়া", "খাইছে": "খাওয়া", "হইসে": "হওয়া", "হইতাছে": "হওয়া", "পারবা": "পারা", "আমাগো": "আমরা",
    "কিন্তুু": "কিন্তু", "তাহাদের": "তারা", "ধইরা": "ধরা", "করমু": "করা", "যামু": "যাওয়া", "যাবা": "যাওয়া",
    "খাইয়া": "খাওয়া", "দেইখা": "দেখা", "এইগুলো": "এগুলো",
    # A time adverb's genitive (আজকের "today's", এখানকার "of here").
    "আজকের": "আজ", "কালকের": "কাল", "এখনকার": "এখন", "তখনকার": "তখন", "এখানকার": "এখানে", "সেখানকার": "সেখানে",
    "ওখানকার": "ওখানে", "আগেকার": "আগে",
    # এতে "in this", তাতে "in that".
    "এতে": "এ", "তাতে": "তা", "এতেই": "এ", "তাতেই": "তা", "এতেও": "এ", "তাতেও": "তা",
    # কেনো, as কেন "why" is often written, is no form of কেনা "to buy"; পুরা is পুরো "whole"; পরেও "even after" is পর's.
    "কেনো": "কেন", "পুরা": "পুরো", "পরও": "পর", "পরেও": "পর",
    # আগের "earlier, previous" is আগে's, not আগ "front part"'s.
    "আগের": "আগে", "আগেই": "আগে", "আগেও": "আগে", "থাক": "থাকা",
    # পা "foot", which the table of পাওয়া "to get" also lists as its imperative.
    "পা": "পা",
})
# Spoken, dialect and sadhu forms past the courses written (list fix 1): এইগুলা, যাহা, আপনে. Those the pack has as words are
# no words of their own.
LATE_FORMS = {
    "এইগুলা": "এগুলো", "সেইগুলা": "সেগুলো", "গিয়া": "যাওয়া", "হয়ছে": "হওয়া", "দিয়েন": "দেওয়া", "এতদিনে": "এতদিন",
    "শোবার": "শোয়া", "জুতার": "জুতো", "কাঁচের": "কাচ", "ওইটা": "ওটা", "কেহ": "কেউ", "যাহা": "যা", "আপনে": "আপনি",
    "আপ্নে": "আপনি", "উহা": "ওটা", "যাহার": "যা",
}
BENGALI_FORMS.update(LATE_FORMS)
# Spellings the pack has the other way, or lacks (বেশি, the reformed spelling, as বেশী; ভেতর as ভিতর): each is declined as
# the word it is a spelling of, and its forms counted for it.
SPELLINGS = {
    "বেশি": "বেশী", "এখনো": "এখনও", "আরো": "আরও", "কখনো": "কখনও", "ওপর": "উপর", "কারন": "কারণ", "তৈরী": "তৈরি",
    "উচিৎ": "উচিত", "সাধারন": "সাধারণ", "ধরণ": "ধরন", "এতো": "এত", "হয়ত": "হয়তো", "ইচ্ছে": "ইচ্ছা", "ভেতর": "ভিতর",
    "পেছন": "পিছন", "নীচ": "নিচ", "গ্রহন": "গ্রহণ", "ঘোষনা": "ঘোষণা", "প্রমান": "প্রমাণ", "পরিমান": "পরিমাণ", "দারুন": "দারুণ",
    "ব্যাবহার": "ব্যবহার", "ব্যাক্তি": "ব্যক্তি", "দাবী": "দাবি", "কোম্পানী": "কোম্পানি", "পরিস্কার": "পরিষ্কার",
    "ভবিষ্যত": "ভবিষ্যৎ", "মুহুর্ত": "মুহূর্ত", "ধারনা": "ধারণা", "বেসরকারী": "বেসরকারি", "চাকরি": "চাকরী", "বিকেল": "বিকাল",
    "জানুয়ারী": "জানুয়ারি", "ফেব্রুয়ারী": "ফেব্রুয়ারি", "রোববার": "রবিবার", "ব্যাথা": "ব্যথা", "ভেঙ্গে": "ভাঙা", "ভাঙ্গা": "ভাঙা",
    "এখনি": "এখনই", "যেনো": "যেন", "কতো": "কত", "কিন্ত": "কিন্তু",
    "একসঙ্গে": "একসাথে", "এগোনো": "আগানো", "সরকারি": "সরকারী",
    # Two spellings of one word that the pack has as two words: the less common folded into the other.
    "ভাল": "ভালো", "ভালবাসা": "ভালোবাসা", "ঘন্টা": "ঘণ্টা", "ইসলামি": "ইসলামী", "দূর্ঘটনা": "দুর্ঘটনা", "বাঙ্গালী": "বাঙালি",
    "জগৎ": "জগত", "পুরোনো": "পুরনো", "গুন": "গুণ", "প্লীজ": "প্লিজ", "সাক্ষি": "সাক্ষী", "আঙ্গুল": "আঙুল", "দেশিয়": "দেশীয়",
    "মুরগী": "মুরগি", "পল্লি": "পল্লী", "বাদামি": "বাদামী", "পেশি": "পেশী", "গন্ডার": "গণ্ডার", "বেগুনী": "বেগুনি",
    "হাঙ্গর": "হাঙর", "রেলগাড়ী": "রেলগাড়ি", "ডিকশনারী": "ডিকশনারি", "ডাঙ্গা": "ডাঙা", "আমলকি": "আমলকী",
    "জিন্দেগি": "জিন্দেগী", "পেশিবহুল": "পেশীবহুল", "অকুল": "অকূল", "ফনী": "ফণী", "হাবশি": "হাবশী", "হরিত": "হরিৎ",
    "পাখী": "পাখি", "কুমীর": "কুমির", "ফকীর": "ফকির", "এমনকী": "এমনকি",
    "তাইলে": "তাহলে",
    # Past the courses written (list fix 1).
    "গ্রেপ্তার": "গ্রেফতার", "এইরকম": "এরকম", "বৎসর": "বছর", "এতোটা": "এতটা", "কাচা": "কাঁচা", "স্যরি": "সরি", "তত্ব": "তত্ত্ব",
    # Past rank 7900 (list fix 2).
    "নাশতা": "নাস্তা", "গর্ভনর": "গভর্নর", "ঐক্যমত": "ঐকমত্য", "বেপার": "ব্যাপার", "মোঘল": "মোগল", "মুহররম": "মহরম",
    "সেজার": "সজারু", "বগ": "বক", "মেকাপ": "মেকআপ",
}
# Everyday words the pack lacks, with their kind as the rules decline them.
BENGALI_WORDS = {
    "আছে": "verb", "নেই": "adv",
    "তাহলে": "conj", "যেখানে": "adv", "নাকি": "particle", "এসব": "det", "সেসব": "det", "যেসব": "det", "এইসব": "det",
    "এমনকি": "adv", "একা": "adj", "যত": "adv", "তত": "adv", "তেমন": "adj", "এরকম": "adj", "যেভাবে": "adv", "ওসব": "det",
    "সম্ভবত": "adv", "অন্তত": "adv", "এদিকে": "adv", "তাছাড়া": "adv", "এছাড়া": "adv", "সুতরাং": "conj", "একসাথে": "adv",
    "কাছাকাছি": "adv", "সেদিন": "adv", "যেদিন": "adv", "একদিন": "adv", "কিছুদিন": "adv", "অনেকদিন": "adv",
    "কয়েকদিন": "adv", "একসময়": "adv", "আজকাল": "adv", "মোটেও": "adv", "ভীষণ": "adv", "সাধারণত": "adv", "মূলত": "adv",
    "সম্প্রতি": "adv", "অবশেষে": "adv", "বারবার": "adv", "যেকোনো": "det", "অন্যদিকে": "adv", "শুধুমাত্র": "adv",
    "সারাদিন": "adv", "এতদিন": "adv", "যতক্ষণ": "conj", "অতঃপর": "adv", "এজন্য": "adv", "মোটামুটি": "adv",
    "ঘুম": "noun", "পাগল": "adj", "নেতা": "noun", "কয়েক": "adj", "ছোট্ট": "adj", "লোকজন": "noun", "মুহূর্ত": "noun",
    "চুপ": "adj", "নাচ": "noun", "দেয়াল": "noun", "টুকরো": "noun", "ক্লান্ত": "adj", "বৃদ্ধ": "adj", "প্রতিবেশী": "noun",
    "ভদ্র": "adj", "ভয়ানক": "adj", "টিভি": "noun", "অর্ধেক": "noun", "অসম্ভব": "adj", "বিরক্ত": "adj", "সাহসী": "adj",
    "হতাশ": "adj", "পড়াশোনা": "noun", "কোম্পানি": "noun", "পাশ": "noun", "জমা": "noun", "কাপ": "noun", "কল": "noun",
    "পিছন": "noun", "নিচ": "noun", "ঘন্টা": "noun", "চিন্তিত": "adj", "গোটা": "adj", "অন্যরকম": "adj", "উল্টো": "adj",
    "স্থানীয়": "adj", "নিহত": "adj", "আহত": "adj", "অবস্থান": "noun", "উল্লেখ": "noun", "উন্নয়ন": "noun", "উদ্ধার": "noun",
    "একমাত্র": "adj", "প্রতিষ্ঠান": "noun", "কেন্দ্রীয়": "adj", "আটক": "adj", "নিজস্ব": "adj", "পরিণত": "adj",
    "পরবর্তী": "adj", "সংস্থা": "noun", "সভাপতি": "noun", "নির্বাচিত": "adj", "আয়োজন": "noun", "সামরিক": "adj",
    "নিয়ন্ত্রণ": "noun", "প্রযুক্তি": "noun", "অবস্থিত": "adj", "বিক্ষোভ": "noun", "শক্তিশালী": "adj", "সংগ্রহ": "noun",
    "অভিযান": "noun", "মোট": "adj", "আবেদন": "noun", "চুক্তি": "noun", "পরিচালনা": "noun", "মন্তব্য": "noun", "মহান": "adj",
    "উপস্থিত": "adj", "জুড়ে": "postp", "পর্যায়": "noun", "নিরাপদ": "adj", "অর্থনৈতিক": "adj", "ভর্তি": "adj",
    "সর্বশেষ": "adj", "ব্যবহৃত": "adj", "ব্যর্থ": "adj", "পরিবেশ": "noun", "শিক্ষার্থী": "noun", "সম্পন্ন": "adj",
    "শ্রমিক": "noun", "সক্ষম": "adj", "কার্যকর": "adj", "পক্ষ": "noun", "বাধ্য": "adj", "প্রতিবেদন": "noun", "চূড়ান্ত": "adj",
    "বিখ্যাত": "adj", "সামান্য": "adj", "সহায়তা": "noun", "প্রশিক্ষণ": "noun", "প্রতিনিধি": "noun", "বক্তব্য": "noun",
    "অধ্যাপক": "noun", "নির্দিষ্ট": "adj", "প্রক্রিয়া": "noun", "প্রতিযোগিতা": "noun", "অতি": "adv", "নির্যাতন": "noun",
    "আর্থিক": "adj", "বিজয়ী": "adj", "বিবেচনা": "noun", "শ্রেষ্ঠ": "adj", "সীমান্ত": "noun", "চরিত্র": "noun",
    "দুর্নীতি": "noun", "বেশিরভাগ": "noun", "দায়ী": "adj", "বার্তা": "noun", "অসংখ্য": "adj", "ফেরত": "adj", "বেতন": "noun",
    "সক্রিয়": "adj", "অভাব": "noun", "একাধিক": "adj", "বিকল্প": "noun", "চলমান": "adj", "উন্নতি": "noun", "অপর": "adj",
    "বিরাট": "adj", "অসহায়": "adj", "গর্ব": "noun", "যাত্রী": "noun", "সংকট": "noun", "নায়ক": "noun",
    "উদযাপন": "noun", "নিখোঁজ": "adj", "সচেতন": "adj", "আগ্রহী": "adj", "চতুর্থ": "adj", "পঞ্চম": "adj", "ষষ্ঠ": "adj",
    "ভোট": "noun", "প্রদান": "noun", "অনুষ্ঠিত": "adj", "বেসরকারি": "adj", "প্রতিবাদ": "noun", "গ্রুপ": "noun",
    "ম্যাচ": "noun", "টিম": "noun", "কেজি": "noun", "জেল": "noun", "ব্যাংক": "noun", "কার্ড": "noun", "অফিসার": "noun",
    "মিডিয়া": "noun", "রিপোর্ট": "noun", "প্রথমবার": "adv", "বৈঠক": "noun", "আসন": "noun", "সূত্র": "noun",
    "বের": "adv", "সহ": "postp", "পুরো": "adj", "খাবার": "noun", "মানব": "noun",
    # Words a shorter word's rule forms would take (দায় as দা + য়, আদায় as আদা + য়).
    "দায়": "noun", "আদায়": "noun", "বসতি": "noun", "কলেরা": "noun", "সরি": "intj", "শো": "noun",
}
# Words of their own that a verb's form is spelled as, which keep their count however common the verb is: সরল "simple" (not
# সরা's), চলতি "current", খাবার "food" (not খাওয়া's "to eat"), মানব "human".
KEEP = {"সরল", "চলতি", "খাবার", "মানব", "বের", "সহ", "বন", "বসতি",
        # বেলুন "balloon" and ফোঁটা "drop", not বেলা's and ফোটা's forms; বাড়ানো "to raise", a verb of its own, not বাড়া's.
        "বেলুন", "ফোঁটা", "বাড়ানো"}
# Forms of verbs the pack has without a table: কাটা's, which the rules for such verbs (verb_forms) would make wrongly.
BENGALI_FORMS.update({f: "কাটা" for f in "কেটে কেটেছে কেটেছি কেটেছেন কেটেছিল কেটেছিলাম".split()})
BENGALI_FORMS.update({f: "বেরোনো" for f in "বেরিয়ে বেরোয় বেরোতে বেরিয়েছে বেরিয়েছি বেরিয়েছিল বেরোচ্ছে বেরোলো বেরোল বেরোবে বেরোবেন বেরোন বেরোই".split()})
# বাড়া "to grow", whose table the pack gives as বাড়ানো's.
BENGALI_FORMS.update({f: "বাড়া" for f in "বাড়ে বাড়ছে বাড়ছিল বেড়ে বেড়েছে বেড়েছিল বাড়বে বাড়তে বাড়ল বাড়লো বাড়েনি".split()})
BENGALI_FORMS.update({"বসে": "বসা", "দে": "দেওয়া", "ফিরিয়ে": "ফেরানো", "জড়িয়ে": "জড়ানো", "এগিয়ে": "আগানো", "পৌঁছে": "পৌঁছানো"})
# Links of the pack's tables that are wrong: হে "O!" is no form of সে, মণ "maund" none of মন, পা "foot" none of পাওয়া.
WRONG_LINKS = {("হে", "সে"), ("মণ", "মন"), ("পা", "পাওয়া"), ("মারা", "মা"), ("নর", "নারী"), ("নারী", "নর"), ("হাসান", "হাসানো")}
# Corpus spellings that are no words: letters, the genitive ending written apart after a number, foreign words.
NOT_WORDS = {"রা", "আল", "আলী", "আলি", "চৌধুরী", "চৌধুরি", "ইন", "র", "ই", "টি", "টা", "গুলো", "দের", "ের", "সা", "ড", "মো", "জি", "এস", "বি", "সি", "ডি"}
# The person endings a present form ends in, which the negative -নি joins (করিনি, করেনি, যায়নি, করেননি, যাইনি).
PERSON_ENDINGS = ("ি", "ে", "ো", "ন", "য়", "ও", "ই")


def vowel_final(word):
    return word[-1] in VOWEL_SIGNS or word[-1] in VOWELS


def nominal_forms(word):
    """A noun's (or adjective's, number's) case, classifier and plural forms, by its last letter."""
    tails = VOWEL_TAILS if vowel_final(word) else CONSONANT_TAILS
    # After -i the glide য় joins no ending (বাড়ির, বাড়িতে; বাড়িয়ে is বাড়ানো's).
    if word[-1] in "িী":
        tails = [t for t in tails if not t.startswith("য়")]
    # A last ৎ is ত before a vowel (বিদ্যুতের, বিদ্যুতে; বিদ্যুৎকে).
    forms = {(word[:-1] + "ত" if word.endswith("ৎ") and t[0] in VOWEL_SIGNS else word) + t for t in tails}
    for c in CLASSIFIERS:
        forms |= {word + c + t for t in CLASSIFIER_CASES}
    # জন ends in a consonant: দুজনের, দুজনে, দুজনেই.
    forms |= {word + "জন" + t for t in CONSONANT_TAILS}
    return forms


def verb_forms(word, table, words=()):
    """
    A verb's forms its table lacks: its verbal noun's cases (করার, যাওয়ার), the negative of its present (করিনি, যায়নি), the
    spellings with a final -ো (করলো, হতো, যাবো) and without it, the imperatives of a consonant stem (করুন, দেখো, করুক), and
    the future imperative made on the participle (পেয়ো of পেয়ে, থেকো of থেকে), unless that is a word of [words] (তুলো
    "cotton", not তুলে's).
    """
    forms = {word + t for t in VERBAL_NOUN_TAILS}
    for variant in (word[:-len("ওয়া")] + "য়া",) if word.endswith("ওয়া") else ():
        forms |= {variant} | {variant + t for t in VERBAL_NOUN_TAILS}
    for form in table:
        # The future stem's genitive, the infinitive's (হবার, যাবার, করবার).
        if form.endswith("বে"):
            forms.add(form[:-1] + "ার")
        if form.endswith(PERSON_ENDINGS):
            forms.add(form + "নি")
        if form[-1] in "লতব":
            forms.add(form + "ো")
        elif form.endswith("ো") and form[-2] in "লতব":
            forms.add(form[:-1])
        if form.endswith("ি") and form[:-1] + "ে" in table and not vowel_final(form[:-1]):
            stem = form[:-1]
            forms |= {stem + "ুন", stem + "ো", stem + "ুক", stem + "িস"}
        if form.endswith("ে") and form + "ছে" in table and form[:-1] + "ো" not in words:
            forms.add(form[:-1] + "ো")
    return forms


# A verb's forms by its stem (কাট of কাটা, পৌঁছা of পৌঁছানো), for a verb the pack has no table for.
STEM_TAILS = ["ি", "ে", "ো", "েন", "িস", "ছি", "ছে", "ছ", "ছেন", "ছিল", "ছিলাম", "ছিলেন", "ল", "লো", "লাম", "লেন", "লে", "ব", "বো",
              "বে", "বেন", "বি", "তে", "ত", "তো", "তাম", "তেন", "ুন", "ুক"]
VOWEL_STEM_TAILS = ["ই", "য়", "ও", "ন", "স", "চ্ছি", "চ্ছে", "চ্ছ", "চ্ছেন", "চ্ছিল", "ল", "লো", "লাম", "লেন", "লে", "ব", "বো", "বে",
                    "বেন", "তে", "ত", "তো", "তাম", "তেন"]


# The perfective's tails, on a consonant stem (কেটে, কেটেছে) and on a causative's (-িয়ে: পাঠিয়ে, পাঠিয়েছিল).
PERFECTIVE_TAILS = ["ে", "েছে", "েছেন", "েছি", "েছ", "েছো", "েছিস", "েছিল", "েছিলো", "েছিলাম", "েছিলেন", "েছিলে"]
# A stem's first vowel as the perfective (and, after ো and ে, most forms) raise it: কাটা কেটে, খোলা খুলে খুলছে, লেখা লিখে
# লিখছে, ওঠা উঠে.
RAISED = {"া": "ে", "ো": "ু", "ে": "ি", "আ": "এ", "ও": "উ", "এ": "ই"}


def first_vowel(stem):
    """Where [stem]'s first vowel is written, if RAISED raises it (not the inherent vowel of কর, বল, nor ু of ঘুম), else None."""
    if stem[0] in VOWELS:
        return 0 if stem[0] in RAISED else None
    i = 1
    while i < len(stem) and stem[i] in "\u09bc\u09cd":
        i += 1 if stem[i] == "\u09bc" else 2
    return i if i < len(stem) and stem[i] in RAISED else None


def raised(stem):
    """[stem] with its first vowel raised (RAISED)."""
    i = first_vowel(stem)
    return stem if i is None else stem[:i] + RAISED[stem[i]] + stem[i + 1:]


def untabled_verb_forms(word):
    """A verb's present, past, future, infinitive and perfective forms by rule, when the pack has no table for it."""
    if word.endswith("ানো"):
        stem = word[:-2]
        base = word[:-3]
        # A causative raises ো and ে only (মেলানো মিলিয়ে, ফেরানো ফিরিয়ে; পাঠানো পাঠিয়ে).
        bases = {base, raised(base)} if first_vowel(base) is not None and base[first_vowel(base)] in "োেওএ" else {base}
        perfective = {b + "িয়" + t for b in bases for t in PERFECTIVE_TAILS}
        return {stem + t for t in VOWEL_STEM_TAILS} | perfective
    if word.endswith("া") and len(word) > 2 and not vowel_final(word[:-1]):
        stem = word[:-1]
        high = raised(stem)
        forms = {stem + t for t in STEM_TAILS} | {high + t for t in PERFECTIVE_TAILS}
        # After ো and ে the raised stem goes with every tail but -ে, -ো, -েন (খুলি, খুলছে, খুলবে; খোলে, খোলো).
        if high != stem and stem[first_vowel(stem)] in "োেওএ":
            forms |= {high + t for t in STEM_TAILS if t not in ("ে", "ো", "েন")}
        return forms
    return set()


# The pack's words that are no words to teach past the courses written (list fix 1), by rule: an English word written in
# Bengali letters where Bengali has a word of its own as common (রিসার্চ, গবেষণা "research"), a spelling the pack glosses as
# another word's variant, misspelling or form (ব্যপার of ব্যাপার, সংঘে of সংঘ), a phrase written solid ("(= আমি তো)"), a
# person's name from Arabic or Persian or a surname that also has a rare sense (রহিম, খন্দকার), English letters (এসএসসি),
# and a word every sense of which is dialect or archaic (মু). By hand: the loans Bengali has no everyday word for (ফ্যান,
# ডাক্তার), the names that are words first (কদর "regard"), and the rest.
VARIANT_OF = re.compile(r"(?:^|\()(?:a |common |colloquial )?(umlauted form|variant(?: spelling)?|misspelling|form|colloquial "
                        r"form|colloquial spelling|dated spelling|nuqta spelling|vanga form|noakhali form|sadhu form|locative|"
                        r"genitive(?: plural)?|objective|plural|conjunctive|infinitive|present|future|conditional|"
                        r"(?:[a-z]+ )?imperative|respectful present or imperative|(?:dhaka )?colloquial|abbreviation|synonym) "
                        r"(?:of|for) ([ঀ-৿]+)( [ঀ-৿])?", re.I)
# A place the pack has as a noun, not a country or a city (Kamalganj (upazila in Moulvibazar)).
PLACE = re.compile(r"^[A-Z][\w'-]*(?: [A-Z][\w'-]*)* \((?:a |an |the )?(?:[a-z]+ )?(?:upazila|district|village|union|"
                   r"neighbou?rhood|state|province|division|thana)\b")
# A gloss that says the word is a piece of others (হীন "(often as a suffix)", ত্রি "three (in compounds)").
PIECE = re.compile(r"\b(?:in compounds|as (?:a )?suffix|prefixal form|combining form)\b|^\((?:suffix|prefix)\)", re.I)
# A number and these written as one word are two (পাঁচবার, তিনদিন).
COUNTED = ("বার", "দিন", "ঘণ্টা", "বছর", "মাস", "সপ্তাহ", "মিনিট", "রাত", "সেকেন্ড", "দশক")
SOLID_PHRASE = re.compile(r"^\(= ([ঀ-৿ ]+)\)")
PERSON_NAME = re.compile(r"\bfrom (?:Arabic|Persian|Urdu)\b|\bsurname\b")
DIALECT_TAGS = {"dialectal", "archaic", "obsolete", "Varendra", "Vanga", "Rarh", "Noakhali"}
# Past rank 7900 (list fix 2), by rule too: a word that is also a given name, when its other senses are literary or a word
# glossed alike is NAME_SYNONYM times as common (রজত "silver", but রুপা; কনক "gold", but সোনা), or one the corpus names
# list (INDUCED_NOT_WORDS) has; a title (মৌলানা, শ্রীশ্রী); a people, caste or tribe (সাঁওতাল, হাজং); a name's part
# (এয়ারওয়েজ "(in airline names)"); a religious figure or an epithet of God (দরবেশ, পিশাচ, দয়াল "(often said of God)"); a
# slur or vulgar word; a Greek letter's name; and a word borrowed from Hindustani when a word glossed alike is
# URDU_SYNONYM times as common (ক্যা, but কেন; ঝটকা, but ধাক্কা).
GIVEN_NAME = re.compile(r"\bgiven name\b")
LITERARY_TAGS = {"literary", "poetic", "in-compounds", "formal", "rare", "archaic", "obsolete"}
NAME_SYNONYM = 5
TITLE = re.compile(r"\((?:a )?title\b|\(honorific\b")
PEOPLE = re.compile(r"^[A-Z][\w'-]*(?: [A-Z][\w'-]*)*,? \(?(?:a )?(?:people|person|member|members) (?:of|from)\b"
                    r"|\b(?:ethnic group|tribe|tribal|aboriginal|caste)\b")
NAME_PART = re.compile(r"\((?:in|as in) [^)]*(?:\bnames?\)|\b[A-Z])")
RELIGIOUS = re.compile(r"\b(?:God|Allah|the Lord|Lord|deity|deities|demon|demons|fiend|houri|dervish|saint|saints|sadhu|"
                       r"prophet|prophets|ascetic|ascetics|devotee|angel|angels)\b")
GOD = re.compile(r"\b(?:God|Allah|Lord)\b")
VULGAR_TAGS = {"vulgar", "offensive", "slur"}
VULGAR = re.compile(r"\((?:dated, )?offensive\b|\bslur\b")
GREEK_LETTERS = set("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau "
                    "upsilon phi chi psi omega".split())
DIGIT_LETTERS = re.compile(r"^\d+[A-Z]+$")
BORROWED = re.compile(r"\b(?:Borrowed|borrowing) from (Hindustani|Urdu|Hindi|English)\b")
URDU_SYNONYM = 2
# A loan glossed as used only in an English phrase (রিটার্নিং "(as in returning officer)", ওয়াশিং "(as in washing machine)").
LOAN_PHRASE = re.compile(r"\((?:as in|in|esp\. in) [a-z]")
# A loan whose Bengali word is an established loan itself counts that as its word (হ্যান্ডসেট, মোবাইল) when it is
# KNOWN_LOAN times as common.
KNOWN_LOAN = 10
# English letters as Bengali spells them (এসএসসি, পিএইচডি).
LETTER_NAMES = ("এ বি সি ডি ই এফ জি এইচ আই জে কে এল এম এন ও পি কিউ আর এস টি ইউ ভি ডব্লিউ ডাব্লিউ এক্স ওয়াই জেড "
                "জেট").split()
ACRONYM_GLOSS = re.compile(r"^[A-Z][A-Za-z.&]*[A-Z][a-z]?\b")
# A loan is left out when a Bengali word glossed alike is at least LOAN_SYNONYM times as common, and an English word only
# counts as a loan's source at ENGLISH_ZIPF.
LOAN_SYNONYM = 0.5
ENGLISH_ZIPF = 3.5
# A corpus word the pack lacks is English when it spells an English word this common, or a phrase written solid (মনেহয়,
# তারমানে) when its two words are each SOLID_TIMES as common as it, and a piece of words (মূলক, কারী) when the words it ends or
# starts are PIECE_TIMES as common as it.
INDUCED_ENGLISH_ZIPF = 4.0
# What Bengali writes English with and its own words seldom: ্যা and অ্যা for the vowel of "cat", the clusters English starts
# words with (স্ট, ক্ল, ফ্র), -ing, the plural -s after a consonant, and ওয় for w.
ENGLISH_LOOK = re.compile("্যা|অ্যা|^(?:স্[টকপলনম]|[কবগপফ]্ল|[টডফ]্র)|িং$|(?:ন্ট|ন্ড|ক|প|ড|ট)স$|ওয়")
SOLID_TIMES = 20
SOLID_SHARE = 1e-4
SOLID_TOP = 1e-3
# Words that end compounds as suffixes do (পদ্ধতিগত, অর্থপূর্ণ), which no phrase written solid ends in.
SUFFIX_WORDS = {"গত", "পূর্ণ", "পর", "মত", "ময়", "হীন", "কর", "বাদ"}
PIECE_TIMES = 3
ENGLISH_WORDS = 40_000
# Loans that are the everyday word (ফ্যান, not পাখা; ডাক্তার, not চিকিৎসক).
LOANS_KEPT = set("""
ফ্যান ফিচার পেজ বাস ডাক্তার ক্রিসমাস মাস্ক ডেলিভারি ট্যাবলেট পাউডার জুস টিস্যু পেস্ট ক্রিম প্রাইমারি পেনাল্টি রাইফেল
সিরিয়াল ইন্টারভিউ ডিভোর্স ক্লাস
""".split())
# Names of the pack that are words first (কদর "regard", তাজ "crown").
NAMES_KEPT = set("""
কদর তাজ মোগল ওঝা মনিব
""".split())
# The rest by hand: names, titles, places, English, pieces of words, dialect and English letters the rules miss.
NOISE_BY_HAND = set("""
# Names of people and their pieces.
কামরুল দাশ শফিক থমাস আদম জগন্নাথ শের জাহান সোহাগ রতন রিয়াজ সুলতানা খোকন রাই কেয়া মহিউদ্দিন মুখার্জি ভূঁইয়া বদর শাওন
কাঞ্চন খাজা ব্রুস ইয়ান আউয়াল অনিল শংকর মনি নায়েক নাঈম অনুপম সিদ্দিক স্বপন জিৎ আরমান আবদুস জাভা শ্যাম অরুণ তৌফিক মদন হরি
পিয়া নূরজাহান গালিব বিনতে ইলা অর্ক লুকা উদয়ন চিত্রা ফেরদৌসী আমিরুল জাক কালু মকবুল কাসেমি শমসের মিরান্ডা লেস্টার ফার্গুসন
শম্ভু বেনেডিক্ট ফার্নান্দো রাহিম সেথ মাধুরী কেলি জিনি পঙ্কজ বখতিয়ার কুণ্ডু জিয়াউদ্দিন চার্চিল গিবস দিমিত্রি রেহানা দেবযানী
সিমন রুমা সোমা জোনাস জুহি শ্রেয়া মার্কোস লিন্ডসে তাওফিক মহামায়া মেরাজ বাটলার আইরিস জনাথন ভেরা ভিঞ্চি এরিকা খুরশিদ রেক্স
এনা সন্দীপ নকুল মৃধা চন্দ্রনাথ কনি সুদীপ্ত কেলভিন কুদ্দুস এনরিক মুনমুন টেন্ডুলকার লুইজ গ্রাহাম রেশমা ঋতুপর্ণ ডিলান শান্তা
জ্যাকুলিন ক্ষুদিরাম টাইলার সোহরাব পাটোয়ারী সুলাইমান তাহির বিলকিস রামা অঞ্জন রাহাত জর্জি গুয়েন জিতু মেন্ডিস ইসাবেল টেলর
বেকি রুক্মিণী চুমকি মিঠুন তাপসী আয়শা রজনীকান্ত মরগান ক্রেমার দশরথ নাবিলা ফেলানী ডিয়েগো অগাস্টিন হাজেরা রাঘব গ্যাব্রিয়েলা
দানিয়েল পাপ্পু নাইডু সাফওয়ান মইনুল সিলভিয়া তৌকীর হার্ডি সুমি নিমাই রঘু রামোস শ্রীদেবী বার্নি জিলানী লুৎফর কুলসুম এ্যানি
লরেন ওয়াহেদ নরেন সামান্থা মাজেদ সারোয়ার মেহমুদ সাইফুদ্দিন সিনথিয়া লিয়া বোগার্ট শাহবাজ সৌমিত্র আলেক্স রোজারিও শাবনূর
জোহরা জওহরলাল কেশব হিলটন মহালক্ষ্মী রেদোয়ান মেরিল অবিনাশ কিরণমালা বাতিস্তা দিওয়ান ডলি আবি কিরাম নববীর
হিরণ বাগদাদী শ্রীরাম শরৎচন্দ্র
হেমা তাসনিম নাওমি আমেনা সুমিত নিকোল বাবুনগরী জোসনা কারজাই দুবে লোকমান জয়দেব নিগম নাটালি গাগা নেজাম মানসুর সুজানা সেলেনা নিতিন সঙ্গীতা কবিরের দেবব্রত বলরাম অরূপ পরশুরাম সালেহীন গিরিজা অনিমেষ মারভিন জয়দীপ দেবনাথ বিপিন বনলতা নরমান উৎপল আশুতোষ অর্ণব রাইয়ান
# Titles.
মিসেস দেওয়ান বিদ্যাসাগর নেতাজি পেশোয়া মাদাম
# Places.
ধানমন্ডি বসুন্ধরা ভৈরব পুনে পঞ্চগড় পরগনা বনানী ডেল্টা কেপ গৌরনদী মহেশপুর হাতিয়া চান্দিনা আবিব কেন্দুয়া শাল্লা সরিষাবাড়ী
পাহাড়তলী মুক্তাগাছা গলাচিপা লালপুর নীলগিরি শাহজাদপুর বেলগ্রেড আজিমপুর বেলুড় রায়গঞ্জ ডোমার ভেড়ামারা গফরগাঁও বোয়ালখালী
টলিউড বিলাইছড়ি ইরাবতী চিলাহাটি অসলো ইন্ডিয়ানা দৌলতখান হার্জেগোভিনা সালভাদর বাহামা কালিয়াকৈর বাবুগঞ্জ বিজয়নগর গোদাগাড়ী
বীরগঞ্জ তমলুক কুতুবদিয়া হেগ পলাশী সমারসেট ক্যামব্রিজ গোয়ালন্দ রামগতি ডারবান সুলতানপুর সিয়াটল জৈন্তাপুর সাজেক পদ্মাসেতু
কাপাসিয়া মেসিডোনিয়া লাটভিয়া বাগমারা ফুলবাড়িয়া পিটসবার্গ গজনী পুঠিয়া সান্তাহার ফরিদগঞ্জ শালবন প্রতাপগড় বিক্রমপুর
হালিশহর কোচি
জলঢাকা আরামবাগ মহাস্থান ফয়সালাবাদ বেলকুচি পত্নীতলা ফুলতলা পাটগ্রাম পূর্বধলা হোমনা ইউরোপা মারকাজ
# Names of firms, papers, brands and works.
বিশ্বব্যাংক লিনাক্স কোক ফটোশপ উইকি উইকিমিডিয়া ক্রোম টরেন্ট ইত্তেফাক বুয়েট ট্রিবিউন জিমেইল ব্ল্যাকবেরি লাক্স সুজুকি মোজিলা
ফোর্বস ইসরো উইকিলিকস পুলিৎজার ইন্সটাগ্রাম অবজারভার পূবালী রয়টার্স লিগা
# English the rules miss.
ইয়াং ইয়ং লুক গার্লস ফিল হোল এরিয়া ডাই রিড বায় উইন্ড উইক কুক জাজ ইয়ুথ ইকো পোল ইন্ডাস্ট্রিজ অ্যাড মিড মিট বয়েজ কাউন্টি
এভিনিউ ট্রাই কোলা উইং মিডল রাইস সার্ভ পিপল ওয়েল ওয়ার্কার্স ব্রাদার্স ব্রাদার ফাদার ফেজ লেগ আইস লাকি বোর বোম্ব ক্রিশ্চিয়ান
ফিড ডিলিট ফার পর্ণ এঞ্জেল ওয়াক বেক ফিস আইসিস ইঞ্জিনিয়ার্স অ্যাওয়ার্ডস হোয়াট কালচারাল কোল্ড সার্ভিসেস স্পোর্টিং ডগ আর্ক
লিভ বুম বাথ রিম ইনফো প্রাইস সাউদার্ন অরিজিনাল ইন্টারেস্টিং ডিপ ইজি বিজি কিস ওয়্যার নেশনস মেক বালান লাক এইট মেড লায়ন্স
বিস্ট সুইট রেইন হিপ ওলা চিলড্রেন মাইলস থ্যাংকস রাফ ওমেন উইশ রাইজিং জুট রিজ এক্সেল টেল কিড শুন ফিশ রিচ ব্রড ফিন ফোর্সেস থিংস
ভেরি টুক বেজ একট থ্রেড রেঞ্জার আইল রুজ রিস্ক তেরি আপগ্রেড আইডিয়াল পুশ ফরমেট হিজ পারমিট এলবাম ফোক ইমেল ফাজ লাইফস্টাইল
টাইগার্স ব্রেড অ্যাম পাবলিশার্স নেটিভ অফিসিয়ালি ক্রাইসিস টিজার সুইফট আর্চবিশপ মার্ডার ম্যুরাল নর্দার্ন কাউ বম্ব সুপ লেয়ার
সাম্বা ক্লিনার সান্টা এডেন ব্যাপটিস্ট ফস্টার ইনভেস্টমেন্ট আউটলেট প্রুফ রোলার ইনিশিয়েটিভ ব্রাঞ্চ আর্জেন্ট ফিল্মস রিডার প্রোব
জার্নালিজম জোলা লোনা লির হিস্ট্রি সিঙ্গার হোমপেজ সিকোয়েন্স এনিমেশন এন্টারটেইনমেন্ট বিড ইউটিলিটি প্রেজেন্টেশন মিউটেশন
ইনভেস্টিগেশন এডভেঞ্চার ডুডল স্পেসিফিকেশন বায়োলজি হিলস ওরাকল কোরাস কেবিনেট টয় পোজ লিল ডিটেকটিভ ডিফল্ট ইকোনমি আর্ম সিস্টেমস
এসেম্বলি মেথড রুলস হেভি ইঙ্ক উলফ জায়ান্ট সিডার লিপ টোন কেইস কনসাল ট্রায়াঙ্গল মুভ হলিডে গ্রামার বেয়ার পাথ মিক্স হিটার রিফ
ডিজিট সল্ট ইস হ্যায়
হাফ প্যান
# Pieces of words and stray spellings.
চির খানেক পো ভূ অত্র সহকার দো প্রি আদান আলাইকুম রেখ সেমি জমিয়া সম আশে অপ মাতৃ গী উদ আব গঞ্জ শ্রুতি ইন্ডি বু মেগা ছা লাই
ক্ষেপ চুপি মাল্টি খজনক অ্যান্টি কালীন হর পুনঃ হস্ত বাট নার জিজ্ঞাস নাত বহা গাড়া গালা লেখ গ্রা অংশক বোদা ধুকে ভুক্তি মতোন
হুই ভেলে থকে পলা সমস্য বাং বারা জিউ ছফা ইয়াক উওর রাহা ছার মাহ মাদা পালট জিয়ানো শীরা মিটা চাচাত কিঞ্চিত ছুটছে হজে হজের
লজ্জায় তলানিতে থামান থামানোর জমান কাঠগড়ায় রুখে রুখতে ছেয়ে আঁকড়ে ঝেড়ে আছড়ে থমকে রেস্তোরাঁয় নামাযে ধাঁচে মূলধারার
চাকুরীর জ্বলছে
বাব প্যারা শিল ভেটা
# Dialect, archaic and vulgar words.
বেটা পোলা বাইর মম কুত্তা অয় কাইল লগে গুলা আজাইরা আবাল দেও সনে জাননা বুইড়া মাইরালা কেডা অই নহে পোলাপান পোলাপাইন ক্যামনে তরে
বহুত জিগানো লাও তাহারা যাহারা হাগা কহা আমা আজি তব থিকা মাগী চোদা গুদ ভোদা
গু ঠেং
রাইত তয় হেতে মেরা থোড়া আইজ বইন পুটকি
# English letters the rules miss.
পিসি কিমি বিএসসি ভিসি
""".split())
# Past rank 7900 (list fix 2), the words the rules miss: names, places and titles; peoples and castes; religious terms;
# Urdu words Bengali has a commoner word for; dialect, poetic and stray words; vulgar and sexual words; English; pieces.
# Those the pack lacks are no words for induce either.
LATE_NOISE = set("""
চম্পা অঞ্জলি সুয়েজ ইউনিকোড রহীম ব্রেক্সিট আখন্দ উপাধ্যায় আনারকলি স্বস্তিকা চামেলি টেমস ফোরাত দূরদর্শন আকাশবাণী হবিট
উইকিপিডিয়ান রাণা জাবালে মিয়াজী বিলাত গুলিস্তান
পশতুন মণিপুরী ক্ষত্রিয় বৈশ্য খাসিয়া সালাফি হানাফী গুজরাটি ব্রাহ্ম
মাগফিরাত মাশাআল্লাহ শিরক উম্মত শুরা আজাব তাবলিগ তাকবীর জান্নাতী তাওবা ফিতনা রুকন আখেরাত নবুয়ত ইঞ্জিল স্বর্গদূত অব্যয়
তথাগত বোধিসত্ত্ব কুলখানি মুর্শিদ ফাতিহা আবাবীল নফল ওফাত মোনাজাত সেহরী ওজু বন্দেগী হাশর দোজখ বুজুর্গ
জর তালিব আখের আশেক জিন্দেগী তবিয়ত দুশমন আঞ্জুমান শাদি মাগার সওয়াল দীদার ইয়াদ নসীব খাদেম মুহাজির জালেম পয়দা দস্তাবেজ
দস্তুর আসান ফতে ইনকিলাব জহর মহব্বত পয়গাম মেহনত ইনসান এলেম খামোশ মশগুল মকতব মুহতামিম রাহী সাবিত বিরান শামা আওলাদ
মুসিবত মেহেরবানি কিসমত খোয়াব শোকর মোলাকাত নসিহত গীবত বেশুমার কওম ইনসানিয়াত খায়েশ আজার কফিল মজলুম পেরেশান আখবার
তমদ্দুন মওকা হদ্দ দরস রসম আগার কিসিম কর্জ শরাব জেব কয়েদ গর্দান মিসকিন খন ডর পিয়াস খোশ সবর ওজর সুরত মুলুক জবান কল্লা
দরিয়া মজদুর আদমী
কৈ যেথা লাগ অম ফাল ফুয়া মনিষ বিয়ান দাব গাং টলা কুম আঁখ অক ডেবরা চুকা মোকাম হিস্যা ইয়ানে ওয়াস্তা উরি ইটানো কাউয়া পোয়া
মরদ মাগা চিল্লানি টুটা
পাদ মুত ডিলডো ভগাঙ্কুর মৈথুন যিনা ভাতার নটী হারামজাদা পর্নো পর্নোগ্রাফিক উভকামী বীর্যপাত যৌনপল্লী
পাপা জম্বি পারসন টকশো গার্ডনার কপার মার্স এয়ারলাইনস
খানি জনা হন্যে কল্প শয়ে গণপূর্ত ইহ অগ্র চিৎ
জিন্দেগি জওহর খাহেশ আকাম প্রত্ন পিন্ডি ফরিদপুরী আকসার ঢক আওয়াম ইশক উলু তিন্দু শুদ্র সেব হেম ক্বিবলা মোতি বানিয়া মীজান
সালামত ফরিয়াদ পানু দারু রিজিক খিদা ফতুর হুকুমত সালতানাত দুলা বেয়ান আপনেরে অখন খাস্তগীর হাবশী নেড়ি আমলনামা বেফাক লাহান
প্রাত ফানা গাঙ্গ হাঁচা ইন্তেখাব ভুক খুশবু আকল জিজিয়া লোকমা মৌত আশিকী ইয়াকুত গুফা লেমা যবন জাজা নাজাত বেশরম পাদা পরদেশী
বিহান হপ্তা কেচ্ছা হাবশি ইসম জহুরি বদদোয়া আণ্ডা জঙ্গ অকালী কুরআনী নেয়ামৎ হুরু মহাফেজ খানদান সফেদ
সাঁচা ম্যালা পৃথ্বী অসিয়ত ফরমানো বুরুজ আখেরী কিচ্ছা গান্ধারী অক্ষশক্তি টেলক কলব হাপ আঢ্য কুচকুচ পিরান সমুখ ভালোলাগা
""".split())
NOISE_BY_HAND |= LATE_NOISE
# Letters for English, as English letters (t, d) are written ট, ড and the dental ত, দ are Bengali's.
SOUND_KEYS = {}
for letters, key in (("কখ", "K"), ("গঘ", "G"), ("চছ", "C"), ("জঝয", "J"), ("টঠ", "T"), ("তথৎ", "t"), ("ডঢ", "D"), ("দধ", "d"),
                     ("নণংঙঞ", "N"), ("প", "P"), ("ফ", "F"), ("বভ", "B"), ("ম", "M"), ("র", "R"), ("ল", "L"), ("শষস", "S")):
    for letter in letters:
        SOUND_KEYS[letter] = key
ENGLISH_SOUNDS = [("tion", "Sn"), ("sion", "Sn"), ("ture", "Cr"), ("ph", "f"), ("ch", "C"), ("sh", "s"), ("th", "Q"), ("ck", "k"),
                  ("qu", "k"), ("x", "ks"), ("c(?=[eiy])", "s"), ("g(?=[eiy])", "j"), ("dg", "j"), ("ng$", "n")]
# The consonants English spells and may not say (island, Christmas, knight, sign).
SILENT = set("STDKG")
# Letters Bengali writes no English with: aspirates English has not, the dental ত (English t is ট), the Sanskrit ণ, ঋ,
# ৃ, ক্ষ and the visarga.
NATIVE_LETTERS = re.compile("[ঘঝঢধণঋৃতঃ]|ক্ষ")
ENGLISH_KEYS = {"c": "K", "k": "K", "q": "K", "g": "G", "G": "G", "C": "C", "j": "J", "z": "J", "t": "T", "Q": "t", "d": "D", "n": "N",
                "p": "P", "f": "F", "b": "B", "v": "B", "m": "M", "r": "R", "l": "L", "s": "S", "S": "S"}


def keyed(letters, keys):
    out = []
    for letter in letters:
        key = keys.get(letter)
        if key and (not out or out[-1] != key):
            out.append(key)
    return "".join(out)


def sound_key(word):
    """[word]'s consonants as English would spell them (রিসার্চ RSRC), glides and h left out."""
    for a, b in (("ড়", "র"), ("ঢ়", "র"), ("য়", ""), ("্য", ""), ("ক্স", "কস")):
        word = word.replace(a, b)
    return keyed(word, SOUND_KEYS)


def english_keys(word):
    """[word]'s consonants as sound_key has them (research RSRC), with ch as in church and as in tech, g as in gem and in girl."""
    if not re.fullmatch("[a-z]+", word):
        return set()
    out = set()
    for spelled in {word, word.replace("ch", "k"), word.replace("g", "G"), word.replace("ch", "k").replace("g", "G")}:
        for a, b in ENGLISH_SOUNDS:
            spelled = re.sub(a, b, spelled)
        out.add(keyed(spelled, ENGLISH_KEYS))
    return out - {""}


def sounds_like(word, english):
    """Whether [word] is [english] in Bengali letters: their consonants alike, or but for one English does not say (island,
    আইল্যান্ড)."""
    key = sound_key(word)
    if len(key) < 2 and key not in ("T", "D"):
        return False
    for other in english_keys(english):
        if key == other or len(key) >= 3 and any(
                other[i] in SILENT and key == other[:i] + other[i + 1:] for i in range(len(other))):
            return True
    return False


def english_zipf():
    """English words by how common they are (wordfreq's Zipf scale), the most common ENGLISH_WORDS."""
    import wordfreq
    return {w: wordfreq.zipf_frequency(w, "en") for w in wordfreq.top_n_list("en", ENGLISH_WORDS)}


def gloss_phrases(gloss):
    """A gloss's meanings, one per comma or semicolon, without notes in brackets or a leading article or "to"."""
    out = []
    for phrase in re.split(r"[;,]", re.sub(r"\([^)]*\)", "", gloss)):
        phrase = re.sub(r"^(?:a|an|the|to)\s+", "", phrase.strip().lower())
        if phrase:
            out.append(phrase)
    return out


def letter_names(word):
    """Whether [word] is two or more English letters as Bengali spells them (এসএসসি, পিএইচডি)."""
    ends = {0: 0}
    for i in range(len(word)):
        if i in ends:
            for name in LETTER_NAMES:
                if word.startswith(name, i):
                    ends[i + len(name)] = max(ends.get(i + len(name), 0), ends[i] + 1)
    return ends.get(len(word), 0) >= 2


def hand_made(word):
    return (word in BENGALI_WORDS or word in KEEP or word in BENGALI_FORMS or word in PRONOUNS or word in SPELLINGS
            or word in SPELLINGS.values())


def pack_noise(kinds, entries, counts, borrowed=None, translations=None):
    """
    The pack's words that are no words to teach ([entries]: word -> (kind, senses) of each entry, names too; [counts]: the
    corpus's; [borrowed]: word -> the language its Wiktionary etymology borrows it from; [translations]: an English word
    -> the Bengali words for it): (variant -> word, the spellings the pack glosses as another word's; word -> why it is
    left out).
    """
    borrowed = borrowed or {}
    translations = translations or {}
    spelled, noise, umlauted, sources = {}, {}, {}, {}
    named, urdu, everywhere = {}, set(), {}
    zipf = english_zipf()
    phrases = defaultdict(list)
    for word, rows in entries.items():
        senses = [s for pos, ss in rows if pos != "name" for s in ss]
        if word not in kinds or not senses:
            continue
        for s in senses:
            for g in s.get("glosses", ()):
                phrases[word] += gloss_phrases(g)
        if hand_made(word):
            continue
        first = " ".join(senses[0].get("glosses", []))
        sources[word] = [] if NATIVE_LETTERS.search(word) else gloss_phrases(first)
        # Past the courses written a loan's source may be any sense's (সিস্টার "nurse; nun; sister").
        everywhere[word] = [] if NATIVE_LETTERS.search(word) else phrases[word]
        glosses = " ".join(g for s in senses for g in s.get("glosses", ()))
        given = any(GIVEN_NAME.search(g) for _, ss in rows for s in ss for g in s.get("glosses", ()))
        common = [s for s in senses if not any(GIVEN_NAME.search(g) for g in s.get("glosses", ()))]
        solid = SOLID_PHRASE.match(first)
        variant = VARIANT_OF.search(first)
        if solid and " " in solid.group(1).strip() or variant and variant.group(3):
            noise[word] = "solid"
        elif solid:
            spelled[word] = solid.group(1).strip()
        elif variant and variant.group(1).lower() == "umlauted form":
            # The umlauted form is the spoken standard (ভেজা, মুঠো): the word it is a form of is folded into it.
            umlauted[variant.group(2)] = word
        elif variant:
            spelled[word] = variant.group(2)
        elif all(DIALECT_TAGS & set(s.get("tags", ())) for s in senses):
            noise[word] = "dialect"
        elif (word not in NAMES_KEPT and any(pos == "name" and any(PERSON_NAME.search(g) for s in ss for g in s.get("glosses", ()))
                                             for pos, ss in rows)):
            noise[word] = "name"
        elif PLACE.match(first):
            noise[word] = "place"
        elif letter_names(word) and ACRONYM_GLOSS.match(first):
            noise[word] = "letters"
        elif PIECE.search(first):
            noise[word] = "piece"
        elif counted_solid(word, kinds) or "verb" not in kinds[word] and written_solid(word, counts):
            noise[word] = "solid"
        elif "verb" not in kinds[word] and demonstrative_solid(word, counts, kinds):
            noise[word] = "solid"
        elif word in INDUCED_NOT_WORDS and word not in NAMES_KEPT:
            noise[word] = "name"
        elif given and word not in NAMES_KEPT and (not common or all(LITERARY_TAGS & set(s.get("tags", ())) for s in common)):
            noise[word] = "name"
        elif TITLE.search(first):
            noise[word] = "title"
        elif PEOPLE.search(first):
            noise[word] = "people"
        elif NAME_PART.search(first):
            noise[word] = "name"
        elif RELIGIOUS.search(first) or GOD.search(glosses):
            noise[word] = "religious"
        elif VULGAR_TAGS & set(senses[0].get("tags", ())) or VULGAR.search(first) or any(
                "slur" in s.get("tags", ()) for s in senses):
            noise[word] = "vulgar"
        elif first.lower() in GREEK_LETTERS or DIGIT_LETTERS.match(first):
            noise[word] = "letters"
        else:
            if given and word not in NAMES_KEPT:
                named[word] = {p for s in common for g in s.get("glosses", ()) for p in gloss_phrases(g)}
            if borrowed.get(word) in ("Hindustani", "Urdu", "Hindi"):
                urdu.add(word)
    for word in NOISE_BY_HAND:
        noise[word] = "hand"
    # Two spellings of one word the pack has as two (উড়া and ওড়া "to fly", দেওয়াল and দেয়াল): one is folded into the other,
    # when they mean alike or one is of BENGALI_WORDS.
    for word in sorted(kinds):
        for other in sorted(spelled_alike(word, kinds[word])):
            if (other in kinds and word not in noise and other not in noise and word not in spelled and other not in spelled
                    and (set(phrases[word]) & set(phrases[other]) or other in BENGALI_WORDS or word in BENGALI_WORDS)):
                rare, common = sorted((word, other), key=lambda w: (counts.get(w, 0), w))
                # The standard spellings: the verb's vowel unraised (ওড়া, not উড়া), the noun's -ো (টুকরো, not টুকরা).
                if "verb" in kinds[word] and other == raised(word) or word.endswith("া") and other == word[:-1] + "ো":
                    rare, common = word, other
                    if "verb" in kinds[word] and other == raised(word):
                        rare, common = other, word
                if not hand_made(rare):
                    spelled[rare] = common
    for word, standard in umlauted.items():
        if word in kinds and not hand_made(word) and word not in spelled and standard not in spelled:
            spelled[word] = standard
    # Two spellings of one word glossed alike that the rules above do not tell (পশ্চিমী and পশ্চিমা, জুম্মা and জুমা,
    # গার্মেন্ট and গার্মেন্টস): two letters apart at most, the rarer folded into the commoner.
    for word, other in glossed_alike(kinds, entries):
        if word in noise or other in noise or word in spelled or other in spelled:
            continue
        rare, common = sorted((word, other), key=lambda w: (counts.get(w, 0), w))
        if not hand_made(rare):
            spelled[rare] = common
    by_phrase = defaultdict(set)
    for word, ps in phrases.items():
        for phrase in ps:
            by_phrase[phrase].add(word)
    loans = {}
    for word, ps in sources.items():
        if word in noise or word in spelled or word in LOANS_KEPT:
            continue
        for phrase in ps:
            if any(len(e) >= 3 and zipf.get(e, 0) >= ENGLISH_ZIPF and sounds_like(word, e) for e in phrase.split()):
                loans[word] = phrase
                break
    # Past the courses written: a loan of any sense's English (or one Wiktionary says English lends), which loses to a
    # Bengali word glossed alike in any sense, or is glossed as English used in a phrase only.
    late = {}
    for word, ps in everywhere.items():
        if word in noise or word in spelled or word in LOANS_KEPT:
            continue
        if word in loans:
            late[word] = loans[word]
            continue
        if borrowed.get(word) == "English" and ps:
            late[word] = ps[0]
            continue
        for phrase in ps:
            if any(len(e) >= 3 and zipf.get(e, 0) >= ENGLISH_ZIPF and sounds_like_loosely(word, e, phrase) for e in phrase.split()):
                late[word] = phrase
                break
    for word, phrase in loans.items():
        native = [w for w in by_phrase[phrase] if w != word and w not in loans and w not in noise and w in kinds]
        if any(counts.get(w, 0) >= LOAN_SYNONYM * counts.get(word, 0) for w in native):
            noise[word] = "loan"
    every_loan = set(loans) | set(late)
    for word in sorted(late):
        if word in noise:
            continue
        n = counts.get(word, 0)
        said = {w for p in phrases[word] for e in {p} | english_bases(p) for w in translations.get(e, ())}
        native = {w for p in phrases[word] for w in by_phrase[p] | said if w != word and w in kinds and w not in noise
                  and (w not in every_loan or counts.get(w, 0) >= KNOWN_LOAN * n)}
        rows = [s for pos, ss in entries[word] if pos != "name" for s in ss]
        if any(counts.get(w, 0) >= LOAN_SYNONYM * n for w in native) or LOAN_PHRASE.search(" ".join(rows[0].get("glosses", []))):
            noise[word] = "loan"
    for word in sorted(named):
        if word not in noise and any(counts.get(w, 0) >= NAME_SYNONYM * counts.get(word, 0) for p in named[word]
                                     for w in by_phrase[p] if w != word and w in kinds and w not in noise):
            noise[word] = "name"
    for word in sorted(urdu):
        if word in noise or word in spelled:
            continue
        native = {w for p in phrases[word] for w in by_phrase[p] if w != word and w in kinds and w not in noise
                  and w not in urdu and w not in every_loan}
        if any(counts.get(w, 0) >= URDU_SYNONYM * counts.get(word, 0) for w in native):
            noise[word] = "urdu"
    # The spelled word as its own spelling folds it (a chain: ব্লাক of ব্ল্যাক, an English word); the form of a word the pack
    # lacks (লজ্জায় of লজ্জা, which the corpus shows) is no word of the pack, and goes where its spelling takes it.
    out = {}
    for variant, word in spelled.items():
        seen = {variant}
        while word in spelled and word not in seen:
            seen.add(word)
            word = spelled[word]
        word = SPELLINGS.get(word, word)
        if word in noise:
            noise[variant] = noise[word]
        elif word in kinds and word != variant and word not in spelled:
            out[variant] = word
        elif word not in kinds:
            noise[variant] = "form"
            out[variant] = word
    return out, noise


def sounds_like_loosely(word, english, phrase):
    """
    sounds_like, and with English s said z after a vowel (ট্যুরিজম, tourism; সিকিউরিটিজ) and du said ju (গ্রাজুয়েট,
    graduate), and for a word of one consonant only when it is glossed as that English word alone (হুক "hook").
    """
    if sounds_like(word, english):
        return True
    key = sound_key(word)
    spoken = re.sub("du", "ju", re.sub("(?<=[aeiouy])s", "z", english))
    if spoken != english and (len(key) >= 2 or key in ("T", "D")) and key in english_keys(spoken):
        return True
    return len(key) == 1 and phrase == english and key in english_keys(english) | english_keys(spoken)


def edit_distance(a, b, most=2):
    """The letters (code points) [a] and [b] are apart, or more than [most]."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def glossed_alike(kinds, entries):
    """
    The pairs of the pack's words with one first meaning (its phrases alike) that are two letters apart at most, and
    start alike or with a sibilant or a vowel each (ষোলো and সোলো, একাডেমি and আকাদেমি; not করা and হরা).
    """
    groups, firsts = defaultdict(list), defaultdict(list)
    for word in sorted(kinds):
        # A language's name is a word (ইংরাজি and ইংরেজি "English (language)").
        senses = [s for pos, ss in entries.get(word, ()) if pos != "name" for s in ss] or [
            s for pos, ss in entries.get(word, ()) for s in ss]
        if len(word) < 3 or not senses:
            continue
        phrases = [p for g in senses[0].get("glosses", ()) for p in gloss_phrases(g)]
        if phrases:
            groups[tuple(sorted(set(phrases)))].append(word)
            firsts[phrases[0]].append(word)
    out = set()
    # Glossed alike two letters apart at most, or but for the first meaning one letter apart (তৈল "oil; lubricant", তেল "oil").
    for grouped, most in ((groups, 2), (firsts, 1)):
        for key, words in sorted(grouped.items()):
            if len(words) > 6:
                continue
            for i, a in enumerate(words):
                for b in words[i + 1:]:
                    if (edit_distance(a, b) <= most and not (kinds[a] ^ kinds[b]) & {"verb"}
                            and (a[0] == b[0] or {a[0], b[0]} <= set("সশষ") or {a[0], b[0]} <= VOWELS)):
                        out.add((a, b))
    return sorted(out)


# A demonstrative or a quantity and the word it goes with written as one (এবিষয়ে, এপর্যন্ত, একারণে, এবছর, ঐদিন, এককথায়,
# গতমাসে): the word a case form, a unit (COUNTED), or no noun, and SOLID_TIMES as common as both.
SOLID_HEADS = ("এ", "ঐ", "ওই", "এই", "সে", "সেই", "যে", "ও", "এক")
COUNT_HEADS = ("গত", "প্রতি", "আগামী", "বিগত", "কয়েক")


def demonstrative_solid(word, counts, kinds):
    n = counts.get(word, 0)
    for head in SOLID_HEADS + COUNT_HEADS:
        rest = word[len(head):]
        if not word.startswith(head) or len(rest) < 3 or rest[0] in VOWEL_SIGNS or rest[0] == "্" or rest.startswith("ভাব"):
            continue
        unit = any(rest == u or rest.startswith(u) and rest[len(u):] in CASE_TAILS for u in COUNTED)
        if head in COUNT_HEADS:
            if unit:
                return True
            continue
        if counts.get(rest, 0) < SOLID_TIMES * n:
            continue
        inflected = rest not in kinds and any(rest.endswith(t) and rest[:-len(t)] in kinds for t in CASE_TAILS)
        if head == "এক":
            if inflected:
                return True
        elif unit or inflected or kinds.get(rest, set()) & {"postp", "det"} and not kinds[rest] & {"noun", "adj", "verb"}:
            return True
    return False


CASE_TAILS = ("ে", "য়", "তে", "ের", "কে", "র", "য়ে")


def adjective_solid(word, counts, kinds):
    """
    Whether [word], a word the corpus has and the pack lacks, is an adjective, number or adverb and a noun written as one
    (ছোটভাই, দুচোখ, এতদূর), each SOLID_TIMES as common as it and common itself (SOLID_SHARE).
    """
    n = counts.get(word, 0)
    for i in range(2, len(word) - 1):
        head, last = word[:i], word[i:]
        if (kinds.get(head, set()) & {"adj", "num", "det", "adv"} and "noun" not in kinds[head]
                and "noun" in kinds.get(last, ()) and len(last) >= 3 and last not in SUFFIXES
                and last[0] not in VOWEL_SIGNS and last[0] != "্"
                and min(counts.get(head, 0), counts.get(last, 0)) >= max(SOLID_SHARE, SOLID_TIMES * n)):
            return True
    return False


def case_compound(word, kinds):
    """
    Whether [word], a word the corpus has and the pack lacks, is a case form of words written as one (কৃষিক্ষেত্রে,
    সভাকক্ষে, শেষপ্রান্তে, আক্রমণভাগের), its last a noun of the pack; not an adverb in -ভাবে (বৈজ্ঞানিকভাবে).
    """
    for tail in CASE_TAILS:
        stem = word[:-len(tail)]
        if not word.endswith(tail) or len(stem) < 4 or stem[-1] == "্":
            continue
        for i in range(2, len(stem) - 1):
            head, last = stem[:i], stem[i:]
            if (len(last) >= 3 and last != "ভাব" and kinds.get(last, set()) & NOMINAL_KINDS and last + tail not in kinds
                    and (len(head) >= 3 and head in kinds or head in PREFIXES) and last[0] not in VOWEL_SIGNS
                    and last[0] != "্"):
                return True
    return False


def written_solid(word, counts):
    """Whether [word] is two words written as one (মনেহয়, শেষপর্যন্ত): each SOLID_TIMES as common as it, one very common."""
    n = counts.get(word, 0)
    return any(min(counts.get(word[:i], 0), counts.get(word[i:], 0)) >= max(SOLID_SHARE, SOLID_TIMES * n)
               and max(counts.get(word[:i], 0), counts.get(word[i:], 0)) >= SOLID_TOP
               for i in range(2, len(word) - 1) if word[i:] not in SUFFIX_WORDS)


def spelled_alike(word, ks):
    """[word]'s other spellings that are the pack's words too: ি for ী, a verb's raised vowel, -া for -ো, ওয়া for য়া, ং for ঙ."""
    out = {other_i(word)} if other_i(word) else set()
    at = first_vowel(word) if "verb" in ks else None
    if at is not None and word[at] in "োেওএ":
        out.add(raised(word))
    if word.endswith("া"):
        out.add(word[:-1] + "ো")
    out |= {word.replace(a, b) for a, b in (("ওয়া", "য়া"), ("ং", "ঙ")) if a in word}
    return out - {word}


def counted_solid(word, kinds):
    """Whether [word] is a number and a counted word written solid (পাঁচবার, তিনদিন), not one (একবার "once")."""
    return any(word.endswith(unit) and word[:-len(unit)] != "এক" and "num" in kinds.get(word[:-len(unit)], ())
               for unit in COUNTED)


def induced_noise(unexplained, kinds, counts):
    """
    The corpus's words the pack lacks that are no words ([unexplained]: form -> count): English (ইয়াং, লুক), English letters,
    phrases written solid (মনেহয়, তারমানে), and pieces of longer words (মূলক, কারী).
    """
    zipf = english_zipf()
    keys = defaultdict(float)
    for english, z in zipf.items():
        if len(english) >= 3:
            for key in english_keys(english):
                keys[key] = max(keys[key], z)
    out = {}
    endings, starts = defaultdict(float), defaultdict(float)
    for form, n in counts.items():
        for i in range(2, len(form) - 1):
            if form[i:] in unexplained and form[:i] in kinds and i >= 3:
                endings[form[i:]] += n
            if form[:i] in unexplained and form[i:] in kinds and len(form) - i >= 3:
                starts[form[:i]] += n
    for form, n in unexplained.items():
        if len(form) < INDUCED_LENGTH:
            continue
        key = sound_key(form)
        if len(key) >= 2 and keys.get(key, 0) >= INDUCED_ENGLISH_ZIPF and ENGLISH_LOOK.search(form):
            out[form] = "english"
        elif letter_names(form):
            out[form] = "letters"
        elif (written_solid(form, counts) or demonstrative_solid(form, counts, kinds) or case_compound(form, kinds)
              or counted_solid(form, kinds) or adjective_solid(form, counts, kinds)
              or form.endswith("গুণ") and "num" in kinds.get(form[:-len("গুণ")], ())):
            out[form] = "solid"
        elif max(endings[form], starts[form]) >= PIECE_TIMES * n:
            out[form] = "piece"
    return out


# A place's gloss (Andhra Pradesh "(a state in southeastern India, where Telugu is the primary language)").
PLACE_GLOSS = re.compile(r"\((?:a |an |the )?(?:[a-z]+ )?(?:state|province|district|city|town|country|region|village)\b")
# The plural and collective endings a noun takes in writing (সদস্যগণ, সদস্যবৃন্দ, প্রতিষ্ঠানসমূহ, নিয়মাবলী, তথ্যাদি): past the
# courses written such a word is its noun's form. After a consonant the vowel of -আবলী and -আদি joins it as a sign.
COLLECTIVES = ("গণ", "বৃন্দ", "সমূহ", "সমুহ", "মণ্ডলী", "বর্গ")
JOINED_COLLECTIVES = ("াবলী", "াবলি", "াদি")
# Collectives that are words of their own: জনগণ "the people", not জন's; দীপাবলি "Diwali", not দীপ's.
COLLECTIVE_WORDS = {"জনগণ", "দীপাবলি", "দীপাবলী"}


def collectives(kinds, counts, noise):
    """The corpus's collective forms of the pack's nouns (COLLECTIVES): form -> noun."""
    out = {}
    for word in sorted(kinds):
        if not kinds[word] & {"noun"} or len(word) < 2 or word in noise:
            continue
        made = [word + c for c in COLLECTIVES]
        if not vowel_final(word) and word[-1] != "্":
            made += [word + c for c in JOINED_COLLECTIVES]
        for form in made:
            if form in counts and form not in COLLECTIVE_WORDS and not hand_made(form) and form not in out:
                out[form] = word
    return out


def borrowings(dictionaries):
    """The words Wiktionary's Bengali etymologies say are borrowed, and from which language: word -> language."""
    path = os.path.join(dictionaries, "kaikki.org-dictionary-Bengali.jsonl.gz")
    if not os.path.exists(path):
        return {}
    import gzip
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            match = BORROWED.search(entry.get("etymology_text") or "") or re.search(
                r"\b(?:Borrowed|borrowing) from (English)\b", entry.get("etymology_text") or "")
            if match and entry.get("word"):
                out.setdefault(unicodedata.normalize("NFC", entry["word"]), match.group(1))
    return out


def translations(dictionaries):
    """
    The Bengali words English Wiktionary gives for its English words (its translations tables): English word -> Bengali
    words. Read with gzip and grep, which are many times faster than reading the whole dump here.
    """
    import subprocess
    path = os.path.join(dictionaries, "kaikki.org-dictionary-English.jsonl.gz")
    out = defaultdict(set)
    if not os.path.exists(path):
        return out
    unzip = subprocess.Popen(["gzip", "-dc", path], stdout=subprocess.PIPE)
    lines = subprocess.run(["grep", "-F", '"code": "bn"'], stdin=unzip.stdout, capture_output=True, text=True).stdout
    unzip.wait()
    for line in lines.splitlines():
        entry = json.loads(line)
        if entry.get("lang_code") != "en":
            continue
        for t in entry.get("translations", []) + [t for s in entry.get("senses", []) for t in s.get("translations", [])]:
            if t.get("code") == "bn" and t.get("word"):
                out[entry["word"].lower()].add(unicodedata.normalize("NFC", t["word"]))
    return out


def english_bases(word):
    """An English word's singular and, of a word in -ing, its verb (jokes joke, securities security, washing wash)."""
    out = set()
    if " " in word:
        return out
    if word.endswith("ies"):
        out.add(word[:-3] + "y")
    elif word.endswith("s") and not word.endswith("ss"):
        out.add(word[:-1])
    if word.endswith("ing") and len(word) > 5:
        out |= {word[:-3], word[:-3] + "e"}
    return out


def lexicon(dictionaries):
    """The pack's words by kind, its forms tables (form -> words), and the words that are only names."""
    kinds, table, names, _ = pack_words(dictionaries)
    return kinds, table, names


def pack_words(dictionaries, counts=None):
    """
    lexicon's words, tables and names, and the spellings folded into words (variant -> word). With the corpus's [counts],
    the pack's noise (pack_noise) is left out with the names, and the spellings it glosses as variants are folded too.
    """
    db = sqlite3.connect(os.path.join(dictionaries, "bn-en.sqlite"))
    kinds = defaultdict(set)
    names = set()
    entries = defaultdict(list)
    for word, pos, senses in db.execute("SELECT word_lc, pos, senses FROM entries ORDER BY id"):
        if " " in word or "-" in word:
            continue
        entries[word].append((pos, json.loads(senses)))
        # A language's name is an everyday word (বাংলা), and so is a month's or a festival's (বৈশাখ, ঈদ, বড়দিন "Christmas");
        # other names are left out, a place's too where its gloss names its language (অন্ধ্রপ্রদেশ, past the courses written).
        if pos == "name" and any(("language" in g and (counts is None or not PLACE_GLOSS.search(g))) or OCCASION.search(g)
                                 for s in json.loads(senses) for g in s.get("glosses", [])):
            pos = "noun"
        if pos == "name":
            names.add(word)
        elif pos in WORD_KINDS and word not in NOT_WORDS:
            kinds[word].add(pos)
    for word, kind in BENGALI_WORDS.items():
        kinds[word].add(kind)
    spellings = dict(SPELLINGS)
    if counts is not None:
        spelled, noise = pack_noise(kinds, entries, counts, borrowings(dictionaries), translations(dictionaries))
        spellings = {**spelled, **collectives(kinds, counts, noise), **SPELLINGS}
        for word, why in noise.items():
            kinds.pop(word, None)
            if why != "form":
                names.add(word)
        for word in LATE_FORMS:
            kinds.pop(word, None)
    # A spelling the pack has as a word of its own is folded into the word it spells (ভাল into ভালো), its table too.
    folded = {variant: word for variant, word in spellings.items() if variant in kinds and word in kinds}
    for variant in folded:
        del kinds[variant]
    table = defaultdict(set)
    for form, lemma in db.execute("SELECT form_lc, lemma FROM forms"):
        lemma = folded.get(lemma, lemma)
        # The pronouns' tables (and the demonstratives', which file এটা, এটি, এগুলো under one another) are BENGALI_FORMS'.
        if (" " in lemma or "-" in lemma or lemma not in kinds or form == lemma or (form, lemma) in WRONG_LINKS
                or lemma in PRONOUNS or form in BENGALI_FORMS):
            continue
        table[form].add(lemma)
    return kinds, table, names - set(kinds), spellings


NOMINAL_KINDS = {"noun", "adj", "num", "classifier", "det"}


def word_forms(word, ks, table_of, words=(), weak=()):
    forms = set()
    if ks & NOMINAL_KINDS:
        forms |= nominal_forms(word)
    if "verb" in ks:
        if word in weak:
            forms |= {word + t for t in VERBAL_NOUN_TAILS}
        else:
            forms |= (verb_forms(word, table_of.get(word, ()), words) if word in table_of
                      else untabled_verb_forms(word) | verb_forms(word, (), words))
    return forms


def weak_verbs(kinds, table_of, counts):
    """
    The pack's verbs without a table that the corpus writes in fewer than INDUCED_FORMS telling forms (or more, seldom):
    past the courses written their forms by rule are not theirs (হামাস "Hamas" no form of হামানো, নিবাস of নেবানো, সিকার
    of সেকা), only their verbal noun's.
    """
    out = set()
    for word, ks in kinds.items():
        if "verb" not in ks or word in table_of or hand_made(word):
            continue
        made = untabled_verb_forms(word) | verb_forms(word, (), kinds)
        telling = {f for f in made if f in counts and f.endswith(STEM_TELLING + CAUSATIVE_TELLING)}
        if len(telling) < INDUCED_FORMS or math.fsum(counts[f] for f in telling) < INDUCED_VERB:
            out.add(word)
    return out


def tail_cost(word, form):
    """How many endings [form] adds to [word]: none, a case or plural ending, or a classifier and its case (two)."""
    if not form.startswith(word):
        return 1
    tail = form[len(word):]
    return 0 if not tail else 2 if tail.startswith(tuple(CLASSIFIERS)) else 1


def with_clitics(forms):
    """The forms with the clitics -ই and -ও, which after a consonant is also written -ো (আবারো, এখনো)."""
    return set(forms) | {f + c for f in forms for c in CLITICS} | {f + "ো" for f in forms if not vowel_final(f)}


def unclitic(form):
    """The form without the clitic -ই or -ও it may end in (দেশেই, আমিও, যাবেই)."""
    return {form[:-1]} if len(form) > 2 and (form[-1] in "ইও" or form[-1] == "ো" and not vowel_final(form[:-1])) else set()


def variants(kinds, made, spellings=SPELLINGS):
    """
    Other spellings of the pack's words that texts write: variant -> word. Each word written with ি or ী in the other
    letter (শ্রেণি of শ্রেণী, দাদি of দাদী, বাড়ী of বাড়ি), as the spelling reform and older texts write it, and a verb
    with its first vowel raised as Bangladesh writes it (বুঝা of বোঝা, উঠানো of ওঠানো). Not when the variant is a word of
    the pack, a spelling or form of SPELLINGS and BENGALI_FORMS, or another word's form ([made]: form -> words, as জমির,
    জমি's genitive, is no spelling of জমীর "heart"); a word with both letters has none.
    """
    out = defaultdict(set)
    for word, ks in kinds.items():
        spelled = {other_i(word)} if other_i(word) else set()
        at = first_vowel(word) if "verb" in ks else None
        if at is not None and word[at] in "োেওএ":
            spelled.add(raised(word))
        for variant in spelled:
            if (variant not in kinds and variant not in spellings and variant not in BENGALI_FORMS
                    and not made.get(variant, set()) - {word}):
                out[variant].add(word)
    return {variant: next(iter(words)) for variant, words in out.items() if len(words) == 1}


# Letters texts write for one another, by slip or habit: ন for ণ (আক্রমন), ু for ূ (রুপ), ি for ী, ত for ৎ (বিদ্যুত),
# স্ট for ষ্ট (পোস্ট), ংক for ঙ্ক (আতংক), no chandrabindu (খুজে), অ + া for আ (অামি), and a visarga for a colon after a
# word (বলেছেনঃ).
SLIPS = [("অা", "আ"), ("ণ", "ন"), ("ূ", "ু"), ("ী", "ি"), ("ঈ", "ই"), ("ঊ", "উ"), ("ৎ", "ত"), ("ষ্ট", "স্ট"), ("ঙ্ক", "ংক"),
         ("ঙ্গ", "ংগ"), ("ঁ", "")]


def slipped(form):
    """[form] as written with every slip of SLIPS, the one spelling of all its slips."""
    for a, b in SLIPS:
        form = form.replace(a, b)
    return form[:-1] if form.endswith("ঃ") else form


def slip_of(form, right):
    """
    Whether [form] is [right] written with slips (SLIPS): either way for the vowels, ৎ and ষ্ট (ভুল and ভূল, পোস্ট and
    পোষ্ট), but only ন for ণ, no chandrabindu for one, and অ + া for আ (করুণ "pitiful" is no slip of করুন).
    """
    return (form != right and slipped(form) == slipped(right) and form.count("অা") >= right.count("অা")
            and form.count("ণ") <= right.count("ণ") and form.count("ঁ") <= right.count("ঁ"))


def other_i(word):
    """[word] with ি for ী or ী for ি, if it has only one of them."""
    for a, b in (("ী", "ি"), ("ি", "ী")):
        if a in word and b not in word:
            return word.replace(a, b)
    return None


# A word the corpus has and the pack lacks (induce): a noun (or adjective) when written bare INDUCED_BARE times (of the
# corpus's words), or INDUCED_LONE times when the corpus has it in no other form; a verb when INDUCED_FORMS of its telling
# forms by rule, which no noun has (a participle, a progressive, a future, an infinitive), are written INDUCED_VERB times in
# all. At least INDUCED_LENGTH letters and signs (not এম, বি).
INDUCED_BARE = 1e-6
INDUCED_LONE = 4e-6
INDUCED_FORMS = 3
INDUCED_VERB = 2e-6
INDUCED_LENGTH = 3
# A noun the corpus shows is rarer than INDUCED_PLAIN only when made of the pack's words (built_of): the rare ones that are
# not are names, places and English, mostly.
INDUCED_PLAIN = 6e-6
PREFIXES = set("অ অন অনা অপ অভি অব উপ পরি প্র প্রতি বি সু দুঃ দুর দুস নি নির নিঃ পুনঃ পুনর সহ স্ব সম সর্ব মহা অতি "
               "অন্তঃ অন্তর বহিঃ উৎ উদ আন্তঃ".split())
SUFFIXES = set("তা ত্ব ী ি ক কারী কারক মূলক ভাবে গত জনক পূর্ণ শীল হীন ময় বান মান প্রাপ্ত ধারী বাদ বাদী বিদ কর্মী জীবী দার "
               "ওয়ালা খানা গিরি পনা মি ামি তে ের কে রা দের িক ীয় কৃত".split())
CASE_ENDINGS = ("ে", "য়", "র", "ের", "তে", "কে", "ও", "ই")
PLACE_ENDINGS = ("পুর", "গঞ্জ", "নগর", "বাড়ী", "বাড়ি", "হাট", "তলী", "গাছা", "ছড়ি", "খালী", "খালি", "দিয়া", "কান্দি", "ঘাট",
                 "গাঁও", "পাড়া", "নদী", "চর", "দহ", "ডাঙা", "ডাঙ্গা")
# The tails that make a verb's telling forms, on a consonant stem (জমছে, জমতে, জমবে) and a causative's (পাল্টিয়ে, পাল্টাচ্ছে).
STEM_TELLING = ("ছে", "ছেন", "ছিল", "ছিলেন", "ছিলাম", "তে", "বে", "বেন", "লো", "লেন", "লাম", "তাম", "তেন", "েছে", "েছেন", "েছিল")
CAUSATIVE_TELLING = ("িয়ে", "িয়েছে", "িয়েছেন", "িয়েছিল", "াচ্ছে", "াচ্ছেন", "াচ্ছিল", "াতে", "াবে", "াবেন", "ালো", "ালেন",
                     "ানো", "ানোর")
# A form ending so is a verb's, no noun's.
NOT_NOUN = ("িয়ে", "েছে", "েছেন", "েছিল", "েছিলেন", "চ্ছে", "চ্ছেন", "চ্ছিল", "ছেন", "ছিলেন", "ছিলাম", "বেন", "লেন", "তেন",
            "লাম", "তাম")
# Names, English words of names (অফ, দ্য) and abbreviations the corpus has that the pack does not: no words for induce. Their
# forms (হাসিনার, ফেসবুকে) are theirs.
INDUCED_NOT_WORDS = set("""
বিএনপি আহমেদ সৌদি মোহাম্মদ আওয়ামী নিউ আবু এন্ড ইয়র্ক অ্যান্ড জামায়াত জর্জ হযরত আবুল আমিন ইন্টারন্যাশনাল টাইমস ওবামা
ন্যাশনাল টুইটার ইউটিউব বিবিসি দ্য দ্যা ওয়া উদ্দিন মাহমুদ আবদুল মির্জা জেমস মুজিবুর তারেক রিয়াল ইউপি নারায়ণগঞ্জ এইচ রানা
টাঙ্গাইল মুম্বাই মোঃ হাসিনা হাসিনার আওয়ামীলীগ মাইকেল নিউইয়র্ক আবদুল্লাহ সেলিম ইউনাইটেড চাঁদপুর মাওলানা মেসি মায়ানমার
পিটার জামাত হোয়াইট কোরআন মাদ্রিদ রবার্ট আক্তার ইসরাইল ওবায়দুল সাল্লাল্লাহু ইন্ডিজ বার্সেলোনা গাজা ফখরুল ডটকম ফরিদপুর জ্যাক
ডাঃ কিম ফেনী কিং স্টেট সুনামগঞ্জ গ্রেট আলাইহি রাঃ মুহাম্মাদ রাইট বিজিবি ছাত্রদল নর্থ মিরপুর রাসূল ওয়েস্ট ওয়ার্ল্ড সান ইবন
ওয়ান ম্যান রেড ব্ল্যাক ইয়া গাজীপুর হুমায়ূন ইসি আইসিসি দুদক আইপিএল ইউনেস্কো নাসা আইএস বিডি ইউএস এমএনএ সাউথ রাজীব হেনরি
শর্মা আসাদ ফেইসবুক হাজী ব্লু বেঙ্গল সেন্ট্রাল মেরি রুবেল এক্সপ্রেস দুবাই শামীম শাকিব সিদ্দিকী জর্ডান জাকির কাপুর লিটন
লক্ষ্মীপুর জিয়াউর নরেন্দ্র তামিম মুফতি ডেইলি জামালপুর কার্ল নাটোর সিরাজগঞ্জ শেরপুর গোপালগঞ্জ সানি রাসূলুল্লাহ নুরুল
রাজবাড়ী বাবুল লাহোর স্টিভ মোশাররফ করাচি টনি ইস্ট স্মিথ দিল্লী ফিলিপ রিও চাঁপাইনবাবগঞ্জ জেরুজালেম গাইবান্ধা থ্রি মাইক্রোসফট
কিশোরগঞ্জ মেহেদী মার্টিন হায়দার জনি অ্যাপল হবিগঞ্জ মাশরাফি ক্রিস মাহবুব মুসা হোসাইন নীলফামারী খালিদ শাহজালাল রোনালদো উত্তরা
আব্দুর নাসিম নিক ফ্রাঙ্ক মুহম্মদ রিজভী জলিল অজয় রাজু আবদুর রফিক কোহলি মাগুরা আশরাফুল মঞ্জু খাতুন হাফিজ আহমাদ বরগুনা
এডওয়ার্ড মেহেরপুর ঝালকাঠি শামসুল বাশার সঞ্জয় এরিক জেন মুন্সীগঞ্জ আল্লামা আর্থার সজীব ওয়েন নেইমার ব্রায়ান মুন টোয়েন্টি
লিটল হিউম্যান গোল্ডেন গ্রিন বিগ আল্লাহ্‌ আল্লাহ্‌র আল্লাহ্ আল্লা হুসাইন বিসিবি ফক্স ম্যানচেস্টার টোকিও জোসেফ সনি সিনহা
মানিকগঞ্জ তিব্বত প্র আলিয়া সিলভা মাউন্ট টেক্সাস হোমস সিনা মান্না গীতা কেভিন শাহজাহান মন্ডল রাজ্জাক স্যামসাং উল্লাহ বুখারী
আলিম আমর সুনীল বারাক মিয়া মিয়ার পটুয়াখালী বিসিএস হালিম ভিক্টর কিউ পিপলস ড্যানিয়েল রিয়েল রনি মিশেল নরসিংদী নিকোলাস
ব্যানার্জী লালমনিরহাট নিউটন চার্লি উইথ জাকার্তা স্টিফেন সারাহ ক্যাটরিনা নাজমুল ভিক্টোরিয়া হাকিম ফরিদ স্কট আওয়ার ববি আনিসুল
রণবীর জাহিদ হুসেইন জিবি ম্যাক্স জ্যাকসন মল্লিক মান্নান ফ্রান্সিস নিও সিসি মাসুম জব্বার বেনাপোল মিসর কোরান ত্রিনিদাদ সাদিক
ডিন ফজলুল রফিকুল উমা আরা ডেনিস জাজিরা চোপড়া এলিজাবেথ অপু নাসের ব্রাউন কাসেম মেলবোর্ন বিএসএফ নড়াইল মাদারীপুর কায়েদা এএফসি
মরক্কো আইনস্টাইন শিকাগো রাঙ্গামাটি আলহাজ্ব সাঃ পিরোজপুর সৌরভ আলাউদ্দিন মোহাম্মাদ প্রিয়া সাব্বির পটার টুডে দীপিকা দোহা মিরাজ
অভিজিৎ রিক য়ে কর্ণফুলী স্যাম আমিনুল ওয়াজেদ সামাদ লিওনেল ইনু ডিএমপি রজার প্রিয়াঙ্কা শরীয়তপুর চুয়াডাঙ্গা আজিজুল মনিরুল
রিয়া ইভান মিজানুর মিমি রঞ্জিত কালীগঞ্জ মুরসি ইইউ স্টুয়ার্ট শ্রীমঙ্গল মির্জাপুর ফাই ওয়ে কুইন ফাইভ লাস্ট আরিফুল আকরাম ম্যাক
সিদ্ধার্থ গ্রে আমজাদ সাইমন মিনা রউফ মালেক জিমি ম্যারি সিইসি হুসেন তারিক আবেদীন বিবেকানন্দ ডেল ভুট্টো মিলস ডিবি মুশফিক সাংহাই
যুবদল টেকনাফ রায়পুর মেহের কঙ্গো লরা নাইন সেভেন ফোর সিক্স নওয়াজ তোফায়েল রবিন তাআলা সুভাষ বিপিএল রুহুল জামান এনামুল সালাহ
এমা পটিয়া তায়ালা মাহমুদুর হিলারি রুনি টমাস হান্নান রামু মনু মতিউর বকর সাত্তার সৈয়দপুর ক্যাথরিন হায়াত লাস আসসালামু শাহ্
সালাহউদ্দিন গৌরীপুর নাহার রুমি জসিম কোলকাতা খাঁ কাও বাচ্চু বচ্চন শওকত তাহের লিয়াকত রেহমান গোমেজ মতিঝিল রামপাল গ্রামীণফোন
নাছির জ্যাকব কুলাউড়া নেলসন ড্যান রাজাপুর খলিল জোন্স রিপন সিজার ঐশ্বরিয়া রাঙামাটি মোহাম্মদপুর অ্যান্ডি আবূ মশিউর লিও এডি
ব্র্যাক জ্যামাইকা সালাউদ্দিন আনু দুলাল সাইদ আলতাফ লাইগা ওয়েলস প্যাট্রিক আতাউর টেড নূরুল রাফায়েল চকরিয়া হান এরদোগান
ওয়ালটন লিন রঞ্জন উইমেন ইডেন ঢাবি উমর পলি ফুলবাড়ী বার্ন ক্রুজ রাইটস মহেশখালী জাসদ ডিউক খিত জাস্টিন বিডিআর সুজন অ্যালেক্স
দৌলতপুর তানিয়া টেন বুশ জেফ আনাস অ্যালান ইমন জুলিয়ান কিংস স্টিভেন ওয়াং সিরাজুল গর্ডন ইবি মোশারফ নোমান চেলসি ম্যাট জেএমবি
মওদুদ সিএনএন শহীদুল্লাহ জুলফিকার শেখর সিআইএ জহির নিসা স্টার্ক আহলে সাং সিয়েরা ইউকে কামরান জেদ্দা মুস্তাফা কাপ্তাই ফিতর শচীন
ইভা টিপু রায়ান কাবা টোবাগো তপন রাব্বি আইরিন ওয়াকা হাবিবুর ভিনসেন্ট আন্দ্রে বোস্টন ইউনিসেফ মেনন ফ্রান্সিসকো জায়েদ এফবিআই
গেইল রিমা গনি কেরি শ্রীপুর ভালুকা ক্লিনটন আর্সেনাল ছাতক তিমুর রাউল এথেন্স লাদেন ওয়ার্নার সিউল হাটহাজারী মজিদ হেলাল প্রণব
বেঞ্জামিন পাবলো ওয়ার্ডপ্রেস জীবনানন্দ জগন্নাথপুর বেনজীর অ্যা ওয়াহিদ হাওয়ার্ড আলবার্ট তসলিমা জেসন নাহিদ পিট মুকুল আনোয়ারা
মোয়াজ্জেম ফজলুর এমিলি উইলসন হিমু ইউএন মুজিবনগর ব্যাঙ্গালোর সান্তা রাবি আফজাল ইন্না মোরালেস টেলিগ্রাফ আমাজন এলিস মিন্টু
জয়পুরহাট ইন্দিরা কারেন ফোর্ড মুস্তফা আব্দুস সেইন্ট ড্যানি আবাহনী ফরিদা পেকুয়া শ্যামল নিলয় জাপা আফ্রিদি শিকদার সোনিয়া
কামালের হাসিনাকে কোপা কার্লোস খায়ের শাকিল শারমিন বনি হাম জ্যাকি রাহমান হুয়ান সার্ক নেদারল্যান্ড ক্রিসেন্ট ভিলেজ ফ্রেড
কাদির সজল ক্যামেরন চ্যান হোসে ম্যারাডোনা মুহিত শহিদুল টেইলর জালালাবাদ আদনান শেরিফ শীরা হান্ট জুয়েল আলেপ্পো ফাতিমা হাসানুল
হাশিম রুহানি বিশ্বজিৎ কাতালান শফিউল জেরেমি বেইলি ক্রিস্টোফার শায়খ গ্রেস কার্টার মুন্নী আত্রাই শাজাহান ইমরুল মনিকা
ভার্জিনিয়া কামিল তেজগাঁও হামাস হামাসের মার্কস কুপার অ্যান্ডারসন পার্সি বিটিভি গোলাপগঞ্জ লর্ডস জামিল মাহমুদুল বিডিনিউজ তিতাস
মতিন উইলিয়ামস এটিএন নিজামী আমান ডেভ নিজাম আনহু ইয়াহু হিউজ কাই টঙ্গী জম্মু জাবি বায়ার্ন ওয়াল্টার মিথিলা রূপগঞ্জ ইবনু
বদরুল গেটস সেলিনা বেলুচিস্তান বার্সা খানম ইনস্টাগ্রাম হার্ভার্ড ব্যারি আসানসোল ইবরাহীম মনজুর আশুগঞ্জ মুজাহিদ আমু রকি সাবা
আকবার যাদবপুর মুস্তাফিজ তেহরিক বিলাল কামরুজ্জামান নয়াপল্টন নকিয়া আহম্মেদ পার্বতীপুর এনটিভি ওয়াসিম শ্রীরামপুর ম্যা মুন্না
রেঙ্গুন গ্যারি লুসি কুরাইশ ইউয়ান গোবিন্দগঞ্জ লরেন্স জহিরুল মোজাম্মেল শেন আদিল দাউদকান্দি কসবা পিটার্সবার্গ জুলিয়া তেরেসা
চয়ন লিলি রাকিব রবিউল হিউস্টন বিয়ানীবাজার লিজ শাইখ মাহমুদউল্লাহ শফিকুল ভারতী ওয়ালেস ম্যানহাটন শফী সুজান ইথান আনন্দবাজার
অনিক এএফপি এ্যান্ড সৌম্য বৃটেন হকিং ড্যারেন জেসিকা রোডস উম্মে বায়তুল মুস্তাফিজুর তাসকিন সিবিআই কমলাপুর লিংকন জোনস কুন সাঈদী
ফাহিম মার্গারেট দেল মিলান জলপাইগুড়ি গোবিন্দ যাদব জেরি টমি শ্রীকৃষ্ণ জেনি নোভা বরুণ সাইফুল হাছান ছাত্রশিবির রাজিউন বিল্লাহ
টুটুল তাপস পাওলো আল্লাহু ইয়েস ডাবলিন তালিবান মার্সেল ফিশার চট্রগ্রাম মাওয়া বায়েজিদ আফরোজ মঈন পপি আখাউড়া রামগড় উখিয়া
অ্যাডাম পার্কার সিংড়া কেট দিয়েগো পিপিপি আরএসএস অলিভার স্টেটস খাঁন সাদি কেশবপুর পুয়ের্তো রুনা কোস্টা ইসলামিয়া নবীনগর
জয়নাল মনোজ তনু জলি বানু এমি ম্যান্ডেলা নন্দীগ্রাম হাসনাত আন্না ইদ্রিস ম্যালকম নাদিয়া আনসারী খোরশেদ কায়েস কুয়াকাটা
ইমতিয়াজ হাওলাদার মিঠু গ্যাব্রিয়েল ডেভিস ফারিয়া আযহা রামগঞ্জ মাজিদ হালদা সলোমন পারভীন মাধব সাবাহ সুরমা প্যাটেল ইসলামপুর
ভাসানী বাংলালিংক অ্যামাজন খায়রুল পাউবো উসমান কর্মকার এয়ারটেল কপিল সুচিত্রা সালিম ম্যানিলা জিউস ইয়াসির শিবগঞ্জ ম্যানুয়েল
মার্কাস আজহা চৌগাছা নেহা গিয়াস কানাইঘাট জুনাইদ বাঁকুড়া এবিসি নেওয়াজ ডায়ানা স্যামুয়েল দারুল রাজেশ জিপি স্কাইপ মাধবপুর
রিলায়েন্স রোমিও লিমা কলম্বাস জোলি ইন্দো হোপ স্কাই সৌদ মিখাইল অরুণাচল পাইকগাছা হাফিজুর রেন কাউখালী সোবহান ক্যারল অ্যারন আহাদ
ঘাটাইল ভিকি মিকি নেতানিয়াহু অ্যানি বিটিআরসি মিতু ডারউইন নাজনীন সবুর শাহাবুদ্দিন দিপু ডোরেমন কোয়েল লারা মহেশ জামিয়া
জেনিফার লাকসাম এডিসন জেসি সুশান্ত আলফ্রেড আইএমএফ ঐশী আকিব বাপ্পি ইন্টেল কারিনা অদিতি জিন্নাহ ডব্লিউ রিকা দীপক নাজিম মুকেশ
কেরানীগঞ্জ রাফি মিয়াকে মহম্মদ শ্যামনগর বর্মন কলিন্স জকিগঞ্জ সিদ্দিকুর বিআরটিএ ল্যারি নাইক্ষ্যংছড়ি গুগুল জেমি আরাবিয়া
সাবিনা আহম্মদ বাঁশখালী ওয়ারেন মোসাদ্দেক গাবতলী পায়েল সুসান এন্ডারসন লিন্ডা কাদেরের টোয়েন্টিফোর রাদিয়াল্লাহু পিন্টু
মুরাদনগর লিসা ঋত্বিক রামপুর সাম সান্তোস আলাল দিরাই ফেলিক্স সাজু পান্ডে লুলু টেরি হাদী বার্ট লিওনার্দো ফিল্মফেয়ার কুমারখালী
গোপালপুর বিরামপুর রসূলুল্লাহ গ্র্যামি হিউ হগওয়ার্টস লুথার একনেক নাঙ্গলকোট খের সুয়ারেজ শাবানা শামস ডেরেক কেজরিওয়াল রুবি
ডিক ওআইসি ক্রেমলিন মোরশেদ তাহিরপুর সোনাগাজী জিদান নিকোলা প্রসেনজিৎ তাহসান নাজিব আনান সোলায়মান হলদিয়া আনুশকা এলজি লোহাগড়া
কিবরিয়া নরম্যান কেইন নানক শ্যামপুর মোহনবাগান যাত্রাবাড়ী অ্যাডামস রমিজ সুজা নন্দী অমি সুবোধ ব্রুকলিন আলবদর ভার্মা ডগলাস
গাংনী শ্যামলী ফেলুদা নবাবগঞ্জ মুশফিকুর মিয়ামি পল্লবী নাসিরনগর আজিম কৃষ্ণা মালদহ ইউরি শ্রীকান্ত শেরেবাংলা সুলেমান মোস্তাফিজ
অভি সিপিবি জোনাথন জুভেন্টাস ইয়েল কোচিন মমিন হারুনুর বিজিএমইএ ইশতিয়াক মধুপুর গ্রেগরি অ্যামনেস্টি মিচেল ক্রিস্টিনা নোকিয়া
দীপা ইউএসএ টিএসসি রিকার্ডো মোনা নিনা অ্যাঞ্জেলিনা কলিন ভবানী কিথ চায়নার চিটাগাং মাহিয়া গজারিয়া পিসিবি কিন কলারোয়া ইসরা
শ্রাবন্তী ফুয়াদ রমেশ রমনা রাইডার্স ব্রাসেলস মিল্টন ডিজনি ব্যোমকেশ ট্রেভর লাব্বাইক শার্লি সান্তিয়াগো টাইটানিক পীরগঞ্জ
বাঘাইছড়ি হ্যামিল্টন মফিজ মহাবীর দীঘিনালা বাহা টেরা কারীম বহরমপুর সদরঘাট নোয়া তিশা রুথ ম্যাথু কাশিমপুর ডাকসু সাতকানিয়া
ঈশ্বরদী এলাহী বাসুদেব এমিল কাস্ত্রো ন্যান্সি বারমুডা কায়সার চাটমোহর ফারাক্কা মাহবুবুর মুমিনুল টার্নার আমিনা ভেগাস লক্ষীপুর
শিন সাদাত আইলা ওয়াদুদ হোসনি সুরঞ্জিত হেলেনা সুফিয়ান ফ্র্যাঙ্ক ইশা বর্ধন পাপুয়া ত্রিশাল হুরায়রা হোসেইন নবীগঞ্জ গ্রেগ
হাবিবুল্লাহ সমীর ক্লেয়ার হাডসন উইঘুর হাসিব ভুবনেশ্বর শৈলকুপা সুন্দরগঞ্জ বদিউল রেমন্ড সাহারার স্যান কোম্পানীগঞ্জ লালমোহন
সাকা মাসউদ মোস্তাফা সাদেক ক্যারোলিনা বিষ্ণুপুর কঙ্গনা ফায়ারফক্স এসএ এবি এমআই জিএম য়া ইউজ ইউর দ্যাট হাউ উইন নাউ মেন ব্লা
ব্রো ওতে থেক আন্ত সাথ আফরোজা ঢামেক মজিবুর নিক্সন পাভেল আর্নল্ড এফবিসিসিআই আগা ভলডেমর্ট হিরোশিমা নেশন দাই ফিরোজা গফুর ইউজিন
গালিব শিবা অজিত এলান ভেনাস অস্টিন আসলান পিয়ের এবিএম গয়েশ্বর জিয়াং নিয়েন রিকি হুগো নেপোলিয়ন ডাম্বলডোর এডওয়ার্ডস নলছিটি
নাসিরউদ্দিন গিল বীরেন্দ্র টেসলা জাং টিনা চেচেন জেফারসন জুয়ান জাহানারা অশ্বিন কিংডম আলজাজিরা স্ট্যানফোর্ড নাইরোবি মাদানী
চৈতন্য মুলার মিশিগান কেটি সন্দ্বীপ শীতলক্ষ্যা কুইন্স জুরিখ তপু সিড শার্লক শুভশ্রী ম্যাক্সওয়েল কামারুজ্জামান প্রবীর পতেঙ্গা
নন্দ আলেকজান্দ্রিয়া কোয়েটা গুহ মাহমুদুল্লাহ সেরেনা কোস্টারিকা জুলিয়াস বাটা রামপুরা সোহান গুপ্তা বাবলু ওয়াহ কাউর টিটু
রিচি সানিয়া মোকাররম থম্পসন এলিয়ট বলকান কেপলার কবিগুরু ইয়াঙ্গুন ভেনিস আনাম হল্যান্ড রত্না ক্যারি পাকিস্থান এস্তোনিয়া
জয়নুল আটলান্টা কলোরাডো কেসি প্যাট শিবপুর নাথান অ্যানা সাসেক্স নাতাশা আইএসআইএস শামসুদ্দিন ডিজি সোমালি টুঙ্গিপাড়া হ্যারিস
খালেক রকিব ক্রিকইনফো ভাইবার রবার্তো সুরেশ স্টকহোম শিবচর এঞ্জেলস গৌরী তুরাগ সাইফুল্লাহ পেন্টাগন ক্রিস্টি চৌদ্দগ্রাম রোমা
সুফিয়া কাইয়ুম তিতুমীর ভেনিজুয়েলা কারওয়ান অমল মার্থা সিরাজদিখান বাফুফে আলিপুর কলাপাড়া হৃতিক হুথি থমসন রাজউক
বন্দোপাধ্যায় রিতা অভ্র নাদিম ভানু রামকৃষ্ণ হাজীগঞ্জ শিভা তাওহীদ বিসিসিআই মনপুরা কোকা স্নোডেন অপর্ণা উবুন্টু লালু মসুল
ওয়াটার্স সালেম লিউ কুতুব পের জেইন বুড়িগঙ্গা মায়াবতী এলেক্স তাজউদ্দীন কাফি নেভিল পেদ্রো হালুয়াঘাট তালহা এফডিসি উয়েফা
সুদীপ লুনা লিজা সুস্মিতা পবন রাগীব অর্চনা কেন্ট মমিনুল মগবাজার এলিজা রোহান ঈশ্বরচন্দ্র ম্যাকডোনাল্ড শিবাজী নান্নু গার্সিয়া
ফিঞ্চ এহসান সাইবেরিয়া ম্যাকাও পাথরঘাটা জুলি স্কারলেট মালালা রোনাল্ড অ্যালিস রাধিকা ইজরায়েল মারমা আরিয়ান শ্যারন মারাদোনা
জবস কচুয়া কল্লোল লুসিয়া ওসামা লোগান জুলিয়েট নফিস ইউএই ব্লেক জেপি হেরাল্ড সুরাইয়া খসরু মোহিত মিসবাহ এনডিটিভি সাঁথিয়া
ময়নামতি বাকু ওমা দীনেশ অনুষ্কা ম্যাথিউ হরিপুর শিল্পা আকসা বার্নস দৌলত মেগান এমসিসি তারানা গ্রান্ট টেট ডেসটিনি নিশা মধুসূদন
ফটিকছড়ি কমলনগর সুন মায়ামি মন্টি ফার্নান্দেজ শোলাকিয়া রবিনসন নিকি বাবরি দাগনভূঞা আদমজী জহুর লিনা গুস্তাভ লোকনাথ পিটিআই
চিশতী সাবরিনা হাজারা কুবরা স্টেফান হুগলি আতিয়া সাজ্জাদ হারমান ভ্যালেন্সিয়া কোতোয়ালী আইজ্যাক আরজু বেনি খাত্তাব ইস্টবেঙ্গল
লোপেজ লালবাগ উইজলি অ্যান্থনি দৌলতদিয়া শুক্লা আসিয়ান মোহামেডান সঞ্জীব এলজিইডি আজমল ফিলিপস মল্লিকা ভেঙ্কটেশ লাগোস ফ্লয়েড
ক্যাথি জোশ জেসাস সানজিদা হিমেল ডিসকভারি আযম অনুপ মনিরুজ্জামান দ্র ল্য ক্রে ওল রাস তুম মাইয়ার হোন্ডা সোয়াত কুর্দিস্তান
উদীচী ফিদা হাকিমপুর ক্যাপিটল স্টেইন রিনা ডিমলা মাহাথির উইলি সারদা ইয়েরেভান চন্দ সোয়ান চৌরঙ্গী লিয়ন এসেক্স লেভি রাজনগর গৌর
পিটারসন এলসি আব্দ ওয়াহাব অলিভিয়া রূপপুর শাহিদ কোয়া নান্দাইল জিল বারবারা রাব্বানী উডি হাতিরঝিল সিরি রজার্স মিতা মিশা আমতলী
গিনেস খোকসা রোকন মলি আরিচা আন্তোনিও হুয়া রাবেয়া ফ্রান্সিস্কো মাউ মজনু মাদুরাই হুয়াওয়ে বড়লেখা জাবের উলিপুর এডিবি টেলিটক
মঠবাড়িয়া মোসাদ খাইবার এঞ্জেলেস স্টোকস জয়েস স্বপ্না তামান্না রাকেশ ন্যাট বুলু মাবুদ স্যামি চিলমারী জবি নাবিল আগুয়েরো
ক্লারা ইউএনডিপি সোফি বিবার সিকদার হামাদ মুকসুদপুর ইউনিলিভার অ্যান্ড্রু ব্লেয়ার নাজমা বিএফইউজে হুন নুনু লোহাগাড়া সিকান্দার
বুবলী বুদ্ধদেব পেরেজ রোজি শশাঙ্ক নির্ঝর হাজ্জাজ মোর্শেদ চরমোনাই রেড্ডি বরিস এজে
""".split())


def built_of(word, kinds):
    """
    Whether [word] is made of the pack's words: two of them (গবেষণাপত্র, ভোটদান, সর্বক্ষেত্রে with a case on the second), or
    one with a prefix or suffix of BUILDING (অনাকাঙ্ক্ষিত, নির্ভরশীলতা); not a place (লালপুর, মুক্তাগাছা).
    """
    if word.endswith(PLACE_ENDINGS):
        return False

    def known(part):
        return len(part) >= 2 and (part in kinds or any(part.endswith(t) and part[:-len(t)] in kinds for t in CASE_ENDINGS))

    for i in range(1, len(word) - 1):
        head, tail = word[:i], word[i:]
        if (known(head) or head in PREFIXES) and known(tail) or known(head) and tail in SUFFIXES:
            return True
    return False


def induce(unexplained, claimers, kinds=()):
    """
    The words the corpus's forms no word of the pack explains ([unexplained]: form -> count) are of: word -> its forms. A
    name's forms ([claimers]: the pack's names and the words that are none) are its, and no word's. Each form goes to one
    word, the one with the most forms' count of those left (a noun's forms are its nominal_forms and clitics, and its
    spellings alike but for slips: ভিড়'s ভীড়).
    """
    # The forms spelled alike but for slips (SLIPS), as one: আক্রমণ's আক্রমন.
    alike = defaultdict(set)
    for form in unexplained:
        alike[slipped(form)].add(form)

    def nominal(word):
        return {f for w in with_clitics(nominal_forms(word) | {word}) for f in alike.get(slipped(w), ())}

    claimed = set()
    for name in claimers:
        # A name ending in a consonant takes -র too (আল্লাহর).
        claimed |= nominal(name) | {name} | {f for f in with_clitics({name + t for t in VOWEL_TAILS + ["সহ"]}) if f in unexplained}
    left = {f: n for f, n in unexplained.items() if f not in claimed}
    paradigms, verbs = {}, set()
    for form, n in left.items():
        # Of the spellings alike but for slips, the one written most often (ভিড়, not ভীড়).
        if max(alike[slipped(form)], key=lambda f: (left.get(f, 0), f)) != form:
            pass
        elif n >= INDUCED_BARE and len(form) >= INDUCED_LENGTH and not form.endswith(NOT_NOUN):
            paradigms[form] = {f for f in nominal(form) if f in left}
        for tails, back in ((CAUSATIVE_TELLING, "ানো"), (STEM_TELLING, "া")):
            for tail in tails:
                stem = form[:-len(tail)]
                if not form.endswith(tail) or len(stem) < 2:
                    continue
                if back == "া" and (tail.startswith("ে") or vowel_final(stem) or stem[-1] == "্"):
                    continue
                word = stem + back
                if word in paradigms or word in claimed:
                    continue
                made = with_clitics(untabled_verb_forms(word) | verb_forms(word, ()))
                forms = {f for f in made if f in left}
                endings = CAUSATIVE_TELLING if back == "ানো" else STEM_TELLING
                telling = {f for f in forms if any(f.endswith(t) for t in endings)}
                if (len(telling) >= INDUCED_FORMS and math.fsum(left[f] for f in telling) >= INDUCED_VERB
                        and math.fsum(left[f] for f in forms) >= INDUCED_VERB):
                    paradigms[word] = forms
                    verbs.add(word)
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
            if len(forms) < INDUCED_FORMS or mass < INDUCED_VERB:
                continue
        elif (word in claimed or left.get(word, 0) < INDUCED_BARE or forms <= {word} and left[word] < INDUCED_LONE
              or mass < INDUCED_PLAIN and not built_of(word, kinds)):
            continue
        chosen[word] = forms
        claimed |= forms | {word}
    return chosen


def build(found, size, label):
    """The list: the pack's words and those the corpus shows (induce), by their forms' counts in [found]."""
    dictionaries = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dictionaries")
    counts = defaultdict(float)
    for _, source, _ in found:
        total = sum(source.values())
        for form, n in source.items():
            form = unicodedata.normalize("NFC", form)
            if BENGALI_LETTERS.fullmatch(form) and not STRAY_JOINER.search(form):
                counts[form] += n / total / len(found)
    kinds, table, names, spellings = pack_words(dictionaries, counts)

    table_of = defaultdict(set)
    for form, lemmas in table.items():
        for lemma in lemmas:
            table_of[lemma].add(form)
    # A verb's forms (its table's and the rules') and a noun's, adjective's or pronoun's (their tables' and the rules'),
    # apart: form -> words.
    verbal, nominal = defaultdict(set), defaultdict(set)
    # The words a form no word explains may be of, spelled otherwise (variants): form -> words.
    loosely = defaultdict(set)

    weak = weak_verbs(kinds, table_of, counts)

    def add(word, as_word, ks, loose=False):
        made = word_forms(word, ks, table_of, kinds, weak)
        nominal_made = nominal_forms(word) if ks & NOMINAL_KINDS else set()
        tabled = table_of.get(as_word, set()) if word == as_word else {word}
        written = with_clitics(made | tabled | {word})
        for form in written:
            if form in counts and form != as_word:
                if loose:
                    loosely[form].add(as_word)
                elif "verb" in ks and (form not in with_clitics(nominal_made) or form in tabled - nominal_made):
                    verbal[form].add(as_word)
                else:
                    nominal[form].add(as_word)

    for word, ks in kinds.items():
        add(word, word, ks)
    for variant, word in spellings.items():
        if word in kinds:
            add(variant, word, kinds[word])
    made = {form: verbal.get(form, set()) | nominal.get(form, set()) for form in set(verbal) | set(nominal)}
    for variant, word in variants(kinds, made, spellings).items():
        add(variant, word, kinds[word], loose=True)

    def candidates(form):
        """(the word the form is itself, or None; the other words it is a form of)."""
        if form in BENGALI_FORMS:
            return None, {BENGALI_FORMS[form]}
        # A name's spellings are no words (বাংলাদেশ), unless a table has them as a word's form too (পারি, Paris, of পারা).
        if form in NOT_WORDS or form in names and not table.get(form):
            return None, set()
        own = form if form in kinds else None
        if own in KEEP:
            return own, set()
        for base in unclitic(form) if not own else ():
            if base in BENGALI_FORMS:
                return None, {BENGALI_FORMS[base]}
        verbs = verbal.get(form, set()) - {form}
        # A word of its own is taken for a verb's form (করে of করা, হয় of হওয়া), never for a noun's or adjective's (পানি
        # "water", not পা + নি; মাটি "soil", not মা + টি). A noun's form goes to the words it is the fewest endings away
        # from (মাটিতে is মাটি + তে, not মা + টি + তে).
        if own:
            return own, verbs
        nouns = nominal.get(form, set()) - {form}
        if nouns:
            fewest = min(tail_cost(w, form) for w in nouns)
            nouns = {w for w in nouns if tail_cost(w, form) == fewest}
            # Of those, the longest (মেয়ের is মেয়ে + র, not মে + য়ের; রাতে is রাত + ে, not রা + তে).
            longest = max(len(w) for w in nouns)
            nouns = {w for w in nouns if len(w) == longest}
            # A verb's form is no short word with a classifier and a case on it (মেটাতে is মেটানো's, not মে + টা + তে).
            if verbs and fewest == 2:
                nouns = set()
        others = verbs | nouns
        if not others:
            for base in unclitic(form):
                if base in BENGALI_FORMS:
                    return None, {BENGALI_FORMS[base]}
                if base in kinds:
                    return None, {base}
            # A vowel-final word's genitive the rules do not make (সামনের of সামনে, বাইরের of বাইরে).
            if not own and form.endswith("র") and form[:-1] in kinds and vowel_final(form[:-1]):
                return None, {form[:-1]}
            # A verb's form with না "not" written on (হয়না, জানিনা, করেনা).
            if not own and form.endswith("না") and verbal.get(form[:-2]):
                return None, verbal[form[:-2]] - {form[:-2]} or verbal[form[:-2]]
            if not own and form.endswith("না") and "verb" in kinds.get(BENGALI_FORMS.get(form[:-2]), ()):
                return None, {BENGALI_FORMS[form[:-2]]}
            if not own and loosely.get(form):
                return None, loosely[form]
            # A case ending on a word the rules decline not (ইত্যাদিতে of ইত্যাদি) or on a pronoun's form (সেগুলিকে).
            for tail in CASE_TAILS:
                base = form[:-len(tail)]
                if (not own and form.endswith(tail) and len(base) >= 3 and base[-1] != "্"
                        and (tail == "কে" or (tail[0] in VOWEL_SIGNS) != vowel_final(base))
                        and (base in kinds or BENGALI_FORMS.get(base) in PRONOUNS)):
                    return None, {BENGALI_FORMS.get(base, base)}
        return own, others

    found_heads = {}
    for form in counts:
        found_heads[form] = candidates(form)
    # A word of the pack that is the form of a word it lacks (লজ্জায় of লজ্জা) goes where that word goes, or nowhere.
    lost = set()
    for form, word in spellings.items():
        if form in counts and word not in kinds and form not in kinds and form not in SPELLINGS:
            own, others = found_heads.get(word, (None, set()))
            found_heads[form] = (None, set(others) or ({own} if own else set()))
            if not found_heads[form][1]:
                lost.add(form)
    # A form no word explains is a slip (SLIPS) of the form spelled right that is written at least as often, and goes where
    # that goes (আক্রমন as আক্রমণ, অামার as আমার; not আই "I" as আঁই).
    slips = defaultdict(list)
    for form, (own, others) in found_heads.items():
        if own or others:
            slips[slipped(form)].append(form)
    for form, (own, others) in list(found_heads.items()):
        if not own and not others:
            right = [f for f in slips.get(slipped(form), ()) if counts[f] >= counts[form] and slip_of(form, f)]
            # And a form with সহ "with" written on (পরিবারসহ) goes where the form without it goes.
            if form.endswith("সহ") and any(found_heads.get(form[:-2], ())):
                right.append(form[:-2])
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
        weights = {h: alone.get(h, 0.0) for h in heads}
        whole = sum(weights.values())
        for head in heads:
            part = weights[head] / whole if whole else 1 / len(heads)
            if part <= 0:
                continue
            scores[head] += share * part
            forms[head][form] = forms[head].get(form, 0.0) + share * part

    claimers = names | NOT_WORDS | INDUCED_NOT_WORDS | LATE_NOISE | lost | set(induced_noise(unexplained, kinds, counts))
    for word, made in induce(unexplained, claimers, kinds).items():
        for form in sorted(made, key=lambda f: (-counts[f], f)):
            scores[word] += counts[form]
            forms[word][form] = forms[word].get(form, 0.0) + counts[form]

    ranked = sorted(scores, key=lambda w: -scores[w])[:size]
    lines = [f"# source: {label}", f"# words: {len(ranked)}"]
    for word in ranked:
        listed = sorted(forms[word], key=lambda f: -forms[word][f])[:FORMS_LISTED]
        if word not in listed:
            listed = [word] + listed[:FORMS_LISTED - 1]
        lines.append(word + "\t" + " ".join(listed))
    return "\n".join(lines) + "\n", label
