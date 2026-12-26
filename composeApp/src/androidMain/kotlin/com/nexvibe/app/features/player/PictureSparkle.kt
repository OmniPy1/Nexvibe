package com.nexvibe.app.features.player

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.math.*

private val pearl = Color(0xFFFFFAEB)
private val gold = Color(0xFFFFCC76)
private val mint = Color(0xFF97FFF2)
private val lilac = Color(0xFFC3B8FF)

private fun glint() = Path().apply {
    moveTo(0f,-1f)
    cubicTo(.08f,-.22f,.17f,-.10f,.83f,0f)
    cubicTo(.17f,.10f,.08f,.22f,0f,1f)
    cubicTo(-.08f,.22f,-.17f,.10f,-.83f,0f)
    cubicTo(-.17f,-.10f,-.08f,-.22f,0f,-1f)
    close()
}

private fun DrawScope.star(path: Path, at: Offset, radius: Float, degrees: Float, color: Color, opacity: Float) {
    if (radius <= 0f || opacity <= 0f) return
    withTransform({
        translate(at.x, at.y)
        rotate(degrees, Offset.Zero)
        scale(radius, radius, Offset.Zero)
    }) { drawPath(path, color, alpha = opacity.coerceIn(0f,1f)) }
}

@Composable
internal actual fun AiEnhancementButton(interact: () -> Unit) {
    val session = LocalPictureSession.current ?: return
    val context = LocalContext.current
    val interaction by rememberUpdatedState(interact)
    val on = session.output != null
    val pending = session.requested && !on && session.blocked == null
    val amount by animateFloatAsState(if (on) 1f else 0f, tween(220), label = "AI activation")
    val shape = RoundedCornerShape(15.dp)
    val mark = remember { glint() }
    val tap = { interaction(); session.tap(context) }
    val currentTap by rememberUpdatedState(tap)
    DisposableEffect(session) { onDispose { session.comparison(false) } }
    Box(
        Modifier.size(width = 62.dp,height = 48.dp)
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
                        try { tryAwaitRelease() } finally { session.comparison(false) }
                    },
                    onLongPress = {
                        interaction()
                        if (session.output != null) session.comparison(true) else session.menu = true
                    }
                )
            },
        contentAlignment = Alignment.Center
    ) {
        val ink = if (on && !session.comparing) Color(0xFF241631) else pearl
        Row(Modifier.height(31.dp)
            .background(Brush.linearGradient(listOf(mint,lilac,gold)),shape,if (on && !session.comparing) 1f else .12f)
            .border(1.dp,if (pending) gold else pearl.copy(alpha=.48f),shape)
            .padding(horizontal=9.dp),verticalAlignment=Alignment.CenterVertically) {
            Canvas(Modifier.size(18.dp)) {
                star(mark,Offset(size.width*.39f,size.height*.56f),size.height*.46f,amount*90f,ink,1f)
                star(mark,Offset(size.width*.78f,size.height*.21f),size.height*.21f,0f,ink,1f)
            }
            Text(if (pending) "…" else "AI",color=ink,fontSize=13.sp,fontWeight=FontWeight.Bold,maxLines=1)
        }
    }
}

@Composable
internal fun PictureSparkle(session: PictureSession?) {
    if (session == null) return
    val output = session.output ?: return
    val id = session.sparkleId
    var notice by remember(id) { mutableStateOf(true) }
    LaunchedEffect(id) { delay(1550); notice = false }
    if (notice || session.comparing) {
        Box(Modifier.fillMaxSize().padding(top=64.dp), contentAlignment=Alignment.TopCenter) {
            Text(if (session.comparing) "Original" else "AI on   ·   ${output.width} × ${output.height}",
                color=pearl, fontSize=12.sp, fontWeight=FontWeight.Medium,
                modifier=Modifier.background(Color.Black.copy(alpha=.64f), RoundedCornerShape(20.dp))
                    .padding(horizontal=14.dp,vertical=7.dp))
        }
    }
    if (id == 0 || !session.options.sparkle) return
    val time = remember(id) { Animatable(0f) }
    var finished by remember(id) { mutableStateOf(false) }
    LaunchedEffect(id) {
        time.animateTo(1f,tween(session.options.duration,easing=LinearEasing))
        finished = true
    }
    if (finished || session.comparing) return
    // Cache geometry and the halo. Only the draw phase observes the frame clock.
    Box(Modifier.fillMaxSize().drawWithCache {
        val mark = glint()
        val halo = Brush.radialGradient(listOf(pearl.copy(alpha=.30f),lilac.copy(alpha=.12f),Color.Transparent),
            Offset(size.width * .5f, size.height * .5f), radius = size.minDimension*.41f)
        val palette = listOf(pearl,mint,lilac,gold)
        val rays = List(24) { n ->
            val angle = 2f*PI.toFloat()*n/24f + .08f*sin(n*13f)
            Offset(cos(angle)*size.width*.46f,sin(angle)*size.height*.44f)
        }
        onDrawBehind {
            val t = time.value
            val open = (t/.31f).coerceIn(0f,1f)
            val fade = ((.70f-t)/.42f).coerceIn(0f,1f)
            val bloom = (1f-(1f-open).pow(3))*fade
            drawRect(halo, alpha=bloom)
            star(mark, center, size.minDimension*.19f*bloom, -38f*(1f-open)+16f*t, lilac, .58f*fade)
            star(mark, center, size.minDimension*.137f*bloom, 18f*(1f-open)-5f*t, pearl, fade)
            for (i in rays.indices) {
                val u = ((t-.045f-.032f*(i%6))/.79f).coerceIn(0f,1f)
                val f = sin(PI.toFloat()*u).coerceAtLeast(0f)
                val reach = (1f-(1f-u).pow(3))*(.62f+.12f*(i%4))
                val point = center+rays[i]*reach
                val r = size.minDimension*(.013f+.004f*(i%5))*f
                star(mark,point,r,38f*u-17f,palette[i%4],f)
                if (i%3 == 0) star(mark,center+rays[i]*(reach*.79f),r*.48f,-30f*u,pearl,f)
            }
        }
    })
}
