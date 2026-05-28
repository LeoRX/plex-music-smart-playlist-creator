# Plex Smart Playlist Sync

Automatically creates and maintains **Plex smart playlists** from your music folder structure. Each subfolder becomes a playlist that dynamically updates as new tracks are added — no manual playlist management needed.

```
M:\music\
├── 90's Hits\          →  Plex smart playlist "90's Hits"
├── Chill Vibes\        →  Plex smart playlist "Chill Vibes"
├── Electronic Focus\   →  Plex smart playlist "Electronic Focus"
└── Road trip\          →  Plex smart playlist "Road trip"
```

## How It Works

The script connects to your Plex server, queries its folder browser API to discover subfolders in your music library, and creates a smart playlist for each one. The playlist filter is path-based so it **auto-updates** whenever new files are added to the folder — no need to re-run the script just because you downloaded new songs.

### What "smart" means

A Plex smart playlist is filter-based, not a static list of tracks. When you open it, Plex runs the filter in real time. Add 10 new songs to a folder → they appear in the playlist automatically.

## Requirements

- Python 3.8+
- A running Plex Media Server (local or remote)
- Your music folders already added to a Plex Music library
- `requests` library (`pip install requests`)

## Setup

**1. Clone the repo and install dependencies**

```bash
git clone <repo-url>
cd plex-smart-playlist-sync
pip install -r requirements.txt
```

**2. Configure your `.env`**

Copy the example and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```env
PLEX_URL=http://192.168.1.100:32400
PLEX_TOKEN=your-plex-token-here
PLEX_MUSIC_LIBRARY=Music

# Optional — needed only for local path validation in single-folder CLI mode
AUDIO_BASE_PATH=/path/to/your/music

# Optional — only if your Music library has multiple root locations
# Set to the folder NAME (not full path) that contains your playlist subfolders
# SMART_PLAYLIST_FOLDERS=audio
```

