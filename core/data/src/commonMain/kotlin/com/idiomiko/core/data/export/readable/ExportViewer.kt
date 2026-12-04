package com.idiomiko.core.data.export.readable

import com.idiomiko.core.domain.flashcards.Rating
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.addJsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

/**
 * "Open me.html": one page, with no scripts or styles from elsewhere, that shows the export in any browser,
 * offline. A browser does not let a page opened from disk read the files next to it, so the page carries the
 * same data the files hold; it links to those files so people learn where everything is.
 */
internal class ExportViewer(private val files: ExportFiles) {

    fun html(): String = PAGE.replace("/*DATA*/", script(data().toString()))

    private fun data() = buildJsonObject {
        put("exported", files.exportedAt)
        put("viewer", ExportFiles.VIEWER)
        putJsonArray("languages") {
            for (place in files.placed) addJsonObject {
                val l = place.language
                put("name", l.name)
                put("folder", place.folder)
                put("rtl", l.rightToLeft)
                put("words", rows(l.words) { w ->
                    listOf(w.text, ExportFiles.statusName(w.status), w.status, w.translation, w.romanization, w.parents.joinToString("; "), w.sentence, files.time(w.addedAt))
                })
                putJsonArray("books") {
                    l.books.forEachIndexed { i, b ->
                        addJsonObject {
                            put("title", b.title)
                            put("file", "Books/${place.books[i]}.md")
                            put("source", b.source)
                            put("tags", JsonArray(b.tags.map(::JsonPrimitive)))
                            put("pages", rows(b.pages) { p -> listOf(p.text, p.readAt?.let(files::time)) })
                        }
                    }
                }
                putJsonArray("videos") {
                    l.videos.forEachIndexed { i, v ->
                        addJsonObject {
                            put("title", v.title)
                            put("file", "Videos/${place.videos[i]}.md")
                            put("url", v.url)
                            put("channel", v.channel)
                            put("length", ExportFiles.clock(v.durationMs, millis = false))
                            put("cues", rows(v.cues) { c -> listOf(ExportFiles.clock(c.beginMs, millis = false), c.text, c.translation) })
                        }
                    }
                }
                putJsonArray("courses") {
                    l.courses.forEachIndexed { i, c ->
                        addJsonObject {
                            put("title", c.title)
                            put("file", "Courses/${place.courses[i]}.md")
                            put("level", c.level)
                            put("topic", c.topic)
                            put("description", c.description)
                            put("lessons", rows(c.lessons) { s ->
                                listOf(
                                    s.position, s.title, s.startedAt?.let(files::time), s.finishedAt?.let(files::time), s.stepsDone, s.steps,
                                    s.text, s.newWords.joinToString(", "), s.summary,
                                )
                            })
                            put("questions", buildJsonArray {
                                for (s in c.lessons) add(JsonArray(s.questions.map { (q, a) -> JsonArray(listOf(JsonPrimitive(q), JsonPrimitive(a))) }))
                            })
                        }
                    }
                }
                put("flashcards", rows(l.flashcards) { f ->
                    listOf(f.word, ExportFiles.cardState(f.state), files.time(f.due), f.intervalDays, f.reviews, f.lapses, f.suspended)
                })
                put("reviews", rows(l.reviews.takeLast(MAX_REVIEWS)) { r -> listOf(files.time(r.at), r.word, Rating.of(r.rating).label) })
                put("reviewCount", l.reviews.size)
                put("activity", rows(files.activity(l)) { d ->
                    listOf(d.date.toString(), d.wordsRead, ExportFiles.minutes(d.listenedMs).toDouble(), d.wordsAdded, d.reviews)
                })
                putJsonArray("playlists") {
                    for (p in l.playlists) addJsonObject {
                        put("name", p.name)
                        put("items", rows(p.items) { item -> listOf(item.title, if (item.isVideo) "video" else "text", item.finishedAt?.let(files::time)) })
                    }
                }
                put("tables", JsonArray(ExportFiles.TABLES.map(::JsonPrimitive)))
                put("deck", files.hasDeck(l))
            }
        }
    }

    private fun <T> rows(items: List<T>, row: (T) -> List<Any?>) = buildJsonArray {
        for (item in items) add(JsonArray(row(item).map(::value)))
    }

