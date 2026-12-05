package com.idiomiko.core.domain.books

import com.idiomiko.core.domain.dictionary.PackState

/**
 * A bundle of books in one language as one downloadable file: a gzip-compressed SQLite file
 * written by tools/build_books.py from free texts (public domain or CC BY-SA). Its books are
 * added to the library once installed, like books the reader makes.
 */
data class BookPack(
    val id: String,
    /** ISO 639-1 code of the language the books are in. */
    val languageCode: String,
    val title: String,
    val summary: String,
    val url: String,
    /** Size of the compressed file, shown before it is downloaded. */
    val downloadSize: Long,
) {
    companion object {
        /** The layout of the pack files, matching the "format" row of their meta table and PRAGMA user_version. */
        const val FORMAT = 1
    }
}

/** A book of a pack: the text with what the library needs to know about it. */
data class PackedBook(
    val id: String,
    val level: String,
    val title: String,
    val author: String,
    val summary: String,
    /** Where the text comes from, named in the library as the book's source. */
    val sourceUrl: String,
    val license: String,
    val tags: List<String>,
    val text: String,
)

/** The book packs the app knows how to download. */
object BookPacks {
    private const val BASE_URL = "https://github.com/zavanton123/idiomiko/releases/download/books-v1"

    /** The source every book of a pack is marked with, followed by the pack's id and the book's: how the library tells them from the reader's own books. */
    const val SOURCE_PREFIX = "idiomiko-books://"

