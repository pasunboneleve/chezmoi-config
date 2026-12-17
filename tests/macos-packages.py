#!/usr/bin/env python3
"""Exercise the rendered macOS installer with Homebrew failures, without installs."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    config = work / 'chezmoi.toml'
    config.touch()
    rendered = subprocess.check_output([
        'chezmoi', '--config', str(config), '--source', str(source),
        '--override-data', json.dumps({'chezmoi': {'os': 'darwin'},
                                      'skipEmacsConfig': False,
                                      'profiles': {'personal': {'emacsConfig': False}}}),
        'execute-template', '--file', str(source / 'run_before_10-install-packages.sh.tmpl'),
    ], text=True)
    assert 'install_brew_packages --formula' in rendered, 'must render macOS branch'
    script = work / 'install.sh'
    script.write_text(rendered)
    subprocess.run(['bash', '-n', str(script)], check=True)
    aliases = work / 'Aliases'
    aliases.mkdir()
    (aliases / 'emacs-plus').symlink_to('../Formula/emacs-plus@99.rb')
    brew = work / 'brew'
    shutil.copy2(source / 'tests/fixtures/brew-packages', brew)
    brew.chmod(0o755)
    brew_bin = work / 'brew-prefix/bin'
    brew_bin.mkdir(parents=True)
    for tool in ('kata', 'roborev'):
        (brew_bin / tool).touch(mode=0o755)
    old_kata = work / 'go/bin/kata'
    old_kata.parent.mkdir(parents=True)
    old_kata.write_text('old Kata fixture')
    old_kata.chmod(0o755)
    for failing in ('0', '1'):
        log = work / f'brew-{failing}.log'
        env = dict(os.environ, HOME=str(work), PATH=f'{work}:/usr/bin:/bin',
                   BREW_LOG=str(log), FAIL_BREW=failing)
        result = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        calls = log.read_text().splitlines()
        assert calls.count('untap zegervdv/zathura') == 1
        assert 'tap zegervdv/zathura' not in calls
        assert 'install --formula homebrew-zathura/zathura/zathura-pdf-poppler' in calls
        assert 'install --formula zsh-syntax-highlighting' in calls
        assert 'install --formula d12frosted/emacs-plus/emacs-plus@99' in calls
        assert 'install --cask windows-app' in calls
        for package in ('rectangle', 'karabiner-elements', 'stats', 'codex', 'chatgpt',
                        'agentsview', 'roborev'):
            assert f'install --cask {package}' in calls
        assert 'install --formula kata' in calls
        assert 'install --formula roborev' not in calls
        assert 'install --cask kata' not in calls
        assert not old_kata.exists()
        assert [backup.read_text() for backup in old_kata.parent.glob('kata.chezmoi-backup.*/kata')] == [
            'old Kata fixture']
        resolved = subprocess.check_output(['bash', '-c', 'command -v kata'], text=True,
                                           env=dict(env, PATH=f'{old_kata.parent}:{brew_bin}:/usr/bin:/bin'))
        assert resolved.strip() == str(brew_bin / 'kata')
        assert 'Emacs batch setup' not in result.stdout
        if failing == '1':
            assert 'exit 42' in result.stderr
            assert 'Homebrew setup is incomplete' in result.stderr
            for request in ('untap zegervdv/zathura', 'tap homebrew-zathura/zathura',
                            'install --formula awscli', 'install --cask codex'):
                assert f'  brew {request}\n' in result.stderr
        else:
            assert 'WARNING:' not in result.stderr
    rendered = subprocess.check_output([
        'chezmoi', '--config', str(config), '--source', str(source),
        '--override-data', json.dumps({'profile': 'work', 'chezmoi': {'os': 'darwin'},
                                      'skipEmacsConfig': True}),
        'execute-template', '--file', str(source / 'run_before_10-install-packages.sh.tmpl'),
    ], text=True)
    script.write_text(rendered)
    log = work / 'brew-work.log'
    env = dict(os.environ, HOME=str(work), PATH=f'{work}:/usr/bin:/bin',
               BREW_LOG=str(log), FAIL_BREW='0')
    result = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    calls = log.read_text().splitlines()
    for package in ('starship', 'atuin', 'carapace', 'direnv', 'pandoc', 'ripgrep', 'zoxide', 'git', 'docker'):
        assert f'install --formula {package}' in calls
    assert 'install --formula d12frosted/emacs-plus/emacs-plus@99' in calls
    assert 'install --formula cloudflared' not in calls
    for package in ('rectangle', 'karabiner-elements', 'stats'):
        assert f'install --cask {package}' in calls
    for package in ('windows-app', 'codex', 'chatgpt', 'agentsview', 'roborev', 'kata'):
        assert f'install --cask {package}' not in calls
        assert f'install --formula {package}' not in calls
    for profile in ('personal', 'work'):
        for settings, expected in (
                ({'profiles': {profile: {'installStats': False}}}, 'no-stats'),
                ({'profiles': {profile: {'installPackages': False}}}, 'no-packages'),
                ({'installPackages': False}, 'no-packages'),
                ({'installPackages': True,
                  'profiles': {profile: {'installPackages': False}}}, 'all')):
            selection = {'profile': profile, 'chezmoi': {'os': 'darwin'}, **settings}
            rendered = subprocess.check_output([
                'chezmoi', '--config', str(config), '--source', str(source),
                '--override-data', json.dumps(selection), 'execute-template',
                '--file', str(source / 'run_before_10-install-packages.sh.tmpl'),
            ], text=True)
            script.write_text(rendered)
            subprocess.run(['bash', '-n', str(script)], check=True)
            log.unlink(missing_ok=True)
            result = subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            calls = log.read_text().splitlines() if log.exists() else []
            if expected == 'no-packages':
                assert not calls, calls
            else:
                assert 'install --formula ripgrep' in calls
                assert 'install --cask rectangle' in calls
                assert 'install --cask karabiner-elements' in calls
                assert ('install --cask stats' in calls) == (expected == 'all')

    config.write_text('[data]\ninstallPackages = false\n')
    disabled = subprocess.check_output([
        'chezmoi', '--config', str(config), '--source', str(source),
        '--override-data', '{"chezmoi":{"os":"darwin"}}', 'execute-template',
        '--file', str(source / 'run_before_10-install-packages.sh.tmpl'),
    ], text=True)
    script.write_text(disabled)
    log.unlink(missing_ok=True)
    result = subprocess.run(['bash', str(script)], env=env, capture_output=True,
                            text=True, check=True)
    assert 'installPackages is disabled' in result.stdout
    assert not log.exists()

    config.write_text('[data]\nprofile = "work"\n')
    ai_casks = {
        'installAgentsView': 'agentsview', 'installChatGPT': 'chatgpt',
        'installCodex': 'codex', 'installClaude': 'claude',
        'installClaudeCli': 'claude-code', 'installCopilot': 'copilot-cli',
        'installCopilotApp': 'github-copilot-app',
    }
    for switch, cask in ai_casks.items():
        config.write_text(f'[data]\nprofile = "work"\n[data.profiles.work]\n{switch} = true\n')
        rendered = subprocess.check_output([
            'chezmoi', '--config', str(config), '--source', str(source),
            '--override-data', '{"chezmoi":{"os":"darwin"}}', 'execute-template',
            '--file', str(source / 'run_before_10-install-packages.sh.tmpl'),
        ], text=True)
        script.write_text(rendered)
        log.unlink(missing_ok=True)
        subprocess.run(['bash', str(script)], env=env, capture_output=True, text=True, check=True)
        calls = log.read_text().splitlines()
        requested = {name for name in ai_casks.values() if f'install --cask {name}' in calls}
        assert requested == {cask}, (switch, requested)
print('macOS package installer: personal behavior and work exclusions with ordinary tools retained passed')
