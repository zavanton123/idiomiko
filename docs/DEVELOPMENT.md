# Development notes

## Stack

| Concern | Library |
| --- | --- |
| UI | Compose Multiplatform, Material 3 |
| Presentation | JetBrains `lifecycle-viewmodel`, `StateFlow` |
| Navigation | JetBrains `navigation-compose` (type-safe routes) |
| Dependency injection | Koin |
| Database | SQLDelight (Android/JVM/native drivers, sql.js web worker on Wasm) |
| Preferences | multiplatform-settings; secrets through `SecureStore` |
| Networking | Ktor client with HTTP cache |
| Serialization | kotlinx.serialization |
| Files | FileKit (picking files, CSV export); `FileTextExtractor` turns epub, fb2, mobi/azw3, docx, odt, rtf, html, mhtml, md, txt, srt and vtt into text in common code, pdf through PDFBox (desktop), PDFBox-Android and PDFKit (iOS) |
| Text recognition | `TextRecognizer` (domain): `VisionTextRecognizer` (iOS), `AndroidTextRecognizer` (ML Kit through Google Play services, Tesseract otherwise), `TesseractTextRecognizer` (desktop; bytedeco's JavaCPP builds, natives for the OS the installer is built on, arm64 only on Android). Models from tessdata_fast, pinned in `TesseractModels` |
| Logging | Kermit |
| Date/time | kotlinx-datetime |
| Testing | kotlin-test, kotlinx-coroutines-test, Turbine |

## Modules

```
core/domain      pure Kotlin: models, text parsers, page rendering, services, predefined languages
core/data        SQLDelight database, repositories, settings, secure storage, HTTP, translation providers
core/ui          theme, navigation routes, shared composables
feature/books    book listing, create/edit, a book's pages, page editing
feature/reading  reading screen, term popups, keyboard shortcuts
feature/terms    term form, term listing, bulk edit, CSV and Anki export
feature/languages, feature/settings, feature/stats
shared           app composition: DI, bootstrap, navigation graph, iOS framework
cli              the `idiomiko` command line, on the same services; packaged inside desktopApp
androidApp, desktopApp, webApp, iosApp   thin platform launchers
build-logic      Gradle convention plugins
```

Domain services depend on repository interfaces declared in `core/domain`; `core/data`
provides the SQLDelight implementations. Each feature exposes a Koin module and a navigation
graph that `shared` composes into the app.

The desktop installers carry a second jpackage launcher, `idiomiko-cli`, that runs `:cli`'s main
class on the app's own runtime and jars (see the end of `desktopApp/build.gradle.kts`);
`DesktopCommandLineTool` puts it on the PATH. `CommandLineSetup` (core/domain) does that once,
the first time the installed app runs: `AppBootstrapViewModel` starts it once the app is ready, and
the device-only `commandLineSetUp` setting, kept out of sync and backups, records that it ran, so a
command the user removes stays removed. A run from the sources has no launcher and skips it; use
`./gradlew :cli:run` there. The app holds a lock on
`app.lock` in the data folder while it is open, which tells the command so. Both open the
database in WAL mode with a busy timeout, so they can use it at the same time.

## Japanese with MeCab on desktop

On desktop, Japanese text is also cut with MeCab's analysis: `KuromojiBoundaries` (core/data jvmMain)
runs Kuromoji, a Java port of MeCab with its IPADIC dictionary, and is registered as the Japanese
`WordBoundaries` in `Segmenters`. It joins MeCab's pieces that cannot stand alone (auxiliaries,
suffixes, helper verbs, the て and たり joining them) to the word before; `SegmentingParser` then
never lets a word run past one of those words, and within one takes the longest run of pieces the
lexicon knows (選んでください is 選んで and ください). Its dictionary loads on a thread of its own
at start; until then, and on the other platforms, the lexicon alone cuts the text.

## Anki

`AnkiExportService` builds cloze notes from terms and either packs them into an .apkg file
(`AnkiPackagerImpl`, every platform) or, on desktop, adds them to the running Anki through the
AnkiConnect add-on (`AnkiConnectClient`, bound as `AnkiConnection` in the JVM data module, at
http://127.0.0.1:8765): it creates the "Idiomiko" note type and the decks when missing, asks
`canAddNotesWithErrorDetail` which notes Anki already has (the same cloze in the deck), stores the
added notes' audio with `storeMediaFile` and adds them with `addNotes`. Terms whose notes are in
Anki afterwards count as exported either way.

## Building and testing

```
./gradlew :desktopApp:run
./gradlew :androidApp:installDebug
./gradlew :webApp:wasmJsBrowserDevelopmentRun
./gradlew :core:domain:jvmTest :core:data:jvmTest :feature:reading:jvmTest
./gradlew :core:domain:wasmJsBrowserTest       # parser tests in a headless browser
```

`TentenDeinflectTest` (core/domain) checks the Japanese rules against the 209 word pairs of 10ten
Japanese Reader's deinflection tests (GPL-3.0). The forms they need that Yomitan's rules lack are
in `rules/JaExtraTransforms.kt`, hand-kept beside the generated `JaTransforms.kt`: -ないで,
-ていらっしゃる, -なさる, -いたす, お〜になる, -得る, -ざるを得ない, Kansai -どる and the
irregular する-verbs, the masu-stem ones derived from Yomitan's -なさい rules.

`JapaneseNotes` (core/domain morphology) ports 10ten's readers of Japanese numbers (五十六, 39,800万),
modern era years (昭和56年 is 1981; the eras before 1873 need a calendar table and are left out)
and floor areas (四畳半 is 7.29 m², with the regional mat sizes); the term pane shows them for the
text at the term in its sentence, an era name just before the word included.

From the Zhongwen Chinese reader (GPL-2.0-or-later): `Chinese.syllables` cuts pinyin, spaced or
joined, into syllables by its syllable table (`Zhuyin.kt`), the cut with the fewest syllables;
`toneColored` (core/ui) colours them by tone in Zhongwen's standard colours, in the reader and the
term pane ("Tone colours" in the reader's settings); `Chinese.zhuyin` writes them in bopomofo
("Zhuyin"); and `ChineseGrammarWiki` links the words AllSet Learning's Chinese Grammar Wiki has
notes on (simplified spellings) from the term pane's dictionary links.

## Chinese scripts

A Mandarin language can be read in simplified or traditional characters (`Language.chineseScript`,
kept in the `language_scripts` table; none keeps texts as written). `ChineseConverter` converts with
OpenCC's tables (Apache-2.0, bundled in core/ui `files/opencc`, loaded by `ChineseScripts.prepare`
from `ResourceChineseScriptTables`): OpenCC's s2tw chain to traditional (Taiwan's character variants,
no regional words) and tw2s to simplified. `SegmentingParser` converts a text into the language's
script before cutting it, so its tokens, saved terms (`TermTextNormalizer`), highlighting and
lookups are all in that script; the term pane shows dictionary headwords, and the frequency list
its words, in it (`DictionaryLookup.inScript`, `FrequencyList.inScript`). The tables load at start
when a language uses a script (`ChineseScriptService.prepareIfUsed`) and before Chinese terms are
found or saved. `ChineseScriptService.setScript` changes a language's script, rewriting its saved
terms (a term saved in both becomes one, keeping the more advanced status) and remaking the
sentences of its texts. Choosing Mandarin asks which characters (`ChineseScriptPrompt`); the
reader's settings change it later.

`YomitanTranslatorTest` (core/data) runs Yomitan's own translator tests: its test dictionary and
expected results (`core/data/src/jvmTest/resources/yomitan`, copied from Yomitan's `test/data`,
GPL-3.0) are imported and looked up through the app, which must find the same words, readings and
inflections. Refresh them from a newer Yomitan by copying those files again.

iOS: ML Kit ships only as CocoaPods, so run `pod install` in `iosApp` and build from
`iosApp/iosApp.xcworkspace`. New Swift files must be added to `project.pbxproj`. ML Kit's
binaries have no arm64 simulator slice; on Apple Silicon, `xcodebuild` builds for devices
with `-destination 'generic/platform=iOS'`, while simulator runs would need an x86_64 Kotlin
target under Rosetta.

## Releases

The tag of a published GitHub release says who gets it (`.github/scripts/release_kind.sh`):

