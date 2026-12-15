#!/usr/bin/env python3
"""Exercise configured Homebrew preference and Bun trust without real installs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    config = work / 'chezmoi.toml'
    config.touch()
    helpers = work / 'helpers.sh'
    binary_dir = work / 'bin'
    binary_dir.mkdir()
    (binary_dir / 'bash').symlink_to(shutil.which('bash'))
    for name in ('brew', 'bun'):
        (binary_dir / name).symlink_to(source / 'tests/fixtures/js-package-command')
    log = work / 'commands.log'
    env = dict(os.environ, HOME=str(work), PATH=str(binary_dir), JS_HELPERS_FILE=str(helpers), PROFILE_TEST_LOG=str(log))
    env.pop('NODE_USE_SYSTEM_CA', None)
    env.pop('NODE_TLS_REJECT_UNAUTHORIZED', None)

    def render(profile, overrides=None):
        helpers.write_text(subprocess.check_output([
            'chezmoi', '--config', str(config), '--source', str(source), '--override-data',
            json.dumps({'profile': profile, 'profiles': {profile: overrides or {}}}),
            'execute-template', '{{ $p := includeTemplate "installation-profile" . | fromJson }}{{ includeTemplate "js-tools.sh" $p }}'], text=True))

    def run(*arguments, failing=False):
        log.write_text('')
        result = subprocess.run([shutil.which('bash'), str(source / 'tests/fixtures/js-tool-driver'), *arguments],
                                env=dict(env, JS_TEST_FAIL_BREW='1' if failing else '0'), capture_output=True, text=True)
        return result.returncode, log.read_text()

    render('work')
    assert run('tool', 'tsc', 'typescript', 'typescript') == (0, 'brew|install typescript|system-ca=1|insecure=\n')
    assert run('tool', 'typescript-language-server', 'typescript-language-server', 'typescript-language-server')[1].startswith('brew|install typescript-language-server|')
    assert run('node') == (0, 'brew|install node|system-ca=1|insecure=\n')
    status, calls = run('tool', 'tsc', 'typescript', 'typescript', failing=True)
    assert status == 42 and 'bun|' not in calls, (status, calls)
    (binary_dir / 'tsc').symlink_to(source / 'tests/fixtures/js-package-command')
    assert run('tool', 'tsc', 'typescript', 'typescript') == (0, '')
    (binary_dir / 'tsc').unlink()
    render('personal')
    assert run('tool', 'tsc', 'typescript', 'typescript') == (0, 'bun|add -g typescript|system-ca=|insecure=\n')
    render('work', {'preferBrew': False})
    assert run('tool', 'tsc', 'typescript', 'typescript') == (0, 'bun|add -g typescript|system-ca=1|insecure=\n')
    render('work')
    (binary_dir / 'brew').unlink()
    assert run('tool', 'tsc', 'typescript', 'typescript') == (0, 'bun|add -g typescript|system-ca=1|insecure=\n')
print('JavaScript tools: configured Homebrew preferred, failures preserved, Bun fallback keeps TLS verification')
