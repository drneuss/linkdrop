LINKDROP 3.2 — FLASH FIX

Successful saves now produce two bright green full-window pulses (450 ms,
180 ms gap, 750 ms), including at the 1 cm minimum size. Feedback starts
on the next GUI event-loop turn after a successful save, with each phase
repainted before its timer starts. Temporary full opacity restores to your
configured value after the final pulse. The existing Flash preference still
controls automatic feedback. Right-click > Test flash (no link saved) tests
it even if automatic flashing is disabled. No log entries are made by the test.

Upgrade: close LinkDrop 3.1. Extract this ZIP into a NEW folder, then COPY
links.txt, linkdrop_settings.jsonl, linkdrop_sessions.jsonl, any other JSONL
logs, categories and dependencies from your old folder if present. Launch
linkdrop.bat in the new folder. The old directory remains intact.

41 automated tests passed (38 existing, 3 flash-method tests using a timer double).
The Windows desktop/browser drag-and-drop is not verified in this environment.

LINKDROP 3.1 — MICRO SIZE
=========================
Right-click > Shrink to 1 cm × 1 cm, or drag any edge/corner down to the
new minimum. The minimum is calculated from the screen's reported physical
DPI in Qt logical pixels; Windows/monitor DPI reporting may be inaccurate,
so physical size is approximate (38 × 38 logical pixels at 96 DPI).
A compact arrow replaces text when space is limited; counters remain in
the tooltip and tray. Drag the centre to move; edges/corners resize.
Right-click > Reset window size restores the usual 170 × 112 size.
Small window sizes and positions are restored on startup. All v3.0 features
and logs are retained. Use the migration instructions below. No dependency
changes. Native Windows GUI behaviour has not been tested.

LINKDROP 3.0 — NEW FEATURES
===========================

Install/upgrade: extract this ZIP into a NEW directory. With the old
LinkDrop closed, copy your existing links.txt, linkdrop_settings.jsonl,
actions.jsonl, categories directory and dependency archive (if present)
into the new directory. For future v3 migrations also copy
linkdrop_sessions.jsonl together with links.txt. Do not combine unrelated
master files with an existing session journal. Keep the old directory intact.
Run linkdrop.bat. All v2 controls and routing remain available.

CLIPBOARD
Double-click the floating box, press Ctrl+V while it has focus, or use
right-click > Insert from clipboard. The tray menu also offers insertion.
Each invocation uses the clipboard's supported URL/text/HTML representation;
multiple links are accepted. No background clipboard monitoring occurs.

FILTER, DEDUPLICATE AND EXPORT (Ctrl+E or right-click)
The export panel reads the entire master log, not just the recent 250 links.
Select all sessions, the current session, a previous session or unassigned
(pre-v3 or unindexed) links. Optionally filter by capture source, category,
protocol, host, extension and literal substring or regular expression.
All specified filters must match. Domain matches include subdomains.
Category detection uses the current rules and URL extensions, not remote
content inspection. No network request is performed for export.
Preview shows the first 1000 results, but export and Copy all results use
ALL matches. Preview is refreshed when exporting or copying.
Deduplication choices: keep all (default), keep the first exact occurrence,
or exclude every URL appearing more than once within the filtered set.
URL case, query parameters and variants are not normalized for deduplication.
Select Create a separate new TXT file, Append as new lines to an existing
TXT file, or both. Choose two distinct paths if both are selected.
New files use exclusive creation; an existing file is never overwritten.
Append preserves original bytes and adds a separator when needed. Supported
existing destination encodings: UTF-8 (with or without BOM) and BOM-marked
UTF-16 LE/BE. Unsupported or invalid encodings are rejected before writing.
Optional skip-existing compares exact lines already in the append target;
use the keep-first export mode as well to avoid repeats within the new batch.
Internal master/settings/session/action files are not valid export targets.
Both destinations are reported individually; two-file export is not atomic.

OPTIONAL AUTOMATIC DEDUPLICATION
Right-click > Deduplicate automatic routing, or Preferences. Off by default.
When on, exact URLs already found in the master log (including earlier in
the same drop) do not trigger new category copies or automatic actions.
Every original occurrence is still appended to links.txt. Counters count
master occurrences. Existing category files are never rewritten, and a
previously seen link will not be routed again even if the rules changed.
Turn off the option to route repeats again. Use export for unique copies.

SESSIONS
Each launch creates a session. Right-click > Start new collection session
starts another and resets the displayed session counter. Reset session
counter alone does not change session membership. Session records and
batch membership are stored in linkdrop_sessions.jsonl (append-only).
Each batch records its source: drop, clipboard or manual. Pre-v3 master
entries are available as Unassigned; their historical session boundaries
cannot be reconstructed. If a session journal write fails after a master
save, the original links remain in the master and can be exported as
Unassigned. The master and journal must be migrated together.

TESTING / LIMITS
Run python -m unittest discover -v for 34 core tests. Python syntax was
checked. Windows native GUI, clipboard formats, double-click, sound and
browser drag-and-drop were not run in the build environment (Qt unavailable).
External automatic action execution remains as in v2. Session index and
category routing are secondary to the master, not one atomic transaction.
The export panel loads the master into memory; very large logs may take time.

ORIGINAL V2 GUIDE (remaining features)
=======================================

LINKDROP 2.0 — Windows 10/11, Python 3.10+
==========================================