| | Quick, `v0.37.0-quick.1` | Beta, `v0.37.0-beta.1` | Release, `v0.37.0` | Data, `courses-v1` |
|---|---|---|---|---|
| Firebase App Distribution | yes | yes | yes | |
| Google Play's open testing | | yes | | |
| Google Play, to every user | | | yes | |
| TestFlight's public link | | | yes | |
| App Store, once approved | | | yes | |
| Desktop apps, web app, the website, desktop updates | | | yes | |

```bash
gh release create v0.37.0-quick.1 --prerelease --notes "What to try"   # the APK on Firebase, nothing else
gh release create v0.37.0-beta.1 --prerelease --notes "What to try"    # Android testers
gh release create v0.37.0 --notes-file notes.md                        # everyone
```

iPhone and Mac builds are made only for a release. To try the iPhone app before one, run the App Store workflow by hand
with **testers** ticked.

Number the betas up (`-beta.2`, …) and publish the release from the commit of the last good one. Do not turn a beta
into a release by unticking its pre-release mark: that builds nothing. The stores take their "What's new" from the notes'
`## What's new` section, leaving out the lines about other platforms; a beta's notes need no headings.

`.github/workflows/release.yml` builds the apps and attaches them to the release, and publishes on Google Play;
`.github/workflows/appstore.yml` does the iPhone app. Both can also be started by hand from the Actions tab.

- The Mac the iPhone app is built on, and the oldest iOS SDK allowed, are in `.github/ios-build.env`.
  `.github/scripts/ios_mac.sh` picks the newest released Xcode on that Mac and stops the build when its SDK
  is older. When Apple announces a newer minimum (App Store Connect mails ITMS-90725), raise both lines there.
- On iOS every build of 0.37.0 is version 0.37.0 with a higher build number, as Apple allows numbers only. Outside
  testers get a build after Apple's beta review.
- Google Play publishes with the `PLAY_SERVICE_ACCOUNT` secret: the JSON key of the service account `play-publisher`,
  which the Play Console lets release this app and nothing else. Testers join by
  <https://play.google.com/apps/testing/com.idiomiko>. Google reviews betas too.
- To rehearse it, run the Release workflow by hand with an existing tag, **dry run** and **play** ticked: Google Play
  checks the upload as it would a real one, and nothing is published.
- The tag gives the version: `v0.1.0` produces `Idiomiko-0.1.0.apk` with the workflow
  run number as the Android version code. macOS installers need a major version of at least
  1, so tags below `1.0.0` are packaged as `1.0.0` inside the DMG; the file name keeps the
  tag version.
