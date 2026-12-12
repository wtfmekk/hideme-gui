# First public alpha sign-off

**Decision for 0.0.10.dev3-1 — hold the 0.1.0-alpha.1 tag.** Record the exact candidate commit and package version for each run. Use a normal account and a disposable CachyOS or Arch desktop with a local console. Keep credentials, personal paths and raw output out of public results.

## Evidence so far

| Check | Evidence | Remaining work |
|---|---|---|
| Previous CachyOS validation | Maintainer reported 13/13 checks including 426 tests, package installation and live regression | Repeat on the final candidate including removal |
| Current restricted workspace | 426 tests discovered, 50 skipped without PySide6, one failure and 12 error records. Unix socket operations returned EPERM, including a missing-socket classification mismatch and two cascading test errors | Obtain a clean native run |
| Offline workflow | 22 workflow tests passed. An adapted PySide2 copy passed 356 focused tests and displayed simulator and preflight windows offscreen | Confirm with unmodified PySide6 and a real desktop agent |
| Packaging | Recipe syntax and isolated package staging passed with 60 files | No makepkg or pacman here. Staging does not exercise installation, ownership or removal |
| Network assurance | Local checks and earlier manual observations only | Independent interruption and external traffic tests outstanding |

## 1. Freeze and test the candidate

Resolve the project licence before public distribution. The current PKGBUILD marks this as local testing only. Align the release version in packaging, Python metadata, runtime and public guides. Review the preflight success text about disabled live connections against the separately available controller.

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
