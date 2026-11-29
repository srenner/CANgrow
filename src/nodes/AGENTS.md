# AGENTS.md — Node firmware

Inherits `../../AGENTS.md`.

## Scope

CircuitPython firmware for Environment, Plant, and camera nodes. **Work here only
when explicitly requested.**

## Hardware

- Environment and Plant nodes: RP2040 + MCP2515 CAN controller.
- Environment: BME688 sensor, relays for lights and heat.
- Plant: capacitive soil sensor, water valve, flow meter.
- The pinout in `README.md` is the source of truth. Do not change pinouts,
  wiring assumptions, or board targets without approval.

## Safety rules

- Default to fail-safe: water valve closed, heaters bounded, lights within a
  schedule.
- Never leave a valve energized indefinitely.
- Do not provide mains-wiring instructions. Treat relay and power work as
  hardware-review territory.
- Call out anything not tested on real hardware.

## CAN

There is no implemented CAN protocol yet. Before inventing frames or IDs,
coordinate with the Farm API and service guides. Keep node payloads aligned with
the shared models.

## Style

- Keep the main loop non-blocking; avoid long `time.sleep()` calls.
- Separate sensor reads and relay control into testable functions.
- Use `board`/`digitalio`/`busio` imports in hardware paths and keep them behind
  small adapters so logic can be exercised without a device.
