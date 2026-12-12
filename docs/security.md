# Privilege separation (experimental)

The GUI is unprivileged and offline. A separate explicit diagnostic operation invokes a one-shot root helper through PolicyKit. It only reads GET /state on the fixed /run/hideme-dev/control.sock path; it cannot request tokens, change configuration, launch a shell, change routing or connect/disconnect. Responses contain only known state codes and optional numeric counters.

The PolicyKit action requests administrator authentication for active local sessions, denies inactive/other sessions by default and does not retain authorization. Local administrator rules may override these defaults. The caller UID environment check is defense in depth, not independent proof of authorization. Never poll through pkexec.

## Installation boundary

The Arch development package installs the launcher and policy into root-owned system paths. The private root-side modules are separate from GUI modules in /usr/lib/hideme-gui/private. The launcher uses /usr/bin/python3 -IS (isolated mode, no site initialization), checks ownership, type and write permissions of the private import path and expected module files, and adds only that fixed directory to the interpreter's trusted standard-library paths. It does not import the GUI or PySide6. This assumes a trusted system Python installation and trusted root-controlled system directories. Never run root code from the checkout or use editable/user installs for privileged components.

The official backend must remain in a root-owned 0700 /run/hideme-dev directory. Never expose its raw API to the GUI, bind it to TCP or use the older CLI's default abstract socket. The package does not install, enable or start an upstream VPN service and does not change network settings.

## Verification

See [installation](installation.md) for the manual authorization checks. Offline tests do not prove installed file integrity, PolicyKit authorization, or leak protection. Verify package contents and ownership, real authorization and cancellation, inactive session behavior and the installed upstream API before enabling any write operation. A successful service status is not proof of VPN protection.

No analytics, tracking, telemetry or automatic crash uploads. Local crash reporting remains confined to the unprivileged GUI. The upstream CLI and operating system may log independently.

## Token-only authentication scope

Use the upstream client's existing access-token file at /etc/hide.me/accessToken.txt. Do not implement username/password login, registration, or credential-based token generation in the current project. Future token readiness checks must return only coarse status, not token bytes, hashes or identifiers. Check ownership, file type and permissions before use; reject unsafe paths rather than silently changing them. A separately authorized optional token import can be considered after review; it must not expose the token in arguments, logs, crash reports, or status responses. Token presence does not prove validity. Account-free provisioning and free-tier acceptance in hide-client 0.9.14 remain unverified.

## Separate token renewal action

The token helper is separately authorized, accepts only check or refresh, uses the same isolated root-owned private module path and never forwards arbitrary configuration. It uses the official installed CLI for TLS and pinning, a private staged copy of the existing token, and atomic replacement on confirmed renewal. It never uses username/password or invents tokens. See [tokens](tokens.md). Explicit refresh requires a stopped live unit, no pending recovery records and a clean development backend. It shares the controller lock with live operations. External root tools are outside the lock. Upstream logging and server acceptance remain to be verified.

## Offline connection controller

v0.0.6 adds an unprivileged in-memory simulator only. No new root-side modules, privileged policy or live mutation commands. See [connections](connections.md) for the upstream contract and live deployment gates.

## Read-only live preflight (0.0.6.dev2)

A separate fixed-path PolicyKit action uses the same isolated launcher and active administrator authorization. It runs only fixed read-only local pgrep, systemctl list-units and numeric ip JSON queries with a minimal environment, no shell and bounded timeouts. The root helper checks token readiness without returning token contents. Output is limited to coarse clear/conflict/unknown checks and token readiness. There is no automatic route repair, backend start, configuration mutation or polling. This is a point-in-time diagnostic, not an authorization or leak-test result. Validate on target before using results in a mutation gate.

## Experimental live control (0.0.6.dev3)

The dedicated live helper is installed root-owned, isolated and separately authorized for active local administrators. It accepts only fixed status/disconnect and connect with an allowlisted free-server ID. It never accepts arbitrary systemd units, socket paths, URLs, configuration, credentials or shell commands. The dedicated systemd service has Restart=no and no boot enablement, a private runtime directory and no raw upstream logging to the journal. This is an experimental review boundary, not an independent security audit. The lock excludes cooperating live-helper calls and explicit token refresh; other root tools can race. Forced shutdown or external route changes may leave residue. GUI state is a snapshot, not continuous monitoring. No automatic leak checks or telemetry.

## Dev4 local observations

The new monitor runs as the normal user and reads only fixed local systemd/ip/sysfs data, returns coarse state and optional counters, and never accesses the privileged socket. The root helper retains existing PolicyKit authorization and operation locking. It stores a root-only, runtime-only resolver content fingerprint, never raw DNS contents or fingerprints in replies/logs. It will not restore or overwrite resolver settings. Failure to reconcile blocks new connection attempts; external root tools remain outside the lock. No guarantee of kill-switch behavior or complete leak detection is made.

## Dev5 test boundary

The additional read-only leak-check command accepts no arguments and returns coarse route classifications for fixed destinations, hold-rule presence and configured resolver routing without raw identifiers or external network traffic. The existing separately authorized live helper accepts the exact test-hold action with no arguments, only for its own active connected service and pending DNS baseline. It calls the fixed upstream disconnect endpoint and verifies routed state; it never grants raw API access or enables arbitrary inputs. This intentionally interrupts the tunnel and may block internet. It is a lab-only terminal action, not an automatic or GUI feature. Explicit disconnect/recovery remains necessary. No new privilege policy, automatic DNS repair, route flushing or external probes. See [validation](validation.md).

## Dev6 recovery boundary

Explicit Disconnect/recovery can now perform targeted mutations only after the dedicated unit stops, competing hide.me processes and official units are absent, and a root-only confirmed same-boot journal matches current known resources. No arbitrary paths/commands are accepted. The journal stores local resolver contents and route inventory in mode 0600 in the root-only operation directory; no logging or export, no telemetry. Normal cleanup clears the journal. Resolver writes require a matching original fingerprint, unchanged connected contents, trusted parent directories and original file identity. External root tools are outside our lock; no absolute ownership or race-free guarantee. See connections for conservative refusal cases and VM-first testing.

## Guarded switching lab (dev1-5)
Default server switching is blocked pending validation. The VM-only candidate uses a fixed root-controlled nftables table and same-boot ownership marker, optional marked upstream transport, and explicit recovery. No arbitrary firewall input or ruleset flush. A transport mark is not a process identity; privileged marking, foreign mark assignment, other namespaces, raw link-layer traffic and external firewall changes are outside this prototype's scope. No verified continuous protection claim. See [guarded-switch-lab](guarded-switch-lab.md).

## 0.0.10.dev1 observation limits
Read-only status does not release existing recovery warnings. Local idle observations cannot establish whether private recovery records are pending. An active experimental guard marker qualifies routed observations and requires separate authorized inspection. Empty policy-rule inventories are inconclusive in both passive monitoring and privileged preflight. An empty route list alone remains valid. These checks do not establish leak protection.
