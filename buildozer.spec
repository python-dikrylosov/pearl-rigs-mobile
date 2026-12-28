[app]

# (str) Title of your application
title = Pearl Rigs

# (str) Package name
package.name = pearlrigs

# (str) Package domain (needed for android/ios packaging)
package.domain = org.dikrylosov

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,json

# (list) Source files to exclude
source.exclude_dirs = .venv,venv,bin,.git,.github,__pycache__,docs,screenshots,.buildozer,build,dist

# (str) Application versioning (method 1)
version = 1.0.0

# (list) Application requirements
# certifi — корневы сертификаты для HTTPS на Android
requirements = python3,kivy,certifi

# (str) Orientation
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (str) Presplash color (фон как у приложения)
android.presplash_color = #16171c

# (str) Application icon (256x256 PNG)
icon.filename = %(source.dir)s/assets/icon.png

# (list) Permissions
android.permissions = INTERNET

# (int) Target Android API
android.api = 34

# (int) Minimum Android API
android.minapi = 24

# (str) Android NDK version
android.ndk = 25b

# (list) Android architectures
android.archs = arm64-v8a

# (str) Bootstrap
p4a.bootstrap = sdl2

# (bool) Allow backup
android.allow_backup = True

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# (int) Display warning if buildozer is run as root
warn_on_root = 1
