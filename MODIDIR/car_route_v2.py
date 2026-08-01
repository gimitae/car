# -*- coding: utf-8 -*-
"""좌표 기반 지도에 맞춰 회전각과 이동거리를 계산하는 MODI+ 자동차 V2."""

import argparse
import heapq
import json
import math
import time
from pathlib import Path
from typing import Dict, List, Tuple

import modi_plus

from png_map_builder import build_map_from_png


DEFAULT_MAP_PATH = Path(__file__).resolve().parent / "model_driving_route.json"

# 직진 모터 설정. 좌우 모터가 마주 보며 장착된 자동차 기준입니다.
LEFT_FORWARD_SPEED = -100
RIGHT_FORWARD_SPEED = 100

# 회전 설정: 이 시간 동안 회전했을 때 차체가 180도 돌아야 합니다.
TURN_SPEED = 55
SECONDS_PER_180_DEGREES = 1.0

# 지도 좌표 거리와 실제 이동시간의 비율입니다.
# 예: 100이면 지도상 거리 100을 이동하는 데 1초가 걸립니다.
MAP_UNITS_PER_SECOND = 300.0

# 회전 방향이 반대로 작동하면 -1로 변경합니다.
TURN_DIRECTION_SIGN = 1

# 출발 반응 보정과 정지 보정을 따로 설정합니다.
# BLE 명령은 순차 전송됩니다. 관측상 오른쪽 모터가 약 0.01초
# 빠르게 반응하므로 출발은 왼쪽부터, 정지는 오른쪽부터 명령합니다.
# PyMODI+ setter 자체의 약 0.01초 간격 외에 더 줄 간격입니다.
START_EXTRA_GAP_SECONDS = 0.0
STOP_EXTRA_GAP_SECONDS = 0.0


