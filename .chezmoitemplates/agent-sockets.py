"""Update the two Codex socket grants after launchd has loaded both agents."""
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time
if sys.version_info < (3, 11):
    print('Skipping Codex socket update (requires Python 3.11 or later)', file=sys.stderr)
    sys.exit(0)

import tomllib

config = Path.home() / '.codex/config.toml'
header = '[permissions.development.network.unix_sockets]'
marker = '# Managed by chezmoi for Kata and Roborev'


def status(*args):
    return json.loads(subprocess.check_output(
        args, cwd=Path.home(), text=True, timeout=5, stderr=subprocess.PIPE))


def discover():
    kata = status('kata', 'daemon', 'locate', '--json')
    robo = status('roborev', 'daemon', 'status', '--json')
    if (kata['source'] != 'local_default' or kata['network'] != 'unix'
            or not kata['address'].startswith('unix:///')
            or not robo['running'] or robo['daemon']['network'] != 'unix'):
        raise ValueError('expected local Unix daemons')
    paths = [robo['daemon']['address'], kata['address'].removeprefix('unix://')]
    for name, address in zip(('roborev', 'kata'), paths):
        path = Path(address)
        root = path.parent if name == 'roborev' else path.parent.parent
        if (not path.is_absolute() or path.name != 'daemon.sock'
                or root.name not in (name, f'{name}-{os.getuid()}')
                or '..' in path.parts):
            raise ValueError(f'unexpected {name} socket path')
        for item in {path, path.parent, root}:
            info = item.lstat()
            if (info.st_uid != os.getuid() or info.st_mode & 0o022
                    or stat.S_ISLNK(info.st_mode)):
                raise ValueError(f'unsafe ownership or permissions on {item}')
        if not path.is_socket():
            raise ValueError(f'{path} is not a socket')
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(1)
            client.connect(address)
    return dict.fromkeys(paths, 'allow')


def socket_block(sockets, managed=True):
    comment = marker + '\n' if managed else ''
    entries = ''.join(f'{json.dumps(path)} = "allow"\n' for path in sockets)
    return header + '\n' + comment + entries


def table(parent, key):
    value = parent.setdefault(key, {})
    if not isinstance(value, dict):
        raise ValueError(f'expected a table for {key}')
    return value


def updated(text, sockets):
    # Only migrate the unrestricted workspace policy. Compare parsed TOML
    # before publishing so a textual match inside another table cannot win.
    expected = tomllib.loads(text)
    profiles = table(expected, 'permissions')
    features = table(expected, 'features')
    if features.get('network_proxy', True) is not True:
        raise ValueError('custom network proxy settings')
    if 'development' not in profiles:
        if (expected.get('sandbox_mode') != 'workspace-write'
                or table(expected, 'sandbox_workspace_write') != {'network_access': True}
                or expected['sandbox_workspace_write']['network_access'] is not True
                or 'default_permissions' in expected):
            raise ValueError('no compatible network-enabled workspace policy')
        del expected['sandbox_mode'], expected['sandbox_workspace_write']
        expected['default_permissions'] = 'development'
        text = re.sub(r'(?m)^sandbox_mode\s*=.*$', 'default_permissions = "development"', text, count=1)
        text = re.sub(r'(?m)^\[sandbox_workspace_write\]\s*network_access\s*=\s*true *$', '', text, count=1)
        profiles['development'] = {'extends': ':workspace', 'network': {
            'enabled': True, 'domains': {'*': 'allow'}}}
        text = text.rstrip() + """

[permissions.development]
extends = ":workspace"

[permissions.development.network]
enabled = true

[permissions.development.network.domains]
"*" = "allow"
"""
    else:
        if expected.get('default_permissions') != 'development':
            raise ValueError('another profile is active')
        network = table(table(profiles, 'development'), 'network')
        if (profiles['development'].get('extends') != ':workspace'
                or network.get('enabled') is not True
                or network.get('domains') != {'*': 'allow'}
                or 'sandbox_mode' in expected or 'sandbox_workspace_write' in expected):
            raise ValueError('custom development policy')
        old = network.get('unix_sockets', {})
        if not isinstance(old, dict):
            raise ValueError('invalid socket policy')
        links = {str(config.parent / 'daemon-links' / f'{name}.sock'): 'allow'
                 for name in ('kata', 'roborev')}
        if old == sockets and features.get('network_proxy') is True:
            return text
        if old:
            block = socket_block(old, managed=old != links)
            if len(old) != 2 or set(old.values()) != {'allow'} or block not in text:
                raise ValueError('custom socket policy')
            text = text.replace(block, '', 1)
    if 'network_proxy' not in features:
        features['network_proxy'] = True
        if '[features]\n' not in text:
            text += '\n[features]\n'
        text = text.replace('[features]\n', '[features]\nnetwork_proxy = true\n', 1)
    profiles['development']['network']['unix_sockets'] = sockets
    text = text.rstrip() + '\n\n' + socket_block(sockets)
    if tomllib.loads(text) != expected:
        raise ValueError('unsupported TOML layout')
    return text


def main():
    if config.is_symlink() or not config.is_file():
        raise ValueError('expected a regular Codex config file')
    original = config.read_text()
    for attempt in range(5):
        try:
            sockets = discover()
            break
        except (subprocess.CalledProcessError, FileNotFoundError, ConnectionRefusedError):
            if attempt == 4:
                raise
            time.sleep(1)
    result = updated(original, sockets)
    if result != original:
        with tempfile.TemporaryDirectory(dir=config.parent) as directory:
            pending = Path(directory) / 'config.toml'
            pending.write_text(result)
            pending.chmod(0o600)
            if config.read_text() != original:
                raise ValueError('configuration changed during discovery')
            pending.replace(config)


try:
    main()
except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
    print(f'Skipping Codex socket update ({error}). Check daemon status and configuration.', file=sys.stderr)
