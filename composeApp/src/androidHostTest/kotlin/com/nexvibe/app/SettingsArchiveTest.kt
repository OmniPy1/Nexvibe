package com.nexvibe.app

import com.nexvibe.app.features.player.PictureOptions
import kotlinx.serialization.json.JsonObject
import kotlin.test.*

class SettingsArchiveTest {
    @Test fun backupRoundTripAndInvalidFileHandling() {
        val prefs = SettingsCopy(JsonObject(emptyMap()),null,PictureOptions(),true,false,true,9,true,22,7)
        val password = "test fixture only 9367".toCharArray()
        val file = SettingsArchive.write(prefs,password)
        assertEquals(prefs, SettingsArchive.preview(SettingsArchive.read(file.inputStream()),password))
        assertFails { SettingsArchive.preview(file, "wrong fixture value".toCharArray()) }
        assertFails { SettingsArchive.preview(file.copyOf(20),password) }
        assertFails { SettingsArchive.read(ByteArray(1024 * 1024 + 1).inputStream()) }
    }
}
