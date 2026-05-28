# CLAUDE.md

## Project: Plex Smart Playlist Sync

Automatically creates and maintains Plex smart playlists from the folder structure under `M:\metube\audio`. Each subfolder becomes a smart playlist that auto-updates as new tracks are added.

### Key Files

| File | Purpose |
|---|---|
| `sync_plex_smart_playlists.py` | Main script — `PlexClient` class + CLI entrypoint |
| `.env` | Local config (not committed) |
| `.env.example` | Template for public sharing |
| `requirements.txt` | Python dependencies (`requests` only) |
| `home-assistant/automation-plex-new-music.yaml` | HA webhook automation — triggers sync on `library.new` Plex event |

### How It Works

1. Connects to Plex using `PLEX_URL` + `PLEX_TOKEN`
2. Optionally triggers a library scan and polls until complete
3. Fetches the folder browser map (`GET /library/sections/{id}/folder`) to get a `{folder_name: parent_id}` mapping. If `SMART_PLAYLIST_FOLDERS` is set, does a two-step browse: first finds the named root folder's `parent_id`, then browses its children — scoping to a single library location when multiple exist.
4. Determines folders to process — in "all" mode, uses the Plex folder map directly (no filesystem access required); in single-folder mode, optionally validates the path on disk if `AUDIO_BASE_PATH` is set
5. Creates smart playlists using the folder browser URI: `server://{machine_id}/com.plexapp.plugins.library/library/sections/{id}/folder?parent={parent_id}`
6. Validates each playlist has > 0 tracks after creation

### Plex API Notes

- **Filter approach**: Uses the folder browser `parent` ID (not `track.location` or `media.part.file`). The `track.location` approach only works when each subfolder is added as a separate library location — the folder browser approach works with any library configuration.
- **XML for folder map**: `GET /library/sections` omits `Location` elements in JSON; the folder browser endpoint (`/folder`) must be fetched without `Accept: application/json`.
- **Smart playlist URI**: Plex internally stores URIs as `library://x/directory/...` regardless of the `server://` format sent on creation.

### .env Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `PLEX_URL` | ✅ | — | Plex server URL e.g. `http://10.1.1.235:32400` |
| `PLEX_TOKEN` | ✅ | — | Plex auth token |
| `PLEX_MUSIC_LIBRARY` | ✅ | — | Library section name e.g. `Music` |
| `AUDIO_BASE_PATH` | ❌ | — | Root path containing playlist folders. Only needed for local path validation in single-folder CLI mode. Omit when running on a remote machine (e.g. Home Assistant). |
| `SMART_PLAYLIST_FOLDERS` | ❌ | — | Folder name (not full path) that scopes the Plex folder browse. Only needed when the Music library has multiple root locations. e.g. `audio` scopes to the `audio` subfolder within the library. |
| `SCAN_TIMEOUT` | ❌ | `120` | Seconds to wait for library scan |

### Skill

`/plex-smart-list` is registered as a global Claude Code skill at `~/.claude/commands/plex-smart-list.md`. It runs `sync_plex_smart_playlists.py` with whatever arguments are passed.

### Home Assistant Integration

`home-assistant/automation-plex-new-music.yaml` is a HA webhook automation that fires on Plex's `library.new` event. When Plex detects new music during a scan, it POSTs to HA, which extracts the folder name from the track file path and calls the sync script with `--no-scan`. The script runs on the HA machine — no `AUDIO_BASE_PATH` needed since folder lists come from the Plex API. Requires Plex Pass (webhooks are a Plex Pass feature).

---

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
