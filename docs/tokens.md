# Token-only workflow

Upstream v0.9.14 requires an existing access token or username/password for its accessToken request. The installed CLI's token command tries interactive credentials when none exists. No documented anonymous initial issuance or recovery of a rejected token was found. See the exact tagged [request validation](https://github.com/eventure/hide.client.linux/blob/v0.9.14/rest/accessTokenRequest.go), [CLI](https://github.com/eventure/hide.client.linux/blob/v0.9.14/hide.me.go), and [refresh implementation](https://github.com/eventure/hide.client.linux/blob/v0.9.14/connection/connection.go). Free service does not necessarily mean this particular CLI supports anonymous provisioning.

After reviewing, building and installing the development package:

- Run `hideme-gui-token check` as a normal user. Approve or cancel the separate PolicyKit prompt. Only coarse file readiness is returned. A well-formed token is NOT proof of server acceptance.
- With the protected development service idle (clean), run `hideme-gui-token refresh` as a normal user to explicitly attempt renewal. The official CLI uses the old token, the fixed free.hideservers.net host, its CA and certificate pinning. No account fields, fabricated tokens or third-party services. If the server returns 401, the old file is preserved and the operation stops; timeout is not treated as invalidity.
- Refresh is a real server request that may rotate an access token. The GUI never receives it. The old token is staged privately; only an upstream success marker and well-formed returned file permit atomic replacement. The helper serializes refresh attempts with live controller operations; do not concurrently modify tokens or operate the upstream service via another root tool. A service that already cached a token may need restarting before use. No raw logs or tokens are emitted by the helper.
- Missing, malformed or unsafe files are not overwritten or created. A token must be provided by an officially supported provisioning method outside the GUI.
- The file must be owned by root, have mode 0600 or 0400, be a regular single-link file with trusted parent directories, and contain bounded nonempty base64. No automatic permission repair.

## Coordination since 0.0.10.dev2

An explicit refresh takes the same nonblocking operation lock as authorized live commands before inspecting either service. The helper holds it until the staged renewal and any replacement are complete. A competing operation returns busy. Wait for the original operation to finish and check its result before retrying. The read-only token check does not renew or take the lock.

The dedicated live service must be loaded, inactive and dead with no main process. Pending recovery, DNS or switch guard records block renewal. The separate protected development socket must still report clean. A missing or uncertain service blocks the request. Do not remove recovery records manually. Use the authorized recovery workflow when required.

The lock coordinates only cooperating helpers of this version. It cannot exclude external root tools, direct service changes or older helpers. Do not use real refresh to test contention. Offline tests exercise the locking paths with temporary files and simulated services.
