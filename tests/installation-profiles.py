#!/usr/bin/env python3
"""Check profile selection and fail-closed deployment without real installs."""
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
    config.write_text('[data]\nprofile = "work"\n')
    home = work / 'home'
    home.mkdir()
    checkout = work / 'source'
    shutil.copytree(source, checkout, ignore=shutil.ignore_patterns(
        '.git', 'tmp', '.agents', '.codex', '.aws', '.rumdl_cache'))
    # Future tools and AI configuration must remain excluded automatically.
    (checkout / 'run_before_99-unapproved.sh').touch()
    (checkout / 'dot_claude').mkdir()
    (checkout / 'dot_claude/settings.json').write_text('{}')
    command = ['chezmoi', '--config', str(config), '--source', str(checkout),
               '--destination', str(home), '--cache', str(work / 'cache'),
               '--persistent-state', str(work / 'state')]

    def run(*arguments, data=None, check=True):
        override = ['--override-data', json.dumps(data)] if data is not None else []
        return subprocess.run(command + override + list(arguments), check=check,
                              capture_output=True, text=True)

    for platform in ('linux', 'darwin'):
        data = {'chezmoi': {'os': platform}, 'installPackages': True}
        managed = set(run('managed', data=data).stdout.splitlines())
        expected = {'.config', '.config/emacs', '.config/emacs-machine.el', '.local', '.local/bin',
                    '.local/bin/chezmoi-options', '18-install-emacs.sh'}
        if platform == 'linux':
            expected.update({'.local/share', '.local/share/applications',
                             '.local/share/applications/emacs-client.desktop'})
        assert managed == expected, (platform, managed ^ expected)
        policy = run('execute-template', '--file', str(checkout / 'dot_config/emacs-machine.el.tmpl'), data=data).stdout
        assert 'be/allow-tool-installation nil' in policy and 'be/allow-private-config nil' in policy
        script = run('execute-template', '--file', str(checkout / 'run_before_18-install-emacs.sh.tmpl'),
                     data=data).stdout
        rendered = work / 'install.sh'
        rendered.write_text(script)
        subprocess.run(['bash', '-n', str(rendered)], check=True)
        assert 'git@github.com:pasunboneleve/emacs.d.git' in run(
            'execute-template', '--file', str(checkout / '.chezmoiexternal.toml'), data=data).stdout

    # Local customization must work without editing repository defaults.
    config.write_text('[data]\nprofile = "work"\n[data.profiles.work]\n'
                      'installEmacs = false\nemacsConfig = false\n'
                      'paths = [".config/flake8"]\nlinuxPaths = []\ndarwinPaths = []\n')
    assert set(run('managed').stdout.splitlines()) == {'.config', '.config/flake8'}
    assert not run('execute-template', '--file', str(checkout / '.chezmoiexternal.toml')).stdout.strip()
    config.write_text('')
    personal = set(run('managed').stdout.splitlines())
    assert {'22-install-userland-tools.sh', '21-install-ghcup.sh', '.gitconfig'} <= personal
    policy = run('execute-template', '--file', str(checkout / 'dot_config/emacs-machine.el.tmpl')).stdout
    assert 'be/allow-tool-installation t' in policy and 'be/allow-private-config t' in policy
    for profile in ('personal', 'work'):
        for transport, url in (('ssh', 'git@github.com:pasunboneleve/emacs.d.git'),
                               ('https', 'https://github.com/pasunboneleve/emacs.d.git')):
            selection = {'profile': profile, 'installPackages': True,
                         'profiles': {profile: {'emacsGitTransport': transport}}}
            external = run('execute-template', '--file', str(checkout / '.chezmoiexternal.toml'), data=selection).stdout
            assert f'url = "{url}"' in external
            bootstrap = run('execute-template', '--file', str(checkout / 'run_before_10-install-packages.sh.tmpl'), data=selection).stdout
            assert f'git clone "{url}" "$config_dir"' in bootstrap
    assert run('managed', data={'profiles': {'personal': {'emacsGitTransport': 'ftp'}}}, check=False).returncode != 0
    assert not any(path.startswith(('tmp/', '.agents/', '.codex/', '.aws/')) for path in personal)
    legacy = run('execute-template', '--file', str(checkout / 'run_before_10-install-packages.sh.tmpl'),
                 data={'installPackages': True, 'skipEmacsConfig': True}).stdout
    assert 'skip_emacs_config="1"' in legacy
    for data in ({'profile': 'wrok'}, {'profile': ''}, {'profile': False},
                 {'profile': 'work', 'profiles': {'work': {'restricted': 'false'}}}):
        assert run('managed', data=data, check=False).returncode != 0

    # Execute the real installer with fixture commands; never touch host packages.
    config.write_text('[data]\nprofile = "work"\n')
    binary_dir = work / 'bin'
    binary_dir.mkdir()
    fixture = source / 'tests/fixtures/profile-command'
    bash = shutil.which('bash')
    for manager, expected in (('brew', 'brew install --cask emacs-app'),
                              ('dnf', 'sudo dnf install -y emacs'),
                              ('apt-get', 'sudo apt-get install -y emacs'),
                              ('emacs', '')):
        rendered.write_text(run('execute-template', '--file', str(checkout / 'run_before_18-install-emacs.sh.tmpl'),
                                data={'chezmoi': {'os': 'darwin' if manager == 'brew' else 'linux'}}).stdout)
        for entry in binary_dir.iterdir():
            entry.unlink()
        for name in (manager, 'sudo'):
            (binary_dir / name).symlink_to(fixture)
        (binary_dir / 'bash').symlink_to(bash)
        log = work / 'commands.log'
        log.write_text('')
        env = dict(os.environ, HOME=str(home), PATH=str(binary_dir), PROFILE_TEST_LOG=str(log))
        subprocess.run([bash, str(rendered)], env=env, check=True, capture_output=True, text=True)
        assert log.read_text().strip() == expected
    (binary_dir / 'emacs').unlink()
    result = subprocess.run([bash, str(rendered)], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and 'approved package manager' in result.stderr
print('Installation profiles: Linux/macOS allowlists, defaults, overrides, errors, and Emacs-only install passed')
