#!/usr/bin/env python3
"""Check profile selection, targeted exclusions and editor installation."""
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
    # Ordinary additions stay available; AI configuration stays excluded.
    (checkout / 'run_before_99-ordinary-tool.sh').touch()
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
        required = {'.config/emacs', '.config/emacs-machine.el', '.local/bin/chezmoi-options',
                    '18-install-emacs.sh', '19-install-shell-tools.sh', '22-install-userland-tools.sh',
                    '.bashrc', '.zshrc', '.config/starship.toml', '.config/shell/env',
                    '.gnupg/gpg-agent.conf', '.ghci', '99-ordinary-tool.sh'}
        forbidden = {'.gitconfig', '20-install-hx.sh', '21-install-ghcup.sh', '23-enforce-agent-configs.sh',
                     '.local/bin/install-codex-latest', '.local/bin/enforce-agent-configs',
                     '.claude/settings.json', '.config/systemd/user/kata.service',
                     '.config/systemd/user/roborev.service', '.config/systemd/user/agentsview.service',
                     'Library/LaunchAgents/go.kenn.kata.daemon.plist',
                     'Library/LaunchAgents/io.roborev.daemon.plist',
                     'Library/LaunchAgents/io.kenn.agentsview.plist'}
        if platform == 'linux':
            required.update({'.config/systemd/user/emacs.service',
                             '.local/share/applications/emacs-client.desktop'})
        else:
            required.update({'Library/LaunchAgents/gnu.emacs.daemon.plist',
                             'Applications/Emacs Client.app/Contents/MacOS/EmacsClient',
                             '.config/karabiner/karabiner.json', '51-configure-macos.sh', '52-pin-emacs-client.sh'})
        assert required <= managed, (platform, required - managed)
        assert not forbidden & managed, (platform, forbidden & managed)
        policy = run('execute-template', '--file', str(checkout / 'dot_config/emacs-machine.el.tmpl'), data=data).stdout
        assert 'be/allow-tool-installation t' in policy and 'be/allow-private-config t' in policy
        assert 'be/profile-without-haskell-installation' not in policy
        policy_path = work / 'emacs-machine.el'
        policy_path.write_text(policy)
        subprocess.run(['emacs', '-Q', '--batch', '-l', str(source / 'tests/fixtures/emacs-profile-policy.el')],
                       env=dict(os.environ, PROFILE_POLICY_FILE=str(policy_path)), check=True)
        for template in ('run_before_10-install-packages.sh.tmpl', 'run_after_22-install-userland-tools.sh.tmpl',
                         'run_after_24-bootstrap-emacs.sh.tmpl',
                         'run_after_49-configure-rectangle.sh.tmpl', 'run_after_50-user-services-linux.sh.tmpl', 'run_after_51-configure-macos.sh.tmpl',
                         'dot_config/shell/env.tmpl', 'dot_zshrc.tmpl'):
            content = run('execute-template', '--file', str(checkout / template), data=data).stdout
            script = work / 'syntax.sh'
            script.write_text(content)
            subprocess.run(['zsh' if template == 'dot_zshrc.tmpl' else 'bash', '-n', str(script)], check=True)
        userland = run('execute-template', '--file', str(checkout / 'run_after_22-install-userland-tools.sh.tmpl'), data=data).stdout
        for call in ('install_jira', 'install_rush', 'install_devloop', 'install_rumdl', 'install_zellij'):
            assert call in userland.splitlines()
        for call in ('install_kata', 'install_skilpel', 'install_codex_acp', 'install_antigravity', 'install_claude_cli'):
            assert call not in userland.splitlines()
        for call in ('install_js_tool bw @bitwarden/cli bitwarden-cli', 'install_js_tool opencode opencode-ai opencode',
                     '  install_from_script roborev https://roborev.io/install.sh',
                     '  install_from_script agentsview https://agentsview.io/install.sh',
                     '  install_from_script beads https://raw.githubusercontent.com/gastownhall/beads/main/scripts/install.sh'):
            assert call not in userland.splitlines()
        env_source = run('execute-template', '--file', str(checkout / 'dot_config/shell/env.tmpl'), data=data).stdout
        assert '.grok' not in env_source and '.lmstudio' not in env_source
        assert 'export NODE_USE_SYSTEM_CA=1' in env_source
        script = run('execute-template', '--file', str(checkout / 'run_before_18-install-emacs.sh.tmpl'),
                     data=data).stdout
        rendered = work / 'install.sh'
        rendered.write_text(script)
        subprocess.run(['bash', '-n', str(rendered)], check=True)
        assert 'git@github.com:pasunboneleve/emacs.d.git' in run(
            'execute-template', '--file', str(checkout / '.chezmoiexternal.toml'), data=data).stdout

    no_scopes = {'profile': 'work', 'profiles': {'work': {'gitDirectoryIdentities': False}}}
    scope_paths = set(run('managed', data=no_scopes).stdout.splitlines())
    assert not {'.config/git/directories', '.config/git/personal', '.config/git/personal.ssh', '40-configure-git.sh'} & scope_paths

    # Work opt-ins restore only the requested desktop tools and Git identity.
    desktop = {'profile': 'work', 'installPackages': True, 'chezmoi': {'os': 'darwin'},
               'profiles': {'work': {'installRectangle': True, 'installKarabiner': True, 'gitConfig': True}}}
    managed = set(run('managed', data=desktop).stdout.splitlines())
    assert {'40-configure-git.sh', '.config/karabiner/karabiner.json'} <= managed
    assert '.gitconfig' not in managed
    for enabled in (False, True):
        desktop['profiles']['work'].update(installRectangle=enabled, installKarabiner=enabled)
        packages = run('execute-template', '--file', str(checkout / 'run_before_10-install-packages.sh.tmpl'), data=desktop).stdout
        services = run('execute-template', '--file', str(checkout / 'run_after_49-configure-rectangle.sh.tmpl'), data=desktop).stdout
        assert ('    rectangle \\' in packages) == enabled
        assert ('    karabiner-elements \\' in packages) == enabled
        assert ('configure_rectangle' in services) == enabled
        assert '    ghostty \\' in packages

    # Local customization must work without editing repository defaults.
    config.write_text('[data]\nprofile = "work"\n[data.profiles.work]\n'
                      'restricted = true\ninstallEmacs = false\nemacsConfig = false\n'
                      'paths = [".config/flake8"]\nlinuxPaths = []\ndarwinPaths = []\n')
    assert set(run('managed').stdout.splitlines()) == {'.config', '.config/flake8'}
    assert not run('execute-template', '--file', str(checkout / '.chezmoiexternal.toml')).stdout.strip()
    config.write_text('')
    personal = set(run('managed').stdout.splitlines())
    assert '22-install-userland-tools.sh' in personal
    ai_calls = {
        'installOpenCode': 'install_js_tool opencode opencode-ai opencode',
        'installClaudeAcp': 'install_js_tool claude-agent-acp @agentclientprotocol/claude-agent-acp',
        'installCopilot': 'install_js_tool copilot @github/copilot',
        'installSkilpel': 'install_skilpel',
        'installCodexAcp': 'install_codex_acp',
        'installAntigravity': 'install_antigravity',
        'installClaudeCli': 'install_claude_cli',
    }
    for switch, call in ai_calls.items():
        selection = {'profile': 'personal', 'chezmoi': {'os': 'linux'},
                     'profiles': {'personal': {'installAiTools': False, switch: True}}}
        userland = run('execute-template', '--file', str(checkout / 'run_after_22-install-userland-tools.sh.tmpl'),
                       data=selection).stdout
        assert set(ai_calls.values()).intersection(userland.splitlines()) == {call}, switch
    selection = {'profile': 'work', 'chezmoi': {'os': 'linux'},
                 'profiles': {'personal': {'installAiTools': True, 'installCopilot': True}}}
    userland = run('execute-template', '--file', str(checkout / 'run_after_22-install-userland-tools.sh.tmpl'),
                   data=selection).stdout
    assert not set(ai_calls.values()).intersection(userland.splitlines())
    for platform in ('darwin', 'linux'):
        userland = run('execute-template', '--file', str(checkout / 'run_after_22-install-userland-tools.sh.tmpl'),
                       data={'chezmoi': {'os': platform}}).stdout
        for installer in ('https://roborev.io/install.sh', 'https://katatracker.com/install.sh',
                          'https://agentsview.io/install.sh'):
            assert (installer in userland) == (platform == 'linux')
    for profile, enabled in (('personal', True), ('work', False)):
        selection = {'profile': profile, 'chezmoi': {'os': 'linux'}}
        managed = set(run('managed', data=selection).stdout.splitlines())
        assert ('.config/systemd/user/agentsview.service' in managed) == enabled
        assert 'Library/LaunchAgents/io.kenn.agentsview.plist' not in managed
        selection['profiles'] = {profile: {'installAgentsView': not enabled}}
        managed = set(run('managed', data=selection).stdout.splitlines())
        assert ('.config/systemd/user/agentsview.service' in managed) != enabled
    unit = run('execute-template', '--file', str(checkout / 'dot_config/systemd/user/agentsview.service.tmpl'),
               data={'chezmoi': {'os': 'linux'}, 'kennAppPorts': {'agentsview': 4611}}).stdout
    assert 'ExecStart=/usr/bin/env agentsview serve --host 127.0.0.1 --port 4611 --no-browser --replace' in unit
    assert '.gitconfig' not in personal
    assert '40-configure-git.sh' in personal
    assert not {'.config/git/directories', '.config/git/personal'} & personal
    assert '21-install-ghcup.sh' not in personal and '20-install-hx.sh' not in personal
    eager = set(run('managed', data={'profile': 'work', 'profiles': {'work': {'bootstrapHaskell': True}}}).stdout.splitlines())
    assert {'20-install-hx.sh', '21-install-ghcup.sh'} <= eager
    blocked = {'profile': 'work', 'profiles': {'work': {'installHaskell': False, 'bootstrapHaskell': True}}}
    blocked_paths = set(run('managed', data=blocked).stdout.splitlines())
    assert not {'20-install-hx.sh', '21-install-ghcup.sh'} & blocked_paths
    blocked_policy = run('execute-template', '--file', str(checkout / 'dot_config/emacs-machine.el.tmpl'), data=blocked).stdout
    policy_path.write_text(blocked_policy)
    subprocess.run(['emacs', '-Q', '--batch', '-l', str(source / 'tests/fixtures/emacs-profile-policy.el')],
                   env=dict(os.environ, PROFILE_POLICY_FILE=str(policy_path), PROFILE_EXPECT_HASKELL='blocked'), check=True)
    policy = run('execute-template', '--file', str(checkout / 'dot_config/emacs-machine.el.tmpl')).stdout
    assert 'be/allow-tool-installation t' in policy and 'be/allow-private-config t' in policy
    for profile in ('personal', 'work'):
        for transport, url in (('ssh', 'git@github.com:pasunboneleve/emacs.d.git'),
                               ('https', 'https://github.com/pasunboneleve/emacs.d.git')):
            selection = {'profile': profile, 'installPackages': True,
                         'profiles': {profile: {'emacsGitTransport': transport}}}
            external = run('execute-template', '--file', str(checkout / '.chezmoiexternal.toml'), data=selection).stdout
            assert f'url = "{url}"' in external
            packages = run('execute-template', '--file', str(checkout / 'run_before_10-install-packages.sh.tmpl'), data=selection).stdout
            assert 'git clone' not in packages and 'emacs_args' not in packages
    assert run('managed', data={'profiles': {'personal': {'emacsGitTransport': 'ftp'}}}, check=False).returncode != 0
    assert not any(path.startswith(('tmp/', '.agents/', '.codex/', '.aws/')) for path in personal)
    legacy = run('execute-template', '--file', str(checkout / 'run_after_24-bootstrap-emacs.sh.tmpl'),
                 data={'installPackages': True, 'skipEmacsConfig': True}).stdout
    assert 'exit 0' in legacy and 'emacs_args' not in legacy
    disabled = run('execute-template', '--file', str(checkout / 'run_after_24-bootstrap-emacs.sh.tmpl'),
                   data={'installPackages': True, 'profiles': {'personal': {'emacsConfig': False}}}).stdout
    assert 'exit 0' in disabled and 'emacs_args' not in disabled
    for selection in ({'installPackages': False},
                      {'profiles': {'personal': {'installPackages': False}}}):
        disabled = run('execute-template', '--file', str(checkout / 'run_after_24-bootstrap-emacs.sh.tmpl'),
                       data=selection).stdout
        assert 'exit 0' in disabled and 'emacs_args' not in disabled
    for data in ({'profile': 'wrok'}, {'profile': ''}, {'profile': False},
                 {'profile': 'work', 'profiles': {'work': {'restricted': 'false'}}},
                 {'installPackages': 'false'},
                 {'profiles': {'personal': {'installStats': 'false'}}}):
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
        install_source = run('execute-template', '--file', str(checkout / 'run_before_18-install-emacs.sh.tmpl'),
                             data={'chezmoi': {'os': 'darwin' if manager == 'brew' else 'linux'}}).stdout
        install_source = install_source.replace('for app in /Applications/Emacs.app ', 'for app in /nonexistent/Emacs.app ')
        rendered.write_text(install_source)
        for entry in binary_dir.iterdir():
            entry.unlink()
        for name in (manager, 'sudo'):
            (binary_dir / name).symlink_to(fixture)
        (binary_dir / 'bash').symlink_to(bash)
        log = work / 'commands.log'
        log.write_text('')
        env = dict(os.environ, HOME=str(home), PATH=str(binary_dir), PROFILE_TEST_LOG=str(log))
        subprocess.run([bash, str(rendered)], env=env, check=True, capture_output=True, text=True)
        calls = [line for line in log.read_text().splitlines() if not line.startswith('brew --repository ')]
        assert '\n'.join(calls).strip() == expected, calls
    (binary_dir / 'emacs').unlink()
    result = subprocess.run([bash, str(rendered)], env=env, capture_output=True, text=True)
    assert result.returncode != 0 and 'approved package manager' in result.stderr

    # A first apply must deploy the new policy before editor initialization,
    # whether no previous policy exists or the previous profile disabled tools.
    mini = work / 'bootstrap-source'
    (mini / '.chezmoitemplates').mkdir(parents=True)
    (mini / 'dot_config/emacs').mkdir(parents=True)
    for path in ('.chezmoidata.toml', '.chezmoitemplates/installation-profile',
                 'dot_config/emacs-machine.el.tmpl', 'run_after_24-bootstrap-emacs.sh.tmpl'):
        shutil.copy2(source / path, mini / path)
    shutil.copy2(source / 'tests/fixtures/emacs-bootstrap-init.el', mini / 'dot_config/emacs/init.el')
    for previous_policy in (False, True):
        target = work / f'bootstrap-home-{previous_policy}'
        target.mkdir()
        policy_path = target / '.config/emacs-machine.el'
        if previous_policy:
            policy_path.parent.mkdir()
            policy_path.write_text('(setq be/allow-tool-installation nil)\n')
        result = subprocess.run([
            'chezmoi', '--config', str(config), '--source', str(mini), '--destination', str(target),
            '--cache', str(work / 'bootstrap-cache'), '--persistent-state', str(work / f'bootstrap-state-{previous_policy}'),
            '--override-data', '{"profile":"work","installPackages":true,"chezmoi":{"os":"linux"},"profiles":{"work":{"installHaskell":false}}}', '--no-tty', 'apply'],
            env=dict(os.environ, HOME=str(target), PROFILE_POLICY_FILE=str(policy_path),
                     PROFILE_EXPECT_HASKELL='blocked',
                     PROFILE_POLICY_PROBE=str(source / 'tests/fixtures/emacs-profile-policy.el')),
            text=True, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert 'Generated policy preserves ordinary tools' in result.stdout
print('Installation profiles: dotfiles preserved, targeted exclusions, overrides and editor install passed')
