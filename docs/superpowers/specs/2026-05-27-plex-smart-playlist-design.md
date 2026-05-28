# Plex Smart Playlist Sync — Design Spec

**Date:** 2026-05-27  
**Status:** Implemented

## Problem

Music is downloaded via youtube into playlist folders under a configured audio base path. Plex has these files in a Music library, but requires manual playlist management. The goal is to automate creation of Plex smart playlists — one per folder — so each playlist dynamically reflects its folder's contents as new files are added.

## Solution

A self-contained Python script (`sync_plex_smart_playlists.py`) + a global Claude Code skill (`/plex-smart-list`). The script talks directly to the Plex HTTP API using only the `requests` library. No Plex-specific Python packages required.

## Architecture

```
/plex-smart-list "Folder Name"
        │
        ▼
plex-smart-list.md (Claude Code global skill)
        │  runs
        ▼
sync_plex_smart_playlists.py
        │
        ├── load_env()          reads .env from script's own directory
        │
        └── PlexClient
              ├── GET /                          → machine identifier
              ├── GET /library/sections          → section ID for Music library
              ├── GET /library/sections/{id}/refresh  → trigger scan
              ├── GET /library/sections (poll)   → wait for scan complete
              ├── GET /playlists?smart=1         → list existing smart playlists
              ├── POST /playlists                → create smart playlist
              └── DELETE /playlists/{id}         → remove (for --force)
```

## Smart Playlist Filter

Plex smart playlists use a server URI encoding the filter criteria:

```
server://{machine_id}/com.plexapp.plugins.library/library/sections/{section_id}/all
  ?type=10
  &media.part.file>>={url_encoded_folder_path}
  &sort=titleSort:asc
```

- `type=10` — tracks
- `media.part.file>>` — Plex "contains" operator on the file path field
- No reference playlist required; the filter format is baked in

## Configuration (.env)

| Variable | Description |
|---|---|
| `PLEX_URL` | Plex server URL, e.g. `http://192.168.1.100:32400` |
| `PLEX_TOKEN` | Plex auth token |
| `AUDIO_BASE_PATH` | Absolute path to the music folder (each subdir → one playlist) |
| `PLEX_MUSIC_LIBRARY` | Plex library section name, e.g. `Music` |

The script resolves `.env` relative to its own file path (`Path(__file__).parent`), so it works when invoked from any working directory.

## CLI

```
python sync_plex_smart_playlists.py [folder] [--force] [--dry-run] [--no-scan]
```

| Arg | Behaviour |
|---|---|
| _(none)_ or `all` | Process all subdirectories |
| `"Folder Name"` | Process one folder only (quotes required for spaces/special chars) |
| `--force` | Overwrite existing playlists |
| `--dry-run` | Print what would happen, make no changes |
| `--no-scan` | Skip library scan (useful for frequent runs) |

## Key Decisions

- **Single file, `PlexClient` class** — clean API boundary, easy to port to other agents (Hermes etc.) by replacing only the client class
- **No python-dotenv** — `.env` parsed manually, zero extra dependencies beyond `requests`
- **Global skill** — available from any directory; script path is hardcoded in the skill file
- **Skip by default, `--force` to overwrite** — preserves manually created playlists
- **Scan with timeout** — polls for up to 120s; warns and continues if scan takes longer
