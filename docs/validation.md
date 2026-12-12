# First public alpha sign-off

**Candidate 0.1.0a1-1 · Native candidate checklist passed 10/10 on CachyOS. Publication pending.** Record the exact candidate commit and package version for each run. Use a normal account and a disposable CachyOS or Arch desktop with a local console. Keep credentials, personal paths and raw output out of public results.

## Evidence so far

| Check | Evidence | Remaining work |
|---|---|---|
| CachyOS Dev3 at `3349310` | Maintainer reported 426 unit tests, 7 package checks, 37 GUI checks and 12 reinstall checks passed. Resolver checksum and policy rules matched after removal. Only an empty controller lock remained. | Repeat the full lifecycle on the final candidate |
| CachyOS Dev4 upgrade | Maintainer reported 428 tests passed both directly and during packaging. The external build preserved a clean checkout. All 61 installation checks passed and pacman reported zero altered files. | Confirm removal and clean reinstallation on the final candidate |
| Dev4 desktop | Maintainer confirmed corrected CLI and GUI preflight wording, dashboard startup, saved settings, normal connection, statistics and Disconnect and Quit. | Candidate connection, statistics and quit checks passed |
| Alpha 1 at `15a6610` | On 12 December 2026 the maintainer reported all ten candidate checks passed on one CachyOS machine. All 431 tests passed, the package built and installed, 61 integrity checks passed and pacman reported zero altered files. Diagnostics showed `0.1.0a1`. The warning was readable, settings persisted, connection and statistics worked, Disconnect and Quit succeeded and the working tree stayed clean. | Candidate removal and clean reinstallation were outside these ten checks. |
| Network assurance | Local checks and earlier manual observations only | Independent interruption and external traffic tests outstanding |

## 1. Freeze and test the candidate

Use the external build directory in [installation](installation.md). Verify the source tree is still clean after packaging. In-tree makepkg cleanup can delete tracked Python sources.

Verify `GPL-3.0-only` in the project and package metadata. Confirm permission to license all contributions and provide the corresponding source for distributed binaries. Keep hide-client separately installed. Align packaging, runtime and documentation versions. Verify that successful preflight describes a read-only check in both the CLI and GUI.

```sh
git status --short
git rev-parse HEAD
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m hideme_gui
```

- [ ] Require a clean tree and a complete native pass. Investigate failures and skips individually.
- [ ] In **Details**, exercise all 12 simulator choices. Verify successful connect and disconnect, missing token, one renewal attempt, repeated rejection, timeout, unavailable status, failed cleanup, lost reply, busy session, configuration refusal and forbidden request. Cancel during progress. Expect no real networking or elevation.
- [ ] Check the simulation warning, window fit, copy preview and absence of sensitive data.

## 2. Verify documentation and package integration

- [ ] Confirm the warning is readable at the minimum window size, with Details expanded, while connected, in preflight and above Connect in the tray menu.

- [ ] Compare the [README](https://github.com/wtfmekk/hideme-gui/blob/develop/README.md) and [installation guide](installation.md) with the candidate's argument handling, package recipe, manifest, action XML, service and desktop launchers. Check version strings and every link.
- [ ] Follow the reviewed build and install procedure. Inspect the archive before installation. Run `hideme-gui-check` and `pacman -Qkk hideme-gui-dev`. Compare installed paths, modes and ownership with the manifest.
- [ ] Launch the desktop entry and verify offline startup. Run `hideme-gui --live-check`, dismiss once, then authorize **Run live preflight**. Compare `hideme-gui-preflight`, including its extra guard check. Match all four registered action IDs and messages to the installation table. Test active and inactive session behaviour separately.
- [ ] Exercise missing agent, authorization refusal and genuine timeout paths in isolation. Confirm no silent elevation, stale green state or credential disclosure.

## 3. Verify the live lifecycle and remove the package

- [ ] Record the disconnected baseline. Follow [connections](connections.md). Check routed observation, rates, duration, requested server, hidden-window updates and notification preferences. A status check or dismissed authorization should preserve a continuing session.
- [ ] Cancel an operation, verify recovery, reconnect and check fresh statistics. Test tray quit with refusal, denied authorization and successful disconnection. Verify both title-bar behaviours and saved preferences after restart.
- [ ] Use a disposable snapshot for backend loss and interrupted recovery. Verify both confirmed cleanup and refusal with insufficient evidence. Compare DNS target and contents, both routing families, service state and retained records. Never delete records to pass the check.
- [ ] Separately assess IPv4, IPv6 and DNS traffic from outside the guest during connection, loss and teardown. Document untested paths. Keep disruptive hold and [guarded switching](guarded-switch-lab.md) experiments isolated. Keep experimental switching disabled for ordinary users.
- [ ] After verified cleanup, follow [removal](installation.md). Confirm no package-owned helpers, actions, service, desktop launcher or stale autostart remain. Recheck routes and resolver state. Reinstall once to expose hidden dependencies.

## 4. Release decision

Record each item as passed, failed or untested with the candidate revision. Resolve release rights, version consistency, misleading prompts and failed safety checks before tagging. Explicitly document any deferred experiments and keep unsupported protection claims out of release notes. An earlier build's pass cannot sign off a changed candidate.

[Historical validation notes](https://github.com/wtfmekk/hideme-gui/blob/574effe08f23f45a1feebaf1a082b44fccab49a43d8f430e18b85941c28740ac/docs/validation.md) contain superseded procedures.
