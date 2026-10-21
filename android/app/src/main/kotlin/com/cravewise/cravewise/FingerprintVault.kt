package com.cravewise.cravewise

import android.app.Activity
import android.app.AlertDialog
import android.app.KeyguardManager
import android.content.Context
import android.hardware.fingerprint.FingerprintManager
import android.os.Build
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import android.view.WindowManager
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.spec.MGF1ParameterSpec
import java.security.spec.X509EncodedKeySpec
import javax.crypto.Cipher
import javax.crypto.spec.OAEPParameterSpec
import javax.crypto.spec.PSource

/**
 * Deliberately uses the deprecated, modality-specific API. BiometricPrompt and
 * local_auth cannot promise fingerprint-only authentication. Unsupported devices
 * fail closed to password login; neither face nor the device PIN is substituted.
 */
@Suppress("DEPRECATION")
class FingerprintVault(private val activity: Activity) {
    private val alias = "cravewise.fingerprint.session.v1"
    private val prefs = activity.getSharedPreferences("fingerprint_session", Context.MODE_PRIVATE)
    private val keys get() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    private val fingerprints get() = activity.getSystemService(FingerprintManager::class.java)
    private var pending: MethodChannel.Result? = null
    private var cancellation: CancellationSignal? = null
    private var dialog: AlertDialog? = null
    private val handler = Handler(Looper.getMainLooper())
    private val timeout = Runnable { cancel() }
    private val oaep = OAEPParameterSpec("SHA-256", "MGF1", MGF1ParameterSpec.SHA1, PSource.PSpecified.DEFAULT)

    fun handle(call: MethodCall, result: MethodChannel.Result) {
        try {
            when (call.method) {
                "supported" -> result.success(supported())
                "enabled" -> result.success(prefs.contains("ciphertext"))
                "enable" -> {
                    check(supported())
                    val token = checkedToken(call)
                    clear()
                    val builder = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_DECRYPT)
                        .setKeySize(2048)
                        .setDigests(KeyProperties.DIGEST_SHA256)
                        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_RSA_OAEP)
                        .setUserAuthenticationRequired(true)
                        .setUserAuthenticationValidityDurationSeconds(-1)
                    if (Build.VERSION.SDK_INT >= 24) builder.setInvalidatedByBiometricEnrollment(true)
                    KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_RSA, "AndroidKeyStore")
                        .apply { initialize(builder.build()) }.generateKeyPair()
                    // Prove that a fingerprint can authorize this key before opting in.
                    authenticate(encrypt(token), result) {
                        check(prefs.edit().putString("ciphertext", encrypt(token)).commit())
                        true
                    }
                }
                "write" -> {
                    check(prefs.contains("ciphertext"))
                    // Public-key encryption does not need another fingerprint after
                    // each server rotation. Only decryption releases a saved token.
                    check(prefs.edit().putString("ciphertext", encrypt(checkedToken(call))).commit())
                    result.success(null)
                }
                "unlock" -> {
                    check(supported())
                    val encrypted = prefs.getString("ciphertext", null) ?: error("No saved session")
                    authenticate(encrypted, result) { bytes -> String(bytes, Charsets.UTF_8) }
                }
                "clear" -> { cancel(); clear(); result.success(null) }
                else -> result.notImplemented()
            }
        } catch (_: Exception) {
            // Key invalidation, missing enrollment, hardware/crypto failure: password.
            result.error("fingerprint_unavailable", "Fingerprint unlock is unavailable. Sign in with your password.", null)
        }
    }

    private fun supported(): Boolean = try {
        activity.getSystemService(KeyguardManager::class.java).isDeviceSecure &&
            fingerprints?.isHardwareDetected == true && fingerprints?.hasEnrolledFingerprints() == true
    } catch (_: Exception) { false }

    private fun checkedToken(call: MethodCall): String {
        val token = call.argument<String>("token") ?: error("Missing token")
        check(token.length in 32..128 && token.matches(Regex("[A-Za-z0-9_-]+")))
        return token
    }

    private fun encrypt(token: String): String {
        val publicKey = KeyFactory.getInstance("RSA").generatePublic(
            X509EncodedKeySpec(keys.getCertificate(alias).publicKey.encoded)
        )
        val cipher = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding")
        cipher.init(Cipher.ENCRYPT_MODE, publicKey, oaep)
        return Base64.encodeToString(cipher.doFinal(token.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
    }

    private fun authenticate(encrypted: String, result: MethodChannel.Result, success: (ByteArray) -> Any) {
        check(pending == null)
        val cipher = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding")
        cipher.init(Cipher.DECRYPT_MODE, keys.getKey(alias, null), oaep)
        pending = result
        cancellation = CancellationSignal()
        dialog = AlertDialog.Builder(activity)
            .setTitle("Unlock with your fingerprint")
            .setMessage("Touch your fingerprint sensor. You can cancel and sign in with your CraveWise password.")
            .setNegativeButton("Cancel") { _, _ -> cancel() }
            .setOnCancelListener { cancel() }
            .create().apply {
                window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                show()
            }
        handler.postDelayed(timeout, 30_000)
        try {
            fingerprints!!.authenticate(FingerprintManager.CryptoObject(cipher), cancellation, 0,
                object : FingerprintManager.AuthenticationCallback() {
                    override fun onAuthenticationSucceeded(auth: FingerprintManager.AuthenticationResult) {
                        val target = pending ?: return
                        try {
                            val bytes = auth.cryptoObject!!.cipher!!.doFinal(Base64.decode(encrypted, Base64.NO_WRAP))
                            val value = success(bytes)
                            bytes.fill(0)
                            finish()
                            target.success(value)
                        } catch (_: Exception) {
                            finish()
                            target.error("fingerprint_invalid", "Saved session could not be unlocked. Use your password.", null)
                        }
                    }
                    override fun onAuthenticationFailed() {
                        dialog?.setMessage("Fingerprint not recognized. Try again or cancel to use your password.")
                    }
                    override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                        cancel()
                    }
                }, handler)
        } catch (_: Exception) {
            cancel()
        }
    }

    private fun finish() {
        pending = null
        handler.removeCallbacks(timeout)
        cancellation?.cancel()
        cancellation = null
        dialog?.dismiss()
        dialog = null
    }

    fun cancel() {
        val target = pending
        finish()
        target?.error("fingerprint_cancelled", "Fingerprint unlock cancelled. You can use your password.", null)
    }

    private fun clear() {
        check(prefs.edit().clear().commit())
        try {
            if (keys.containsAlias(alias)) keys.deleteEntry(alias)
        } catch (_: Exception) {
            // Ciphertext removal is mandatory. An orphaned key must not prevent
            // password fallback or logout when the keystore is unavailable.
        }
    }
}
