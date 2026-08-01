# -*- coding: utf-8 -*-
"""BLE 연결 상태에서 WASD로 좌우 MODI+ 모터를 시험합니다."""

import msvcrt
import time

import modi_plus


NETWORK_UUID = "3272266"

LEFT_FORWARD_SPEED = 100
RIGHT_FORWARD_SPEED = -100
TURN_SPEED = 55

# 키를 한 번 눌렀을 때 움직이는 시간입니다. 길면 값을 줄이세요.
DRIVE_PULSE_SECONDS = 0.25
TURN_PULSE_SECONDS = 0.15


def stop_motors(left_motor, right_motor) -> None:
    left_motor.speed = 0
    right_motor.speed = 0


def pulse(left_motor, right_motor, left_speed: int, right_speed: int, duration: float) -> None:
    left_motor.speed = left_speed
    right_motor.speed = right_speed
    time.sleep(duration)
    stop_motors(left_motor, right_motor)


def print_controls() -> None:
    print("=" * 42)
    print("MODI+ 자동차 WASD 디버깅")
    print("  W: 전진")
    print("  S: 후진")
    print("  A: 왼쪽 제자리 회전")
    print("  D: 오른쪽 제자리 회전")
    print("  Space: 즉시 정지")
    print("  Q: 모터 정지 후 종료")
    print("키를 누르고 있으면 짧은 동작이 반복됩니다.")
    print("=" * 42)


def main() -> None:
    print(f"MODI+ BLE 연결 중... (UUID: {NETWORK_UUID})")
    bundle = modi_plus.MODIPlus(
        connection_type="ble",
        network_uuid=NETWORK_UUID,
    )

    if len(bundle.motors) < 2:
        raise RuntimeError(
            f"자동차에는 모터 2개가 필요합니다. 현재 {len(bundle.motors)}개 연결됨"
        )

    left_motor = bundle.motors[0]
    right_motor = bundle.motors[1]
    stop_motors(left_motor, right_motor)
    print_controls()

    try:
        while True:
            key = msvcrt.getwch().lower()

            if key == "w":
                print("전진")
                pulse(
                    left_motor,
                    right_motor,
                    LEFT_FORWARD_SPEED,
                    RIGHT_FORWARD_SPEED,
                    DRIVE_PULSE_SECONDS,
                )
            elif key == "s":
                print("후진")
                pulse(
                    left_motor,
                    right_motor,
                    -LEFT_FORWARD_SPEED,
                    -RIGHT_FORWARD_SPEED,
                    DRIVE_PULSE_SECONDS,
                )
            elif key == "a":
                print("왼쪽 회전")
                pulse(
                    left_motor,
                    right_motor,
                    -TURN_SPEED,
                    -TURN_SPEED,
                    TURN_PULSE_SECONDS,
                )
            elif key == "d":
                print("오른쪽 회전")
                pulse(
                    left_motor,
                    right_motor,
                    TURN_SPEED,
                    TURN_SPEED,
                    TURN_PULSE_SECONDS,
                )
            elif key == " ":
                stop_motors(left_motor, right_motor)
                print("정지")
            elif key == "q":
                break

    except KeyboardInterrupt:
        print("\n사용자가 중단했습니다.")
    finally:
        stop_motors(left_motor, right_motor)
        print("좌우 모터를 정지하고 종료합니다.")


if __name__ == "__main__":
    main()
