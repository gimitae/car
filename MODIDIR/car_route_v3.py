# -*- coding: utf-8 -*-
"""배터리와 BLE로 동작하는 MODI+ 자동차 노선 제어 V3."""

import modi_plus

import car_route_v2


NETWORK_UUID = "3272266"


def connect_ble():
    """지정된 네트워크 모듈에 Bluetooth Low Energy로 연결합니다."""
    print(f"MODI+ BLE 연결 중... (네트워크 UUID: {NETWORK_UUID})")
    return modi_plus.MODIPlus(
        connection_type="ble",
        network_uuid=NETWORK_UUID,
    )


def main() -> None:
    # V2의 지도·최단경로·모터 제어는 유지하고 연결 방식만 BLE로 교체합니다.
    car_route_v2.connect_modi = connect_ble
    car_route_v2.main()


if __name__ == "__main__":
    main()
