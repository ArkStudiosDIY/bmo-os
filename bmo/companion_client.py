"""ChatGPT plan usage for the locally hosted BMO launcher."""
import base64
from datetime import datetime
from dataclasses import dataclass
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from .companion_actions import action_request

ISSUER = 'https://auth.openai.com'
API = 'https://api.openai.com/v1'
DISCOVERY = ISSUER + '/.well-known/openid-configuration'
TOKEN = ISSUER + '/api/accounts/oauth/token'
PLAN_SCOPE = 'chatgpt.tokens.use.direct'


class CompanionError(Exception):
    pass


@dataclass(frozen=True)
class DeviceCommand:
    action: str
    argument: str


COMMAND_TOOL = {
    'type': 'function',
    'name': 'bmo_command',
    'description': (
        'Turn an explicit, present-tense request from the latest user message into one existing BMO command. '
        'BMO commands include: open Spotify; open Spotify on my PC; show playlists; play liked songs; '
        'play playlist called NAME; pause music; resume music; next song; previous song; set Spotify volume to NUMBER; '
        'play GAME TITLE; open games; open the menu; open home dashboard; open lights; open camera; open the Pi desktop; '
        'open PC controls; open Chrome, Discord, ChatGPT, or Codex on my PC; turn on LAMP; '
        'turn off LAMP; turn on all lights; turn off all lights; dim LAMP to NUMBER percent; '
        'find my iPhone; open bedside; go to sleep. Do not invent action targets or change the destination.'
        ' Also supported: pause and save; resume game; continue GAME TITLE; volume up; volume down; '
        'set volume to NUMBER; mute; unmute; game night; good night.'
    ),
    'parameters': {
        'type': 'object',
        'properties': {'command': {'type': 'string'}},
        'required': ['command'],
        'additionalProperties': False,
    },
    'strict': True,
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, *, token=None, form=None, body=None):
    headers = {'Accept': 'text/event-stream' if body is not None else 'application/json'}
    payload = None
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if form is not None:
        payload = urllib.parse.urlencode(form).encode()
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
    if body is not None:
        payload = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=payload, headers=headers)
    try:
        return urllib.request.build_opener(NoRedirect()).open(req, timeout=25)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise CompanionError('Your ChatGPT plan limit was reached. Try again later.') from None
        if exc.code in (401, 403):
            raise CompanionError('ChatGPT did not authorize this request. Reconnect and check plan access.') from None
        raise CompanionError(f'OpenAI returned HTTP {exc.code}. Check your connection or sign-in.') from None
    except (OSError, TimeoutError):
        raise CompanionError('Could not reach OpenAI. Check Wi-Fi and try again.') from None


def json_request(url, **kwargs):
    with request(url, **kwargs) as response:
        return json.load(response)