- To sign the APK with a release key, add the repository secrets `ANDROID_KEYSTORE_BASE64`
  (the keystore file encoded with `base64`), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`
  and `ANDROID_KEY_PASSWORD`. Without them the APK is signed with the debug key, which
  installs fine but cannot update an app signed with another key.
- Data releases (`courses-v1`, `freedict-v1`, …) carry data files alone. Publishing one, or a beta of either kind, runs a job
  that marks the newest app release as GitHub's latest again, since the website and the README's links read that.
- The packaged desktop app gets the tag's version as `-Didiomiko.version`, which its updates compare.

### Desktop updates

The desktop app looks for a new release when it starts, at most every 20 hours (Settings > App
updates switches it off and checks by hand), and offers it in a banner across the top: install
and restart, what's new, later, or skip this version. `DesktopAppUpdater` (core/data `jvmMain`)
reads GitHub's list of releases, takes the newest non-draft, non-pre-release `vX.Y.Z` that is
newer than `idiomiko.version` (a run from the sources has none and is never offered one), picks the
asset for the installation (`Installation`: the `.app` from the DMG on Apple Silicon, the
per-user MSI, the DEB or RPM under `/opt`, or the tarball), streams it to the temporary folder
and checks it against the SHA-256 GitHub records for each asset. Installing: on macOS, Windows and
from the tarball a script started before the app quits waits for its process to end, replaces the
app (the DMG's bundle copied with `ditto` beside the old one, which is removed only once the new
one is in place; `msiexec /passive` upgrading through the MSIs' shared upgrade code; the tarball's
folder swapped in) and opens it again; DEB and RPM are installed with `pkexec dpkg -i` or
`rpm -U --replacepkgs --nosignature` while the app still runs, and the new version is started
after. The RPMs are unsigned, and from Fedora 45 on rpm refuses that by default
(`%_pkgverify_level all`) unless told not to look for a signature; the SHA-256 check above vouches
for the download, and rpm still checks the package's own digests. The scripts log to
`update.log` beside the download. An Intel Mac (no DMG of its own), or an app in a folder it
cannot write to, is offered the release page instead.

To try an update without publishing a release, build an older app and a newer installer with
`-PreleaseVersion`, serve a copy of GitHub's releases JSON that points at the installer (with its
`digest`), and start the older app with `-Didiomiko.updateFeed=<that URL>` (and `-Didiomiko.dataDir`,
to keep the library out of it). `AppUpdatesTest` runs the macOS and tarball scripts on real
archives (`hdiutil`, `tar`); `AppUpdatesScreenTest` the banner and the Settings card.
`.github/workflows/update-check.yml` does the whole thing on each system, by hand from the Actions
tab or when the updater changes: it builds version 0.0.1 and 0.0.2 installers, installs 0.0.1
(the DMG's app, the MSI, the DEB, the tarball), serves a releases list made by
`tools/make_update_feed.py`, and runs `UpdateInstallCheck`, which updates the installed app with
`DesktopAppUpdater` (with `sudo` for `pkexec`) and quits, then checks that 0.0.2 took its place. The
RPM is upgraded in a Fedora container with the command the app runs.

Locally:

```bash
./gradlew :androidApp:assembleRelease -PreleaseVersion=0.1.0 -PversionCode=1
./gradlew :desktopApp:packageDmg -PreleaseVersion=0.1.0
```

Desktop videos play in the Chromium of JetBrains Runtime's JCEF builds (`JcefVideo` in core/ui). Give
the desktop tasks one with `-Pidiomiko.jbr=<folder>` or `IDIOMIKO_JBR` (the folder a `jbr_jcef` archive
unpacks to, such as an IDE's `Contents/jbr`): `run` starts on it, and the packages carry all of it as
their runtime in place of the one jlink makes. The release workflow fetches the version it names in
`JBR_JDK` and `JBR_BUILD`. Without one the app is the same, but videos open in the browser. JBR's
Chromium has no H.264, so video links in it play WebM (VP8, VP9, AV1) and the rest open in the browser.

## Languages

The catalog is fixed: `LanguageCatalog` lists the 92 learnable languages and the nine native
languages. The predefined language definitions (parsers and dictionaries) are generated into
`PredefinedLanguages.kt` by `tools/generate_language_defs.py` from a language definitions checkout;
the languages added since, or whose definitions changed, are written in the same format in
`tools/languages/<Name>.yaml` and generated into `AddedLanguages.kt` by
`tools/generate_language_defs.py --added`. `LanguageDefinitions.all` is both, an added definition
replacing the generated one of the same name. Every language's one sample book
is a tutorial on learning it with the app, written in that language: `tools/tutorial/<code>.txt`
(English is the source), turned into `Tutorials.kt` by `tools/generate_tutorials.py`. Databases
from before the tutorial lose the sample books they came with once (`RetiredSamples`, matched by
title and a fingerprint of the text) and get the tutorial. Languages written
without spaces between words (Chinese, Cantonese, Japanese, Thai, Lao, Khmer) are parsed by
`SegmentingParser`, which cuts a run of the language's letters into the longest words of its
`Lexicon`, from the left, as Yomitan scans text; Japanese also accepts a stretch that its Yomitan
rules deinflect to a word ("食べました" for "食べる"). `LexiconService` gives a language its
lexicon before a page is parsed: the words and forms of its frequency list and every headword and
form of its installed dictionary packs, made again when the installed packs change. Without a
lexicon, each Chinese character is a word and a Thai, Lao or Khmer run stays whole. Korean is
space-delimited, but `KoreanParser` cuts the particles off a word (학교에서 is 학교 + 에서, 집에도 집 +
에 + 도), each in the form the sound before it takes (이/가, 을/를, 으로/로), the copula after a noun too
(학생이에요), when the word before them is in its lexicon; of the cuts and the word left whole the
commonest by the lexicon's ranks wins, as `SegmentingParser` cuts Chinese, so a word of the frequency
list stays whole (사과; 나가, a form of 나가다), one only a dictionary has never does against a cut after a
word of the list (집은 is 집 + 은, not 집다's form), and verbs keep their endings (먹었어요). Lookup finds a
particle under the pack's suffix entry ("-에서"). Any language
outside the catalog found in the database is removed on start together with its books and terms.

## Design system

Screens are built from `core/ui`.

- **Theme and tokens.** `IdiomikoTheme` holds the colours per `AppTheme`. The corner radii of
  `AppShapes` (tiny 4dp, small 6dp, compact 8dp, control 10dp for buttons, fields, chips and rows,
  panel 12dp, card 14dp, large 18dp for dialogs and sheets, pill, circle) are also the theme's
  Material shapes. `theme/Tokens.kt` has the rest:
  - `AppAccents`: the accents of tiles, charts, language codes and covers, the same in every theme;
    also the cloze highlight, the ink on status tints and the Chinese tone colours.
  - `RatingColors`: a flashcard's answers.
  - `AppAlpha`: the strengths of tints, from `faint` to `strong`.
  - `AppBorders`: `hairline()` for the 1dp outline, `selected()` for the 1.5dp ring of a chosen thing.
  - `AppSizes`: the control, touch and row heights, icon sizes from `iconTiny` to `iconHuge`, dots,
    tracks, tiles, and the widths of dialogs, panels and pages.
  - `AppSpacing`: the spacing scale on a 4dp grid, from `xxs` (2dp) to `giant` (48dp), for every
    padding and gap.
  - `AppElevation`: the shadows of thumbs, tooltips, menus and popups.
  - `AppText`: the text roles (`figure`, `pageTitle`, `screenTitle`, `headline`, `sectionTitle`,
    `itemTitle`, `smallTitle`, `emphasis`, `label`, `labelStrong`, `badge`) and the flashcard
    styles.
- **Controls** (`components/Controls.kt`):
  - Buttons: `PrimaryButton` (the page's main action), `SecondaryButton` (outlined, or `tint`ed) and
    `QuietButton` (text). Each takes `tone = ButtonTone.Danger` for actions that delete, and
    `size = ButtonSize.Compact` for dense places or `Large` for a card's or phone screen's one big
    action. Each has a short form with a label, an icon, a trailing icon, a badge and a `loading`
    spinner.
  - `ToggleButton` (on or off, with a count) and `LinkText`.
  - `SelectButton` and `SelectMenu`, which open a choice.
  - Fields: `AppTextField`, `NumberField` and `LabeledField`.
  - `AppDialog`, `AppFilterChip`, `AppSwitch` and `AppSlider`.
- **Indicators** (`components/Indicators.kt`): `AppIconButton` (Small, Regular or Large; Plain,
  Filled, Outlined or Tonal; `selected` and `loading`), `AppProgressBar` for a task, `ProgressTrack`
  for how much is done, `AppSpinner`, `AppDivider`, `AppVerticalDivider`, `AppCheckbox`,
  `AppTriStateCheckbox` and `AppSnackbar`.
- **Chips** (`components/Chips.kt`): `Tag` (Small, Medium or Large; Soft, Solid or Neutral),
  `CountBadge`, `StatusDot`, `StatusPill`, `SelectableChip` (filters and views, with a count, a dot
  or a ×) and `RemovableChip`.
- **Rows** (`components/Rows.kt`): `SettingRow`, `SwitchSetting`, `CheckSetting`, `NavigationRow`,
  `SliderSetting` and `KeyValueRow`.
- **Notices** (`components/Notices.kt`): `TintedSurface`, `InfoBanner` (with `dense` inside cards)
  and `Notice` (a title, a message, a spinner while busy, an action).
- **Motion** (`theme/Motion.kt`, `components/Motion.kt`):
  - `AppMotion` holds the durations (`short` 150 ms for a colour, `medium` 250 ms for something that
    moves or grows, `long` 400 ms) and the easings. `AppMotion.spec()` returns an animation spec that
    snaps when motion is reduced.
  - Motion is reduced (`LocalReduceMotion`) when the system asks: Android's animations off, iOS's
    and the browser's Reduce Motion.
  - `Reveal` and `RevealValue` open and close panels; `Appear` fades notices and answers in (and,
    with `grow`, the next flashcard); `PopIn` pops a mark in, as a right answer's tick.
    `animatedCount()` runs a number to its new value. `itemMotion()` lets a list's items glide when
    the list is filtered or sorted. `pressScale()` shrinks a tappable card a touch while it is pressed.
  - Lists fetched from the network (News, Wikipedia, Find books, the Examples search) show
    `PlaceholderCards` while they load, shimmering unless motion is reduced. `LoadingIndicator` shows
    its spinner only after `AppMotion.loadingDelay`, so a quick local load flashes none.
  - The segmented toggle's highlight and the underline tabs' line slide to the chosen one. Chips,
    toggles and tabs fade between their colours, and progress fills smoothly.
  - Screens change with a quick crossfade (`AppNavHost`).
  - In the reader, a word's colour fades to its new status. A flashcard grows in place to show
    its answer, without turning over.
- **Overlays** (`components/Overlays.kt`): `AppBottomSheet` for phones, `AppDialogSurface` for
  dialogs with content of their own, `SidePanel`, `PopupCard`, `BarSurface`, `AppTooltip` and
  `AppRichTooltip`.
- **Patterns** (`components/Patterns.kt`): `Modifier.cardSurface()`, `AppCard`, `EmptyState`,
  `SelectionBar`, `TableHeader` with `TableHeaderCell`, `SegmentedToggle` (Soft or Solid; `fill` for
  phones), `CountTabs`, `UnderlineTabs`, `SearchField` (live, or run with the keyboard's search key)
  and `OverflowMenu` (a row's ⋮ actions).
- **Headers and cards** (`components/ContentCards.kt`): `ScreenHeader` (with a way back to Settings
  or a breadcrumb trail), `CardHeader`, `PaneHeader`, `SectionHeader`, `ContentCard` (with `dense`
  for phones), `IconTile`, `CodeTile`, `SliderStepper` and `NumberStepper`. Pickers and menus are
  built from these.

`DesignSystemTest` fails when a screen does any of the following:

- imports a Material component the design system wraps (buttons, fields, dialogs, chips, icon
  buttons, progress, dividers, checkboxes, switches, sliders, segmented buttons, badges, list
  items, cards, surfaces, tooltips, bottom sheets, snackbars, `Dialog`);
- writes a colour literal or a border width of its own;
- writes a radius of its own (`RoundedCornerShape(10.dp)`; shapes with different corners are fine);
- writes `CircleShape`, a tint strength (`copy(alpha = 0.1f)`) or an icon size of its own;
- sets a button's height, or an animation's own duration;
- writes a padding, a gap or a size in dp of its own (a one-off size is a named constant in its
  file), a fixed font weight instead of a text role, a text size in sp, a shadow's depth, or
  `Color.White`/`Color.Black`.

`DesignSystemGalleryTest` draws every component in
the light and dark themes; run it with `DESIGN_GALLERY=<folder>` to get the pictures.

## Interface languages

The interface is in English, Chinese (simplified), French, German, Greek, Polish, Portuguese
(Brazilian), Russian and Spanish (`UiLanguage.supported`), chosen on the Languages page and stored
as `UserSettings.uiLanguage`. Interface text goes through `tr("English text")` and
`trPlural(count, "{0} book", "{0} books")` in `core/ui/.../i18n`: the English text is the key,
`{0}`, `{1}`… are placeholders, and `UiLanguage.code` is snapshot state set at the app root, so
screens recompose when it changes. Each language's texts live in `i18n/<code>/`, one map per area
of the app in the same order as the others (`translationOf(code)` gives them); a plural maps the
English "other" form to the language's forms separated by `|`, as many as `pluralForms` says and
in the order `pluralIndex` (CLDR's rules for whole numbers) picks them. `languageInSentence` puts
a language name into a sentence as each language needs: lower case in French, Spanish,
Portuguese and Greek, and the adjective declined in Russian and Polish. `formatCount` groups
thousands as the language does. `TranslationsTest` reads the sources of every module and fails
when a literal passed to `tr` or `trPlural` has no entry in some language (it prints the missing
ones ready to paste), when placeholders or plural forms are off, when the languages do not
translate the same texts, or when two areas translate a text differently; so pass `tr` one plain
literal, never a string template. Text that comes from data (language names, option labels) goes
through `tr(value)` and needs its entries added by hand. To add a language, add its code to
`UiLanguage.supported`, `LanguageCatalog.interfaceLanguages` and `translationOf`, its maps, and
its rules in `pluralForms`, `pluralIndex`, `languageInSentence` and `formatCount`.

## Translation engines

`TranslationEngine` names the engines; `UserSettings.effectiveEngine()` falls back to MyMemory
when the chosen engine lacks credentials or a local runtime. `RoutingSentenceTranslator`
dispatches sentence translations, `TranslationSuggestionProvider` term suggestions, and
`CachedSentenceTranslator` caches results for a day per sentence and engine.

- Google: Cloud Translation v2 with an API key.
- On device: `LocalSentenceTranslator`. Desktop uses Argos Translate through a Python worker
  (`core/data/src/jvmMain/resources/argos_worker.py`); the app downloads a standalone CPython
  build into its data folder and pip-installs `argostranslate` on first use. Android uses ML Kit
  directly; iOS uses ML Kit through the Swift `MlKitTranslatorBridge`, which implements the
  Kotlin `OnDeviceTranslatorBridge` and is handed to `MainViewController`. Both phone
  implementations share `LanguageModelTranslator`.

Secrets go through `SecureStore`: macOS Keychain (Security framework via JNA), iOS Keychain,
Android Keystore (AES-GCM), Windows DPAPI, the Linux keyring via `secret-tool` (or an owner-only
file), and sessionStorage in the browser.

## Speech engines

`SpeechEngine` names the engines and `LocalSpeechEngine` is the contract for the ones that
synthesize audio themselves: packages to download, voices per language, and
`synthesize()` returning WAV bytes. `Speaker` in core/ui routes a request to the chosen engine
and plays the result with `WavPlayer`, or hands it to the system `SpeechSynthesizer` when the
engine has no voice for the language or fails.

- Desktop: `PiperSpeechEngine` and `KokoroSpeechEngine` run in the managed Python
  (`ManagedPython`, shared with Argos) through `tts_worker.py`, with the pip packages
  `piper-tts`, `kokoro-onnx` and `soundfile`. Piper voices come from the rhasspy/piper-voices
  catalog (`PiperCatalog`); Kokoro's model and voices from the kokoro-onnx release files.
  Kokoro reads most languages with kokoro-onnx's eSpeak, but Chinese and Japanese with misaki's
  readers, which its voices were trained on (`misaki`, `jieba`, `pypinyin`, `cn2an`, `fugashi`,
  `unidic-lite` and a few small helpers, about 74 MB), passed to kokoro-onnx as phonemes. The
  worker's status lists the readers that fail to load, and the engine is not ready while any
  does, so an installation made before they were added offers Install again, which adds them.
- Android and iOS: `SherpaPiperEngine` and `SherpaKokoroEngine` (core/data commonMain) run in
  sherpa-onnx through a `SherpaRuntime`. Models are the `.tar.bz2` archives of the sherpa-onnx
  `tts-models` release; the list of packaged Piper voices is generated into
  `SherpaPiperVoices.kt` by `tools/generate_sherpa_voices.py`. Kokoro there reads Chinese with
  the model's Chinese lexicon and number rules and the rest with eSpeak; Japanese is left out,
  as sherpa-onnx has no Japanese reader for it.
  - Android: `AndroidSherpaRuntime` uses sherpa-onnx's Java API, whose library is resolved from
    its GitHub release through an Ivy repository in `settings.gradle.kts`.
  - iOS: `IosSherpaRuntime` (shared iosMain) calls the Kotlin interface `OnDeviceSpeechBridge`,
    implemented in Swift by `SherpaSpeechBridge` over `iosApp/iosApp/SherpaSpeech.swift`, which
    uses the C API of the prebuilt `SherpaOnnxC.framework` (fetched by `iosApp/SherpaOnnxC.podspec`)
    and the system bzip2 through the bridging header. `SherpaSpeech.swift` has no dependency on
    the app, so it can be compiled against sherpa-onnx's macOS library and run on a Mac.
- Web: `WebPiperEngine` and `WebKokoroEngine` (core/data wasmJsMain) run Piper and kokoro-js
  in the browser. Kokoro's voices other than English get eSpeak phonemes from a piper-phonemize
  wasm build; Chinese and Japanese are left out, as misaki's readers do not run there.

Recorded words come before any engine in the term pane: `WordRecordings` asks
`CommonsRecordingSource` for files on Wikimedia Commons the way Yomitan's audio sources do, Lingua
Libre's (`LL-Q<id> (<ISO 639-3>)-<speaker>-<word>.wav`, in the category of the language) and
Wiktionary's (`<code>(-<region>)-<word>.ogg`), and plays Commons' MP3 transcode of each, the one
format every platform's `AudioPlayer` decodes. The pane names each recording's speaker and links to
its file page, where its licence (mostly CC BY-SA) is. An inflected form with no recording falls
back to its dictionary form's.

## Offline dictionary packs

Packs are gzip-compressed SQLite files (tables `meta`, `entries`, `forms`), one per source
language and gloss language, published as GitHub release assets and listed with their release and
download size in `DictionaryPackSizes.kt`; `DictionaryPacks` offers exactly those. The `v0.1.0`
release holds the packs built from kaikki.org dumps, `dictionaries-v2` the ones converted from
Yomitan's Wiktionary dictionaries (below). Pairs the Wiktionaries cover too thinly have no pack.

`tools/build_dictionary.py --source <code> [--target ru|en|de|fr|es|pt]` builds a pack from
kaikki.org dumps kept in the ignored `dictionaries/` folder: the gloss language's Wiktionary
section for the source language (`<language>-to-russian.jsonl` and so on) and the English
Wiktionary dump for the inflection tables (`kaikki.org-dictionary-<Language>.jsonl.gz`). With
`--target en` both come from the English dump. Compound forms are dropped because the app looks
up single tokens; Finnish and Hungarian possessive variants are left out for size; English
forms missing from both dumps are generated by rule and flagged `generated`. If the layout
changes, bump `FORMAT` in the script and in `DictionaryId` so older downloads count as not
installed.

`tools/build_yomitan_dictionary.py --source <code> --target <code>` (or `--pairs ka-en,ka-ru`)
converts a dictionary of wiktionary-to-yomitan (wty), the Wiktionary dictionaries Yomitan uses,
into the same layout: glosses and their tags from the structured content, the part of speech from
wty's tags, a transcription from wty's IPA dictionaries (the gloss language's edition, else the English one), and the forms table from the dictionary's
"form of" entries, to which the forms of the language's English-gloss dictionary are added. Entries
that only say a capitalised word is a name are dropped where an edition is full of them (the Greek
Wiktionary has a bot-made entry for every surname), and a pack with fewer than 1,000 entries besides
names is not written. A sense keeps up to three of its example sentences with their
translations (`examples` in the senses JSON). Japanese and Chinese packs also have a `readings`
table (each headword's kana or pinyin, the pinyin without the other romanisations wty adds), and
Japanese packs a `kanji` table from KANJIDIC2 (EDRDG, CC BY-SA 4.0: meanings in the gloss language
where KANJIDIC2 has it, else English; on and kun readings, strokes, grade, JLPT level, frequency)
and a `pitch` table from Kanjium (CC BY-SA 4.0; "The pitch accent notation was provided by Uros O.
through his free database"), both read from `dictionaries/japanese/`. The Japanese packs of the languages JMdict has glosses in (en, de, ru, es, fr) add JMdict's entries
(EDRDG, CC BY-SA 4.0, read by `tools/jmdict.py` from `dictionaries/japanese/JMdict.gz`) for the
words and readings wty lacks, an entry per headword and reading, leaving out the spellings JMdict
keeps for search only or marks irregular (they become forms); the entries JMdict marks as common
(news1, ichi1, spec1, gai1) are listed in a `common_entries` table, badged in the term pane and
ranked first. The Chinese-English pack likewise adds CC-CEDICT's entries (MDBG, CC BY-SA 4.0, read by
`tools/cedict.py` from `dictionaries/chinese/`) for the words and readings wty lacks, each simplified
spelling a form of its traditional headword and its measure words a tag. `tools/build_jmnedict.py`
builds ja-names, Japanese names from JMnedict (EDRDG, CC BY-SA 4.0), an entry per spelling with a
sense per reading; installed, it adds its names after the entries of every Japanese lookup,
labelled JMnedict, but stays out of the lexicon that cuts text and of the readings above it.
These tables are optional:
the app reads them where a pack has them, and the format stays 1. Downloads are cached in `dictionaries/wty/`; built packs are
recorded in `dictionaries/wty/built.json`, and `--write-catalog` writes them into
`DictionaryPackSizes.kt` as the `dictionaries-v2` release, to which the files are uploaded. wty has
no Breton dictionary, so Breton's packs are built from kaikki.org with `tools/build_dictionary.py`
(its English, French and Russian Wiktionary sections) and recorded in the same list.

Word finders find a word of the learned language from the reader's own: `--glossaries` converts
wty's glossary dictionaries, the translation tables of the native language's Wiktionary, into
`<native>-<learning>-gloss` packs whose entries are native words and whose senses list the learned
language's words for one meaning, its label as the tag. They have the packs' layout, are
`DictionaryId(native, learning, glossary = true)` in the app (kept out of `DictionaryPacks.all`,
listed in `DictionaryPacks.glossaries`) and are published in the `glossaries-v1` release. The term
pane's "Find a … word from …" opens them.

FreeDict's dictionaries (https://freedict.org, GPL and other free licences) are published as
editions: `tools/build_freedict.py` reads FreeDict's database, downloads each StarDict release of a
pair whose languages the app knows (checking its SHA-512), converts it with `idiomiko dictionaries
convert` (from `./gradlew :cli:installDist`, on a data folder of its own) and names FreeDict, the
edition and the licence found in the .ifo description in the pack's meta; a dictionary with fewer
than 1,000 entries, or with no licence it recognises as free, is left out. The packs are
`<source>-<target>-freedict`, `DictionaryId(..., edition = "freedict")` in the app, recorded in
`dictionaries/freedict/built.json` and written by `--write-catalog` into `DictionaryPackSizes.kt`
as the `freedict-v1` release. `DictionaryPacks.find(source, target)` still gives the
Wiktionaries' pack where there is one and the FreeDict pack where there is not; a lookup in a pair
shows the entries of its installed editions after its own pack's, labelled FreeDict, as it does
the imported dictionaries' (`DictionaryService.companionsOf`), and the pair counts as available
when only an edition is installed.

Dictionaries of the user's own can be imported (and removed) on the Translation settings page
(`ImportDictionaryCard`, `DictionaryImportViewModel`): `DictionaryFiles`
(core/data `mdict/`) hands a zip to `YomitanConverter` (or to `StardictConverter` when it holds an
.ifo and no index.json), an MDict file to `MdictConverter` and a tar or gzip file to
`StardictConverter`, by their first bytes. Several files chosen together (a StarDict dictionary's
.ifo, .idx and .dict) travel as one tar (`DictionaryFiles.bundle`). On Android the picker offers
every file, as it filters by MIME type and has none for .mdx or StarDict's files
(`DictionaryFiles.pickerExtensions`). `idiomiko dictionaries convert` runs the same conversion from
the command line and writes the pack file, without touching the library.

`MdictFile` reads .mdx files as readmdict worked the format out: a UTF-16 XML header (its length
before it, a checksum after), the key section (block counts and sizes, then the index of key blocks,
zlib-compressed in version 2, then the key blocks: each key's record offset and its text), and the
record section (block sizes, then the blocks, every record running from its key's offset to the
next). Numbers are 8 bytes in version 2 and 4 in version 1. A block is 4 bytes of compression (0
stored, 1 LZO, 2 zlib, inflated by `inflateRaw` past its two-byte zlib header), 4 of checksum, and
the data; `Lzo` is the LZO1X decoder. Encrypted="2" hides the key index: each byte's halves are
swapped and it is XORed with the byte before, its position and `Ripemd128` of the index's checksum
plus 0x3695 (little-endian). Encrypted="1" (records tied to a registration key) and GBK or Big5
text are refused with a reason; UTF-8, UTF-16 and the `TextDecoding` charsets are read. A compact
dictionary's records use "`n`" style numbers that the header's StyleSheet (three lines a style)
turns back into tags. `MdictConverter` makes an entry per record, one sense whose glosses are the
lines its HTML shows (files `HtmlText`, "</br>" read as "<br>", the headword line dropped, up to 60),
and a form per "@@@LINK=" record; it writes the pack through `newSqliteFile`'s streaming form, so
ECDICT's 3.4 million entries (98 MB, a 417 MB pack) convert in about 20 s without holding every
statement. The .mdd resources (audio, images, styles) are not read.

`StardictConverter` (core/data `stardict/`) reads a StarDict dictionary from `Archives`: a zip, a
tar, either gzipped, or loose files; xz and bzip2 archives are refused with a request to extract
them. The .ifo gives the title, the description (shown as the attribution) and the field types
(`sametypesequence`, else a type letter before each field); the .idx (or .idx.gz) each headword
with its offset (32 bits, or 64 with `idxoffsetbits=64`) and size in the .dict (or the dictzip
.dict.dz, read as one gzip member); the .syn its synonyms, which become forms. Text fields (plain,
Pango, XDXF, HTML and the others in lower case) become glosses the way MDict records do, XDXF's
`<k>` headword dropped and its and Pango's line breaks kept; links to other entries (`bword://`,
`entry://`, `#word`) are no gloss; the phonetic field `t` is the entry's IPA; binary fields
(upper-case types: sounds, pictures) are skipped.

