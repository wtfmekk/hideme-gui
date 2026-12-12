# Arch/CachyOS development installation

This experimental local package defaults to simulation. The installed live GUI and CLI can change networking after authorization. Disconnect and quit before upgrading. Finish any token refresh before replacing helpers.

## Build and inspect

From the repository root on the develop branch, as a normal user:

```sh
git pull --ff-only origin develop
git status --short
PYTHONPATH=src python -m unittest discover -s tests -v
makepkg -s
```

Install base-devel and git if makepkg/build utilities are missing. The PKGBUILD uses a local committed HEAD snapshot, with no remote source download, and runs tests in check(). Review the PKGBUILD and committed source first. Do not run makepkg as root. The project does not yet have a selected distribution license or signed/reproducible release.

Use `makepkg --packagelist` to see the exact built filename. Inspect it with `pacman -Qlp /path/to/package.pkg.tar.zst`. Install that exact file using `sudo pacman -U /path/to/package.pkg.tar.zst`. Do not install if the package contains unexpected files. Run:

```sh
hideme-gui-check
pacman -Qkk hideme-gui-dev
```

The package step compares the staged file set, types and modes against the explicit manifest. Missing, additional, symlinked or incorrectly permissioned files fail staging. The installed hideme-gui-check checks all 60 expected paths including 24 app modules, 10 private modules, launchers, policies, the service, desktop entry and documentation. It checks parents, ownership, file type and permissions. It does not verify contents, detect extra files on the host or prove authorization behaviour. A local pacman exclusion of packaged documentation will also report missing files.

Expect every listed path to return OK. The desktop launcher opens simulation. Use hideme-gui --live for the installed live controller.

## Live read-only status and authorization

Keep the upstream development service in its existing root-only directory. If it is not already running, in a separate terminal:

```sh
sudo install -d -m 0700 -o root -g root /run/hideme-dev
sudo hide.me --ca /usr/share/hide.me/CA.pem -t /etc/hide.me/accessToken.txt --caddr /run/hideme-dev/control.sock service
```

Do not start a second instance if one is already running. This should be service mode only, not connect. The helper cannot modify networking. Do not run raw configuration/token queries or share raw state responses. If testing with another VPN connected, do not issue any upstream routing or connect commands.

In a normal desktop terminal (no sudo):

```sh
pkaction --action-id org.hideme_gui.status --verbose
hideme-gui-status
```

Check that active defaults show auth_admin and other/inactive show no. First dismiss the administrator prompt. Expect “Administrator authorization dismissed.” if the agent reports dismissal, or the broader authorization or helper launch failure if it reports a generic error. Run again and authenticate through the desktop PolicyKit dialog: expect {"state": "clean", "rx": null, "tx": null} if the backend is idle, followed by the protection disclaimer. A connected or routed backend may return a different known state; do not infer protection from it. If no prompt appears, report that instead of assuming the policy works. If the service is absent, an authorized request should report Service unavailable. Do not change permissions to make the diagnostic work.

Also verify a direct normal-user invocation of /usr/lib/hideme-gui/status-helper exits with status 2 and no output. Inactive-session denial needs a separate test in an appropriately inactive session; local policy overrides and authentication agents may affect prompts.

## Uninstall

```sh
sudo pacman -R hideme-gui-dev
```

This removes package-owned files, not your existing hide.me service, its token, Proton VPN or local user crash reports. Stop the manually launched idle test service with Ctrl+C in its original terminal if desired. No network changes are performed by package install/uninstall.

## Token helper

After status checks, follow [tokens](tokens.md). Run hideme-gui-token check first; refresh is an explicit real renewal request and may rotate the token. Neither operation creates a tunnel. Never run checkout code as root.

## Offline connection scenarios

Run hideme-gui and choose a simulation scenario. No real token or running service is required. See [connections](connections.md). Existing status and explicit token helper commands are unchanged.
