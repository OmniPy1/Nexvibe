#!/usr/bin/env python3
"""Pull phone heroes up into a Nuvio full-bleed blend and stop the back-nav ghost.

Runs last, after the poster fade overlay and the stability repair. The 4.0.6
phone detail hero is 1.33x the screen width, so the logo, the trailer and the
Play button land in the lower half. Nuvio keeps the art flush with the top and
melts only the lower third into the page. Backing out of a title also
crossfades the whole detail page over Home, which double-exposes both heroes.
"""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: nuvio_hero_blend_overlay.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()


def patch(rel: str, old: str, new: str, label: str) -> None:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Nuvio hero blend missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Nuvio hero blend expected one {label} anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


DETAIL = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
HOME = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
PLAYER = "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
MAIN = "composeApp/src/commonMain/kotlin/com/nexvibe/app/MainAppContent.kt"

# About 530dp on a phone. That pushed the logo, trailer subject and Play button
# into the lower half. ~1.12x (400-500dp) keeps a full-bleed poster and lifts Play.
patch(
    DETAIL,
    """        (maxWidth * 1.33f).coerceIn(420.dp, 760.dp)""",
    """        (maxWidth * 1.12f).coerceIn(400.dp, 500.dp)""",
    "phone detail hero height",
)

# Center-crop on the shorter hero cuts off heads. Pin the art to the top, the
# way Nuvio does, and let the bottom fade eat the rest.
patch(
    DETAIL,
    """                            alignment = backdropFocus.focusedAlignment(
                                if (isTablet) Alignment.TopCenter else Alignment.Center,
                            ),""",
    """                            alignment = backdropFocus.focusedAlignment(Alignment.TopCenter),""",
    "detail artwork top alignment",
)

# The poster overlay replaced the fixed 320dp fade with these animated heights.
# A 320dp melt on a ~440dp hero would swallow the picture.
patch(
    DETAIL,
    """            targetValue = if (trailerVisible) {
                if (isTablet) 248.dp else 208.dp
            } else {
                if (isTablet) 360.dp else 320.dp
            },""",
    """            targetValue = if (trailerVisible) {
                if (isTablet) 200.dp else 156.dp
            } else {
                if (isTablet) 240.dp else 188.dp
            },""",
    "detail hero bottom blend",
)

# Home was allowed to reserve a banner and center-crop it, which slices heads
# off (Bad Day). Phones should use the portrait poster, pinned to the top.
patch(
    HOME,
    """        val bannerFirst = layout.isTablet || maxWidth > layout.heroHeight""",
    """        val bannerFirst = layout.isTablet""",
    "phone home uses the portrait poster",
)

# Safety cap. With Continue Watching on screen the hint already shrinks the
# hero; this only stops a phone with no row underneath from taking 760dp.
patch(
    HOME,
    """private const val MOBILE_HERO_VIEWPORT_RATIO = 0.82f""",
    """private const val MOBILE_HERO_VIEWPORT_RATIO = 0.62f""",
    "home hero viewport ratio",
)
patch(
    HOME,
    """private const val MOBILE_HERO_MAX_HEIGHT_DP = 760f""",
    """private const val MOBILE_HERO_MAX_HEIGHT_DP = 640f""",
    "home hero max height",
)


# Longer home bottom fade so the art melts into the rows instead of cutting.
patch(
    HOME,
    """            bottomFadeHeight = 220.dp,""",
    """            bottomFadeHeight = 300.dp,""",
    "home hero seamless bottom blend",
)

# RESIZE_MODE_ZOOM stays. CENTER also centers vertically, so a 16:9 title card
# loses the top line ("SOUTH PARK", "here's only one place"). Keep the sides
# centered and pin any vertical overflow to the top of the hero.
patch(
    PLAYER,
    """        addView(zoom,LayoutParams(MATCH_PARENT,MATCH_PARENT,Gravity.CENTER))""",
    """        addView(zoom,LayoutParams(MATCH_PARENT,MATCH_PARENT,Gravity.TOP or Gravity.CENTER_HORIZONTAL))""",
    "trailer crop keeps the top of the frame",
)

# Letterbox compensation scales around the center, which slices title cards.
# The detector calls have to stay. Pivot the same scale on the top edge so the
# extra crop comes out of the bottom, under the logo fade.
patch(
    PLAYER,
    """        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            textureView.height / 2f,
        )""",
    """        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            0f,
        )""",
    "trailer letterbox zoom keeps the top of the frame",
)

# Popping a title crossfades Home and the detail page, so Play, the synopsis
# and both heroes show at once. Keep Home solid and fade the detail page off.
patch(
    MAIN,
    """                entry<DetailRoute> { route ->""",
    """                entry<DetailRoute>(
                    metadata = NavDisplay.popTransitionSpec {
                        fadeIn(animationSpec = tween(1)) togetherWith
                            fadeOut(animationSpec = tween(160))
                    },
                ) { route ->""",
    "detail back navigation without a double hero",
)

print("Nuvio hero blend: phone hero sits higher, art is top-pinned, back no longer ghosts Home.")
