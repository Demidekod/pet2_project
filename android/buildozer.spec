[app]

# Application name
title = Pet Monitor

# Package name
package.name = petmonitor
package.domain = org.petmonitor

# Source directory
source.dir = .

# Include extensions
source.include_exts = py,png,jpg,kv,json,txt,yml,yaml,xml

# Version
version = 1.0.0

# Requirements
requirements = python3,kivy,numpy,requests,websocket-client,android,plyer,openssl,certifi,urllib3,charset_normalizer,idna,pyjnius

# Android settings
android.permissions = RECORD_AUDIO,CAMERA,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MICROPHONE,FOREGROUND_SERVICE_CAMERA,INTERNET,WAKE_LOCK,RECEIVE_BOOT_COMPLETED,POST_NOTIFICATIONS,REQUEST_IGNORE_BATTERY_OPTIMIZATIONS

android.foreground_service_types = microphone,camera

android.api = 33
android.minapi = 24
android.ndk = 25b

p4a.branch = master

android.gradle_dependencies = 
android.enable_androidx = True
android.gradle_version = 8.1
android.kotlin_version = 1.9.0

# App icon
icon.filename = icon.png

# Presplash
presplash.filename = presplash.png

# Orientation
orientation = portrait

# Fullscreen
fullscreen = 0

[buildozer]

log_level = 2
warn_on_root = 1