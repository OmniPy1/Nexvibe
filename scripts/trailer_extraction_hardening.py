#!/usr/bin/env python3
"""Harden Nexvibe's in-app trailer metadata extractor. Safe to re-run."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: trailer_extraction_hardening.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()
trailer = root / "composeApp/src/androidFull/kotlin/com/nexvibe/app/features/trailer/TrailerExtractionPlatform.android.kt"
addon = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/addons/AddonPlatform.android.kt"
test = root / "composeApp/src/androidFullHostTest/kotlin/com/nexvibe/app/features/trailer/TrailerExtractionPlatformTest.kt"
if not trailer.is_file() or not addon.is_file():
    raise SystemExit("Trailer hardening overlay: required Android source files are missing.")

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Trailer hardening overlay: expected one {label} anchor, found {count}; refusing a partial patch.")
    return source.replace(old, new, 1)

source = trailer.read_text()
if "internal const val MAX_TRAILER_RESPONSE_BYTES" not in source:
    source = replace_once(source, "import java.util.concurrent.TimeUnit\n",
        "import java.io.ByteArrayOutputStream\nimport java.io.IOException\nimport java.io.InputStream\nimport java.util.concurrent.TimeUnit\n",
        "trailer stream imports")
    source = replace_once(source, "import okhttp3.RequestBody.Companion.toRequestBody\n",
        "import okhttp3.RequestBody.Companion.toRequestBody\nimport okhttp3.ResponseBody\n",
        "trailer response body import")
    source = replace_once(source, "internal object TrailerExtractionPlatform {\n",
'''internal const val MAX_TRAILER_RESPONSE_BYTES = 12 * 1024 * 1024

/** Read text responses without allowing a provider page to allocate unbounded memory. */
internal fun readBoundedTrailerBody(
    input: InputStream,
    maxBytes: Int = MAX_TRAILER_RESPONSE_BYTES,
): String {
    require(maxBytes > 0) { "maxBytes must be positive" }
    val output = ByteArrayOutputStream(minOf(maxBytes, 8 * 1024))
    val buffer = ByteArray(8 * 1024)
    var totalBytes = 0

    while (true) {
        val count = input.read(buffer)
        if (count < 0) break
        if (count == 0) continue
        if (totalBytes > maxBytes - count) {
            throw IOException("Trailer response exceeded the $maxBytes-byte safety limit")
        }
        output.write(buffer, 0, count)
        totalBytes += count
    }

    return output.toString(Charsets.UTF_8.name())
}

internal fun readBoundedTrailerBody(body: ResponseBody?): String {
    if (body == null) return ""
    val declaredLength = body.contentLength()
    if (declaredLength > MAX_TRAILER_RESPONSE_BYTES) {
        throw IOException("Trailer response declared an oversized body: $declaredLength bytes")
    }
    return body.byteStream().use { readBoundedTrailerBody(it) }
}

internal object TrailerExtractionPlatform {
''', "bounded trailer response reader")
    source = replace_once(source, "body = response.body?.string().orEmpty(),",
        "body = readBoundedTrailerBody(response.body),", "bounded response body use")
    source = replace_once(source,
'''    private fun isUrlReachable(url: String): Boolean {
        return runCatching {
            val request = Request.Builder()
                .url(url)
                .get()
                .header("Range", "bytes=0-0")
                .headers(buildHeaders(defaultHeaders))
                .build()

            probeClient.newCall(request).execute().use { response ->
''',
'''    internal fun buildRangeProbeRequest(url: String): Request =
        Request.Builder()
            .url(url)
            .headers(buildHeaders(defaultHeaders))
            // Add Range after default headers so the default-header application cannot erase it.
            .header("Range", "bytes=0-0")
            .get()
            .build()

    private fun isUrlReachable(url: String): Boolean {
        return runCatching {
            val request = buildRangeProbeRequest(url)
            probeClient.newCall(request).execute().use { response ->
''', "range probe header order")
    trailer.write_text(source)

addon.write_text(addon.read_text().replace("signed APIs like MovieBox.", "signed provider APIs."))

test_source = """package com.nexvibe.app.features.trailer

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
"""
test.parent.mkdir(parents=True, exist_ok=True)
# Rewrite the generated test file deterministically, including on repeat builds.
test.write_text(test_source)
print("Trailer hardening overlay applied.")
