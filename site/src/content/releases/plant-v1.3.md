---
title: Plant firmware v1.3
node_type: plant
protocol_version: 1
build_seq: 3
release_date: "2026-12-31"
zip: /firmware/cangrow-plant-v1.3.zip
---

- Firmware now reports the separate protocol version and build sequence.
- Adds PWM output support and per-output PWM telemetry.
- Generated farm installers always replace `config.py` and `version.py`.
