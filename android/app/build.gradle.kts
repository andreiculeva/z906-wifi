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
        versionCode = 4
        versionName = "1.2.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            // Signed with the debug key so the APK installs without extra setup.
            signingConfig = signingConfigs.getByName("debug")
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
