#!/usr/bin/env python3
"""Check macOS shortcut setup against command boundaries, without an app."""
import json
import os
from pathlib import Path
import subprocess
import sys
import plistlib
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    config = work / 'chezmoi.toml'
    config.touch()
    command = ['chezmoi', '--config', str(config), '--source', str(source)]
    binary = work / 'bin'
    binary.mkdir()
    fixture = binary / 'fixture'
    fixture.write_bytes((source / 'tests/fixtures/rectangle-command').read_bytes())
    fixture.chmod(0o755)
    for name in ('defaults', 'pgrep', 'pkill', 'open', 'sleep'):
        (binary / name).symlink_to(fixture)
    app = work / 'Rectangle.app'
    app.mkdir()
    log = work / 'commands.log'
    running = work / 'running'
    env = dict(os.environ, PATH=f'{binary}:{os.environ["PATH"]}',
               RECTANGLE_TEST_LOG=str(log), RECTANGLE_TEST_RUNNING=str(running))
    for profile in ('personal', 'work'):
        rendered = subprocess.check_output(command + ['--override-data', json.dumps({
            'profile': profile, 'chezmoi': {'os': 'darwin'}}), 'execute-template',
            '--file', str(source / 'run_after_49-configure-rectangle.sh.tmpl')], text=True)
        script = work / 'configure.sh'
        script.write_text(rendered.replace('/Applications/Rectangle.app', str(app)))
        for already_running in (False, True):
            running.unlink(missing_ok=True)
            if already_running:
                running.touch()
            log.write_text('')
            subprocess.run(['bash', str(script)], env=env, check=True, capture_output=True)
            calls = log.read_text().splitlines()
            for action, key in (('previousDisplay', 123), ('nextDisplay', 124)):
                assert f'defaults write com.knollsoft.Rectangle {action} -dict keyCode -int {key} modifierFlags -int 1179648' in calls
            assert ('pkill -TERM -x Rectangle' in calls) == already_running
            assert calls[-1] == 'open -ga Rectangle'
            assert running.exists()
        log.write_text('')
        result = subprocess.run(['bash', str(script)], env=dict(env, RECTANGLE_TEST_STUCK='1'),
                                capture_output=True, text=True)
        assert result.returncode != 0 and 'did not stop' in result.stderr
        assert 'defaults write' not in log.read_text()
    if sys.platform == 'darwin':
        # Validate Apple's actual defaults dictionary syntax in a disposable domain.
        domain = f'test.chezmoi.rectangle.{work.name}'
        try:
            subprocess.run(['defaults', 'write', domain, 'nextDisplay', '-dict',
                            'keyCode', '-int', '124', 'modifierFlags', '-int', '1179648'], check=True)
            preferences = plistlib.loads(subprocess.check_output(['defaults', 'export', domain, '-']))
            assert preferences['nextDisplay'] == {'keyCode': 124, 'modifierFlags': 1179648}
        finally:
            subprocess.run(['defaults', 'delete', domain], check=True, capture_output=True)

    rules = json.loads((source / 'dot_config/karabiner/karabiner.json').read_text())
    shortcuts = rules['profiles'][0]['complex_modifications']['rules'][0]['manipulators']
    for key, action in (('left_arrow', 'previous-display'), ('right_arrow', 'next-display')):
        assert any(m['from']['key_code'] == key and
                   m['from']['modifiers']['mandatory'] == ['command', 'shift'] and
                   action in m['to'][0]['shell_command'] for m in shortcuts)
print('Rectangle: display shortcuts, running-app restart, timeout and Karabiner mappings passed')
