[app]
title = ZD Hesap
package.name = zdhesap
package.domain = org.zd
source.dir = .
source.include_exts = py,png,jpg,kv,json
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,pillow,pyjnius,android
orientation = portrait
fullscreen = 0
p4a.branch = v2024.01.21
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
