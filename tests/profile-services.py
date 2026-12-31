#!/usr/bin/env python3
"""Execute service hooks against stale agent installs without starting services."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    home = work / 'home'
    binary_dir = work / 'bin'
    binary_dir.mkdir()
    config = work / 'chezmoi.toml'
    config.touch()
    command = ['chezmoi', '--config', str(config), '--source', str(source)]
    logger = source / 'tests/fixtures/profile-command'
    for name in ('systemctl', 'launchctl', 'lsregister', 'sleep', 'pgrep', 'emacs', 'xremap-gnome', 'kata', 'roborev', 'agentsview', 'kenn'):
        (binary_dir / name).symlink_to(logger)
    for name in ('bash', 'mkdir', 'ln', 'mktemp', 'mv', 'awk', 'cmp', 'rm'):
        (binary_dir / name).symlink_to(shutil.which(name))
    (binary_dir / 'brew').symlink_to(source / 'tests/fixtures/brew-unavailable-formula')
    cask_app = work / 'cask/Emacs.app'
    executable = cask_app / 'Contents/MacOS/Emacs'
    executable.parent.mkdir(parents=True)
    shutil.copy2(logger, executable)
    executable.chmod(0o755)
    launchagents = home / 'Library/LaunchAgents'
    launchagents.mkdir(parents=True)
    (home / '.config/emacs/.git').mkdir(parents=True)
    for label in ('gnu.emacs.daemon', 'go.kenn.kata.daemon', 'io.roborev.daemon', 'io.kenn.agentsview'):
        (launchagents / f'{label}.plist').touch()
    kenn_config = home / '.kenn/config.toml'
    kenn_config.parent.mkdir()
    initial_config = '[updates]\nautomatic = true\n\n[apps.agentsview]\nport = 50780\nhealth_path = "/health"\n\n[apps.custom]\nport = 9999\n'
    expected_config = initial_config.replace('50780', '4601') + '\n[apps.roborev]\nport = 4602\n'
    for profile in ('personal', 'work'):
        for platform, template in (('linux', 'run_after_50-user-services-linux.sh.tmpl'),
                                   ('darwin', 'run_after_51-configure-macos.sh.tmpl')):
            kenn_config.write_text(initial_config)
            rendered = subprocess.check_output(command + ['--override-data', json.dumps({
                'profile': profile, 'chezmoi': {'os': platform}}),
                'execute-template', '--file', str(source / template)], text=True)
            # Substitute only macOS-specific absolute platform dependencies.
            rendered = rendered.replace('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister',
                                        str(binary_dir / 'lsregister'))
            rendered = rendered.replace('for app in /Applications/Emacs.app ', f'for app in "{cask_app}" ')
            script = work / 'services.sh'
            script.write_text(rendered)
            if platform == 'darwin':
                old_config = home / '.emacs.d'
                old_config.mkdir()
                (old_config / 'private-settings.el').write_text('keep this')
            log = work / 'services.log'
            log.write_text('')
            env = dict(os.environ, HOME=str(home), PATH=str(binary_dir), PROFILE_TEST_LOG=str(log))
            result = subprocess.run([shutil.which('bash'), str(script)], env=env, text=True, capture_output=True)
            assert result.returncode == 0, (profile, platform, result.stderr)
            calls = log.read_text()
            assert ('emacs.service' if platform == 'linux' else 'gnu.emacs.daemon') in calls
            for agent in ('kata', 'roborev'):
                assert (agent in calls) == (profile == 'personal'), (profile, platform, calls)
            service = 'agentsview.service' if platform == 'linux' else 'io.kenn.agentsview'
            assert (service in calls) == (profile == 'personal'), calls
            if profile == 'personal':
                assert 'roborev config set --global web.listen 127.0.0.1:4602' in calls
                if platform == 'linux':
                    assert 'systemctl --user restart agentsview.service' in calls
                    assert 'systemctl --user restart roborev.service' in calls
                assert kenn_config.read_text() == expected_config
                assert 'kenn daemon restart' in calls
                log.write_text('')
                subprocess.run([shutil.which('bash'), str(script)], env=env, check=True, capture_output=True)
                assert kenn_config.read_text() == expected_config
                assert 'kenn daemon restart' not in log.read_text()
                kenn_config.unlink()
                log.write_text('')
                subprocess.run([shutil.which('bash'), str(script)], env=env, check=True, capture_output=True)
                assert not kenn_config.exists()
                assert 'kenn daemon restart' not in log.read_text()
            else:
                assert kenn_config.read_text() == initial_config
                assert 'kenn daemon restart' not in calls
            if platform == 'darwin':
                assert (home / 'Applications/Emacs.app').resolve() == cask_app.resolve()
                assert not old_config.exists()
                backups = list(home.glob('.emacs.d.chezmoi-backup.*/config/private-settings.el'))
                assert backups and all(path.read_text() == 'keep this' for path in backups)
    # Employer-provided apps must work without Homebrew, even with a separate
    # terminal-only emacs present on PATH.
    (binary_dir / 'brew').unlink()
    log.write_text('')
    subprocess.run([shutil.which('bash'), str(script)], env=env, check=True, capture_output=True, text=True)
    assert 'gnu.emacs.daemon' in log.read_text()
    (home / '.config/emacs/init.el').touch()
    (binary_dir / 'timeout').symlink_to(source / 'tests/fixtures/timeout-command')
    bootstrap = subprocess.check_output(command + ['--override-data', json.dumps({
        'profile': 'work', 'installPackages': True, 'chezmoi': {'os': 'darwin'}}),
        'execute-template', '--file', str(source / 'run_after_24-bootstrap-emacs.sh.tmpl')], text=True)
    bootstrap = bootstrap.replace('for app in /Applications/Emacs.app ', f'for app in "{cask_app}" ')
    script.write_text(bootstrap)
    log.write_text('')
    subprocess.run([shutil.which('bash'), str(script)], env=env, check=True, capture_output=True, text=True)
    assert log.read_text().startswith('Emacs --batch '), log.read_text()
    (binary_dir / 'emacs').unlink()
    standalone = subprocess.check_output(command + ['--override-data', json.dumps({
        'profile': 'work', 'chezmoi': {'os': 'darwin'}}),
        'execute-template', '--file', str(source / 'run_before_18-install-emacs.sh.tmpl')], text=True)
    standalone = standalone.replace('for app in /Applications/Emacs.app ', f'for app in "{cask_app}" ')
    script.write_text(standalone)
    result = subprocess.run([shutil.which('bash'), str(script)], env=env, check=True, capture_output=True, text=True)
    assert 'Emacs is already installed at' in result.stdout
print('Profile services: Emacs enabled, stale Kata/Roborev excluded in work; personal preserved')
