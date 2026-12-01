import ast
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import re
import threading
import time
import types
import unittest
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / 'app/studio/dong_co.py'
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
ENGINE = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == 'DongCo')
NAMES = {'_che_khoa_loi', '_loi_claude', '_mat_phien_claude', 'phan_loai_loi'}
CONSTANTS = {'LOI_MANG', 'HET_LUOT', 'GIOI_HAN_TOC', 'QUA_TAI', 'LOI_MAY_CHU', 'CHUA_DANG_NHAP',
             'LOI_TAM_DANG_NHAP', 'DUNG_BAN_QUYEN', 'KHOA_GHI', 'KHOA_DOC', 'KY_TU_CMD', 'CHU_VIET',
             'CHO_MAY_NANG', 'DANG_MO', 'CHO_MAY_RE'}
HELPERS = [n for n in TREE.body if (isinstance(n, ast.FunctionDef) and n.name in NAMES)
           or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in CONSTANTS for t in n.targets))]
METHODS = [copy.deepcopy(n) for n in ENGINE.body if isinstance(n, ast.FunctionDef)
           and n.name in {'_lam', '_xu_ly_mang', '_ngu', '_tho'}]
for method in METHODS:
    method.decorator_list = []


class Input(io.BytesIO):
    def close(self):
        self.sent = self.getvalue()
        super().close()


class Process:
    def __init__(self, messages, stderr='', code=0):
        self.stdin = Input()
        self.stdout = [json.dumps(m).encode() + b'\n' for m in messages]
        self.stderr = io.BytesIO(stderr.encode())
        self.code = code

    def wait(self):
        return self.code


def result(is_error=False, **fields):
    return {'type': 'result', 'is_error': is_error, **fields}


