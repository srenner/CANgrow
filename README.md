# CANgrow

Modular, automated indoor gardening using a CAN Bus communication network.

CANgrow consists of three main parts: A `Farm`, `Environments`, and `Plants`. All of these nodes are daisy-chained on a low voltage, reliable wired CAN bus network.


## Farm

The `Farm` is the brain of the system. It runs on a Raspberry Pi with a PiCAN hat and collects data, runs schedules, and hosts a website.

## Environment(s)

The `Environment` is the room or tent your plants grow in. Each Environment is coupled with a CAN bus enabled microcontroller. The microcontroller monitors temperature, humidity, and air quality. It can control relays to activate lights, heaters, and more.

## Plants

The `Plant` nodes live alongside your real life plants. Each `Plant` is coupled with a CAN bus enabled microcontroller. The microcontroller monitors soil moisture and temperature. It can control a 12v water valve and measure the water usage.

---

![CANgrow hardware overview](doc/hardware-diagram.svg)

See [HARDWARE.md](HARDWARE.md).

---

## Software Stack

The Raspberry Pi `Farm` node uses FastAPI, Vuejs, SQLite, Mosquitto.

The microcontroller nodes' firmware is written with CircuitPython. See the
[firmware setup guide](doc/firmware-setup.md) for provisioning a node.

## Generative AI Coding

- See AGENTS.md. Human contributors are expected to fully understand their code.

## Generative AI Assets

- Claude Sonnet 4.5
  - 3D print designs in the [3dprint/ai_generated](3dprint/ai_generated/) folder
- Deepseek V 4.1 Flash
  - SVG images in the Vuejs assets/ai folder
  - Hardware diagram (inline SVG) in the Astro site
  - Simplified hardware diagram (SVG) in `doc/`
  - Favicon (SVG and ICO) in the Vuejs public folder
  - Favicon (SVG) in the Astro site public folder