    private fun value(v: Any?): JsonPrimitive = when (v) {
        null -> JsonPrimitive(null as String?)
        is Number -> JsonPrimitive(v)
        is Boolean -> JsonPrimitive(v)
        else -> JsonPrimitive(v.toString())
    }

    companion object {
        /** The newest reviews the page lists; flashcard-reviews.csv has them all. */
        const val MAX_REVIEWS = 2000

        /** JSON placed in a script element: "<" escaped, so no text can close the element or open a comment. */
        fun script(json: String): String = json.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

        val PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>Your Idiomiko data</title>
<style>
:root { --bg: #f6f7f9; --card: #ffffff; --fg: #1d2330; --muted: #5d6677; --line: #e3e6ec; --accent: #1a66d9; --accent-soft: #e6eefc; --good: #1f8a4c; --warn: #b26b00; color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans", sans-serif; }
header { background: var(--card); border-bottom: 1px solid var(--line); padding: 20px max(16px, 4vw) 0; }
h1 { margin: 0; font-size: 24px; } h2 { font-size: 19px; margin: 0 0 12px; } h3 { font-size: 16px; margin: 20px 0 6px; }
.sub { color: var(--muted); margin: 4px 0 14px; }
.langs, .tabs { display: flex; flex-wrap: wrap; gap: 8px; }
.langs { margin-bottom: 12px; }
button { font: inherit; color: inherit; cursor: pointer; }
.pill { border: 1px solid var(--line); background: var(--card); border-radius: 999px; padding: 5px 14px; }
.pill.on { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); font-weight: 600; }
.tab { border: 0; background: none; padding: 10px 4px; margin-right: 14px; border-bottom: 2px solid transparent; color: var(--muted); }
.tab.on { color: var(--fg); border-color: var(--accent); font-weight: 600; }
main { padding: 20px max(16px, 4vw) 48px; max-width: 1200px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; margin-bottom: 16px; min-width: 0; }
.stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; margin-bottom: 16px; }
.stats .card { margin-bottom: 0; }
.stat b { display: block; font-size: 24px; } .stat span { color: var(--muted); font-size: 13px; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-weight: 600; white-space: nowrap; user-select: none; }
th.sort { cursor: pointer; } th.sort:hover { color: var(--fg); }
.tools { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
input, select { font: inherit; color: inherit; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px; }
input { flex: 1 1 220px; min-width: 0; }
.badge { display: inline-block; border-radius: 6px; padding: 0 7px; font-size: 13px; background: var(--accent-soft); color: var(--accent); white-space: nowrap; }
.badge.known { background: transparent; color: var(--good); border: 1px solid var(--good); }
.badge.ignored { background: transparent; color: var(--muted); border: 1px solid var(--line); }
.list { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.item { text-align: left; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
.item:hover { border-color: var(--accent); }
.item b { display: block; margin-bottom: 4px; } .item span { color: var(--muted); font-size: 13px; }
.bar { height: 6px; background: var(--line); border-radius: 3px; overflow: hidden; margin-top: 8px; }
.bar i { display: block; height: 100%; background: var(--accent); }
.reader { max-width: 70ch; font-size: 17px; line-height: 1.7; }
.reader p { margin: 0 0 1em; white-space: pre-wrap; }
.cue { margin: 0 0 10px; } .cue time { color: var(--muted); font-variant-numeric: tabular-nums; margin-right: 10px; }
.cue em { display: block; color: var(--muted); }
.back { border: 0; background: none; color: var(--accent); padding: 0; margin-bottom: 12px; }
.muted { color: var(--muted); }
a { color: var(--accent); }
code { background: var(--accent-soft); border-radius: 4px; padding: 1px 5px; font-size: 13px; }
.more { margin-top: 12px; }
svg { display: block; width: 100%; height: 140px; }
svg rect { fill: var(--accent); }
@media (max-width: 600px) { .stat b { font-size: 20px; } th, td { padding: 6px; } }
</style>
</head>
<body>
<header>
<h1>Your Idiomiko data</h1>
<p class="sub" id="sub"></p>
<div class="langs" id="langs"></div>
<nav class="tabs" id="tabs"></nav>
</header>
<main id="main"></main>
<script id="data" type="application/json">/*DATA*/</script>
<script>
(function () {
  var D = JSON.parse(document.getElementById('data').textContent);
  var TABS = [['overview', 'Overview'], ['words', 'Words'], ['books', 'Books'], ['videos', 'Videos'], ['courses', 'Courses'],
    ['flashcards', 'Flashcards'], ['activity', 'Activity'], ['files', 'Files']];
  var S = { lang: 0, tab: 'overview', open: null, lesson: null, query: '', status: '', sort: 0, desc: false, shown: 300 };

  function el(tag, attrs, kids) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === 'text') e.textContent = attrs[k];
      else if (k === 'on') e.addEventListener('click', attrs[k]);
      else if (k === 'cls') e.className = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    if (kids) kids.forEach(function (c) { if (c) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function L() { return D.languages[S.lang]; }
  function link(path, label) { return el('a', { href: encodeURI(path).replace(/#/g, '%23').replace(/\?/g, '%3F'), text: label || path }); }
  function fileLink(path) { return link(L().folder + '/' + path, path); }
  function where(path) { return el('p', { cls: 'muted', dir: 'ltr' }, ['In your files: ', el('code', { text: L().folder + '/' + path, dir: 'auto' })]); }
  function sum(rows, i) { var t = 0; rows.forEach(function (r) { t += r[i] || 0; }); return t; }
  function fmt(n) { return Math.round(n).toLocaleString(); }

  function header() {
    document.getElementById('sub').textContent = 'Exported ' + D.exported + '. Everything here is also in the files next to this page.';
    var langs = document.getElementById('langs'); langs.textContent = '';
    D.languages.forEach(function (l, i) {
      langs.appendChild(el('button', { cls: 'pill' + (i === S.lang ? ' on' : ''), text: l.name, on: function () { S.lang = i; S.open = null; S.lesson = null; S.shown = 300; render(); } }));
    });
    var tabs = document.getElementById('tabs'); tabs.textContent = '';
    TABS.forEach(function (t) {
      tabs.appendChild(el('button', { cls: 'tab' + (t[0] === S.tab ? ' on' : ''), text: t[1], on: function () { S.tab = t[0]; S.open = null; S.lesson = null; S.shown = 300; render(); } }));
    });
  }

  function stat(value, label) { return el('div', { cls: 'card stat' }, [el('b', { text: value }), el('span', { text: label })]); }

  function readingDays(l) { return l.activity.filter(function (d) { return d[1] > 0; }); }

  function chart(rows) {
    var last = rows.slice(-90), max = 1;
    last.forEach(function (r) { if (r[1] > max) max = r[1]; });
    var ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 900 140'); svg.setAttribute('preserveAspectRatio', 'xMinYMax meet');
    // A bar is at most 24 units wide, so a few days make a few bars, not a wall of colour.
    var w = Math.min(24, 900 / Math.max(last.length, 1));
    last.forEach(function (r, i) {
      var h = Math.max(1, 130 * r[1] / max), rect = document.createElementNS(ns, 'rect');
      rect.setAttribute('x', i * w + 1); rect.setAttribute('y', 140 - h); rect.setAttribute('width', Math.max(w - 3, 1)); rect.setAttribute('height', h); rect.setAttribute('rx', 2);
      var tip = document.createElementNS(ns, 'title'); tip.textContent = r[0] + ': ' + fmt(r[1]) + ' words read'; rect.appendChild(tip);
      svg.appendChild(rect);
    });
    return svg;
  }

  function overview(m) {
    var l = L(), known = 0, learning = 0;
    l.words.forEach(function (w) { if (w[2] === 99 || w[2] === 5) known++; else if (w[2] >= 1 && w[2] <= 4) learning++; });
    var finished = 0; l.courses.forEach(function (c) { c.lessons.forEach(function (x) { if (x[3]) finished++; }); });
    var active = l.activity.filter(function (d) { return d[1] || d[2] || d[4]; }).length;
    m.appendChild(el('div', { cls: 'stats' }, [
      stat(fmt(known), 'known words'), stat(fmt(learning), 'words being learned'), stat(fmt(l.books.length), 'books'),
      stat(fmt(l.videos.length), 'videos'), stat(fmt(l.courses.length), 'courses'), stat(fmt(finished), 'lessons finished'), stat(fmt(active), 'days active'),
      stat(fmt(sum(l.activity, 1)), 'words read'), stat(String(Math.round(sum(l.activity, 2) / 6) / 10), 'hours listened')
    ]));
    var reading = readingDays(l);
    if (reading.length) m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'Words read per day' }),
      el('p', { cls: 'muted', text: reading.length === 1 ? 'The one day you read.' : 'The last ' + Math.min(90, reading.length) + ' days you read.' }), chart(reading)]));
    m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'What you can take with you' }),
      el('p', { text: 'Your words, flashcards, reviews, daily activity, course progress and playlists are spreadsheets (CSV) in the ' + l.folder + ' folder. Your courses, books and video transcripts are Markdown notes you can open in any text editor or in Obsidian. The Files tab lists them all.' })]));
  }

