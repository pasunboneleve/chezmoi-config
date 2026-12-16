#!/usr/bin/env python3
"""Exercise conditional identities with real Git and isolated global configs."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import shlex
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    home = work / 'home'
    config_dir = home / '.config/git'
    config_dir.mkdir(parents=True)
    for name in ('directories', 'personal', 'personal.ssh'):
        (config_dir / name).write_bytes((source / f'dot_config/git/{name}').read_bytes())
    local = config_dir / 'work.local'
    local.write_text('''[user]
    name = Local Work Name
    email = work@example.test
    signingKey = WORK-KEY
[core]
    sshCommand = ssh -F ~/.config/git/work.ssh.local
[credential "https://github.com"]
    username = work-account
''')
    work_ssh = config_dir / 'work.ssh.local'
    work_ssh.write_text('Host *\n    IdentityFile ~/.ssh/work_key\n    IdentitiesOnly yes\n')
    conflicts = home / '.ssh/config'
    conflicts.parent.mkdir()
    conflicts.write_text('Host *\n    IdentityFile ~/.ssh/conflicting_key\n    IdentitiesOnly yes\n')
    (config_dir / 'personal.local').write_text('[user]\n    name = Example Personal Author\n    email = personal@example.test\n    signingKey = EXAMPLE-PERSONAL-KEY\n[credential "https://github.com"]\n    username = example-personal-login\n')
    original = '''# Hand maintained; preserve credentials and settings.
[include]
    path = ~/.config/git/unrelated.local
[user]
    name = Existing Name
    email = existing@example.test
    signingKey = EXISTING-KEY
[credential]
    helper = custom-helper
[alias]
    custom = status --short
'''
    global_config = home / '.gitconfig'
    global_config.write_text(original)
    chezmoi_config = work / 'chezmoi.toml'
    chezmoi_config.touch()
    command = ['chezmoi', '--config', str(chezmoi_config), '--source', str(source),
               '--override-data', '{"profile":"work"}']
    rendered = subprocess.check_output(command + ['execute-template', '--file',
        str(source / 'run_after_40-configure-git.sh.tmpl')], text=True)
    script = work / 'configure.sh'
    script.write_text(rendered)
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
               GIT_CONFIG_GLOBAL=str(global_config), GIT_CONFIG_NOSYSTEM='1')
    # Clear inherited Git overrides so these are real global/include tests.
    for key in tuple(env):
        if key.startswith(('GIT_CONFIG_KEY_', 'GIT_CONFIG_VALUE_')) or key == 'GIT_CONFIG_COUNT':
            env.pop(key)
    subprocess.run(['bash', str(script)], env=env, check=True)
    once = global_config.read_text()
    subprocess.run(['bash', str(script)], env=env, check=True)
    assert global_config.read_text() == once
    after = global_config.read_text()
    assert after.startswith(original)
    assert after.count('path = ~/.config/git/directories') == 1
    assert local.read_text().startswith('[user]\n    name = Local Work Name')

    # A real apply must preserve the user's global and local identity files.
    mini = work / 'source'
    (mini / '.chezmoitemplates').mkdir(parents=True)
    for name in ('.chezmoidata.toml', '.chezmoiignore.tmpl', 'dot_gitconfig.tmpl',
                 'run_after_40-configure-git.sh.tmpl', '.chezmoitemplates/installation-profile'):
        shutil.copy2(source / name, mini / name)
    shutil.copytree(source / 'dot_config/git', mini / 'dot_config/git')
    local_before = local.read_bytes()
    for _ in range(2):
        subprocess.run(['chezmoi', '--config', str(chezmoi_config), '--source', str(mini),
                        '--destination', str(home), '--cache', str(work / 'cache'),
                        '--persistent-state', str(work / 'state'),
                        '--override-data', '{"profile":"work"}', '--no-tty', 'apply'],
                       env=env, check=True, capture_output=True)
    assert global_config.read_text() == after and local.read_bytes() == local_before

    def git(path, *args):
        return subprocess.check_output(['git', '-C', str(path), *args], env=env, text=True).strip()

    for category, email, key, account in (
            ('personal', 'personal@example.test', 'EXAMPLE-PERSONAL-KEY', 'example-personal-login'),
            ('work', 'work@example.test', 'WORK-KEY', 'work-account')):
        repo = home / f'src/{category}/nested/project'
        repo.mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(repo)], env=env, check=True)
        assert git(repo, 'config', 'user.email') == email
        assert git(repo, 'config', 'user.signingKey') == key
        assert git(repo, 'config', 'credential.https://github.com.username') == account
        ssh = git(repo, 'config', 'core.sshCommand')
        assert ('personal.ssh' in ssh) == (category == 'personal')
        assert git(repo, 'config', 'credential.helper') == 'custom-helper'
    # Exercise Git's chosen SSH transport without contacting GitHub.
    binary = work / 'bin'
    binary.mkdir()
    fake_ssh = binary / 'ssh'
    shutil.copy2(source / 'tests/fixtures/git-ssh-command', fake_ssh)
    fake_ssh.chmod(0o755)
    ssh_log = work / 'ssh.log'
    transport_env = dict(env, PATH=f'{binary}:{env["PATH"]}', GIT_SCOPE_SSH_LOG=str(ssh_log))
    transport_env.pop('GIT_SSH_COMMAND', None)
    transport_env.pop('GIT_SSH', None)
    for category, key in (('personal', 'personal.ssh'), ('work', 'work.ssh.local')):
        ssh_log.write_text('')
        repo = home / f'src/{category}/nested/project'
        result = subprocess.run(['git', '-C', str(repo), 'ls-remote',
                                 'git@github.com:example/repository.git'],
                                env=transport_env, capture_output=True)
        assert result.returncode != 0  # The fake transport deliberately exits.
        assert key in ssh_log.read_text()

    # OpenSSH's effective configuration must contain only the selected key,
    # even when the existing account configuration names another identity.
    real_ssh = shutil.which('ssh')
    baseline = subprocess.check_output([real_ssh, '-G', '-F', str(conflicts), 'github.com'],
                                       env=env, text=True, stderr=subprocess.DEVNULL)
    assert 'conflicting_key' in baseline
    for category, key in (('personal', 'id_ed25519_personal'), ('work', 'work_key')):
        repo = home / f'src/{category}/nested/project'
        args = shlex.split(git(repo, 'config', 'core.sshCommand'))
        args = [value.replace('~/', str(home) + '/', 1) if value.startswith('~/') else value
                for value in args]
        effective = subprocess.check_output([real_ssh, *args[1:], '-G', 'github.com'],
                                            env=env, text=True, stderr=subprocess.DEVNULL)
        identities = [line.split(' ', 1)[1] for line in effective.splitlines()
                      if line.startswith('identityfile ')]
        assert len(identities) == 1 and identities[0].endswith('/' + key), identities
        assert 'identitiesonly yes' in effective
        assert 'conflicting_key' not in effective

    # Initial cloning must also choose the target tree's SSH identity.
    for category, key in (('personal', 'personal.ssh'), ('work', 'work.ssh.local')):
        ssh_log.write_text('')
        result = subprocess.run(['git', 'clone', 'git@github.com:example/repository.git',
                                 str(home / f'src/{category}/new-clone')],
                                env=transport_env, capture_output=True)
        assert result.returncode != 0
        assert key in ssh_log.read_text(), (category, ssh_log.read_text())

    outside = home / 'src/personal-other'
    outside.mkdir()
    subprocess.run(['git', 'init', '-q', str(outside)], env=env, check=True)
    assert git(outside, 'config', 'user.email') == 'existing@example.test'
    personal = home / 'src/personal/nested/project'
    (config_dir / 'personal.local').write_text('[user]\n    signingKey = PERSONAL-OVERRIDE\n')
    assert git(personal, 'config', 'user.signingKey') == 'PERSONAL-OVERRIDE'
    # Missing local work settings fall back to the user's original config.
    local.unlink()
    assert git(home / 'src/work/nested/project', 'config', 'user.email') == 'existing@example.test'
    # Invalid input must fail visibly, without erasing the user's file.
    global_config.write_text('[invalid\n')
    bad = subprocess.run(['bash', str(script)], env=env, capture_output=True)
    assert bad.returncode != 0 and global_config.read_text() == '[invalid\n'
    # Personal profile includes are already registered by the managed template.
    personal_global = subprocess.check_output(command[:-2] + ['--override-data',
        '{"profiles":{"personal":{"gitDirectoryIdentities":true}}}', 'execute-template', '--file',
        str(source / 'dot_gitconfig.tmpl')], text=True)
    global_config.write_text(personal_global)
    subprocess.run(['bash', str(script)], env=env, check=True)
    assert global_config.read_text() == personal_global, (repr(global_config.read_text()), repr(personal_global))
    # Managed files must never carry account identity values.
    managed = source / 'dot_config/git/personal'
    for key in ('user.name', 'user.email', 'user.signingKey', 'credential.https://github.com.username'):
        value = subprocess.check_output(['git', 'config', '--file', str(managed), '--get', key], text=True)
        assert not value.strip(), key
    (config_dir / 'personal.local').unlink()
    missing_identity = subprocess.run(['git', '-C', str(personal), 'var', 'GIT_AUTHOR_IDENT'],
                                      env=env, capture_output=True)
    assert missing_identity.returncode != 0

    # A hand-maintained global config may be a symlink.
    backing = work / 'global-local-config'
    backing.write_text(original.rstrip('\n'))
    global_config.unlink()
    global_config.symlink_to(backing)
    for _ in range(2):
        subprocess.run(['bash', str(script)], env=env, check=True)
    assert global_config.is_symlink()
    assert backing.read_text().startswith(original)
    assert backing.read_text().count('path = ~/.config/git/directories') == 1
print('Git scopes: author, signing key, SSH/HTTPS account, preservation and idempotence passed')
