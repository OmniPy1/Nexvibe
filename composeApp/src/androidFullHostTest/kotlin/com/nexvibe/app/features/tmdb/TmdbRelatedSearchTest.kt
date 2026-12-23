package com.nexvibe.app.features.tmdb

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class TmdbRelatedSearchTest {

    @Test
    fun normalizesSeriesAndAnimeTypesToTv() {
        assertEquals("tv", normalizeMetaType("series"))
        assertEquals("tv", normalizeMetaType("anime"))
        assertEquals("tv", normalizeMetaType("TV"))
        assertEquals("movie", normalizeMetaType("feature-film"))
    }

    @Test
    fun selectsAnExactTitleWithMatchingYear() {
        val results = listOf(
            TmdbDiscoverResult(
                id = 1984,
                title = "Dune",
                releaseDate = "1984-12-14",
                voteCount = 900,
            ),
            TmdbDiscoverResult(
                id = 2021,
                title = "Dune",
                releaseDate = "2021-09-03",
                voteCount = 400,
            ),
        )

        assertEquals(2021, selectRelatedTmdbSearchId(results, "Dune", "2021"))
    }

    @Test
    fun rejectsUnrelatedOrInvalidResults() {
        val results = listOf(
            TmdbDiscoverResult(id = 0, title = "Dune", releaseDate = "2021-09-03"),
            TmdbDiscoverResult(id = 88, title = "Blade Runner", releaseDate = "1982-06-25"),
        )

        assertNull(selectRelatedTmdbSearchId(results, "Dune", "2021"))
        assertNull(selectRelatedTmdbSearchId(results, "   ", "2021"))
    }
}
