"""Spotify playlist read access through Authorization Code with PKCE."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
from .companion_client import atomic_private_json

REDIRECT = 'http://127.0.0.1:8888/callback'


def request_json(url, *, form=None, token=None):
    headers = {}
    data = None
    if form is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
        data = urlencode(form).encode()
    if token:
        headers['Authorization'] = 'Bearer ' + token
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=15) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 429:
            raise ValueError('Spotify is rate-limiting requests. Wait a moment before refreshing.') from None
        if error.code == 403:
            raise ValueError('Spotify denied playlist access. Check that this account is allowed in your Developer app.') from None
        raise ValueError('Spotify authorization failed. Connect the library again.') from None


class SpotifyAccount:
    def __init__(self, home):
        self.path = home / '.config/bmo/spotify-library-account.json'

    def saved(self):
        try:
            return json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def authorize(self, client_id, open_url, cancelled):
        if not re.fullmatch(r'[A-Za-z0-9]{32}', client_id):
            raise ValueError('Enter the Client ID from your Spotify Developer app.')
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        result = {}
        class Handler(BaseHTTPRequestHandler):
            timeout = 5
            def log_message(self, *args):
                pass
            def do_GET(self):
                parsed = urlsplit(self.path)
                values = parse_qs(parsed.query)
                returned = values.get('state', [''])[0]
                if parsed.path != '/callback' or not returned.isascii() or not secrets.compare_digest(returned, state):
                    self.send_error(400)
                    return
                result.update({key: value[0] for key, value in values.items()})
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.end_headers()
                self.wfile.write(b'Return to BMO to see whether your playlists connected.')
        try:
            server = HTTPServer(('127.0.0.1', 8888), Handler)
        except OSError:
            raise ValueError('Port 8888 is busy. Close the other sign-in window and try again.') from None
        with server:
            server.timeout = .4
            query = dict(client_id=client_id, response_type='code', redirect_uri=REDIRECT,
                         scope='playlist-read-private playlist-read-collaborative', state=state,
                         code_challenge_method='S256', code_challenge=challenge, show_dialog='true')
            open_url('https://accounts.spotify.com/authorize?' + urlencode(query))
            deadline = time.monotonic() + 300
            while not result and not cancelled.is_set() and time.monotonic() < deadline:
                server.handle_request()
        if cancelled.is_set() or not result.get('code'):
            raise ValueError('Spotify library sign-in was cancelled or timed out.')
        tokens = request_json('https://accounts.spotify.com/api/token', form=dict(
            grant_type='authorization_code', code=result['code'], client_id=client_id,
            redirect_uri=REDIRECT, code_verifier=verifier))
        self.save(client_id, tokens)

    def save(self, client_id, tokens, previous=None):
        saved = dict(previous or {}, **tokens, client_id=client_id,
                     expires=time.time() + int(tokens['expires_in']))
        if not saved.get('refresh_token'):
            raise ValueError('Spotify did not grant a renewable playlist session.')
        atomic_private_json(self.path, saved)
        return saved

    def access(self):
        account = self.saved()
        if not account.get('access_token'):
            raise ValueError('Connect your Spotify library first.')
        if account.get('expires', 0) < time.time() + 60:
            tokens = request_json('https://accounts.spotify.com/api/token', form=dict(
                grant_type='refresh_token', refresh_token=account['refresh_token'],
                client_id=account['client_id']))
            account = self.save(account['client_id'], tokens, account)
        return account

    def collection_uri(self):
        account = self.access()
        if account.get('collection_uri'):
            return account['collection_uri']
        profile = request_json('https://api.spotify.com/v1/me', token=account['access_token'])
        user_id = profile.get('id', '')
        if not re.fullmatch(r'[A-Za-z0-9_.@-]+', user_id):
            raise ValueError('Spotify did not return a valid account identifier.')
        account['collection_uri'] = 'spotify:user:' + user_id + ':collection'
        atomic_private_json(self.path, account)
        return account['collection_uri']

    def playlists(self):
        account = self.access()
        items = []
        url = 'https://api.spotify.com/v1/me/playlists?limit=50'
        visited = set()
        while url:
            parsed = urlsplit(url)
            if (parsed.scheme != 'https' or parsed.netloc != 'api.spotify.com'
                    or parsed.path != '/v1/me/playlists' or url in visited):
                raise ValueError('Spotify returned an unexpected library page.')
            visited.add(url)
            data = request_json(url, token=account['access_token'])
            for item in data.get('items', []):
                if item and item.get('uri') and item.get('name'):
                    items.append({'name': item['name'], 'uri': item['uri']})
            url = data.get('next')
        return items
