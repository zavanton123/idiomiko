# Writing a Levantine Arabic frequency course

Each course teaches one band of 100 words from the Levantine Arabic word frequency list
(`bands/<rankUpTo>.txt`: index, rank, word, its common forms). Course `apc-mini-0300` teaches ranks
201–300 and may use every word ranked 1–300. Ten lessons, each introducing about ten of the band's
words, so the course covers the band; a learner who finishes it knows the 300 most common words.
`themes.tsv` gives each course its theme. The list has 2,615 words, so there are 27 courses,
`apc-mini-0100` … `apc-mini-2700` (the last teaches ranks 2601–2615).

Levantine Arabic (*الشامي*) is the spoken Arabic of Syria, Lebanon, Jordan and Palestine. The
courses are colloquial, not Modern Standard Arabic, in Arabic script, unvowelled, in one common
spelling (below). The list is mostly Palestinian, Jordanian and Syrian speech, with Lebanese words
beside them (*هيدا*, *تا*, *هيك*); write a neutral urban Levantine that any speaker reads as their own,
and let a story set in Beirut or Damascus use that city's words where the list has them.

## What the lessons are: mini stories

Each lesson is a short, standalone story made for learning, in the spirit of graded "mini
stories": plain, clear and predictable, so the learner's attention goes to the language, not the
plot. A course is ten separate stories on one broad everyday theme (its title), not one serial
story; a lesson never needs another lesson to make sense.

- **One simple situation per story**: a person, what they want or need, a few ordinary steps, a
  simple happy ending. *زياد دور بكل البيت، بس ما شاف رنا...* Everyday life in the Levant: Damascus,
  Aleppo, Homs, Latakia, Tartus; Beirut, Tripoli, Sidon, Tyre, Zahle, Byblos; Amman, Irbid, Zarqa,
  Aqaba, Salt; Jerusalem, Ramallah, Nablus, Bethlehem, Hebron, Jenin, Gaza, Haifa, Jaffa, Nazareth;
  a village in the mountains or by the sea; and now and then people from the Levant in Dubai,
  Berlin, Montreal or São Paulo: home, family, food, shopping, work, school, the city, health,
  free time, travel.
- **Nothing confusing**: no plot twists, mysteries, surprises, flashbacks, jumps in time, irony,
  jokes that depend on wordplay, unreliable narrators or open endings. Events in the order they
  happen. Few characters (one to three), named clearly; say who *هو*/*هي* is whenever it could be
  unclear. Each lesson has its own people: one name is one character in a course.
- **Plain narration**: third person, short sentences, one idea per sentence, ordinary word order
  (*ريم حطت الأكل*, *زياد سمع رنا*). Levantine tells events in the past (*راح*, *قالت*, *اجوا*) and
  habits with the *ب*-present (*بيروح كل يوم*, *بتعمل أكل*); both are fine from the first course.
  Little dialogue; when there is some, short and simple, with *يا* + name (*يا رنا*), *انت*/*انتي*.
