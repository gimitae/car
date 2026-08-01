# -*- coding: utf-8 -*-
"""PyMODI+ 0.4.2용 Windows BLE 연결 도우미."""

from bleak import BleakClient
from modi_plus import MODIPlus
from modi_plus.task.ble_task.ble_task_win import BleTask


NETWORK_UUID = "3272266"
BLE_CONNECT_TIMEOUT_SECONDS = 15


async def _connect_with_long_timeout(self, address):
    client = BleakClient(
        address,
        disconnected_callback=self.handle_disconnected,
        timeout=BLE_CONNECT_TIMEOUT_SECONDS,
    )
    await client.connect(timeout=BLE_CONNECT_TIMEOUT_SECONDS)
    return client


def connect_ble():
    """내부 2초 제한을 15초로 늘리고 지정 UUID에 연결한다."""
    setattr(BleTask, "_BleTask__connect", _connect_with_long_timeout)
    print(
        f"MODI+ BLE 연결 중... (UUID: {NETWORK_UUID}, "
        f"제한시간: {BLE_CONNECT_TIMEOUT_SECONDS}초)"
    )
    return MODIPlus(
        connection_type="ble",
        network_uuid=NETWORK_UUID,
    )
