package com.nexvibe.app.features.trailer

import java.io.IOException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class TrailerExtractionPlatformTest {
    @Test
    fun rangeProbeKeepsItsSingleByteRangeAfterDefaultHeaders() {
        val request = TrailerExtractionPlatform.buildRangeProbeRequest(
            "https://rr1---sn-example.googlevideo.com/videoplayback?id=test",
        )
        assertEquals("bytes=0-0", request.header("Range"))
        assertEquals("GET", request.method)
    }

    @Test
    fun boundedTrailerBodyReadsNormalUtf8Responses() {
        val value = "trailer metadata ✓"
        assertEquals(value, readBoundedTrailerBody(value.encodeToByteArray().inputStream()))
    }

    @Test
    fun emptyTrailerBodyReturnsAnEmptyString() {
        assertEquals("", readBoundedTrailerBody(ByteArray(0).inputStream()))
    }

    @Test
    fun boundedTrailerBodyRejectsResponsesBeyondTheConfiguredLimit() {
        val maxBytes = 32
        val input = ByteArray(maxBytes + 1) { 'x'.code.toByte() }.inputStream()
        assertFailsWith<IOException> { readBoundedTrailerBody(input, maxBytes) }
    }
}
