# Installation profiles

The default `personal` profile retains the full existing setup. The `work`
profile permits only the editor installer, the options helper, the Emacs
configuration checkout, its machine policy, and platform-appropriate client launchers.
Everything else is excluded, including newly added files and installers.

## Select a profile

From the repository, preview and apply the work profile:

```sh
chezmoi --source . --override-data '{"profile":"work"}' apply --dry-run --verbose
chezmoi --source . --override-data '{"profile":"work"}' apply
```

To persist the selection, run `chezmoi edit-config` and merge this into the
existing configuration; do not create a second `[data]` table:

```toml
[data]
profile = "work"
```

Subsequent applies and updates use that profile. Without `--source .`, commands
use the source directory configured for that machine. An unknown profile fails
instead of falling back to the personal setup.

## Customize locally

Repository defaults live in [.chezmoidata.toml](../../.chezmoidata.toml).
Override individual settings in the machine's config, for example:

```toml
[data.profiles.work]
installEmacs = false # Keep an employer-provided editor installation.
emacsConfig = false # Keep an independently managed editor configuration.
emacsToolInstallation = false # Prevent editor-driven executable installs.
emacsPrivateConfig = false # Skip encrypted personal init files and GPG key setup.
```

`paths`, `linuxPaths`, and `darwinPaths` are allowlists of destination paths,
without chezmoi source attributes such as `dot_`, `executable_`, or `run_before_`.
Parent directories are included automatically. Overriding a list replaces it;
copy the existing entries before adding approved files. For example:

```toml
[data.profiles.work]
paths = [
  "18-install-emacs.sh",
  ".local/bin/chezmoi-options",
  ".config/emacs",
  ".config/emacs-machine.el",
  ".config/flake8",
]
```

Audit a script before allowing its target: allowing the bulk package or
userland installer enables all tools installed by that script. Keep
`restricted = true` for an allowlist. Custom profiles may be defined under
`[data.profiles.NAME]` with the same fields, then selected with `profile`.

## Work profile boundaries

### Git transport

SSH remains the default. If the laptop cannot use SSH, select HTTPS locally:

```toml
[data.profiles.work]
emacsGitTransport = "https"
```

This selects the Emacs repository URL for the external checkout and the package
bootstrap clone. HTTPS access to the private repository still requires working
Git credentials. No credentials are stored in the profile. To change the
transport of an existing checkout, update its remote as well:

```sh
git -C ~/.config/emacs remote set-url origin \
  https://github.com/pasunboneleve/emacs.d.git
```

Use the checkout's actual remote name if it differs from `origin`. This option
does not change the remote of the chezmoi source repository or other Git clones.

### Deployment

- No Bitwarden, Haskell, network tunnels, remote desktop, task trackers,
  review agents, AI applications, skill repositories, or agent configuration.
- No shared shell configuration, personal Git/GPG settings, desktop remapping,
  system services, or login agents. Existing shells and settings are preserved.
- `installPackages = true` does not bypass the allowlist. The bulk installer
  remains excluded. The standalone editor installer installs only the `emacs`
  package on Linux or the GUI-capable `emacs-app` cask on macOS, using an existing
  package manager. It does not install a package manager or login services.
- The Emacs configuration remains a Git checkout. Use this profile only after
  the companion Emacs change removing AI integrations and encrypted communication
  and music playback has merged into that repository's default branch.
  The machine policy disables editor-driven executable installation (including
  Haskell tools) and encrypted personal init files. Configured editor packages
  are still installed. Policy is always read from `~/.config/emacs-machine.el`,
  matching this repository's deployment, even if `XDG_CONFIG_HOME` is set.
- `skipEmacsConfig = true` also suppresses the external checkout. Profile
  `emacsConfig = false` suppresses it regardless of that legacy option.

Selecting a profile does not uninstall existing tools, stop existing services,
or delete old files. Review an already provisioned laptop separately. The
allowlist controls this repository's deployment, not the employer's authorization
of every transitive dependency in the editor configuration.

Applying `personal` writes an enabling machine policy again. The editor reads
policy in a fresh session. Other ignored files and services are not cleaned up
when switching profiles.

## Validation

```sh
python3 tests/installation-profiles.py
python3 tests/macos-packages.py
bash tests/shell-smoke.sh
```
