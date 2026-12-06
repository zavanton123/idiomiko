package com.idiomiko.core.domain.courses

import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.repository.BookRepository
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.service.BookService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlin.random.Random

/**
 * Courses and how far the reader has got in them. All courses are stored alike and can be
 * changed: the samples from the installed course packs, written in once per language, and the
 * ones the reader makes. A lesson is read like any text: the first time it is opened a text is
 * made from it, kept apart from the reader's own books, and from then on the lesson's progress
 * is that text's.
 */
class CourseService(
    private val books: BookRepository,
    private val languages: LanguageRepository,
    private val bookService: BookService,
    private val repository: CourseRepository,
    private val samples: SampleCourseSource,
) {
    /** The courses for the language with [languageId], oldest first, kept up to date. */
    fun observeCourses(languageId: Long): Flow<List<CourseProgress>> =
        combine(books.observeLessonBooks(), repository.observeCourses(languageId)) { opened, courses -> courses.map { progress(it, opened) } }

    fun observeCourse(courseId: String): Flow<CourseProgress?> =
        combine(books.observeLessonBooks(), repository.observeCourse(courseId)) { opened, course -> course?.let { progress(it, opened) } }

    /**
     * Writes each sample course for each language it is in, once: a sample the reader deleted stays
     * deleted, and one added in a later version is written then. Samples keep their ids, so the
     * place reached in a sample lesson carries over.
     */
    suspend fun seedSamples() {
        for (language in languages.getAll()) {
            val code = LanguageCodes.codeFor(language.name) ?: continue
            val seeded = repository.seededSamples(language.id)
            // The ids are read first, so the lessons are only read when there is something to write.
            if (samples.courseIds(code).all { it in seeded }) continue
            val new = samples.courses(code).filter { it.id !in seeded }.map { course -> course.copy(lessons = course.lessons.map { it.withQuestionsApart() }) }
            if (new.isNotEmpty()) repository.seedSamples(language.id, new)
        }
    }

    /** The ids of the sample courses in the database for the language with [languageCode], whatever pack file brought them. */
    /** The codes of the languages with sample courses in the database, read at once for every pack. */
    suspend fun languagesWithSamples(): Set<String> {
        val ids = repository.languagesWithSamples()
        return languages.getAll().filter { it.id in ids }.mapNotNull { LanguageCodes.codeFor(it.name) }.toSet()
    }

    suspend fun sampleCourseIds(languageCode: String): Set<String> =
        languages.getAll().filter { LanguageCodes.codeFor(it.name) == languageCode }
            .flatMap { language -> repository.observeCourses(language.id).first().filter { it.builtIn }.map { it.id } }
            .toSet()

    /**
     * Deletes the sample courses with [courseIds] in every language, with the texts read from
     * their lessons, and forgets they were written, so installing their pack again restores them.
     */
    suspend fun removeSamples(courseIds: Set<String>) {
        for (id in courseIds) repository.course(id)?.let { remove(it) }
        repository.forgetSeeded(courseIds)
    }

    private fun progress(course: Course, opened: Map<String, LessonBook>) =
        CourseProgress(course, course.lessons.map { LessonProgress(it, opened[it.id]) })

    /** The lesson that the text with [bookId] was made from, or null for one of the reader's own books. */
    suspend fun lessonReading(bookId: Long): LessonReading? {
        val lessonId = books.observeLessonBooks().first().values.firstOrNull { it.bookId == bookId }?.lessonId ?: return null
        val book = books.getBook(bookId) ?: return null
        return repository.observeCourses(book.languageId).first().firstNotNullOfOrNull { course ->
            course.lessons.firstOrNull { it.id == lessonId }?.let { LessonReading(course, it) }
        }
    }

    /** Puts each lesson opened before lessons were read on one page on a single page; run at start. Returns how many it joined. */
    suspend fun joinLessonPages(): Int {
        val split = books.observeLessonBooks().first().values.filter { it.pageCount > 1 }
        if (split.isEmpty()) return 0
        val lessons = languages.getAll().flatMap { repository.observeCourses(it.id).first() }.flatMap { it.lessons }.associateBy { it.id }
        var joined = 0
        for (opened in split) {
            val pages = books.getPages(opened.bookId)
            if (pages.sumOf { it.wordCount } > LESSON_WORDS_PER_PAGE) continue
            val book = books.getBook(opened.bookId) ?: continue
            val text = pages.joinToString("\n") { it.text }
            val lessonText = lessons[opened.lessonId]?.text
            bookService.update(
                BookDraft(
                    id = book.id,
                    languageId = book.languageId,
                    title = book.title,
                    // The course's text when the pages hold it, so no paragraph starts where a page used to.
                    text = if (lessonText != null && words(lessonText) == words(text)) lessonText else text,
                    sourceUri = book.sourceUri.orEmpty(),
                    tags = book.tags,
                    wordsPerPage = LESSON_WORDS_PER_PAGE,
                    audioFilename = book.audioFilename,
                ),
                rebuildPages = true,
            )
            joined++
        }
        return joined
    }

    private fun words(text: String) = text.split(Regex("\\s+")).filter { it.isNotEmpty() }

    /**
     * Cuts the questions off the text of each lesson written before lessons kept them apart, and off
     * the page of each such lesson already opened, which keeps its place, statuses and stages; run
     * at start. A lesson looked at once is not looked at again. Returns how many lessons had questions.
     */
    suspend fun splitLessonQuestions(): Int {
        val unsplit = repository.unsplitLessons()
        if (unsplit.isEmpty()) return 0
        val splits = unsplit.mapValues { (_, text) -> LessonQuestions.split(text) ?: SplitLesson(text, emptyList()) }
        // The pages first: a lesson already marked split is not looked at again, so its page would keep the questions.
        for ((lessonId, split) in splits) {
            if (split.questions.isEmpty()) continue
            val bookId = books.lessonBookId(lessonId) ?: continue
            val last = books.pageCount(bookId)
            val page = books.getPage(bookId, last) ?: continue
            LessonQuestions.split(page.text)?.let { bookService.updatePageText(bookId, last, it.text) }
        }
        repository.setLessonSplits(splits)
        return splits.values.count { it.questions.isNotEmpty() }
    }

    /** The lesson with the questions that end its text kept apart, as the database holds the app's lessons. */
    private fun Lesson.withQuestionsApart(): Lesson =
        if (questions.isNotEmpty()) this else LessonQuestions.split(text)?.let { copy(text = it.text, questions = it.questions) } ?: this

    /** The text made for the lesson with [lessonId], or null while it has never been opened or added to a playlist. */
    suspend fun lessonText(lessonId: String): Long? = books.lessonBookId(lessonId)

    /**
     * The text to read for a lesson, made on first use. Null when the app does not have the
     * course's language.
     */
    suspend fun openLesson(courseId: String, lessonId: String): Long? {
        val course = repository.course(courseId) ?: return null
        val lesson = course.lessons.firstOrNull { it.id == lessonId } ?: return null
        books.lessonBookId(lessonId)?.let { return it }
        val language = languages.getById(course.languageId) ?: return null
        val bookId = bookService.create(BookDraft(languageId = language.id, title = lesson.title, text = lesson.text, tags = lesson.tags, wordsPerPage = LESSON_WORDS_PER_PAGE))
        books.linkLesson(lessonId, bookId)
        return bookId
    }

    // Changing courses.

    /** Makes a course for the language with [languageId]; returns its id. */
    suspend fun createCourse(languageId: Long, draft: CourseDraft): String {
        val clean = validated(draft)
        val id = newId("course")
        repository.createCourse(id, languageId, clean)
        return id
    }

    suspend fun updateCourse(courseId: String, draft: CourseDraft) = repository.updateCourse(own(courseId).id, validated(draft))

    /** Deletes the reader's own course, its lessons and the texts made from them; the app's courses stay. */
    suspend fun deleteCourse(courseId: String) = remove(own(courseId))

    private suspend fun remove(course: Course) {
        for (lesson in course.lessons) books.lessonBookId(lesson.id)?.let { bookService.delete(it) }
        repository.deleteCourse(course.id)
    }

    /** Adds a lesson at the end of the course; returns its id. */
    suspend fun addLesson(courseId: String, draft: LessonDraft): String {
        val course = own(courseId)
        val id = newId("lesson")
        repository.addLesson(id, course.id, validated(draft))
        return id
    }

    /**
     * Saves the lesson. A lesson already opened has its text renamed too, and its pages cut again
     * when the words changed, keeping the place reached as far as the new pages allow.
     */
    suspend fun updateLesson(courseId: String, lessonId: String, draft: LessonDraft) {
        val before = own(courseId).lessons.firstOrNull { it.id == lessonId } ?: throw NoSuchElementException("No lesson $lessonId")
        val clean = validated(draft)
        repository.updateLesson(lessonId, clean)
        val bookId = books.lessonBookId(lessonId) ?: return
        val book = books.getBook(bookId) ?: return
        val textChanged = clean.text != before.text
        bookService.update(
            BookDraft(
                id = bookId,
                languageId = book.languageId,
                title = clean.title,
                text = clean.text,
                sourceUri = book.sourceUri.orEmpty(),
                tags = book.tags,
                wordsPerPage = LESSON_WORDS_PER_PAGE,
                audioFilename = book.audioFilename,
            ),
            rebuildPages = textChanged,
        )
    }

    /** Deletes the lesson and the text made from it. */
    suspend fun deleteLesson(courseId: String, lessonId: String) {
        own(courseId)
        books.lessonBookId(lessonId)?.let { bookService.delete(it) }
        repository.deleteLesson(lessonId)
    }

    suspend fun moveLesson(courseId: String, lessonId: String, by: Int) {
        own(courseId)
        repository.moveLesson(lessonId, by)
    }

    /** The reader's own course: the app's courses (from its packs) are read as they come, never changed. */
    private suspend fun own(courseId: String): Course =
        stored(courseId).also { if (it.builtIn) throw CourseValidationException("The app's courses cannot be changed") }

    private suspend fun stored(courseId: String): Course =
        repository.course(courseId) ?: throw CourseValidationException("This course no longer exists")

    private fun validated(draft: CourseDraft): CourseDraft {
        if (draft.title.isBlank()) throw CourseValidationException("A course needs a title")
        return draft.copy(
            title = draft.title.trim(),
            description = draft.description.trim(),
            topic = draft.topic.trim(),
            tags = draft.tags.map { it.trim() }.filter { it.isNotEmpty() }.distinctBy { it.lowercase() },
        )
    }

    private fun validated(draft: LessonDraft): LessonDraft {
        if (draft.title.isBlank()) throw CourseValidationException("A lesson needs a title")
        if (draft.text.isBlank()) throw CourseValidationException("A lesson needs a text to read")
        val questions = draft.questions.map { LessonQuestion(it.question.trim(), it.answer.trim()) }.filter { it.question.isNotEmpty() || it.answer.isNotEmpty() }
        if (questions.any { it.question.isEmpty() }) throw CourseValidationException("Each answer needs its question")
        if (questions.any { it.answer.isEmpty() }) throw CourseValidationException("Each question needs an answer")
        return draft.copy(title = draft.title.trim(), summary = draft.summary.trim(), text = draft.text.trim(), questions = questions)
    }

    /** Ids apart from the samples' ("pt-freq-0100-01"), since lessons are found by id. */
    private fun newId(kind: String): String =
        "own-$kind-" + (1..12).map { ID_CHARS[Random.nextInt(ID_CHARS.length)] }.joinToString("")

    companion object {
        /** Above any lesson's length, so a lesson is read on one page. */
        const val LESSON_WORDS_PER_PAGE = BookDraft.MAX_WORDS_PER_PAGE

        private const val ID_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789"
    }
}
