# Local development package; builds the committed HEAD of this checkout.
# Review the PKGBUILD and source before installing; do not run makepkg as root.
pkgname=hideme-gui-dev
pkgver=0.0.10.dev4
pkgrel=1
pkgdesc='Unofficial hide.me mock GUI and experimental live controller'
arch=('any')
url='https://github.com/wtfmekk/hideme-gui'
license=('GPL-3.0-only')
depends=('python' 'pyside6' 'polkit' 'iproute2' 'procps-ng' 'systemd')
makedepends=('git')
optdepends=('hide-client: official VPN backend' 'nftables: VM-only guarded switch test' 'wireguard-tools: VM-only marked transport verification')
source=()

prepare() {
    rm -rf -- "$srcdir/hideme-gui"
    mkdir -p "$srcdir/hideme-gui"
    # Snapshot only committed files, not credentials or other local files.
    git -C "$startdir" archive --format=tar HEAD | bsdtar -xf - -C "$srcdir/hideme-gui"
    grep -Fx "version = \"$pkgver\"" "$srcdir/hideme-gui/pyproject.toml" >/dev/null
    grep -Fx "__version__ = \"$pkgver\"" "$srcdir/hideme-gui/src/hideme_gui/__init__.py" >/dev/null
}

check() {
    cd "$srcdir/hideme-gui"
    PYTHONPATH=src python -m unittest discover -s tests -v
}

package() {
    cd "$srcdir/hideme-gui"
    local module
    local app="$pkgdir/usr/lib/hideme-gui/app/hideme_gui"
    local private="$pkgdir/usr/lib/hideme-gui/private/hideme_gui"
    # Explicit allowlist. No local files, caches or credentials.
    for module in __init__.py __main__.py backend.py mock.py crash.py helper_client.py diagnostics.py install_check.py token_client.py workflow.py simulation.py simulation_log.py preflight_client.py live_check_ui.py live_ui.py live_client.py live_protocol.py monitor.py leak_check.py session_stats.py dashboard.py presentation.py tray.py settings.py; do
        install -Dm644 "src/hideme_gui/$module" "$app/$module"
    done
    for module in __init__.py backend.py privileged.py token_ops.py preflight.py live_ops.py live_protocol.py dns_guard.py recovery.py switch_guard.py; do
        install -Dm644 "src/hideme_gui/$module" "$private/$module"
    done
    install -Dm755 packaging/polkit/live-helper "$pkgdir/usr/lib/hideme-gui/live-helper"
    install -Dm644 packaging/polkit/org.hideme_gui.live.policy "$pkgdir/usr/share/polkit-1/actions/org.hideme_gui.live.policy"
    install -Dm644 packaging/systemd/hideme-gui-live.service "$pkgdir/usr/lib/systemd/system/hideme-gui-live.service"
    install -Dm755 packaging/bin/hideme-gui-leak-check "$pkgdir/usr/bin/hideme-gui-leak-check"
    install -Dm755 packaging/bin/hideme-gui-monitor "$pkgdir/usr/bin/hideme-gui-monitor"
    install -Dm755 packaging/bin/hideme-gui-live "$pkgdir/usr/bin/hideme-gui-live"
    install -Dm755 packaging/polkit/preflight-helper "$pkgdir/usr/lib/hideme-gui/preflight-helper"
    install -Dm644 packaging/polkit/org.hideme_gui.preflight.policy "$pkgdir/usr/share/polkit-1/actions/org.hideme_gui.preflight.policy"
    install -Dm755 packaging/bin/hideme-gui-preflight "$pkgdir/usr/bin/hideme-gui-preflight"
    install -Dm755 packaging/polkit/status-helper "$pkgdir/usr/lib/hideme-gui/status-helper"
    install -Dm755 packaging/polkit/token-helper "$pkgdir/usr/lib/hideme-gui/token-helper"
    install -Dm644 packaging/polkit/org.hideme_gui.token.policy "$pkgdir/usr/share/polkit-1/actions/org.hideme_gui.token.policy"
    install -Dm755 packaging/bin/hideme-gui-token "$pkgdir/usr/bin/hideme-gui-token"
    install -Dm644 packaging/polkit/org.hideme_gui.status.policy "$pkgdir/usr/share/polkit-1/actions/org.hideme_gui.status.policy"
    install -Dm755 packaging/bin/hideme-gui "$pkgdir/usr/bin/hideme-gui"
    install -Dm755 packaging/bin/hideme-gui-status "$pkgdir/usr/bin/hideme-gui-status"
    install -Dm755 packaging/bin/hideme-gui-check "$pkgdir/usr/bin/hideme-gui-check"
    install -Dm644 packaging/hideme-gui.desktop "$pkgdir/usr/share/applications/hideme-gui.desktop"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    for module in privacy security installation tokens connections validation guarded-switch-lab interface; do
        install -Dm644 "docs/$module.md" "$pkgdir/usr/share/doc/hideme-gui/$module.md"
    done
    PYTHONPATH=src python -B -c 'import sys; from hideme_gui.install_check import verify_stage; verify_stage(sys.argv[1])' "$pkgdir"
}
