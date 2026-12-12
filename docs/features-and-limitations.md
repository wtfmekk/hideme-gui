# Features and alpha limits

The target is CachyOS and Arch Linux with Python, PySide6 and hide-client 0.9.14. This describes development build `0.0.10.dev3-1`. See the [changelog](../CHANGELOG.md) for the progression.

## Available by 0.0.7.dev0

| Feature | What you can establish | Limit |
|---|---|---|
| Offline simulator | Exercise connection, cancellation and failure scenarios | No real VPN protection |
| Token checks and renewal | Inspect the provisioned file and request renewal explicitly | Cannot create an account or prove validity from file metadata |
| Live preflight | Check local readiness and conflicting state before connecting | A snapshot can become stale |
| Live controller | Request an allowed server and observe the managed service and routing | Other VPNs and overlapping policy routing can conflict |
| Passive statistics | Observe upload, download, elapsed time and transferred bytes | Interface observations can start mid-session and reset. No billing or speed-test accuracy guarantee |
| Requested location | See the request associated with a recognised session | Exit country is unverified |
| `hideme-gui-leak-check` | Inspect route samples, hold indicators and resolver paths | No external traffic test |
| Recovery | Reconcile eligible managed leftovers and restore matching resolver contents | Requires sufficient same-boot evidence |

## Later changes and remaining release limits

| Area | Current behaviour | Alpha constraint |
|---|---|---|
| Dashboard and tray | Progress, cancellation, copyable diagnostics, hidden operation, notifications and authorized disconnect on tray quit | Desktop tray, notifications and PolicyKit agent availability vary |
| Preferences | Remember server, launch on login and control tray behaviour | Starting the controller does not connect automatically |
| Unexpected loss | Recovery warning persists in the running dashboard until successful cleanup | Restarting the GUI can lose that warning while private records remain |
| Switching | Ordinary switching disabled by default | Disconnecting first creates an unprotected interval. Guarded switching remains a VM experiment |
| `hideme-gui-live test-hold` | Authorized deliberate tunnel interruption | Can block connectivity. No automatic VM check |
| Portability and assurance | Arch package and local checks | Other distributions, external leak behaviour and continuous protection remain unvalidated |

See [recovery](troubleshooting-and-recovery.md) before experimenting and [validation](validation.md) for outstanding checks.