def load_map(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as map_file:
        route_map = json.load(map_file)

    required = {"start", "initial_heading", "destinations", "nodes", "roads"}
    missing = required.difference(route_map)
    if missing:
        raise ValueError(f"지도에 필요한 항목이 없습니다: {sorted(missing)}")

    nodes = route_map["nodes"]
    for node_id, node in nodes.items():
        for field in ("name", "x", "y"):
            if field not in node:
                raise ValueError(f"{node_id} 정류장에 {field} 값이 없습니다.")

    if route_map["start"] not in nodes:
        raise ValueError("start에 지정한 정류장이 nodes에 없습니다.")

    # 이전에 생성한 지도도 0번으로 출발지를 선택할 수 있게 보정합니다.
    route_map["destinations"]["0"] = route_map["start"]

    for first, second in route_map["roads"]:
        if first not in nodes or second not in nodes:
            raise ValueError(f"존재하지 않는 정류장을 연결한 길: {first}, {second}")

    return route_map


def distance_between(nodes: dict, first: str, second: str) -> float:
    dx = nodes[second]["x"] - nodes[first]["x"]
    dy = nodes[second]["y"] - nodes[first]["y"]
    return math.hypot(dx, dy)


def build_graph(route_map: dict) -> Dict[str, List[Tuple[str, float]]]:
    nodes = route_map["nodes"]
    graph = {node_id: [] for node_id in nodes}

    # 수요응답형 버스이므로 모든 정류장을 서로 직접 연결합니다.
    node_ids = list(nodes)
    for first_index, first in enumerate(node_ids):
        for second in node_ids[first_index + 1:]:
            distance = distance_between(nodes, first, second)
            graph[first].append((second, distance))
            graph[second].append((first, distance))

    return graph


def shortest_path(
    graph: Dict[str, List[Tuple[str, float]]], start: str, destination: str
) -> List[str]:
    queue = [(0.0, start, [start])]
    best_distance = {start: 0.0}

    while queue:
        distance, current, path = heapq.heappop(queue)
        if current == destination:
            return path
        if distance > best_distance.get(current, float("inf")):
            continue

        for neighbor, road_distance in graph[current]:
            next_distance = distance + road_distance
            if next_distance < best_distance.get(neighbor, float("inf")):
                best_distance[neighbor] = next_distance
                heapq.heappush(
                    queue, (next_distance, neighbor, path + [neighbor])
                )

    raise ValueError(f"{start}에서 {destination}까지 연결된 길이 없습니다.")


def normalize_angle(angle: float) -> float:
    """각도를 -180도 초과, 180도 이하 범위로 정리합니다."""
    return (angle + 180.0) % 360.0 - 180.0


def road_heading(nodes: dict, start: str, end: str) -> float:
    """화면 오른쪽을 0도로 하여 다음 길의 각도를 계산합니다."""
    dx = nodes[end]["x"] - nodes[start]["x"]
    dy = nodes[end]["y"] - nodes[start]["y"]
    return math.degrees(math.atan2(dy, dx))


def send_motor_commands(
    left_motor, right_motor, left_speed: int, right_speed: int,
    left_delay: float, right_delay: float,
) -> None:
    """좌우 모터에 각각 지정된 지연시간으로 명령을 보냅니다."""
    if left_delay <= right_delay:
        time.sleep(left_delay)
        left_motor.speed = left_speed
        time.sleep(right_delay - left_delay)
        right_motor.speed = right_speed
    else:
        time.sleep(right_delay)
        right_motor.speed = right_speed
        time.sleep(left_delay - right_delay)
        left_motor.speed = left_speed


def set_motor_speeds(left_motor, right_motor, left_speed: int, right_speed: int) -> None:
    """오른쪽의 빠른 반응을 상쇄하도록 왼쪽부터 출발시킵니다."""
    left_motor.speed = left_speed
    time.sleep(START_EXTRA_GAP_SECONDS)
    right_motor.speed = right_speed


def stop_motors(left_motor, right_motor) -> None:
    """오른쪽 모터부터 정지 명령을 보내 종료 시 틀어짐을 줄입니다."""
    right_motor.stop()
    time.sleep(STOP_EXTRA_GAP_SECONDS)
    left_motor.stop()


def rotate_car(left_motor, right_motor, angle: float) -> None:
    """필요한 각도만큼 제자리 회전합니다."""
    angle = normalize_angle(angle)
    if abs(angle) < 1.0:
        return

    direction = 1 if angle > 0 else -1
    motor_direction = direction * TURN_DIRECTION_SIGN
    duration = abs(angle) / 180.0 * SECONDS_PER_180_DEGREES

    print(f"  회전: {angle:+.1f}도 ({duration:.2f}초)")
    set_motor_speeds(
        left_motor,
        right_motor,
        TURN_SPEED * motor_direction,
        TURN_SPEED * motor_direction,
    )
    time.sleep(duration)
    stop_motors(left_motor, right_motor)


def drive_distance(left_motor, right_motor, distance: float) -> None:
    """지도상 거리로부터 시간을 계산해 직진합니다."""
    duration = distance / MAP_UNITS_PER_SECOND
    print(f"  직진: 거리 {distance:.1f} ({duration:.2f}초)")
    set_motor_speeds(
        left_motor,
        right_motor,
        LEFT_FORWARD_SPEED,
        RIGHT_FORWARD_SPEED,
    )
    time.sleep(duration)
    stop_motors(left_motor, right_motor)


def follow_path(
    left_motor,
    right_motor,
    route_map: dict,
    path: List[str],
    current_heading: float,
) -> float:
    nodes = route_map["nodes"]

    for start, end in zip(path, path[1:]):
        target_heading = road_heading(nodes, start, end)
        turn_angle = normalize_angle(target_heading - current_heading)
        rotate_car(left_motor, right_motor, turn_angle)

        road_distance = distance_between(nodes, start, end)
        drive_distance(left_motor, right_motor, road_distance)
        current_heading = target_heading
        print(f"  도착: {nodes[end]['name']}")

    return current_heading


def print_menu(route_map: dict, map_path: Path) -> None:
    nodes = route_map["nodes"]
    print("=" * 52)
    print("MODI+ 좌표 기반 자동차 노선 제어 V2")
    print(f"지도 파일: {map_path.name}")
    for key, node_id in sorted(route_map["destinations"].items()):
        print(f"  {key}: {nodes[node_id]['name']}")
    print("  q: 종료")
    print("=" * 52)


def connect_modi():
    """USB 직렬 연결로 MODI+ 번들을 생성합니다."""
    return modi_plus.MODIPlus()


def select_map() -> Tuple[dict, Path]:
    parser = argparse.ArgumentParser(description="PNG 좌표 기반 MODI+ 자동차 V2")
    parser.add_argument(
        "map_file",
        nargs="?",
        default=str(DEFAULT_MAP_PATH),
        help="PNG 이미지 또는 생성된 JSON 지도 파일",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="PNG에서 저장된 지도가 있어도 정류장 위치를 다시 지정",
    )
    args = parser.parse_args()
    map_path = Path(args.map_file).resolve()

    if map_path.suffix.lower() == ".png":
        generated_path = map_path.with_name(f"{map_path.stem}_route.json")
        if generated_path.exists() and not args.rebuild:
            print(f"기존 생성 지도를 불러옵니다: {generated_path}")
            return load_map(generated_path), generated_path
        return build_map_from_png(map_path), map_path

    if map_path.suffix.lower() == ".json":
        return load_map(map_path), map_path

    raise ValueError("지도 파일은 PNG 또는 JSON 형식이어야 합니다.")


def main() -> None:
    route_map, map_path = select_map()
    graph = build_graph(route_map)
    nodes = route_map["nodes"]

    print("MODI+ 모터 연결 중...")
    bundle = connect_modi()
    if len(bundle.motors) < 2:
        raise RuntimeError(
            f"자동차에는 MODI+ 모터 2개가 필요합니다. 현재 {len(bundle.motors)}개 연결됨"
        )

    left_motor = bundle.motors[0]
    right_motor = bundle.motors[1]
    current_node = route_map["start"]
    current_heading = float(route_map["initial_heading"])
    print_menu(route_map, map_path)
    print(f"현재 위치: {nodes[current_node]['name']}")

    try:
        while True:
            command = input("목적지 번호를 입력하세요: ").strip().lower()
            if command == "q":
                break
            if command not in route_map["destinations"]:
                print("메뉴에 표시된 목적지 번호를 입력하세요.")
                continue

            destination = route_map["destinations"][command]
            if destination == current_node:
                print(f"이미 {nodes[current_node]['name']}에 있습니다.")
                continue

            path = shortest_path(graph, current_node, destination)
            path_names = " → ".join(nodes[node]["name"] for node in path)
            print(f"\n[계산된 경로] {path_names}")
            current_heading = follow_path(
                left_motor,
                right_motor,
                route_map,
                path,
                current_heading,
            )
            current_node = destination
            print(f"[운행 완료] {nodes[current_node]['name']}\n")

    except KeyboardInterrupt:
        print("\n사용자가 운행을 중단했습니다.")
    finally:
        stop_motors(left_motor, right_motor)
        print("좌우 모터를 정지하고 종료합니다.")


if __name__ == "__main__":
    main()