  function sortable(heads, rows, onSort) {
    var tr = el('tr');
    heads.forEach(function (h, i) {
      tr.appendChild(el('th', { cls: 'sort', text: h + (S.sort === i ? (S.desc ? ' ↓' : ' ↑') : ''), on: function () { if (S.sort === i) S.desc = !S.desc; else { S.sort = i; S.desc = false; } onSort(); } }));
    });
    return el('thead', null, [tr]);
  }

  function badge(name, number) {
    return el('span', { cls: 'badge' + (number === 99 || number === 5 ? ' known' : number === 98 ? ' ignored' : ''), text: name });
  }

  function words(m) {
    var l = L(), box = el('div', { cls: 'card' });
    var input = el('input', { type: 'search', placeholder: 'Search words, translations and sentences', value: S.query });
    var select = el('select');
    [['', 'Every status'], ['learning', 'Learning'], ['99', 'Known'], ['98', 'Ignored'], ['0', 'New']].forEach(function (o) {
      var opt = el('option', { value: o[0], text: o[1] }); if (o[0] === S.status) opt.selected = true; select.appendChild(opt);
    });
    var holder = el('div');
    function draw() {
      var q = S.query.toLowerCase();
      var rows = l.words.filter(function (w) {
        if (S.status === 'learning' && !(w[2] >= 1 && w[2] <= 4)) return false;
        if (S.status && S.status !== 'learning' && String(w[2] === 5 ? 99 : w[2]) !== S.status) return false;
        return !q || [w[0], w[3], w[4], w[5], w[6]].some(function (v) { return v && v.toLowerCase().indexOf(q) >= 0; });
      });
      var key = [0, 2, 3, 4, 5, 6, 7][S.sort] || 0;
      rows.sort(function (a, b) {
        var x = a[key], y = b[key];
        var c = (typeof x === 'number' && typeof y === 'number') ? x - y : String(x || '').localeCompare(String(y || ''));
        return S.desc ? -c : c;
      });
      holder.textContent = '';
      holder.appendChild(el('p', { cls: 'muted', text: fmt(rows.length) + ' of ' + fmt(l.words.length) + ' words' }));
      var body = el('tbody');
      rows.slice(0, S.shown).forEach(function (w) {
        body.appendChild(el('tr', null, [el('td', { text: w[0], dir: 'auto' }), el('td', null, [badge(w[1], w[2])]), el('td', { text: w[3] || '' }),
          el('td', { text: w[4] || '' }), el('td', { text: w[5] || '', dir: 'auto' }), el('td', { text: w[6] || '', dir: 'auto' }), el('td', { text: w[7], cls: 'muted' })]));
      });
      holder.appendChild(el('div', { cls: 'scroll' }, [el('table', null, [sortable(['Word', 'Status', 'Translation', 'Reading', 'Parents', 'Sentence', 'Added'], rows, draw), body])]));
      if (rows.length > S.shown) holder.appendChild(el('button', { cls: 'pill more', text: 'Show more', on: function () { S.shown += 500; draw(); } }));
    }
    input.addEventListener('input', function () { S.query = input.value; S.shown = 300; draw(); });
    select.addEventListener('change', function () { S.status = select.value; S.shown = 300; draw(); });
    box.appendChild(el('div', { cls: 'tools' }, [input, select]));
    box.appendChild(holder);
    box.appendChild(where('words.csv'));
    m.appendChild(box);
    draw();
  }

