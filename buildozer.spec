[app]

title = IronLog
package.name = ironlog
package.domain = org.ironlog

source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,gif,atlas
source.exclude_dirs = .git,.github,.venv,venv,bin,__pycache__

version = 1.0.0

requirements = python3,kivy

orientation = portrait
fullscreen = 0

# Android settings
android.api = 33
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True
android.private_storage = True

# Keep the app data local to the device.
android.allow_backup = True

[buildozer]

log_level = 2
warn_on_root = 1
