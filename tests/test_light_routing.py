import ast
from pathlib import Path
import re
import sys
from types import MethodType, SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bmo.companion_actions import action_request, normalize


class LightRoutingTests(unittest.TestCase):
    def test_actual_mistranscriptions_and_polite_prefixes(self):
        for phrase in ('Emo turn tiny lamp on', 'ABMO, turn on the tiny lamp.',
                       'Hey BMO, turn on the tiny lamp.',
                       'Could you please, BMO, turn on the tiny lamp?',
                       'Hey B M O, turn on the tiny lamp.'):
            with self.subTest(phrase=phrase):
                self.assertEqual(action_request(phrase), ('light_on', 'tiny lamp'))
        self.assertEqual(action_request('Hey Emo, set tiny lamp to 30 percent.'),
                         ('light_brightness', 'tiny lamp|30'))

    def test_negations_and_discussion_do_not_operate_devices(self):
        for phrase in ("Emo, don't turn on the tiny lamp", 'ABMO, do not turn off tiny lamp',
                       'Explain how to turn on the tiny lamp',
                       'Search for how to turn on tiny lamp',
                       'Would Emo turn on tiny lamp in that story?'):
            with self.subTest(phrase=phrase):
                self.assertIsNone(action_request(phrase))

    def test_search_checkbox_does_not_divert_device_command_to_chatgpt(self):
        source = Path(__file__).resolve().parents[1] / 'bmo/companion.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        page = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'CompanionPage')
        methods = [node for node in page.body if isinstance(node, ast.FunctionDef)
                   and node.name in ('send', 'complete_action')]
        scope = {'re': re, 'weather_question': lambda text: None,
                 'action_request': action_request, 'normalize': normalize}
        exec(compile(ast.Module(body=methods, type_ignores=[]), str(source), 'exec'), scope)
        page = SimpleNamespace(
            prompt=Mock(), model=Mock(), busy=False, last_weather=None, last_reply='',
            resolve_action=Mock(return_value=('Checking your light.', None)), search=Mock(),
            stop_audio=Mock(), reply_sources=[], append=Mock(), history=[], complete=Mock(),
            run=Mock(), preferences={}, status=Mock(), finish_action=Mock())
        page.prompt.text.return_value = 'ABMO, turn on the tiny lamp.'
        page.search.isChecked.return_value = True
        page.complete_action = MethodType(scope['complete_action'], page)
        scope['send'](page)
        page.resolve_action.assert_called_once_with('light_on', 'tiny lamp')
        page.complete.assert_called_once_with('local', 'Checking your light.')
        page.run.assert_not_called()

    def test_light_action_runs_even_when_spoken_acknowledgment_never_finishes(self):
        source = Path(__file__).resolve().parents[1] / 'bmo/companion.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'CompanionPage')
        methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)
                   and n.name in ('send', 'complete', 'complete_action', 'finish_action')]
        scope = {'re': re, 'weather_question': lambda text: None,
                 'action_request': action_request, 'normalize': normalize,
                 'C': SimpleNamespace(QTimer=SimpleNamespace(singleShot=lambda delay, call: call()))}
        exec(compile(ast.Module(body=methods, type_ignores=[]), str(source), 'exec'), scope)
        command = Mock()
        page = SimpleNamespace(prompt=Mock(), model=Mock(), busy=False, last_weather=None,
            last_reply='', resolve_action=Mock(return_value=('Checking your light.', command)),
            search=Mock(), stop_audio=Mock(), reply_sources=[], append=Mock(), history=[],
            preferences={}, status=Mock(), profile_key='', prefers_voice=lambda: True,
            isVisible=lambda: True, background_talk=False, speak_reply=Mock(), update_controls=Mock())
        page.complete = MethodType(scope['complete'], page)
        page.complete_action = MethodType(scope['complete_action'], page)
        page.finish_action = MethodType(scope['finish_action'], page)
        page.prompt.text.return_value = 'BMO, turn on Tiny Lamp.'
        page.search.isChecked.return_value = False
        scope['send'](page)
        page.speak_reply.assert_called_once_with('Checking your light.')
        command.assert_called_once()
        self.assertIsNone(page.after_reply)


if __name__ == '__main__':
    unittest.main()
