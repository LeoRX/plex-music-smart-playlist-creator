# Plex Smart Playlist Sync

If you organise downloaded music into subfolders — one folder per playlist — this script creates a Plex smart playlist for each folder automatically. New songs added to a folder appear in the playlist without any extra steps, because that's how Plex smart playlists work.

```
M:\music\
├── 90's Hits\          →  Plex smart playlist "90's Hits"
├── Chill Vibes\        →  Plex smart playlist "Chill Vibes"
├── Electronic Focus\   →  Plex smart playlist "Electronic Focus"
└── Road Trip\          →  Plex smart playlist "Road Trip"
```

## The missing piece

Tools like playlist subscription managers, YouTube downloaders, or any other automated downloader can keep your music folders stocked with fresh tracks. Plex handles playback and auto-updates the smart playlist content. But when a **new folder** appears, someone still has to create the smart playlist in Plex manually.

This script fills that gap. Point it at your music library and it creates smart playlists for all your folders in one command. Pair it with the optional [Home Assistant automation](#home-assistant-automation-optional) to have new playlists created the moment Plex detects a new folder — no manual steps at all.

---

## Requirements

- Python 3.8+
- A running Plex Media Server (local or remote)
- Your music added to a Plex Music library
- `requests` library (`pip install requests`)
- Plex Pass (only required for the Home Assistant automation)

---

## Setup

**1. Clone and install**

```bash
git clone <repo-url>
cd plex-smart-playlist-sync
pip install -r requirements.txt
```

**2. Get your Plex token**

Sign in to [plex.tv](https://plex.tv), open any media item, click ··· → Get Info → View XML. Your token is in the URL as `X-Plex-Token=...`.

Full guide: https://support.plex.tv/articles/204059436

**3. Configure `.env`**

```bash
cp .env.example .env
```

Edit `.env`:

```env
PLEX_URL=http://192.168.1.100:32400
PLEX_TOKEN=your-plex-token-here
PLEX_MUSIC_LIBRARY=Music
```

That's all you need for a single-location library. See [Multiple library locations](#multiple-library-locations) and [Configuration Reference](#configuration-reference) if you have more than one music root in Plex.

**4. Verify your Plex library structure**

The script creates one playlist per **immediate subfolder** of your music root. Make sure your Plex Music library is pointed at the root folder — the one that *contains* your playlist folders, not one of the folders itself.

---

## Usage

```bash
# Create playlists for all folders (skips existing ones)
python sync_plex_smart_playlists.py

# Sync a single folder
python sync_plex_smart_playlists.py "90's Hits"

# Overwrite and recreate all existing playlists
python sync_plex_smart_playlists.py all --force

# Preview what would happen, no changes made
python sync_plex_smart_playlists.py all --dry-run

# Skip the library scan (faster when the library is already up to date)
python sync_plex_smart_playlists.py all --no-scan
```

Use quotes for folder names with spaces or special characters:

```bash
python sync_plex_smart_playlists.py "CAFÉ MUSIC ~Ghibli Jazz~"
```

### Typical workflow

**First run — wire up everything at once:**
```bash
python sync_plex_smart_playlists.py all
```

**New folder added:**
```bash
python sync_plex_smart_playlists.py "New Folder Name"
```

**Folders renamed or reorganised:**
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
  Created: 'Road Trip' (7 tracks)

Done. Created: 3  Skipped: 1  Errors: 0
```

---

## Multiple library locations

A Plex Music library can have more than one root location. For example, you might have:

```
Plex Music library
├── Location A: M:\music\collection     ← albums you own
└── Location B: M:\music\youtube        ← downloaded playlist folders
```

**The problem:** Plex's folder browser API merges all locations into a single flat list — there's no way to tell from the folder list alone which root a subfolder belongs to. Running `all` mode without extra configuration would try to create playlists for every subfolder across every location.

**The solution:** set `SMART_PLAYLIST_FOLDERS` to the full path of the one location you want playlists for:

```env
SMART_PLAYLIST_FOLDERS=M:\music\youtube
```

The script will then inspect the file paths of every track in your library and only create playlists for folders whose tracks live under that path. Everything else is ignored.

```
Plex Music library
├── Location A: M:\music\collection
│   ├── Pink Floyd\      ← ignored (not under SMART_PLAYLIST_FOLDERS)
│   └── The Beatles\     ← ignored
│
└── Location B: M:\music\youtube   ← SMART_PLAYLIST_FOLDERS
    ├── 90's Hits\       ← playlist created ✓
    ├── Chill Vibes\     ← playlist created ✓
    └── Road Trip\       ← playlist created ✓
```

**Single-folder mode is unaffected.** When you name a specific folder on the command line, `SMART_PLAYLIST_FOLDERS` is ignored — the playlist is always created. The location filter only applies to `all` mode.

```bash
# Always creates the playlist, regardless of SMART_PLAYLIST_FOLDERS
python sync_plex_smart_playlists.py "Pink Floyd"
```

---

## Configuration Reference

`.env` lives next to the script. It's resolved relative to the script's location, so the script works from any working directory.

| Variable | Required | Default | Description |
|---|---|---|---|
| `PLEX_URL` | ✅ | — | Plex server URL including port, e.g. `http://192.168.1.100:32400` |
| `PLEX_TOKEN` | ✅ | — | Plex authentication token |
| `PLEX_MUSIC_LIBRARY` | ✅ | — | Name of your Plex Music library section exactly as it appears in Plex, e.g. `Music` |
| `SMART_PLAYLIST_FOLDERS` | ❌ | — | Full filesystem path of the library location whose subfolders should become playlists. Only needed when your Plex Music library has multiple root locations. Example: `M:\music\youtube` |
| `SCAN_TIMEOUT` | ❌ | `120` | Seconds to wait for a library scan to complete before continuing |

---

## Claude Code Skill (optional)

If you use [Claude Code](https://claude.ai/code), you can register this as a `/plex-smart-list` slash command available from any terminal directory.

```bash
cp plex-smart-list.md.example ~/.claude/commands/plex-smart-list.md
```

Edit the file to set the correct path to the script, then use it anywhere:

```
/plex-smart-list all
/plex-smart-list "90's Hits"
/plex-smart-list all --force
```

---

## Home Assistant automation (optional)

Automate the whole pipeline end-to-end using Plex webhooks. Requires **Plex Pass**.

```
New music folder detected by Plex scan
    → Plex fires library.new webhook
        → Home Assistant receives it
            → Sync script runs for that folder
                → Smart playlist appears in Plex
```

No polling. No background process. Fires once, at the moment Plex confirms the content.

### Setup

**1. Copy the script to your HA machine**

```bash
cp sync_plex_smart_playlists.py /config/scripts/
```

Create `/config/scripts/.env`:

```env
PLEX_URL=http://192.168.1.100:32400
PLEX_TOKEN=your-plex-token-here
PLEX_MUSIC_LIBRARY=Music
```

```bash
pip3 install requests
```

**2. Add to `configuration.yaml`**

```yaml
shell_command:
  plex_smart_list: >-
    sh -c 'python3 /config/scripts/sync_plex_smart_playlists.py "$0" --no-scan >> /config/scripts/plex-sync.log 2>&1' "{{ folder }}"
```

Restart HA or reload the shell_command integration.

**3. Import the automation**

Settings → Automations → ⋮ → Import YAML → paste `home-assistant/automation-plex-new-music.yaml`.

Update the `base_path` variable to match your music folder (forward slashes, lowercase, no trailing slash). This should match `SMART_PLAYLIST_FOLDERS` in your `.env`:

```yaml
- variables:
    base_path: "m:/music/youtube"   # ← update this
```

**4. Register the webhook in Plex**

Settings → Webhooks → Add Webhook:

```
http://<your-ha-ip>:8123/api/webhook/plex-new-music
```

---

## Troubleshooting

**Playlists are being created for folders I didn't want**
You have multiple root locations and haven't set `SMART_PLAYLIST_FOLDERS`. Set it to the path of the location you want playlists for.

**HA automation creates playlists for the wrong location**
Update `base_path` inside the automation to match your `SMART_PLAYLIST_FOLDERS` path (forward slashes, lowercase, no trailing slash).

**"not visible in Plex folder browser yet; retrying..."**
Plex fired the webhook before its folder browser API indexed the new folder. The script waits and rechecks automatically in single-folder mode.

**"not found in Plex after waiting"**
Plex still hasn't scanned or indexed the folder after the retry window. Run without `--no-scan` to trigger a scan first.

**"Warning: created 'X' but playlist has 0 tracks"**
Plex hasn't finished indexing the folder. Wait a moment and re-run with `--force`.

**"Note: SMART_PLAYLIST_FOLDERS is set but ignored in single-folder mode"**
Expected. Naming a specific folder bypasses the location filter — only `all` mode respects `SMART_PLAYLIST_FOLDERS`.

**"Warning: library has X tracks but only 50000 were fetched"**
Your library exceeds the 50,000-track fetch limit used when filtering by `SMART_PLAYLIST_FOLDERS`. Open a GitHub issue to request pagination support.

**"cannot reach Plex at http://..."**
Check `PLEX_URL` and that Plex is running. Ensure the port is reachable from the machine running the script.

**"Plex returned 401 — check PLEX_TOKEN"**
Token is invalid or expired. Get a fresh one from Plex (see Setup step 2).

**Scan times out**
Increase `SCAN_TIMEOUT` in `.env`. Large libraries can take several minutes.

---

## How the filter works (technical)

The script uses Plex's folder browser API (`/library/sections/{id}/folder`) to get a unique `parent` ID for each subfolder, then creates smart playlists using that ID as the filter:

```
server://{machine_id}/com.plexapp.plugins.library
  /library/sections/{id}/folder?parent={parent_id}
```

This is more reliable than alternatives:

| Approach | Problem |
|---|---|
| `track.location` filter | Only works when each subfolder is a separate Plex library location |
| `media.part.file` filter | Not exposed as a smart playlist filter field in Plex |
| **Folder browser `parent` ID** (this script) | Works with any library layout ✓ |

When `SMART_PLAYLIST_FOLDERS` is set, the script calls `/library/sections/{id}/all?type=10` to get all tracks and inspects their file paths to identify which folders belong to the configured location — the only reliable way to distinguish folders across multiple root locations.

No local filesystem access is required. Everything goes through the Plex API, so the script works from any machine that can reach your Plex server.

---

## License

MIT