class ClaudeErrors(unittest.TestCase):
    def setUp(self):
        self.job = {'phien': 'old-session', 'ho_so': 'kenh', 'loi_goc': 'USER REQUEST', 'tin': [], 'luot': []}
        self.messages = []
        self.log = io.StringIO()
        self.popen = Mock()

        def record_turn(vid, message, measurement):
            self.job['luot'].append(dict(message))
            return {'token': 0}

        self.data = types.SimpleNamespace(
            SKILL='app', DATA='no-write', CN='profiles', TAI_LEN='no-uploads', WIN=True, KHONG_CUA_SO=0,
            doc_viec=lambda vid: self.job,
            sua_viec=lambda vid, action: action(self.job),
            doc_json=lambda *args: {},
            cai_dat=lambda: {},
            py_skill=lambda: 'python.exe',
            env_con=lambda **kwargs: {},
            p_phieu=lambda vid: 'phieu',
            p_phieu2=lambda vid: 'phieu2',
            them_tin=lambda vid, role, text: self.messages.append((role, text)),
            ghi_luot=record_turn,
        )
        self.namespace = dict(
            re=re, json=json, os=os, time=time, threading=threading,
            D=self.data, bac_si=types.SimpleNamespace(them_path=lambda: None),
            subprocess=types.SimpleNamespace(Popen=self.popen, PIPE=-1),
            _co_gon=lambda exe: [], _co_tran=lambda exe, cd: [], _lenh_goc=lambda exe: ([exe], False),
            CONG_CU='Read', HUONG_DAN_V3='GUIDE {ho_so}', BUOC_NHIN_NHANH='', BUOC_NHIN_KY='',
            CHU_VIET=re.compile('.*'), gio_mo_lai=lambda text: None,
            co_mang=Mock(return_value=True),
            _phien=types.SimpleNamespace(CUA_SO_NEN='200000', tat_ghi_nho=lambda: True),
            _ddk=types.SimpleNamespace(la_viec=lambda job: False),
            _dao_dien=types.SimpleNamespace(loi_dau=lambda *args: 'DIRECTOR', tep_mcp=lambda *args: '{}',
                                           MCP_TOOL_TIMEOUT_MS='60000'),
            _nao=types.SimpleNamespace(DANG_CHAY=set(), dau_phien=lambda *args: 'MEMORY', nhac_luot=lambda *args: '',
                                      sau_luot=Mock()),
            _log=Mock(), _cong_so_do=Mock(), _chot_so_do=lambda *args: {}, _gui_so_do=Mock(), _bao_may_chu=Mock(),
            _buoc_cho_may_nang=lambda *args: False, _buoc_dang_mo=lambda *args: False, _goc_du_an=lambda: None,
            _du_an_cua=lambda *args: [],
            open=lambda *args, **kwargs: contextlib.nullcontext(self.log),
        )
        exec(compile(ast.Module(body=HELPERS + METHODS, type_ignores=[]), str(SOURCE), 'exec'), self.namespace)
        self.engine = types.SimpleNamespace(
            exe='claude.exe', khoa=threading.Lock(),
            _sua=lambda vid, action: action(self.job),
            _tin=lambda vid, role, text, **kwargs: self.messages.append((role, text)),
            LUI_MANG=(30, 60, 120, 300, 900), MANG_TOI_DA_GIAY=24 * 3600,
            _vao_cho=Mock(), _ra_cho=Mock(),
            _bao_trang=lambda vid, text: self.messages.append(('he_thong', text)),
            _sau_cho=lambda vid, st: not st['bi_dung'],
            _ngu=self.namespace['_ngu'], _tho=self.namespace['_tho'],
        )
        for method in ('_lam', '_xu_ly_mang'):
            setattr(self.engine, method, types.MethodType(self.namespace[method], self.engine))
        self.state = {'bi_dung': False}

    def run_processes(self, *processes, **options):
        self.popen.side_effect = processes
        return self.engine._lam('job', 'USER REQUEST', self.state, **options)

    def test_missing_session_in_stderr_retries_fresh_once(self):
        first = Process([result(True)], 'No conversation found with session ID: old-session', 1)
        second = Process([{'type': 'system', 'subtype': 'init', 'session_id': 'new-session'}, result()])
        self.run_processes(first, second)
        self.assertEqual(self.popen.call_count, 2)
        self.assertIn('--resume', self.popen.call_args_list[0].args[0])
        self.assertNotIn('--resume', self.popen.call_args_list[1].args[0])
        self.assertEqual(second.stdin.sent.count(b'USER REQUEST'), 1)
        self.assertEqual(self.job['phien'], 'new-session')
        self.assertEqual([t for role, t in self.messages if role == 'loi'], [])
        self.assertEqual(sum(role == 'he_thong' for role, text in self.messages), 1)
        self.assertEqual([turn['ma'] for turn in self.job['luot']], [1, 0])

    def test_missing_session_in_errors_list_is_not_hidden(self):
        self.run_processes(Process([result(True, errors=['No conversation found with session ID: old-session'])], code=1),
                           Process([result()]))
        self.assertEqual(self.popen.call_count, 2)

    def test_generic_result_still_uses_precise_stderr(self):
        self.run_processes(Process([result(True, result='Claude encountered an error')],
                                   'No conversation found with session ID: old-session', 1), Process([result()]))
        self.assertEqual(self.popen.call_count, 2)

    def test_repeated_missing_session_cannot_loop(self):
        self.run_processes(Process([result(True, errors=['No conversation found with session ID: old-session'])], code=1),
                           Process([result(True, errors=['No conversation found with session ID: wrong-session'])], code=1))
        self.assertEqual(self.popen.call_count, 2)
        self.assertIn('wrong-session', [text for role, text in self.messages if role == 'loi'][-1])

    def test_successful_resume_is_not_replaced(self):
        self.run_processes(Process([result()]))
        self.assertEqual(self.popen.call_count, 1)
        self.assertEqual(self.job['phien'], 'old-session')

    def test_authentication_error_enters_wait_without_erasing_session(self):
        self.run_processes(Process([result(True, errors=[{'message': '401 invalid API key'}])], code=1))
        self.assertEqual(self.job['phien'], 'old-session')
        self.assertEqual(self.state['loai_loi'], 'chua_dang_nhap')
        self.assertIn('401 invalid API key', self.state['loi_tho'])
        self.assertEqual(self.popen.call_count, 1)

    def test_oauth_refresh_keeps_existing_bounded_retry_protocol(self):
        transient = self.run_processes(Process([result(True, error={'message': 'OAuth refresh failed'})], code=1),
                                       im_loi_tam=True)
        self.assertTrue(transient)
        self.assertFalse(self.messages)

    def test_rate_limit_is_not_reclassified_as_network(self):
        self.run_processes(Process([result(True, errors=['429 rate_limit_error: too many requests'])], code=1))
        self.assertEqual(self.state['loai_loi'], 'gioi_han_toc')

    def test_synthetic_api_error_is_used_when_result_has_no_details(self):
        synthetic = {'type': 'assistant', 'message': {'model': '<synthetic>',
                     'content': [{'type': 'text', 'text': 'API Error: ECONNREFUSED'}]}}
        self.run_processes(Process([synthetic, result(True)], code=1))
        self.assertEqual(self.state['loai_loi'], 'loi_mang')
        self.assertIn('ECONNREFUSED', self.state['loi_tho'])

    def test_error_event_without_result_is_used(self):
        self.run_processes(Process([{'type': 'error', 'error': {'message': 'Provider rejected this model'}}], code=1))
        self.assertIn('Provider rejected this model', self.messages[-1][1])

    def test_522_is_short_and_waits_two_minutes(self):
        self.run_processes(Process([result(True, errors=['API Error: 522 ' + '<html>noise</html>' * 1000])], code=1))
        self.assertEqual(self.state['loai_loi'], 'loi_mang')
        self.assertEqual(self.state['loi_mang_cho'], 120)
        self.assertIn('HTTP 522', self.state['loi_tho'])
        self.assertNotIn('<html>', self.state['loi_tho'])
        self.assertLess(len(self.state['loi_tho']), 250)

    def test_structured_522_status_is_understood(self):
        message = self.namespace['_loi_claude']({'error': {'status_code': 522, 'message': 'timed out'}})
        self.assertIn('HTTP 522', message)

    def test_nested_522_result_is_classified(self):
        self.run_processes(Process([result(True, errors=[{'error': {'status': 522, 'message': 'timed out'}}])], code=1))
        self.assertEqual(self.state['loai_loi'], 'loi_mang')
        self.assertEqual(self.state['loi_mang_cho'], 120)

    def test_error_secrets_are_redacted(self):
        key = 'sk-ant-' + 'A' * 40
        message = self.namespace['_loi_claude']({'errors': [f'Authorization: Bearer {key}', 'api_key=abc-secret-value']})
        self.assertNotIn(key, message)
        self.assertNotIn('abc-secret-value', message)

    def test_stderr_log_is_redacted(self):
        key = 'sk-ant-' + 'A' * 40
        self.run_processes(Process([result(True, errors=['Provider rejected model'])],
                                   stderr=f'Authorization: Bearer {key}\napi_key=abc-secret-value', code=1))
        for output in (self.log.getvalue(), self.messages[-1][1], self.state['loi_tho']):
            self.assertNotIn(key, output)
            self.assertNotIn('abc-secret-value', output)

    def test_v4_recovery_clears_only_its_own_session(self):
        self.state.update(v4=True, phien_ep='old-v4')
        self.job['phien_v4'] = 'old-v4'
        self.run_processes(Process([result(True, errors=['No conversation found with session ID: old-v4'])], code=1),
                           Process([{'type': 'system', 'subtype': 'init', 'session_id': 'new-v4'}, result()]))
        self.assertEqual(self.job['phien'], 'old-session')
        self.assertEqual(self.job['phien_v4'], 'new-v4')
        self.assertEqual(self.state['phien_ep'], 'new-v4')
        self.assertNotIn('--resume', self.popen.call_args_list[1].args[0])

    def test_private_session_keeps_main_session(self):
        self.state['phien_rieng'] = True
        self.run_processes(Process([{'type': 'system', 'subtype': 'init', 'session_id': 'private'}, result()]))
        self.assertEqual(self.job['phien'], 'old-session')
        self.assertEqual(self.state['phien_rieng_id'], 'private')
        self.assertNotIn('--resume', self.popen.call_args.args[0])

    def run_network_wait(self, stop_during_wait=False):
        state = {'bi_dung': False, 'loi_mang_cho': 120}
        sleeps = []
        clock = {'now': 0}

        def sleep(seconds):
            sleeps.append(seconds)
            clock['now'] += seconds
            if stop_during_wait:
                state['bi_dung'] = True

        self.namespace['time'] = types.SimpleNamespace(time=lambda: clock['now'], sleep=sleep)
        self.namespace['_gio'] = lambda value: str(value)
        resumed = self.engine._xu_ly_mang('job', state, {})
        return resumed, sleeps

    def test_522_backoff_waits_120_seconds_before_retry(self):
        resumed, sleeps = self.run_network_wait()
        self.assertTrue(resumed)
        self.assertEqual(sum(sleeps), 120)
        self.assertTrue(any('Máy chủ API' in text and '2 phút' in text for role, text in self.messages))
        self.namespace['co_mang'].assert_not_called()

    def test_stop_interrupts_522_wait_within_one_second(self):
        resumed, sleeps = self.run_network_wait(stop_during_wait=True)
        self.assertFalse(resumed)
        self.assertEqual(sum(sleeps), 1)


if __name__ == '__main__':
    unittest.main()
