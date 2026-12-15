# Installation profiles

Both profiles manage your dotfiles, shell setup, prompt, desktop settings,
ordinary developer tools, and Emacs daemon/client setup. `personal` is the
default. `work` excludes the named personal, AI, agent and remote-access tools.
It keeps Starship, Atuin, Carapace, zoxide, editors, runtimes, formatters and
language servers.

## Select a profile

Run `chezmoi edit-config` and merge this into the existing configuration:

```toml
[data]
profile = "work"
```

From a repository checkout, preview and apply:

```sh
chezmoi --source . apply --dry-run --verbose
chezmoi --source . apply
```

The selection persists for future applies and updates. `installPackages = true`
still opts into bulk system packages; the work exclusions filter that installer
too. Userland tool installers run normally. The work profile also installs
Emacs if it is missing, using an existing package manager.

## Customize locally

Defaults live in [.chezmoidata.toml](../../.chezmoidata.toml). Each switch below
defaults to `true` in `personal` and `false` in `work`:

| Switch | Controls |
| --- | --- |
| `installAiTools` | AI CLIs, desktop apps, adapters, skill evaluation and agent configuration |
| `installBitwarden` | Password-manager CLI and desktop installation |
| `installCloudflared` | Tunnel package and repository setup |
| `installTailscale` | Network package, repository setup and service activation |
| `installRemoteDesktop` | Remote desktop clients |
| `installKata` | CLI, service definitions and service activation |
| `installRoborev` | CLI, configuration, service definitions and activation |
| `installBeads` | Agent task-tracking CLI |

Override individual settings without editing the repository:

```toml
[data.profiles.work]
installEmacs = false # Keep an employer-provided editor installation.
installRemoteDesktop = true # Enable only if approved for this machine.
emacsGitTransport = "https"
```

The private Emacs checkout, ordinary executable provisioning, and personal
encrypted editor settings remain enabled. Its AI, communication and music
modules are removed in the editor repository. The generated machine policy
allows first-use language tooling, including Haskell and Scala.
It is read from `~/.config/emacs-machine.el`; restart Emacs after changing it.

### Haskell on first use

`installHaskell = true` is the default in both profiles. Emacs can provision
Haskell tools when a Haskell file or command needs them, like Scala support.
This requires `emacsToolInstallation = true`, which is also the default.
Normal applies omit the eager hx and GHCup installers because
`bootstrapHaskell = false` in both profiles. Set it to `true` only for eager
installation. Setting `installHaskell = false` still blocks both eager and
editor-driven provisioning. Remove an older local `installHaskell = false`
override if you now want first-use behavior.

### Machine-provided JavaScript tools and certificate trust

Work defaults to `preferBrew = true`. JavaScript tool installation uses the
machine's configured Homebrew for Node, TypeScript and its language server when
available. It does not add a tap or override Homebrew's configured repositories.
Existing executables are reused. A Homebrew failure is reported rather than
silently switching package sources. Bun is installed lazily only if needed for
a package without a Homebrew route, using configured Homebrew when available.

Work also defaults to `useSystemCa = true`, exporting `NODE_USE_SYSTEM_CA=1` in
the shared shell environment and installer. Bun and supported Node versions
then use certificates already trusted by the OS. Certificate verification
remains enabled. No certificate is imported or manually managed by chezmoi.
If the required issuer is absent from the OS trust store, use the employer's
configured package source or ask IT to correct the machine's trusted store.

Personal keeps its existing nvm/Bun preference and trust defaults. Override
`preferBrew` or `useSystemCa` under `[data.profiles.work]` or the personal profile
to match a machine. Existing Bun registry settings and trusted CA environment
variables are preserved; no public registry is forced.

`emacsConfig = false` or legacy `skipEmacsConfig = true` skips the private editor
checkout and batch setup. `emacsToolInstallation = false` disables all
editor-driven executable provisioning if deliberately chosen;
`emacsPrivateConfig = false` skips personal encrypted startup files and key setup.

If you copied the old Emacs-only profile settings into your local configuration,
remove `restricted = true` and any blanket disabling overrides to use the current
work defaults. Optional custom allowlists remain available through
`restricted = true` and the `paths`, `linuxPaths`, and `darwinPaths` lists;
neither standard profile uses one. Lists contain destination paths, without
source attributes such as `dot_` or `run_before_`, and replace inherited lists.

## Git transport

SSH remains the default. Set `emacsGitTransport = "https"` in
`[data.profiles.work]` when SSH is unavailable. This selects the Emacs repository
URL for the external checkout. Private HTTPS access still
requires Git credentials. For an existing checkout, update its remote as well:

```sh
git -C ~/.config/emacs remote set-url origin \
  https://github.com/pasunboneleve/emacs.d.git
```

Use the actual remote name if it differs from `origin`. This does not alter
the chezmoi source repository's remote or other Git clones.

Editor package initialization runs after dotfile deployment, so even a first
apply or profile switch uses the newly written machine policy. The external
checkout owns repository synchronization; the system installer does not clone
or initialize it separately.

## Existing installations

Exclusions prevent installation and activation. They do not uninstall existing
tools, stop already running services or delete old files. Dotfiles for excluded
agents are not deployed. Shared shell files omit AI/Haskell-specific paths and
completions when their switches are off.

Emacs service activation remains enabled in both profiles. On macOS its app
can come from Emacs Plus or the standalone cask; the client and Dock setup remain
managed. Other approved desktop and shell settings are preserved too.
If `~/.emacs.d` would shadow the managed checkout, macOS setup moves it into a
uniquely named `~/.emacs.d.chezmoi-backup.*/config` directory instead of
deleting it.

## Validation

```sh
python3 tests/installation-profiles.py
python3 tests/profile-services.py
python3 tests/macos-packages.py
python3 tests/js-tools.py
python3 tests/bun-trust.py
bash tests/shell-smoke.sh
```
