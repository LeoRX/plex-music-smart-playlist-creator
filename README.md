# Plex Smart Playlist Sync

Turn your music folder structure into Plex smart playlists — automatically.

If you organise music into subfolders where **each folder is a themed collection**, this script creates a Plex smart playlist for each one. The playlists are filter-based, so they **update themselves** as you add new tracks. No manual playlist management, ever.

```
M:\music\
├── 90's Hits\          →  Plex smart playlist "90's Hits"       (auto-updates)
├── Chill Vibes\        →  Plex smart playlist "Chill Vibes"     (auto-updates)
├── Electronic Focus\   →  Plex smart playlist "Electronic Focus" (auto-updates)
└── Road Trip\          →  Plex smart playlist "Road Trip"        (auto-updates)
```

---

## What problem does this solve?

Plex has two kinds of playlists:

| Type | How it works | Problem |
|---|---|---|
| **Static playlist** | You manually add tracks one by one | Never updates — you have to maintain it forever |
| **Smart playlist** | Plex runs a filter in real time | Auto-updates, but Plex's UI makes them hard to create for folder-based collections |

If you have dozens of music folders, creating smart playlists manually in Plex is tedious and error-prone. This script does it in one command.

**A Plex smart playlist created by this script works like this:** whenever you open the playlist, Plex queries all tracks that live in that folder — including anything you added since the last time you opened it. Drop 20 new songs into a folder → they appear in the playlist automatically, with no intervention needed.

---

## The core concept: folders as playlists

The script works with a **root music folder** that contains subfolders. Each subfolder is treated as a playlist. The root folder itself is not a playlist — only its immediate subfolders are.

```
Root folder (not a playlist)
│
├── Subfolder A  ← becomes Plex smart playlist "Subfolder A"
│   ├── track1.mp3
│   └── track2.mp3
│
├── Subfolder B  ← becomes Plex smart playlist "Subfolder B"
│   ├── track1.mp3
│   └── track2.mp3
│
└── Subfolder C  ← becomes Plex smart playlist "Subfolder C"
    └── track1.mp3
```

The script doesn't care how many tracks are in each subfolder, what they're named, or how deeply nested they are within the subfolder. It creates one playlist per immediate subfolder and Plex handles the rest.

---

## Requirements

- Python 3.8+
- A running Plex Media Server (local or remote)
- Your music added to a Plex Music library
- `requests` library (`pip install requests`)
- Plex Pass (only required for the optional Home Assistant automation)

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

Edit `.env` with your values:

```env
PLEX_URL=http://192.168.1.100:32400
PLEX_TOKEN=your-plex-token-here
PLEX_MUSIC_LIBRARY=Music
```

That's all you need for a basic setup. See [Configuration Reference](#configuration-reference) for optional settings.

**4. Check your Plex library is set up correctly**

In Plex, your Music library must point to the **root folder** — the folder that *contains* your playlist subfolders, not one of the subfolders itself. If Plex is pointed at a subfolder, the script won't see any playlists to create.

---

## Usage

```bash
# Create playlists for all subfolders (skips ones that already exist)
python sync_plex_smart_playlists.py

# Same as above, explicit
python sync_plex_smart_playlists.py all

# Create a playlist for one specific folder
python sync_plex_smart_playlists.py "90's Hits"

# Recreate all playlists from scratch (overwrites existing)
python sync_plex_smart_playlists.py all --force

# Preview what would happen without making any changes
python sync_plex_smart_playlists.py all --dry-run

# Skip the library scan (faster if your library is already up to date)
python sync_plex_smart_playlists.py all --no-scan
```

Use quotes for folder names with spaces or special characters:

```bash
python sync_plex_smart_playlists.py "CAFÉ MUSIC ~Ghibli Jazz~"
```

### Typical workflow

**First run — create all playlists:**
```bash
python sync_plex_smart_playlists.py all
```

**After adding a new music folder:**
```bash
python sync_plex_smart_playlists.py "New Folder Name"
```

**After reorganising your folder structure:**
```bash
python sync_plex_smart_playlists.py all --force
```

### Example output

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

## Multiple library locations (important)

This is the most important concept to understand if your Plex Music library has more than one root folder.

