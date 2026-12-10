# R8 shrinks and renames the release build. Libraries such as kotlinx.serialization, Ktor, Koin, ML Kit and
# media3 bring their own rules; what follows is only for code that is reached by name from native code.

# sherpa-onnx (offline voices and speech recognition): its C++ reads and fills these classes' fields by name.
-keep class com.k2fsa.sherpa.onnx.** { *; }

# Bytedeco (Tesseract and Leptonica for photo import): JavaCPP's loader and the native code use the Java names.
-keep class org.bytedeco.** { *; }
-dontwarn org.bytedeco.**

# PDFBox decodes JPEG 2000 images only through an optional library the app does not include.
-dontwarn com.gemalto.jp2.**

# ML Kit (on-device translation, text recognition) finds its components through the manifest and builds them
# by reflection; without their no-argument constructors its translator is never created and the app cannot start.
-keep class * implements com.google.firebase.components.ComponentRegistrar { <init>(); }