Any Yomitan dictionary can be imported on the Translation settings page. `YomitanConverter` (core/data)
reads the zip with `ZipArchive`, whose entries are inflated per platform (`Inflater`, zlib on iOS,
`DecompressionStream` on the web), and converts it in Kotlin the way the Python tool converts wty's:
term banks to entries and forms, wty's glosses lists, other dictionaries' glossary lists or list
items or text as senses, pitch accents, IPA and frequencies from the term meta banks (a
`frequencies` table, with the index's `frequencyMode` in the meta table), and kanji from the kanji
banks (the `kanji` table, its strokes, grade and JLPT level read from the banks' stats). A
dictionary of frequencies or kanji alone is a pack of those alone: the term pane labels entries
with the frequencies of the pair's imported dictionaries, and its kanji panel fills in from them
what the app's pack lacks. The pack is written
with `newSqliteFile` and stored by `DictionaryPackStore.installFile` as `imported-<key>`; the list
of imported dictionaries is kept in the settings (`SettingsImportedDictionaryStore`). Japanese and
Chinese words get an entry per reading (打つ read うつ and ぶつ), each entry's reading in the optional
`entry_readings` table; a word typed as one of its readings shows that reading's entries only. Lookups in a
pair's pack add the entries of its imported dictionaries after their own, each named by its title.

Android, iOS and desktop unpack a downloaded pack into app storage and open it read-only as a
second SQLDelight database; the web build keeps the compressed file in the browser Cache API and
inflates it in its own sql.js worker, which needs the pack host to allow cross-origin requests.
A pack file's `user_version` is its format, and the Android and iOS drivers refuse a file whose
version is above their schema's (the generated schema's is 1), so they open a pack with the
schema at the pack's format (`atFormat`), which neither creates nor migrates anything.

## Language rules

`core/domain/.../morphology` is Yomitan's language logic (GPL-3.0), ported: for each language,
the text processors that give a clicked word's other spellings (lowercase, without stress or
length marks, ё as е, ss as ß) and the inflection rules that lead from a form to its dictionary
word. `tools/export_yomitan_rules.mjs <yomitan checkout>` writes them from Yomitan's sources:
`YomitanLanguages.kt` names the processors each language runs, which are written by hand in
`TextProcessors.kt`, and `rules/<Code>Transforms.kt` holds a language's rules as data, listed in
`TransformRules.kt`. A Yomitan rule is a pattern, a function undoing the inflection and the
conditions (parts of speech, intermediate forms) it goes from and to; the exporter records each
function as data (letters cut and added at the ends, a fixed word, or a chain of replacements,
captured by running it on a probe string), and `LanguageTransformer` runs them as Yomitan's
transformer does. `Unicode.kt` normalises text (NFD, NFC), which Kotlin's common library cannot,
from the tables `tools/generate_unicode_tables.py` writes.

