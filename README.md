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

# Optional — only if your Music library has multiple root locations
# SMART_PLAYLIST_FOLDERS=M:\youtube\audio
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

When `SMART_PLAYLIST_FOLDERS` is set, the script fetches all tracks to filter folders by location — you'll see a progress line for this:

```
Connecting to Plex...
  Library: 'Music' (section 11)
Triggering library scan...
  Scan complete.
  Fetching track list to filter by location 'M:\youtube\audio'...

Folders to process: 4
  ...
```

## Configuration Reference

All configuration lives in `.env` next to the script. The script resolves `.env` relative to its own file path, so it works from any working directory.

| Variable | Required | Default | Description |
|---|---|---|---|
| `PLEX_URL` | ✅ | — | Plex server URL including port, e.g. `http://192.168.1.100:32400` |
| `PLEX_TOKEN` | ✅ | — | Plex authentication token |
| `PLEX_MUSIC_LIBRARY` | ✅ | — | Name of your Plex Music library section, e.g. `Music` |
| `SMART_PLAYLIST_FOLDERS` | ❌ | — | Full filesystem path of the library location whose folders should get smart playlists. Only needed when your Music library has **multiple root locations**. Plex flattens all locations into a single folder list — this filters by inspecting track file paths. Example: `SMART_PLAYLIST_FOLDERS=M:\youtube\audio`. Leave unset for single-root libraries. |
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
youtube downloads → Plex scans → library.new webhook → HA → sync script
```

No polling. No always-running background process. Fires exactly once per new folder, at the moment Plex confirms the content exists.

**1. Copy the script to your HA machine**

```bash
# e.g. into /config/scripts/
cp sync_plex_smart_playlists.py /config/scripts/
```

Create `/config/scripts/.env`:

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

Then open the automation and update the `base_path` variable to match your `SMART_PLAYLIST_FOLDERS` path (use forward slashes, all lowercase):

```yaml
- variables:
    base_path: "m:/youtube/audio"   # ← change this
```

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

**Folders from the wrong library location are getting playlists**
Set `SMART_PLAYLIST_FOLDERS` to the full path of your playlist location (e.g. `M:\youtube\audio`). The script will then filter to only folders whose tracks live under that path, ignoring other library locations.

**HA automation fires for folders from the wrong library location**
Update the `base_path` variable inside the automation to match your `SMART_PLAYLIST_FOLDERS` path (forward slashes, all lowercase, no trailing slash). Example: `m:/youtube/audio`. The automation will only act on files whose path starts with this prefix — all other library roots are silently ignored.

**"Note: SMART_PLAYLIST_FOLDERS is set but ignored in single-folder mode"**
This is expected behaviour. When you name a specific folder on the command line, the location filter is bypassed — the playlist is always created regardless of which library location the folder belongs to. Only `all` mode respects `SMART_PLAYLIST_FOLDERS`.

**"Warning: library has X tracks but only 50000 were fetched"**
Your library exceeds the 50,000-track fetch limit used when filtering by `SMART_PLAYLIST_FOLDERS`. Some folders may be missed. Open a GitHub issue to request pagination support.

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

**Multi-root libraries:** Plex flattens all library locations into a single folder list in its folder browser API. If you have multiple root locations and only want playlists for one of them, set `SMART_PLAYLIST_FOLDERS` to the full filesystem path of that location (e.g. `M:\youtube\audio`). The script queries all tracks in the library, filters by file path prefix to identify which folders belong to that location, then only creates playlists for those folders.

**Filesystem independence:** folder lists are derived entirely from the Plex API — no local filesystem access required, making the script portable to any machine with network access to Plex (e.g. Home Assistant).

## License

MIT
