#!/usr/bin/env python3
"""Exercise rendered chezmoi hooks without starting daemons or using live settings."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import tomllib

source = Path(__file__).resolve().parents[1]
hook = 'run_after_53-codex-sockets.sh.tmpl'
legacy = '''sandbox_mode = "workspace-write"
approval_policy = "untrusted"
approvals_reviewer = "user"
[features]
other = true
[sandbox_workspace_write]
network_access = true
[permissions.other]
extends = ":read-only"
'''


def render(template, platform='darwin', profile='personal'):
    data = json.dumps({'chezmoi': {'os': platform}, 'profile': profile})
    return subprocess.check_output(
        ['chezmoi', '--config', str(home / 'chezmoi.toml'), '--source', str(source),
         '--override-data', data, 'execute-template', '--file', str(source / template)],
        text=True)


with tempfile.TemporaryDirectory(dir='/tmp') as directory, ExitStack() as stack:
    home = Path(directory)
    (home / 'chezmoi.toml').touch()
    env = dict(os.environ, HOME=directory, PATH=directory + ':' + os.environ['PATH'])
    config = home / '.codex/config.toml'
    config.parent.mkdir()
    config.write_text(legacy)
    assert 'python3' not in render(hook, 'linux')
    assert 'python3' not in render(hook, profile='work')
    script = render(hook)
    enforce = render('dot_local/bin/executable_enforce-agent-configs.tmpl')

    def run(body=script):
        return subprocess.run(['bash'], input=body, env=env, check=True,
                              capture_output=True, text=True).stderr

    listeners = {}

    def endpoint(name, generation):
        folder = home / generation / f'{name}-{os.getuid()}'
        if name == 'kata':
            folder /= 'storage'
        folder.mkdir(parents=True)
        folder.chmod(0o700)
        if name == "kata":
            folder.parent.chmod(0o700)
        path = str(folder / 'daemon.sock')
        sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        sock.bind(path)
        sock.listen(20)
        listeners[name] = sock
        os.chmod(path, 0o600)
        info = ({'source': 'local_default', 'network': 'unix', 'address': 'unix://' + path}
                if name == 'kata' else
                {'running': True, 'daemon': {'network': 'unix', 'address': path}})
        tool = home / name
        tool.write_text("#!/bin/sh\nset -eu\necho '" + json.dumps(info) + "'\n")
        tool.chmod(0o700)
        return path

    quoted = legacy.replace('approval_policy', '"approval_policy"').replace(
        'approvals_reviewer', "'approvals_reviewer'")
    config.write_text(quoted)
    run(enforce)
    choices = tomllib.loads(config.read_text())
    assert choices['approval_policy'] == 'untrusted' and choices['approvals_reviewer'] == 'user'
    config.write_text(legacy)
    run(enforce)
    initial = config.read_text()
    for generation in ('one', 'two'):
        paths = [endpoint(name, generation) for name in ('roborev', 'kata')]
        assert not run()
        result = config.read_text()
        settings = tomllib.loads(result)
        assert settings['approval_policy'] == 'untrusted'
        assert settings['approvals_reviewer'] == 'user'
        assert settings['features'] == {'other': True, 'network_proxy': True}
        assert settings['permissions']['other'] == {'extends': ':read-only'}
        assert settings['default_permissions'] == 'development'
        profile = settings['permissions']['development']
        assert profile['extends'] == ':workspace'
        assert profile['network']['unix_sockets'] == dict.fromkeys(paths, 'allow')
        assert config.stat().st_mode & 0o777 == 0o600
        assert not run() and config.read_text() == result

    config.write_text(legacy.split('[features]')[0] + '[sandbox_workspace_write]\nnetwork_access = true\n')
    assert not run()
    assert tomllib.loads(config.read_text())['features']['network_proxy'] is True
    links = result.replace('# Managed by chezmoi for Kata and Roborev\n', '')
    for name, path in zip(('roborev', 'kata'), paths):
        links = links.replace(path, str(config.parent / 'daemon-links' / (name + '.sock')))
    config.write_text(links)
    assert not run() and config.read_text() == result
    for custom in (initial.replace('true', 'false'), initial.replace('workspace-write', 'read-only'),
                   result.replace('"allow"', '"deny"'), 'model = "custom"\n',
                   'features = false', 'permissions = []',
                   'default_permissions = "development"\npermissions.development = 1',
                   'default_permissions = "development"\npermissions.development.network = []'):
        config.write_text(custom)
        assert 'Skipping' in run() and config.read_text() == custom
    config.write_text(initial)
    target = home / 'real-config'
    config.rename(target)
    config.symlink_to(target)
    assert 'symlinked' in run(enforce)
    assert 'Skipping' in run()
    assert config.is_symlink() and target.read_text() == initial
    config.unlink()
    target.rename(config)
    listeners['kata'].close()
    assert 'Skipping' in run() and config.read_text() == initial
    os.chmod(paths[0], 0o666)
    assert 'unsafe' in run() and config.read_text() == initial
    Path(paths[0]).unlink()
    Path(paths[0]).touch()
    assert 'not a socket' in run() and config.read_text() == initial
    (home / 'kata').write_text('#!/bin/sh\nset -eu\necho "{}"\n')
    assert 'Skipping' in run() and config.read_text() == initial
print('Codex socket checks passed')