`DictionaryService` uses them when a pack has nothing under the clicked word, neither as a
headword nor as a form: the word's other spellings are looked up as the word itself, and the words
it may be an inflection of, of a part of speech its rules allow, as its lemmas, so the term still
gets its meaning and its parent.

## Course packs

The ready-made courses of a language are one download, which the app fetches on its own (`LanguageAssets`): a
gzip-compressed SQLite file (tables `meta`, `courses`, `lessons`) listed in `CoursePacks` and
published as an asset of the `courses-v1` GitHub release; there are packs for `pt`, `en`, `de`, `fr`, `es`, `ru`, `it`, `sr`, `nl`, `da`, `no`, `sv` and `el`.
`tools/build_courses.py --language <code>` checks each course in `tools/courses/<code>/` (written as its `BRIEF.md` says) and writes
`course-packs/courses-<code>.sqlite.gzip` (ignored by git); upload that file to the release and
update `downloadSize` in `CoursePacks`. If the layout changes, bump `FORMAT` in the script and in
`CoursePack`. A language's courses can pin the word list they were written against as
`tools/courses/<code>/wordlist.tsv`; `tools/check_course.py` then reads it instead of the app's list,
so rebuilding the app's frequency list does not shift the courses' bands (German, French, Spanish, Russian, Italian, Serbian, Dutch, Danish, Norwegian, Swedish and Greek do this).
The app's Uzbek list is the pinned one without most of the rule-made forms no text has; `tools/trim_uzbek_list.py`
writes it, and is run after the pinned list changes and before merging new Uzbek courses, so the forms they use stay listed.
For Spanish the checker also splits the pronouns attached to a verb (*dándoselo* is *dando* + *se* +
*lo*), counts a name of several words or with a hyphen (*San José*, *al-Ándalus*) as one known word,
and reads capital Roman numerals (*siglo XVI*) as numbers.
For Russian it folds ё into е, splits words at hyphens, skips the ending of an ordinal after digits (*5-го*), reads
Roman numerals as numbers, and accepts the case forms of the names a course lists (*Анна*, *Анны*, *Анной*).
For Italian it splits elisions (*l'amico*, *c'è*), counts the pronouns attached to a verb (*dimmelo*, *mangiarlo*)
as words of their own, and credits a list word written whole (*farci*) even where it also splits that way.
For Serbian (Latin script, ekavian) it counts the case forms of the names a course lists (*Šapac*, *u Šapcu*) as known; the list
also holds Cyrillic and ijekavian forms, which the checker accepts, so the texts keep to ekavian Serbian by the brief.
For Dutch it reads the short forms with an apostrophe in front (*'s ochtends*, *'t*, *'n*, *'k*, *'m*) as the words they stand for and keeps
words with an apostrophe inside whole (*auto's*, *zo'n*); the pack shows a list headword wordfreq split with an underscore (*om_liggen*) as its form.
For Danish it counts decades written with an apostrophe (*1960'erne*) as numbers, keeps a hyphenated word whole when the list has it
whole (*e-mail*, *id-kort*), and, as for Dutch, counts the genitive of a name of several words (*Maja Holms*) as the name.
For Cantonese, whose courses are adapted from the Mandarin ones and take their new words from each lesson, it has no band or coverage rule: it cuts words as the reader does, with the
taught words beside the list, and checks the length (a quarter longer at the top than other languages), that each new word is in its lesson and not taught before, and that no character is simplified-only.
For Norwegian it does the same for names and hyphenated words, counts decades (*1960-tallet*) as numbers, and
`extra_forms.tsv` adds the noun genitives (*husets*, *bilens*) and many inflections the wordfreq list misses.
For Swedish it reads an ending joined to an abbreviation with a colon (*tv:n*) as the abbreviation and counts decades
(*1960-talet*) as numbers; `extra_forms.tsv` links the adjective forms the list files as words of their own (*fint* to *fin*,
*mjuka* to *mjuk*) and adds noun genitives and weak-verb participles.
For Greek it reads the elided words (*σ' το*, *απ' τη*, *γι' αυτό*) as the words they stand for, takes a word with a
second accent before an enclitic (*όνομά μου*) as the word with its first accent, reads *ό,τι* as one word, skips the ending of an
ordinal after digits (*20ός*, *3η*), and keeps a hyphenated pair whole when the list has it (*σιγά-σιγά*); `extra_forms.tsv` adds
the verb, participle and noun forms the wordfreq list and Wiktionary miss.

## Book packs

A language's ready-made books are one download too, fetched on its own as well and offered on the empty
Books page: a gzip-compressed SQLite file (tables `meta`, `books`) listed in `BookPacks` and published as an
asset of the `books-v1` GitHub release; there is a pack for `pt`. The texts are authentic works under a
free licence (public domain, or CC BY-SA 4.0 for the Wikibooks and Wikipedia pages), listed with their
level, source and licence in `tools/books/<code>/books.json`. `tools/fetch_books.py --language <code>`
downloads the sources (the NLTK Machado de Assis corpus, pt.wikisource, pt.wikibooks, pt.wikipedia
leads) into `tools/books/.cache/` (ignored by git) and writes the cleaned texts to `tools/books/<code>/text/`
(checked in), each ending in its attribution line; `tools/build_books.py --language <code>` then writes
`book-packs/books-<code>.sqlite.gzip` (ignored by git) and prints the `downloadSize` for `BookPacks`.
Installing a pack adds its books to the library with the level and the manifest's tags, and a source URI
starting with `idiomiko-books://`, by which removing the pack finds them again; books of the pack that are
already in the library are left alone, so a user's edits survive a reinstall.

Installing a pack stores it like a dictionary pack and writes its courses into the database as
samples for every language it teaches, also ones added later. A pack lists a course's tags as
space-separated text; in the database each tag is a row of `course_tags`, linked to its courses
through `course_tag_map`, so the Courses screen can filter by several tags (any or all of them). Removing it deletes those courses,
with their lessons and the texts read from them, and the file. A course reaches a database once,
so a reworked course needs a new id.

## Free online libraries

Books > Find books (`Route.FindBooks`, `FindBooksScreen` in feature/books) searches three libraries
through `BookCatalog`s in core/data `discover/`: `GutenbergCatalog` reads Project Gutenberg's own OPDS
search (`/ebooks/search.opds/?query=l.<code> …`), which answers in about a second where Gutendex can
take most of a minute, and fetches texts from `/cache/epub/<n>/pg<n>.txt`; `GdlCatalog` reads the
Global Digital Library's content API, whose language slugs are regional (`pt-br`, `es-es,es-ni`), and
reads a book's ePUB whole, skipping picture books with fewer than 30 words. `WikisourceCatalog` uses
the language's wiki (`<code>.wikisource.org`): without a search, last month's most read pages from
Wikimedia's page-view API, kept to the works Wikidata types as literature (the most read pages also
hold laws, anthems and prayers), and with a search the wiki's own, a chapter (`Work/II`) standing for
its work; Wikidata names the authors, from the edition or the work it is an edition of (P50, P629).
A work is judged by its first chapter through the wiki's `action=parse`, without the `ws-noexport`
header, and added from the ePUB of Wikisource's export tool (`ws-export.wmcloud.org`), without the
title page, the credits and the work's page when that only lists the chapters (`EpubText.read`'s
`keep`). Wikimedia asks for a User-Agent with a contact address, and `origin=*` lets the web build
read the wikis. `BookDiscoveryService`
judges a book by the running words of its opening the reader knows (95% easy, 85% medium); a
Gutenberg or Wikisource book is judged as it is listed (`BookSource.judgedOnSight`), a GDL book only
when asked. The
downloads are sent with `Cache-Control: no-store`, or the client's cache would hand back the 64 KB sample
for the whole text. An added book's source URI is its page in the library, and its text ends with a
"Source:" line in the interface language. On the web only the Global Digital Library answers, as
Gutenberg sends no CORS headers. The idea and the API details come from the Learning with Texts fork
(HugoFara/learning-with-texts, public domain).

Libraries of one language set `BookSource.languages`; `BookDiscoveryService.sources(language)` offers
them after the general ones, and the screen turns its segmented row into chips past three. Each has
a `host` that marks its books in the reader's library. A catalog whose list does not give the licence
overrides `licensedText`, and the attribution is built from what the text says (Wolne Lektury's
closing notes: public domain, Free Art License 1.3 or CC BY-SA 3.0).

- `WolneLekturyCatalog` (pl): unsearched, the v1 collection `literatura-dla-dzieci-i-mlodziezy-2`;
  a search, `/api/2/books/?search=`, keeping `language == "pol"`. Text `/media/book/txt/<slug>.txt`
  without the title page (up to the first two blank lines) and the notes after the last `-----`; a
  work in volumes has no text of its own (404), so its `children` are read in order.
- `AozoraCatalog` (ja): the unofficial Bungo API (`api.bungo.app/v1`), as Aozora's own files are
  Shift_JIS, which common code cannot decode on every platform. Unsearched, `juvenile=true` by
  `access_count`; its search matches titles only (12 characters), so a query naming an author
  (`/persons`) lists that author's works. Ruby `《》`, `｜`, notes `［＃…］` (with the `※` of a missing
  character), the markup legend between the two rules and the `底本：` colophon are taken out.
