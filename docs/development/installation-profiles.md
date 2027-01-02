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

The selection persists for future applies and updates. Both profiles default to
`installPackages = true`: ordinary system packages are installed during a normal
apply, with the selected profile's exclusions. Userland tool installers also run.
The work profile installs Emacs if it is missing, using an existing package manager.

The personal profile enables all optional package categories. The work profile
retains its named exclusions and enables Rectangle, Karabiner and Stats.
Both profiles keep account identity values in local files.

To disable the system package bundle on this machine, run `chezmoi edit-config`
and set `installPackages = false` under `[data]`. To change the bundle or Stats
for a single profile, use local profile overrides:

```toml
[data]
profile = "work"

[data.profiles.work]
installPackages = false
installStats = false
```

Use `[data.profiles.personal]` for personal overrides. The existing top-level
`[data] installPackages` setting takes precedence over the profile value, including
an explicit `false`. Remove it to follow profile defaults. Turning off the bundle
also skips Emacs batch package setup; separate userland installers and the work
profile's missing-Emacs installer remain controlled by their existing switches.

## Customize locally

Defaults live in [.chezmoidata.toml](../../.chezmoidata.toml). Each switch below
defaults to `true` in `personal` and `false` in `work`:

| Switch | Controls |
| --- | --- |
| `installBitwarden` | Password-manager CLI and desktop installation |
| `installCloudflared` | Tunnel package and repository setup |
| `installTailscale` | Network package, repository setup and service activation |
| `installRemoteDesktop` | Remote desktop clients |
| `installKata` | CLI, service definitions and service activation |
| `installRoborev` | CLI, configuration, service definitions and activation |
| `installBeads` | Agent task-tracking CLI |

AI tools have individual switches. Previously configured tools keep their
profile defaults. Claude Desktop and the two GitHub Copilot installs are opt-in
in both profiles.

| Switch | Controls |
| --- | --- |
| `installAgentsView` | AgentsView CLI on Linux, cask on macOS, and persistent local web service on both |
| `installChatGPT` | ChatGPT desktop cask on macOS |
| `installCodex` | Codex installation and local Codex configuration |
| `installCodexAcp` | Codex ACP adapter |
| `installClaude` | Claude Desktop cask on macOS |
| `installClaudeCli` | Claude Code CLI, using its cask on macOS |
| `installClaudeAcp` | Claude ACP adapter |
| `installCopilot` | GitHub Copilot CLI, using its cask on macOS |
| `installCopilotApp` | GitHub Copilot desktop cask on macOS |
| `installOpenCode` | OpenCode CLI and configuration |
| `installAntigravity` | Antigravity CLI |
| `installSkilpel` | Skilpel |
| `enableGrokShell` | Grok path and Zsh completions |
| `enableLmStudioShell` | LM Studio CLI path |
| `manageGeminiConfig` | Gemini configuration files |

The macOS casks also require `installPackages = true`, the default.
Replace any old local `installAiTools` entry with the individual switches you
want. During migration, an old value supplies defaults for the previously
configured tools only. Individual settings take precedence.

Override individual settings without editing the repository:

```toml
[data.profiles.work]
installEmacs = false # Keep an employer-provided editor installation.
installRemoteDesktop = true # Enable only if approved for this machine.
emacsGitTransport = "https"
installAgentsView = true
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

## macOS desktop apps and terminal

Rectangle, Karabiner and Stats default to enabled in both profiles. Set
`installRectangle = false`, `installKarabiner = false` or `installStats = false`
under the selected profile to exclude an app independently. Installation requires
`installPackages = true`, which is now the default. For just the two window and
keyboard apps, use configured Homebrew:

```sh
HOMEBREW_NO_ASK=1 brew install --cask rectangle karabiner-elements
```

Karabiner configuration is managed at `~/.config/karabiner/karabiner.json`.
Remove any temporary Karabiner ignore rule you previously added locally.
Complete the app's macOS permission prompts after installation.

Rectangle setup stops a running instance, writes typed shortcut dictionaries,
and relaunches it. Command + Left/Right tiles, Command + Up/Down maximizes or
restores, and Command + Shift + Left/Right moves the window to the previous or
next display. Karabiner also maps the display shortcuts to Rectangle actions.
Rectangle must have macOS Accessibility permission to move windows.
To rerun only its setup from the checkout:

```sh
chezmoi --source . apply --source-path run_after_49-configure-rectangle.sh.tmpl
```

Ghostty is the terminal in the macOS cask list, and its configuration is managed
at `~/.config/ghostty/config`. iTerm is not installed by this repository.
To install only the terminal with the machine's configured Homebrew:

```sh
brew install --cask ghostty
```

The Emacs Client app prefers `emacsclient` bundled with the linked GUI Emacs app,
then falls back to command-line locations. It requests a native Cocoa frame
explicitly, including when launched without a terminal or with an X display set.
The LaunchAgent starts Emacs with `--init-directory ~/.config/emacs`.
A terminal client can connect to a server that was started separately; inspect
that server before restarting anything:

```sh
emacsclient --eval '(list user-emacs-directory user-init-file
                         init-file-had-error (daemonp) (featurep (quote ns)))'
