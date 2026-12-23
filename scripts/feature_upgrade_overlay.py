#!/usr/bin/env python3
"""Add a first-class download action to Nexvibe's existing stream selector. Safe to re-run."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: feature_upgrade_overlay.py PROJECT_ROOT")

root = Path(sys.argv[1]).resolve()
streams = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamsScreen.kt"
card = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamCard.kt"
tablet = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamsTabletLayout.kt"
for path in (streams, card, tablet):
    if not path.is_file():
        raise SystemExit(f"Download selector overlay: required source is missing: {path.relative_to(root)}")

if (
    "onDownloadClick: (() -> Unit)? = null" in card.read_text()
    and "fun queueSelectedStreamDownload(stream: StreamItem)" in streams.read_text()
    and "onStreamDownload: (StreamItem) -> Unit" in tablet.read_text()
):
    print("Download selector overlay already applied.")
    raise SystemExit(0)


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Download selector overlay: expected one {label} anchor, found {count}; refusing a partial patch.")
    return source.replace(old, new, 1)


def replace_many(source: str, old: str, new: str, expected: int, label: str) -> str:
    count = source.count(old)
    if count != expected:
        raise SystemExit(f"Download selector overlay: expected {expected} {label} anchors, found {count}; refusing a partial patch.")
    return source.replace(old, new)


# StreamCard: expose a dedicated, accessible download button without changing normal tap/long-press behavior.
card_source = card.read_text()
if "onDownloadClick: (() -> Unit)? = null" not in card_source:
    card_source = replace_once(
        card_source,
        "import androidx.compose.foundation.shape.RoundedCornerShape\n",
        "import androidx.compose.foundation.shape.RoundedCornerShape\nimport androidx.compose.material.icons.Icons\nimport androidx.compose.material.icons.rounded.Download\nimport androidx.compose.material3.Icon\nimport androidx.compose.material3.IconButton\n",
        "StreamCard icon imports",
    )
    card_source = replace_once(
        card_source,
        "    onLongClick: (() -> Unit)? = null,\n    modifier: Modifier = Modifier,\n",
        "    onLongClick: (() -> Unit)? = null,\n    onDownloadClick: (() -> Unit)? = null,\n    modifier: Modifier = Modifier,\n",
        "StreamCard callback parameter",
    )
    card_source = replace_once(
        card_source,
        "        if (showAddonLogo) {\n",
        """        onDownloadClick?.let { download ->
            IconButton(
                onClick = download,
                modifier = Modifier.size(40.dp),
            ) {
                Icon(
                    imageVector = Icons.Rounded.Download,
                    contentDescription = "Download this source",
                    tint = MaterialTheme.colorScheme.primary,
                )
            }
        }

        if (showAddonLogo) {
""",
        "StreamCard download affordance",
    )
    card.write_text(card_source)

# Centralize the existing download pipeline so the new icon and existing long-press action behave identically.
streams_source = streams.read_text()
if "fun queueSelectedStreamDownload(stream: StreamItem)" not in streams_source:
    queue_function = """    fun queueSelectedStreamDownload(stream: StreamItem) {
        fun enqueueDownload(downloadStream: StreamItem) {
            val result = DownloadsRepository.enqueueFromStream(
                contentType = type,
                videoId = videoId,
                parentMetaId = parentMetaId,
                parentMetaType = parentMetaType,
                title = title,
                logo = logo,
                poster = poster,
                background = background,
                seasonNumber = seasonNumber,
                episodeNumber = episodeNumber,
                episodeTitle = episodeTitle,
                episodeThumbnail = episodeThumbnail,
                stream = downloadStream,
            )
            NuvioToastController.show(result.toastMessage())
        }

        if (stream.needsServerPreparation) {
            downloadScope.launch {
                val prepared = try {
                    ServerStreams.prepareDownload(stream)
                } catch (error: CancellationException) {
                    throw error
                } catch (error: Throwable) {
                    NuvioToastController.show(error.serverDownloadMessage())
                    return@launch
                }
                enqueueDownload(prepared)
            }
        } else if (DirectDebridPlaybackResolver.shouldResolveToPlayableStream(stream)) {
            downloadScope.launch {
                val resolved = DirectDebridPlaybackResolver.resolveToPlayableStream(
                    stream = stream,
                    season = seasonNumber,
                    episode = episodeNumber,
                )
                when (resolved) {
                    is DirectDebridPlayableResult.Success -> enqueueDownload(resolved.stream)
                    else -> {
                        val message = resolved.toastMessage()
                        if (message != null) NuvioToastController.show(message)
                    }
                }
            }
        } else {
            enqueueDownload(stream)
        }
    }

"""
    streams_source = replace_once(
        streams_source,
        "    if (showLoadingScreen) return\n",
        queue_function + "    if (showLoadingScreen) return\n",
        "central download callback insertion",
    )

# Route the same callback to both form factors and the overflow sheet.
streams_source = replace_many(
    streams_source,
    "                onStreamLongPress = { stream -> streamActionsTarget = stream },\n                onRefresh = reloadStreams,\n",
    "                onStreamLongPress = { stream -> streamActionsTarget = stream },\n                onStreamDownload = ::queueSelectedStreamDownload,\n                onRefresh = reloadStreams,\n",
    2,
    "phone/tablet selector callback",
)

old_download_block = """            onDownload = { stream ->
                fun enqueueDownload(downloadStream: StreamItem) {
                    val result = DownloadsRepository.enqueueFromStream(
                        contentType = type,
                        videoId = videoId,
                        parentMetaId = parentMetaId,
                        parentMetaType = parentMetaType,
                        title = title,
                        logo = logo,
                        poster = poster,
                        background = background,
                        seasonNumber = seasonNumber,
                        episodeNumber = episodeNumber,
                        episodeTitle = episodeTitle,
                        episodeThumbnail = episodeThumbnail,
                        stream = downloadStream,
                    )
                    NuvioToastController.show(result.toastMessage())
                }
                if (stream.needsServerPreparation) {
                    downloadScope.launch {
                        val prepared = try {
                            ServerStreams.prepareDownload(stream)
                        } catch (error: CancellationException) {
                            throw error
                        } catch (error: Throwable) {
                            NuvioToastController.show(error.serverDownloadMessage())
                            return@launch
                        }
                        enqueueDownload(prepared)
                    }
                } else if (DirectDebridPlaybackResolver.shouldResolveToPlayableStream(stream)) {
                    downloadScope.launch {
                        val resolved = DirectDebridPlaybackResolver.resolveToPlayableStream(
                            stream = stream,
                            season = seasonNumber,
                            episode = episodeNumber,
                        )
                        when (resolved) {
                            is DirectDebridPlayableResult.Success -> enqueueDownload(resolved.stream)
                            else -> {
                                val message = resolved.toastMessage()
                                if (message != null) {
                                    NuvioToastController.show(message)
                                }
                            }
                        }
                    }
                } else {
                    enqueueDownload(stream)
                }
            },
"""
streams_source = replace_once(
    streams_source,
    old_download_block,
    "            onDownload = ::queueSelectedStreamDownload,\n",
    "existing download sheet callback replacement",
)

# Mobile layout carries the new callback to StreamList.
streams_source = replace_once(
    streams_source,
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onRefresh: () -> Unit,\n    modifier: Modifier = Modifier,\n) {\n    val cinematic =",
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onStreamDownload: (StreamItem) -> Unit,\n    onRefresh: () -> Unit,\n    modifier: Modifier = Modifier,\n) {\n    val cinematic =",
    "mobile layout signature",
)
streams_source = replace_once(
    streams_source,
    "                    onStreamLongPress = onStreamLongPress,\n                    resumePositionMs = resumePositionMs,\n",
    "                    onStreamLongPress = onStreamLongPress,\n                    onStreamDownload = onStreamDownload,\n                    resumePositionMs = resumePositionMs,\n",
    "mobile StreamList callback",
)

# StreamList and streamSection pass the download callback down to cards.
streams_source = replace_once(
    streams_source,
    "    onStreamLongPress: (StreamItem) -> Unit,\n    resumePositionMs: Long?,\n    resumeProgressFraction: Float?,\n    modifier: Modifier = Modifier,\n) {\n    val rankProfile =",
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onStreamDownload: (StreamItem) -> Unit,\n    resumePositionMs: Long?,\n    resumeProgressFraction: Float?,\n    modifier: Modifier = Modifier,\n) {\n    val rankProfile =",
    "StreamList signature",
)
streams_source = replace_once(
    streams_source,
    "                        onClick = { onStreamSelected(shared.stream, resumePositionMs, resumeProgressFraction) },\n                        outlined = true,\n",
    "                        onClick = { onStreamSelected(shared.stream, resumePositionMs, resumeProgressFraction) },\n                        onDownloadClick = if (shared.stream.canOfferDownload(debridEnabled)) {\n                            { onStreamDownload(shared.stream) }\n                        } else null,\n                        outlined = true,\n",
    "shared stream card callback",
)
streams_source = replace_once(
    streams_source,
    "                        onStreamLongPress = onStreamLongPress,\n                        resumePositionMs = resumePositionMs,\n",
    "                        onStreamLongPress = onStreamLongPress,\n                        onStreamDownload = onStreamDownload,\n                        resumePositionMs = resumePositionMs,\n",
    "stream section callback",
)
streams_source = replace_once(
    streams_source,
    "    onStreamLongPress: (StreamItem) -> Unit,\n    resumePositionMs: Long?,\n    resumeProgressFraction: Float?,\n) {\n    if (group.streams.isEmpty()",
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onStreamDownload: (StreamItem) -> Unit,\n    resumePositionMs: Long?,\n    resumeProgressFraction: Float?,\n) {\n    if (group.streams.isEmpty()",
    "streamSection signature",
)
streams_source = replace_once(
    streams_source,
    "                onLongClick = {\n                    if (stream.playableDirectUrl != null || stream.shouldOpenExternally || stream.isAddonDebridCandidate) {\n                        onStreamLongPress(stream)\n                    }\n                },\n",
    "                onLongClick = {\n                    if (stream.playableDirectUrl != null || stream.shouldOpenExternally || stream.isAddonDebridCandidate) {\n                        onStreamLongPress(stream)\n                    }\n                },\n                onDownloadClick = if (stream.canOfferDownload(debridEnabled)) {\n                    { onStreamDownload(stream) }\n                } else null,\n",
    "stream card download callback",
)

# Download is only offered for direct, non-DRM files or source types that have an explicit prepare/debrid/P2P path.
if "private fun StreamItem.canOfferDownload" not in streams_source:
    helper = """
private fun StreamItem.canOfferDownload(debridEnabled: Boolean): Boolean {
    if (behaviorHints.clearKeys != null) return false

    val directUrl = playableDirectUrl?.trim()?.lowercase()
    val path = directUrl?.substringBefore('?')?.substringBefore('#').orEmpty()
    val directFileUrl = directUrl != null &&
        (directUrl.startsWith("https://") || directUrl.startsWith("http://")) &&
        !path.endsWith(".m3u8") &&
        !path.endsWith(".mpd") &&
        !path.endsWith(".torrent")

    val p2pDownloadReady = if (com.nexvibe.app.core.build.AppFeaturePolicy.p2pEnabled) {
        com.nexvibe.app.features.p2p.P2pSettingsRepository.ensureLoaded()
        com.nexvibe.app.features.p2p.P2pSettingsRepository.uiState.value.p2pEnabled
    } else {
        false
    }

    return directFileUrl ||
        needsServerPreparation ||
        (debridEnabled && isAddonDebridCandidate) ||
        (p2pDownloadReady && needsLocalDebridResolve && p2pInfoHash != null)
}

"""
    streams_source = replace_once(
        streams_source,
        "private fun Long.toPlaybackClock(): String {\n",
        helper + "private fun Long.toPlaybackClock(): String {\n",
        "download capability helper",
    )

streams.write_text(streams_source)

# Tablet implementation carries the callback into the same shared StreamList used by phones.
tablet_source = tablet.read_text()
tablet_source = replace_once(
    tablet_source,
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onRefresh: () -> Unit,\n    modifier: Modifier = Modifier,\n) {\n",
    "    onStreamLongPress: (StreamItem) -> Unit,\n    onStreamDownload: (StreamItem) -> Unit,\n    onRefresh: () -> Unit,\n    modifier: Modifier = Modifier,\n) {\n",
    "tablet layout signature",
)
tablet_source = replace_once(
    tablet_source,
    "                                onStreamLongPress = onStreamLongPress,\n                                resumePositionMs = resumePositionMs,\n",
    "                                onStreamLongPress = onStreamLongPress,\n                                onStreamDownload = onStreamDownload,\n                                resumePositionMs = resumePositionMs,\n",
    "tablet StreamList callback",
)
tablet.write_text(tablet_source)

print("Download selector overlay applied: visible per-source download buttons share the existing safe download queue.")
