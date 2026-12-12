# Install and remove hideme-gui on CachyOS or Arch Linux

**Unofficial alpha build** · `hideme-gui-dev` · `0.1.0a1-1` · [Back to README](https://github.com/wtfmekk/hideme-gui/blob/develop/README.md)

> Use a normal desktop account. Never run `makepkg`, the GUI, tests or checkout helpers as root. Use administrator privileges for package management and the specific installed actions you approve. Do not install privileged files manually from a writable checkout.

For an offline preview only, follow the [source quick start](https://github.com/wtfmekk/hideme-gui/blob/develop/README.md#try-the-simulator-from-source). The Arch package is the supported way to install the system integration. Installing the Python project alone does not deploy the PolicyKit actions, helpers or systemd unit.

[Build](#2-review-and-build) · [Verify installation](#3-check-what-was-installed) · [Live baseline](#4-establish-a-baseline-before-live-use) · [Disconnect](#disconnect-before-removal) · [Uninstall](#uninstallation-and-system-cleanup)

## 1. Prepare the desktop

Use an up-to-date CachyOS or Arch installation with systemd. Install build tools and runtime dependencies through pacman. Review the proposed transaction, including system upgrades.

```sh
sudo pacman -Syu --needed base-devel git python pyside6 polkit iproute2 procps-ng systemd
```

- Python 3.10+ and PySide6 6.6 or later within the 6.x series are required.
- For graphical authorization, run a PolicyKit authentication agent in your desktop session. Minimal Wayland sessions may need one configured explicitly. If no prompt appears, check the session agent instead of launching the GUI with sudo.
- For live operation, obtain the official backend through a trusted package source. The target is `hide-client` 0.9.14. It is optional in the PKGBUILD so the simulator can run independently. The GUI package does not provision an account or token.
- `nftables` and `wireguard-tools` are optional for the guarded-switch lab. Leave that experiment disabled during ordinary installation.

Before upgrading an existing installation, finish any token renewal, disconnect the managed VPN and quit the application. If recovery is pending, [resolve it first](#disconnect-before-removal).

## 2. Review and build

For a new checkout, run these commands once. If you already cloned the project, enter your existing repository instead.

```sh
git clone --branch develop https://github.com/wtfmekk/hideme-gui.git
cd hideme-gui
```

These commands follow ongoing development. For a published alpha, use the exact release tag in place of `develop` in the clone command. For an existing development checkout, review local changes before updating with `git pull --ff-only origin develop`. Record the commit you intend to build.

```sh
git status --short --branch
git rev-parse HEAD
cat AGENTS.md PKGBUILD pyproject.toml
git ls-files packaging src/hideme_gui
```

Read the executable build recipe and its inputs before invoking makepkg. Review the launchers in `packaging/bin/`, the helpers and actions in `packaging/polkit/`, the service in `packaging/systemd/` and the Python modules installed into the private tree. The current recipe archives committed HEAD. Uncommitted code edits will not enter that archive, but the working-copy PKGBUILD itself executes. Resolve unexpected changes first.

> **Protect the checkout.** This repository tracks Python code under `src/`. With the default in-tree build directory, `makepkg -C` (`--cleanbuild`) can erase that code before the recipe runs. Avoid cleanup flags in this checkout. Use a dedicated external build directory as shown below. A successful package build can mask missing local files because the recipe reads committed HEAD.

If tests report a missing `hideme_gui` module, inspect `git status --short`. If cleanup deleted files, check for uncommitted work in editor history or snapshots before restoring missing tracked files from the Git index. Do not commit the deletions.

Run the tests and build as your normal user. Local Unix sockets and PySide6 must be available for full coverage. Check skips as well as failures.

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
mkdir -p "$HOME/.cache/hideme-gui-makepkg"
env BUILDDIR="$HOME/.cache/hideme-gui-makepkg" makepkg -s
makepkg --packagelist
```

Stop on any failure. The recipe repeats the suite in `check()`, compares package and runtime versions, and checks the staged files against the manifest. Do not bypass these checks.

### Inspect and install the archive

Use the exact archive path printed by `makepkg --packagelist`. For this revision with standard Arch compression, the commands are below. Substitute the printed path if your output directory or compression differs.

```sh
pacman -Qip ./hideme-gui-dev-0.1.0a1-1-any.pkg.tar.zst
pacman -Qlp ./hideme-gui-dev-0.1.0a1-1-any.pkg.tar.zst
```

Compare the contents with the layout below. If the package name, version or files are unexpected, stop. Once satisfied, install the reviewed archive.

```sh
sudo pacman -U ./hideme-gui-dev-0.1.0a1-1-any.pkg.tar.zst
```

Alternatively, after reviewing the source and recipe, `env BUILDDIR="$HOME/.cache/hideme-gui-makepkg" makepkg -si` builds and asks pacman to install in one flow. Use one installation route. The separate build and install steps above give you an archive inspection point.

## 3. Check what was installed

| Location | Purpose |
|---|---|
| `/usr/bin/` | Launchers listed below |
| `/usr/lib/hideme-gui/app/hideme_gui/` | 24 frontend modules |
| `/usr/lib/hideme-gui/private/hideme_gui/` | 10 private helper modules |
| `/usr/lib/hideme-gui/` | Four privileged launchers |
| `/usr/share/polkit-1/actions/` | Four action definitions, each named after its action ID with a `.policy` suffix |
| `/usr/lib/systemd/system/hideme-gui-live.service` | Dedicated service managed by the authorized live helper |
| `/usr/share/applications/hideme-gui.desktop` | **hide.me GUI (Development)**, which starts `/usr/bin/hideme-gui` in simulation |
| `/usr/share/doc/hideme-gui/` | Eight packaged guides. The roadmap, feature matrix, troubleshooting guide, README, release notes and changelog stay in the repository. |
| `/usr/share/licenses/hideme-gui-dev/LICENSE` | GNU GPL version 3 text for the frontend |

Run these checks as your normal user.

```sh
hideme-gui-check
pacman -Qkk hideme-gui-dev
systemctl show hideme-gui-live.service --property=LoadState,ActiveState,SubState,MainPID
```

Expect 61 file checks marked `OK` and no unexplained pacman alterations. The application checker verifies path type, ownership and permissions. It does not authenticate file contents or test actual PolicyKit decisions. On a fresh, idle installation the unit should be loaded, inactive and dead with a zero main PID. There is no boot enablement step. Do not start a parallel backend or enable the unit manually.

### PolicyKit actions

The package installs action definitions, not blanket authorization rules. All four default to `auth_admin` for active sessions and `no` for other or inactive sessions. Local policy can change the decision. The prompt text below is the packaged English message. Your agent may add context or translate it.

| Action ID | Helper under `/usr/lib/hideme-gui/` | Packaged message |
|---|---|---|
| `org.hideme_gui.status` | `status-helper` | Administrator authentication is required to read hide.me service status |
| `org.hideme_gui.token` | `token-helper` | Administrator authentication is required for hide.me token management |
| `org.hideme_gui.preflight` | `preflight-helper` | Administrator authentication is required to inspect hide.me routing and token readiness |
| `org.hideme_gui.live` | `live-helper` | Administrator authentication is required to control experimental hide.me VPN backend |

```sh
pkaction --action-id org.hideme_gui.status --verbose
pkaction --action-id org.hideme_gui.token --verbose
pkaction --action-id org.hideme_gui.preflight --verbose
pkaction --action-id org.hideme_gui.live --verbose
```

Verify each registered action and its helper path. PolicyKit may ask for authentication when you run an action. Merely listing actions does not exercise authorization. Do not run the helpers directly.

### Which command to use

| Command | Purpose |
|---|---|
| `hideme-gui` | Default simulator. `--live-check` opens preflight and `--live` opens the experimental controller. |
| `hideme-gui-check` | Installed file metadata |
| `hideme-gui-preflight` | Authorized, read-only token readiness and conflict checks |
| `hideme-gui-monitor` | Unprivileged local observation used by the dashboard. Its JSON can contain local identifiers. Keep it private. |
| `hideme-gui-leak-check` | Unprivileged routing, hold and resolver observations |
| `hideme-gui-live status` | Authorized status of the dedicated managed backend |
| `hideme-gui-status` | Separate read-only diagnostic for the development socket at `/run/hideme-dev/control.sock` |
| `hideme-gui-token check` | Authorized check of an existing token. The separate `refresh` operation can rotate it. |

The dedicated unit uses `/run/hideme-gui-live/control.sock`. The older development socket is not required for a normal live connection. An unavailable development socket does not diagnose the managed service. Explicit [token renewal](tokens.md) requires the separate development backend to be clean and the live backend to be stopped. Do not renew a token as an installation test.

## 4. Establish a baseline before live use

Start `hideme-gui` first. Confirm the simulation banner and quit the simulator. If you only need simulation, stop here.

Verify the backend package, executable and CA file without printing credentials.

```sh
pacman -Q hide-client
ls -l /usr/bin/hide.me /usr/share/hide.me/CA.pem
hideme-gui-token check
```

Use an existing token provisioned outside this GUI at `/etc/hide.me/accessToken.txt`. It must be a root-owned regular file with one link, trusted parent directories and mode `0600` or `0400`. Never paste a token into a command, issue or screenshot. A successful check only establishes local readiness.

With the managed VPN disconnected, record your normal resolver owner, routing and service state privately. The following commands inspect local configuration. Route output may contain sensitive network details.

```sh
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
sha256sum /etc/resolv.conf
ip -4 rule show
ip -6 rule show
ip -4 route show table all
ip -6 route show table all
ip link show
hideme-gui-leak-check
hideme-gui-preflight
```

- Expect the managed backend to be inactive, both hold rule/default checks absent and the experimental switch guard journal absent. Ordinary route samples can differ by network. A local resolver stub does not establish where queries ultimately go.
- Look for conflicts involving interface `vpn`, policy rules or routes for table `55555`, existing hide.me processes and official instances. Do not assume unfamiliar entries belong to this client. Resolve conflicts or unknown results before connecting.
- “Snapshot clear. This check did not start a VPN connection.” means the local readiness checks passed. The CLI additionally checks the switch guard marker. Read its final result.
- A clear snapshot and a completed leak-check command do not establish that traffic or DNS is leak-free.

For the graphical check, run `hideme-gui --live-check` and click **Run live preflight**. Dismissing the prompt should leave networking unchanged. A generic authorization or launch error may indicate that the desktop agent is unavailable. Verify the session agent and action registration before retrying.

When ready, launch `hideme-gui --live` and choose **Connect** only if you intend to change networking. Monitor the dashboard and use **Disconnect** when finished. Do not use `hideme-gui-live test-hold` or guarded switching during setup. Those experiments can interrupt connectivity and belong in a disposable VM.

## Disconnect before removal

**Keep the package installed until cleanup is complete.** If you only used simulation and no managed session exists, skip the disconnect action. Do not provision a token just to uninstall. Work from a local console if losing connectivity could cut off access. Disable **Launch on login** in the live settings and save. Wait for any active operation to finish.

1. If connected or recovery is required, use **Details → Disconnect / recovery** and approve the request. The equivalent terminal action is `hideme-gui-live disconnect`. Choose one and wait for its final result.
2. Run the checks below while the helper and diagnostic commands are still available.

   ```sh
   hideme-gui-live status
   hideme-gui-leak-check
   hideme-gui-preflight
   systemctl show hideme-gui-live.service --property=ActiveState,SubState,MainPID
   ```

3. Compare the resolver target, local checksum, both families of rules and routes, and interface list with the disconnected baseline above. Confirm the service is inactive, holds are absent and there are no unexplained managed routes, rules or interface. A missing token can block readiness independently of cleanup. Check the individual routing results.
4. If the result says **DNS not verified**, independently check the active resolver configuration against the expected configuration for this network. Network or DHCP changes can legitimately change the checksum. Matching file contents alone cannot prove working DNS or leak protection.
5. If anything remains unresolved, stop before removal. Keep the same boot and the private recovery records intact. Use the authorized recovery action if appropriate. If it refuses, seek support with sanitized diagnostics. Do not flush routes, delete journals, overwrite `/etc/resolv.conf` or reboot to clear the warning.
6. After successful cleanup, use **Quit hide.me GUI** in the tray. **X** can leave the GUI running. If you separately started the development service, stop it through the mechanism you used to start it.

## Uninstallation and system cleanup

Review the removal list before confirming. The `-s` option can include eligible unused dependencies and `-n` suppresses normal backup-file preservation. Use plain `sudo pacman -R hideme-gui-dev` instead if you want to retain dependencies and normal backup handling.

```sh
sudo pacman -Rns hideme-gui-dev
```

Check that the package is absent, the action IDs are no longer registered and the dedicated service is not running.

```sh
pacman -Q hideme-gui-dev
pkaction | grep '^org[.]hideme_gui[.]'
systemctl show hideme-gui-live.service --property=LoadState,ActiveState
```

Expect pacman to report the package missing, no matching actions and an inactive or missing unit. If an action persists, check the files below and any local administrator policy. Do not remove unrelated rules.

Check for remaining paths. These commands list metadata only. Missing paths are expected. The final inspection uses sudo because the controller directory is private.

```sh
ls -ld /usr/lib/hideme-gui /usr/lib/systemd/system/hideme-gui-live.service /usr/share/applications/hideme-gui.desktop
ls -l /usr/share/polkit-1/actions/org.hideme_gui.status.policy /usr/share/polkit-1/actions/org.hideme_gui.token.policy
ls -l /usr/share/polkit-1/actions/org.hideme_gui.preflight.policy /usr/share/polkit-1/actions/org.hideme_gui.live.policy
ls -ld /run/hideme-gui-live /run/hideme-gui-switch-guard
sudo ls -ld /run/hideme-gui-controller /run/hideme-gui-controller/operation.lock /run/hideme-gui-controller/dns-baseline /run/hideme-gui-controller/recovery.json
```

An empty controller directory or a leftover lock filename alone does not indicate a running operation. A remaining guard marker, journal, DNS baseline or unexplained routing change deserves investigation. Keep these files private. If the helper was removed too soon, reinstall the reviewed matching package on the same boot before attempting managed recovery. Repeat the local resolver and `ip` checks above after removal. Packaged diagnostics will no longer be available.

### Optional personal cleanup

Pacman does not remove per-user settings. Inspect the following paths for each user. Delete only the specific app-owned files you no longer want through your file manager.

| Default path | Contents |
|---|---|
| `~/.config/hideme-gui/settings.json` | Preferences and optional saved server |
| `~/.config/autostart/hideme-gui-live.desktop` | Optional login entry. Preserve custom entries. |
| `~/.local/state/hideme-gui/crash.json` | Latest local crash report, if present |

Use your absolute `XDG_CONFIG_HOME` or `XDG_STATE_HOME` instead of the respective default base directory if configured. The separately installed backend, its account token and independently managed VPN configurations are outside this package. Do not delete them as part of routine GUI removal.

For package option details, see the Arch manuals for [makepkg](https://man.archlinux.org/man/makepkg.8.en) and [pacman](https://man.archlinux.org/man/pacman.8.en).
