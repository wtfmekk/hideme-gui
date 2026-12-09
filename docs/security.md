# Privilege separation (experimental)

## Boundary
The GUI remains unprivileged and offline. A separate explicit diagnostic operation can, once packaged and authorized, invoke a one-shot root helper through PolicyKit. The helper only reads GET /state on the fixed /run/hideme-dev/control.sock path; it cannot request a token, change configuration, launch a shell, change routing or connect/disconnect. The response contains only known state codes and optional numeric counters. No raw API responses, credentials or keys leave the helper.

The proposed PolicyKit action requires administrator authentication for an active local session, denies inactive/other sessions by default and does not request retained authorization. System administrator PolicyKit rules can override defaults. No GUI polling through pkexec; each request is explicit. The caller UID environment check is defense in depth, not a substitute for PolicyKit.

## Deployment gate
These files are templates, not installed by pip. Do not execute the launcher or Python modules as root from a user-writable checkout, and do not copy policy files into /usr/share until reviewed and packaged. A future reviewed system package must install the launcher as root:root 0755 at /usr/lib/hideme-gui/status-helper, policy as root:root 0644 at /usr/share/polkit-1/actions/org.hideme_gui.status.policy, and Python modules in the system interpreter's root-owned site-packages. All ancestor directories must be root-owned and not writable by unprivileged users. The launcher uses /usr/bin/python3 -I to ignore user site packages, PYTHONPATH and current directory imports. Never use an editable or user install for the privileged interpreter. Verify the actual interpreter and import paths before deployment.

The official backend must remain in a root-owned 0700 /run/hideme-dev directory. Do not grant the GUI access to its raw API. Do not bind the official service to TCP or use the default abstract socket for this older CLI.

After packaging and review, an unprivileged user can explicitly run python -m hideme_gui.diagnostics to request status. Until then it should report Service unavailable; normal mock functionality remains available.

## Tests and limitations
Offline tests cover argument rejection, invocation sanity checks, socket owner/type/permissions, fixed commands, error sanitization, schema validation and PolicyKit XML defaults. They do not prove the deployed PolicyKit policy or root import environment is safe. Verify real authorization, inactive-session denial, cancellation and package ownership on CachyOS before live use. This design does not capture native crashes, does not install or start services, and has no telemetry or automatic uploads.

Status is not proof of leak protection. Authentication and all state-changing commands are deliberately absent; they require a separate review. Upstream CLI is trusted to perform VPN operations; its own logging and behavior require separate auditing.
