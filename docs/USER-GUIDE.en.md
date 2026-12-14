# Personal Markdown Library — User Guide

A local-first library for your Markdown documents. Your files stay where
they are; the app only builds a rebuildable registry/search index. It works
fully offline, needs no account, and never sends your documents anywhere.

## Install

**Windows (recommended):** run `PersonalMarkdownLibrary-Setup-1.0.4.exe`.
It installs per-user (no admin rights), adds a Start Menu entry, and can
optionally add a desktop shortcut and start-on-sign-in. Uninstalling keeps
your app data unless you explicitly choose to remove it; your Markdown
documents are never touched by setup or uninstall.

**Portable Windows:** unzip the one-folder build (or use the single
`PersonalMarkdownLibrary.exe`) and double-click. No Python or Node needed.

**macOS / Linux (from source):**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
.venv/bin/python -m backend.app
```

The dashboard opens in your default browser at `http://127.0.0.1:8766/`
(a free nearby port is used if that one is busy). Closing the browser tab
does not stop the app; shut it down from Settings, the tray icon (when
available), or Ctrl+C in the terminal.

App data (registry, settings, backups, logs) lives separately from your
documents: Windows `%LOCALAPPDATA%\PersonalMarkdownLibrary`, macOS
`~/Library/Application Support/PersonalMarkdownLibrary`, Linux
`~/.local/share/personal-markdown-library`.

## Updating to a new version

1. Close the running app first: press **“Shut down app”** in the
   dashboard top bar (or Settings). Closing the browser tab is not
   enough — Windows locks a running exe, so extracting a new bundle
   over it fails with “file is being used by another process”.
2. Extract the new bundle zip. It creates its own versioned folder
   (e.g. `PersonalMarkdownLibrary-v1.0.4/`) beside the old one, so
   nothing running is ever overwritten.
3. Run the new `PersonalMarkdownLibrary.exe` inside that folder.
   Your data in `%LOCALAPPDATA%\PersonalMarkdownLibrary` is preserved
   across versions; after the new version runs fine, the old folder
   can be deleted. If you launch the new exe while the old version is
   still running, the dashboard tells you and offers the shutdown
   button instead of silently opening the old version.

## First run

Three short steps: 1) language and theme, 2) add your first files or
folder, 3) automatic backup. Skip any step and resume later from
Settings → "Resume first-run setup".

## Add MD files (fastest way)

On the dashboard, right under the search box, is the "Add a new file"
card. Drop MD files on it, or click it and pick files; they are added
and searchable immediately. No form, naming or classification is
required. New documents land in the Inbox first; classify them there
later only if you want. Duplicates are reported, never overwritten.

If all your files live in one folder, register it from
"Settings & Folders" with the Windows folder picker; it is scanned
immediately and files stay where they are. Every local-path field has
a "Browse…" button so you can pick the destination visually; typing
the path manually also works.

## Today's shelf

At the bottom of the sidebar, "Today's shelf" holds your real
documents: opened today, added today, edited today, favorites, and
items awaiting classification. Each book's colour and height encode
its type; hovering shows the title and why it is on the shelf, and
clicking opens the document.

## Search

Ask in Persian, English, or mixed. Results are ranked and explain why they
matched. The detected intent (find, explain, compare, find a prompt,
related…) is shown and can be overridden. Filters cover type, domain,
purpose, task, intent, platform, tool, language and library. `Ctrl+K`
opens the quick-command palette.

## Classify

New or unclassified documents land in the Inbox with rule-based
suggestions (with reasons and confidence). Nothing is applied silently:
accept, reject, or edit. Taxonomies and the Persian/English synonym
dictionary are editable in Settings. Classification lives in the app
database first; writing it into a file's frontmatter is an explicit action
with a diff preview.

## Edit safely

Create documents from the dashboard; edit in the built-in editor with live
preview and Ctrl+S. If a file changed outside the app, saving shows a
conflict diff and lets you reload, overwrite explicitly, or save as a
copy. Writes are atomic, encoding/line-endings are preserved, and a
recovery copy of the previous version is kept. Rename/move previews the
impact on links; archive and the recoverable trash never delete silently —
permanent deletion exists only inside the trash, with confirmation.

## Backup & restore

From **Backup & Restore** you can:

- Create a manual backup: app state (registry, classification, settings,
  taxonomy, synonyms, audit log) and, if you choose, a copy of every
  registered root's Markdown files. The estimated size is shown first.
- Schedule automatic backups while the app runs (interval + how many
  scheduled backups to keep). Retention pruning never touches manual
  backups. The destination folder is configurable.
- Verify any backup's SHA-256 hashes on demand. Corrupted backups are
  refused at restore time.
- Restore with a preview first: what will change, which documents are
  identical/different/missing. Restoring app state first takes an
  automatic safety snapshot of the current state. Restoring documents
  asks what to do with differing files: skip, restore as a copy, or
  overwrite (only by your explicit choice). The library is reindexed
  after restore.

## Diagnostics

Settings → Diagnostics shows version, database integrity, index
consistency and recent errors, and can export a diagnostics zip with
secrets and local paths scrubbed. Nothing is ever sent anywhere; there is
no telemetry.

## Troubleshooting

- **Dashboard does not open:** the app may already be running (it is
  single-instance); open `http://127.0.0.1:8766/` manually.
- **Port busy:** the app picks the next free port and prints it.
- **Folder picker unavailable:** type the full folder path instead.
- **A document is missing:** check Library Health; files moved outside
  the app are re-detected by id/hash on the next scan.
- **Search misses a word:** add it to the synonym dictionary in Settings
  (e.g. your own spelling ↔ the document's spelling).
- **Antivirus flags the single-file exe:** prefer the installer or the
  one-folder build; single-file builds self-extract and draw more false
  positives.