launchctl print "gui/$(id -u)/gnu.emacs.daemon"
tail -60 /tmp/emacs-daemon.log
```

If the server reports another config directory, save your Emacs buffers and exit
that server with `M-x save-buffers-kill-emacs`. Then start the managed daemon:

```sh
launchctl kickstart "gui/$(id -u)/gnu.emacs.daemon"
```

## Directory-scoped Git identities

Both installation profiles enable `gitDirectoryIdentities` by default. To skip
creating the Git identity files, use `chezmoi edit-config` and set
`gitDirectoryIdentities = false` under the selected profile.

Setup creates missing files for repositories under `~/src/personal/` and
`~/src/work/`. It preserves existing global Git, directory, identity and SSH
config files. If the global config already exists, setup prints the include to
add at the end of that file. A new global config gets the include automatically.
The hook respects `GIT_CONFIG_GLOBAL` and an existing XDG global config.
With `gitConfig = true`, a newly created global config also gets shared Git
preferences. Both profiles default to `gitConfig = false`.

Fill in the blank values in `~/.config/git/personal.local` and
`~/.config/git/work.local` for profiles seeded by setup:

```gitconfig
[user]
    name = Your Name
    email = your-email
    signingKey = YOUR-GPG-FINGERPRINT
[credential "https://github.com"]
    username = your-github-login
```

Leave the signing key and HTTPS username blank if unused. Supply the name and
email before making commits in a newly seeded scope. Set
`commit.gpgSign = true` in the relevant file to enable automatic signing.
Setup leaves existing GPG and SSH keys in place and creates no keys.

For a new profile, setup uses an existing `personal.ssh`, `personal.ssh.local`,
`work.ssh` or `work.ssh.local` in `~/.config/git/` for the matching scope.
Otherwise, it checks `~/.ssh/` for keys named `id_ed25519_personal`,
`id_ecdsa_personal` or `id_rsa_personal`, and the equivalent `_work` names.
It uses the first readable private key in that order to seed a scoped SSH
config. If no scoped config or key exists, Git uses the normal SSH config.
Existing profiles keep their SSH commands, which you can edit locally.

Scopes select author and authentication settings; they do not rewrite remote
repository URLs or log you into GitHub. SSH remotes use the selected key; HTTPS
remotes use the credential helper and scoped username. Authenticate each HTTPS
account separately when prompted. A repository's own configuration or environment
overrides can take precedence. Git matches the Git directory, so linked worktrees
follow their owning repository's scope.

Check the effective settings inside a repository:

```sh
git config --show-origin --get user.email
git config --show-origin --get user.signingKey
git config --show-origin --get core.sshCommand
git config --get-urlmatch credential https://github.com
```

## Git transport

SSH is the default. Remove the HTTPS override to return to SSH for new
checkouts. Check an existing checkout with
`git -C ~/.config/emacs remote -v` and update the remote if it still uses HTTPS:

```sh
git -C ~/.config/emacs remote set-url origin git@github.com:pasunboneleve/emacs.d.git
```

Set `emacsGitTransport = "https"` in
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

## Codex daemon sockets on macOS

When Codex, Kata and Roborev are enabled, chezmoi queries both local daemons
after LaunchAgent setup. Python 3.11 or later reads the TOML. The hook migrates
a workspace-write configuration with network access already enabled to the
development profile. It preserves that domain access and grants Unix socket
access only to the two discovered paths. Existing approval choices take
precedence over the defaults.

A fresh configuration without an explicit network policy keeps its defaults.
The hook reports a skipped update if the policy is incompatible or either
endpoint is unavailable or unsafe. Check `kata daemon locate --json` and
`roborev daemon status --json` and reapply after both services are ready.
Reapply if the database or runtime directory moves. Ordinary launches need
no extra command. Open a new desktop session to pick up changes and check
both daemon status commands there. A CLI test alone cannot verify desktop
profile selection.

## Validation

```sh
python3 tests/installation-profiles.py
python3 tests/profile-services.py
python3 tests/agent-sockets.py
python3 tests/git-identities.py
python3 tests/rectangle-config.py
python3 tests/macos-emacs-client.py
python3 tests/macos-packages.py
python3 tests/js-tools.py
python3 tests/bun-trust.py
bash tests/shell-smoke.sh
```
