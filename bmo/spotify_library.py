"""User-selected playlist shortcuts. Playback stays on the local Soloist player."""
import json
import re
import threading
from urllib.parse import urlsplit
from .companion_client import atomic_private_json


def playlist_uri(value):
    value = value.strip()
    if re.fullmatch(r'spotify:playlist:[A-Za-z0-9]{22}', value):
        return value
    parsed = urlsplit(value)
    if parsed.scheme == 'https' and parsed.hostname == 'open.spotify.com':
        match = re.fullmatch(r'/(?:intl-[a-z]+/)?playlist/([A-Za-z0-9]{22})/?', parsed.path)
        if match:
            return 'spotify:playlist:' + match[1]
    raise ValueError('Paste a Spotify playlist link or playlist URI.')


class PlaylistLibrary:
    def __init__(self, home):
        self.path = home / '.config/bmo/spotify-playlists.json'
        self.lock = threading.RLock()

    def items(self):
        try:
            records = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []
        if not isinstance(records, list):
            return []
        valid = []
        for item in records:
            try:
                uri = playlist_uri(item['uri'])
                name = str(item['name']).strip()[:100]
                if name and uri not in {record['uri'] for record in valid}:
                    valid.append({'name': name, 'uri': uri})
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        return valid

    def add(self, name, uri):
        self.add_many([{'name': name, 'uri': uri}])

    def add_many(self, records):
        validated = []
        for record in records:
            uri = playlist_uri(record['uri'])
            name = record['name'].strip()[:100]
            if not name:
                raise ValueError('Give the playlist a name.')
            validated.append({'name': name, 'uri': uri})
        with self.lock:
            items = {item['uri']: item for item in self.items()}
            previous = list(items.values())
            for item in validated:
                items[item['uri']] = item
            updated = list(items.values())
            if updated != previous:
                atomic_private_json(self.path, updated)

    def remove(self, uri):
        with self.lock:
            atomic_private_json(self.path, [item for item in self.items() if item['uri'] != uri])