- **Grammar grows with the bands**, each band using what came before:
  - ranks 1–100 (A1): nominal sentences with no verb (*سلمى بنت من عمان*, *البيت في عمان*), *هاد*,
    *هاي* and *ه* + *ال* "this" (*هاد كتاب*, *هالمرة*, *هاليوم*), the article and gender, the attached
    pronouns (*بيته*, *امها*, *عندي*, *معه*, *إلك*), *عند* + pronoun "to have", *في* "there is" and *ما
    في*, *بد* + pronoun "to want" (*بدي*, *بدك*, *بدو*, *بدها*), the past of every person (*راح*,
    *راحت*, *رحت*, *راحوا*) and the *ب*-present (*بيروح*, *بتحكي*, *بعرف*), *عم* + present for what is
    going on (*عم تحكي*), *رح* + present for the future (*رح يروح*), *ما* before a verb (*ما بعرف*,
    *ما شاف*), *مش* and *مو* before a noun or an adjective (*مش منيحة*, *مو هيك*), *لو*, *إذا*, *لما*,
    questions with *شو*, *وين*, *ليش*, *كيف*. *مين* is 122 and *إيمتى* far down: ask "who?" with *مين*
    only where it is worth a word, and "when?" with *أي يوم* or *أي وقت*;
  - ranks 101–300 (A1): the pronouns *احنا*/*نحنا* (134, 214), *انتو* (183), *هن*; the imperative
    (*اقعد*, *خود*, *تعا*, *قولوا*; *روح* "go!" is the headword *روح* 126 "soul": use it from that band);
    *فيك* / *فيني* "can" (*في* + pronoun); *لازم* + present (*لازم تاكل*); *كان* + *ب*-present or *عم*
    for the past habit and the past going on (*كان بيروح*, *كانت عم تحكي*); the plural of nouns and
    adjectives (*ولاد*, *بنات*, *كبار*); the dual in *-ين* (*يومين*, *سنتين*); *اللي* clauses (*البنت اللي
    بالبيت*);
  - ranks 301–1000 (A2): the comparative and superlative (*أكبر من*, *أحلى شي*), reported speech with
    *إنو* (*قالت إنو البيت غالي*), *قبل ما* and *بعد ما*, *لما* + past, the numbers as words where a
    band teaches them, *صار* + present "to start" (*صار يحكي*), *صرلي*, *ضل* + present "to keep on";
  - ranks 1001–2000 (B1): *كان* + past for the past perfect, conditions with *لو كان* … *كان*,
    the passive in *ان-* (*انكسر*, *انسرق*), the participles (*رايح*, *جاي*, *ساكن*, *مسافر*) and the
    verbal nouns of the bands;
  - ranks 2001 and up (B2): longer sentences with *اللي*, *لأنو*, *مع إنو*, *بس*; idioms and set
    phrases of the bands (*الله يعطيك العافية*, *ع راسي*).
- **Repetition on purpose**: repeat key words and phrases the way a teacher would — the new words
  three times or more where it reads naturally, the story's key sentence pattern several times.
- **Questions at the end**: after the story, a paragraph starting `أسئلة:` with 4–6 simple questions
  about the story, each followed on its own line by a full-sentence answer that reuses the story's
  words:

  ```
  أسئلة:
  زياد شاف رنا؟
  لا، زياد ما شاف رنا.
  شو سمع زياد؟
  زياد سمع رنا عم تحكي مع حالها.
  ```

  The header `أسئلة:` is layout: the checker does not count it as a word.
- **Levantine Arabic, not Standard Arabic**: the colloquial as people write it in messages, comics
  and graded readers: *شو*, *هيك*, *بدي*, *رح*, *عم*, *هلأ*, *كتير*, *منيح*, *هاد*, *هاي*, *وين*, *ليش*,
  *كيف*, *هون*, *كمان*, *لسا*, *بس*, *متل*, *منشان*, *حدا*, *شي*, *ما في*, the *ب*-present. No MSA
  forms where Levantine has its own (*ماذا*, *هذا*, *هذه*, *الذي*, *سوف*, *لم*, *لن*, *ليس*, *يريد*,
  *أين*, *لماذا*, *الآن*, *جدا*: write *شو*, *هاد*, *هاي*, *اللي*, *رح*, *ما*, *مش*/*مو*, *بد*, *وين*,
  *ليش*, *هلأ*, *كتير*), no Egyptian (*عايز*, *ده*, *دي*, *ازاي*, *فين*, *دلوقتي*), no slang beyond what
  any careful speaker says, no vulgar words. The list has some words that came in from Standard
  Arabic posts (*تم* 315 "was done", *قانون*, *دولة*, *احتلال*): teach them only in a sentence a
  speaker would say, in their Levantine sense (*تم* is "mouth" in the pack).
- **No vowel marks**: write the text unvowelled: no fatha, damma, kasra, sukun, tanween marks,
  shadda, dagger alif or tatweel (*بدي*, not *بدّي*; *هلأ*, not *هلّأ*). The reader keeps a mark
  inside the word, so a marked word is another word; the checker flags any mark.
- **Spelling: write a word as the list writes it.** The reader compares words letter by letter,
  hamza and dots included, so *انا* and *أنا*, *في* and *فى*, *مدرسة* and *مدرسه* are different
  words unless the list (or `extra_forms.tsv`) files both. The conventions:
  - the headword's spelling, which is the commonest in the sources: *انا*, *انت*, *انتي*, *احنا*,
    *انتو*, *اجا*, *اكل*, *اخد*, *ابو*, *ام*, *اخ*, *اخت*, *اول*, *اي* without hamza; *إذا*, *إل* (*إلي*,
    *إلك*, *إلها*) with it. *إنو* "that" and *لأنو* "because" are listed forms of *إنه* 18 and *لانو* 168:
    write *إنو*, *لأنو*;
  - *ة* for the feminine (*مدرسة*, *منيحة*, *زغيرة*), never *ه*; *ي* with its dots at the end of *في*,
    *اللي*, *بدي*, *شي*; *ى* where the list has it: *على*, *حتى*, *اشترى*, *مشى*, *بكى*, *اعطى*, *خلى*;
  - the Levantine spellings: *كتير*, *متل*, *تلاتة*, *تمانية*, *تاني*, *زغير*, *هلأ*, *منيح*, *هاد*,
    *هاي*, *هدول*;
  - "his" as *ـه* (*بيته*, *ابوه*, *عنده*); *ـو* (*بيتو*, *عندو*) counts too, but keep one way through
    a course;
  - the plural of verbs in *ـوا* (*راحوا*, *بيحكوا*, *قولوا*); *ـو* counts too;
  - "you" and "they" plural as *ـكن*, *ـهن* (*بيتكن*, *عمهن*, *انتو*) or as *ـكم*, *ـهم*: one way per
    course (the pilot has *ـكن*, *ـهن*);
  - *رح* apart for the future (*رح يروح*), not *ح* joined on; *عم* apart (*عم تحكي*);
  - the negation *ما* apart (*ما بعرف*, *ما شاف*), not joined (*مابعرف*) and without the *ش* of the
    south (*ما بعرفش*): both count, but the plain form reads best for every learner;
  - the *ب*-present of "we" as *منـ* (*منروح*, *منحكي*) or *بنـ* (*بنروح*): one way per course.
