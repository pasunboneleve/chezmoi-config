#!/usr/bin/env python3
"""Exercise the rendered macOS installer with Homebrew failures, without installs."""
import json
import os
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
                                      'installPackages': True, 'skipEmacsConfig': False,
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
    brew.write_text('''#!/usr/bin/env bash
set -euo pipefail
printf '%s\\n' "$*" >> "$BREW_LOG"
case "$*" in
  tap) printf '%s\\n' zegervdv/zathura homebrew-zathura/zathura ;;
  '--repository d12frosted/emacs-plus') printf '%s\\n' "$HOME" ;;
  'untap zegervdv/zathura'|'tap homebrew-zathura/zathura'|'install --formula awscli'|'install --cask codex')
    if [ "$FAIL_BREW" = 1 ]; then exit 42; fi ;;
esac
''')
    brew.chmod(0o755)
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
        assert 'Skipping Emacs config setup' in result.stdout
        if failing == '1':
            assert 'exit 42' in result.stderr
            assert 'Homebrew setup is incomplete' in result.stderr
            for request in ('untap zegervdv/zathura', 'tap homebrew-zathura/zathura',
                            'install --formula awscli', 'install --cask codex'):
                assert f'  brew {request}\n' in result.stderr
        else:
            assert 'WARNING:' not in result.stderr
print('macOS package installer: syntax, success, migration, and failure continuation passed')
