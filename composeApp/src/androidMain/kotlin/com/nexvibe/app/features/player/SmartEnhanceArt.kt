package com.nexvibe.app.features.player

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.Shader
import android.graphics.Typeface
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.roundToInt
import kotlin.math.sin

/** Three softly rounded four-point stars shared by the toolbar and the title tile. */
internal class EnhancementMark {
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG)
    private val mark = Path().apply {
        fun star(x: Float, y: Float, r: Float) {
            moveTo(x-r*.13f, y-r*.90f)
            quadTo(x,y-r*1.12f,x+r*.13f,y-r*.90f)
            quadTo(x+r*.28f,y-r*.31f,x+r*.88f,y-r*.14f)
            quadTo(x+r*1.12f,y,x+r*.88f,y+r*.14f)
            quadTo(x+r*.28f,y+r*.31f,x+r*.13f,y+r*.90f)
            quadTo(x,y+r*1.12f,x-r*.13f,y+r*.90f)
            quadTo(x-r*.28f,y+r*.31f,x-r*.88f,y+r*.14f)
            quadTo(x-r*1.12f,y,x-r*.88f,y-r*.14f)
            quadTo(x-r*.28f,y-r*.31f,x-r*.13f,y-r*.90f)
            close()
        }
        star(-.16f,0f,.34f)
        star(.32f,-.33f,.17f)
        star(.32f,.33f,.17f)
    }

    fun draw(c: Canvas, x: Float, y: Float, width: Float, color: Int) {
        c.save()
        c.translate(x,y)
        c.scale(width,width)
        ink.color = color
        c.drawPath(mark,ink)
        c.restore()
    }
}

private const val TITLE = "SMART ENHANCE"
private const val SUBTITLE = "IMMERSIVE VISUAL EXPERIENCE"
private fun Float.unit() = coerceIn(0f,1f)
private fun Float.ramp(a: Float, b: Float): Float {
    val x = ((this-a)/(b-a)).unit()
    return x*x*(3f-2f*x)
}
private fun Float.opacity() = (unit()*255f).roundToInt()

/**
 * Reference coordinates are centered in a 400-unit-high landscape viewport.
 * The aperture is a transparent hole in the dimming layer. No video copy,
 * offscreen bitmap, per-frame text layout or full-screen blur is necessary.
 */
