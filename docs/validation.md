# Dev5 controlled validation

This is a development procedure, not a certificate of protection. Default GUI mode remains simulation. Use a local console with a working recovery path, not a remote session. Disconnect other VPNs. Close background apps and avoid sensitive traffic for all fault tests. The package does not send external test traffic, capture packets, start faults automatically, or upload results. External probes below are voluntary and reveal the source IP to their destination if they succeed.

## 1. Baseline

Stop any dev4 connection before upgrading. Review the committed package, run the unit tests and install. As a normal user:

    hideme-gui-preflight
    hideme-gui-leak-check
    hideme-gui-live test-hold

Expect all preflight routing checks clear, managed backend inactive, and IPv4/IPv6 hold rule/default absent. IPv4 and IPv6 route samples may show other or unknown depending on native connectivity. The last command explicitly asks for admin authorization but must report hold blocked while disconnected. Do not proceed if the baseline is unexpectedly dirty.

Record the resolver checksum locally (do not post the digest or public IP):

    sha256sum /etc/resolv.conf

## 2. Connected

Launch hideme-gui --live and connect to the previously working free-us server. Run hideme-gui-leak-check again. Expected for the previously tested dual-stack setup:

    Managed backend: running
    IPv4 route samples: vpn/vpn
    IPv6 route samples: vpn/vpn
    IPv4 hold rule/default: present
    IPv6 hold rule/default: present
    Configured resolver routes: vpn

A resolver stub (local_stub_unverified), unknown route or mixed result needs investigation. The tool uses kernel route lookups only; it sends no packets and cannot measure actual DNS leaks, browser DoH, WireGuard handshake health, or all possible traffic destinations. A present hold rule/default is structural evidence only.

For optional actual egress probes, first confirm they succeed while connected. These commands intentionally avoid proxies, DNS and redirects, send a harmless HTTP HEAD to fixed public IPs, and discard response bodies. No credentials or personal content should be sent. Do not use them if you do not want those services to see your public address.

    curl -4 --noproxy '*' --connect-timeout 3 --max-time 5 -sS -o /dev/null -w '%{http_code}\n' -I http://1.1.1.1/
    curl -6 --noproxy '*' --connect-timeout 3 --max-time 5 -sS -o /dev/null -w '%{http_code}\n' -I 'http://[2606:4700:4700::1111]/'

Any HTTP response establishes reachability for that probe, not proof of the exit identity. A failed baseline makes the corresponding hold probe inconclusive. For public egress identity comparison, use the separately chosen IP-checking service from the earlier dev3 tests if desired. Never publish the IPs.

## 3. Controlled upstream hold (not a crash)

With the managed backend connected, leave the GUI open and explicitly authorize:

    hideme-gui-live test-hold

This invokes the upstream GET /disconnect, which removes the peer and connected routes but is documented to retain routed state and leak-prevention defaults. It does not stop the dedicated service or renew a token. Expect a routed reply; an uncertain reply requires explicit recovery, not automatic retries. Normal internet access may be interrupted. Do not close the recovery terminal.

    hideme-gui-leak-check

Expect managed backend running, both IP families showing loopback_hold/loopback_hold, and both hold rule/default present. DNS may have been restored to its original configured addresses; route observations of those addresses are not evidence of a DNS leak or its absence. A missing, other, vpn or unknown result does not pass the expected hold state. The GUI should report degraded/recovery and not offer reconnect.

If the literal-IP HTTP probes succeeded in step 2, repeat those exact commands now (optional). They should not return HTTP responses in the hold state. A timeout or error alone does not prove no packet escaped: capture/controlled gateway observation is needed for stronger evidence. Do not attempt sensitive traffic. If a probe succeeds, treat it as unexpected reachability, stop testing and recover. This is not an always-on kill-switch claim; intentional normal disconnect removes the hold rules.

## 4. Recover

Use the GUI Disconnect / recovery button or:

    hideme-gui-live disconnect
    hideme-gui-preflight
    hideme-gui-leak-check

Expect resolver contents restored, known routes clear, backend inactive and hold defaults absent. Compare the local resolver checksum and verify normal access. If recovery fails, stop only the dedicated service:

    sudo systemctl stop hideme-gui-live.service
    hideme-gui-preflight

