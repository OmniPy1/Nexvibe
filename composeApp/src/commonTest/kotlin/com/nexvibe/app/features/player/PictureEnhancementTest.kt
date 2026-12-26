package com.nexvibe.app.features.player

import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class PictureEnhancementTest {
    private val budget = PictureBudget(1440,false,512,false,false,false,false,false)
    private val settings = PictureOptions()

    @Test fun settingsRoundTripAndBounds() {
        val custom = settings.copy(mode=PictureMode.Custom,automatic=true,target=2160,denoise=48,shadows=16,
            contrast=-8,color=19,opening=PictureOpening.Beams,animationSpeed=125,sparkle=false)
        assertEquals(custom, Json.decodeFromString<PictureOptions>(Json.encodeToString(custom)).normalized())
        val invalid = custom.copy(strength=-2,detail=900,animationSpeed=-1,target=17).normalized()
        assertEquals(1, invalid.strength)
        assertEquals(100, invalid.detail)
        assertEquals(50, invalid.animationSpeed)
        assertEquals(0, invalid.target)
        assertFalse(settings.automatic)
    }

    @Test fun matchOpeningSequenceAndTiming() {
        val alt = settings.opening
        assertEquals(PictureOpening.Iris,alt.forActivation(1))
        assertEquals(PictureOpening.Beams,alt.forActivation(2))
        assertEquals(PictureOpening.Iris,alt.forActivation(3))
        assertEquals(PictureOpening.Beams,PictureOpening.Beams.forActivation(1))
        assertEquals(2600,alt.forActivation(1).durationMs(settings.animationSpeed))
        assertEquals(2000,alt.forActivation(2).durationMs(settings.animationSpeed))
        assertEquals(1300,PictureOpening.Iris.durationMs(200))
        assertEquals(4000,PictureOpening.Beams.durationMs(50))
    }

    @Test fun targetsPreserveSizeAndOrientation() {
        assertEquals(FrameSize(1920,1080), pictureSize(1280,720,1080,4096))
        assertEquals(FrameSize(1440,2560), pictureSize(720,1280,1440,4096))
        assertEquals(FrameSize(3840,2160), pictureSize(1920,1080,2160,4096))
        assertEquals(FrameSize(3840,2160), pictureSize(3840,2160,1080,4096))
        assertEquals(FrameSize(2048,1152), pictureSize(1280,720,2160,2048))
        assertEquals(FrameSize(960,540), pictureSize(320,180,2160,4096))
    }

    @Test fun safetyAndAdaptiveLimits() {
        assertEquals(1440,budget.target(settings))
        assertEquals(1080,budget.copy(slow=true).target(settings))
        assertEquals(720,budget.copy(lowRam=true).target(settings))
        assertEquals(2160,budget.copy(slow=true).target(settings.copy(adaptive=false,target=2160)))
        assertEquals("Cooling down",budget.copy(throttled=true).restriction(settings.copy(protect=false)))
        assertEquals("Battery Saver",budget.copy(powerSaver=true).restriction(settings))
        assertNull(budget.copy(lowBattery=true).restriction(settings.copy(protect=false)))
        assertNull(budget.restriction(settings))
    }

    @Test fun autoAdjustsAndCustomRemainsExact() {
        assertTrue(settings.tuned(480).denoise > settings.tuned(1080).denoise)
        val custom = settings.copy(mode=PictureMode.Custom,detail=96,denoise=1)
        assertEquals(custom,custom.tuned(480))
        assertEquals(custom,custom.tuned(2160))
    }
}
