package com.nexvibe.app.features.player

import android.app.ActivityManager
import android.content.Context
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.widget.Toast
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.media3.common.C
import androidx.media3.common.Effect
import androidx.media3.common.Format
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.Tracks
import androidx.media3.common.VideoFrameProcessingException
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import kotlinx.coroutines.delay

internal class PictureResume {
    private var parameters: androidx.media3.common.TrackSelectionParameters? = null
    private var speed: androidx.media3.common.PlaybackParameters? = null
    private var volume: Float? = null

    fun capture(player: ExoPlayer) {
        parameters = player.trackSelectionParameters
        speed = player.playbackParameters
        volume = player.volume
    }

    fun restore(player: ExoPlayer) {
        parameters?.let { player.trackSelectionParameters = it }
        speed?.let { player.playbackParameters = it }
        volume?.let { player.volume = it }
        parameters = null
        speed = null
        volume = null
    }
}

internal val LocalPictureSession = staticCompositionLocalOf<PictureSession?> { null }

internal class PictureSession(initial: PictureOptions) {
    var options by mutableStateOf(initial)
    var requested by mutableStateOf(initial.automatic && initial.mode != PictureMode.Off)
    var output by mutableStateOf<FrameSize?>(null)
    var comparing by mutableStateOf(false)
    var sparkleId by mutableStateOf(0)
    var playedId = 0
    var announced = false
    var redraw: (() -> Unit)? = null
    var menu by mutableStateOf(false)
    var blocked by mutableStateOf<String?>("Use the built-in ExoPlayer for enhancement")
    var failed by mutableStateOf(false)
    var active: PictureEffect? = null

    fun comparison(value: Boolean) {
        val showOriginal = value && output != null
        if (showOriginal == comparing) return
        comparing = showOriginal
        active?.compare = comparing
        redraw?.invoke()
    }

    fun detach() {
        comparison(false)
        output = null
        active = null
    }

    fun tap(context: Context) {
        when {
            options.mode == PictureMode.Off -> menu = true
            requested -> {
                requested = false
                announced = false
                detach()
            }
            blocked != null -> Toast.makeText(context,blocked.orEmpty(),Toast.LENGTH_SHORT).show()
            else -> requested = true
        }
    }

    fun fail(context: Context) {
        if (failed) return
        failed = true
        requested = false
        detach()
        blocked = "Enhancement unavailable for this stream"
        Toast.makeText(context, "Using the original picture", Toast.LENGTH_SHORT).show()
    }
}

@Composable
internal actual fun EnhancementScope(source: Any, hideControls: () -> Unit, content: @Composable () -> Unit) {
    val context = LocalContext.current
    val key = PictureStore.key()
    val session = remember(source,key) { PictureSession(PictureStore.load(context,key)) }
    LaunchedEffect(session,session.sparkleId) {
        if (session.sparkleId > 0 && session.output != null) hideControls()
    }
    CompositionLocalProvider(
        LocalPictureSession provides session,
        LocalPictureComparison provides session.comparing,
    ) {
        content()
        if (session.menu) PictureDialog(session.options,{ session.menu = false }) {
            PictureStore.save(context,key,it)
            session.options = it
            session.requested = it.mode != PictureMode.Off && (it.automatic || session.requested)
            if (!session.requested) session.announced = false
            session.menu = false
        }
    }
}

private fun Context.budget(slow: Boolean): PictureBudget {
    val activity = getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
    val power = getSystemService(Context.POWER_SERVICE) as PowerManager
    val battery = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
    val capacity = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
    val thermal = if (Build.VERSION.SDK_INT >= 29) power.currentThermalStatus else 0
    val screen = resources.displayMetrics
    return PictureBudget(minOf(screen.widthPixels,screen.heightPixels),activity.isLowRamDevice,
        activity.memoryClass,thermal >= 2,thermal >= 3,capacity in 0..15 && !battery.isCharging,
        power.isPowerSaveMode,slow)
}

private fun Tracks.selectedVideo(): Format? {
    for (group in groups) if (group.type == C.TRACK_TYPE_VIDEO) {
        for (i in 0 until group.length) if (group.isTrackSelected(i)) return group.getTrackFormat(i)
    }
    return null
}

private fun Format.unsupportedPicture(): String? = when {
    drmInitData != null -> "Protected video"
    sampleMimeType == MimeTypes.VIDEO_DOLBY_VISION ||
        colorInfo?.colorTransfer == C.COLOR_TRANSFER_ST2084 ||
        colorInfo?.colorTransfer == C.COLOR_TRANSFER_HLG -> "HDR keeps its original picture"
    else -> null
}

