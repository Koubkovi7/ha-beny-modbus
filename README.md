# BENY Modbus for Home Assistant

[Český návod](README.cs.md)

Local control of single-connector BENY Smart BCP-...-L chargers through an
RS485-to-Ethernet gateway. Designed around the BCP-AT2N-L and BENY RS485 Modbus
protocol v3.8. No BENY DLB box is required. This is an independent community
integration, not an official BENY product.

**Version 0.1.8 — initial hardware validation pending.** The protocol/control
suite has 106 simulated tests. This does not validate installation in Home
Assistant or communication with a physical charger. Requires Home Assistant
Core 2026.10.0 or newer; no additional Python packages.

## Install using HACS

Repository: `https://github.com/Koubkovi7/ha-beny-modbus`

1. Open HACS, then its three-dot menu → **Custom repositories**.
2. Add `https://github.com/Koubkovi7/ha-beny-modbus`, type **Integration**.
3. Find **BENY Modbus** and download it.
4. Restart Home Assistant.
5. Open **Settings → Devices & services → Add integration → BENY Modbus**.
6. Enter your gateway connection. The setup form includes recommendations
   under each field, in English or Czech according to your HA language.
7. Keep the initial current ceiling at 6 A for the first check. Increase it
   only within the verified installation limit.

The repository is prepared for HACS custom-repository installation. It is not
listed in the default HACS catalog. HACS can install the default branch before
the first GitHub release. Published releases should use the manifest version
(for example `v0.1.1`); a tag alone is not a GitHub release.

For manual installation, copy `custom_components/beny_modbus` into your HA
configuration directory, then restart. The resulting path must be
`/config/custom_components/beny_modbus/manifest.json`.

## Gateway and setup recommendations

| Setting | Recommended starting value |
| --- | --- |
| Gateway address | Your actual IP or hostname; DHCP with a router reservation |
| Gateway operating mode | TCP Server |
| Gateway protocol conversion | Modbus TCP to RTU |
| Integration transport | Modbus TCP |
| TCP port | 502, or the actual port configured on your gateway |
| Charger Modbus address | 1, unless changed on the charger |
| RS485 baud rate | 4800 Bd |
| Serial format | 8 data bits, no parity, 1 stop bit (8N1) |
| Plug & Play | Off for remote START/STOP control |
| Integration current ceiling | Initially 6 A; configurable up to 32 A |

Serial settings must be applied in the gateway, not in HA. Port 80 usually
serves the gateway's web interface. **Modbus TCP** adds an MBAP header; a
gateway in **Modbus TCP to RTU** mode performs the conversion. **Modbus RTU
over TCP** instead carries RTU frames with CRC and is only for transparent
gateways. Selecting the wrong mode prevents valid replies.

Avoid other applications controlling the same charger. Check whether the
gateway caches registers or polls RS485 autonomously: cached replies may be
stale, and autonomous polling may keep a charger watchdog alive after HA stops.
Do not connect a BENY DLB box to the same RS485 control link.

To change IP, port or mode later, choose **Reconfigure** on the integration.
Existing entity identifiers are retained. **Configure** changes the current
ceiling and whether controls are enabled. There is no automatic discovery.

## Entities and behavior

- Charging authorization switch (START/STOP), distinct from actual charging.
- Temporary current limit, in whole amperes from 6 A to the lower of the
  integration ceiling and the permanent charger limit.
- Vehicle connected, charging, connector status and fault indicators.
- Voltage/current on each phase and session energy.
- Current offered to the vehicle and Modbus timeout, when supported by firmware.
- Diagnostic permanent limit and last successful communication (the timestamp
  entity is disabled by default to avoid recording every poll).

Session energy is not a lifetime energy counter. Setup, reconnect and HA restart
only read: they do not restore a previous START or current command. The
integration ceiling limits its own commands; changing it does not immediately
reduce charging already in progress and does not change app control.

Polling is serialized, with individual-register reads and a minimum 150 ms
spacing. A new poll is scheduled approximately every 2 seconds, subject to
communication duration. After each new TCP connection, including a retry or
reconnect, the client waits 1 second before sending its first request. Connection
establishment and the subsequent request/response each have a separate 10-second
timeout; the settling delay does not consume the response timeout. This restores
the connection delay and timeout used by the earlier client. An existing
connection is reused without adding the settling delay to each register.
A timed-out or disconnected read is retried once after a 250 ms pause,
using a new TCP connection; only the failed register is repeated. Two failed
attempts fail the update rather than publish partial or fabricated readings.
Modbus exceptions and malformed replies are not retried. Persistent failures
take longer to report; this is recovery for transient outages, not a guarantee
of communication or charger watchdog behavior. Polling never sends START/STOP. If charging is already
authorized, another START is suppressed. START attempts have a 30-second guard;
STOP does not wait for it. Changing current writes only volatile register
`0x0200`, without STOP/START. Writes use FC16 and readback; uncertain writes are
not automatically repeated. Two minutes after a new START, lack of observed
charging produces a persistent HA notification without restarting the charger.
It is not a phone push notification; the car may simply be full or scheduled.

The earlier contactor-clicking cause was not confirmed by measurement. These
measures prevent repeated software START commands, not every possible cause.
This release has no tariff automation or dynamic load balancing. The charger
watchdog is read only: stopping on loss of HA is not guaranteed or hardware tested.

## Local charging schedule

