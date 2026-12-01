import ast
import contextlib
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import types
import unittest
import uuid
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'app/studio/server.py'
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
PICKERS = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in
           {'chon_tep', '_chon_tep', 'chon_huy', '_mau_loc', 'cau_hinh_chon'}]
ERROR = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == 'LoiTraVe')
DIALOG_SCRIPT = ast.literal_eval(next(n.value for n in TREE.body if isinstance(n, ast.Assign)
                                    and any(isinstance(t, ast.Name) and t.id == 'CHON_TEP' for t in n.targets)))


class PickerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).parent / ('picker-test-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.video = self.root / 'clip chính.mp4'
        self.video.write_bytes(b'test')
        self.audio = self.root / 'sample.mp3'
        self.audio.write_bytes(b'test')
        self.lock = threading.Lock()
        self.process = Mock(returncode=0)
        self.process.communicate.return_value = (b'CHON ' + json.dumps([str(self.video)]).encode(), b'')
        self.process.poll.return_value = None
        self.spawn = Mock(return_value=self.process)
        self.namespace = dict(subprocess=types.SimpleNamespace(Popen=self.spawn, PIPE=-1, TimeoutExpired=subprocess.TimeoutExpired),
                              sys=sys, os=os, json=json, re=re, time=time,
                              CHON_TEP=DIALOG_SCRIPT, KHOA_CHON_TEP=self.lock,
                              CHON={'proc': None, 'luc': 0.0, 'huy': False}, CHON_TOI_DA=900,
                              HOP_CHON_HONG={'ma': 'khong_co_hop_chon'},
                              DUOI_AUDIO=('.mp3',), DUOI_AM=('.mp3',), DUOI_VIDEO=('.mp4',),
                              DUOI_ANH=('.jpg',), DUOI_LUT=('.cube',), DUOI_FONT=('.ttf',), DUOI_TL=('.txt',),
                              DUOI_NHAN=('.mp4', '.mp3', '.jpg', '.cube', '.ttf', '.txt'))
        exec(compile(ast.Module(body=[ERROR, *PICKERS], type_ignores=[]), str(SOURCE), 'exec'), self.namespace)
        self.choose = self.namespace['chon_tep']
        self.error = self.namespace['LoiTraVe']

    def test_valid_unicode_file_returns_path(self):
        self.assertEqual(self.choose(), [str(self.video)])
        self.assertFalse(self.lock.locked())
        self.assertEqual(self.spawn.call_args.kwargs['env']['PYTHONUTF8'], '1')

    def test_cancel_is_empty_result(self):
        self.process.communicate.return_value = (b'CHON []', b'')
        self.assertEqual(self.choose(), [])

    def test_second_request_is_rejected_without_new_process(self):
        self.lock.acquire()
        with self.assertRaisesRegex(self.error, 'đang mở'):
            self.choose()
        self.spawn.assert_not_called()
        self.lock.release()

    def test_native_failure_is_visible_and_lock_released(self):
        self.process.returncode = 1
        self.process.communicate.return_value = (b'', b'Traceback\nTclError: cannot open display')
        with self.assertRaisesRegex(self.error, 'TclError: cannot open display'):
            self.choose()
        self.assertFalse(self.lock.locked())

    def test_empty_malformed_and_wrong_typed_output_are_errors(self):
        for output in (b'', b'not-json', b'{}', b'[123]'):
            with self.subTest(output=output):
                self.process.communicate.return_value = (b'CHON ' + output, b'')
                with self.assertRaises(self.error):
                    self.choose()
                self.assertFalse(self.lock.locked())

    def test_timeout_releases_lock_and_next_attempt_can_succeed(self):
        self.process.communicate.side_effect = [subprocess.TimeoutExpired('picker', 900), (b'', b'')]
        with self.assertRaisesRegex(self.error, '15 phút'):
            self.choose()
        self.assertFalse(self.lock.locked())
        self.process.kill.assert_called_once()
        self.assertIsNone(self.namespace['CHON']['proc'])
        self.process.communicate.side_effect = None
        self.assertEqual(self.choose(), [str(self.video)])

    def test_spawn_failure_is_visible(self):
        self.spawn.side_effect = OSError('Python missing')
        with self.assertRaisesRegex(self.error, 'Python missing'):
            self.choose()
        self.assertFalse(self.lock.locked())

    def test_file_types_and_directory_are_filtered(self):
        self.process.communicate.return_value = (b'CHON ' + json.dumps([str(self.video), str(self.audio), str(self.root), 'missing.mp4']).encode(), b'')
        self.assertEqual(self.choose('video'), [str(self.video)])
        self.assertEqual(self.choose('audio'), [str(self.audio)])
        self.assertEqual(self.choose('tat-ca'), [str(self.video), str(self.audio)])
        self.assertEqual(self.choose('thu-muc'), [str(self.root)])

    def test_new_lut_image_and_font_pickers_preserve_their_types(self):
        for kind, suffix in [('lut', '.cube'), ('anh', '.jpg'), ('font', '.ttf')]:
            with self.subTest(kind=kind):
                path = self.root / ('asset' + suffix)
                path.write_bytes(b'test')
                self.process.communicate.return_value = (b'CHON ' + json.dumps([str(path), str(self.video)]).encode(), b'')
                self.assertEqual(self.choose(kind), [str(path)])

    def test_cancel_endpoint_closes_active_dialog_and_returns_empty(self):
        def cancel(**kwargs):
            self.assertTrue(self.namespace['chon_huy']())
            return b'', b''
        self.process.communicate.side_effect = cancel
        self.assertEqual(self.choose(), [])
        self.process.kill.assert_called_once()
        self.assertFalse(self.lock.locked())


class NativeDialogOwnershipTests(unittest.TestCase):
    def run_dialog(self, kind, fail=False):
        root = Mock()
        dialog = types.ModuleType('tkinter.filedialog')
        method = Mock(side_effect=RuntimeError('dialog failed') if fail else None,
                      return_value=['clip.mp4'] if kind == 'video' else 'sample.mp3')
        dialog.askopenfilenames = method
        dialog.askopenfilename = method
        dialog.askdirectory = method
        tkinter = types.ModuleType('tkinter')
        tkinter.Tk = Mock(return_value=root)
        tkinter.filedialog = dialog
        modules = {'tkinter': tkinter, 'tkinter.filedialog': dialog}
        config = {'thu_muc': kind == 'thu-muc', 'nhieu': kind == 'video', 'tieu_de': 'Chọn tệp', 'loc': [('Tệp', '*.*')]}
        with patch.dict(sys.modules, modules), patch.object(sys, 'argv', ['picker', json.dumps(config)]), contextlib.redirect_stdout(io.StringIO()):
            try:
                exec(DIALOG_SCRIPT, {})
            except (RuntimeError, SystemExit):
                pass
        self.assertIs(method.call_args.kwargs['parent'], root)
        root.update.assert_called_once()
        root.destroy.assert_called_once()

    def test_video_dialog_has_parent_and_destroys_root(self):
        self.run_dialog('video')

    def test_single_audio_dialog_has_parent_and_destroys_root(self):
        self.run_dialog('audio')

    def test_folder_dialog_has_parent_and_destroys_root(self):
        self.run_dialog('thu-muc')

    def test_dialog_failure_still_destroys_root(self):
        self.run_dialog('video', fail=True)


if __name__ == '__main__':
    unittest.main()
