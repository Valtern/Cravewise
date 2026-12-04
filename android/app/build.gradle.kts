import java.util.Properties
import java.security.MessageDigest
import javax.inject.Inject
import org.gradle.api.file.ArchiveOperations
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileSystemOperations
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val signingFile = providers.environmentVariable("CRAVEWISE_SIGNING_PROPERTIES")
    .map { file(it) }
    .getOrElse(rootProject.file("../../Secrets/CraveWise/signing.properties"))
val releaseKeys = Properties()
if (signingFile.isFile) signingFile.inputStream().use { releaseKeys.load(it) }
val hasReleaseKeys = listOf("storeFile", "storePassword", "keyAlias", "keyPassword")
    .all { !releaseKeys.getProperty(it).isNullOrBlank() }
if (gradle.startParameter.taskNames.any { it.contains("release", ignoreCase = true) } && !hasReleaseKeys) {
    throw GradleException("CraveWise release signing is missing. Set CRAVEWISE_SIGNING_PROPERTIES to your private signing.properties file.")
}

abstract class PrepareRecipeRuntime @Inject constructor(
    private val archives: ArchiveOperations,
    private val files: FileSystemOperations,
) : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val sharedJava: ConfigurableFileCollection

    @get:InputFile @get:PathSensitive(PathSensitivity.NONE)
    abstract val generator: RegularFileProperty

    @get:InputFile @get:PathSensitive(PathSensitivity.NONE)
    abstract val runtimeArchive: RegularFileProperty

    @get:InputFile @get:PathSensitive(PathSensitivity.NONE)
    abstract val pinsFile: RegularFileProperty

    @get:OutputDirectory abstract val javaOutput: DirectoryProperty
    @get:OutputDirectory abstract val jniOutput: DirectoryProperty

    private fun sha256(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

    @TaskAction
    fun prepare() {
        val pins = Properties().apply { pinsFile.get().asFile.inputStream().use { load(it) } }
        val zip = runtimeArchive.get().asFile
        check(sha256(zip.readBytes()) == pins.getProperty("archive.sha256")) { "Recipe runtime archive checksum differs from its pin." }
        check(sha256(generator.get().asFile.readText().replace("\r\n", "\n").toByteArray()) == pins.getProperty("generate.sha256")) {
            "generate.cpp changed. Rebuild the Android recipe runtime using android/app/recipe-runtime/README.md."
        }
        files.sync {
            from(sharedJava)
            into(javaOutput.dir("dev/cravewise/recipeqa"))
        }
        files.sync {
            from(archives.zipTree(zip))
            into(jniOutput)
        }
    }
}

androidComponents {
    onVariants { variant ->
        val shared = rootProject.layout.projectDirectory.dir("../backend/research/phase3a")
        val prebuilt = layout.projectDirectory.dir("recipe-runtime")
        val prepare = tasks.register<PrepareRecipeRuntime>("prepare${variant.name.replaceFirstChar { it.uppercaseChar() }}RecipeRuntime") {
            sharedJava.from(listOf("RecipeChat", "RecipeAnswer", "RecipePassages", "LocalModel", "ModelFiles").map { shared.file("$it.java") })
            generator.set(shared.file("generate.cpp"))
            runtimeArchive.set(prebuilt.file("arm64.zip"))
            pinsFile.set(prebuilt.file("pins.properties"))
        }
        variant.sources.java?.addGeneratedSourceDirectory(prepare, PrepareRecipeRuntime::javaOutput)
        variant.sources.jniLibs?.addGeneratedSourceDirectory(prepare, PrepareRecipeRuntime::jniOutput)
    }
}

android {
    namespace = "com.cravewise.cravewise"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    kotlinOptions {
        jvmTarget = JavaVersion.VERSION_11.toString()
    }

    packaging.jniLibs {
        // The validated PIE and CPU backends must be executable from Android's installed lib directory.
        useLegacyPackaging = true
        keepDebugSymbols += listOf("**/libcwanswer.so", "**/libllama.so", "**/libggml*.so")
    }

    defaultConfig {
        manifestPlaceholders["appLabel"] = "CraveWise"
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.cravewise.cravewise"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion // Secure auth storage requires Android 6.0+.
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (hasReleaseKeys) {
            create("cravewiseRelease") {
                storeFile = file(releaseKeys.getProperty("storeFile"))
                storePassword = releaseKeys.getProperty("storePassword")
                keyAlias = releaseKeys.getProperty("keyAlias")
                keyPassword = releaseKeys.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            // Isolate test credentials and local backend settings from the installed release.
            applicationIdSuffix = ".authdebug"
            manifestPlaceholders["appLabel"] = "CraveWise auth test"
        }
        release {
            signingConfig = signingConfigs.findByName("cravewiseRelease")
        }
    }
}

flutter {
    source = "../.."
}
