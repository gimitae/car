# -*- coding: utf-8 -*-
"""MODI+ BLE 좌/우 모터 명령 순서에 따른 회전 오차 진단 도구.

차량을 바닥의 같은 시작 위치에 놓고 각 시험 뒤 실제 회전각을 입력한다.
시험 결과는 CSV로 저장되어 명령 순서별 평균 편향과 변동을 비교할 수 있다.
"""

from __future__ import annotations

import csv
import statistics
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import modi_plus


NETWORK_UUID = "3272266"
TURN_SPEED = 55
TURN_SECONDS = 0.8
REPEATS_PER_PATTERN = 3
SETTLE_SECONDS = 0.5
OUTPUT_CSV = Path(__file__).with_name("motor_turn_diagnostic_results.csv")


@dataclass(frozen=True)
class Pattern:
    name: str
    start_first: str
    stop_first: str


PATTERNS = (
    Pattern("시작 L→R / 정지 L→R", "L", "L"),
    Pattern("시작 R→L / 정지 R→L", "R", "R"),
    Pattern("시작 L→R / 정지 R→L", "L", "R"),
    Pattern("시작 R→L / 정지 L→R", "R", "L"),
)


def command_pair(left_motor, right_motor, left_speed: int, right_speed: int,
                 first: str) -> tuple[float, float, float]:
    """두 명령을 지정된 순서로 보내고 각 setter 소요 시간을 반환한다."""
    pair = {
        "L": (left_motor, left_speed),
        "R": (right_motor, right_speed),
    }
    second = "R" if first == "L" else "L"

    started = time.perf_counter()
    pair[first][0].speed = pair[first][1]
    first_done = time.perf_counter()
    pair[second][0].speed = pair[second][1]
    second_done = time.perf_counter()
    return first_done - started, second_done - first_done, second_done - started


def emergency_stop(left_motor, right_motor) -> None:
    """예외 발생 시 양쪽 모터에 정지 명령을 여러 번 보낸다."""
    for first in ("L", "R"):
        try:
            command_pair(left_motor, right_motor, 0, 0, first)
        except Exception as error:
            print(f"정지 명령 오류: {error}")


def read_angle() -> float | None:
    while True:
        value = input(
            "실제 회전각을 입력하세요(도, 시계방향 + / 반시계방향 -). "
            "측정 실패는 s: "
        ).strip().lower()
        if value == "s":
            return None
        try:
            return float(value)
        except ValueError:
            print("숫자 또는 s를 입력하세요. 예: 176.5")


def save_row(row: dict[str, object]) -> None:
    new_file = not OUTPUT_CSV.exists()
    with OUTPUT_CSV.open("a", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def print_summary(results: dict[str, list[float]]) -> None:
    print("\n========== 결과 요약 ==========")
    for name, angles in results.items():
        if not angles:
            print(f"{name}: 유효한 측정값 없음")
            continue
        mean = statistics.fmean(angles)
        spread = max(angles) - min(angles)
        stdev = statistics.stdev(angles) if len(angles) >= 2 else 0.0
        print(
            f"{name}: 평균 {mean:.1f}°, 표준편차 {stdev:.1f}°, "
            f"범위 {spread:.1f}° ({len(angles)}회)"
        )

    print("\n판정 방법:")
    print("- 명령 순서를 뒤집었을 때 평균 편향도 반대로 바뀌면 BLE 순차 전송 영향이 큽니다.")
    print("- 모든 조합의 평균은 비슷하지만 표준편차가 크면 미끄러짐/전압/시간 제어 영향이 큽니다.")
    print(f"- 원본 기록: {OUTPUT_CSV}")


def main() -> None:
    print("MODI+ 회전 명령 순서 진단")
    print(f"BLE UUID={NETWORK_UUID}, 속도={TURN_SPEED}, 구동시간={TURN_SECONDS}초")
    print("차량 주변을 비우고, 각 시험 전에 같은 위치와 방향으로 직접 맞춰 주세요.")
    input("준비되면 Enter를 누르세요. Ctrl+C는 언제든 긴급 종료합니다. ")

    print("MODI+ BLE 연결 중...")
    bundle = modi_plus.MODIPlus(
        connection_type="ble",
        network_uuid=NETWORK_UUID,
    )
    if len(bundle.motors) < 2:
        raise RuntimeError(f"모터가 2개 필요합니다. 현재 연결: {len(bundle.motors)}개")

    left_motor = bundle.motors[0]
    right_motor = bundle.motors[1]
    results = {pattern.name: [] for pattern in PATTERNS}

    try:
        emergency_stop(left_motor, right_motor)
        for repeat in range(1, REPEATS_PER_PATTERN + 1):
            for pattern in PATTERNS:
                print(f"\n[{repeat}/{REPEATS_PER_PATTERN}] {pattern.name}")
                answer = input("차량을 원점에 놓은 뒤 Enter(건너뛰기 s, 종료 q): ").strip().lower()
                if answer == "q":
                    print_summary(results)
                    return
                if answer == "s":
                    continue

                start_a, start_b, start_total = command_pair(
                    left_motor, right_motor, TURN_SPEED, TURN_SPEED,
                    pattern.start_first,
                )
                time.sleep(TURN_SECONDS)
                stop_a, stop_b, stop_total = command_pair(
                    left_motor, right_motor, 0, 0, pattern.stop_first,
                )
                time.sleep(SETTLE_SECONDS)

                angle = read_angle()
                if angle is not None:
                    results[pattern.name].append(angle)

                save_row({
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "repeat": repeat,
                    "pattern": pattern.name,
                    "start_first": pattern.start_first,
                    "stop_first": pattern.stop_first,
                    "turn_speed": TURN_SPEED,
                    "turn_seconds": TURN_SECONDS,
                    "start_first_setter_ms": round(start_a * 1000, 3),
                    "start_second_setter_ms": round(start_b * 1000, 3),
                    "start_total_ms": round(start_total * 1000, 3),
                    "stop_first_setter_ms": round(stop_a * 1000, 3),
                    "stop_second_setter_ms": round(stop_b * 1000, 3),
                    "stop_total_ms": round(stop_total * 1000, 3),
                    "measured_angle_deg": "" if angle is None else angle,
                })
                print(
                    f"코드에서 관측한 setter 시간: 시작 {start_total * 1000:.1f}ms, "
                    f"정지 {stop_total * 1000:.1f}ms"
                )
    except KeyboardInterrupt:
        print("\n사용자 긴급 종료")
    finally:
        emergency_stop(left_motor, right_motor)
        print_summary(results)


if __name__ == "__main__":
    main()
