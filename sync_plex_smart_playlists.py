#!/usr/bin/env python3
"""
sync_plex_smart_playlists.py

Creates Plex smart playlists from your music library's folder structure.
Each playlist filters tracks by folder path so it auto-updates as files are added.

Usage:
    python sync_plex_smart_playlists.py                     # sync all folders
    python sync_plex_smart_playlists.py "90's Hits"         # single folder
    python sync_plex_smart_playlists.py all                 # sync all (explicit)
    python sync_plex_smart_playlists.py all --force         # overwrite existing
    python sync_plex_smart_playlists.py all --dry-run       # preview, no changes
    python sync_plex_smart_playlists.py all --no-scan       # skip library scan

Required .env variables (in same directory as this script):
    PLEX_URL            e.g. http://192.168.1.100:32400
    PLEX_TOKEN          your Plex authentication token
    PLEX_MUSIC_LIBRARY  name of the Plex Music library section (e.g. Music)

Optional .env variables:
    SMART_PLAYLIST_FOLDERS  full path of the library location whose folders get playlists
                        (only needed when the Music library has multiple root locations)
    SCAN_TIMEOUT        seconds to wait for library scan to finish (default: 120)
"""

USAGE_EXAMPLES = """
examples:
    python sync_plex_smart_playlists.py
    python sync_plex_smart_playlists.py "90's Hits"
    python sync_plex_smart_playlists.py all --force
    python sync_plex_smart_playlists.py all --dry-run
    python sync_plex_smart_playlists.py all --no-scan
"""

import sys
import time
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import requests

ENV_PATH = Path(__file__).parent / ".env"


def load_env(path=ENV_PATH):
    env = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    except FileNotFoundError:
        print(f"Error: .env file not found at {path}", file=sys.stderr)
        sys.exit(1)
    return env


class PlexClient:
    def __init__(self, base_url, token, request_timeout=30):
        self.base_url = base_url.rstrip("/")
        self.request_timeout = request_timeout
        self.headers = {
            "X-Plex-Token": token,
            "Accept": "application/json",
        }

    def _get(self, path, params=None):
        r = requests.get(f"{self.base_url}{path}", headers=self.headers,
                         params=params, timeout=self.request_timeout)
        r.raise_for_status()
        return r.json()

    def _post(self, path, params=None):
        r = requests.post(f"{self.base_url}{path}", headers=self.headers,
                          params=params, timeout=self.request_timeout)
        r.raise_for_status()
        return r.json()

    def _delete(self, path):
        r = requests.delete(f"{self.base_url}{path}", headers=self.headers,
                            timeout=self.request_timeout)
        r.raise_for_status()

    def get_machine_id(self):
        data = self._get("/")
        return data["MediaContainer"]["machineIdentifier"]

    def get_section_id(self, library_name):
        data = self._get("/library/sections")
        sections = data["MediaContainer"].get("Directory", [])
        for section in sections:
            if section["title"] == library_name:
                return section["key"]
        available = ", ".join(f'"{s["title"]}"' for s in sections)
        raise ValueError(
            f"Library section '{library_name}' not found. Available: {available}"
        )

    def get_folder_map(self, section_id):
        """Return {folder_name: parent_id} by browsing the section's top-level folders."""
        xml_headers = {k: v for k, v in self.headers.items() if k != "Accept"}
        r = requests.get(
            f"{self.base_url}/library/sections/{section_id}/folder",
            headers=xml_headers,
            timeout=self.request_timeout,
        )
        r.raise_for_status()
        result = {}
        for item in ET.fromstring(r.text):
            title = item.get("title")
            key = item.get("key", "")
            if title and "parent=" in key:
                qs = parse_qs(urlparse(key).query)
                pid = qs.get("parent", [None])[0]
                if pid:
                    result[title] = pid
        return result

    def get_folders_for_location(self, section_id, location_path):
        """Return the set of folder names whose tracks live under location_path.

        Queries all tracks in the section and inspects their file paths to
        determine which top-level folder each belongs to. This works regardless
        of how many library locations exist or how Plex presents them.
        """
        norm = location_path.rstrip("/\\").replace("\\", "/").lower()
        print(f"  Fetching track list to filter by location '{location_path}'...")
        limit = 50000
        data = self._get(f"/library/sections/{section_id}/all", params={
            "type": 10,
            "X-Plex-Container-Start": 0,
            "X-Plex-Container-Size": limit,
        })
        mc = data["MediaContainer"]
        total = mc.get("totalSize", mc.get("size", 0))
        tracks = mc.get("Metadata", [])
        if len(tracks) >= limit:
            print(
                f"  Warning: library has {total} tracks but only {limit} were fetched — "
                f"some folders may be missed. Contact the developer to add pagination.",
                file=sys.stderr,
            )
        folders = set()
        for track in tracks:
            for media in track.get("Media", []):
                for part in media.get("Part", []):
                    file_path = part.get("file", "").replace("\\", "/")
                    if file_path.lower().startswith(norm + "/"):
                        folder = file_path[len(norm):].lstrip("/").split("/")[0]
                        if folder:
                            folders.add(folder)
        return folders

    def trigger_scan(self, section_id):
        r = requests.get(
            f"{self.base_url}/library/sections/{section_id}/refresh",
            headers=self.headers,
            timeout=self.request_timeout,
        )
        r.raise_for_status()

    def wait_for_scan(self, section_id, timeout=120):
        deadline = time.time() + timeout
        while time.time() < deadline:
            data = self._get("/library/sections")
            sections = data["MediaContainer"].get("Directory", [])
            section = next((s for s in sections if s["key"] == str(section_id)), None)
            if section is None or not section.get("refreshing"):
                return
            print("  Waiting for library scan to complete...")
            time.sleep(5)
        print(f"  Warning: scan did not complete within {timeout}s, continuing anyway.")

    def get_smart_playlists(self):
        data = self._get("/playlists", params={"playlistType": "audio", "smart": 1})
        items = data["MediaContainer"].get("Metadata", [])
        return {p["title"]: p["ratingKey"] for p in items}

    def create_smart_playlist(self, name, folder_parent_id, section_id, machine_id):
        # Filter via the folder browser URI — works with any library layout (single root
        # or individual folder locations). The parent ID uniquely identifies a subfolder
        # within the section and auto-updates as new files are added to it.
        filter_uri = (
            f"server://{machine_id}/com.plexapp.plugins.library"
            f"/library/sections/{section_id}/folder"
            f"?parent={folder_parent_id}"
        )
        data = self._post("/playlists", params={
            "type": "audio",
            "title": name,
            "smart": 1,
            "sectionID": section_id,
            "uri": filter_uri,
        })
        items = data["MediaContainer"].get("Metadata", [])
        return items[0]["ratingKey"] if items else None

    def get_track_count(self, playlist_id):
        data = self._get(f"/playlists/{playlist_id}/items")
        return data["MediaContainer"].get("size", 0)

    def delete_playlist(self, playlist_id):
        self._delete(f"/playlists/{playlist_id}")