- **Punctuation**: the Arabic comma ، and question mark ؟, the full stop and the exclamation mark.
  Speech follows a colon in guillemets: *رنا قالت: «انا هون!»* The questions and answers of the
  final `أسئلة:` block are plain lines, as above.
- **Numbers**: Western digits (*عمرها 9 سنين*, *سنة 1990*), never the Eastern ones (٣). Spell a number
  out only when it is a word you teach or one already in range (*واحد*, *تنين*), with the Levantine
  counted noun (*3 سنين*, *11 سنة*).
- **Names**: common Levantine first names as characters, never a name that is a list word (see
  below), and names are never taught as words.
- **Original texts**: write your own stories; never copy or retell existing course material.

## Content

Follow step 4 of `tayra-writers/WRITER-BRIEF.md` (2026-11-13: no topic rules). Any normal
everyday, cultural or story topic is fine, religion and holidays included (*عيد* 398, *رمضان*,
*الجامع*, *الكنيسة*, Christmas and Easter), history and war years, crime and detective stories,
love and kisses (*باس* 512). Only avoid explicit sexual content, slurs used as insults and
gratuitous gore. Teach ordinary words in their main sense.

## The file

Write `tools/courses/apc/<id>.json`:

```json
{
  "id": "apc-mini-0300",
  "rankUpTo": 300,
  "level": "A1",
  "title": "The theme in Levantine Arabic, from themes.tsv",
  "description": "One sentence in English: what the stories are about.",
  "topic": "A short English topic, e.g. Food and shopping",
  "names": ["Names of people, places and brands used in the texts"],
  "lessons": [
    {
      "title": "Story title in Levantine Arabic",
      "summary": "One line in English on what happens.",
      "newWords": ["the ~10 band words this lesson introduces, as the list writes them"],
      "text": "The story, then the questions. Paragraphs separated by a blank line (\n\n); each question and each answer on its own line (\n)."
    }
  ]
}
```

Levels: up to rank 300 `A1`, up to 1000 `A2`, up to 2000 `B1`, then `B2` (as `themes.tsv`).

## The rules, checked by `python3 tools/check_course.py tools/courses/apc/<id>.json`

- **Vocabulary**: at least 95% of a lesson's words are ranked within the course's `rankUpTo` (93%
  up to rank 300, 90% for the first course). Names you list in `names` and numbers count as known.
  The checker lists every word outside the range with its rank: replace them, or keep a few when
  the text needs them.
- **New words**: each is in the course's band, introduced once in the course, and used at least
  twice in its lesson (any form counts: *قالت* for *قال*, *بيوت* for *بيت*, *امها* for *ام*,
  *والبيت* for *بيت*). `newWords` holds the word as the list writes it: the past of a verb (*قال*,
  *راح*, *اجا*), the singular of a noun, the masculine of an adjective, the letters in front as
  letters (*ال*, *و*, *ل*, *ب*, *ه*, *ف*, *ك*).
- **Length** (story and questions together, every word as the reader has it, see below): 80–180
  words per lesson in the first course, 120–240 up to rank 300, 180–320 up to 600, 220–380 up to
  1000, 260–450 up to 2000, 300–520 after.
- **Coverage of the band**: aim to teach at least 90 of the band's words. Skip a word that is not
  worth a lesson (list noise, a name, a form filed as a word of its own, a duplicate entry); the
  checker's last line lists the band words not taught yet.

## Things to know about the Levantine list and the checker

