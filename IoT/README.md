# ShiftLoad IoT node

ESP32 firmware (C++, Arduino framework, PlatformIO) for the load-planning stand. It runs in the
Wokwi simulator in VS Code: the meters are simulated, the business logic is the same as on the
real board.

## What the node does

- measures every load channel (one INA219-class meter per channel) and the common bus every 500 ms,
  plus illuminance (simulated generation) and the charge of the external storage (read-only);
- follows the accepted schedule from `GET /nodes/self/schedule`, keeps it in flash and keeps
  following it offline; outside slots and after expiry each load goes to its safe state;
- enforces local limits without the server (channel overcurrent, node overcurrent, undervoltage);
- verifies every switching action by the channel meter (`switch_verified` / `switch_failed`);
- stores one-minute telemetry and events in a LittleFS log (72 h) and uploads them in batches
  (`POST /telemetry`, `POST /nodes/self/events`); a record leaves the log only after a 2xx.

## Simulated stand (diagram.json)

The simulator models one household at real scale: 230 V grid, 16 A input breaker, appliances of
hundreds to thousands of watts, 3 kW PV, 5 kWh storage. Physically the node only drives 3.3 V
relay indicators (the LEDs), so nothing runs at mains voltage.

| Part | Pin | Meaning |
|---|---|---|
| 4 LEDs | 25, 26, 27, 14 | relay indicators of appliance channels CH0..CH3 |
| photoresistor module | 34 | light; generation = lux / 100 000 * `pv` W |
| potentiometer | 35 | grid voltage 160..250 V, starts at ~230 V (turn down to trip undervoltage) |
| red button | 32 | toggles an overload on CH0 (channel overcurrent) |

Channel current = declared power / line voltage (RMS, power factor 1); the line voltage drops on
the 0.4 Ohm impedance of the house connection. CLI commands `sim fault`, `sim stuck`, `sim soc`
inject faults.

## Run

1. Install the VS Code extensions **PlatformIO IDE** and **Wokwi Simulator** (free licence).
2. Start the backend (`docker compose up` in the repository root).
3. Register a node and its loads through Swagger (`POST /nodes` returns the `api_key`).
4. Build: `pio run` in this folder (or the PlatformIO "Build" button).
5. F1 -> **Wokwi: Start Simulator**. In the serial terminal:

   ```
   set key <api_key>
   status
   ```

   The default server is `http://host.wokwi.internal:8000/api/v1` (the backend on this machine,
   reached through the Wokwi gateway). To preset the key, copy `include/local_config.example.h`
   to `include/local_config.h`.

## CLI

`help`, `status`, `channels`, `config`, `set <setting> <value>`, `wifi <ssid> [password]`,
`power <normal|eco>`, `sync`, `log`, `monitor <on|off>`, `sim fault|stuck <ch|off>`,
`sim soc <pct>`, `fw`, `reboot`, `factory-reset`.