internal class SmartEnhanceArt(width: Float, height: Float, private val opening: PictureOpening) {
    private val scale = minOf(height/400f,width/456f).coerceAtLeast(.001f)
    private val w = width/(scale*2f)
    private val h = height/(scale*2f)
    private val reach = hypot(w,h)/.90f
    private val mark = EnhancementMark()
    private val mask = Path().apply { fillType = Path.FillType.EVEN_ODD }
    private val sides = Path()
    private val blades = Path()
    private val dim = Paint(Paint.ANTI_ALIAS_FLAG)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 1.15f
        color = Color.rgb(213,219,255)
    }
    private val edge = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        shader = LinearGradient(-94f,-42f,72f,94f,
            intArrayOf(0xff73ddff.toInt(),0xffbd9bff.toInt(),0xff75dfff.toInt()),
            null,Shader.TileMode.MIRROR)
    }
    private val sector = Path()
    private val bloom = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = LinearGradient(0f,0f,56f,0f,
            intArrayOf(0xa187c5ff.toInt(),0x857cb5ff.toInt(),0x50778dff,
                0x25816cff,0x0a7176fe,0x007776fe),
            floatArrayOf(0f,.05f,.19f,.40f,.72f,1f), Shader.TileMode.MIRROR)
    }
    private val white = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
    private fun glow(a: Int, b: Int) = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(0f,0f,1f,intArrayOf(a,b,b and 0x00ffffff),
            floatArrayOf(0f,.31f,1f),Shader.TileMode.CLAMP)
    }
    private val tileHalo = glow(0x99ffffff.toInt(),0x5ad5e6ff)
    private val flare = glow(0xffffffff.toInt(),0x7380c5ff)
    private val glimmer = glow(0xffc9eaff.toInt(),0x855879ff.toInt())
    private val beam = Paint().apply {
        shader = LinearGradient(0f,0f,91f,0f,intArrayOf(0xffc0faff.toInt(),
            0xdd90e7ff.toInt(),0x8047b3ff.toInt(),0x55585ac0,0x33483e88,0x00483e88),
            floatArrayOf(0f,.016f,.065f,.26f,.56f,1f),Shader.TileMode.MIRROR)
    }
    private fun lettering(label: String, capHeight: Float, bold: Boolean) = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply {
        typeface = Typeface.create("sans-serif", if (bold) Typeface.BOLD else Typeface.NORMAL)
        color = Color.WHITE
        textAlign = Paint.Align.CENTER
        textSize = 100f
        val bounds = Rect()
        getTextBounds("H",0,1,bounds)
        textSize = 100f * capHeight / bounds.height().coerceAtLeast(1)
        letterSpacing = (312f-measureText(label))/(textSize*(label.length-1))
        setShadowLayer(if (bold) 5.5f else 3f,0f,1.8f,0xef000000.toInt())
    }
    private val heading = lettering(TITLE,22.5f,true)
    private val caption = lettering(SUBTITLE,9.3f,false)

    fun draw(c: Canvas, fraction: Float) {
        if (fraction <= 0f || fraction >= 1f) return
        c.save()
        c.scale(scale,scale)
        c.translate(w,h)
        val split = opening == PictureOpening.Beams
        val t = fraction * (if (split) 2f else 2.6f)
        val fade = 1f - t.ramp(if (split) 1.57f else 2.04f, if (split) 2f else 2.60f)
        if (split) lightBeams(c,t,fade) else iris(c,t)
        val entry = t.ramp(.12f,.43f)
        if (entry > 0f) title(c,entry*fade,(1f-entry)*12f)
        c.restore()
    }

    private fun halo(c: Canvas, p: Paint, x: Float, y: Float, rx: Float, ry: Float, alpha: Float) {
        c.save()
        c.translate(x,y)
        c.scale(rx,ry)
        p.alpha = alpha.opacity()
        c.drawCircle(0f,0f,1f,p)
        c.restore()
    }

    private fun title(c: Canvas, a: Float, dy: Float) {
        val y = -17f + dy
        halo(c,tileHalo,-168f,y,66f,66f,a*.63f)
        white.style = Paint.Style.FILL
        white.alpha = (a*.095f).opacity()
        c.drawRoundRect(-198f,y-30f,-138f,y+30f,14f,14f,white)
        white.style = Paint.Style.STROKE
        white.strokeWidth = 1.5f
        white.alpha = (a*.83f).opacity()
        c.drawRoundRect(-198f,y-30f,-138f,y+30f,14f,14f,white)
        mark.draw(c,-168f,y,27f,Color.argb(a.opacity(),255,255,255))
        heading.alpha = a.opacity()
        caption.alpha = (.78f*a).opacity()
        c.drawText(TITLE,40f,y+11f,heading)
        c.drawText(SUBTITLE,0f,41f+dy,caption)
    }

    private fun iris(c: Canvas, t: Float) {
        if (t >= 1.82f) return
        // Accelerate through the measured .085, .245, .646 and 1.12 screen heights.
        val x = (t-.44f).coerceAtLeast(0f)
        val r = 316f*x*x + 90f*t.ramp(1.00f,1.47f) + (reach-440f).coerceAtLeast(0f)*t.ramp(1.47f,1.78f)
        val fade = t.ramp(0f,.17f)*(1f-t.ramp(1.56f,1.82f))
        val angle = (-84f + 29f*t.ramp(.13f,.77f) - 24f*t.ramp(.76f,1.35f))*PI.toFloat()/180f
        val extent = 205f*t.ramp(0f,.28f)
        blades.rewind()
        sides.rewind()
        for (i in 0..6) {
            val theta = angle + i * (2f*PI.toFloat()/7f)
            val u = cos(theta)
            val v = sin(theta)
            val px = u*r
            val py = v*r
            if (i == 0) sides.moveTo(px,py) else sides.lineTo(px,py)
            blades.moveTo(px,py)
            blades.quadTo(px+extent*(.47f*u+.20f*v),py+extent*(.47f*v-.20f*u),
                px+extent*(.95f*u+.30f*v),py+extent*(.95f*v-.30f*u))
        }
        sides.close()
        mask.rewind()
        mask.addRect(-w,-h,w,h,Path.Direction.CW)
        mask.addPath(sides)
        dim.alpha = (.63f*fade).opacity()
        c.drawPath(mask,dim)
        line.alpha = (.23f*fade).opacity()
        c.drawPath(blades,line)
        val light = t.ramp(.40f,.63f)*fade
        if (light <= 0f) return
        halo(c,glimmer,0f,0f,78f,78f,light*(1f-t.ramp(.61f,.97f)))
        // Divide the ring at its corners. Each wedge shades continuously
        // along its normal, without stroke bands or overlapping bright joins.
        val base = r*.9009689f // cos(pi/7)
        val inset = minOf(base,56f)
        val inner = (base-inset)*.4815746f // tan(pi/7)
        val outer = (base+56f)*.4815746f
        sector.rewind()
        sector.moveTo(-inset,-inner)
        sector.lineTo(56f,-outer)
        sector.lineTo(56f,outer)
        sector.lineTo(-inset,inner)
        sector.close()
        bloom.alpha = light.opacity()
        for (i in 0..6) {
            c.save()
            c.rotate(angle*180f/PI.toFloat() + (2*i+1)*180f/7f)
            c.translate(base,0f)
            c.drawPath(sector,bloom)
            c.restore()
        }
        edge.strokeWidth = 2.25f
        edge.alpha = (.94f*light).opacity()
        c.drawPath(sides,edge)
        val glint = angle + .46f
        halo(c,flare,cos(glint)*r*.9f,sin(glint)*r*.9f,22f,22f,light*.61f)
    }

    private fun lightBeams(c: Canvas, t: Float, fade: Float) {
        val radius = w*(.023f*t.ramp(.10f,.43f)+.977f*t.ramp(.57f,1.42f))
        dim.alpha = (.63f*t.ramp(0f,.18f)*fade).opacity()
        c.drawRect(-w,-h,-radius,h,dim)
        c.drawRect(radius,-h,w,h,dim)
        val power = t.ramp(.15f,.59f)*fade
        if (power <= 0f) return
        val y = h*(1.67f*t.ramp(.16f,1.84f)-1f)
        beam.alpha = (.85f*power).opacity()
        for (i in 0..1) {
            c.save()
            c.translate(if (i == 0) -radius else radius,0f)
            c.drawRect(-91f,-h,91f,h,beam)
            halo(c,glimmer,0f,y,100f,12f,power*.43f)
            halo(c,flare,0f,y,60f,3.5f,power*.77f)
            halo(c,flare,0f,y,14f,16f,power*.95f)
            c.restore()
        }
    }
}
