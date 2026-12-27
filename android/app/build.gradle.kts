import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The signing key stays on the laptop (android/keystore/, not on GitHub).
val signing = Properties().apply {
    val f = rootProject.file("keystore/signing.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "app.drift"
    compileSdk = 35
    defaultConfig {
        applicationId = "app.drift"
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }
    // The dashboard and the rules are the same files the laptop uses.
    sourceSets.getByName("main") { assets.srcDir("../../web") }
    androidResources { ignoreAssetsPattern = "demo.json" }
    if (signing.containsKey("password")) {
        signingConfigs.create("release") {
            storeFile = rootProject.file("keystore/drift.jks")
            storePassword = signing.getProperty("password")
            keyAlias = "drift"
            keyPassword = signing.getProperty("password")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("release")
        }
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    // Scans the pairing code with Google's own scanner screen, so Drift needs no camera permission.
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
}