- `LitteraturbankenCatalog` (sv): `/api/list_all/etext` fetched once with `include=` (without it each
  record carries its pages), sorted by popularity and kept to `epub_license == "cc-0"`; the rest have
  the bank's own undocumented terms. EPUB `/txt/epub/<authorid>_<titleid>.epub` without the
  `titelsida`/`kolofon` bodies.
- `BenYehudaCatalog` (he): the GitHub dump's `pseudocatalogue.csv` (`Csv`), fetched once; unsearched,
  fables then prose; texts from `txt_stripped/` (no niqqud), and searches compare without points.
- `AdlCatalog` (da): tekster.kb.dk's JSON results carry every work's whole text, so results come from
  `text.atom`, faceted to `adl`, works and `has_text_ssi=yes`. Unsearched, Andersen's fairy tales from
  the five volumes of the critical edition (`f[volume_title_ssi]`), one volume at a time. The work's
  HTML page between `id="root"` and `scrollTop`, through `HtmlText.text`'s `skipped` filter for the
  scissor links, page numbers and notes (its `.xml` answers 500). CC BY-NC-SA.
- `GanjoorCatalog` (fa): one text per poem or story. Unsearched, the Golestan (cat 1665 and its
  chapters, fetched as the list needs them); a search, `/poems/search` with paging in the
  `paging-headers` header. Text from the poem's `htmlText` with its extras off, harakat removed.