Do not flush routing tables or edit resolver files blindly. A DNS fingerprint mismatch can be legitimate on network changes, or can indicate a stale VPN resolver; use the normal network manager to restore the known correct configuration. The runtime fingerprint is not a DNS backup. A reboot clears volatile routes and the baseline but may not restore a statically overwritten resolver file. Have offline access to your network recovery instructions.

## 5. Further validation (separate from hold test)

- DNS: compare system resolver behavior and configured routes while connected. On a disposable test network, capture only the test traffic at the uplink or controlled gateway and issue an uncached lookup through the system resolver. Inspect plaintext DNS (UDP/TCP 53) and DoT (TCP 853) outside the tunnel; DoH requires separate application/endpoint analysis. A local stub or one browser test is not proof all applications use the VPN. If using an external DNS leak test, opt in manually and do not share identifiable results. No automatic DNS requests are added.
- Hard crash: first use a disposable VM with a preconnection snapshot or independently recoverable DNS setup, not the primary desktop. Upstream v0.9.14 keeps its original resolver contents in process memory by default. SIGKILL can leave the interface, rules, routes and DNS behind. While connected in the VM, use systemctl kill --kill-whom=main --signal=SIGKILL hideme-gui-live.service, then observe GUI recovery state and run the two local diagnostic tools. Attempt explicit disconnect; if residue remains, the expected safe application behavior is to report recovery required and refuse another connection, not claim cleanup. Restore the VM snapshot if needed. Separately test packet blocking on a controlled gateway; the hold test does not establish crash protection.
- Connection timeout/failure: offline unit tests exercise cleanup after start/request timeout. For real testing use a disposable VM with a controlled upstream network fault and restore connectivity afterward; do not intentionally edit credentials or introduce arbitrary endpoints on the main machine. Verify no restart loop, coarse error, DNS and route recovery before reconnect.
- Authorization: verify denied requests do not mutate state, direct unprivileged helper invocation fails, and inactive-session defaults are enforced.
- Record each test independently as pass/fail/inconclusive and note the scope. A passing route sample never upgrades the UI to verified protection. No raw IPs, resolver values, tokens, keys, packet captures or service responses should be committed.

## Dev6 targeted recovery retest

Upgrade only after the prior session is stopped and preflight clear. On a disposable VM, first confirm normal connection, diagnostics and graceful disconnect, then reconnect. Only after the GUI reports connected (journal confirmation finished), force the dedicated main process to SIGKILL as above. Run leak-check and preflight; expect residue. Authorize Disconnect/recovery. If the recorded inventory and DNS identity/content still match, expect known routes clear and resolver file contents restored. Confirm preflight, leak-check and ordinary DNS/Internet connectivity. If refused, keep the journal private, do not repeatedly retry or flush routes, and restore the VM snapshot. Record failure separately. Test changes in DNS/network and unconfirmed sessions as refusal cases in the VM. The main desktop should not be used for fault injection until the VM path is verified.

## 0.0.7.dev0 statistics validation

Install while disconnected, run the full unit suite and installation checks. Connect from the GUI; requested location should match the chosen country with exit unverified. The first complete sample shows zero observed bytes and no rate. Subsequent samples should show nonnegative rates and cumulative deltas, with increasing observed duration. Use ordinary browsing or a user-initiated download to observe rates; no built-in speed test. When idle, rates may remain nonzero due to background traffic. Disconnect; stats and location should clear. Reconnect; start a fresh observation. Closing/reopening mid-session should show unknown requested location and fresh counters; an authorized status operation resets the stats interval. Existing recovery behavior must remain intact. Test crash scenarios only in the disposable VM. Real connection timeout remains an alpha gate.

## 0.0.7.dev1 part 1 progress validation

Install while disconnected. Run the unit suite and installation checks. Launch the live GUI, connect normally, and watch the action text and timestamped terminal stage messages; quick stages may pass too quickly to see in the GUI. The terminal should show preflight, journal preparation, startup, initial state, configuration, connection, connected-state check and inventory verification before the existing final result. Disconnect and check shutdown, routing cleanup and DNS verification progress plus clear preflight. Deny an authorization request: no root stages should follow denial and the existing denied result should appear. Confirm statistics and normal reconnect still work. Optional CLI connect/disconnect should stream the same coarse stages. Failed attempts should report rollback without pretending success; do not inject faults on the primary machine. Cancellation and switching remain unimplemented.

