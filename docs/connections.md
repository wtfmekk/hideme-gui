# Connection workflow

Use the [installation guide](installation.md) to verify the package and capture the disconnected baseline first. Run commands from your desktop account.

1. Run `hideme-gui-preflight` and inspect the token and seven conflict checks. This command also checks for a retained switch guard journal. The `--live-check` window offers a read-only snapshot through **Run live preflight**.
2. Launch `hideme-gui --live`. Wait for passive observation to settle. If recovery is indicated, resolve it before connecting.
3. Choose a server, request **Connect** and authorize the live action. The controller checks prerequisites, starts the dedicated backend and requests the selected server. A successful request alone cannot establish a routed session.
4. Wait for the observed connection. A requested country records user intent. Local transfer counters do not establish exit location or external reachability.
5. Select **Disconnect** and authorize. Inspect the final result and compare DNS and routing with the original baseline. Disconnecting can expose ordinary traffic before any subsequent connection.

## Interrupted operations

Dismissing authorization before work starts should preserve the existing observation. An authorization or launch failure may also mean the agent is unavailable. If progress already started, wait for the result. Cancellation can require cleanup and verification. Quitting a window cannot prove either succeeded.

If the service disappears unexpectedly, expand **Details** and choose **Disconnect / recovery**. Follow the [recovery guide](https://github.com/wtfmekk/hideme-gui/blob/develop/docs/troubleshooting-and-recovery.md). Do not start a second controller operation while the first is busy.

## Changing servers

Ordinary in-session switching is disabled by default. Pause sensitive traffic, disconnect, verify cleanup and then request the new server. This sequence has an unprotected interval. The [guarded switching lab](guarded-switch-lab.md) is a separate disposable-VM experiment.

[Earlier workflow development notes](https://github.com/wtfmekk/hideme-gui/blob/574effe08f23f45a1feebaf1a082b44fccab49a43d8f430e18b85941c28740ac/docs/connections.md) describe superseded behaviour.