Under the BENY Modbus integration options, select **Manual** (default) or
**Schedule**. Enter any number of daily local-time windows, one per line,
for example `22:00-10:00`. Overnight windows are supported. In schedule
mode, a connected vehicle is authorized in an active window and charging
authorization is stopped outside it. Switching charging off pauses until the
next window boundary; turning it on overrides the schedule until then.
Restarting HA with a connected car does not send an automatic START until
the next boundary or a new connection. Failed polling, faults and uncertain
commands never cause repeated automatic START/STOP on each poll.
Use Z-BOX for Plug & Play mode; its Modbus register is not verified.
Set the integration to Manual before enabling Plug & Play in Z-BOX.

## Total estimated power

The **Estimated power** sensor in W calculates
`U_L1 × I_L1 + U_L2 × I_L2 + U_L3 × I_L3` from the measured voltage and current
of each phase. It uses actual phase currents, not the configured current limit;
unused phases contribute zero. Single-phase and two-phase charging are supported.
Update the integration and restart Home Assistant to add the sensor automatically.

This is an estimate of active AC input power assuming a power factor of 1
(`assumed_power_factor: 1.0`). Without that assumption, the calculation gives
the sum of phase apparent powers in VA. It does not measure power delivered to
the battery or guarantee inclusion of the wallbox's own electronics consumption.
Accurate active power requires a suitable meter or measured phase power factors.

The sensor reuses the existing snapshot without additional Modbus requests.
A failed update makes it unavailable with the other measurements; missing values
are not replaced with zero.

## First device check

1. Verify model, phase readings, connector state and faults before sending commands.
2. Confirm Plug & Play is off; initially leave the ceiling at 6 A.
3. Connect the vehicle and enable charging once. Compare authorization with
   the charging sensor and measured phase currents.
4. Check current changes within the configured limit, then STOP and verify
   the current falls. Only then add tariff automation.

Diagnostics redact the configured host/name; review logs separately before
posting them. No personal gateway addresses are included in this repository.

## Restore after losing Home Assistant

Reinstall HACS, add the repository, download the integration and enter the
gateway connection again. GitHub preserves the source, not your HA device
configuration, automations or history; keep a Home Assistant backup for those.

## Development

```sh
python tools/check_repository.py
python -m unittest discover -s tests -v
python tools/build_package.py
```

The source/install ZIP is written to `dist/` and includes the integration,
translations, docs, license and tests. It excludes the original manufacturer
spreadsheet, private files and Git metadata. The spreadsheet received from BENY
is retained separately as a development reference.

When sockets are unavailable, `python tests/run_memory.py` runs the same
protocol/control suite with in-memory streams. This does not test OS networking
or the HA runtime. A read-only probe is available from a computer on the LAN:

```sh
python tools/probe.py --host YOUR_GATEWAY_IP --port 502 --transport tcp
```

GitHub Actions run the protocol tests, package checks, hassfest and HACS
custom-repository validation. The HACS job excludes the action-only description,
topics and brands checks; these do not run during custom-repository installation.
Before submitting to the default HACS catalog, add a GitHub repository description
(for example, "Local Home Assistant control of BENY Smart EV chargers over Modbus"),
set relevant topics, provide the required branding and enable those checks.

## References

- BENY RS485 Modbus communication protocol v3.8, dated 2025-08-14.
- [Waveshare RS485 TO ETH (B)](https://www.waveshare.com/wiki/RS485_TO_ETH_%28B%29)
- [HACS custom repositories](https://www.hacs.xyz/docs/faq/custom_repositories/)
- [HACS integration layout](https://www.hacs.xyz/docs/publish/integration/)
- [Home Assistant Modbus connection delay](https://www.home-assistant.io/integrations/modbus/#configuring-modbus-communication)
- [Home Assistant config flow](https://contributors.home-assistant.io/core/integrations/config-flow/)

MIT license applies to the integration source. BENY and Waveshare names belong
to their respective owners.

## Connection error details

From 0.1.2, setup shows the failing register and a detailed reason. Opening the
gateway web page proves access to its HTTP service only, not the Modbus port.

| Detail | What to check |
| --- | --- |
| `opening TCP connection` | Reachability from HA, configured TCP server port and network isolation |
| `waiting for Modbus response` | Gateway transport mode, RS485 settings, charger power and unit address |
| `exception 0x..` | A Modbus exception reply was received; report the exception and register |
| `Invalid Modbus TCP header` / `RTU CRC mismatch` | Framing, gateway mode and response integrity |
| `Unknown charger state` / `Unsupported identity` | Report the returned values before changing control behavior |

Report the complete detail shown in the form or the `BENY setup validation
failed` log line. A failing register alone does not identify the root cause.

If timeouts move between registers on repeated setup attempts, the replies are
intermittent; this does not establish the underlying cause. If both read attempts
still fail, collect the complete error and the gateway's serial, TCP and advanced
Modbus settings. Check for another Modbus client, storage/automatic-query mode,
and RS485 connectivity before changing the charger register map.

From version 0.1.5, invalid-header errors include the actual received bytes and
expected fields. Integration debug logging also records transmitted frames (TX)
and received headers/bodies (RX). For setup failures, share the full form error.
For runtime failures, enable integration debug logging, reproduce the failure,
then disable logging to download the log. This is diagnostic instrumentation,
not a confirmed fix for connection failures. Review logs before sharing them;
they include the values read from device registers.

### Device controls for schedule (0.1.8)

Use the device's configuration entities **Charging mode** (Manual / Schedule)
and **Charging windows**. Separate daily windows with commas, e.g.
`22:00-06:00,10:00-11:00`. Set the windows before selecting Schedule.
Changes persist across restarts without reconnecting to Modbus. The
**Charging window active** binary sensor shows whether the local daily
window is currently active in Schedule mode. HA text entities hold at most
255 characters; longer lists remain configurable in the integration options.