### How Plex handles multiple root locations

A Plex Music library can have multiple root locations. For example:

```
Plex Music library
├── Location 1: M:\music\collection     ← ripped CDs, bought albums
└── Location 2: M:\music\youtube        ← downloaded playlists
```

Plex treats each location as an equal source and scans all of them into the same library. **Crucially, Plex's folder browser API returns all subfolders from all locations merged into a single flat list** — there is no way to tell from the folder list alone which location a subfolder belongs to.

This means if you run `python sync_plex_smart_playlists.py all` without any extra configuration, it will attempt to create smart playlists for **every subfolder across every location**, which is probably not what you want.

### The solution: `SMART_PLAYLIST_FOLDERS`

Set `SMART_PLAYLIST_FOLDERS` to the full filesystem path of the one location you want playlists for:

```env
SMART_PLAYLIST_FOLDERS=M:\music\youtube
```

When this is set, the script inspects the file path of every track in your library and builds a list of which subfolders actually belong to that location. Only those subfolders get playlists. Subfolders from other locations are silently ignored.

```
Plex Music library
├── Location 1: M:\music\collection
│   ├── Pink Floyd\          ← ignored (not under SMART_PLAYLIST_FOLDERS)
│   └── The Beatles\         ← ignored
│
└── Location 2: M:\music\youtube    ← SMART_PLAYLIST_FOLDERS
    ├── 90's Hits\           ← playlist created ✓
    ├── Chill Vibes\         ← playlist created ✓
    └── Road Trip\           ← playlist created ✓
```

### Single-folder mode always works

When you name a specific folder on the command line, `SMART_PLAYLIST_FOLDERS` is ignored. The playlist is created regardless of which location it belongs to. This is intentional — if you name a folder explicitly, you mean it:

```bash
# This always works, even without SMART_PLAYLIST_FOLDERS set
python sync_plex_smart_playlists.py "Pink Floyd"
```

