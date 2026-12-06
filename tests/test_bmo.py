import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bmo.library import Entry, games, safe_files, retro_command, media_command, write_retro_config

class LibraryTests(unittest.TestCase):
    def test_deployment_shell_scripts_use_linux_line_endings(self):
        package=Path(__file__).resolve().parents[1]
        for script in package.rglob('*.sh'):
            self.assertNotIn(b'\r',script.read_bytes(),str(script))
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def file(self, relative, content=b'rom'):
        p = self.root / relative
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p
    def test_game_library_handles_unicode_and_systems(self):
        self.file('gba/Pokémon Example.GBA')
        self.file('gb/puzzle.gb')
        self.file('nes/README.txt')
        self.file('gba/archive.zip')
        found = games(self.root)
        self.assertEqual({e.system for e in found}, {'GBA','GB'})
        self.assertEqual(len(found), 2)
    def test_ds_rom_uses_modern_ds_core(self):
        rom=self.file('nds/Mario Kart DS.nds')
        core=self.file('cores/melondsds_libretro.so')
        entry=games(self.root)[0]
        self.assertEqual(entry.system,'NDS')
        flag, core_path, rom_path = retro_command(entry, self.root/'config', [core.parent])[-3:]
        self.assertEqual(flag, '-L')
        self.assertEqual(Path(core_path), core)
        self.assertEqual(Path(rom_path), rom)
    def test_disc_playlist_hides_duplicate_discs(self):
        self.file('psx/Disc1.chd')
        self.file('psx/Disc2.chd')
        self.file('psx/Adventure.m3u', b'Disc1.chd\nDisc2.chd\n')
        self.assertEqual([e.title for e in games(self.root)], ['Adventure'])
    def test_config_preserves_controller_edits(self):
        p = write_retro_config(self.root)
        self.assertIn('input_menu_toggle_gamepad_combo = "2"', p.read_text())
        p.write_text('custom config')
        self.assertEqual(write_retro_config(self.root).read_text(), 'custom config')
    def test_rom_name_is_a_single_argument(self):
        core = self.file('cores/mgba_libretro.so')
        rom = self.file('gba/a ; $(touch attack).gba')
        command = retro_command(Entry('title','GBA',rom), self.root/'config', [core.parent])
        self.assertEqual(command[-1],str(rom))
        self.assertEqual(command[0],'retroarch')
    def test_missing_core_is_actionable(self):
        with self.assertRaisesRegex(FileNotFoundError, 'Core missing'):
            retro_command(Entry('t','GBA',self.root/'x.gba'),self.root/'cfg',[self.root])
    def test_media_path_cannot_be_mpv_option(self):
        cmd = media_command(self.root/'--script=bad.mp4')
        self.assertEqual(cmd[-2],'--')
    def test_import_preserves_existing_and_verifies_new(self):
        spec = importlib.util.spec_from_file_location('importer', Path(__file__).resolve().parents[1]/'scripts/import-batocera.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.file('source/a.gb', b'a')
        self.file('source/b.gb', b'b')
        self.file('dest/a.gb', b'user')
        records = []
        module.copy_tree(self.root/'source',self.root/'dest',records)
        self.assertEqual((self.root/'dest/a.gb').read_bytes(), b'user')
        self.assertEqual((self.root/'dest/b.gb').read_bytes(), b'b')
        self.assertEqual(sum('sha256' in r for r in records), 1)

class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt5 import QtWidgets, QtGui
        from bmo.app import STYLE
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cls.app.setStyle('Fusion')
        if os.name == 'nt':
            for f in ('arial.ttf','arialbd.ttf'):
                QtGui.QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
        cls.app.setStyleSheet(STYLE.replace('DejaVu Sans','Arial') if os.name == 'nt' else STYLE)
    def setUp(self):
        from bmo.app import Launcher
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.window = Launcher(self.home, preview=True)
        self.app.processEvents()
    def tearDown(self):
        from PyQt5 import QtCore
        self.window.overlay.hide()
        self.window.hide()
        self.window.deleteLater()
        self.app.sendPostedEvents(None,QtCore.QEvent.DeferredDelete)
        self.app.processEvents()
        self.tmp.cleanup()
    def test_all_four_modes_and_return_home(self):
        self.window.browse('games')
        self.assertEqual(self.window.stack.currentIndex(),1)
        self.window.goto(2)
        self.assertEqual(self.window.stack.currentIndex(),2)

        self.window.desktop()
        self.assertFalse(self.window.isVisible())
        self.assertTrue(self.window.overlay.isVisible())
        self.window.request_home()
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.window.stack.currentIndex(),0)

    def test_bluetooth_refresh_preserves_scroll_selection_and_controller_filter(self):
        from bmo.bluetooth import BluetoothDialog
        with patch.object(BluetoothDialog, 'refresh'):
            dialog = BluetoothDialog(self.window)
        dialog.timer.stop()
        dialog.resize(840, 550)
        dialog.show()
        found = {f'AA:BB:CC:DD:EE:{i:02X}': f'Speaker {i:02}' for i in range(30)}
        dialog.show_devices({}, {}, found, (None, []))
        self.app.processEvents()
        selected = dialog.list.item(15)
        dialog.list.setCurrentItem(selected)
        dialog.list.verticalScrollBar().setValue(300)
        old_scroll = dialog.list.verticalScrollBar().value()
        dialog.show_devices({}, {}, found, (None, []))
        self.assertIs(dialog.list.currentItem(), selected)
        self.assertEqual(dialog.list.verticalScrollBar().value(), old_scroll)
        found['AA:BB:CC:DD:EE:FE'] = 'Xbox Wireless Controller'
        dialog.show_devices({}, {}, found, (None, []))
        dialog.filter.setCurrentIndex(1)
        visible = [dialog.list.item(i).text() for i in range(dialog.list.count()) if not dialog.list.item(i).isHidden()]
        self.assertEqual(visible, ['Xbox Wireless Controller   ·   Nearby'])
        dialog.done(0)
        self.assertTrue(dialog.closed.is_set())

    def test_controller_hotplug_system_error_does_not_escape_timer(self):
        from unittest.mock import Mock
        pad = self.window.pad
        backend = Mock()
        backend.error = RuntimeError
        backend.event.get.side_effect = SystemError('SDL hotplug error')
        pad.pg = backend
        pad.poll()
        self.assertEqual(pad.pads, [])
        self.assertEqual(pad.counter, 0)
        pad.pg = None

    def test_toolbar_handles_direct_touch_without_mouse_emulation(self):
        from bmo.app import TouchButton, TouchToolButton
        from PyQt5 import QtCore
        from types import SimpleNamespace
        for kind in (TouchButton, TouchToolButton):
            widget = kind()
            widget.resize(100, 50)
            clicks=[]
            widget.clicked.connect(lambda checked=False: clicks.append(True))
            def event(event_type, x=20):
                return SimpleNamespace(type=lambda: event_type, accept=lambda: None,
                    touchPoints=lambda: [SimpleNamespace(pos=lambda: QtCore.QPointF(x,20))])
            widget.event(event(QtCore.QEvent.TouchBegin))
            widget.event(event(QtCore.QEvent.TouchEnd))
            self.assertEqual(len(clicks), 1)
            widget.event(event(QtCore.QEvent.TouchBegin))
            widget.event(event(QtCore.QEvent.TouchEnd, 150))
            self.assertEqual(len(clicks), 1)
            widget.event(event(QtCore.QEvent.TouchBegin))
            widget.event(event(QtCore.QEvent.TouchCancel))
            self.assertFalse(widget.isDown())

    def test_touch_hold_signals_fire_on_press_and_release(self):
        from bmo.touch import TouchPushButton
        from PyQt5 import QtCore
        from types import SimpleNamespace
        widget=TouchPushButton();widget.resize(100,50)
        events=[]
        widget.pressed.connect(lambda:events.append('pressed'))
        widget.released.connect(lambda:events.append('released'))
        widget.clicked.connect(lambda:events.append('clicked'))
        def event(kind):
            return SimpleNamespace(type=lambda:kind,accept=lambda:None,
                touchPoints=lambda:[SimpleNamespace(pos=lambda:QtCore.QPointF(20,20))])
        widget.event(event(QtCore.QEvent.TouchBegin))
        self.assertEqual(events,['pressed'])
        widget.event(event(QtCore.QEvent.TouchEnd))
        self.assertEqual(events,['pressed','released','clicked'])

    def test_bluetooth_can_cancel_and_close_while_busy(self):
        from bmo.bluetooth import BluetoothDialog
        with patch.object(BluetoothDialog,'refresh'):
            dialog=BluetoothDialog(self.window)
        dialog.busy=True;dialog.update_buttons()
        self.assertTrue(dialog.done_button.isEnabled())
        self.assertEqual(dialog.done_button.text(),'Cancel & close')
        dialog.done(0)
        self.assertTrue(dialog.cancelled.is_set())
        self.assertTrue(dialog.closed.is_set())

    def test_bluetooth_does_not_block_other_bmo_controls(self):
        from bmo.bluetooth import BluetoothDialog
        with patch.object(BluetoothDialog,'refresh'):
            self.window.show_bluetooth()
        dialog=self.window.bluetooth_dialog
        self.assertFalse(dialog.isModal())
        self.assertTrue(dialog.isVisible())
        self.window.request_home()
        self.assertIsNone(self.window.bluetooth_dialog)

    def test_forget_device_requires_confirmation_and_targets_selected_speaker(self):
        from bmo.bluetooth import BluetoothDialog
        from PyQt5 import QtWidgets
        speaker='1C:2C:E0:04:9C:83'
        with patch.object(BluetoothDialog,'refresh'):
            dialog=BluetoothDialog(self.window)
        dialog.show_devices({speaker:'SineAudio DS6345H'}, {}, {}, (None, []))
        dialog.list.setCurrentRow(0)
        self.assertTrue(dialog.forget_button.isEnabled())
        with patch.object(QtWidgets.QDialog,'exec_',return_value=QtWidgets.QDialog.Rejected), patch.object(dialog,'operate') as operate:
            dialog.forget_device()
            operate.assert_not_called()
        with patch.object(QtWidgets.QDialog,'exec_',return_value=QtWidgets.QDialog.Accepted), patch.object(dialog,'operate') as operate, patch('bmo.bluetooth.command') as command:
            dialog.forget_device()
            operate.call_args.args[2]()
            command.assert_called_once_with('bluetoothctl','remove',speaker)
        dialog.done(0)

    def test_scan_can_be_stopped_and_restarted_and_has_its_own_deadline(self):
        from bmo.bluetooth import BluetoothDialog
        from PyQt5 import QtCore
        with patch.object(BluetoothDialog,'refresh'):
            dialog=BluetoothDialog(self.window)
        with patch.object(dialog.scan,'state',return_value=QtCore.QProcess.Running):
            dialog.update_buttons()
            self.assertTrue(dialog.scan_button.isEnabled())
            self.assertEqual(dialog.scan_button.text(),'Stop scan')
            with patch.object(dialog,'stop_scan') as stop:
                dialog.start_scan();stop.assert_called_once_with()
            with patch.object(dialog.scan,'kill') as kill:
                dialog.stop_scan(finished=True);kill.assert_called_once_with()
        with patch.object(dialog.scan,'start'),patch.object(dialog.scan_timer,'start') as deadline:
            dialog.apply_result('power',(None,''))
            deadline.assert_called_once_with(30000)
        with patch.object(dialog.scan,'state',return_value=QtCore.QProcess.NotRunning):
            dialog.scan_finished()
            self.assertTrue(dialog.scan_button.isEnabled())
            self.assertEqual(dialog.scan_button.text(),'Scan')
        dialog.done(0)
        self.window.browse('media')
        self.assertEqual(self.window.list.count(),0)

    def test_empty_consoles_are_hidden_and_collection_stays_available(self):
        from bmo.consoles import ConsoleShelf
        shelf = ConsoleShelf()
        shelf.set_counts({'psp': 3, 'all': 3, 'favorites': 0, 'recent': 0})
        keys = [item[0] for item in shelf.systems]
        self.assertEqual(keys, ['psp', 'all', 'recent', 'favorites'])
        shelf.choose(100)
        self.assertLess(shelf.index, len(shelf.systems))

    def test_restored_assistant_history_formats_markdown_and_isolates_accounts(self):
        import hashlib
        from bmo.companion_client import atomic_private_json
        page = self.window.companion
        first = {'client_id': 'oaiapp_first', 'access_token': 'fixture'}
        key = hashlib.sha256(first['client_id'].encode()).hexdigest()[:24]
        atomic_private_json(page.preferences_path.parent / 'profiles' / (key + '.json'),
                            {'history': [{'role': 'assistant', 'content': '**Hello Noah.**'}]})
        with patch.object(page.client, 'account', return_value=first):
            page.load_personal_history()
        self.assertIn('Hello Noah.', page.transcript.toPlainText())
        self.assertNotIn('**', page.transcript.toPlainText())
        with patch.object(page.client, 'account',
                          return_value={'client_id': 'oaiapp_second', 'access_token': 'fixture'}):
            page.load_personal_history()
        self.assertEqual(page.history, [])
        self.assertNotIn('Noah', page.transcript.toPlainText())
    def test_scanning_refresh_and_favorites_persist(self):
        (self.home/'BMO/roms/gb/test.gb').write_bytes(b'test')
        with patch('bmo.app.installed_native',return_value=[]):
            self.window.browse('games')
        self.assertEqual(self.window.list.count(),1)
        self.window.toggle_favorite()
        self.assertTrue(self.window.favorite_file.exists())
        self.window.filter.setCurrentText('Favorites')
        self.assertEqual(self.window.list.count(),1)
        self.window.toggle_favorite()
        self.assertEqual(self.window.list.count(),0)
    def test_assistant_displays_sources_separately_from_reply(self):
        from PyQt5.QtGui import QTextCursor
        page = self.window.companion
        self.window.goto(5)
        page.pending = [{'role': 'user', 'content': 'What’s the weather?'}]
        page.append('BMO: ')
        page.collect_source('Forecast service', 'https://example.com/forecast')
        with patch.object(page, 'speak_reply') as speak:
            page.complete('reply', '**Rain** today. \ue200cite\ue202turn1search0\ue201')
        self.assertEqual(speak.call_args.args[0], 'Rain today.')
        self.assertIn('Rain today.\nSources\nForecast service', page.transcript.toPlainText())
        cursor = page.transcript.document().find('Forecast service')
        self.assertFalse(cursor.isNull())
        cursor.movePosition(QTextCursor.Left)
        self.assertEqual(cursor.charFormat().anchorHref(), 'https://example.com/forecast')
    def test_home_controls_fit_target_screen(self):
        self.window.resize(1024,600)
        self.window.toggle_dock()
        self.app.processEvents()
        for b in self.window.home_buttons:
            self.assertGreaterEqual(b.width(),128)
            self.assertGreaterEqual(b.height(),64)
        image = self.window.grab().toImage()
        self.assertFalse(image.isNull())
        self.assertEqual(image.width(),1024)
    def test_controller_select_activates_focused_home_button(self):
        from PyQt5 import QtCore
        self.window.toggle_dock()
        self.window.home_buttons[0].setFocus()
        self.app.processEvents()
        self.window.pad_key(QtCore.Qt.Key_Return)
        self.assertEqual(self.window.stack.currentIndex(),1)
    def test_face_is_default_and_tap_reveals_only_the_dock(self):
        from PyQt5 import QtCore,QtTest
        self.assertEqual(self.window.stack.currentIndex(),0)
        self.assertFalse(self.window.dock.isVisible())
        self.assertEqual(self.window.small_face.size(),self.window.home_page.size())
        QtTest.QTest.mouseClick(self.window.small_face,QtCore.Qt.LeftButton)
        self.assertTrue(self.window.dock.isVisible())
        QtTest.QTest.mouseClick(self.window.small_face,QtCore.Qt.LeftButton)
        self.assertFalse(self.window.dock.isVisible())
    def test_arcade_selection_tracks_keyboard_and_launch(self):
        from PyQt5 import QtCore,QtTest
        for name in ['one.gb','two.gb']:(self.home/'BMO/roms/gb'/name).write_bytes(b'fixture')
        with patch('bmo.app.installed_native',return_value=[]):self.window.browse('games')
        self.assertEqual(self.window.arcade.index,0)
        QtTest.QTest.keyClick(self.window.arcade,QtCore.Qt.Key_Right)
        self.assertEqual(self.window.arcade.index,1)
        self.assertEqual(self.window.list.currentRow(),1)
        with patch.object(self.window,'launch_selected') as launch:
            QtTest.QTest.keyClick(self.window.arcade,QtCore.Qt.Key_Return)
            launch.assert_called_once()
    def test_music_metadata_and_transport_commands(self):
        music=self.window.music
        music.receive({'type':'playback_state','status':'playing','volume':55,
            'position':{'position_ms':1000},'item':{'decorations':{'identity':{'name':'Test track'},
            'creators':[{'entity':{'decorations':{'identity':{'name':'Test artist'}}}}],
            'playback':{'duration_ms':100000}}}})
        self.assertEqual(music.track.text(),'Test track')
        self.assertEqual(music.artist.text(),'Test artist')
        self.assertEqual(music.volume.value(),55)
        commands=[]
        music.client.send=lambda command,**fields:commands.append((command,fields))
        music.play.click()
        self.assertEqual(commands[-1],('pause',{}))
        music.seek.setValue(500);music.seek_to()
        self.assertEqual(commands[-1],('seek',{'position_ms':50000}))
    def test_touch_overlay_contains_complete_ds_controls(self):
        config=(self.home/'BMO/controls/bmo.cfg').read_text()
        for name in ['up','down','left','right','a','b','x','y','l','r','start','select']:
            self.assertIn('"'+name+',',config)
            self.assertTrue((self.home/'BMO/controls'/(name+'.png')).is_file())
        self.assertNotIn('\r',config)

    def test_console_first_navigation_filters_and_returns(self):
        (self.home/'BMO/roms/gba/new.gba').write_bytes(b'fixture')
        (self.home/'BMO/roms/gb/old.gb').write_bytes(b'fixture')
        with patch('bmo.app.installed_native',return_value=[]):self.window.browse('games')
        self.assertTrue(self.window.console_mode)
        self.assertEqual(self.window.browser_content.currentWidget(),self.window.consoles)
        self.assertEqual(self.window.consoles.counts['gba'],1)
        self.window.open_console('gba')
        self.assertFalse(self.window.console_mode)
        self.assertEqual(self.window.list.count(),1)
        self.assertEqual(self.window.arcade.entries[0][1],'GBA')
        self.window.browser_back()
        self.assertTrue(self.window.console_mode)

    def test_favorite_keeps_the_selected_game(self):
        for name in ['one.gb','two.gb']:(self.home/'BMO/roms/gb'/name).write_bytes(b'fixture')
        with patch('bmo.app.installed_native',return_value=[]):self.window.browse('games')
        self.window.open_console('gb');self.window.arcade.choose(1)
        before=self.window.list.currentItem().data(256)
        self.window.toggle_favorite()
        self.assertEqual(self.window.list.currentItem().data(256),before)
        self.assertEqual(self.window.arcade.index,self.window.list.currentRow())

    def test_recent_collection_only_contains_played_games(self):
        for name in ['one.gb','two.gb']:(self.home/'BMO/roms/gb'/name).write_bytes(b'fixture')
        with patch('bmo.app.installed_native',return_value=[]):self.window.browse('games')
        key=self.window.entry_key(self.window.entries[1]);self.window.history[key]={'last':123,'plays':1}
        self.window.open_console('recent')
        self.assertEqual(self.window.list.count(),1)
        self.assertEqual(self.window.entry_key(self.window.list.currentItem().data(256)),key)

    def test_touch_buttons_toggle_without_exit_and_remember_preference(self):
        import json
        from unittest.mock import Mock
        proc=Mock();self.window.proc=proc;self.window.external_kind='retroarch'
        self.window.toggle_touch_controls()
        proc.write.assert_called_once_with(b'OVERLAY_NEXT\n')
        self.assertTrue(json.loads(self.window.controls_pref.read_text())['hidden'])
        self.assertEqual(self.window.controls_button.text(),'Show buttons')
        self.window.toggle_touch_controls()
        self.assertFalse(json.loads(self.window.controls_pref.read_text())['hidden'])
        self.assertEqual(proc.write.call_count,2)
        self.window.proc=None
        cfg=(self.home/'BMO/controls/bmo.cfg').read_text()
        self.assertIn('overlays = 2',cfg)
        self.assertIn('overlay1_descs = 0',cfg)
        from bmo.controls import create_controls
        hidden=create_controls(self.home,hidden=True).read_text()
        self.assertIn('overlay0_descs = 0',hidden)
        self.assertIn('overlay1_descs = 12',hidden)

class FirstBootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ('config.txt','cmdline.txt','bmo-os/scripts/firstboot.sh'):
            p = self.root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text('fixture')
        spec = importlib.util.spec_from_file_location('firstboot_config',Path(__file__).resolve().parents[1]/'scripts/enable-firstboot.py')
        self.mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
    def tearDown(self): self.tmp.cleanup()
    def test_preserves_user_wifi_and_existing_commands(self):
        import yaml
        original={'users':[{'name':'custom-user','passwd':'fixture-hash'}],
                  'hostname':'bmo','runcmd':[['echo','existing']],
                  'write_files':[{'path':'/etc/example','content':'example: yes\n'}]}
        p=self.root/'user-data'
        p.write_text('#cloud-config\n'+yaml.safe_dump(original))
        before=p.read_bytes()
        self.assertTrue(self.mod.enable(self.root))
        updated=yaml.safe_load(p.read_text())
        self.assertEqual(updated['users'],original['users'])
        self.assertEqual(updated['write_files'],original['write_files'])
        self.assertEqual(updated['runcmd'],original['runcmd']+[self.mod.COMMAND])
        self.assertEqual((self.root/'user-data.bmo-backup').read_bytes(),before)
        self.assertEqual((self.root/'bmo-firstboot-user').read_text().strip(),'custom-user')
        self.assertEqual((self.root/'bmo-firstboot-user').read_bytes(),b'custom-user\n')
    def test_enabling_twice_adds_one_hook(self):
        p=self.root/'user-data';p.write_text('#cloud-config\nhostname: bmo\n')
        self.assertTrue(self.mod.enable(self.root))
        before=p.read_bytes()
        self.assertFalse(self.mod.enable(self.root))
        self.assertEqual(p.read_bytes(),before)
    def test_unknown_format_is_not_modified(self):
        p=self.root/'user-data';p.write_text('unexpected')
        with self.assertRaises(ValueError): self.mod.enable(self.root)
        self.assertEqual(p.read_text(),'unexpected')


if __name__ == '__main__': unittest.main()
