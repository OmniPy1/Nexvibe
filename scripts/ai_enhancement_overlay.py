#!/usr/bin/env python3
"""Connect the tracked enhancement sources to the assembled Android project."""
from pathlib import Path
import sys


def apply(root):
    src = root / "composeApp/src"
    package = "kotlin/com/nexvibe/app/features"
    common = src / "commonMain" / package
    android = src / "androidMain" / package / "player"
    player = common / "player"
    for file in (player / "PictureEnhancement.kt", android / "PicturePipeline.kt",
                 android / "PictureSettings.kt", android / "PictureShader.kt", android / "PictureSparkle.kt",
                 android / "SmartEnhanceArt.kt"):
        if not file.is_file():
            raise SystemExit(f"Missing tracked picture source: {file.name}")

    edits = {}
    def change(file, before, after):
        text = edits.get(file) or file.read_text(encoding="utf-8")
        if text.count(after) == 1:
            return
        if text.count(before) != 1:
            raise SystemExit(f"Expected one {file.name} anchor: {before[:72]!r}")
        edits[file] = text.replace(before, after, 1)

    scope = """        runtime.RenderPlayerRuntimeUi(
            partyPanelWidth = partyPanelWidth,
            partyPanelInset = partyPanelInset,
            dockPartyPanel = dockPartyPanel,
        )"""
    change(player / "PlayerScreenContent.kt", scope,
           """        EnhancementScope(runtime.activePlaybackKey, hideControls = {
            runtime.controlsVisible = false
            runtime.pausedOverlayVisible = false
        }) {
""" +
           "\n".join("    " + line for line in scope.splitlines()) + "\n        }")

    # Keep the touch target mounted while the user holds it, including beyond
    # the ordinary auto-hide deadline. Fade the controls to expose the original.
    ui = player / "PlayerScreenRuntimeUi.kt"
    change(ui, "import androidx.compose.runtime.LaunchedEffect",
           "import androidx.compose.runtime.LaunchedEffect\nimport androidx.compose.ui.draw.alpha")
    change(ui, "    LaunchedEffect(folded) {",
           """    val comparingPicture = LocalPictureComparison.current
    LaunchedEffect(comparingPicture) {
        while (comparingPicture) {
            controlsActivityTick += 1
            kotlinx.coroutines.delay(1000)
        }
    }
    LaunchedEffect(folded) {""")
    change(ui, "            modifier = modifier,\n            foldLayout = folded,",
           "            modifier = if (comparingPicture && !folded) modifier.alpha(0f) else modifier,\n            foldLayout = folded,")
    change(player / "PlayerControlActions.kt", "        CastAction()",
           "        if (!isLocked) AiEnhancementButton {}\n        CastAction()")
    change(player / "FoldControls.kt", "            actions.forEach { action ->",
           "            AiEnhancementButton(onInteraction)\n            actions.forEach { action ->")
    change(player / "PlayerControls.kt", "                    CastAction()",
           "                    if (!isLocked) AiEnhancementButton {}\n                    CastAction()")
    change(common / "settings/PlaybackSettingsPage.kt", "                    sections.forEachIndexed { index, section ->",
           """                    com.nexvibe.app.features.player.EnhancementSettings(isTablet)
                    SettingsGroupDivider(isTablet = isTablet)
                    sections.forEachIndexed { index, section ->""")

    engine = android / "PlayerEngine.android.kt"
    # The early patches used LaunchedEffect inside remember, before exoPlayer
    # even existed. Allocate the initial effect list before prepare and change
    # it from composition only after the player instance is available.
    change(engine, "    val exoPlayer = remember(",
           """    val pictureSession = LocalPictureSession.current
    var pictureArmed by remember(playerSourceKey, pictureSession) { mutableStateOf(false) }
    val pictureResume = remember(playerSourceKey) { PictureResume() }
    val (exoPlayer, subtitleEffects) = remember(
        pictureSession, pictureArmed,""")
    change(engine, "        val player = if (useLibass) {",
           """        val baseEffects = mutableListOf<androidx.media3.common.Effect>()
        val player = if (useLibass) {""")
    change(engine, """                            builtPlayer.setVideoEffects(
                                listOf(com.nuvio.tv.libass.media.effect.AssVideoEffectAsync(handler))
                            )""",
           """                            baseEffects.add(com.nuvio.tv.libass.media.effect.AssVideoEffectAsync(handler))""")
    change(engine, """        player
    }

    com.nexvibe.app.AdaptivePlayback(exoPlayer,""",
           """        pictureResume.restore(player)
        if (pictureArmed || baseEffects.isNotEmpty()) player.setVideoEffects(baseEffects)
        player to baseEffects.toList()
    }

    BindPicture(pictureSession, exoPlayer, subtitleEffects, pictureArmed,
        clearKeys != null || resolvedMediaItem.localConfiguration?.drmConfiguration != null,
        playerSettings.tunnelingEnabled) { arm ->
        if (pictureArmed != arm) {
            pictureResume.capture(exoPlayer)
            fallbackStartPositionMs = exoPlayer.currentPosition.coerceAtLeast(0L)
            pictureArmed = arm
        }
    }
    com.nexvibe.app.AdaptivePlayback(exoPlayer,""")
    change(engine, """            override fun onPlayerError(error: PlaybackException) {
                syncPlayerViewKeepScreenOn()""",
           """            override fun onPlayerError(error: PlaybackException) {
                syncPlayerViewKeepScreenOn()
                if (pictureSession != null && (pictureArmed || pictureSession.active != null) &&
                    pictureSession.recoverable(error)) {
                    pictureSession.fail(context)
                    pictureResume.capture(exoPlayer)
                    if (pictureArmed) {
                        fallbackStartPositionMs = exoPlayer.currentPosition.coerceAtLeast(0L)
                        pictureArmed = false
                    } else {
                        exoPlayer.setVideoEffects(subtitleEffects)
                        exoPlayer.prepare()
                    }
                    return
                }""")
    caption = "        StyledSubtitleOverlay(subtitlePresenter.cues, currentSubtitleStyle)"
    change(engine, caption, "        if (!isInPip) PictureSparkle(pictureSession)\n" + caption)

    for file, content in edits.items():
        file.write_text(content, encoding="utf-8")
    print(f"Verified NexVibe AI picture integration, updated {len(edits)} files")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: ai_enhancement_overlay.py PROJECT_ROOT")
    apply(Path(sys.argv[1]).resolve())