  function paragraphs(text, into) {
    text.split(/\n\s*\n/).forEach(function (p) { if (p.trim()) into.appendChild(el('p', { text: p.trim(), dir: 'auto' })); });
  }

  function books(m) {
    var l = L();
    if (S.open !== null) {
      var b = l.books[S.open], r = el('div', { cls: 'card reader', dir: l.rtl ? 'rtl' : 'auto' });
      m.appendChild(el('button', { cls: 'back', text: '← All books', on: function () { S.open = null; render(); } }));
      r.appendChild(el('h2', { text: b.title }));
      if (b.source) r.appendChild(el('p', { cls: 'muted', text: 'Source: ' + b.source }));
      b.pages.forEach(function (p, i) {
        if (b.pages.length > 1) r.appendChild(el('h3', { text: 'Page ' + (i + 1) + (p[1] ? ' · read ' + p[1] : '') }));
        paragraphs(p[0], r);
      });
      r.appendChild(where(b.file));
      m.appendChild(r);
      return;
    }
    if (!l.books.length) { m.appendChild(el('p', { cls: 'muted', text: 'No books in your ' + l.name + ' library. Course lessons are under Courses.' })); return; }
    var list = el('div', { cls: 'list' });
    l.books.forEach(function (b, i) {
      var read = b.pages.filter(function (p) { return p[1]; }).length;
      list.appendChild(el('button', { cls: 'item', on: function () { S.open = i; render(); window.scrollTo(0, 0); } }, [
        el('b', { text: b.title, dir: 'auto' }), el('span', { text: read + ' of ' + b.pages.length + ' pages read' + (b.tags.length ? ' · ' + b.tags.join(', ') : '') }),
        el('div', { cls: 'bar' }, [el('i', { style: 'width:' + Math.round(100 * read / Math.max(b.pages.length, 1)) + '%' })])]));
    });
    m.appendChild(list);
  }

