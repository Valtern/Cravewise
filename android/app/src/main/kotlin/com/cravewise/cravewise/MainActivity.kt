package com.cravewise.cravewise

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import android.content.ComponentCallbacks2
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import dev.cravewise.recipeqa.RecipeAssistant
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.Executors

class MainActivity : FlutterActivity() {
    private val updateExecutor = Executors.newSingleThreadExecutor()
    private val fingerprintVault by lazy { FingerprintVault(this) }
    private var recipeAssistant: RecipeAssistant? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        recipeAssistant = RecipeAssistant(this, flutterEngine.dartExecutor.binaryMessenger)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "com.cravewise.cravewise/fingerprint")
            .setMethodCallHandler(fingerprintVault::handle)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "com.cravewise.cravewise/updates")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "installedApp" -> {
                        val info = packageManager.getPackageInfo(packageName, 0)
                        result.success(mapOf("version" to info.versionName, "versionCode" to versionCode(info)))
                    }
                    "downloadPath" -> {
                        val directory = File(cacheDir, "updates")
                        if (!directory.isDirectory && !directory.mkdirs()) {
                            result.error("cache", "Update cache is unavailable.", null)
                        } else result.success(File(directory, "update.apk").absolutePath)
                    }
                    "install" -> {
                        val path = call.argument<String>("path")
                        val expectedVersion = call.argument<Number>("versionCode")?.toLong()
                        val expectedHash = call.argument<String>("sha256")
                        updateExecutor.execute {
                            try {
                                val apk = File(path ?: "").canonicalFile
                                check(apk == File(cacheDir, "updates/update.apk").canonicalFile && apk.isFile)
                                check(expectedHash != null && expectedHash.matches(Regex("[a-f0-9]{64}")))
                                check(sha256(apk) == expectedHash)
                                val flags = if (Build.VERSION.SDK_INT >= 28) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
                                val archive = packageManager.getPackageArchiveInfo(apk.path, flags)
                                    ?: error("Invalid APK")
                                val installed = packageManager.getPackageInfo(packageName, flags)
                                check(archive.packageName == packageName)
                                check(versionCode(archive) == expectedVersion && versionCode(archive) > versionCode(installed))
                                check(signers(archive).isNotEmpty() && signers(archive) == signers(installed))
                                runOnUiThread {
                                    try {
                                        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
                                            startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
                                            result.success(false)
                                        } else {
                                            val uri = FileProvider.getUriForFile(this, "$packageName.update-files", apk)
                                            startActivity(Intent(Intent.ACTION_VIEW).apply {
                                                setDataAndType(uri, "application/vnd.android.package-archive")
                                                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                                            })
                                            result.success(true)
                                        }
                                    } catch (_: Exception) {
                                        result.error("installer", "Android could not open the installer.", null)
                                    }
                                }
                            } catch (_: Exception) {
                                // Reject incompatible or changed files, including a checksum race after download.
                                File(cacheDir, "updates/update.apk").delete()
                                runOnUiThread { result.error("verification", "The update is invalid or incompatible.", null) }
                            }
                        }
                    }
                    else -> result.notImplemented()
                }
            }
    }

    @Deprecated("Called by Android for the local review file picker")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        recipeAssistant?.onActivityResult(requestCode, resultCode, data)
    }

    override fun cleanUpFlutterEngine(flutterEngine: FlutterEngine) {
        recipeAssistant?.dispose()
        recipeAssistant = null
        super.cleanUpFlutterEngine(flutterEngine)
    }

    @Suppress("DEPRECATION")
    private fun versionCode(info: PackageInfo): Long =
        if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()

    @Suppress("DEPRECATION")
    private fun signers(info: PackageInfo): Set<String> {
        val signatures = if (Build.VERSION.SDK_INT >= 28) info.signingInfo?.apkContentsSigners else info.signatures
        return signatures?.map { MessageDigest.getInstance("SHA-256").digest(it.toByteArray()).joinToString("") { b -> "%02x".format(b) } }?.toSet() ?: emptySet()
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(8192)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    override fun onResume() {
        super.onResume()
        recipeAssistant?.resume()
    }

    override fun onPause() {
        recipeAssistant?.pause()
        fingerprintVault.cancel()
        super.onPause()
    }

    @Suppress("DEPRECATION")
    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) recipeAssistant?.trimMemory()
    }

    override fun onDestroy() {
        fingerprintVault.cancel()
        updateExecutor.shutdown()
        super.onDestroy()
    }
}