`SMART_PLAYLIST_FOLDERS` only gates the `all` mode (to prevent bulk-creating playlists for locations you didn't intend).

### Single location — no extra config needed

If your Plex Music library has only one root location, you don't need `SMART_PLAYLIST_FOLDERS`. The script will discover all subfolders under that location and create playlists for all of them.

---

## Configuration Reference

All configuration lives in `.env` next to the script. The script resolves `.env` relative to its own file path, so it works from any working directory.

| Variable | Required | Default | Description |
|---|---|---|---|
| `PLEX_URL` | ✅ | — | Plex server URL including port, e.g. `http://192.168.1.100:32400` |
| `PLEX_TOKEN` | ✅ | — | Plex authentication token |
| `PLEX_MUSIC_LIBRARY` | ✅ | — | Name of your Plex Music library section exactly as it appears in Plex, e.g. `Music` |
| `SMART_PLAYLIST_FOLDERS` | ❌ | — | Full filesystem path of the one library location whose subfolders should become playlists. Only needed when your Music library has **multiple root locations**. Leave unset for single-location libraries. Example: `M:\music\youtube` |
| `SCAN_TIMEOUT` | ❌ | `120` | Seconds to wait for a Plex library scan to finish before continuing |

---

## Claude Code Skill (optional)

If you use [Claude Code](https://claude.ai/code), you can register this as a `/plex-smart-list` slash command available from any directory in your terminal.

**1. Copy the example skill file:**

```bash
cp plex-smart-list.md.example ~/.claude/commands/plex-smart-list.md
```

**2. Edit it to set the correct path to the script:**

```markdown
python "/your/path/to/sync_plex_smart_playlists.py" $ARGUMENTS
```

**3. Use it from anywhere:**

```
/plex-smart-list all
/plex-smart-list "90's Hits"
/plex-smart-list all --force --dry-run
```

---

## Home Assistant automation (optional)

If you run Home Assistant, you can wire up Plex webhooks to run the sync script automatically the moment Plex detects new music — no polling, no always-running process.

**Requires Plex Pass** (webhooks are a Plex Pass feature).

```
New music added to folder
    → Plex scans library
        → Plex fires library.new webhook
            → Home Assistant receives webhook
                → Home Assistant runs sync script
                    → Smart playlist created in Plex
```

### How it works

Plex fires a `library.new` webhook whenever it detects a new item during a library scan. The HA automation receives this, extracts the folder name from the file path, and calls the sync script for that folder only — using `--no-scan` since Plex just finished scanning.

The automation only acts on files whose path starts with your configured `base_path` (equivalent to `SMART_PLAYLIST_FOLDERS`), so it won't create playlists for other library locations.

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

**3. Import the automation**

Settings → Automations → ⋮ → Import YAML → paste contents of `home-assistant/automation-plex-new-music.yaml`.

Then update the `base_path` variable to match your music folder path (forward slashes, all lowercase, no trailing slash):

```yaml
- variables:
    base_path: "m:/music/youtube"   # ← update this
```

This must match `SMART_PLAYLIST_FOLDERS` in your `.env` (same path, just normalised).

**4. Register the webhook in Plex**

Settings → Webhooks → Add Webhook:

```
http://<your-ha-ip>:8123/api/webhook/plex-new-music
```

From this point, a new smart playlist is created within seconds of Plex completing its scan of a new folder.

---

## Troubleshooting

**Playlists are being created for folders I didn't want**
You have multiple root locations in your Plex Music library and haven't set `SMART_PLAYLIST_FOLDERS`. Set it to the full path of the location you want playlists for (e.g. `M:\music\youtube`). Only subfolders under that path will get playlists.

**HA automation creates playlists for folders from the wrong library location**
Update the `base_path` variable inside the automation to the correct path (forward slashes, lowercase, no trailing slash). It must match `SMART_PLAYLIST_FOLDERS` in your `.env`.

**"not yet indexed by Plex — try without --no-scan"**
The folder exists on disk but Plex hasn't scanned it yet. Run without `--no-scan` to trigger a scan first.

**"Warning: created 'X' but playlist has 0 tracks"**
The playlist was created but contains no tracks. Usually means Plex hasn't finished indexing the folder yet. Wait a moment and re-run with `--force`.

**"Note: SMART_PLAYLIST_FOLDERS is set but ignored in single-folder mode"**
Expected. When you name a specific folder on the command line, the location filter is bypassed and the playlist is always created. Only `all` mode respects `SMART_PLAYLIST_FOLDERS`.

**"Warning: library has X tracks but only 50000 were fetched"**
Your library exceeds the 50,000-track fetch limit used when filtering by `SMART_PLAYLIST_FOLDERS`. Some folders may be missed. Open a GitHub issue to request pagination support.

**"cannot reach Plex at http://..."**
Check `PLEX_URL` is correct and Plex is running. If accessing remotely, ensure the port is reachable from the machine running the script.

**"Plex returned 401 — check PLEX_TOKEN"**
Your token is invalid or expired. Retrieve a fresh one from Plex (see Setup step 2).

**Scan times out**
Increase `SCAN_TIMEOUT` in your `.env`. Large libraries can take several minutes to scan.

---

## How the filter works (technical detail)

Plex smart playlists use a URI-based filter stored internally. This script uses Plex's **folder browser API** (`/library/sections/{id}/folder`) to get a unique `parent` ID for each subfolder, then creates a smart playlist pointing at that ID:

```
server://{machine_id}/com.plexapp.plugins.library
  /library/sections/{id}/folder?parent={parent_id}
```

This approach was chosen over alternatives for a specific reason:

| Approach | Why it doesn't work |
|---|---|
| `track.location` filter | Only works when each subfolder is added as a separate Plex library location — not a folder within a location |
| `media.part.file` filter | Plex does not expose this as a filterable field in smart playlists |
| **Folder browser `parent` ID** (this script) | Works with any library layout, any number of locations ✓ |

The folder browser API returns a flat list of all top-level subfolders across all library locations. When `SMART_PLAYLIST_FOLDERS` is set, the script queries all tracks (`/library/sections/{id}/all?type=10`) and inspects their file paths to determine which subfolders belong to the configured location — this is the only reliable way to distinguish folders across multiple root locations.

No local filesystem access is required at any point. All discovery is done through the Plex API, which means the script runs correctly from any machine that can reach your Plex server — including Home Assistant on a different machine from your media files.

---

## License

MIT
