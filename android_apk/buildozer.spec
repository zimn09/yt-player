[app]
title = YTPlayer
package.name = YTPlayer
package.domain = org.YTPlayer
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,qml,js
version = 0.1
requirements = python3,shiboken6,PySide6
orientation = portrait
osx.kivy_version = 2.2.0
fullscreen = 0
android.archs = arm64-v8a
android.allow_backup = True
ios.kivy_ios_url = https://github.com/kivy/kivy-ios
ios.kivy_ios_branch = master
ios.ios_deploy_url = https://github.com/phonegap/ios-deploy
ios.ios_deploy_branch = 1.12.2
ios.codesign.allowed = false
android.ndk_path = /home/roman/Android/sdk/ndk/28.2.13676358
android.sdk_path = /home/roman/Android/sdk
android.api = 35
android.build_tools = 35.0.0
android.skip_update = True
android.accept_sdk_license = True
android.minapi = 28
android.ndk_api = 28
android.no-byte-compile-python = True
p4a.bootstrap = qt
p4a.local_recipes = /home/roman/projects/python/android_apk/deployment/recipes
p4a.branch = master
p4a.commit = 58d21141f17c889bf8585f5665921d72028f8831
android.permissions = 
android.add_jars = /home/roman/projects/python/android_apk/deployment/jar/PySide6/jar/Qt6AndroidBindings.jar,/home/roman/projects/python/android_apk/deployment/jar/PySide6/jar/Qt6Android.jar,/home/roman/projects/python/android_apk/deployment/jar/PySide6/jar/Qt6AndroidNetworkInformationBackend.jar,/home/roman/projects/python/android_apk/deployment/jar/PySide6/jar/Qt6AndroidNetwork.jar,/home/roman/projects/python/android_apk/deployment/jar/PySide6/jar/Qt6AndroidMultimedia.jar
p4a.extra_args = --qt-libs=Core,Gui,Concurrent,Network,Multimedia,Widgets --load-local-libs=plugins_platforms_qtforandroid,plugins_multimedia_androidmediaplugin,Qt6FFmpegStub-crypto,Qt6FFmpegStub-ssl,plugins_multimedia_ffmpegmediaplugin --init-classes=
icon.filename = /home/roman/android-build/venv/lib/python3.14/site-packages/PySide6/scripts/deploy_lib/pyside_icon.jpg

[buildozer]
log_level = 2
warn_on_root = 1
bin_dir = /home/roman/projects/python/android_apk

