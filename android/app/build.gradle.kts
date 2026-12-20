plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.z906.remote"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.z906.remote"
        minSdk = 29
        targetSdk = 34
        versionCode = 10
        versionName = "1.4.3"
    }

    // One fixed key for every build (local and CI), so a new APK always installs
    // over the previous one. Private, sideloaded app: the key lives in the repo.
    signingConfigs {
        create("z906") {
            storeFile = rootProject.file("keystore/z906-remote.jks")
            storePassword = "z906remote"
            keyAlias = "z906"
            keyPassword = "z906remote"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("z906")
        }
        debug {
            signingConfig = signingConfigs.getByName("z906")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    lint {
        // Sideloaded app: don't fail release builds on Play Store policy checks
        // (e.g. the target SDK version requirement).
        checkReleaseBuilds = false
        abortOnError = false
    }
}

// No libraries: the app only uses Android platform APIs.
