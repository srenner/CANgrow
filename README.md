# CANgrow

Modular, automated indoor gardening using a CAN Bus communication network.

CANgrow consists of three main parts: A Farm, Environments, and Plants.

The Farm is the brain of the system. It runs on a Raspberry Pi with a PiCAN hat and collects data, runs schedules, and hosts a website.

The Environment is the room or tent your plants grow in. You can have more than one. Each Environment is coupled with a RP2040 microcontroller with a MCP2515 CAN controller. The microcontroller monitors temperature, humidity, and air quality. It can control relays to activate lights, heaters, and more.

And a Plant is a plant. Each Plant is coupled with a a RP2040 microcontroller with MCP2515 CAN controller, and monitors soil moisture, and soil temperature. It can activate relays that control water flow, and measure the water usage.

All of these nodes are daisy-chained on a low voltage, reliable wired CAN bus network.

![CANgrow hardware overview](doc/hardware-diagram.svg)

See [HARDWARE.md](HARDWARE.md).

## Software Stack

### Farm Node

- FastAPI
- SQLite
- Vue.js
- Message service in Python

### Environment Nodes

- CircuitPython

### Plant Nodes

- CircuitPython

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