  function safeUrl(u) { return /^https?:\/\//i.test(u || '') ? u : null; }

  function videos(m) {
    var l = L();
    if (S.open !== null) {
      var v = l.videos[S.open], r = el('div', { cls: 'card reader' });
      m.appendChild(el('button', { cls: 'back', text: '← All videos', on: function () { S.open = null; render(); } }));
      r.appendChild(el('h2', { text: v.title }));
      var u = safeUrl(v.url);
      r.appendChild(el('p', { cls: 'muted' }, [(v.channel ? v.channel + ' · ' : '') + v.length + ' · ', u ? el('a', { href: u, target: '_blank', rel: 'noopener noreferrer', text: 'Watch' }) : el('span', { text: v.url })]));
      v.cues.forEach(function (c) { r.appendChild(el('p', { cls: 'cue', dir: 'auto' }, [el('time', { text: c[0] }), c[1], c[2] ? el('em', { text: c[2] }) : null])); });
      r.appendChild(where(v.file));
      m.appendChild(r);
      return;
    }
    if (!l.videos.length) { m.appendChild(el('p', { cls: 'muted', text: 'No videos in ' + l.name + '.' })); return; }
    var list = el('div', { cls: 'list' });
    l.videos.forEach(function (v, i) {
      list.appendChild(el('button', { cls: 'item', on: function () { S.open = i; render(); window.scrollTo(0, 0); } }, [
        el('b', { text: v.title, dir: 'auto' }), el('span', { text: (v.channel ? v.channel + ' · ' : '') + v.length + ' · ' + v.cues.length + ' subtitle lines' })]));
    });
    m.appendChild(list);
  }

  function courses(m) {
    var l = L();
    if (!l.courses.length) { m.appendChild(el('p', { cls: 'muted', text: 'No courses in ' + l.name + ' on this device.' })); return; }
    if (S.open !== null && S.lesson !== null) {
      var c = l.courses[S.open], s = c.lessons[S.lesson], qs = c.questions[S.lesson], r = el('div', { cls: 'card reader', dir: l.rtl ? 'rtl' : 'auto' });
      m.appendChild(el('button', { cls: 'back', text: '← ' + c.title, on: function () { S.lesson = null; render(); } }));
      r.appendChild(el('h2', { text: s[0] + '. ' + s[1] }));
      r.appendChild(el('p', { cls: 'muted', dir: 'ltr', text: progress(s) }));
      if (s[8]) r.appendChild(el('p', { cls: 'muted', text: s[8] }));
      paragraphs(s[6], r);
      if (s[7]) r.appendChild(el('p', { cls: 'muted' }, [el('b', { text: 'New words: ' }), s[7]]));
      if (qs.length) {
        r.appendChild(el('h3', { text: 'Questions' }));
        var ol = el('ol');
        qs.forEach(function (q) { ol.appendChild(el('li', { dir: 'auto' }, [q[0], el('em', { cls: 'muted', text: q[1], style: 'display:block' })])); });
        r.appendChild(ol);
      }
      r.appendChild(where(c.file));
      m.appendChild(r);
      return;
    }
    if (S.open !== null) {
      var co = l.courses[S.open], body = el('tbody'), finished = co.lessons.filter(function (x) { return x[3]; }).length;
      m.appendChild(el('button', { cls: 'back', text: '← All courses', on: function () { S.open = null; render(); } }));
      co.lessons.forEach(function (x, i) {
        body.appendChild(el('tr', null, [el('td', { text: String(x[0]) }),
          el('td', null, [el('a', { href: '#', text: x[1], dir: 'auto', on: function (e) { e.preventDefault(); S.lesson = i; render(); window.scrollTo(0, 0); } })]),
          el('td', { text: progress(x), cls: x[3] ? '' : 'muted' })]));
      });
      var card = el('div', { cls: 'card' }, [el('h2', { text: co.title, dir: 'auto' }),
        el('p', { cls: 'muted', text: co.level + (co.topic ? ' · ' + co.topic : '') + ' · ' + finished + ' of ' + co.lessons.length + ' lessons finished' })]);
      if (co.description) card.appendChild(el('p', { text: co.description, dir: 'auto' }));
      card.appendChild(el('div', { cls: 'bar' }, [el('i', { style: 'width:' + Math.round(100 * finished / Math.max(co.lessons.length, 1)) + '%' })]));
      card.appendChild(el('div', { cls: 'scroll' }, [el('table', null, [el('thead', null, [el('tr', null, [el('th', { text: '#' }), el('th', { text: 'Lesson' }), el('th', { text: 'Progress' })])]), body])]));
      card.appendChild(where(co.file));
      m.appendChild(card);
      return;
    }
    var started = l.courses.filter(function (c) { return c.lessons.some(function (x) { return x[2]; }); }).length;
    m.appendChild(el('p', { cls: 'muted', text: l.courses.length + ' courses, ' + started + ' started. The progress of every lesson is in course-progress.csv.' }));
    var list = el('div', { cls: 'list' });
    l.courses.forEach(function (c, i) {
      var done = c.lessons.filter(function (x) { return x[3]; }).length;
      list.appendChild(el('button', { cls: 'item', on: function () { S.open = i; S.lesson = null; render(); window.scrollTo(0, 0); } }, [
        el('b', { text: c.title, dir: 'auto' }), el('span', { text: c.level + ' · ' + done + ' of ' + c.lessons.length + ' lessons finished' }),
        el('div', { cls: 'bar' }, [el('i', { style: 'width:' + Math.round(100 * done / Math.max(c.lessons.length, 1)) + '%' })])]));
    });
    m.appendChild(list);
  }

  function progress(x) { return x[3] ? 'Finished ' + x[3] : x[2] ? x[4] + ' of ' + x[5] + ' steps' : 'Not started'; }

  function flashcards(m) {
    var l = L(), states = {}, body = el('tbody');
    l.flashcards.forEach(function (f) { states[f[1]] = (states[f[1]] || 0) + 1; });
    m.appendChild(el('div', { cls: 'stats' }, [stat(fmt(l.flashcards.length), 'flashcards'), stat(fmt(states.Review || 0), 'in review'),
      stat(fmt((states.Learning || 0) + (states.Relearning || 0)), 'being learned'), stat(fmt(l.reviewCount), 'reviews in all')]));
    l.flashcards.slice(0, S.shown).forEach(function (f) {
      body.appendChild(el('tr', null, [el('td', { text: f[0], dir: 'auto' }), el('td', { text: f[1] + (f[6] ? ' (suspended)' : '') }), el('td', { text: f[2] }),
        el('td', { text: f[3] + ' d' }), el('td', { text: String(f[4]) }), el('td', { text: String(f[5]) })]));
    });
    var card = el('div', { cls: 'card' }, [el('h2', { text: 'Cards, the next due first' }), el('div', { cls: 'scroll' }, [el('table', null, [el('thead', null, [el('tr', null,
      ['Word', 'State', 'Due', 'Interval', 'Reviews', 'Lapses'].map(function (h) { return el('th', { text: h }); }))]), body])])]);
    if (l.flashcards.length > S.shown) card.appendChild(el('button', { cls: 'pill more', text: 'Show more', on: function () { S.shown += 500; render(); } }));
    card.appendChild(where('flashcards.csv'));
    if (l.deck) card.appendChild(el('p', { cls: 'muted', dir: 'ltr' }, ['As an Anki deck, with audio and each card\'s progress: ', el('code', { text: l.folder + '/flashcards.apkg' })]));
    m.appendChild(card);
    if (l.reviews.length) {
      var rb = el('tbody');
      l.reviews.slice().reverse().slice(0, 200).forEach(function (r) { rb.appendChild(el('tr', null, [el('td', { text: r[0], cls: 'muted' }), el('td', { text: r[1], dir: 'auto' }), el('td', { text: r[2] })])); });
      m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'Latest reviews' }), el('div', { cls: 'scroll' }, [el('table', null, [rb])]), where('flashcard-reviews.csv')]));
    }
  }

  function activity(m) {
    var l = L(), body = el('tbody');
    if (!l.activity.length) { m.appendChild(el('p', { cls: 'muted', text: 'No activity recorded in ' + l.name + ' yet.' })); return; }
    l.activity.slice().reverse().forEach(function (d) {
      body.appendChild(el('tr', null, [el('td', { text: d[0] }), el('td', { text: fmt(d[1]) }), el('td', { text: String(d[2]) }), el('td', { text: fmt(d[3]) }), el('td', { text: fmt(d[4]) })]));
    });
    if (readingDays(l).length) m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'Words read per day' }), chart(readingDays(l))]));
    m.appendChild(el('div', { cls: 'card' }, [el('div', { cls: 'scroll' }, [el('table', null, [el('thead', null, [el('tr', null,
      ['Date', 'Words read', 'Minutes listened', 'Words added', 'Flashcard reviews'].map(function (h) { return el('th', { text: h }); }))]), body])]), where('daily-activity.csv')]));
    if (l.playlists.length) {
      var pc = el('div', { cls: 'card' }, [el('h2', { text: 'Playlists' })]);
      l.playlists.forEach(function (p) {
        pc.appendChild(el('h3', { text: p.name }));
        var ul = el('ol');
        p.items.forEach(function (it) { ul.appendChild(el('li', { text: it[0] + (it[2] ? ' · finished ' + it[2] : ''), dir: 'auto' })); });
        pc.appendChild(ul);
      });
      pc.appendChild(where('playlists.csv'));
      m.appendChild(pc);
    }
  }

  function filesTab(m) {
    var l = L();
    var top = el('ul', null, [el('li', null, [link('README.md'), ' what every file holds and how to open it']), el('li', null, [link('Summary.md'), ' every language at a glance'])]);
    m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'Next to this page' }), top]));
    var tables = el('ul');
    l.tables.forEach(function (t) { tables.appendChild(el('li', null, [fileLink(t)])); });
    var deck = l.deck ? el('ul', null, [el('li', null, [fileLink('flashcards.apkg'), ' your flashcards with audio and each card\'s progress (in Anki: File → Import)'])]) : null;
    var notes = el('ul');
    l.courses.forEach(function (c) { notes.appendChild(el('li', null, [fileLink(c.file)])); });
    l.books.forEach(function (b) { notes.appendChild(el('li', null, [fileLink(b.file)])); });
    l.videos.forEach(function (v) { notes.appendChild(el('li', null, [fileLink(v.file), ' · ', fileLink(v.file.slice(0, -3) + '.vtt')])); });
    m.appendChild(el('div', { cls: 'card' }, [el('h2', { text: 'In the ' + l.folder + ' folder' }),
      el('p', { cls: 'muted', text: 'Spreadsheets open in LibreOffice, Google Sheets, Numbers or Excel; notes in any text editor or in Obsidian; subtitles in video players such as VLC.' }),
      el('h3', { text: 'Spreadsheets' }), tables, deck ? el('h3', { text: 'Anki deck' }) : null, deck, notes.children.length ? el('h3', { text: 'Notes and subtitles' }) : null, notes.children.length ? notes : null]));
  }

  function render() {
    header();
    var m = document.getElementById('main'); m.textContent = '';
    if (!D.languages.length) { m.appendChild(el('p', { cls: 'muted', text: 'There was nothing to export yet.' })); return; }
    ({ overview: overview, words: words, books: books, videos: videos, courses: courses, flashcards: flashcards, activity: activity, files: filesTab })[S.tab](m);
  }
  render();
})();
</script>
</body>
</html>
""".trimStart()
    }
}
