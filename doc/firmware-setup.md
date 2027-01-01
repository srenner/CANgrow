# Firmware setup

## 1. Get a firmware release onto the farm

1. Open the CANgrow site’s **Releases** page and download the firmware zip for
   your node type:
   - **Environment firmware**
   - **Plant firmware**
2. Open the farm web UI and go to **Nodes**.
3. Under **Firmware releases**, click **Upload release** and select the zip.

## 2. Build the node firmware

1. On **Nodes**, click **Build node firmware**.
2. Pick **Environment Controller** or **Plant Monitor**.
3. Confirm the board.
4. Relay trigger type starts at the board's default; change **Active-high** or **Active-low** if your relay module differs.
5. Tick what you wired. Pins start with the board's defaults; change them if your wiring differs.
   - Environment: light relay, heat relay, humidity relay.
   - Plant: water valve, flow meter.
   - Add a PWM output if you have one.
6. Pick a firmware release. The newest one is already selected.
7. Click **Download firmware**. It saves a zip such as
   `cangrow-env-v1.3-setup.zip`.

## 3. Flash the node from your computer

1. Plug the node into your computer with a USB cable.
2. Wait for the `CIRCUITPY` drive to appear.
3. Unzip the downloaded firmware zip.
4. Open the unzipped folder and run `install.py`.
   - Linux/macOS: `python3 install.py`
   - Windows: `py install.py`
5. Wait for the board to reload, then unplug it from USB.

## 4. Connect the node to the farm

1. Plug the node into the CAN bus.
2. In the farm UI, open **Nodes**.
3. The node appears as an Environment Controller or Plant Monitor.
4. Click **Identify** to make its LED blink and confirm which node it is.

## 5. Link the node

- Environment node: click **Set up environment**.
- Plant node: click **Set up plant**.

## Later changes

- To change pins, wiring, polarity, or node type: click **Build node firmware**,
  fill the form again, download the zip, and flash it over USB.
- The node keeps its token and farm record. Changing node type clears the old
  environment or plant link.
- To update firmware: upload the new release zip to the farm, then build and
  flash a new installer.

## If it doesn’t show up

- Make sure you used a USB **data** cable.
- Make sure the node is connected to CAN and the farm CAN service is running.
- Make sure you uploaded a firmware release for that node type.
- A node only appears after it has firmware flashed and is connected to CAN.
