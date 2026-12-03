IRONLOG PWA - FIRST WEB VERSION

Contents
- index.html / styles.css / app.js: app interface and functionality
- sw.js: offline service worker cache
- manifest.webmanifest: installable PWA settings
- initial-data.json: migrated data from the uploaded ironlog.db

MIGRATION NOTES
- Imported 111 exercise library entries.
- Imported 8 current workout templates (A26-H26).
- Imported their valid exercise assignments only. 18 assignments linked to obsolete workout IDs 1 and 2 were excluded.
- Imported 8 workout sessions, 80 session-exercise records and 29 logged sets.
- Historical session exercise names are preserved independently of the current exercise library.
- The original SQLite database is not modified.

RUN LOCALLY (Windows)
1. Extract this folder.
2. Open the folder in PyCharm or File Explorer.
3. In the folder address bar type cmd and press Enter.
4. Run: py -m http.server 8000
5. On the same computer open: http://localhost:8000

For installation on Android, publish the folder to an HTTPS static host (for example GitHub Pages), open its URL in Chrome, then choose Add to Home screen / Install app. Load it once while online; after the service worker caches the app, it can open offline.

DATA
- All live changes are saved in this browser's IndexedDB on this device.
- Use EXPORT BACKUP (JSON) on the home screen regularly.
- Browser storage is local to this browser/device. Clearing browser site data can erase the local database.
- The old Python/Kivy project and SQLite database are not changed by this PWA.

KNOWN FIRST-VERSION LIMITATIONS
- Exercise media paths from the old Windows app are retained as text, but files at those old paths cannot automatically be displayed in a browser. Re-attach media from the exercise details screen.
- This is a first working conversion; verify the screens and calculations before relying on it as your only workout log.
