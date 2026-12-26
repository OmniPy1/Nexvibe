package com.nexvibe.app

import com.nexvibe.app.core.deeplink.AppDeepLink
import com.nexvibe.app.core.deeplink.parseAppDeepLink
import kotlin.test.*

class ProfileToolsTest {
    @Test fun overnightDelayCrossesMidnightWithoutChangingOutsideHours() {
        assertEquals(9,quietDelay(22,true,22,7))
        assertEquals(8,quietDelay(23,true,22,7))
        assertEquals(7,quietDelay(0,true,22,7))
        assertEquals(1,quietDelay(6,true,22,7))
        assertEquals(0,quietDelay(7,true,22,7))
        assertEquals(0,quietDelay(21,true,22,7))
        assertEquals(0,quietDelay(23,false,22,7))
    }

    @Test fun allValidSchedulesEndAtTheFirstAllowedHour() {
        for (start in 0..23) for (end in 0..23) for (hour in 0..23) {
            val length = (24+end-start)%24
            val elapsed = (24+hour-start)%24
            assertEquals((length-elapsed).coerceAtLeast(0),quietDelay(hour,true,start,end))
        }
    }

    @Test fun ratingFilterCoversBothLaddersAndRejectsMissingData() {
        for (rating in listOf("G","PG","TV-Y","TV-Y7","TV-Y7-FV","TV-G"," TV-pg ")) {
            assertTrue(allowedRating(rating,true))
        }
        assertFalse(allowedRating("PG-13",true))
        assertTrue(allowedRating("PG-13",false))
        for (rating in listOf(null,"","NR","TV-14","TV-MA","R","NC-17","unknown")) {
            assertFalse(allowedRating(rating,false))
        }
    }

    @Test fun widgetUsesAnActionWithoutViewerMetadata() {
        assertEquals(AppDeepLink.ContinueWatching,parseAppDeepLink("nexvibe://continue"))
        assertEquals(AppDeepLink.Downloads,parseAppDeepLink("nexvibe://downloads"))
    }
}