    val all: List<BookPack> = listOf(
        BookPack(
            id = "books-af",
            languageCode = "af",
            title = "Afrikaans",
            summary = "Authentic Afrikaans texts from A1 to C1: children's stories, Wikipedia reads on South Africa, Leipoldt's camp stories, Von Wielligh's Bushman tales and legends, Langenhoven's Loeloeraai and Leipoldt's poems.",
            url = "$BASE_URL/books-af.sqlite.gzip",
            downloadSize = 311_771,
        ),
        BookPack(
            id = "books-ar",
            languageCode = "ar",
            title = "Arabic",
            summary = "Authentic texts from A2 to C2: African children's stories, Wikipedia reads on Arab cities, culture and history, and classics from Sindbad, the Thousand and One Nights and Kalila wa Dimna to Gibran, al-Manfaluti, al-Jahiz and Ibn Tufayl.",
            url = "$BASE_URL/books-ar.sqlite.gzip",
            downloadSize = 566_566,
        ),
        BookPack(
            id = "books-be",
            languageCode = "be",
            title = "Belarusian",
            summary = "Classic Belarusian texts from A2 to C2: folk tales, Andersen in Lastouski's translation, Kupala's comedy Paulinka, and the stories and novels of Biadulia, Haretski, Chorny and Jadvihin Sh.",
            url = "$BASE_URL/books-be.sqlite.gzip",
            downloadSize = 842_809,
        ),
        BookPack(
            id = "books-bg",
            languageCode = "bg",
            title = "Bulgarian",
            summary = "Authentic texts from A2 to C2: Vazov's poems for children, Wikipedia reads on Bulgaria, and the classic stories and novels of Yovkov, Vazov, Aleko Konstantinov, Botev and Zahari Stoyanov.",
            url = "$BASE_URL/books-bg.sqlite.gzip",
            downloadSize = 1_013_092,
        ),
        BookPack(
            id = "books-bn",
            languageCode = "bn",
            title = "Bengali",
            summary = "Classic Bengali from A1 to C2: Vidyasagar's primer and fables, Upendrakishore's folk tales, Sukumar Ray's nonsense, Wikipedia reads on Bengal, and the stories and novels of Tagore, Sarat Chandra, Bibhutibhushan and Bankim.",
            url = "$BASE_URL/books-bn.sqlite.gzip",
            downloadSize = 757_275,
        ),
        BookPack(
            id = "books-br",
            languageCode = "br",
            title = "Breton",
            summary = "Authentic Breton from B1 to C2: Wikipedia reads on Brittany, folk and fairy tales from Léon and Cornouaille, and early-1900s novels by Loeiz ar Floc’h, Loeiz ar Moal and Lan Inizan.",
            url = "$BASE_URL/books-br.sqlite.gzip",
            downloadSize = 620_365,
        ),
        BookPack(
            id = "books-bs",
            languageCode = "bs",
            title = "Bosnian",
            summary = "Texts from B1 to C2: a children's guide to the Solar System, Wikipedia reads on Bosnia and Herzegovina, sevdalinke and folk ballads, the poems of Šantić and Ćatić, the stories of Ćorović and Kočić, and Osman-Aziz's Mostar novel Bez nade.",
            url = "$BASE_URL/books-bs.sqlite.gzip",
            downloadSize = 384_280,
        ),
        BookPack(
            id = "books-ca",
            languageCode = "ca",
            title = "Catalan",
            summary = "Authentic texts from A1 to C2: picture books, Viquipèdia reads on Catalonia, Andersen and Tolstoy in early Catalan translations, folk tales, and the stories and novels of Rusiñol, Ruyra, Oller, Bertrana, Vayreda and Casellas.",
            url = "$BASE_URL/books-ca.sqlite.gzip",
            downloadSize = 865_330,
        ),
        BookPack(
            id = "books-cs",
            languageCode = "cs",
            title = "Czech",
            summary = "Authentic texts from A1 to C2: children's picture books and Josef Čapek's dog and cat, Wikipedia reads on Czechia, Erben's fairy tales and Jirásek's legends, and the classics of Němcová, Neruda, Karel Čapek and Hašek's Švejk.",
            url = "$BASE_URL/books-cs.sqlite.gzip",
            downloadSize = 1_235_844,
        ),
        BookPack(
            id = "books-cy",
            languageCode = "cy",
            title = "Welsh",
            summary = "Authentic Welsh texts from A2 to C2: nursery rhymes, children's books by O. M. Edwards and Moelona, Wikipedia reads on Wales, and the stories and novels of Daniel Owen, T. Gwynn Jones and W. D. Owen.",
            url = "$BASE_URL/books-cy.sqlite.gzip",
            downloadSize = 769_604,
        ),
        BookPack(
            id = "books-da",
            languageCode = "da",
            title = "Danish",
            summary = "Danish classics from B1 to C2: Andersen's fairy tales, Grundtvig's folk tales, Wikipedia reads on Denmark, and stories and novels by Blicher, Bang, Jacobsen, Pontoppidan, Nexø and Johannes V. Jensen.",
            url = "$BASE_URL/books-da.sqlite.gzip",
            downloadSize = 1_436_061,
        ),
        BookPack(
            id = "books-de",
            languageCode = "de",
            title = "German",
            summary = "Authentic texts from A1 to C2: children's picture books, Wikipedia reads, the fairy tales of the Brothers Grimm and Hauff, Heidi and Maja the Bee, and the stories and novels of Storm, Kafka, Zweig, Thomas Mann and Fontane.",
            url = "$BASE_URL/books-de.sqlite.gzip",
            downloadSize = 1_112_204,
        ),
        BookPack(
            id = "books-el",
            languageCode = "el",
            title = "Greek",
            summary = "Authentic modern Greek from A1 to C2: children's picture books, Wikipedia reads on Greece, the classic children's books of Papantoniou and Penelope Delta, and the stories and novels of Papadiamantis, Vizyenos, Karkavitsas and Vikelas.",
            url = "$BASE_URL/books-el.sqlite.gzip",
            downloadSize = 1_091_393,
        ),
        BookPack(
            id = "books-en",
            languageCode = "en",
            title = "English",
            summary = "Authentic texts from A1 to C2: picture books, Beatrix Potter, English fairy tales, and the classics of Carroll, Kipling, Dickens, Stevenson, Twain, Conan Doyle and Austen.",
            url = "$BASE_URL/books-en.sqlite.gzip",
            downloadSize = 1_601_046,
        ),
        BookPack(
            id = "books-eo",
            languageCode = "eo",
            title = "Esperanto",
            summary = "Authentic texts from A2 to C2: Zamenhof's own exercises and his translations of Andersen, Dickens and Hamlet, Wikipedia reads on the Esperanto world, original Esperanto stories and novels, and classic fairy tales and novellas.",
            url = "$BASE_URL/books-eo.sqlite.gzip",
            downloadSize = 1_027_862,
        ),
        BookPack(
            id = "books-es",
            languageCode = "es",
            title = "Spanish",
            summary = "Authentic texts from A1 to C2: picture books, Wikipedia reads on Spain and Latin America, Quiroga's jungle tales and Bécquer's legends, and classics from Lazarillo and Don Quijote to Galdós and Unamuno.",
            url = "$BASE_URL/books-es.sqlite.gzip",
            downloadSize = 1_251_377,
        ),
        BookPack(
            id = "books-et",
            languageCode = "et",
            title = "Estonian",
            summary = "Authentic texts from B1 to C2: Wikipedia reads on Estonia, folk and fairy tales collected by Eisen and Kreutzwald, Luts's Kevade, the novels of Vilde and Tammsaare, and the national epic Kalevipoeg.",
            url = "$BASE_URL/books-et.sqlite.gzip",
            downloadSize = 1_785_290,
        ),
        BookPack(
            id = "books-eu",
            languageCode = "eu",
            title = "Basque",
            summary = "Authentic texts from B1 to C2: children's-encyclopedia reads on animals and Basque culture, Wikipedia articles, Bizenta Mogel's fables, comic plays from Tolosa and Donostia, and the classics Garoa, Peru Abarka and Gero.",
            url = "$BASE_URL/books-eu.sqlite.gzip",
            downloadSize = 355_810,
        ),
        BookPack(
            id = "books-fa",
            languageCode = "fa",
            title = "Persian",
            summary = "Authentic texts from A2 to C2: children's books on dinosaurs, science and the ancient world, Wikipedia reads on Iran, Sadegh Hedayat's first stories, Sindbad from the Thousand and One Nights, Talibov's travel novel and Attar's lives of the saints.",
            url = "$BASE_URL/books-fa.sqlite.gzip",
            downloadSize = 232_107,
        ),
        BookPack(
            id = "books-fi",
            languageCode = "fi",
            title = "Finnish",
            summary = "Authentic texts from B1 to C2: Wikipedia reads on Finland and its nature, Topelius's fairy tales and folk tales, and the classic stories and novels of Aho, Canth, Lassila, Jotuni, Linnankoski and Aleksis Kivi, with the opening songs of the Kalevala.",
            url = "$BASE_URL/books-fi.sqlite.gzip",
            downloadSize = 1_131_244,
        ),
        BookPack(
            id = "books-fr",
            languageCode = "fr",
            title = "French",
            summary = "Authentic texts from A1 to C2: children's picture books, Perrault's fairy tales, Wikipedia reads on France, and the stories and novels of Daudet, Maupassant, Verne, Leblanc, Voltaire, Flaubert, Hugo and Proust.",
            url = "$BASE_URL/books-fr.sqlite.gzip",
            downloadSize = 1_456_996,
        ),
        BookPack(
            id = "books-ga",
            languageCode = "ga",
            title = "Irish",
            summary = "Irish from B1 to C1: Wikipedia reads on Ireland's culture, legends and history, Joyce's Dubliners in modern Irish, and the Revival classics of Ua Laoghaire, Pearse, Ó Conaire and Hyde in their original pre-standard spelling.",
            url = "$BASE_URL/books-ga.sqlite.gzip",
            downloadSize = 669_397,
        ),
        BookPack(
            id = "books-gd",
            languageCode = "gd",
            title = "Scottish Gaelic",
            summary = "Classic Gaelic prose from B1 to C2: Wikipedia reads on Scotland and its history, the stories and novels of John MacCormick including Dùn-Àluinn, the first Gaelic novel, Angus Robertson's An t-Ogha Mòr, and the poetry of Alasdair mac Mhaighstir Alasdair.",
            url = "$BASE_URL/books-gd.sqlite.gzip",
            downloadSize = 455_142,
        ),
        BookPack(
            id = "books-gl",
            languageCode = "gl",
            title = "Galician",
            summary = "Authentic Galician texts from B1 to C1: Wikipedia reads on Galicia and its traditions, folk tales and classic stories, novels by López Ferreiro, Lamas Carvajal's Catecismo do labrego and Rosalía de Castro's Cantares gallegos.",
            url = "$BASE_URL/books-gl.sqlite.gzip",
            downloadSize = 297_588,
        ),
        BookPack(
            id = "books-gu",
            languageCode = "gu",
            title = "Gujarati",
            summary = "Authentic texts from B1 to C2: Meghani's folk tales, songs and Saurashtra legends, Gandhi's autobiography and stories, and the classic novels Karan Ghelo, Saraswatichandra and Bhadrambhadra.",
            url = "$BASE_URL/books-gu.sqlite.gzip",
            downloadSize = 1_986_459,
        ),
        BookPack(
            id = "books-he",
            languageCode = "he",
            title = "Hebrew",
            summary = "Classic Hebrew from B1 to C2: Wikipedia reads on Israel's holidays, food and landscapes, Grimm and Andersen in David Frischmann's translations, Ben-Yehuda's Jules Verne, the first Hebrew Alice and Robinson Crusoe, and stories by Bialik, Brenner, Mendele, Feierberg, Steinberg and Smilansky.",
            url = "$BASE_URL/books-he.sqlite.gzip",
            downloadSize = 777_746,
        ),
        BookPack(
            id = "books-hi",
            languageCode = "hi",
            title = "Hindi",
            summary = "Authentic texts from B1 to C2: a children's fairy tale, Wikipedia reads on India, the stories and the novel Nirmala of Premchand, Jaishankar Prasad's stories, Bharatendu's comic play and a thriller by Devaki Nandan Khatri.",
            url = "$BASE_URL/books-hi.sqlite.gzip",
            downloadSize = 675_811,
        ),
        BookPack(
            id = "books-hr",
            languageCode = "hr",
            title = "Croatian",
            summary = "Classic Croatian texts from B1 to C2: Brlić-Mažuranić's Hlapić and fairy tales, Wikipedia reads on Croatia, and the stories and novels of Nazor, Šenoa, Matoš, Kozarac, Novak and Kovačić.",
            url = "$BASE_URL/books-hr.sqlite.gzip",
            downloadSize = 1_247_918,
        ),
        BookPack(
            id = "books-hu",
            languageCode = "hu",
            title = "Hungarian",
            summary = "Authentic texts from B1 to C2: Benedek Elek's fairy tales, Hungarian folk tales, Wikipedia reads, and the classics of Molnár, Móricz, Mikszáth, Gárdonyi, Kosztolányi, Krúdy and Jókai, with Petőfi's János vitéz.",
            url = "$BASE_URL/books-hu.sqlite.gzip",
            downloadSize = 1_880_609,
        ),
        BookPack(
            id = "books-hy",
            languageCode = "hy",
            title = "Armenian",
            summary = "Authentic texts from A2 to C2: Aghayan's children's stories and fairy tales, Tumanyan's tales, stories and ballads, Wikipedia reads on Armenia, and classic prose by Nar-Dos, Bakunts, Shirvanzade, Raffi and Charents.",
            url = "$BASE_URL/books-hy.sqlite.gzip",
            downloadSize = 737_443,
        ),
        BookPack(
            id = "books-id",
            languageCode = "id",
            title = "Indonesian",
            summary = "Texts from A1 to C1: picture books and children's stories, Indonesian folk tales and encyclopedia reads, A. Damhoeri's legend and adventure novel, teenage short stories from West Sumatra, and Merari Siregar's classic novel Azab dan Sengsara.",
            url = "$BASE_URL/books-id.sqlite.gzip",
            downloadSize = 321_479,
        ),
        BookPack(
            id = "books-is",
            languageCode = "is",
            title = "Icelandic",
            summary = "Authentic texts from B1 to C2: Icelandic fairy tales, ghost and troll stories, Wikipedia reads on Iceland, the first Icelandic novels, Jón Trausti's Halla, and the medieval tales and Njáls saga.",
            url = "$BASE_URL/books-is.sqlite.gzip",
            downloadSize = 740_117,
        ),
        BookPack(
            id = "books-it",
            languageCode = "it",
            title = "Italian",
            summary = "Authentic texts from A1 to C2: picture-book stories, Pinocchio, Capuana's fairy tales and Gian Burrasca, Cuore and Salgari, and the stories and novels of Pirandello, Verga, Deledda, Svevo and Manzoni.",
            url = "$BASE_URL/books-it.sqlite.gzip",
            downloadSize = 860_404,
        ),
        BookPack(
            id = "books-ja",
            languageCode = "ja",
            title = "Japanese",
            summary = "Authentic texts from A1 to C2: picture books, Wikipedia reads on Japan, the children's stories of Akutagawa and Miyazawa Kenji, and the novels of Natsume Sōseki and Mori Ōgai.",
            url = "$BASE_URL/books-ja.sqlite.gzip",
            downloadSize = 565_001,
        ),
        BookPack(
            id = "books-ka",
            languageCode = "ka",
            title = "Georgian",
            summary = "Georgian classics from B1 to C2: children's stories by Gogebashvili and Gabashvili, Wikipedia reads on Georgia, Vazha-Pshavela's nature tales and poems, and the stories and novels of Ilia Chavchavadze, Kazbegi, Kldiashvili and Javakhishvili.",
            url = "$BASE_URL/books-ka.sqlite.gzip",
            downloadSize = 931_692,
        ),
        BookPack(
            id = "books-kn",
            languageCode = "kn",
            title = "Kannada",
            summary = "Authentic texts from B1 to C2: Wikipedia and encyclopedia reads on Karnataka, North Karnataka folk tales, Panje's Tulu legend of Koti and Chennaya, Niranjana's stories and novel, and the classic novels of Galaganatha and Devudu.",
            url = "$BASE_URL/books-kn.sqlite.gzip",
            downloadSize = 746_854,
        ),
        BookPack(
            id = "books-ko",
            languageCode = "ko",
            title = "Korean",
            summary = "Authentic texts from A1 to C2: picture books, Bang Jeong-hwan's tales and fairy tales for children, the 1920s short stories of Hyeon Jin-geon, Kim Dong-in, Na Do-hyang and Choe Seo-hae, and Yi Gwang-su's novel Heartless.",
            url = "$BASE_URL/books-ko.sqlite.gzip",
            downloadSize = 466_733,
        ),
        BookPack(
            id = "books-la",
            languageCode = "la",
            title = "Latin",
            summary = "Latin from A2 to C2: Lhomond's classic school readers, Robinson Crusoe and Treasure Island in Latin, fables and myths, and Caesar, Livy, Apuleius and Ovid.",
            url = "$BASE_URL/books-la.sqlite.gzip",
            downloadSize = 1_003_576,
        ),
        BookPack(
            id = "books-lo",
            languageCode = "lo",
            title = "Lao",
            summary = "Lao Wikipedia reads from B1 to C1: food, festivals, animals, towns, Buddhism, the Lao language and the history of Laos, with folk tales and a full prose retelling of the Vessantara Jataka.",
            url = "$BASE_URL/books-lo.sqlite.gzip",
            downloadSize = 109_841,
        ),
        BookPack(
            id = "books-lt",
            languageCode = "lt",
            title = "Lithuanian",
            summary = "Authentic texts from B1 to C2: Wikipedia reads on Lithuania and its folklore, and the stories, novels and poems of Biliūnas, Šatrijos Ragana, Žemaitė, Vaižgantas, Maironis and Donelaitis.",
            url = "$BASE_URL/books-lt.sqlite.gzip",
            downloadSize = 656_906,
        ),
        BookPack(
            id = "books-lv",
            languageCode = "lv",
            title = "Latvian",
            summary = "Authentic texts from B1 to C2: Rainis's poems for children, Wikipedia reads on Latvia, the country stories of Apsīšu Jēkabs and Poruks, Blaumanis's novellas and his comedy Skroderdienas Silmačos, and the first Latvian novel, Mērnieku laiki.",
            url = "$BASE_URL/books-lv.sqlite.gzip",
            downloadSize = 904_956,
        ),
        BookPack(
            id = "books-mk",
            languageCode = "mk",
            title = "Macedonian",
            summary = "Authentic Macedonian texts from B1 to C2: encyclopedia reads on North Macedonia, folk tales of every kind, Cepenkov's Siljan the Stork, Miladinov's poems and folk songs, and Misirkov's founding essay on the Macedonian language.",
            url = "$BASE_URL/books-mk.sqlite.gzip",
            downloadSize = 350_194,
        ),
        BookPack(
            id = "books-mr",
            languageCode = "mr",
            title = "Marathi",
            summary = "Marathi from A2 to C2: a 1907 school reader, Wikipedia reads on Maharashtra, Hari Narayan Apte's stories, modern fiction by Jai Nimbkar and Shaila Lohiya, Irawati Karve's essays including Yuganta, and Jyotirao Phule's Shetkaryacha Asud.",
            url = "$BASE_URL/books-mr.sqlite.gzip",
            downloadSize = 863_937,
        ),
        BookPack(
            id = "books-ms",
            languageCode = "ms",
            title = "Malay",
            summary = "Authentic Malay texts from B1 to C2: Wikipedia reads on Malaysia's food, nature, culture, places and history, retold folk tales and legends, and Munshi Abdullah's 1838 voyage to Kelantan.",
            url = "$BASE_URL/books-ms.sqlite.gzip",
            downloadSize = 109_771,
        ),
        BookPack(
            id = "books-mt",
            languageCode = "mt",
            title = "Maltese",
            summary = "Maltese Wikipedia reads from B1 to C1: the islands, towns, food and traditions of Malta, its nature and prehistory, its history from the Knights to 1919, famous stories retold, and the Maltese language and its writers.",
            url = "$BASE_URL/books-mt.sqlite.gzip",
            downloadSize = 198_446,
        ),
        BookPack(
            id = "books-ne",
            languageCode = "ne",
            title = "Nepali",
            summary = "Authentic Nepali from B1 to C2: Wikipedia reads on Nepal's places, nature, festivals and history, and the classic verse of Bhanubhakta and Motiram Bhatta.",
            url = "$BASE_URL/books-ne.sqlite.gzip",
            downloadSize = 215_041,
        ),
        BookPack(
            id = "books-nl",
            languageCode = "nl",
            title = "Dutch",
            summary = "Authentic texts from A1 to C2: picture books, Wikipedia reads on the Low Countries, Grimm and Andersen, Dik Trom, and classics by Hildebrand, Van Eeden, Couperus, Timmermans and Multatuli.",
            url = "$BASE_URL/books-nl.sqlite.gzip",
            downloadSize = 892_916,
        ),
        BookPack(
            id = "books-no",
            languageCode = "no",
            title = "Norwegian",
            summary = "Authentic texts from A1 to C2: children's picture books, Asbjørnsen and Moe's folk tales, Wikipedia reads on Norway, Amundsen's South Pole journey, and novels by Sigrid Undset and Knut Hamsun.",
            url = "$BASE_URL/books-no.sqlite.gzip",
            downloadSize = 416_453,
        ),
        BookPack(
            id = "books-pl",
            languageCode = "pl",
            title = "Polish",
            summary = "Authentic texts from A1 to C2: children's picture books, Wikipedia reads on Poland, the legends of Kraków and Warsaw, Korczak's King Matt and Konopnicka's dwarfs, the short stories and novels of Prus and Sienkiewicz, and Mickiewicz's Pan Tadeusz.",
            url = "$BASE_URL/books-pl.sqlite.gzip",
            downloadSize = 1_346_355,
        ),
        BookPack(
            id = "books-pt",
            languageCode = "pt",
            title = "Portuguese",
            summary = "Authentic texts from A2 to C2: children's books, Wikipedia reads, and the stories and novels of Machado de Assis and Lima Barreto.",
            url = "$BASE_URL/books-pt.sqlite.gzip",
            downloadSize = 1_166_895,
        ),
        BookPack(
            id = "books-ro",
            languageCode = "ro",
            title = "Romanian",
            summary = "Authentic texts from A1 to C2: children's picture books, Wikipedia reads on Romania, the fairy tales of Ispirescu and Creangă, Caragiale's comic sketches, Eminescu's poems, and classics by Slavici, Vlahuță and Rebreanu.",
            url = "$BASE_URL/books-ro.sqlite.gzip",
            downloadSize = 607_520,
        ),
        BookPack(
            id = "books-ru",
            languageCode = "ru",
            title = "Russian",
            summary = "Authentic texts from A1 to C2: picture books, Tolstoy's readers for children, Russian folk and literary fairy tales, and the stories and novels of Pushkin, Gogol, Lermontov, Turgenev, Chekhov and Dostoevsky.",
            url = "$BASE_URL/books-ru.sqlite.gzip",
            downloadSize = 946_034,
        ),
        BookPack(
            id = "books-sk",
            languageCode = "sk",
            title = "Slovak",
            summary = "Authentic texts from A2 to C2: a children's story, Wikipedia reads on Slovakia's towns, nature and traditions, and the novellas, satire and verse of Hurban, Záborský, Botto and Hviezdoslav.",
            url = "$BASE_URL/books-sk.sqlite.gzip",
            downloadSize = 308_666,
        ),
        BookPack(
            id = "books-sl",
            languageCode = "sl",
            title = "Slovenian",
            summary = "Authentic texts from B1 to C2: Slovenian folk tales and Kekec's mountain adventures, Wikipedia reads on Slovenia, and the classic stories and novels of Levstik, Jurčič, Tavčar and Cankar.",
            url = "$BASE_URL/books-sl.sqlite.gzip",
            downloadSize = 985_749,
        ),
        BookPack(
            id = "books-sq",
            languageCode = "sq",
            title = "Albanian",
            summary = "Authentic texts from B1 to C2: encyclopedia reads on Albania and Kosovo, Mihal Grameno's novella Oxhaku, Çajupi's fables and comedy, and the history and poetry of Naim Frashëri.",
            url = "$BASE_URL/books-sq.sqlite.gzip",
            downloadSize = 105_218,
        ),
        BookPack(
            id = "books-sr",
            languageCode = "sr",
            title = "Serbian",
            summary = "Authentic texts in Cyrillic from A2 to C2: Zmaj's children's poems, Vuk Karadžić's folk tales, Wikipedia reads on Serbia, and the stories, satires, comedies and novels of Lazarević, Glišić, Domanović, Nušić, Kočić, Sremac and Stanković.",
            url = "$BASE_URL/books-sr.sqlite.gzip",
            downloadSize = 1_365_952,
        ),
        BookPack(
            id = "books-sv",
            languageCode = "sv",
            title = "Swedish",
            summary = "Authentic texts from A1 to C2: picture books, Elsa Beskow, fairy tales and folk tales, Wikipedia reads, and the stories and novels of Selma Lagerlöf, Hjalmar Söderberg and August Strindberg.",
            url = "$BASE_URL/books-sv.sqlite.gzip",
            downloadSize = 836_984,
        ),
        BookPack(
            id = "books-ta",
            languageCode = "ta",
            title = "Tamil",
            summary = "Authentic texts from B1 to C2: Aesop's fables and Wikipedia reads, then the stories, songs and novels of Subramania Bharathi, Vaduvur Duraisami Iyengar's mystery Menaka and the first Tamil novel, Prathapa Mudaliar Charithram.",
            url = "$BASE_URL/books-ta.sqlite.gzip",
            downloadSize = 780_778,
        ),
        BookPack(
            id = "books-te",
            languageCode = "te",
            title = "Telugu",
            summary = "Authentic texts from A2 to C2: children's stories, Wikipedia reads and Telangana scroll-tale talks, and the classics of Gurajada Apparao, Chilakamarti and Kandukuri Veeresalingam.",
            url = "$BASE_URL/books-te.sqlite.gzip",
            downloadSize = 585_161,
        ),
        BookPack(
            id = "books-th",
            languageCode = "th",
            title = "Thai",
            summary = "Authentic Thai from B1 to C2: fairy tales and Japanese ghost stories in Thai, Wikipedia reads on Thai food, places and literature, N.M.S.'s Nithan Wetan, Prince Damrong's essays, Sunthorn Phu's travel poems, and the classics Rachathirat and Sam Kok.",
            url = "$BASE_URL/books-th.sqlite.gzip",
            downloadSize = 384_468,
        ),
        BookPack(
            id = "books-tl",
            languageCode = "tl",
            title = "Tagalog",
            summary = "Authentic texts from A1 to C2: children's books, Wikipedia reads, and Tagalog classics from the legends of José N. Sevilla to Rizal's two great novels and Balagtas's Florante at Laura.",
            url = "$BASE_URL/books-tl.sqlite.gzip",
            downloadSize = 881_666,
        ),
        BookPack(
            id = "books-tr",
            languageCode = "tr",
            title = "Turkish",
            summary = "Authentic texts from A1 to C2: picture books, Wikipedia reads on Turkey's places, food and history, the short stories of Ömer Seyfettin and the poems of Mehmet Âkif Ersoy.",
            url = "$BASE_URL/books-tr.sqlite.gzip",
            downloadSize = 335_483,
        ),
        BookPack(
            id = "books-uk",
            languageCode = "uk",
            title = "Ukrainian",
            summary = "Authentic texts from A2 to C2: folk tales and fables, Wikipedia reads on Ukraine, and the stories, novellas and novels of Franko, Kotsiubynsky, Nechui-Levytskyi, Lesya Ukrainka and Stefanyk.",
            url = "$BASE_URL/books-uk.sqlite.gzip",
            downloadSize = 951_596,
        ),
        BookPack(
            id = "books-vi",
            languageCode = "vi",
            title = "Vietnamese",
            summary = "Authentic texts from A1 to C2: children's picture books, Wikipedia reads on Vietnam, folk jokes, the early short stories of Phạm Duy Tốn and Tản Đà, Phan Kế Bính's classic study of customs, and Nguyễn Du's Truyện Kiều.",
            url = "$BASE_URL/books-vi.sqlite.gzip",
            downloadSize = 273_540,
        ),
        BookPack(
            id = "books-zh",
            languageCode = "zh",
            title = "Chinese",
            summary = "Simplified-character texts from A1 to C2: children's picture books, Wikipedia reads on Chinese festivals and legends, essays by Zhu Ziqing and Xu Zhimo, the stories of Lu Xun and Yu Dafu, and the opening chapters of Journey to the West.",
            url = "$BASE_URL/books-zh.sqlite.gzip",
            downloadSize = 601_998,
        ),
    )

    fun forLanguage(code: String): List<BookPack> = all.filter { it.languageCode == code }

    /** The source a book of [pack] with [bookId] is marked with. */
    fun sourceOf(pack: BookPack, bookId: String): String = "$SOURCE_PREFIX${pack.id}/$bookId"
}

data class BookPackStatus(val pack: BookPack, val state: PackState)

/** Keeps downloaded book packs on the device and reads their books. */
interface BookPackStore {
    /** Size of the installed pack in bytes, or null when it is not installed. */
    suspend fun installedSize(pack: BookPack): Long?
    /** Downloads and stores the pack, reporting progress 0..1 (or null when unknown). Throws when the download fails. */
    suspend fun install(pack: BookPack, onProgress: (Float?) -> Unit)
    suspend fun remove(pack: BookPack)
    /** The installed pack's books in order; empty when it is not installed or not readable. */
    suspend fun books(pack: BookPack): List<PackedBook>
}
