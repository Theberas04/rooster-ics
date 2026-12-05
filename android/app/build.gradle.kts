import java.util.Base64

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// versionCode afgeleid van versionName: 1.0.0 → 10000
fun versionNameToCode(name: String): Int {
    val parts = name.split(".").map { it.toIntOrNull() ?: 0 }
    return (parts.getOrElse(0) { 0 } * 10000) +
           (parts.getOrElse(1) { 0 } * 100) +
            parts.getOrElse(2) { 0 }
}

val appVersionName = "1.0.0"
val appVersionCode = versionNameToCode(appVersionName)

android {
    namespace = "nl.werdens.roosterics"
    compileSdk = 34

    defaultConfig {
        applicationId = "nl.werdens.roosterics"
        minSdk = 24
        targetSdk = 34
        versionCode = appVersionCode
        versionName = appVersionName
    }

    signingConfigs {
        create("release") {
            val ksBase64 = System.getenv("ANDROID_KEYSTORE_BASE64") ?: ""
            if (ksBase64.isNotEmpty()) {
                val ksFile = layout.buildDirectory.file("keystore.p12").get().asFile
                ksFile.parentFile.mkdirs()
                if (!ksFile.exists()) {
                    ksFile.writeBytes(Base64.getDecoder().decode(ksBase64))
                }
                storeFile = ksFile
                storePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD") ?: ""
                keyAlias = System.getenv("ANDROID_KEY_ALIAS") ?: ""
                keyPassword = System.getenv("ANDROID_KEY_PASSWORD") ?: ""
                storeType = "PKCS12"
            }
        }
    }

    flavorDimensions += "verdeling"
    productFlavors {
        create("kanaal") {
            dimension = "verdeling"
            buildConfigField("Boolean", "IS_PLAY_STORE", "false")
        }
        create("winkel") {
            dimension = "verdeling"
            buildConfigField("Boolean", "IS_PLAY_STORE", "true")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            val sc = signingConfigs.findByName("release")
            if (sc?.storeFile != null) signingConfig = sc
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.webkit:webkit:1.11.0")
}