def main():
    parser = argparse.ArgumentParser(
        description="Sync Plex smart playlists from audio folder structure.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=USAGE_EXAMPLES,
    )
    parser.add_argument(
        "folder", nargs="?", default="all",
        help='Folder name to sync, or "all" for everything (default: all)',
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Overwrite existing playlists",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview actions without making changes",
    )
    parser.add_argument(
        "--no-scan", action="store_true",
        help="Skip Plex library scan before syncing",
    )
    args = parser.parse_args()

    env = load_env()
    required = ["PLEX_URL", "PLEX_TOKEN", "PLEX_MUSIC_LIBRARY"]
    missing = [k for k in required if not env.get(k)]
    if missing:
        print(f"Error: missing required .env variables: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    try:
        scan_timeout = int(env.get("SCAN_TIMEOUT", "120"))
    except ValueError:
        print("Error: SCAN_TIMEOUT must be an integer (seconds)", file=sys.stderr)
        sys.exit(1)

    client = PlexClient(env["PLEX_URL"], env["PLEX_TOKEN"])

    print("Connecting to Plex...")
    try:
        machine_id = client.get_machine_id()
        section_id = client.get_section_id(env["PLEX_MUSIC_LIBRARY"])
    except requests.exceptions.ConnectionError:
        print(f"Error: cannot reach Plex at {env['PLEX_URL']}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"Error: Plex returned {e.response.status_code} — check PLEX_TOKEN", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"  Library: '{env['PLEX_MUSIC_LIBRARY']}' (section {section_id})")

    if not args.no_scan:
        if args.dry_run:
            print("Scan: [dry-run] would trigger library scan")
        else:
            print("Triggering library scan...")
            try:
                client.trigger_scan(section_id)
                client.wait_for_scan(section_id, timeout=scan_timeout)
            except requests.exceptions.ConnectionError:
                print(f"Error: lost connection to Plex during scan", file=sys.stderr)
                sys.exit(1)
            except requests.exceptions.HTTPError as e:
                print(f"Error: scan failed — Plex returned {e.response.status_code}", file=sys.stderr)
                sys.exit(1)
            print("  Scan complete.")

    # Determine folders to process
    sync_all = not args.folder or args.folder.lower() == "all"

    existing = client.get_smart_playlists()
    folder_map = client.get_folder_map(section_id)

    # In "all" mode, filter folder_map to only folders whose tracks live under
    # SMART_PLAYLIST_FOLDERS. Skipped in single-folder mode — if the user names
    # a folder explicitly, create the playlist regardless of which location it's in.
    if not sync_all and env.get("SMART_PLAYLIST_FOLDERS"):
        print(f"  Note: SMART_PLAYLIST_FOLDERS is set but ignored in single-folder mode")
    if sync_all and env.get("SMART_PLAYLIST_FOLDERS"):
        location_folders = client.get_folders_for_location(section_id, env["SMART_PLAYLIST_FOLDERS"])
        if not location_folders:
            print(
                f"Warning: SMART_PLAYLIST_FOLDERS '{env['SMART_PLAYLIST_FOLDERS']}' "
                f"matched no tracks — check the path is correct",
                file=sys.stderr,
            )
        folder_map = {k: v for k, v in folder_map.items() if k in location_folders}

    if sync_all:
        folders = sorted(folder_map.keys())
    else:
        folders = [args.folder]

    print(f"\nFolders to process: {len(folders)}")

    created = skipped = errors = 0

    for folder in folders:
        parent_id = folder_map.get(folder)

        # Plex webhooks can arrive before the folder browser endpoint has
        # indexed the newly added top-level folder. In single-folder webhook
        # mode we usually run with --no-scan, so briefly re-read the folder map
        # instead of failing a valid folder during that indexing race.
        if parent_id is None and not sync_all:
            for attempt in range(1, 13):
                print(
                    f"  '{folder}' not visible in Plex folder browser yet; "
                    f"retrying in 10s ({attempt}/12)..."
                )
                time.sleep(10)
                folder_map = client.get_folder_map(section_id)
                parent_id = folder_map.get(folder)
                if parent_id is not None:
                    print(f"  Found '{folder}' in Plex folder browser (parent {parent_id})")
                    break

        if parent_id is None:
            if sync_all:
                print(f"  Skipping '{folder}' (not yet indexed by Plex — try without --no-scan)")
            else:
                print(f"  Error: '{folder}' not found in Plex after waiting — check spelling and that Plex has scanned it")
            errors += 1
            continue

        if folder in existing:
            if args.force:
                if args.dry_run:
                    print(f"  [dry-run] would overwrite '{folder}' (parent {parent_id})")
                    created += 1
                else:
                    try:
                        client.delete_playlist(existing[folder])
                        playlist_id = client.create_smart_playlist(folder, parent_id, section_id, machine_id)
                        if playlist_id is None:
                            print(f"  Error: overwritten '{folder}' but Plex returned no playlist ID")
                            errors += 1
                        else:
                            track_count = client.get_track_count(playlist_id)
                            if track_count == 0:
                                print(f"  Warning: overwritten '{folder}' but playlist has 0 tracks — check library scan")
                                errors += 1
                            else:
                                print(f"  Overwritten: '{folder}' ({track_count} tracks)")
                                created += 1
                    except Exception as e:
                        print(f"  Error overwriting '{folder}': {type(e).__name__}: {e}")
                        errors += 1
            else:
                print(f"  Skipping '{folder}' (already exists, use --force to overwrite)")
                skipped += 1
        else:
            if args.dry_run:
                print(f"  [dry-run] would create '{folder}' (parent {parent_id})")
                created += 1
            else:
                try:
                    playlist_id = client.create_smart_playlist(folder, parent_id, section_id, machine_id)
                    if playlist_id is None:
                        print(f"  Error: created '{folder}' but Plex returned no playlist ID")
                        errors += 1
                    else:
                        track_count = client.get_track_count(playlist_id)
                        if track_count == 0:
                            print(f"  Warning: created '{folder}' but playlist has 0 tracks — check library scan")
                            errors += 1
                        else:
                            print(f"  Created: '{folder}' ({track_count} tracks)")
                            created += 1
                except Exception as e:
                    print(f"  Error creating '{folder}': {type(e).__name__}: {e}")
                    errors += 1

    suffix = " (dry-run)" if args.dry_run else ""
    print(f"\nDone{suffix}. Created: {created}  Skipped: {skipped}  Errors: {errors}")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