- The courses are pinned to `tools/courses/apc/wordlist.tsv` (a copy of the app's `apc.tsv`). It
  was counted from colloquial text only: the hand-collected sentences of Levanti (Palestinian,
  Jordanian, Syrian, Lebanese), the Shami Dialect Corpus (posts and stories from the four countries)
  and Tatoeba, and it lists only words of the apc-en dictionary pack (the English Wiktionary's South
  and North Levantine Arabic entries, 4,170 of them), so it ends at 2,615 words. `bands/*.txt` come
  from it and from `extra_forms.tsv`, which adds every listed word's other forms from the pack's
  conjugation and plural tables and the *ب*-presents made from them.
- **One word is one word.** The app reads Levantine Arabic as space-delimited text (as Egyptian
  Arabic, not with the Arabic parser that cuts Standard Arabic): *والبيت*, *بالبيت*, *عالبيت*,
  *هالمرة*, *منحكي* are one word each, in the length too. A word the list lacks counts as a use of
  the list's word inside it, at the rank of its rarest piece: the letters in front at their own
  ranks (*ال* 1, *و* 2, *ب* 6, *ل* 9, *ه* 49 and *ع* "on" 3 only before *ال* — *هالبيت*, *عالبيت* —,
  *ف* 53, *ك* 149; *لل* = *ل* + *ال*, *بال* = *ب* + *ال*), the verb's *ب*, *م*, *ح* or *ه* in front, the
  negation *ما...ش* and the pronouns after a word free. So *بالبيت* counts at 42 (*بيت*) and is a use
  of *ب*, *ال* and *بيت*; *بيته* is *بيت*, *امها* is *ام*, *عليه* is *على*, *ما بعرف* is *ما* + *عرف*. Run
  `cut.py` (see the writer notes) to see how any word counts.
- **Missing words**: the pack lacks some everyday words, and they cost a word each time or are not
  in the list at all (`extra_forms.tsv` adds *تعا* to *اجا* and *قاعدة* to *قعد*), *هناك*
  is 331 (*هونيك* 1288), *إيمتى* (*ايمتى* 1210). Use the list's words: *مع*, *عند*, *بين*, *قدام*, *ورا*,
  *جوا*, *برا*, *فوق*, *تحت*.
- **The list's faults**: it is mostly real Levantine, but some entries are noise and some forms are
  filed under the wrong word. Skip these band words (say so in your report): names and noise (*توم*
  97, a name in the posts more than "garlic"; *نور* 566 as a name; *اح*, *بي*, *بن*, *ني*), the
  Standard *ان* 48 (write *إنو*), and duplicates of a commoner word: *حكى* 96 (the same verb as *حكي*
  30: teach *حكي* as "talk; to talk", with *حكت*, *بيحكي*), *اشي* (the same as *شي* 26), *هادا* (as
  *هاد*), *اخذ* (as *اخد* 70), *لان* and *لإنو* (as *لانو*), *انو* (as *إنه* 18), *روح* as "go!" (a form
  of *راح*: teach *روح* only as "soul"). Real words that share forms are a pair: teach one, never both
  through the same forms: *حب*/*حبة*, *ورق*/*ورقة*, *ليل*/*ليلة*, *تاني*/*تانية*, *عربي*/*عربية*,
  *زغير*/*زغيرة*, *شوي*/*شوية*, *مي*/*مية*, *راح*/*روح*, *طلع*/*تطلع*, *عرف*/*تعرف*, *زوج*/*تزوج*. A
  feminine filed as a word of its own (*زغيرة*, *تانية*, *شوية*) is skipped: it is taught with its
  masculine.
- **Homographs**: unvowelled Arabic writes many words alike, and a form counts for every word that
  has it: *عم* "uncle" and the *عم* of what is going on; *مرة* "time, once" and "woman"; *عين* "eye"
  and "spring"; *ست* "lady, grandmother" and "six"; *دور* "turn, role" and "look for"; *حال* "state"
  and *لحال* "alone"; *بدو* "he wants" (not "Bedouins"); *هادي* 46 "this" (f., through its form *هاي*)
  and "calm". Use a new word in its own sense, never through its homograph.
- **Names** go in `names` once, as written in the text (*عمان*, *دمشق*, *بيروت*); the checker also
  accepts them with letters in front, at the letters' rank (*بعمان*, *من بيروت*), and a name of
  several words counts as one known word where it is written whole. Never put a
  list word in `names`, not even inside a multi-word name. Names that are list words, or that the
  checker reads as one: *علي* (*على*), *عمر*, *نور*, *هدى*, *نادر*, *سمر*, *فراس*, *عصام*, *علا*, *حمص*;
  check any other with `name_check.py`. Safe: *سلمى*, *ليلى*, *سامي*, *كريم*, *رامي*, *ريم*, *هبة*,
  *باسل*, *زياد*, *رنا*, *فادي*, *مايا*, *جود*, *لينا*, *ميرا*, *رهف*, *رولا*, *خالد*, *مازن*, *وليد*,
  *يوسف*, *مريم*, *أحمد*, *محمد*, *طارق*, *شادي*, *سارة*, *سوسن*, *ياسمين*. Cities: *دمشق*, *الشام*,
  *حلب*, *اللاذقية*, *بيروت*, *طرابلس*, *صيدا*, *زحلة*, *عمان*, *إربد*, *القدس*, *نابلس*, *غزة*, *حيفا*,
  *يافا*, *جنين*.
- The `أسئلة:` header is not counted. Digits are numbers and count as known.
