import org.jetbrains.compose.desktop.application.dsl.TargetFormat
import org.jetbrains.compose.desktop.application.tasks.AbstractJPackageTask

plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
}

dependencies {
    implementation(projects.shared)
    // The `idiomiko` command, packaged as a second launcher of the app's own jars.
    implementation(projects.cli)
    implementation(compose.desktop.currentOs)
    implementation(libs.kotlinx.coroutines.swing)
    implementation(libs.filekit.dialogs.compose)
    implementation(libs.kermit)
}

// macOS installers need MAJOR.MINOR.PATCH with a major version of at least 1, so tags below
// 1.0.0 are packaged as 1.0.0 with the real version kept in the file name by the release workflow.
val desktopVersion = providers.gradleProperty("releaseVersion")
    .map { if (Regex("[1-9]\\d*\\.\\d+\\.\\d+").matches(it)) it else "1.0.0" }
    .orElse("1.0.0")

// Windows, Debian and RPM installers accept versions from 0.0.0 up, so they keep the real version and each release upgrades the last.
val installerVersion = providers.gradleProperty("releaseVersion")
    .map { if (Regex("\\d+\\.\\d+\\.\\d+").matches(it)) it else "1.0.0" }
    .orElse("1.0.0")

// A run from the sources names the release it was built after and how far past it, as `git describe` does.
val sourceVersionArgs = if (providers.gradleProperty("releaseVersion").isPresent) emptyList() else runCatching {
    providers.exec { commandLine("git", "describe", "--tags", "--always"); isIgnoreExitValue = true }
        .standardOutput.asText.get().trim().removePrefix("v")
}.getOrNull()?.takeIf { it.isNotEmpty() }?.let { listOf("-Didiomiko.sourceVersion=$it") }.orEmpty()

// -Xdock is a macOS launcher option; the JVM on other systems refuses to start with it.
val isMacHost = System.getProperty("os.name").lowercase().contains("mac")
val dockNameArgs = if (isMacHost) listOf("-Xdock:name=Idiomiko", "-Didiomiko.dockNamed=true") else emptyList()

// Videos play in the Chromium that JetBrains Runtime's JCEF builds carry. It lies beside the JDK's modules, where jlink
// cannot take it from, so given one (-Pidiomiko.jbr or IDIOMIKO_JBR: the folder its archive unpacks to) the app runs on it and
// is packaged with all of it as its runtime. Without one, the app watches videos in the browser.
val jbr: File? = providers.gradleProperty("idiomiko.jbr").orElse(providers.environmentVariable("IDIOMIKO_JBR")).orNull
    ?.let { file(it) }
    ?.also { require(it.resolve("Contents/Home/release").isFile || it.resolve("release").isFile) { "$it is not a Java runtime" } }
val jbrJava: File? = jbr?.let { home -> listOf("Contents/Home/bin/java", "bin/java", "bin/java.exe").map(home::resolve).firstOrNull { it.isFile } }

// Android Studio injects Compose Hot Reload's `hotRun` task; give that JVM the Dock name too.
tasks.matching { it.name == "hotRun" }.configureEach {
    (this as? JavaExec)?.apply {
        jvmArgs(dockNameArgs + sourceVersionArgs)
        jbrJava?.let { setExecutable(it.absolutePath) }
    }
}

compose.desktop {
    application {
        mainClass = "com.idiomiko.desktop.MainKt"
        // Names the process in the macOS Dock during development runs; packaged apps use the bundle name.
        jvmArgs += dockNameArgs + sourceVersionArgs
        // The release's own version, which the app's updates compare (the installers' may be 1.0.0, see above);
        // a run from the sources has none and is never offered an update.
        installerVersion.orNull?.takeIf { providers.gradleProperty("releaseVersion").isPresent }?.let { jvmArgs += "-Didiomiko.version=$it" }

        nativeDistributions {
            targetFormats(TargetFormat.Dmg, TargetFormat.Msi, TargetFormat.Deb, TargetFormat.Rpm)
            packageName = "Idiomiko"
            packageVersion = desktopVersion.get()
            // The bundled runtime only has the JDK modules listed here; without java.sql the database cannot open.
            // `./gradlew :desktopApp:suggestRuntimeModules` lists what the dependencies need.
            // jdk.httpserver takes Google's answer when signing in with Google.
            modules("java.instrument", "java.management", "java.net.http", "java.prefs", "java.sql", "jdk.httpserver", "jdk.security.auth", "jdk.unsupported")
            vendor = "Idiomiko"
            description = "Read foreign-language texts and learn their words"
            macOS {
                iconFile.set(project.file("icons/Idiomiko.icns"))
                // Without it macOS gives the app silence in place of the microphone, which speaking practice listens to.
                infoPlist {
                    extraKeysRawXml = """
                        <key>NSMicrophoneUsageDescription</key>
                        <string>Idiomiko listens to your answers when you practise speaking.</string>
                    """.trimIndent()
                }
            }
            windows {
                iconFile.set(project.file("icons/Idiomiko.ico"))
                msiPackageVersion = installerVersion.get()
                // Kept for good: Windows replaces an installed version only when the new MSI has the same upgrade code.
                upgradeUuid = "f8e8f40e-d1ad-4d01-ae94-eb98d11cfe66"
                perUserInstall = true
                menu = true
                menuGroup = "Idiomiko"
                shortcut = true
                dirChooser = true
            }
            linux {
                iconFile.set(project.file("icons/Idiomiko.png"))
                // Debian and RPM package names are lower case; the installed app keeps its display name.
                packageName = "idiomiko"
                debPackageVersion = installerVersion.get()
                rpmPackageVersion = installerVersion.get()
                appCategory = "Education"
                menuGroup = "Education"
                shortcut = true
            }
        }
    }
}

