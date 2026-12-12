# Guarded switching lab

Introduced in 0.0.7.dev1-5. The override below changes the packaged service command for this experiment only.

**Disposable, local-console VM only. Not a production kill switch.** Do not use a remote-only VM, the main host, sensitive applications, or a guest with a firewall configuration you need to preserve. Take a VM snapshot first. A failed experiment can block Internet and LAN connectivity until explicit recovery or snapshot restoration. Do not flush nftables or blindly delete rules.

## Why not simply reuse upstream disconnect?

The upstream hide-client v0.9.14 [control methods](https://github.com/eventure/hide.client.linux/blob/v0.9.14/control/methods.go) retain table 55555 after GET /disconnect but remove it after GET /destroy. The [connection code](https://github.com/eventure/hide.client.linux/blob/v0.9.14/connection/connection.go) uses global throw routes for DHCP, the endpoint and optional split tunneling; [plain DNS](https://github.com/eventure/hide.client.linux/blob/v0.9.14/resolvers/plain/plain.go) and [DoH](https://github.com/eventure/hide.client.linux/blob/v0.9.14/resolvers/doh/doh.go) use temporary bypass routes in unmarked mode. These routes are not restricted to the VPN process. The [REST resolver](https://github.com/eventure/hide.client.linux/blob/v0.9.14/rest/client.go) can reuse a previous lookup response on resolution failure. A retained routed state alone is therefore not sufficient for a fail-closed or correct-server guarantee. The client supports a shared firewall mark for WireGuard and its own REST/DNS sockets, but failure to set a socket mark may only be logged upstream.

The lab candidate retains the fresh-backend switch and installs a separate dual-stack nftables inet table before teardown. Both output and postrouting hooks drop by default, accepting only loopback, the managed vpn interface, or a fixed full-width transport mark (0x484d4755). The guard stays through successful switches, failed connections, cancellation and backend/helper failure; only explicitly authorized Disconnect/recovery may release it after network/DNS cleanup. The same-boot root-only marker records a random ownership tag before the atomic installation, and release requires the complete expected table and matching tag/handle. No ruleset flush or arbitrary root arguments. A marker does not prove the guard is installed or working. Other nft tables block activation; no attempt is made to reconcile third-party firewalls. The optional gate is a root-owned regular file, not proof of virtualization.

This is intentionally limited to ordinary IP traffic within the test guest's network namespace. It does not cover other network namespaces, raw link-layer traffic, privileged processes capable of setting the reserved mark, foreign mark assignment (including legacy iptables/BPF), kernel or root-level interference, firewall reloads, or reboot. DHCP and IPv6 neighbor discovery may be blocked; marked transport can fail, particularly on IPv6-only underlays or with local DNS stubs. There is no automatic fallback that opens the guard. A successful structural verification is not a packet test. DNS contents verification is not proof of no DNS leakage.

## Setup (VM only)

Install while disconnected and run the entire unit suite. Keep the guest console accessible. Install optional lab tools (do not start the nftables service or modify existing firewalls):

```sh
sudo pacman -S --needed nftables wireguard-tools
sudo nft list tables
```

If any table already exists, do not proceed. Do not disable or flush an existing firewall to make the test pass. With the managed backend stopped, edit a local systemd override in the VM:

```sh
sudo systemctl edit hideme-gui-live.service
```

Use this exact override (same packaged service arguments plus the reserved mark):

```ini
[Service]
ExecStart=
ExecStart=/usr/bin/hide.me --ca /usr/share/hide.me/CA.pem -t /etc/hide.me/accessToken.txt --caddr /run/hideme-gui-live/control.sock --cllbs=0 --rest-timeout=30s --kill-switch=true --firewall-mark=1213024085 service
```

Save, then:

```sh
sudo systemctl daemon-reload
sudo install -d -m 0755 /etc/hideme-gui
sudo install -m 0644 /dev/null /etc/hideme-gui/enable-guarded-switch
hideme-gui-preflight
hideme-gui --live
```

Normal connect/disconnect with the marked backend must be validated before switching. Check `sudo wg show vpn fwmark` reports 0x484d4755 and `ip -j -N -4 rule show`, `ip -j -N -6 rule show` have the inverted mark rule. If the marked backend cannot connect or recovery inventory validation fails, stop and report the fixed failure stage. Do not weaken the rule validator.

## Validation order

1. Without the root opt-in, verify a switch is refused before teardown and denial preserves current stats. With the opt-in, verify marked normal connect/disconnect and re-connect. Stop if the backend cannot establish marked transport.
2. From a connected marked session, verify a switch establishes the guard before old teardown, new connection works, stats reset and guard remains. Inspect only the dedicated table with `sudo nft -a list table inet hideme_gui_switch` and marker metadata with `sudo stat -c '%a %U %G' /run/hideme-gui-switch-guard`. No sensitive raw network data is needed in reports.
3. Disconnect/recovery explicitly: verify backend, DNS and routing cleanup, owned table absent, marker absent, ordinary network works. Repeat switching and cancellation before teardown, during teardown and during new connect. Once old tunnel is gone, ordinary direct access should remain blocked until explicit recovery. A cancellation that misses the final safe boundary can finish connected with the guard retained.
4. Use an isolated test guest with working baseline IPv4 and IPv6 and an independent capture on the hypervisor's guest uplink. Use user-initiated continuous TCP/UDP and DNS probes to controlled external endpoints, including pre-existing connections and direct-address probes (not just DNS-dependent HTTP). Compare baseline, connected, switch gap, cancelled, failed and explicit-release traffic. Account for encrypted WireGuard and backend REST/DNS control traffic separately. Verify no ordinary unmarked application traffic escapes; inspect timestamps and capture rather than relying on sampled routes or the absence of DNS resolution. If IPv6 cannot be tested, mark it unverified.
5. Fault injection (only after snapshot) should verify guard survives helper/backend failure after installation, failed new connection and real connection timeout. No automatic rule deletion; explicit recovery must still work. Never force-kill the helper on the main machine. Stop at any uncertainty and restore the VM snapshot if normal recovery cannot complete. Do not publish raw captures, tokens, keys, or resolver journal contents.

A cancelled or failed switch with guard retained requires Disconnect/recovery before a fresh ordinary connection. Do not disable the gate, uninstall tools, or remove the marker until explicit recovery has verified the dedicated table absent. Restore the VM snapshot to remove the test-only override and opt-in. The guard is same-boot only and is not an always-on firewall. Do not treat this candidate as a release-ready protection guarantee.