## Dev1 part 2 cancellation validation

Install while disconnected. Connect and click Cancel connection as soon as it becomes enabled (often during Establishing VPN connection). Expect a request message, then cancellation accepted and cleanup, or cancellation before network changes. The final result must verify cleanup or explicitly require recovery; the UI remains busy until final result. Run preflight and leak-check, confirm resolver restoration when applicable and journal absent, test normal internet, reconnect and disconnect. Repeat a few times if the connection completes before the request; a late successful connection must explicitly report cancellation was not accepted and permit normal Disconnect/recovery. Deny the initial PolicyKit prompt separately; cancel is not enabled before authorization. Check no duplicate connection or cancellation while rollback proceeds. Use a disposable VM for timeout/fault injection; no forcing process termination on the primary host. CLI cancellation and switching are not part of this revision.

## Dev1 part 3 switch validation

Install while disconnected. Connect to a known working country, then choose another allowlisted country. The Switch server button should be disabled for the known current selection, enabled for a different selection. Decline the transition warning and verify unchanged connection. Deny authorization and verify the old connection remains. Confirm the warning and authorize once; observe old cleanup, DNS verification and fresh connect stages. A successful switch should reset statistics, display the new requested location, and permit normal disconnect with clear preflight and no journal. A rejected destination may fail cleanly or require recovery; do not treat it as a successful switch. Try cancellation during switching, if practical; expect old connection retained before teardown or clean disconnected state after teardown/new rollback, or explicit recovery. Test failures in a disposable VM, not by breaking primary network. This is not a packet leak test: pause sensitive traffic during transitions. Existing connection and cancellation regressions must be checked.

## Dev1-4 GUI authorization continuity validation

Connect normally, accumulate session data, then select another country and confirm the switch warning. Leave the administrator authorization prompt open for at least 10 seconds; verify the GUI continues observing the current VPN and keeps duration/usage/location (if the dialog obscures the window, inspect them immediately after denial). Deny the request and confirm no reset, current location unchanged, and controls usable again. A local monitor diagnostic may independently confirm sampled routes and identity; it is not a packet leak test. Repeat for an authorized status/disconnect prompt denial, and verify a successful switch still clears old stats and starts a new observation. Normal disconnection and recovery behavior must remain intact. If monitor state actually becomes unknown/nonrouted, the GUI must show that condition rather than hide it. Do not test actual direct-traffic exposure on sensitive applications; fail-closed switching remains outstanding.

## Dev1-5 gated switching
The earlier ordinary switching validation is superseded by the VM-only candidate. Follow [guarded-switch-lab](guarded-switch-lab.md). The default unconfigured path must refuse switching without teardown. Run synthetic guard tests and existing regression suite; only VM packet captures and explicit recovery checks can validate the actual guard, and no alpha readiness claim is justified yet.

## 0.0.8.dev2 live GUI regression (ordinary unmarked backend only)
With the old GUI closed and backend disconnected, run the full unit suite and install the reviewed committed package. Run install-check and preflight. Do not enable the experimental switch guard on the host.
1. Launch hideme-gui --live; confirm compact layout, pinned experimental warning, known idle state, searchable fixed locations, and recovery/status in Details. Scroll only if content requires it.
2. Connect normally; observe authorization, progress, then routed indicator and requested location. Verify rates react to ordinary user traffic, session duration increases and received/sent accumulate. No fake values in idle or pending states.
3. With a connected session, authorize Check status in Details; observe stats/identity continuity. Deny a separate authorized disconnect; ensure monitoring and requested location remain intact.
4. Disconnect normally, verify stats and requested location clear, known routes/DNS cleanup and normal Internet. Reconnect and observe fresh counters; test cooperative cancellation during a new connection, if it offers a safe cancellation boundary.
5. Optionally verify experimental switching refusal on the unconfigured backend only, not guard activation. Never enable the VM-only gate on the host. Report screenshots and coarse log results; no raw identifiers or secrets. These are UX/ordinary regression checks, not packet protection validation.