> **Finding your Plex token:** Sign in to [plex.tv](https://plex.tv), open any media item, click the three-dot menu → "Get Info" → "View XML". Your token is in the URL as `X-Plex-Token=...`. Full guide: https://support.plex.tv/articles/204059436

**3. Configure your Plex Music library**

In Plex, your Music library should be set up with your **root music folder** as the library path (e.g. `/path/to/your/music` — the folder that *contains* your playlist subfolders, not the subfolders themselves). Each subfolder will then be discovered as a separate playlist.

## Usage

```bash
# Create playlists for all folders (skips existing ones)
python sync_plex_smart_playlists.py

# Explicit "all"
python sync_plex_smart_playlists.py all

# Single folder only (use quotes for names with spaces or special characters)
python sync_plex_smart_playlists.py "90's Hits"

# Overwrite existing playlists
python sync_plex_smart_playlists.py all --force

# Preview what would happen — no changes made
python sync_plex_smart_playlists.py all --dry-run

# Skip the library scan (faster for frequent runs when library is up to date)
python sync_plex_smart_playlists.py all --no-scan
```

### Typical workflow

First run — create all playlists:
```bash
python sync_plex_smart_playlists.py all
```

After adding a new music folder:
```bash
python sync_plex_smart_playlists.py "New Folder Name"
```

After reorganising folders:
```bash
python sync_plex_smart_playlists.py all --force
```

### Output

```
Connecting to Plex...
  Library: 'Music' (section 11)
Triggering library scan...
  Scan complete.

Folders to process: 4
  Created: '90's Hits' (37 tracks)
  Created: 'Chill Vibes' (82 tracks)
  Skipping 'Electronic Focus' (already exists, use --force to overwrite)
  Created: 'Road trip' (7 tracks)

Done. Created: 3  Skipped: 1  Errors: 0
```

## Configuration Reference

All configuration lives in `.env` next to the script. The script resolves `.env` relative to its own file path, so it works from any working directory.

| Variable | Required | Default | Description |
|---|---|---|---|
| `PLEX_URL` | ✅ | — | Plex server URL including port, e.g. `http://192.168.1.100:32400` |
| `PLEX_TOKEN` | ✅ | — | Plex authentication token |
| `PLEX_MUSIC_LIBRARY` | ✅ | — | Name of your Plex Music library section, e.g. `Music` |
| `AUDIO_BASE_PATH` | ❌ | — | Absolute path to your root music folder. Only needed for local path validation in single-folder CLI mode. Can be omitted when running on a remote machine (e.g. Home Assistant) — folder lists are derived from the Plex API instead. |
| `SMART_PLAYLIST_FOLDERS` | ❌ | — | Folder name (not full path) that scopes the Plex folder browse to a specific library location. Only needed when your Music library has **multiple root locations** and your playlist folders are under just one of them. Example: if playlists live under `M:\metube\audio`, set `SMART_PLAYLIST_FOLDERS=audio`. Leave unset for single-root libraries. |
| `SCAN_TIMEOUT` | ❌ | `120` | Seconds to wait for a library scan to finish before continuing |

## Claude Code Skill (optional)

If you use [Claude Code](https://claude.ai/code), you can register this as a slash command for quick access from anywhere in your terminal.

**1. Edit `~/.claude/commands/plex-smart-list.md`** and update the script path to wherever you cloned this repo:

```markdown
Run the Plex smart playlist sync script with the provided arguments.
...
python "/your/path/to/sync_plex_smart_playlists.py" $ARGUMENTS
```

**2. Use it from any directory:**

```
/plex-smart-list all
/plex-smart-list "90's Hits"
/plex-smart-list all --force --dry-run
```

A ready-to-edit skill file is included at `plex-smart-list.md.example` — copy it to `~/.claude/commands/plex-smart-list.md` and update the path.

## Home Assistant Integration (optional)

If you run Home Assistant, you can automate playlist creation end-to-end using Plex webhooks (requires **Plex Pass**):

```
metube downloads → Plex scans → library.new webhook → HA → sync script
```

No polling. No always-running background process. Fires exactly once per new folder, at the moment Plex confirms the content exists.

**1. Copy the script to your HA machine**

```bash
# e.g. into /config/scripts/
cp sync_plex_smart_playlists.py /config/scripts/
```

Create `/config/scripts/.env` with only three variables (`AUDIO_BASE_PATH` not needed on HA):

```env
PLEX_URL=http://192.168.1.100:32400
PLEX_TOKEN=your-plex-token-here
PLEX_MUSIC_LIBRARY=Music
```

Install the dependency:

```bash
pip3 install requests
```

**2. Add to `configuration.yaml`**

```yaml
shell_command:
  plex_smart_list: >-
    python3 /config/scripts/sync_plex_smart_playlists.py
    "{{ folder }}" --no-scan >> /config/scripts/plex-sync.log 2>&1
```

Restart HA (or reload the shell_command integration).

**3. Add the automation**

Import `home-assistant/automation-plex-new-music.yaml` via Settings → Automations → ⋮ → Import YAML.

**4. Register the webhook in Plex**

Settings → Webhooks → Add Webhook:

```
http://<your-ha-ip>:8123/api/webhook/plex-new-music
```

From this point on, whenever Plex detects a new track in a folder that doesn't yet have a smart playlist, it will be created automatically within seconds of the scan completing.

## Troubleshooting

**"not yet indexed by Plex — try without --no-scan"**
The folder exists on disk but Plex hasn't scanned it yet. Run without `--no-scan` to trigger a scan first.

**"Warning: created 'X' but playlist has 0 tracks"**
The playlist was created but matched no tracks. Usually means Plex hasn't finished indexing the folder. Wait a moment and re-run with `--force`.

**"SMART_PLAYLIST_FOLDERS 'x' not found in library. Available: ..."**
Your Music library has multiple root locations and the folder name in `SMART_PLAYLIST_FOLDERS` doesn't match any of them. The error message lists what's actually there — update `SMART_PLAYLIST_FOLDERS` to match exactly.

**"cannot reach Plex at http://..."**
Check your `PLEX_URL` is correct and that Plex is running. If accessing remotely, ensure the port is reachable.

**"Plex returned 401 — check PLEX_TOKEN"**
Your token is invalid or expired. Retrieve a fresh token from Plex (see Setup step 2).

**Scan times out**
Increase `SCAN_TIMEOUT` in your `.env`. Large libraries can take several minutes to scan.

**Folders with special characters aren't found**
Pass the folder name in quotes exactly as it appears on disk:
```bash
python sync_plex_smart_playlists.py "CAFÉ MUSIC ~Ghibli Jazz~"
```

## How the Filter Works (technical)

Plex smart playlists use a URI-based filter. This script uses Plex's **folder browser API** (`/library/sections/{id}/folder`) to get a unique `parent` ID for each subfolder, then creates smart playlists using that ID:

```
server://{machine_id}/com.plexapp.plugins.library/library/sections/{id}/folder?parent={parent_id}
```

This is more reliable than `track.location` (only works when each subfolder is added as a separate library location) or `media.part.file` (Plex does not support it as a smart playlist filter).

**Multi-root libraries:** if your Music library has more than one root location, set `SMART_PLAYLIST_FOLDERS` to the folder name containing your playlists. The script then does a two-step browse: first finding that root's `parent_id` at the library level, then listing its children. This scopes playlist creation to only that location.

**Filesystem independence:** folder lists are derived entirely from the Plex API — no local filesystem access required. `AUDIO_BASE_PATH` is only used for optional path validation in single-folder CLI mode, which makes the script portable to remote machines (e.g. Home Assistant).

## License

MIT
