# FleetWatch

A local, interactive remote-operations dashboard for monitoring a **simulated fleet of 500 machines across five facilities**. Built as a compact portfolio project demonstrating operational monitoring, incident triage, API design, and automated verification.

![FleetWatch operations dashboard](dashboard.png)

## Run locally

Requires Python 3.10 or newer. No third-party Python packages or external services are required.

```sh
python server.py
```

Open http://127.0.0.1:8765 in your browser. Stop the server with Ctrl+C. An alternate port can be selected with `--port 8766`.

## Try an incident response

1. Review the initial critical and warning incidents.
2. Acknowledge an incident to mark it as being handled.
3. Restart the affected machine and observe its recovery over three simulation ticks.
4. Inject a thermal, connectivity, or power fault in the scenario controls.
5. Filter the inventory by site or state and export a Markdown shift handoff.

Telemetry updates every two seconds. The dashboard tracks availability, reported power, temperature, connectivity, incident status, and recent events. Missing telemetry is shown as unavailable rather than zero.

## Architecture

- `fleet.py`: deterministic, seeded equipment simulation; incident lifecycle and report generation.
- `server.py`: local HTTP API, static frontend delivery, synchronized simulation updates, request validation.
- `index.html`, `style.css`, `app.js`: responsive dashboard using native browser APIs and SVG.
- `test_fleet.py`: simulation unit tests and HTTP integration tests.

The server binds to loopback only. It uses in-memory state; restarting the server resets the scenario. No real machines, mining services, or network monitoring targets are contacted. This is a demonstration, not a production-ready remote management system.

## Verification

```sh
python -m unittest -v
```

Optional JavaScript syntax check (requires Node.js):

```sh
node --check app.js
```

Tests cover initial telemetry, incident acknowledgement and recovery, duplicate suppression, fault transitions, bounded history, handoff export, HTTP routes and malformed requests.

## Design tradeoffs

The standard library backend and dependency-free frontend keep the demo easy to run and audit. Production deployment would need persistent storage, authentication, authorization, real telemetry adapters, and a secure remote-command mechanism.
