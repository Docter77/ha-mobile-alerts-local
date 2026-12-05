# Pointing the hub at the local receiver

The integration deliberately does not write hub settings or send restart commands.
The optional `tools/hub_proxy.py` helper uses the documented local UDP interface.
Run it on a computer that can reach the hub on UDP port 8003. No extra Python
packages are required. It contacts only the explicit hub IP; there is no LAN scan.

Replace the example addresses/MAC below with your own. The examples use reserved
documentation addresses and a synthetic MAC and will not reach a real installation.

Read the current configuration:

```sh
python tools/hub_proxy.py --hub 192.0.2.10 --mac 02:00:00:00:00:01
```

Preview a proxy change, without writing:

```sh
python tools/hub_proxy.py --hub 192.0.2.10 --mac 02:00:00:00:00:01 --proxy 192.0.2.20 --port 8090
```

After the HA listener is running and the preview is correct, explicitly apply:

```sh
python tools/hub_proxy.py --hub 192.0.2.10 --mac 02:00:00:00:00:01 --proxy 192.0.2.20 --port 8090 --apply --backup hub-before.private.bin
```

The helper saves a new backup (never overwrites one), verifies that the configuration
has not changed, writes once and reads it back. DHCP, static network fields, device
name and cloud server are retained. The hub's original HTTP server remains configured;
the proxy routes its uploads to HA. Proxy readback alone does not prove that new
uploads have moved. Check real receipt in HA. If necessary, manually power-cycle the
hub at a suitable time; neither the helper nor the integration does so automatically.

Restore the old **proxy fields only**, keeping current network settings:

```sh
python tools/hub_proxy.py --hub 192.0.2.10 --mac 02:00:00:00:00:01 --restore hub-before.private.bin --apply --backup hub-before-rollback.private.bin
```

Backups contain network/device identifiers: keep them private and outside the public
repository. A proxy change must not be used to change DHCP or resolve an IP conflict.
If the hub changes IP after reboot, check its router lease and update the HA options.

The helper has synthetic packet tests. This packaged helper has not been used to
reconfigure a production hub during release preparation. Use the preview and retain
the backup. UDP/IP/MAC identity checks do not provide cryptographic authentication.