INSTALL / START
1. Extract this ZIP into a new writable directory. Keep the original v1 folder.
2. If upgrading, COPY your existing links.txt into the new directory BEFORE
   launching (only if the destination does not already exist). Do not move or
   overwrite your original. Old links count toward the lifetime total; category
   files are created for newly collected links only.
3. Double-click linkdrop.bat. The first launch installs PySide6-Essentials if
   required. All downloaded dependency wheels remain in dependencies/wheels_*/.
   No administrator privileges are normally necessary. A working Python and pip
   installation is required. Later launches reuse the installed dependency.

USAGE
- Drag a hyperlink, address bar URL, .url shortcut, or URL-containing text onto
  the box. Drop multiple URLs at once. Ctrl+V or right-click > Paste links also
  works. Ctrl+L opens a manual entry field. Ctrl+H displays the last 250 URLs;
  select entries and copy them. The program does not monitor the clipboard.
- Move the box by dragging its body; resize by dragging any edge or corner.
  The lower-right corner is marked. Position and dimensions persist on restart.
- Right-click for counters, log files, preferences, tray and exit. If the system
  tray is available, Hide to tray hides the box; clicking the tray icon restores
  it. Always-on-top and opacity are configurable in Preferences.
- A supported drag highlights the border; a successful write flashes the box
  green and plays a system sound. Both can be disabled. A single sound is played
  per successful drop/paste, even when it contains multiple links.

COUNTERS
Session = links recorded since launch or the last session reset.
Total = valid URL lines in links.txt, minus the persistent total reset baseline.
Lifetime = count of all valid URL lines in links.txt (including imported v1
entries). Hover over the box or open Counters to see lifetime count.
Resetting either/both visible counters never deletes or rewrites a link log.
The lifetime counter has no reset control. Counters count occurrences, not unique
URLs. Avoid editing the log while LinkDrop is running; counts are read at startup
and then updated on successful saves.

FILES / ARCHIVAL BEHAVIOUR
links.txt                     All captured URLs, in capture order, UTF-8.
categories/<name>.txt         Additional plain-text views of newly saved links.
linkdrop_settings.jsonl       Append-only settings changes (including reset baseline).
actions.jsonl                 Action launch/failure/cancellation audit, when used.

One occurrence can appear in several category files. For example a YouTube URL
is saved in links.txt, https.txt, web_pages.txt and youtube.txt. A direct JPG URL
is saved in links.txt, https.txt and images.txt. Categories include HTTP/HTTPS,
FTP, file, magnet, mailto and other supported schemes; image, video, audio,
document, archive, executable, torrent, generic web page and other file types;
known websites including YouTube, Instagram, Facebook, X, Reddit, Vimeo, TikTok,
LinkedIn, GitHub, Telegram and Google Drive. File types are inferred from URL
path extensions, not network requests or downloaded content. All categorisation
switches are independent; custom rules may still supply categories. No duplicate
URL suppression, URL shortening, URL rewriting or deletion of captured links.
MIME extraction selects one representation of a drop, so the same browser
payload is not counted twice merely because it has two MIME formats.

The master file is appended and flushed to disk before category files or any
automatic action. If a category write fails, the GUI reports that the master was
saved. Individual files are not a multi-file transaction; a sudden power loss
may leave a secondary category incomplete. No background download or retry of
failed category writes is performed. All source logs remain available.

CUSTOM ROUTING / AUTOMATIC ACTIONS
Right-click > Preferences > New rule. Enter one or more match fields (host,
scheme, extension, literal substring), an optional category and optional action.
All non-empty match fields must match. Host matches exact domain or subdomain,
not a substring in an unrelated domain. Multiple category rules may apply; only
the first matching non-none action runs for each occurrence. Actions are OFF by
default. Enable the global switch only after configuring the intended rules.
Rules can also be edited in the Preferences JSON field. Examples:
[
  {"host":"example.org","category":"research","action":"none"},
  {"extension":"pdf","category":"pdf","action":"browser","enabled":false},
  {"host":"example.net","action":"program","program":"C:\\Tools\\collector.exe",
   "args":["{url}"],"enabled":false},
  {"host":"example.com","action":"program","program":"C:\\Python313\\python.exe",
   "args":["C:\\Tools\\process_link.py","{url}"],"enabled":false}
]

The literal {url} placeholder is replaced by the saved URL. Program arguments
are passed as separate arguments without a shell. Use a trusted executable;
Windows program rules require .exe files (use python.exe to run a .py script).
Browser rules permit HTTP/HTTPS only. Automatic actions run after the master
write; a launched process is not monitored for completion. Multiple matching
URLs are queued for launch at short intervals; this queue is in memory, not a
persistent job queue. Pending actions cancelled on normal exit are logged. On a
crash, the URL remains saved but the action may not have launched. Repeated URLs
can trigger repeated actions. Turning automatic actions off cancels queued ones.

SOURCE / TESTS
linkdrop.py: UI, preferences, feedback, counters, action dispatcher.
extract_qt.py: native Qt drag-and-drop/clipboard extraction (retained from v1).
linkdrop_core.py: URL parsing, rules, persistent logging, category routing.
setup_linkdrop.py: dependency archival/install and GUI bootstrap.
Run `python -m unittest -v` from the program folder for core tests.
17 core unit tests and syntax compilation passed in the build environment.
The build environment has no PySide6 or Windows desktop. Actual GUI behaviour,
browser interoperability, sound, resizing and program launching are not tested
on Windows. Source code is supplied for further extension.