@androidx.annotation.OptIn(UnstableApi::class)
internal fun PictureSession.recoverable(error: PlaybackException): Boolean =
    !failed && (error.errorCode == PlaybackException.ERROR_CODE_VIDEO_FRAME_PROCESSOR_INIT_FAILED ||
        error.errorCode == PlaybackException.ERROR_CODE_VIDEO_FRAME_PROCESSING_FAILED ||
        generateSequence<Throwable>(error) { it.cause }.take(10).any { it is VideoFrameProcessingException })

// The player is built without an effects pipeline for normal playback. After
// checking the selected track, opt in once using the existing ASS resume path.
// Changes after that use the running graph. Never discard ASS on bypass.
@androidx.annotation.OptIn(UnstableApi::class)
@Composable
internal fun BindPicture(
    session: PictureSession?, player: ExoPlayer, base: List<Effect>, armed: Boolean,
    protectedContent: Boolean, tunneled: Boolean, rebuild: (Boolean) -> Unit,
) {
    if (session == null) return
    val context = LocalContext.current
    val main = remember { Handler(Looper.getMainLooper()) }
    var slow by remember(session) { mutableStateOf(false) }
    var limits by remember(session) { mutableStateOf(context.budget(false)) }
    var video by remember(player) { mutableStateOf(player.videoFormat) }
    var previous by remember(player) { mutableStateOf(false) }
    val p = session.options
    DisposableEffect(player,session) {
        val listener = object : Player.Listener {
            override fun onTracksChanged(tracks: Tracks) { video = tracks.selectedVideo() }
            override fun onPlaybackStateChanged(playbackState: Int) {
                if (playbackState == Player.STATE_READY && session.active != null && !player.playWhenReady) {
                    session.redraw?.invoke()
                }
            }
            override fun onVideoSizeChanged(videoSize: androidx.media3.common.VideoSize) {
                player.videoFormat?.let { video = it }
            }
        }
        player.addListener(listener)
        session.redraw = {
            if (!player.isPlaying) runCatching {
                player.setVideoEffects(androidx.media3.common.VideoFrameProcessor.REDRAW)
            }
        }
        onDispose {
            session.redraw = null
            player.removeListener(listener)
            session.detach()
            session.blocked = "Use the built-in ExoPlayer for enhancement"
        }
    }
    LaunchedEffect(player,session.requested,p.adaptive,p.protect) {
        var lastDropped = -1
        while (session.requested || limits.restriction(p) != null) {
            if (p.adaptive && session.output != null && player.isPlaying) {
                player.videoDecoderCounters?.let {
                    it.ensureUpdated()
                    val dropped = it.droppedBufferCount
                    if (lastDropped >= 0 && dropped - lastDropped >= 8) slow = true
                    lastDropped = dropped
                }
            }
            limits = context.budget(slow)
            delay(3000)
        }
    }
    val reason = when {
        session.failed -> "Enhancement unavailable for this stream"
        protectedContent -> "Protected video"
        tunneled -> "Turn off tunneled playback in Playback settings"
        video == null -> "Waiting for a video track"
        else -> video?.unsupportedPicture() ?: limits.restriction(p)
    }
    val target = limits.target(p)
    val wanted = session.requested && reason == null && p.mode != PictureMode.Off
    LaunchedEffect(player,reason,wanted,p,target) {
        session.blocked = reason
        val needsGraph = armed || base.isNotEmpty()
        if (wanted && !needsGraph) {
            rebuild(true)
            return@LaunchedEffect
        }
        if (!wanted && armed && reason != null && video != null && !session.failed) {
            session.detach()
            rebuild(false)
            return@LaunchedEffect
        }
        if (!wanted && !previous) return@LaunchedEffect
        session.detach()
        val token = if (wanted) {
            lateinit var effect: PictureEffect
            effect = PictureEffect(p,target) { rendered ->
                main.post {
                    if (session.active === effect) {
                        if (rendered == null) {
                            session.fail(context)
                        } else {
                            session.output = rendered
                            if (!session.announced && p.sparkle) session.sparkleId++
                            session.announced = true
                        }
                    }
                }
            }
            effect
        } else null
        session.active = token
        try {
            player.setVideoEffects(if (token == null) base else listOf(token) + base)
            previous = token != null
            session.redraw?.invoke()
        } catch (error: RuntimeException) {
            android.util.Log.w("NexVibe", "Picture effect rejected", error)
            session.fail(context)
            if (armed) rebuild(false) else runCatching { player.setVideoEffects(base) }
            return@LaunchedEffect
        }
        if (token != null) {
            // A paused player may legitimately have no new frame for a long time.
            var ticks = 0
            while (session.active === token && session.output == null && ticks < 24) {
                delay(250)
                if (player.isPlaying) ticks++
            }
            if (session.active === token && session.output == null) {
                session.fail(context)
                if (armed) rebuild(false)
            }
        }
    }
}