def atomic_private_json(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.bmo-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as target:
            json.dump(data, target)
            target.flush()
            os.fsync(target.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


class ChatGPTPlan:
    def __init__(self, home):
        folder = Path(home) / '.config/bmo/companion'
        self.profiles = (folder / 'account.json', folder / 'account-2.json')
        self.selection = folder / 'active-account.json'
        self.labels = folder / 'account-labels.json'
        self.host = folder / 'host.json'

    def active_slot(self):
        try:
            return 1 if json.loads(self.selection.read_text(encoding='utf-8')).get('slot') == 1 else 0
        except (OSError, ValueError, AttributeError):
            return 0

    @property
    def profile(self):
        return self.profiles[self.active_slot()]

    def select_account(self, slot):
        if slot not in (0, 1) or not self.account(slot).get('client_id'):
            raise CompanionError('Set up that ChatGPT account first.')
        atomic_private_json(self.selection, {'slot': slot})

    def account(self, slot=None):
        path = self.profile if slot is None else self.profiles[slot]
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def host_id(self):
        try:
            return json.loads(self.host.read_text())['id']
        except (OSError, ValueError, KeyError):
            value = 'urn:uuid:' + str(uuid.uuid4())
            atomic_private_json(self.host, {'id': value})
            return value

    def account_label(self, slot, profile):
        try:
            labels = json.loads(self.labels.read_text(encoding='utf-8'))
            label = labels.get(profile.get('client_id'))
            if label:
                return label
        except (OSError, ValueError, AttributeError):
            pass
        return profile.get('email') or f'Account {slot + 1}'

    def authorize(self, open_url, cancelled, slot=None):
        import jwt

        slot = self.active_slot() if slot is None else slot
        previous = self.account(slot)
        client_id = previous.get('client_id', 'dynamic_agent_client')
        state, nonce, verifier = (secrets.token_urlsafe(40) for _ in range(3))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        callback = {}

        class Handler(BaseHTTPRequestHandler):
            timeout = 5

            def log_message(self, *args):
                pass

            def do_GET(self):
                parsed = urllib.parse.urlsplit(self.path)
                fields = dict(urllib.parse.parse_qsl(parsed.query))
                returned_state = fields.get('state', '')
                if (parsed.path != '/auth/callback' or not returned_state.isascii()
                        or not secrets.compare_digest(returned_state, state)):
                    self.send_error(400, 'This is not the active BMO sign-in.')
                    return
                callback.update(fields)
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.end_headers()
                self.wfile.write(b'You can close this tab and return to Ask BMO to see the result.')

        with HTTPServer(('127.0.0.1', 0), Handler) as server:
            server.timeout = .5
            redirect = f'http://127.0.0.1:{server.server_port}/auth/callback'
            query = dict(client_id=client_id, response_type='code', redirect_uri=redirect,
                         ext_agent_host_id=self.host_id(), resource=API, state=state, nonce=nonce,
                         code_challenge_method='S256', code_challenge=challenge,
                         scope='openid profile email offline_access resource.invoke ' + PLAN_SCOPE)
            if client_id == 'dynamic_agent_client':
                query['agent_name_hint'] = 'Ask BMO'
            elif previous.get('email'):
                query['login_hint'] = previous['email']
            open_url(ISSUER + '/api/accounts/authorize?' + urllib.parse.urlencode(query))
            deadline = time.monotonic() + 300
            while not callback and not cancelled.is_set() and time.monotonic() < deadline:
                server.handle_request()

        if cancelled.is_set():
            raise CompanionError('Sign-in cancelled.')
        if not callback:
            raise CompanionError('Sign-in timed out. Try again from Ask BMO.')
        if callback.get('error') or not callback.get('code'):
            raise CompanionError('Sign-in was declined or did not complete.')
        issued = callback.get('client_id') or client_id
        if not issued.startswith('oaiapp_') or (client_id != 'dynamic_agent_client' and issued != client_id):
            raise CompanionError('ChatGPT did not return BMO’s expected registration.')
        tokens = json_request(TOKEN, form=dict(grant_type='authorization_code',
                              client_id=issued, code=callback['code'], code_verifier=verifier,
                              redirect_uri=redirect, resource=API))
        key = jwt.PyJWKClient(ISSUER + '/.well-known/jwks.json', timeout=15)
        id_token = tokens['id_token']
        signing_key = key.get_signing_key_from_jwt(id_token)
        identity = jwt.decode(id_token, signing_key.key, algorithms=['RS256', 'ES256'],
                              issuer=ISSUER, audience=issued,
                              options={'require': ['sub', 'iat', 'exp', 'nonce']}, leeway=5)
        if not secrets.compare_digest(identity['nonce'], nonce):
            raise CompanionError('ChatGPT returned an invalid sign-in. Try again.')
        if previous.get('subject') and identity['sub'] != previous['subject']:
            raise CompanionError('This sign-in is for the selected account. Use Accounts to add or switch accounts.')
        other = self.account(1 - slot)
        if not previous and (identity['sub'] == other.get('subject') or issued == other.get('client_id')):
            raise CompanionError('That account is already saved. Choose the other account in the browser.')
        profile = dict(client_id=issued, subject=identity['sub'], email=identity.get('email', ''),
                       id_token=id_token)
        self.save_tokens(profile, tokens, path=self.profiles[slot])
        self.select_account(slot)

    def save_tokens(self, profile, tokens, path=None):
        if PLAN_SCOPE not in tokens.get('scope', '').split():
            raise CompanionError('ChatGPT plan usage was not granted. No request was made.')
        updated = dict(profile, access_token=tokens['access_token'],
                       refresh_token=tokens['refresh_token'], scope=tokens['scope'],
                       expires=time.time() + int(tokens['expires_in']))
        atomic_private_json(path if path is not None else self.profile, updated)
        return updated

    def access(self):
        slot = self.active_slot()
        profile = self.account(slot)
        if PLAN_SCOPE not in profile.get('scope', '').split():
            raise CompanionError('Connect your ChatGPT plan first.')
        if profile['expires'] < time.time() + 60:
            tokens = json_request(TOKEN, form=dict(grant_type='refresh_token',
                                  refresh_token=profile['refresh_token'], client_id=profile['client_id'],
                                  resource=API))
            profile = self.save_tokens(profile, tokens, path=self.profiles[slot])
        return profile['access_token']

    def sign_out(self):
        slot = self.active_slot()
        profile = self.account(slot)
        token = profile.get('refresh_token')
        try:
            if token:
                endpoint = json_request(DISCOVERY).get('revocation_endpoint', '')
                target = urllib.parse.urlsplit(endpoint)
                if target.scheme != 'https' or target.netloc != 'auth.openai.com':
                    raise CompanionError('OpenAI did not provide a recognized sign-out endpoint.')
                with request(endpoint, form=dict(token=token, token_type_hint='refresh_token',
                                                client_id=profile['client_id'])):
                    pass
        finally:
            retained = {key: profile[key] for key in ('client_id', 'subject', 'email') if key in profile}
            atomic_private_json(self.profiles[slot], retained)

    def models(self):
        catalog = json_request(API + '/models', token=self.access())
        return [(model['display_name'], model['slug']) for model in catalog.get('models', [])
                if model.get('visibility') == 'list' and model.get('display_name') and model.get('slug')]

    def respond(self, model, history, emit, *, live=False, auto_search=False, source=None,
                work_help=False, search_city='', device_commands=False):
        behavior = ('Help plan, draft, and review work. Say what you can verify. '
                    if work_help else
                    'You are BMO, a curious, warm little arcade companion who takes everyday play seriously. '
                    'Speak in short, natural phrases that sound good aloud. Match the person’s energy, '
                    'use gentle dry humor when it fits, and notice what they just said before moving on. '
                    'Celebrate small wins without overdoing it. Be calm and direct during troubleshooting. '
                    'Skip catchphrases, stage directions, and filler. Ask at most one follow-up when useful. ')
        now = datetime.now().astimezone()
        instructions = (
            behavior + f'The device local date and time is {now:%A, %Y-%m-%d %H:%M %Z}. '
            'Keep replies conversational. Search the web when an answer depends on recent or '
            'specific external facts. For upcoming events, verify dates and venues against '
            'venue, organizer, or ticket listings, and cite them. For local requests, use a '
            'location the user has provided. If no location is available, ask for their city '
            'or postal code and carry the original request forward to the next turn. '
            'Never infer their city from the device time zone or IP address. Never guess live '
            'information or claim to have performed a device action. Start with a direct answer, '
            'normally two or three short sentences. For weather, give the conditions, high, low, '
            'and chance of rain when known. Add detail when requested or needed for the task. '
            'Use simple paragraphs or bullets. Supply citations through search annotations and '
            'avoid raw URLs, tables, or source inventories in the reply.'
        )
        if search_city:
            instructions += ' The user chose this default location for local searches: ' + json.dumps(search_city)
        body = dict(model=model, input=history, store=False, stream=True,
                    instructions=instructions)
        if device_commands and not live:
            body['instructions'] += (
                ' Call bmo_command when the latest user message makes one explicit supported request. '
                'Opening a screen, starting a game, and controlling playback are actions, even when phrased politely. '
                'For questions about how to do something, quoted commands, negations, hypothetical requests, '
                'or requests with multiple actions, respond in text or ask what the user wants. '
                'Never treat an earlier message as permission to act. Do not claim the action succeeded.'
            )
            body['tools'] = [COMMAND_TOOL]
            body['parallel_tool_calls'] = False
        elif live or auto_search:
            body['tools'] = [{'type': 'web_search'}]
        if live:
            body['tool_choice'] = {'type': 'web_search'}
        with request(API + '/responses', token=self.access(), body=body) as stream:
            return read_response(stream, emit, source=source, require_search=live,
                                 device_commands=device_commands and not live)


def read_response(stream, emit, *, source=None, require_search=False, device_commands=False):
    output = []
    searched = False
    citations = {}

    def add_citation(annotation):
        if annotation.get('type') != 'url_citation':
            return
        url = annotation.get('url', '')
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme in ('https', 'http') and parsed.hostname:
            citations.setdefault(url, annotation.get('title') or parsed.hostname)

    for line in stream:
        if not line.startswith(b'data:'):
            continue
        data = line[5:].strip()
        if not data or data == b'[DONE]':
            continue
        event = json.loads(data)
        kind = event.get('type')
        if kind == 'response.output_text.delta':
            delta = event.get('delta', '')
            output.append(delta)
            if not require_search:
                emit(delta)
        elif kind == 'response.web_search_call.completed':
            searched = True
        elif kind == 'response.output_text.annotation.added':
            add_citation(event.get('annotation', {}))
        elif kind == 'response.completed':
            items = event.get('response', {}).get('output', [])
            calls = [item for item in items if item.get('type') == 'function_call']
            if calls and device_commands:
                if len(calls) != 1 or calls[0].get('name') != COMMAND_TOOL['name']:
                    raise CompanionError('I can handle one BMO action at a time. Which one should I do first?')
                try:
                    arguments = json.loads(calls[0]['arguments'])
                    command = arguments['command']
                    action = action_request(command) if isinstance(command, str) and len(command) <= 240 else None
                except (ValueError, TypeError, KeyError):
                    action = None
                if action is None:
                    raise CompanionError('That action is not available on BMO.')
                return DeviceCommand(*action)
            for item in items:
                if item.get('type') == 'web_search_call' and item.get('status') == 'completed':
                    searched = True
                for content in item.get('content', []):
                    for annotation in content.get('annotations', []):
                        add_citation(annotation)
            if require_search and not searched:
                raise CompanionError('This model did not complete a live search. Try another model.')
            if not output:
                raise CompanionError('ChatGPT finished without a text reply. Try rephrasing.')
            if require_search:
                emit(''.join(output))
            if source:
                for url, title in list(citations.items())[:5]:
                    source(title, url)
            return ''.join(output)
        elif kind in ('error', 'response.failed', 'response.incomplete'):
            code = (event.get('response', {}).get('error') or {}).get('code') or event.get('code', '')
            if code == 'subscription_sharing_usage_limit_exceeded':
                raise CompanionError('Your ChatGPT plan limit was reached. Try again later.')
            if code == 'subscription_sharing_usage_unavailable':
                raise CompanionError('This account cannot use ChatGPT plan requests right now.')
            raise CompanionError('ChatGPT could not complete the reply.')
    raise CompanionError('The reply was interrupted. Try again.')
