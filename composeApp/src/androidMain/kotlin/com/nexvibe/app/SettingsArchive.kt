package com.nexvibe.app

import com.nexvibe.app.features.player.PictureOptions
import java.io.InputStream
import java.io.ByteArrayOutputStream
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject

// Only allow-listed preferences. Never serialize the shared preference files,
// watch history, PINs, custom URLs, auth/provider credentials or host health.
@Serializable
internal data class SettingsCopy(
    val theme: JsonObject,
    val glass: String?,
    val picture: PictureOptions?,
    val rank: Boolean,
    val meter: Boolean,
    val daily: Boolean,
    val hour: Int,
    val quiet: Boolean,
    val start: Int,
    val end: Int,
)

internal object SettingsArchive {
    private const val LIMIT = 1024 * 1024
    private val magic = "NEXVIBE-SETTINGS-1".toByteArray()
    private val codec = Json { encodeDefaults = true }

    fun read(input: InputStream): ByteArray {
        val result = ByteArrayOutputStream()
        val chunk = ByteArray(8192)
        while (true) {
            val count = input.read(chunk)
            if (count == -1) break
            require(count > 0 && result.size() + count <= LIMIT)
            result.write(chunk,0,count)
        }
        return result.toByteArray()
    }

    private fun cipher(password: CharArray, salt: ByteArray, nonce: ByteArray, mode: Int): Cipher {
        val spec = PBEKeySpec(password,salt,600_000,256)
        try {
            val material = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
            try {
                return Cipher.getInstance("AES/GCM/NoPadding").apply {
                    init(mode,SecretKeySpec(material,"AES"),GCMParameterSpec(128,nonce))
                    updateAAD(magic)
                }
            } finally { material.fill(0) }
        } finally { spec.clearPassword() }
    }

    fun write(copy: SettingsCopy, password: CharArray): ByteArray {
        require(password.size >= 12)
        val random = SecureRandom()
        val salt = ByteArray(16).also { random.nextBytes(it) }
        val nonce = ByteArray(12).also { random.nextBytes(it) }
        val bytes = codec.encodeToString(copy).toByteArray()
        try {
            require(bytes.size <= LIMIT - magic.size - 44)
            return magic + salt + nonce + cipher(password,salt,nonce,Cipher.ENCRYPT_MODE).doFinal(bytes)
        } finally { bytes.fill(0) }
    }

    fun preview(bytes: ByteArray, password: CharArray): SettingsCopy {
        val p = magic.size
        require(bytes.size in (p+45)..LIMIT && bytes.copyOfRange(0,p).contentEquals(magic))
        val decrypt = cipher(password,bytes.copyOfRange(p,p+16),bytes.copyOfRange(p+16,p+28),Cipher.DECRYPT_MODE)
        val plain = decrypt.doFinal(bytes,p+28,bytes.size-p-28)
        try {
            return codec.decodeFromString<SettingsCopy>(plain.decodeToString(throwOnInvalidSequence=true)).also {
                require(it.hour in 6..23 && it.start in 0..23 && it.end in 0..23)
                require(!it.quiet || it.start != it.end)
                require(it.picture == null || it.picture.remember && it.picture == it.picture.normalized())
            }
        } finally { plain.fill(0) }
    }
}
