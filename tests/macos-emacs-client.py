#!/usr/bin/env python3
"""Exercise the Dock launcher without a Mac, GUI, or real daemon."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1]
launcher = source / 'Applications/Emacs Client.app/Contents/MacOS/executable_EmacsClient'
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    home = work / 'home'
    binary = work / 'bin'
    binary.mkdir()
    log = work / 'calls'
    count = work / 'count'
    fixture = work / 'client'
    shutil.copy2(source / 'tests/fixtures/emacsclient-command', fixture)
    fixture.chmod(0o755)
    for name in ('launchctl', 'sleep'):
        (binary / name).symlink_to(source / 'tests/fixtures/profile-command')
    for name in ('bash',):
        (binary / name).symlink_to(shutil.which(name))
    fallback = home / '.local/bin/emacsclient'
    fallback.parent.mkdir(parents=True)
    fallback.symlink_to(fixture)
    # Remove host Homebrew paths to keep this test isolated on macOS as well.
    script = work / 'launcher'
    script.write_text(launcher.read_text().replace('/opt/homebrew/bin/emacsclient', str(work / 'missing-arm'))
                      .replace('/usr/local/bin/emacsclient', str(work / 'missing-intel')))
    env = dict(os.environ, HOME=str(home), PATH=str(binary), CLIENT_LOG=str(log),
               CLIENT_COUNT=str(count), PROFILE_TEST_LOG=str(log), DISPLAY='invalid-x-display')
    for layout in ('bin', 'bin-arm64-11', 'fallback'):
        client = home / f'Applications/Emacs.app/Contents/MacOS/{layout}/emacsclient'
        if layout != 'fallback':
            client.parent.mkdir(parents=True)
            client.symlink_to(fixture)
        else:
            client = fallback
        for failures in (0, 2, 31):
            log.write_text('')
            count.unlink(missing_ok=True)
            result = subprocess.run([shutil.which('zsh'), str(script), 'file with spaces.txt'],
                                    env=dict(env, CLIENT_FAILED_PROBES=str(failures)),
                                    capture_output=True, text=True)
            calls = log.read_text()
            assert (result.returncode == 0) == (failures < 31), result.stderr
            assert str(client) in calls, calls
            if layout != 'fallback':
                assert str(fallback) not in calls, calls
            assert ('launchctl kickstart' in calls) == (failures > 0), calls
            if failures < 31:
                assert '<--display=ns> <-c> <-n> <file with spaces.txt>' in calls, calls
            else:
                assert 'did not become ready' in result.stderr
                assert '<--display=ns>' not in calls
        if layout != 'fallback':
            client.unlink()
    log.write_text('')
    count.unlink(missing_ok=True)
    result = subprocess.run([shutil.which('zsh'), str(script)],
                            env=dict(env, CLIENT_FRAME_STATUS='42'), capture_output=True)
    assert result.returncode == 42
    fallback.unlink()
    result = subprocess.run([shutil.which('zsh'), str(script)], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and 'emacsclient not found' in result.stderr
print('macOS Emacs Client: bundled priority, Cocoa display, readiness and errors passed')
