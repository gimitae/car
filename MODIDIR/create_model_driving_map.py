# -*- coding: utf-8 -*-
"""MODI+ 자동차가 주행할 수 있는 단순화된 6개 정류장 지도를 생성합니다."""

import itertools
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


OUTPUT_PNG = Path(__file__).resolve().parent / "model_driving_map.png"
OUTPUT_JSON = Path(__file__).resolve().parent / "model_driving_route.json"

WIDTH = 1400
HEIGHT = 1000

# 실제 울산 지도에서의 대략적인 상대 방향을 유지하되 간격을 넓혔습니다.
STATIONS = [
    (0, "dongbu", "동부아파트", 1080, 790),
    (1, "suam", "수암시장", 780, 790),
    (2, "gonguptap", "공업탑", 250, 300),
    (3, "daldong", "달동현대아파트", 1080, 260),
    (4, "hospital", "굿모닝병원", 760, 300),
    (5, "lotte", "롯데마트", 480, 500),
]


def load_font(size: int, bold: bool = False):
    filename = "malgunbd.ttf" if bold else "malgun.ttf"
    font_path = Path("C:/Windows/Fonts") / filename
    if font_path.exists():
        return ImageFont.truetype(str(font_path), size)
    return ImageFont.load_default()


def main() -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), (246, 247, 249))
    draw = ImageDraw.Draw(image)
    title_font = load_font(38, bold=True)
    station_font = load_font(25, bold=True)
    number_font = load_font(30, bold=True)
    guide_font = load_font(19)

    draw.text(
        (WIDTH // 2, 48),
        "MODI+ 수요응답형 버스 모형 주행 지도",
        fill=(20, 42, 70),
        font=title_font,
        anchor="mm",
    )

    # 모든 정류장 쌍을 직접 연결합니다. 교차점은 통과 지점일 뿐 정류장이 아닙니다.
    positions = {node_id: (x, y) for _n, node_id, _name, x, y in STATIONS}
    all_roads = []
    for first, second in itertools.combinations(positions, 2):
        all_roads.append([first, second])
        draw.line(
            [positions[first], positions[second]],
            fill=(174, 184, 196),
            width=6,
        )

    # 바깥 테두리는 출력 후 모형 판을 자를 때 기준선으로 사용합니다.
    draw.rounded_rectangle(
        (35, 90, WIDTH - 35, HEIGHT - 45),
        radius=24,
        outline=(75, 91, 110),
        width=4,
    )

    label_offsets = {
        "dongbu": (0, 64),
        "suam": (0, 64),
        "gonguptap": (0, -66),
        "daldong": (0, -66),
        "hospital": (0, -66),
        "lotte": (-10, 66),
    }

    for number, node_id, name, x, y in STATIONS:
        radius = 34
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(255, 195, 35),
            outline=(20, 42, 70),
            width=6,
        )
        draw.text(
            (x, y),
            str(number),
            fill=(20, 35, 55),
            font=number_font,
            anchor="mm",
        )

        offset_x, offset_y = label_offsets[node_id]
        label_x = x + offset_x
        label_y = y + offset_y
        text_box = draw.textbbox((0, 0), name, font=station_font)
        text_width = text_box[2] - text_box[0]
        draw.rounded_rectangle(
            (
                label_x - text_width // 2 - 14,
                label_y - 21,
                label_x + text_width // 2 + 14,
                label_y + 22,
            ),
            radius=10,
            fill=(255, 255, 255),
            outline=(75, 91, 110),
            width=2,
        )
        draw.text(
            (label_x, label_y),
            name,
            fill=(20, 42, 70),
            font=station_font,
            anchor="mm",
        )

    guide = "회색 선: 양방향 직통 주행로   ·   원 안 숫자: 목적지 입력 번호   ·   교차점: 정차하지 않고 통과"
    draw.rounded_rectangle(
        (190, 910, WIDTH - 190, 965),
        radius=12,
        fill=(229, 236, 244),
        outline=(110, 128, 148),
        width=2,
    )
    draw.text(
        (WIDTH // 2, 938),
        guide,
        fill=(45, 58, 75),
        font=guide_font,
        anchor="mm",
    )

    nodes = {
        node_id: {"name": name, "x": x, "y": y}
        for _number, node_id, name, x, y in STATIONS
    }
    route_map = {
        "image": str(OUTPUT_PNG),
        "start": "dongbu",
        "initial_heading": 180,
        "destinations": {
            str(number): node_id
            for number, node_id, _name, _x, _y in STATIONS
        },
        "nodes": nodes,
        "roads": all_roads,
    }

    image.save(OUTPUT_PNG, "PNG", optimize=True)
    with OUTPUT_JSON.open("w", encoding="utf-8") as output:
        json.dump(route_map, output, ensure_ascii=False, indent=2)

    print(f"PNG: {OUTPUT_PNG}")
    print(f"JSON: {OUTPUT_JSON}")
    print(f"정류장 {len(STATIONS)}개, 직통 주행로 {len(all_roads)}개")


if __name__ == "__main__":
    main()
