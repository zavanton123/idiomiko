# Idiomiko™

**Learn a language by reading what you love.**

Idiomiko turns any text into a lesson. Read a story, the news or a book, tap the words you don't know, and review
them as flashcards. It is free software for Android, iOS, macOS, Windows, Linux and the browser, works offline, and
keeps your library on your own device.

[**Website**](https://idiomiko.com) · [**Open in your browser**](https://app.idiomiko.com) ·
[**Download**](#get-it) · [**User guide**](https://guide.idiomiko.com)

![Home](docs/guide/images/home.png)

## What it does

| | |
| --- | --- |
| **[Courses](docs/guide/courses.md)** | Graded stories from A1 to C2 in 90 languages, each lesson worked through in stages: read aloud, listen, quiz, flashcards, reverse translation, questions, retell. Or build a course from your own texts. |
| **[Reading](docs/guide/reading.md)** | Every word is a button. New words are blue, words you are learning yellow. A tap shows the meaning, the dictionary entry and the pronunciation. |
| **[Translations](docs/guide/settings.md#translation)** | Under each sentence or beside it, from an engine on your device, MyMemory or Google Translate. |
| **[Flashcards](docs/guide/flashcards.md)** | Spaced repetition (FSRS) with the word in the sentence you met it in. Show, type or say the answer. |
| **[Books](docs/guide/books.md)** | Import EPUB, FB2, MOBI, PDF, DOCX, web pages, subtitles or photos of pages, or find free books in 16 online libraries. |
| **[News and Wikipedia](docs/guide/news.md)** | Today's articles in your language, the easiest first, with the share of words you know. |
| **[Videos](docs/guide/videos.md)** | YouTube with subtitles you can click, in the app or through a browser extension. |
| **[Playlists](docs/guide/playlists.md)** | Lessons, books and articles read aloud one after another. |
| **[Vocabulary](docs/guide/vocabulary.md)** | Your words, the 10,000 most common words of the language, and statistics. |
| **[Voices](docs/guide/settings.md#speech)** | Your device's voices, or the neural voices Piper and Kokoro, offline. |
| **[Sync, backups and export](docs/guide/account.md)** | The same library on every device with a subscription; backups and a full export of your data for everyone. |

## A closer look

**A lesson.** Blue words are new, yellow ones you are learning.

![A lesson](docs/guide/images/lesson.png)

**A word.** Its meaning, its dictionary entry and how well you know it.

![The word panel](docs/guide/images/word-panel.png)

**Courses** at your level, and **flashcards** with the words in their sentences.

<p>
  <img src="docs/guide/images/courses.png" alt="Courses" width="49%">
  <img src="docs/guide/images/flashcard-back.png" alt="A flashcard" width="49%">
</p>

**On a phone.**

<p>
  <img src="docs/guide/images/phone-home.png" alt="Home on a phone" width="24%">
  <img src="docs/guide/images/phone-lesson.png" alt="A lesson on a phone" width="24%">
  <img src="docs/guide/images/phone-flashcard.png" alt="A flashcard on a phone" width="24%">
</p>

## Languages

**92 languages to learn**, all with an offline dictionary. Meanings and the app itself are in English, Chinese,
French, German, Greek, Polish, Portuguese, Russian or Spanish.

<details>
<summary>All 92 languages</summary>

Afrikaans, Albanian, Amharic, Ancient Greek, Arabic, Armenian, Assyrian, Azerbaijani, Basque, Belarusian, Bengali, Bosnian, Breton, Bulgarian, Burmese, Cantonese, Catalan, Cornish, Croatian, Czech, Danish, Dutch, Egyptian Arabic, English, Esperanto, Estonian, Farsi, Finnish, French, Galician, Georgian, German, Greek, Gujarati, Hausa, Hawaiian, Hebrew, Hindi, Hungarian, Icelandic, Indonesian, Irish, Italian, Japanese, Kannada, Kazakh, Khmer, Korean, Lao, Latin, Latvian, Levantine Arabic, Lithuanian, Macedonian, Malay, Maltese, Mandarin Chinese, Manx, Marathi, Mongolian, Nepali, Norwegian, Old Irish, Pashto, Polish, Portuguese, Punjabi, Romanian, Russian, Scottish Gaelic, Serbian, Sinhala, Slovak, Slovene, Somali, Spanish, Swahili, Swedish, Tagalog, Tamil, Telugu, Thai, Toki Pona, Turkish, Ukrainian, Urdu, Uzbek, Vietnamese, Welsh, Yiddish, Yoruba, Zulu.

</details>

Right-to-left scripts read right to left. Chinese, Japanese, Thai, Lao and Khmer, written without spaces, are split
into words.

## Get it

| Platform | |
| --- | --- |
| Browser | [app.idiomiko.com](https://app.idiomiko.com), nothing to install |
| iPhone, iPad | [App Store](https://apps.apple.com/app/id6845604556) |
| Android | APK from the [latest release](https://github.com/zavanton123/idiomiko/releases/latest) |
| macOS, Windows, Linux | DMG, MSI, DEB, RPM or tarball from the [latest release](https://github.com/zavanton123/idiomiko/releases/latest) |

Details for each system are in [Install](docs/guide/install.md).

## For developers

Kotlin Multiplatform and Compose Multiplatform. With JDK 21:

```bash
./gradlew :desktopApp:run                      # desktop
./gradlew :androidApp:installDebug             # Android
./gradlew :webApp:wasmJsBrowserDevelopmentRun  # web
```

For iOS, run `pod install` in `iosApp` once, then open `iosApp/iosApp.xcworkspace` in Xcode.

- [Development notes](docs/DEVELOPMENT.md): modules, tests, releases and how the language data is built.
- [Command line](docs/CLI.md): `idiomiko`, which comes with the desktop app, works on the same library from a
  terminal or a script, with answers in JSON.
- [Browser extension](browser-extension): the YouTube extension's source.

## Licence

Free software under the GNU General Public License, version 3 or later ([LICENSE](LICENSE)). The name Idiomiko™ and
the logo are trademarks the licence does not cover: a fork needs its own name and logo.

- Idiomiko began as a port of [Lute](https://github.com/LuteOrg/lute-v3) (MIT). Its language rules are ported from
  [Yomitan](https://github.com/yomidevs/yomitan) (GPL-3.0).
- Dictionaries come from Wiktionary, through kaikki.org and
  [wiktionary-to-yomitan](https://github.com/yomidevs/wiktionary-to-yomitan) (CC BY-SA 4.0), and from
  [FreeDict](https://freedict.org), under the licence each names.
- Bundled fonts and flags keep their own licences, in `core/ui/src/commonMain/composeResources/files/licenses`.
