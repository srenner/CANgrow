import can
import time
import os
import queue
import logging
from threading import Thread
import requests
import datetime
import random

# setup gpio pins, etc

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

test_mode: bool = True

def can_rx_task():
    previous_temp = 22.5
    previous_humidity = 50.0
    while True:
        if not test_mode:
            time.sleep(1)
            continue

        current_temp = previous_temp + random.uniform(-0.01, 0.01)
        current_humidity = previous_humidity + random.uniform(-0.01, 0.01)
        payload: dict[str, str | int | float | bool] = {
                "environment_id": 1,
                "environment_profile_id": 1,
                "light_status": True,
                "heat_status": False,
                "temperature": current_temp,
                "humidity": current_humidity,
                "gas": 0
        }
        try:
            response = requests.post('http://localhost:8000/live/environment-history', json=payload, timeout=5)
            logger.info("%s %s", response.text, datetime.datetime.now())
        except requests.RequestException:
            logger.warning("Failed to post mock environment reading", exc_info=True)
        previous_temp = current_temp
        previous_humidity = current_humidity
        time.sleep(.2)

def can_tx_task():
    while True:
        # check for 
        time.sleep(1)

q = queue.Queue()
rx = Thread(target = can_rx_task)  
rx.start()
tx = Thread(target = can_tx_task)
tx.start()

while True:
    time.sleep(1)
