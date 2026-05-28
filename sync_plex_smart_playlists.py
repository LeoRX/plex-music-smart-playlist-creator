#!/usr/bin/env python3
"""
sync_plex_smart_playlists.py

Creates Plex smart playlists for each folder in the configured audio base path.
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
    AUDIO_BASE_PATH     path to folder containing your music playlist directories
                        (only needed for local path validation in single-folder mode)
    SMART_PLAYLIST_FOLDERS     folder name (not full path) to scope the Plex folder browse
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

    def get_folder_map(self, section_id, root_folder=None):
        """Return {folder_name: parent_id} for playlist folders.

        If root_folder is given, first locates that folder at the library root,
        then browses its children. Use this when the Music library has multiple
        root locations and you want to scope to a specific one (SMART_PLAYLIST_FOLDERS).
        When root_folder is None, browses the library root directly — correct for
        single-root libraries.
        """
        xml_headers = {k: v for k, v in self.headers.items() if k != "Accept"}

        def _browse(parent_id=None):
            params = {"parent": parent_id} if parent_id is not None else {}
            r = requests.get(
                f"{self.base_url}/library/sections/{section_id}/folder",
                headers=xml_headers,
                params=params,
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

        if root_folder:
            root_map = _browse()
            if root_folder not in root_map:
                available = ", ".join(f"'{k}'" for k in sorted(root_map))
                raise ValueError(
                    f"SMART_PLAYLIST_FOLDERS '{root_folder}' not found in library. "
                    f"Available: {available}"
                )
            return _browse(parent_id=root_map[root_folder])

        return _browse()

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

    audio_base = Path(env["AUDIO_BASE_PATH"]) if env.get("AUDIO_BASE_PATH") else None
    if audio_base is not None and not audio_base.exists():
        print(f"Error: AUDIO_BASE_PATH does not exist: {audio_base}", file=sys.stderr)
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
    # folder_map: {folder_name: parent_id} from Plex's folder browser
    # Scoped to SMART_PLAYLIST_FOLDERS if set, otherwise browses the library root.
    try:
        folder_map = client.get_folder_map(section_id, root_folder=env.get("SMART_PLAYLIST_FOLDERS"))
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if sync_all:
        # Derive folder list from Plex — no filesystem access needed
        folders = sorted(folder_map.keys())
    else:
        if audio_base is not None:
            target = audio_base / args.folder
            if not target.is_dir():
                print(f"Error: folder not found: {target}", file=sys.stderr)
                sys.exit(1)
        folders = [args.folder]

    print(f"\nFolders to process: {len(folders)}")

    created = skipped = errors = 0

    for folder in folders:
        parent_id = folder_map.get(folder)

        if parent_id is None:
            if sync_all:
                # Shouldn't happen — folder_map drives the list in all-mode
                print(f"  Skipping '{folder}' (not yet indexed by Plex — try without --no-scan)")
            elif audio_base is None:
                # No local path to validate against — folder name came from the user
                print(f"  Error: '{folder}' not found in Plex — check spelling and that Plex has scanned it")
            else:
                print(f"  Skipping '{folder}' (not yet indexed by Plex — try without --no-scan)")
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
