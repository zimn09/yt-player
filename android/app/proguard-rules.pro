# Vlastni tridy (serializace JSON, stav aplikace)
-keepattributes *Annotation*, InnerClasses, EnclosingMethod
-keep class com.ytplayer.app.** { *; }

# NewPipe extractor pouziva reflexi a Rhino
-keep class org.schabi.newpipe.extractor.** { *; }
-keep class org.mozilla.javascript.** { *; }
-dontwarn org.mozilla.javascript.**