- `AdamastorCatalog` (pt): the `/catalogo/` page's `fg-thumb` links (title and author in the cover's
  alt text), searched locally; the EPUB link on the book's page, read without `capa`, `titulo`,
  `ficha_tecnica`, `indice` and `contracapa`. CC BY-SA 4.0.

- `StorybooksCatalog` (every language it has): Global Storybooks' collections on GitHub (`sbc-source`,
  `sbno-`, `sbuk-`, `sbjm-`, `sbk-`, `sbug-`, `asp-`, `lida-`, `pb-`, `isb-source`), each listed once
  through jsDelivr (`data.jsdelivr.com/v1/package/gh/global-asp/<repo>@master/flat`, no rate limit)
  and read from `cdn.jsdelivr.net`. A story is `<lang>/<number>_<slug>.md`: `# Title`, pages after
  `##`, credits as `* Text: …`. The first seven collections number the African Storybook's stories
  alike, so a language has each once. A page's 20 files are fetched as it is listed, for their titles
  and authors, and kept. `nb` serves Norwegian; `ha-ne`-style folders their base language.
- `StoryWeaverCatalog` (the languages of `data/storyweaver/`; not in the browser, which reads no
  PDF): Pratham Books' StoryWeaver as Kolibri Studio keeps it (channel
  `131e543dbecf5776bb13cfcfddf05605`, published 2018, CC BY 4.0), whose own site needs a login for a
  book's text. Kolibri's catalog marks every book English, so `tools/build_storyweaver_index.py`
  reads every PDF whose title is in a script pdftotext reads whole (Indic scripts and Arabic come
  out broken, and Hebrew falls apart into letters) for the language its back cover names ("(Portuguese)"), its level ("This is a Level 2
  book"), its credits and its length, leaves out books in two languages, in languages the app does
  not know and of fewer than 30 words, and writes `data/storyweaver/<code>.tsv` (file id, level,
  words, title, authors, description, cover). The app reads a language's file through jsDelivr from
  this repository; a book is `content/storage/<a>/<b>/<id>.pdf` on Studio, read with `pdfLines`
  without the cover's title and credits, the page numbers and everything from "This book was made
  possible by Pratham Books", "Story Attribution:" or "Illustration Attributions:" on; Kangxi
  radicals (⿃) become the characters they stand for. Rerunning the script reads only new books (the
  texts are kept in `tools/books/.cache/storyweaver/`); `--write` rebuilds the index from them and
  writes the languages it has into `STORYWEAVER_LANGUAGES` in BookDiscovery.kt.
- `ElgCatalog` (fr): Ebooks libres et gratuits' OPDS (`/opds/feed.php`); unsearched `mode=genre&id=6`
  (Jeunesse), a search `mode=search`, pages from 0. The ePUB without calibre's `titlepage`, a short
  title page and everything from "À propos de cette édition électronique". "Non-commercial use".
- `TextGridCatalog` (de): `tgsearch-public/search` (XML; `hits`, `start`), filtered to the Digitale
  Bibliothek project; unsearched the Grimms (`edition.agent.value:"Grimm, Jacob und Wilhelm"`), a
  search `(title:w* OR edition.agent.value:w*)` per word, as its plain search matches the texts.
  Biographies, prefaces and notes are left out by title. Text `/aggregator/text/<uri>` without the
  author and title lines and a repeated heading. CC BY 3.0.
- `LiberLiberCatalog` (it): WordPress `/wp-json/wp/v2/pages`, kept to pages linking
  `opera_url_epub` (books, not authors or audiobooks); unsearched `search=ragazzi` (young people's
  fiction on the cards), a search by title (`search_columns=post_title`), then by text when no title
  matches. The ePUB is guessed at `liberliber.eu/mediateca/libri/<s>/<surname>/<work>/epub/<surname>_<work>.epub`
  (slug hyphens as underscores), else read from `/opere/download/?op=<id>&type=opera_url_epub`
  (1.7 MB of HTML, `value="…epub"`). Licence from the card's "licenza".
- `ElejandriaCatalog` (es): no API and a search drawn in the browser, so the sitemap (2,300 books,
  400 KB) is searched by the words of its addresses, accents dropped; unsearched, three children's
  collections, cut before the "Otros libros populares" beside them. A listed book's page gives its
  title, author, cover (`og:` tags) and the "Descargar en ePub" file id for
  `/libro/link_descarga_libro/<book>/<file>`; the site's greeting and thanks are cut from the text.

Considered and left out for now: DBNL (nl), whose public-domain CSV takes about a minute to serve;
MEK (hu), Bokselskap (no), az.lib.ru (ru, cp1251 over plain http), Perseus (la, grc), GRETIL (sa),
Kanripo (Classical Chinese) and Netútgáfan (is), all workable and noted in the research for later.

News drops an article in English from a feed of another language (some editions of The Conversation
carry their English one's): its title in Latin letters and 4% or more of the letters of its title and
opening in words only English uses ("the", "and", "with"…), by letters so unspaced Chinese counts
fairly. WordPress's "The post … appeared first on …" is cut from feed texts.

## News

News (`Route.News`, feature/news) lists the latest articles of the language's feeds in `NewsSources`
(core/domain `news/`), which `tools/news/generate_news_sources.py` writes from `tools/news/feeds.json`;
`tools/news/notes.md` records how the feeds were checked (a plain request answers, items from the last
month, three article pages with their text) and the ones that failed. `FeedNewsReader` (core/data
`news/`) reads RSS 2.0, RDF and Atom, with RFC 822 and ISO dates and the feeds' categories as topics,
and takes an article's text from the feed when the source carries it whole (`textInFeed`, from
`extraction: feed`; RÚV and Radio Sweden's easy news show their text only to a browser) or from its
page through `ArticleText`: the paragraphs under the element holding most of their text, or the
schema.org `articleBody` when that is longer; it falls back to the feed's text. `articleUrl` mends the
links that miss: UN News's `/feed/view` (406) and BBC Chinese's simplified feed linking to `/trad`. An
article opened becomes a book linked in `news_articles` (migration 22), which `listBooks` leaves out
as it does `course_lessons`; the reader then shows News in the bar and leads back to it.

A book can also start from any web page: the book form's Web page choice calls `WebPageReader`
(core/domain `web/`), which `HttpWebPageReader` (core/data `web/`) implements. It fetches the page and
decodes it by the header's charset, the page's `<meta charset>` or UTF-8. It reads the article with
`ArticleText.page`, which works like Mozilla Readability (Apache-2.0), whose lists of names it follows:
- hidden elements and those whose class or id name a comment, share bar, ad or related list are left out;
- lines that are mostly links are dropped;
- text loose in a block, and list items, count as paragraphs;
- `article`, `main` and article-like names weigh more, and the sections beside the best container come
  along;
- a page that comes to under 500 letters this way is read again without the names.

`PageMeta` takes the title (Open Graph, schema.org `headline`, then `<title>`, without the site's name),
language, author and site name. A link to a document (PDF, EPUB, text) is read by `FileTextExtractor`.
The news reader keeps `ArticleText.extract`, which reads no names, as its sites lay articles out in
"teaser" and "sidebar" elements. The browser cannot fetch other sites, so the web app registers no
reader and the form offers no Web page.

The News section's Wikis tab (`WikipediaViewModel`) reads `WikiArticles` (core/data `news/`) for the
`Wiki` chosen on its chips: Wikipedia, Simple English Wikipedia (en), Klexikon and MiniKlexikon (de,
klexikon.zum.de and miniklexikon.zum.de, API at `/api.php`), Wikivoyage and Wikibooks (their open
editions, listed in `Wiki.languages` from the sitematrix). All are CC BY-SA 4.0 and have TextExtracts;
Wikimini (fr) lacks it and Vikidia sits behind a Cloudflare challenge, so both are left out. The
Klexikons have no page views (`countsViews`), so their list is `list=random`, always with more.
Wikimedia names a wiki's page views by its address (`pt.wikivoyage`, `simple.wikipedia`). Pages with
no introduction, such as a Wikibook's contents, are left out. A whole article is tagged with its
wiki's name. For each wiki: yesterday's most read pages from the page-view API (the day before when yesterday's are not
out), without the main page and the pages of other namespaces under any of their names
(`siteinfo` namespaces and aliases), and a batch request per page of 20 that gives each article's
plain-text introduction, its size (for the length filter) and whether it only lists a word's meanings.
An article is judged and read by its introduction, which the list already holds; "Whole article"
fetches the full extract (`exsectionformat=wiki`), drops the sections that are empty or only short
lines with no sentence (see also, references, links, whatever the language calls them), and keeps it
under the article's address plus `#whole`. Cantonese is `zh-yue`; Chinese asks for `variant=zh-hans`. The most read
leave out adult topics by their Wikidata item (one `wbgetentities` per page): a person whose occupation
(P106) is pornographic actor, erotic or webcam model or sex worker, a work of an adult genre (P136),
and an item that is, or is an instance or subclass of, pornography, human sexual behaviour, a sex
position, fetishism and the like (`ADULT_TOPICS`, one step up only); a search is not filtered.

## Word frequency lists

The Word frequency screen (feature/frequency) shows the most common words of the language being
learned, bundled as `feature/frequency/src/commonMain/composeResources/files/frequency/<code>.tsv`
for every language in `LanguageCatalog.targetLanguages`: one dictionary word per line, most common
first, written as the dictionary writes it ("Haus"), with up to 40 lowercase forms counted for it
after a tab. Lists have up to 10,000 words, and fewer where the language's dictionary, lemmatizer
or corpus is small (Belarusian about 3,800, Basque about 2,800). Toki Pona's list is its whole
vocabulary, ranked by the usage survey of lipu Linku, from which `tools/build_toki_pona.py` also
builds its dictionary packs, since no Wiktionary covers the language. Old Irish has no list: no freely
licensed corpus of it is big enough to count.

`tools/build_frequency_list.py --language <code>|all` makes them; it needs `pip install wordfreq
simplemma` and the `dictionaries/<code>-en.sqlite` packs. Counts come from wordfreq; Croatian,
Serbian, Estonian and Galician from FrequencyWords (OpenSubtitles); Belarusian and Latin from the
Leipzig Corpora Collection; a language none of these has, from its Wikipedia, counted from the
articles dump with the markup taken out; Ancient Greek from the New Testament as MorphGNT parses
it. A corpus of a language written without spaces (Thai, Lao, Khmer, Cantonese) is cut into words
as the app's parser cuts it, the longest the dictionary knows first; wordfreq's lists are cut
already. Breton's words are grouped with its French pack's forms, which are far more than its
English pack's. A language for which wordfreq keeps only its short list is blended with
the other sources. Downloads are cached in `dictionaries/frequency-sources`.

Korean is counted from whole words, FrequencyWords' and a Leipzig news corpus's blended (wordfreq
counts Korean in morpheme pieces, which no reader shows), each cut by `korean_pieces`, a port of
`KoreanParser` to keep in step with it. As the reader cuts by the ranks of the list it ships with, the
list is built again from cuts made with the last one's ranks until they no longer change; the first
cut keeps whole the words the counts say are a verb's form rather than a noun with a particle (가는
of 가다, but 나는 is 나 + 는), or the pack's word rather than one (바로, but 길이 is 길 + 이), and every word left whole that the reader could cut is listed among its
word's forms, beyond the first 40, so the reader leaves it whole too. Particles are words of their own,
the copula's forms (이에요, 예요, 입니다) are counted for 이다, and verb forms the pack lacks are grouped by
Yomitan's Korean rules (`tools/korean_inflection.py`, read from the app's `KoTransforms.kt`).
`KOREAN_WHOLE` and `KOREAN_CUT` in `tools/frequency_fixes.py` correct that first cut word by word; the
words of `KOREAN_CUT` are kept out of the list in every round, so the reader cuts them too.

Forms are grouped under their dictionary words with the pack's forms table, then simplemma for
forms the pack lacks. Both are noisy (pronoun tables list every pronoun as a form of the others,
aspect partners and look-alike nouns appear as forms), so each language's top 600 words were read
and corrected in `tools/frequency_fixes.py`. Change the general rules in the script with care:
those corrections were tested against them, so rebuild all lists and compare the top of each.

A word's status on the screen is its own term's, or else the furthest status among its forms the
reader has saved.

The vocabulary level (a band's button, which sets it to the rank just above the band as in
Language Reactor, or Settings → Vocabulary) is stored per language
in `vocabulary_levels`. Setting it saves every word ranked up to it, and its forms linked to it as
parent, as known terms, except text the language already has a term for; the terms it saved are
listed in `level_terms`, so a lower level deletes those still known and leaves any the reader
changed since.

## Platform notes

- Term pronunciation uses the platform speech engine: Android `TextToSpeech`,
  `AVSpeechSynthesizer` on iOS, the Web Speech API, and the OS speech command on desktop
  (`say`, PowerShell System.Speech, `spd-say`). Cantonese takes a voice tagged `yue` or `zh-HK`
  (`CantoneseVoices`); without one nothing is said, since the default voice may be Mandarin, so the
  reader's play controls are off and a playlist stops on `PlaybackProblem.NoVoice`.
- Dictionaries open in the platform browser; embedded web views are not used.
- The web build keeps its database in a sql.js worker (`webApp/.../resources/library.worker.js`)
  that saves the whole file to IndexedDB 1.5 s after the last write (within 10 s while writes go on)
  and when the page is hidden, and opens it again on the next visit, migrating it like any other
  platform. Only the tab holding the `idiomiko-library` Web Lock saves; other tabs work on their copy.
