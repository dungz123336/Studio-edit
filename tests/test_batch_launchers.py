"""Exercise the Windows wrappers without starting Studio or installing anything."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PROBE = r"""
param([switch]$Check, [switch]$NoBrowser, [switch]$Stop, [string]$SystemPython)
$ErrorActionPreference = 'Stop'
[pscustomobject]@{
    ProcessPolicy = [string](Get-ExecutionPolicy -Scope Process)
    EffectivePolicy = [string](Get-ExecutionPolicy)
    SignatureStatus = [string](Get-AuthenticodeSignature -FilePath (Join-Path $PSHOME 'powershell.exe')).Status
    Check = [bool]$Check
    NoBrowser = [bool]$NoBrowser
    Stop = [bool]$Stop
    SystemPython = $SystemPython
    ScriptPath = $MyInvocation.MyCommand.Path
} | ConvertTo-Json | Set-Content -LiteralPath $env:STUDIO_BATCH_TEST_REPORT -Encoding UTF8
"""


@unittest.skipUnless(os.name == 'nt', 'Windows batch launchers')
class BatchLaunchers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        powershell = shutil.which('powershell.exe')
        if not powershell:
            raise unittest.SkipTest('Windows PowerShell is not installed')
        baseline_env = {key: value for key, value in os.environ.items() if key.upper() != 'PSMODULEPATH'}
        baseline = subprocess.run(
            [powershell, '-NoLogo', '-NoProfile', '-Command',
             "[pscustomobject]@{ProcessPolicy=[string](Get-ExecutionPolicy -Scope Process);"
             "EffectivePolicy=[string](Get-ExecutionPolicy)} | ConvertTo-Json"],
            env=baseline_env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30,
        )
        if baseline.returncode:
            raise RuntimeError('Unable to inspect inherited PowerShell policy: ' + baseline.stderr)
        cls.baseline = json.loads(baseline.stdout.lstrip('\ufeff'))

    def run_wrapper(self, name, arguments, expected):
        cache = ROOT / '.cache'
        cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='batch wrapper có dấu ', dir=cache) as folder:
            fixture = Path(folder)
            shutil.copyfile(ROOT / name, fixture / name)
            (fixture / 'bootstrap.ps1').write_text(PROBE, encoding='utf-8-sig')
            report = fixture / 'report.json'
            env = dict(os.environ, STUDIO_BATCH_TEST_REPORT=str(report))
            completed = subprocess.run(
                [os.environ.get('COMSPEC', 'cmd.exe'), '/d', '/c', name, *arguments(fixture)],
                cwd=fixture, env=env, input='', capture_output=True,
                text=True, encoding='utf-8', errors='replace', timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertTrue(report.is_file(), 'The wrapper did not invoke its adjacent bootstrap')
            data = json.loads(report.read_text(encoding='utf-8-sig'))
            self.assertEqual(data['ScriptPath'], str(fixture / 'bootstrap.ps1'))
            self.assertEqual(data['ProcessPolicy'], self.baseline['ProcessPolicy'])
            self.assertEqual(data['EffectivePolicy'], self.baseline['EffectivePolicy'])
            self.assertTrue(data['SignatureStatus'], 'The signature command could not load its security module')
            for key, value in expected(fixture).items():
                self.assertEqual(data[key], value)

    def test_start_preserves_check_option_and_inherited_policy(self):
        self.run_wrapper('start.bat', lambda fixture: ['--check'],
                         lambda fixture: dict(Check=True, NoBrowser=False, Stop=False))

    def test_stop_preserves_stop_option_and_inherited_policy(self):
        self.run_wrapper('stop.bat', lambda fixture: [],
                         lambda fixture: dict(Check=False, NoBrowser=False, Stop=True))

    def test_setup_passes_explicit_python_path_and_inherited_policy(self):
        def arguments(fixture):
            python = fixture / 'Python 3.12 chính thức.exe'
            python.write_bytes(b'not executed by the probe')
            return [str(python)]
        self.run_wrapper('setup-system-python.bat', arguments,
                         lambda fixture: dict(SystemPython=str(fixture / 'Python 3.12 chính thức.exe')))


if __name__ == '__main__':
    unittest.main()
