[app]
title = Report Bot
package.name = reportbot
package.domain = org.daniel
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 1.0
requirements = python3==3.11.9,kivy==2.3.0,requests==2.31.0,urllib3==2.1.0,idna==3.6,certifi==2024.2.2,charset-normalizer==3.3.2
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.release_artifact = apk
android.debug_artifact = apk
android.allow_backup = True
android.build_tools = 33.0.3
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
