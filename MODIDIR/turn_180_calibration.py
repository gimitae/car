

# -*- coding: utf-8 -*-
"""4륜 자동차의 180도 회전 시간을 수동으로 측정해 저장한다."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from modi_ble_connection import connect_ble


TURN_SPEED = 40
FRONT_LEFT_INDEX = 2
FRONT_RIGHT_INDEX = 0
REAR_LEFT_INDEX = 1
REAR_RIGHT_INDEX = 3
OUTPUT_PATH = Path(__file__).with_name("turn_180_calibration.json")


def start_turn(wheels: dict[str, object]) -> None:
    wheels["front_left"].speed = TURN_SPEED
    wheels["front_right"].speed = TURN_SPEED
    wheels["rear_left"].speed = TURN_SPEED
    wheels["rear_right"].speed = TURN_SPEED


def force_stop(wheels: dict[str, object]) -> None:
    order = ("front_right", "front_left", "rear_right", "rear_left")
    for _ in range(3):
        for name in order:
            wheels[name].speed = 0
        for name in order:
            wheels[name].stop()
        time.sleep(0.08)


def main() -> None:
    bundle = connect_ble()
    if len(bundle.motors) < 4:
        raise RuntimeError(f"모터 4개가 필요합니다. 현재 {len(bundle.motors)}개 연결됨")

    wheels = {
        "front_left": bundle.motors[FRONT_LEFT_INDEX],
        "front_right": bundle.motors[FRONT_RIGHT_INDEX],
        "rear_left": bundle.motors[REAR_LEFT_INDEX],
        "rear_right": bundle.motors[REAR_RIGHT_INDEX],
    }
    measurements: list[float] = []
    force_stop(wheels)

    print("\n회전 속도 40의 180° 시간을 측정합니다.")
    print("자동차가 실제 180°가 되는 순간 Enter를 누르세요.")
    print("Ctrl+C를 누르면 언제든 강제 정지합니다.\n")

    try:
        while True:
            answer = input("차량을 기준선에 놓고 Enter(측정 종료 q): ").strip().lower()
            if answer == "q":
                break

            input("Enter를 누르면 회전을 시작합니다: ")
            start_turn(wheels)
            # V4도 네 모터 명령을 모두 보낸 뒤 회전 대기시간을 재므로
            # 같은 시점에서 측정을 시작한다.
            started_at = time.perf_counter()
            input("실제 180°가 되는 순간 Enter: ")
            elapsed = time.perf_counter() - started_at
            force_stop(wheels)

            measurements.append(elapsed)
            print(f"측정값: {elapsed:.3f}초")
            print(f"현재 평균: {statistics.fmean(measurements):.3f}초\n")
    except KeyboardInterrupt:
        print("\n사용자가 측정을 중단했습니다.")
    finally:
        force_stop(wheels)

    if not measurements:
        print("저장할 측정값이 없습니다.")
        return

    result = {
        "turn_speed": TURN_SPEED,
        "seconds_per_180": statistics.fmean(measurements),
        "measurements": measurements,
    }
    OUTPUT_PATH.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n보정값 저장 완료: {OUTPUT_PATH}")
    print(f"V4 적용값: 180° = {result['seconds_per_180']:.3f}초")


if __name__ == "__main__":
    main()