// The app loads classes lazily from the modules' build/libs jars, and Gradle rewrites those in place, so any build
// while it was open broke the next screen it drew with NoClassDefFoundError. Runs start from a private copy instead;
// replacing the copy only unlinks the old files, which an app that is still open keeps reading.
tasks.withType<JavaExec>().matching { it.name == "run" }.configureEach {
    val projectRoot = rootDir.absolutePath + File.separator
    val copies = layout.buildDirectory.dir("run-classpath").get().asFile
    val fileCollections = objects
    doFirst {
        copies.deleteRecursively()
        copies.mkdirs()
        classpath = fileCollections.fileCollection().from(classpath.files.mapIndexed { i, file ->
            if (!file.isFile || !file.absolutePath.startsWith(projectRoot)) file
            else copies.resolve("$i-${file.name}").also { file.copyTo(it) }
        })
    }
}

// The Compose plugin gives the run task its own Java when it registers the task, which happens after this file is read.
// A toolchain launcher and an executable may not disagree, so the launcher goes.
jbrJava?.let { java ->
    afterEvaluate {
        tasks.named<JavaExec>("run").configure {
            javaLauncher.set(null as JavaLauncher?)
            setExecutable(java.absolutePath)
        }
    }
}

// The installed app carries a second launcher, `idiomiko-cli` (the app's own is `Idiomiko`, the same name to
// macOS and Windows), that runs the command line of :cli on the app's own
// runtime and jars: a console program on Windows, and headless so macOS shows no Dock icon for it.
// The app puts it on the PATH the first time it runs (CommandLineSetup).
val cliLauncherProperties = layout.buildDirectory.file("cli-launcher/idiomiko-cli.properties")
val writeCliLauncherProperties by tasks.registering {
    val target = cliLauncherProperties
    val windowsIcon = project.file("icons/Idiomiko.ico").absolutePath.replace("\\", "/")
    outputs.file(target)
    doLast {
        target.get().asFile.apply {
            parentFile.mkdirs()
            writeText(
                listOf(
                    "main-class=com.idiomiko.cli.MainKt",
                    "java-options=-Djava.awt.headless=true",
                    "win-console=true",
                    "win-menu=false",
                    "win-shortcut=false",
                    "linux-shortcut=false",
                ).plus(if (System.getProperty("os.name").lowercase().contains("win")) listOf("icon=$windowsIcon") else emptyList())
                    .joinToString("\n", postfix = "\n"),
            )
        }
    }
}
// Only the app image is made with jpackage's own inputs; the installers are packed from that image.
tasks.withType<AbstractJPackageTask>().matching { it.name.startsWith("create") && it.name.endsWith("Distributable") }.configureEach {
    dependsOn(writeCliLauncherProperties)
    freeArgs.addAll("--add-launcher", "idiomiko-cli=${cliLauncherProperties.get().asFile.absolutePath}")
}
// The given JetBrains Runtime replaces the one jlink makes, Chromium and all (see `jbr` above).
afterEvaluate {
    if (jbr != null) {
        tasks.withType<AbstractJPackageTask>().matching { it.name.startsWith("create") && it.name.endsWith("Distributable") }.configureEach {
            runtimeImage.set(jbr)
            // jpackage takes only Contents/Home of a macOS runtime, and Chromium lies in Contents/Frameworks beside it.
            val frameworks = jbr.resolve("Contents/Frameworks")
            val images = destinationDir
            doLast {
                if (!frameworks.isDirectory) return@doLast
                val app = images.get().asFile.listFiles().orEmpty().single { it.name.endsWith(".app") }
                val runtime = app.resolve("Contents/runtime")
                fun run(vararg command: String) = check(ProcessBuilder(*command).inheritIO().start().waitFor() == 0) { "${command.first()} failed" }
                run("ditto", frameworks.absolutePath, runtime.resolve("Contents/Frameworks").absolutePath)
                // The runtime and the app were sealed without it; Chromium's own parts keep JetBrains' signatures.
                run("codesign", "--force", "--sign", "-", runtime.absolutePath)
                run("codesign", "--force", "--sign", "-", app.absolutePath)
            }
        }
    }
    // Given a Developer ID (release builds on CI), the app is signed with it for Apple's notarization, inside out
    // (macos/sign-app.sh); otherwise it keeps the ad-hoc seal above.
    val macSignIdentity = providers.environmentVariable("IDIOMIKO_MAC_SIGN_IDENTITY").orNull
    if (isMacHost && !macSignIdentity.isNullOrBlank()) {
        val signScript = project.file("macos/sign-app.sh")
        val keychain = providers.environmentVariable("IDIOMIKO_MAC_KEYCHAIN").orNull.orEmpty()
        tasks.withType<AbstractJPackageTask>().matching { it.name.startsWith("create") && it.name.endsWith("Distributable") }.configureEach {
            val images = destinationDir
            // An image built unsigned (or by another identity) is not up to date for this one.
            inputs.property("macSignIdentity", macSignIdentity)
            inputs.file(signScript)
            doLast {
                val app = images.get().asFile.listFiles().orEmpty().single { it.name.endsWith(".app") }
                val command = listOf("bash", signScript.absolutePath, app.absolutePath, macSignIdentity, keychain)
                check(ProcessBuilder(command).inheritIO().start().waitFor() == 0) { "Signing ${app.name} failed" }
            }
        }
    }
}
