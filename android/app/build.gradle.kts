import java.util.Properties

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
