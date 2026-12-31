# Firmware setup

## 1. Get the files

1. Open the farm web UI and go to **Nodes**.
2. Click **Download starter firmware**.
3. Open the CANgrow site’s **Releases** page and download the firmware zip for
   your node:
   - **Environment firmware**
   - **Plant firmware**
4. Back on the farm **Nodes** page, under **Firmware releases**, click
   **Upload release** and select the zip you just downloaded.

## 2. Put starter firmware on the node

1. Plug the node into your computer with a USB cable.
2. Wait for the `CIRCUITPY` drive to appear.
3. Unzip the starter firmware download.
4. Open the unzipped folder and run `install.py`.
   - Linux/macOS: `python3 install.py`
   - Windows: `py install.py`
5. Wait for the board to reload, then unplug it from USB.

## 3. Plug the node into the farm

1. Connect the node to the CAN bus.
2. In the farm UI, open **Nodes**.
3. Find the new node marked **Starter / Unconfigured**.
4. Optional: click **Identify** to make its LED blink.

## 4. Set up the node

1. Click **Configure node**.
2. Pick **Environment Controller** or **Plant Monitor**.
3. Pick **Active-high** or **Active-low** for the relays.
4. Tick what you wired and choose the pins.
   - Environment: light relay, heat relay, humidity relay.
   - Plant: water valve, flow meter.
   - Add a PWM output if you have one.
5. Pick a firmware release. The newest one is already selected.
6. Click **Finish and download installer**.

## 5. Put final firmware on the node

1. Plug the node into your computer with a USB cable.
2. Wait for `CIRCUITPY` to appear.
3. Unzip the installer you downloaded.
4. Open the unzipped folder and run `install.py`.
5. Wait for the board to reload, then unplug it from USB.
6. Plug the node back into the CAN bus.

The node page should now show firmware `v1.3` and **Identify** should still blink
the LED.

## 6. Link the node

- Environment node: click **Set up environment**.
- Plant node: click **Set up plant**.

## Later

- To change pins, wiring, or node type: flash **Download starter firmware**
  again, then redo the wizard and installer.
- To update firmware: upload the new release zip to the farm, flash starter
  firmware again, then redo the wizard and installer.

## If it doesn’t show up

- Make sure you used a USB **data** cable.
- Make sure the node is connected to CAN and the farm CAN service is running.
- Make sure you uploaded the firmware release to the farm.
