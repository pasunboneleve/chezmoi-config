#!/usr/bin/env python3
"""Prove the Bun trust policy rejects unknown issuers and honors approved roots."""
import io
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tarfile
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

source = Path(__file__).resolve().parents[1]
bun = shutil.which('bun')
if bun is None:
    raise RuntimeError('Install Bun before running its TLS integration test')
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    (work / 'ca.cnf').write_text('''[req]
distinguished_name=dn
x509_extensions=ca
prompt=no
[dn]
CN=Fixture Root CA
[ca]
basicConstraints=critical,CA:TRUE
keyUsage=critical,keyCertSign,cRLSign
''')
    (work / 'server.cnf').write_text('''basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
''')
    commands = [
        ['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-sha256', '-days', '1',
         '-keyout', 'ca.key', '-out', 'ca.pem', '-config', 'ca.cnf'],
        ['openssl', 'req', '-new', '-newkey', 'rsa:2048', '-nodes', '-sha256',
         '-keyout', 'server.key', '-out', 'server.csr', '-subj', '/CN=localhost'],
        ['openssl', 'x509', '-req', '-in', 'server.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key',
         '-CAcreateserial', '-out', 'server.pem', '-days', '1', '-sha256', '-extfile', 'server.cnf'],
    ]
    for command in commands:
        subprocess.run(command, cwd=work, check=True, capture_output=True)
    package = {'name': 'fixture-ca-tool', 'version': '1.0.0'}
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode='w:gz') as tar:
        content = json.dumps(package).encode()
        entry = tarfile.TarInfo('package/package.json')
        entry.size = len(content)
        tar.addfile(entry, io.BytesIO(content))

    class Registry(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith('.tgz'):
                content = archive.getvalue()
            else:
                version = dict(package, dist={'tarball': f'https://127.0.0.1:{self.server.server_port}/fixture.tgz'})
                content = json.dumps({'name': 'fixture-ca-tool', 'dist-tags': {'latest': '1.0.0'},
                                      'versions': {'1.0.0': version}}).encode()
            self.send_response(200)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *arguments):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Registry)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(work / 'server.pem', work / 'server.key')
    server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = work / 'chezmoi.toml'
        config.touch()
        policy = work / 'trust.sh'
        policy.write_text(subprocess.check_output([
            'chezmoi', '--config', str(config), '--source', str(source), '--override-data', '{"profile":"work"}',
            'execute-template', '{{ $p := includeTemplate "installation-profile" . | fromJson }}{{ includeTemplate "node-trust-env.sh" $p }}'], text=True))
        for trusted in (False, True):
            home = work / f'home-{trusted}'
            home.mkdir()
            env = dict(os.environ, HOME=str(home), BUN_INSTALL=str(home / '.bun'),
                       BUN_TEST_BINARY=bun, BUN_TEST_ENV_FILE=str(policy), BUN_TEST_CACHE=str(home / 'cache'),
                       BUN_TEST_REGISTRY=f'https://127.0.0.1:{server.server_port}')
            for key in list(env):
                if key.upper().endswith('_PROXY') or key in (
                    'NODE_TLS_REJECT_UNAUTHORIZED', 'NODE_EXTRA_CA_CERTS', 'NODE_USE_SYSTEM_CA',
                    'SSL_CERT_FILE', 'SSL_CERT_DIR', 'BUN_OPTIONS', 'NODE_OPTIONS'):
                    env.pop(key)
            if trusted:
                env['NODE_EXTRA_CA_CERTS'] = str(work / 'ca.pem')
            result = subprocess.run([shutil.which('bash'), str(source / 'tests/fixtures/bun-ca-install')],
                                    cwd=home, env=env, capture_output=True, text=True, timeout=30)
            if trusted:
                assert result.returncode == 0, (result.stdout, result.stderr)
            else:
                assert result.returncode != 0, 'Bun unexpectedly trusted an unknown issuer'
                assert any(word in result.stderr.lower() for word in
                           ('certificate', 'issuer', 'cert_', 'unable_to_verify_leaf_signature')), result.stderr
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
print('Bun TLS: untrusted local registry rejected; trusted CA succeeds; no verification bypass')
