IRONLOG STANDALONE ANDROID PROJECT

This project wraps the current IronLog web app in Android WebView while serving all app files from the APK itself.
It does not request the INTERNET permission. Runtime use does not depend on GitHub, a website, or a network.

Included:
- Current IronLog interface and functionality
- 111 exercises, 8 workout templates, 80 template assignments
- Existing migrated sessions and 28 logged sets from the supplied JSON backup
- Background image
- Local IndexedDB storage
- Image/GIF attachment through Android's file picker
- JSON backup export to the Downloads folder

BUILD:
Push this project to a GitHub repository and run the workflow:
Actions > Build IronLog Standalone APK > Run workflow.
Download the artifact named IronLog-Standalone-APK.
Install app-debug.apk on Android. If Android blocks it, allow installation from the browser/file manager you used.

IMPORTANT:
The standalone app has its own storage, separate from the Chrome PWA. Keep the PWA installed until the APK is installed and tested.
