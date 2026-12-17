# Install Package Helpers

[`run_before_10-install-packages.sh.tmpl`](../../run_before_10-install-packages.sh.tmpl)
is a [chezmoi](https://www.chezmoi.io/) script template for system package-manager
work. All profiles default to installing system packages. To skip the bundle
on this machine, run `chezmoi edit-config` and set:

```toml
[data]
installPackages = false
```

After this configuration has been applied, run `chezmoi-options` to display
the supported bootstrap options and their commands.

On Linux, the system package branch prompts for sudo authentication before
running `dnf` and other sudo-backed setup. It skips those steps only when sudo
is unavailable or authentication fails, letting later userland hooks continue
for users who can install tools into their own home directory but cannot change
system packages.

Userland installers that do not need system package-manager privileges belong
in normal `run_after_*` hooks. In particular,
[`run_after_21-install-ghcup.sh.tmpl`](../../run_after_21-install-ghcup.sh.tmpl)
owns optional eager Haskell tools through GHCup, and
[`run_after_22-install-userland-tools.sh.tmpl`](../../run_after_22-install-userland-tools.sh.tmpl)
owns Node through the configured provider, Rust through rustup, prebuilt binaries,
Go/Cargo/Bun/uv-installed CLIs, and remote script installers such as Roborev and
Beads.

On macOS, the system package hook installs the AgentsView cask when
`installAgentsView` is enabled. It installs Kata and RoboRev through the configured Homebrew
when their switches are enabled. It prefers a cask when available and uses the
formula otherwise. Once the Homebrew executable is available, setup moves old
copies from `~/.local/bin` and `~/go/bin` into backup directories so they cannot
shadow it. A failed Homebrew install is reported with the other package
failures. On Linux, Kata and RoboRev use the upstream release installers.
The Linux Kata and Roborev user services
use an explicit PATH that prefers `~/.local/bin`, then local Bun, Cargo, and Go
directories, so the daemons use the intended release binaries and can locate
installed review agents.

On Linux, [Typst](https://typst.app/) is a system package from the
[claaj/typst COPR](https://copr.fedorainfracloud.org/coprs/claaj/typst/). The
system-package phase enables that repository, installs the `typst` RPM, then
removes the legacy `~/.local/bin/typst` archive binary so it cannot shadow
`/usr/bin/typst`. On macOS, the userland hook continues to install Typst from
the upstream release archive.

On x86_64 Linux, the system-package phase installs the proprietary
[Epson](https://download.ebz.epson.net/dsc/search/01/search/searchModule) Image
Scan! driver required by the Perfection V300 Photo (`04b8:0131`). The standard
SANE `epson2` backend does not support this scanner; it needs the `epkowa`
backend and the GT-F720 interpreter.

`install_epson_v300_driver` downloads Epson's 2.30.4 RPM bundle, verifies the
enclosing archive against a pinned SHA-256 checksum, extracts it without root
privileges, and uses `dnf` to install their Fedora runtime dependencies. The
three legacy RPMs—`iscan-data`, `iscan`, and `esci-interpreter-gt-f720`—do not
contain package digests accepted by Fedora 44. The helper therefore gives only
those checksum-covered files to `rpm --nodigest --nosignature`; dependency
checks and package scriptlets remain enabled. It does not run the bundle's
`install.sh` or weaken verification for repository packages. Subsequent applies
skip the download when all three pinned RPM versions are installed; a bundle
update upgrades or downgrades mismatched versions to the configured release.
Temporary files are removed on both success and failure. Epson does not publish
this legacy bundle for other Linux architectures, so the helper reports and
skips that unsupported case.

When updating the driver, inspect a freshly downloaded official bundle and
change the URL, checksum, expected directory, and RPM filenames together. Test
the installed SANE backend with:

```sh
scanimage -L
```

## Adding Install Steps

Place system package steps in the operating-system branch that owns the dependency. Place userland tools in a normal `run_after_*` hook. Keep each step idempotent by checking the executable or target file first.

```bash
if ! command -v example >/dev/null 2>&1; then
  install command here
fi
```

Use plain commands when the package manager already reports errors clearly. Use helper functions when they preserve a repeated pattern.

## `colorize_errors`

`colorize_errors` reads command output on standard input and highlights common warning and error lines. Errors are red; warnings are yellow. It covers package-manager output, Emacs memory failures, timeout failures, and chezmoi script errors.

Do not call it directly for ordinary install commands; call it through `run_with_colored_errors` so the original command status is preserved.

```bash
some_command 2>&1 | colorize_errors
```

Use direct calls only when the command status is handled somewhere else.

## `run_with_colored_errors`

Use `run_with_colored_errors` for commands whose output benefits from error highlighting but whose exit status must still fail the script. Pass the command and its arguments directly.

```bash
run_with_colored_errors sudo dnf install -y \
  package-one \
  package-two
```

Do not wrap the command in a quoted string. The helper executes the arguments as a command, pipes combined output through `colorize_errors`, and returns the original command status.

## Userland Remote Installers

Use `install_from_script` only in userland hooks and only for tools that are
intentionally distributed as remote shell scripts. Pass a display name and the
installer URL.

```bash
if ! command -v tool >/dev/null 2>&1; then
  install_from_script tool https://example.com/install.sh
fi
```

Prefer prebuilt release binaries when a project publishes them. Otherwise use
`go install`, `cargo install`, `bun add -g`, or `uv tool install` when the
project provides one. Remote installer scripts are harder to audit, so keep each
call behind an executable check.

## `ensure_gh_extension`

Use `ensure_gh_extension` for GitHub CLI extensions from userland hooks. Pass
the extension command name without the `gh` prefix, then the repository URL to
install.

```bash
ensure_gh_extension example ssh://git@github.com/owner/gh-example.git
```

Use SSH URLs for GitHub-hosted extensions, matching
[`AGENTS.md`](../../AGENTS.md). The helper checks `gh extension list` first and
installs only when the extension command is missing. If `gh` is not installed,
the userland hook should skip the extension with a visible message.

## `ensure_rust_toolchain`

Use `ensure_rust_toolchain` in userland hooks before any `cargo install` calls.
It updates Rust when `rustup` is available and installs Rust with rustup when it
is missing.

```bash
ensure_rust_toolchain

if ! command -v tool >/dev/null 2>&1; then
  cargo install tool
fi
```

The userland hook adds `~/.cargo/bin` to `PATH` before this helper runs, so
tools installed by rustup are available later in the same bootstrap run.

## Emacs installation and initialization

The system package hook installs Emacs with the selected native manager.
The work profile can also install the editor through
[`run_before_18-install-emacs.sh.tmpl`](../../run_before_18-install-emacs.sh.tmpl)
when bulk package installation is disabled. Repository synchronization belongs
to [.chezmoiexternal.toml](../../.chezmoiexternal.toml); it uses the profile's
selected SSH or HTTPS transport.

[`run_after_24-bootstrap-emacs.sh.tmpl`](../../run_after_24-bootstrap-emacs.sh.tmpl)
initializes the editor after dotfiles and the machine policy have been deployed.
It runs only when `installPackages` is enabled, `emacsConfig` is enabled, and
`skipEmacsConfig` is false. It requires the installed editor and external config,
then updates recipe menus and waits for package work. Missing prerequisites
and stalled initialization fail visibly.

The batch hook supports these resource controls:

- `CHEZMOI_ELPACA_QUEUE_LIMIT`: requested initial queue limit, default `1`;
- `CHEZMOI_EMACS_BATCH_NATIVE_DISABLED`: default `1`, setting `NATIVE_DISABLED=1`;
- `CHEZMOI_EMACS_BATCH_TIMEOUT`: default `30m`, using `timeout` or `gtimeout`.

The editor configuration can refine its own concurrency settings during init.
Set `emacsToolInstallation = false` to disable editor-driven executable installs,
or set `installHaskell = false` for a targeted Haskell exclusion. Haskell and
Scala tooling otherwise provision on first use; eager Haskell hooks are opt-in.
See [installation-profiles.md](installation-profiles.md) for machine overrides.

Set `skipEmacsConfig` to skip both checkout and batch initialization:

```sh
chezmoi --source . \
  --override-data '{"skipEmacsConfig":true}' apply
```

## `configure_xremap_permissions`

Use `configure_xremap_permissions` only in the Linux branch before or after installing `xremap-gnome`. It owns the local system setup needed for user-level xremap services:

- creates the `input` group when missing;
- adds the current user to `input`;
- loads `uinput`;
- writes the udev rule for `/dev/uinput`.

Do not call it on macOS. If xremap setup changes, keep the permission logic inside this helper so the Linux package branch stays readable.

## `ensure_google_cloud_dnf_repo`

Use `ensure_google_cloud_dnf_repo` only in the Linux branch before installing `google-cloud-cli`. It owns the Google-managed RPM repository setup so bootstrap can install `gcloud` into standard package-managed locations instead of using the archive installer and patching shell startup files.

- writes `/etc/yum.repos.d/google-cloud-sdk.repo`;
- selects the documented `el9` or `el10` repository family based on the local Fedora version;
- uses the matching Google RPM signing key for that repository family.

Keep the Fedora-version selection local to this helper so the package list stays readable. If Google changes the supported repository mapping, update this helper instead of scattering repo logic through the install branch.

## `ensure_cloudflared_dnf_repo`

Use `ensure_cloudflared_dnf_repo` only in the Linux branch before installing
`cloudflared`. It adds [Cloudflare's](https://www.cloudflare.com/) stable RPM
repository through the DNF configuration manager, preserving the repository's
package-signature checks and signing-key URL. On macOS, Homebrew installs the
`cloudflared` formula directly and this helper is not rendered.
