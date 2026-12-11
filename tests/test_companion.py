import io
import json
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bmo.companion_client import ChatGPTPlan, CompanionError, DeviceCommand, PLAN_SCOPE, read_response
from bmo.companion_weather import forecast, weather_question
from bmo.companion_actions import action_request, command_candidate, matching_games
from bmo.companion_format import reply_document, spoken_reply
from bmo.spotify_library import PlaylistLibrary, playlist_uri
from bmo.spotify_account import SpotifyAccount


def sse(*events):
    return io.BytesIO(b''.join(b'data: ' + json.dumps(event).encode() + b'\n\n' for event in events))


class CompanionTests(unittest.TestCase):
    def test_playlist_links_are_validated_and_shortcuts_deduplicated(self):
        uri = 'spotify:playlist:37i9dQZF1DXcBWIGoYBM5M'
        self.assertEqual(playlist_uri('https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M?si=example'), uri)
        with self.assertRaises(ValueError):
            playlist_uri('https://example.com/playlist/37i9dQZF1DXcBWIGoYBM5M')
        with tempfile.TemporaryDirectory() as folder:
            library = PlaylistLibrary(Path(folder))
            library.add('Road trip', uri)
            library.add('Road trip', uri)
            library.add('Travel', uri)
            self.assertEqual(library.items(), [{'name': 'Travel', 'uri': uri}])
        self.assertEqual(action_request('Play my playlist called Road Trip.'), ('music_playlist', 'road trip'))
        self.assertEqual(action_request('Pause the music.'), ('music', 'pause'))
        self.assertEqual(action_request('Set Spotify volume to 25 percent.'), ('music_volume', '25'))
        self.assertEqual(action_request('Hey BMO, play my liked songs.'), ('music', 'liked'))
        self.assertEqual(action_request('Open Discord on my PC.'), ('pc_app', 'discord'))
        self.assertEqual(action_request('Launch Codex.'), ('pc_app', 'chatgpt'))
        self.assertEqual(action_request('Open Spotify.'), ('spotify', ''))
        self.assertEqual(action_request('Open Spotify on my computer.'), ('pc_app', 'spotify'))

    def test_spotify_refresh_pagination_and_native_liked_collection(self):
        with tempfile.TemporaryDirectory() as folder:
            account = SpotifyAccount(Path(folder))
            account.save('app', dict(access_token='old', refresh_token='refresh', expires_in=-100))
            next_page = 'https://api.spotify.com/v1/me/playlists?offset=50&limit=50'
            with patch('bmo.spotify_account.request_json', side_effect=[
                dict(access_token='fresh', expires_in=3600),
                dict(items=[dict(name='First', uri='spotify:playlist:' + 'a' * 22)], next=next_page),
                dict(items=[None, dict(name='Second', uri='spotify:playlist:' + 'b' * 22)], next=None),
                dict(id='user123'),
            ]) as request:
                self.assertEqual(len(account.playlists()), 2)
                self.assertEqual(account.collection_uri(), 'spotify:user:user123:collection')
                self.assertEqual(account.collection_uri(), 'spotify:user:user123:collection')
                self.assertEqual(request.call_count, 4)
                self.assertEqual(request.call_args_list[1].kwargs['token'], 'fresh')
            self.assertEqual(account.saved()['refresh_token'], 'refresh')
            with patch('bmo.spotify_account.request_json', return_value=dict(items=[], next='https://example.com/steal')) as request:
                with self.assertRaisesRegex(ValueError, 'unexpected library page'):
                    account.playlists()
                self.assertEqual(request.call_count, 1)

    def test_search_markup_is_formatted_and_never_spoken(self):
        from PyQt5.QtWidgets import QApplication
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        app = QApplication.instance() or QApplication([])
        document = reply_document(
            '**Rain** at 56°F. \ue200forecast\ue202turn1forecast0\ue201 '
            '([Weather station](https://example.com))\n\n'
            '- High is 62°F.\n- Rain chance is 75%.\n- The weekend will be warmer.'
        )
        text = document.toPlainText()
        self.assertIn('Rain at 56°F.', text)
        self.assertNotRegex(text, r'\*|https?://|turn1forecast|Weather station')
        speech = spoken_reply(text)
        self.assertIn('56 degrees Fahrenheit', speech)
        self.assertIn('75 percent', speech)
        self.assertTrue(speech.endswith('The rest is on screen.'))
        self.assertNotIn('weekend', speech)

    def test_local_actions_require_a_direct_command_and_resolve_installed_titles(self):
        self.assertEqual(action_request('Can you pull up Spotify for me?'), ('spotify', ''))
        self.assertEqual(action_request('Switch to Spotify on my PC.'), ('pc_app', 'spotify'))
        self.assertTrue(command_candidate('Could you put something from my liked songs on?'))
        self.assertFalse(command_candidate('How do I launch Spotify?'))
        self.assertFalse(command_candidate('Do not launch Spotify.'))
        self.assertEqual(action_request('Can we play Kirby?'), ('game', 'kirby'))
        self.assertEqual(action_request('Hey BMO, lets play Kirby.'), ('game', 'kirby'))
        self.assertEqual(action_request('Could we play Kirby Nightmare in Dream Land?'),
                         ('game', 'kirby nightmare in dream land'))
        self.assertEqual(action_request('Hey BMO!'), ('menu', ''))
        self.assertEqual(action_request('Hey BMO, show me the menu.'), ('menu', ''))
        self.assertEqual(action_request('show me at the menu'), ('menu', ''))
        self.assertIsNone(action_request('Hey BMO, why did the menu close?'))
        self.assertEqual(action_request("Hey BMO, let's open Spotify."), ('spotify', ''))
        self.assertIsNone(action_request('How do I open Spotify?'))
        self.assertIsNone(action_request('Do not launch Kirby.'))
        self.assertEqual(action_request('Play my playlist.'), ('music', 'browse'))
        entries = [('Kirby Super Star Ultra', 'NDS', 1), ('Kirby - Nightmare in Dream Land', 'GBA', 2),
                   ('Pokémon Platinum', 'NDS', 3), ('Crash Bandicoot (USA)', 'PSX', 4)]
        self.assertEqual(len(matching_games('kirby', entries)), 2)
        self.assertEqual(matching_games('pokemon platinum', entries), [entries[2]])
        self.assertEqual(matching_games('crash bandicoot', entries), [entries[3]])

    def test_completed_model_command_must_be_one_supported_device_action(self):
        def response(*commands):
            return sse(dict(type='response.completed', response={'output': [
                {'type': 'function_call', 'name': 'bmo_command',
                 'arguments': json.dumps({'command': command})} for command in commands]}))

        self.assertEqual(read_response(response('open Spotify'), lambda _: None, device_commands=True),
                         DeviceCommand('spotify', ''))
        for commands in (('delete my files',), ('open Spotify', 'open the menu')):
            with self.assertRaises(CompanionError):
                read_response(response(*commands), lambda _: None, device_commands=True)
        with self.assertRaises(CompanionError):
            read_response(response('open Spotify'), lambda _: None)

    def test_live_search_requires_completed_tool_and_keeps_sources(self):
        chunk = dict(type='response.output_text.delta', delta='Current answer.')
        no_search = sse(chunk, dict(type='response.completed'))
        emit = []
        with self.assertRaisesRegex(CompanionError, 'did not complete a live search'):
            read_response(no_search, emit.append, require_search=True)
        self.assertFalse(emit)
        source = dict(type='url_citation', title='Example', url='https://example.com/')
        events = sse(chunk, dict(type='response.web_search_call.completed'),
                     dict(type='response.output_text.annotation.added', annotation=source),
                     dict(type='response.completed'))
        citations = []
        read_response(events, emit.append, require_search=True,
                      source=lambda title, url: citations.append((title, url)))
        self.assertEqual(emit, ['Current answer.'])
        self.assertEqual(citations, [('Example', 'https://example.com/')])

    def test_weather_uses_explicit_city_and_tomorrow_forecast(self):
        self.assertEqual(weather_question('What’s the weather in Atlanta tomorrow?'), ('Atlanta', 'tomorrow'))
        self.assertEqual(weather_question('What is the weather?'), (None, 'today'))
        self.assertEqual(weather_question('What is the weather tomorrow near me?'), (None, 'tomorrow'))
        self.assertIsNone(weather_question('Explain how weather works.'))
        place = dict(results=[dict(name='Atlanta', admin1='Georgia', latitude=33.7, longitude=-84.4)])
        data = dict(daily=dict(temperature_2m_max=[70, 55], temperature_2m_min=[50, 40],
                               weather_code=[0, 61], precipitation_probability_max=[0, 75]))
        with patch('bmo.companion_weather.json_request', side_effect=[place, data]) as request:
            result = forecast('Atlanta', 'tomorrow', 'fahrenheit')
        self.assertIn('Tomorrow in Atlanta, Georgia', result)
        self.assertIn('high of 55', result)
        self.assertIn('75 percent', result)
        self.assertIn('temperature_unit=fahrenheit', request.call_args.args[0])

    def test_reply_requires_successful_terminal_event(self):
        chunk = dict(type='response.output_text.delta', delta='Hi!')
        emit = []
        self.assertEqual(read_response(sse(chunk, dict(type='response.completed')), emit.append), 'Hi!')
        self.assertEqual(emit, ['Hi!'])
        with self.assertRaisesRegex(CompanionError, 'interrupted'):
            read_response(sse(chunk), lambda text: None)
        limit = dict(type='response.failed', response={'error': {'code': 'subscription_sharing_usage_limit_exceeded'}})
        with self.assertRaisesRegex(CompanionError, 'plan limit'):
            read_response(sse(chunk, limit), lambda text: None)

    def test_plan_permission_is_required_and_refresh_is_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            client = ChatGPTPlan(folder)
            token_set = dict(access_token='fake', refresh_token='old', expires_in=-120, scope='openid')
            with self.assertRaisesRegex(CompanionError, 'not granted'):
                client.save_tokens({'client_id': 'oaiapp_fixture'}, token_set)
            self.assertFalse(client.profile.exists())
            token_set['scope'] += ' ' + PLAN_SCOPE
            client.save_tokens({'client_id': 'oaiapp_fixture'}, token_set)
            with patch('bmo.companion_client.json_request', return_value=dict(
                    token_set, access_token='new', refresh_token='rotated', expires_in=3600)):
                self.assertEqual(client.access(), 'new')
            self.assertEqual(client.account()['refresh_token'], 'rotated')

    def test_account_selection_preserves_each_registration(self):
        with tempfile.TemporaryDirectory() as folder:
            client = ChatGPTPlan(folder)
            self.assertEqual(client.active_slot(), 0)
            with self.assertRaisesRegex(CompanionError, 'Set up'):
                client.select_account(1)
            first = {'client_id': 'oaiapp_first', 'subject': 'first'}
            second = {'client_id': 'oaiapp_second', 'subject': 'second'}
            tokens = dict(access_token='one', refresh_token='refresh', expires_in=3600, scope=PLAN_SCOPE)
            client.save_tokens(first, tokens)
            client.save_tokens(second, dict(tokens, access_token='two'), path=client.profiles[1])
            client.select_account(1)
            self.assertEqual(ChatGPTPlan(folder).access(), 'two')
            with patch('bmo.companion_client.json_request',
                       return_value={'revocation_endpoint': 'https://auth.openai.com/revoke'}), patch(
                           'bmo.companion_client.request', return_value=io.BytesIO()):
                client.sign_out()
            self.assertEqual(client.account(), second)
            client.select_account(0)
            self.assertEqual(client.access(), 'one')

    def test_response_request_uses_plan_token_and_no_server_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            client = ChatGPTPlan(folder)
            messages = [{'role': 'user', 'content': 'Hello'}]
            reply = sse(dict(type='response.output_text.delta', delta='Hi!'), dict(type='response.completed'))
            with patch.object(client, 'access', return_value='fixture'), patch(
                    'bmo.companion_client.request', return_value=reply) as send:
                self.assertEqual(client.respond('selected-model', messages, lambda text: None), 'Hi!')
            self.assertEqual(send.call_args.kwargs['token'], 'fixture')
            body = send.call_args.kwargs['body']
            self.assertFalse(body['store'])
            self.assertTrue(body['stream'])
            self.assertEqual(body['input'], messages)
