# -*- coding: utf-8 -*-
"""MODI+ 모터를 이용한 자동차 노선 제어."""

import time
from typing import Tuple
import modi_plus


# 프로그램을 시작할 때 자동차는 0번 동부아파트에 있다고 가정합니다.
ROUTE = [
    "동부아파트",
    "수암시장",
    "공업탑",
    "달동현대아파트",
    "굿모닝병원",
    "롯데마트",
]

# 모든 정류장 사이의 거리는 같다고 가정합니다.
# 실제 자동차의 속도와 지도 크기에 맞게 이 두 값을 조절하세요.
LEFT_MOTOR_SPEED = -100
RIGHT_MOTOR_SPEED = 100
SECONDS_PER_STOP = 2.0
TURN_SPEED = 55
TURN_180_SECONDS = 0.8


def stop_motors(left_motor, right_motor) -> None:
    """좌우 바퀴를 모두 정지합니다."""
    left_motor.speed = 0
    right_motor.speed = 0


def move_one_stop(left_motor, right_motor, direction: int) -> None:
    """자동차를 정류장 한 구간만큼 이동합니다."""
    left_motor.speed = LEFT_MOTOR_SPEED * direction
    right_motor.speed = RIGHT_MOTOR_SPEED * direction
    time.sleep(SECONDS_PER_STOP)
    stop_motors(left_motor, right_motor)


def turn_around(left_motor, right_motor) -> None:
    """자동차를 제자리에서 180도 회전합니다."""
    print("  180도 회전 중...")
    left_motor.speed = TURN_SPEED
    right_motor.speed = TURN_SPEED
    time.sleep(TURN_180_SECONDS)
    stop_motors(left_motor, right_motor)


def drive_to(
    left_motor,
    right_motor,
    current_position: int,
    facing_direction: int,
    destination_index: int,
) -> Tuple[int, int]:
    """현재 정류장에서 선택한 목적지까지 자동차를 운행합니다."""
    departure = ROUTE[current_position]
    destination = ROUTE[destination_index]

    if destination_index == current_position:
        print(f"\n현재 {destination}에 있습니다.\n")
        return current_position, facing_direction

    route_direction = 1 if destination_index > current_position else -1
    print(f"\n[출발] {departure} → {destination}")

    # 목적지가 현재 바라보는 방향의 반대편이면 먼저 차체를 돌립니다.
    if route_direction != facing_direction:
        turn_around(left_motor, right_motor)
        facing_direction = route_direction

    for stop_index in range(
        current_position + route_direction,
        destination_index + route_direction,
        route_direction,
    ):
        # 차체가 목적지 방향을 보고 있으므로 모터는 항상 전진시킵니다.
        move_one_stop(left_motor, right_motor, direction=1)
        print(f"  {stop_index}번 정류장 도착: {ROUTE[stop_index]}")

    print(f"[운행 완료] {destination}\n")
    return destination_index, facing_direction


def print_menu() -> None:
    print("=" * 46)
    print("MODI+ 자동차 노선 제어")
    print("최초 출발지: 동부아파트 (이후 현재 위치에서 이동)")
    for stop_index, stop_name in enumerate(ROUTE[1:], start=1):
        print(f"  {stop_index}: {stop_name}")
    print("  q: 종료")
    print("=" * 46)


def main() -> None:
    print("MODI+ 모터 연결 중...")
    bundle = modi_plus.MODIPlus()

    if len(bundle.motors) < 2:
        raise RuntimeError(
            f"자동차에는 MODI+ 모터 2개가 필요합니다. 현재 {len(bundle.motors)}개 연결됨"
        )

    left_motor = bundle.motors[0]
    right_motor = bundle.motors[1]
    current_position = 0
    facing_direction = 1  # 롯데마트 방향을 바라보고 시작
    print_menu()

    try:
        while True:
            command = input("목적지 번호(1~5)를 입력하세요: ").strip().lower()

            if command == "q":
                break

            if command not in {"1", "2", "3", "4", "5"}:
                print("1~5 중 하나를 입력하세요.")
                continue

            destination_index = int(command)

            current_position, facing_direction = drive_to(
                left_motor,
                right_motor,
                current_position,
                facing_direction,
                destination_index,
            )

    except KeyboardInterrupt:
        print("\n사용자가 운행을 중단했습니다.")
    finally:
        stop_motors(left_motor, right_motor)
        print("좌우 모터를 정지하고 종료합니다.")


if __name__ == "__main__":
    main()
