# Partial hardware list

## Farm node

- [Raspberry Pi 5 - 2 GB RAM](https://www.adafruit.com/product/6007)
- [PiCAN3 CAN Bus Board for Raspberry Pi 4 with 3A SMPS And RTC](https://copperhilltech.com/pican3-can-bus-board-for-raspberry-pi-4-with-3a-smps-and-rtc/)

## Environment node

- [Adafruit RP2040 CAN Bus Feather with MCP2515 CAN Controller - STEMMA QT](https://www.adafruit.com/product/5724)
- [Adafruit BME688 - Temperature, Humidity, Pressure and Gas Sensor - STEMMA QT](https://www.adafruit.com/product/5046)

## Plant node

- [Adafruit RP2040 CAN Bus Feather with MCP2515 CAN Controller - STEMMA QT](https://www.adafruit.com/product/5724)
- [Adafruit STEMMA Soil Sensor - I2C Capacitive Moisture Sensor - JST PH 2mm](https://www.adafruit.com/product/4026)
- [Adafruit 5648 MOSFET Driver](https://www.adafruit.com/product/5648)
- [ZAOJIAO CWX-15N motorized ball valve, 1/2" 12 V, normally closed, 2-wire auto-return (CR04)](https://www.amazon.com/dp/B07SK7FX4K)
- [Liquid Flow Meter - Plastic 1/2" NPS Threaded](https://www.adafruit.com/product/828)

## Power and bus

- Cat5e keystone jacks
- 120 ohm RJ45 terminator plug
- GX16-5 panel socket for each Plant node that uses water.

## Raspberry Pi / PiCAN Pinout (DRAFT)

| Function      | Communication | GPIO Pin | Pin on board | Hookup                  |
| ------------- | ------------- | -------- | ------------ | ----------------------- |
| Digital pulse | CAN           | GPIO13   | D13          | Water meter yellow wire |
| CAN_STANDBY   | CAN           | GPIO16   |              |                         |
| CAN_TX0_RTS   | CAN           | GPIO17   |              |                         |
| CAN_RESET     | CAN           | GPIO18   |              |                         |
| CAN_CS        | CAN           | GPIO19   |              |                         |
| CAN_INTERRUPT | CAN           | GPIO22   |              |                         |
| CAN_RX0_BF    | CAN           | GPIO23   |              |                         |
| SDA0          | I2C           | GPIO24   | D24          | Soil sensor white wire  |
| SCL0          | I2C           | GPIO25   | D25          | Soil sensor green wire  |
