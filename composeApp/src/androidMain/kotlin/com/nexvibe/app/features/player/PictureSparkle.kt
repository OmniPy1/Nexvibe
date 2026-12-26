package com.nexvibe.app.features.player

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal actual fun AiEnhancementButton(interact: () -> Unit) {
    val session = LocalPictureSession.current ?: return
    val context = LocalContext.current
    val interaction by rememberUpdatedState(interact)
    val on = session.output != null
    val pending = session.requested && !on && session.blocked == null
    var pressing by remember { mutableStateOf(false) }
    val amount by animateFloatAsState(if (on && !session.comparing) 1f else 0f,
        tween(180), label = "Enhancement status")
    val highlight by animateFloatAsState(if (pressing || pending) 1f else 0f,
        tween(if (pressing) 65 else 190), label = "Sparkle touch")
    val tap = { interaction(); session.tap(context) }
    val currentTap by rememberUpdatedState(tap)
    DisposableEffect(session) { onDispose { session.comparison(false) } }
    Box(
        Modifier.size(48.dp)
            .semantics(mergeDescendants = true) {
                role = Role.Button
                contentDescription = "AI video enhancement"
                stateDescription = when {
                    session.comparing -> "Original"
                    on -> "On"
                    pending -> "Waiting for a processed frame"
                    else -> session.blocked ?: "Off"
                }
                onClick { currentTap(); true }
                onLongClick(label = "Picture settings") { session.menu = true; true }
            }
            .pointerInput(session) {
                detectTapGestures(
                    onTap = { currentTap() },
                    onPress = {
                        pressing = true
                        try { tryAwaitRelease() } finally {
                            pressing = false
                            session.comparison(false)
                        }
                    },
                    onLongPress = {
                        interaction()
                        if (session.output != null) session.comparison(true) else session.menu = true
                    }
                )
            }
            .drawWithCache {
                val mark = EnhancementMark()
                onDrawBehind {
                    if (highlight > 0f) drawCircle(Color.White, radius=size.minDimension*.44f, alpha=.13f*highlight)
                    val color = androidx.compose.ui.graphics.lerp(Color.White,Color(0xFFFFCA70),amount)
                    mark.draw(drawContext.canvas.nativeCanvas, center.x, center.y,
                        size.minDimension * (.49f - .04f*highlight),color.toArgb())
                }
            }
    )
}

@Composable
internal fun PictureSparkle(session: PictureSession?) {
    if (session == null || session.output == null) return
    if (session.comparing) {
        Box(Modifier.fillMaxSize().padding(top=64.dp), contentAlignment=Alignment.TopCenter) {
            Text("Original", color=Color.White,fontSize=12.sp,
                modifier=Modifier.background(Color.Black.copy(alpha=.64f), RoundedCornerShape(20.dp))
                    .padding(horizontal=14.dp,vertical=7.dp))
        }
        return
    }
    val id = session.sparkleId
    if (id == 0 || !session.options.sparkle) return
    val opening = remember(session,id) { session.options.opening.forActivation(id) }
    val time = remember(session,id) { Animatable(0f) }
    var finished by remember(session,id) { mutableStateOf(session.playedId == id) }
    if (finished) return
    LaunchedEffect(session,id) {
        session.playedId = id
        time.animateTo(1f,tween(opening.durationMs(session.options.animationSpeed),easing=LinearEasing))
        finished = true
    }
    Box(Modifier.fillMaxSize().drawWithCache {
        val art = SmartEnhanceArt(size.width,size.height,opening)
        onDrawBehind { art.draw(drawContext.canvas.nativeCanvas,time.value) }
    })
}
