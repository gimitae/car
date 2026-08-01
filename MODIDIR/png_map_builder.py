# -*- coding: utf-8 -*-
"""PNG 위 정류장을 클릭하여 자동차용 경로 지도를 생성합니다."""

import json
from pathlib import Path
from typing import List, Tuple

import cv2


STATIONS = [
    ("dongbu", "동부아파트"),
    ("suam", "수암시장"),
    ("gonguptap", "공업탑"),
    ("daldong", "달동현대아파트"),
    ("hospital", "굿모닝병원"),
    ("lotte", "롯데마트"),
]

# 수요응답형 운행을 위해 모든 정류장을 서로 직접 연결합니다.
STATION_IDS = [node_id for node_id, _name in STATIONS]
HARD_CODED_ROADS = [
    [first, second]
    for first_index, first in enumerate(STATION_IDS)
    for second in STATION_IDS[first_index + 1:]
]


def collect_station_points(image_path: Path) -> List[Tuple[int, int]]:
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"PNG 파일을 열 수 없습니다: {image_path}")

    window_name = "PNG Map Builder"
    points = []
    display_image = image.copy()

    def on_mouse(event, x, y, _flags, _param):
        if event != cv2.EVENT_LBUTTONDOWN or len(points) >= len(STATIONS):
            return
        points.append((x, y))
        station_number = len(points) - 1
        cv2.circle(display_image, (x, y), 8, (0, 0, 255), -1)
        cv2.putText(
            display_image,
            str(station_number),
            (x + 10, y - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 0, 0),
            2,
        )

    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(window_name, on_mouse)

    print("\nPNG 창에서 다음 정류장의 중심을 순서대로 클릭하세요.")
    for number, (_node_id, name) in enumerate(STATIONS):
        print(f"  {number}: {name}")

    while len(points) < len(STATIONS):
        next_number = len(points)
        guide = image.copy() if not points else display_image.copy()
        cv2.putText(
            guide,
            f"Click station {next_number}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (0, 0, 255),
            2,
        )
        cv2.imshow(window_name, guide)
        key = cv2.waitKey(20) & 0xFF
        if key in (ord("q"), 27):
            cv2.destroyWindow(window_name)
            raise RuntimeError("지도 생성을 취소했습니다.")

    cv2.imshow(window_name, display_image)
    cv2.waitKey(500)
    cv2.destroyWindow(window_name)
    return points


def build_map_from_png(image_path: Path) -> dict:
    image_path = image_path.resolve()
    points = collect_station_points(image_path)

    nodes = {}
    for (node_id, name), (x, y) in zip(STATIONS, points):
        nodes[node_id] = {"name": name, "x": x, "y": y}

    route_map = {
        "image": str(image_path),
        "start": "dongbu",
        "initial_heading": 0,
        "destinations": {
            "0": "dongbu",
            "1": "suam",
            "2": "gonguptap",
            "3": "daldong",
            "4": "hospital",
            "5": "lotte",
        },
        "nodes": nodes,
        "roads": HARD_CODED_ROADS,
    }

    output_path = image_path.with_name(f"{image_path.stem}_route.json")
    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(route_map, output_file, ensure_ascii=False, indent=2)
    print(f"지도 저장 완료: {output_path}")
    return route_map
