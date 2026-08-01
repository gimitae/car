# -*- coding: utf-8 -*-
"""울산 6개 정류장의 실제 좌표와 OSRM 도로 경로로 PNG 지도를 생성합니다."""

import csv
import itertools
import json
import math
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont


SOURCE_CSV = Path(
    r"C:\Users\kht08\OneDrive\문서\카카오톡 받은 파일"
    r"\울산광역시_버스 정류소 위치 정보_20260522.CSV"
)
OUTPUT_PNG = Path(__file__).resolve().parent / "ulsan_six_stops_map.png"
OUTPUT_JSON = Path(__file__).resolve().parent / "ulsan_six_stops_route.json"

ZOOM = 15
TILE_SIZE = 256
USER_AGENT = "MODI-DRT-map-prototype/1.0"
OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
OSRM_ROUTE_URL = "https://router.project-osrm.org/route/v1/driving/{coordinates}"

# 같은 이름의 양방향 정류장 중 지도 대표 지점을 서비스 ID로 고정합니다.
# 굿모닝병원 정류장(40409)은 현재 CSV에서 '강남초등학교'로 명칭이 변경되었습니다.
SELECTED_STOPS = [
    ("dongbu", "동부아파트", "31208"),
    ("suam", "수암시장", "31205"),
    ("gonguptap", "공업탑", "40404"),
    ("daldong", "달동현대아파트", "40411"),
    ("hospital", "굿모닝병원", "40409"),
    ("lotte", "롯데마트", "40407"),
]


def load_font(size: int, bold: bool = False):
    filename = "malgunbd.ttf" if bold else "malgun.ttf"
    font_path = Path("C:/Windows/Fonts") / filename
    if font_path.exists():
        return ImageFont.truetype(str(font_path), size)
    return ImageFont.load_default()


def load_stops() -> list:
    wanted = {service_id for _node_id, _name, service_id in SELECTED_STOPS}
    rows_by_id = {}
    with SOURCE_CSV.open("r", encoding="cp949", newline="") as source:
        for row in csv.DictReader(source):
            service_id = row["서비스아이디"].strip()
            if service_id in wanted:
                rows_by_id[service_id] = row

    missing = wanted.difference(rows_by_id)
    if missing:
        raise ValueError(f"CSV에서 정류장 서비스 ID를 찾지 못했습니다: {sorted(missing)}")

    stops = []
    for number, (node_id, display_name, service_id) in enumerate(SELECTED_STOPS):
        row = rows_by_id[service_id]
        stops.append(
            {
                "number": number,
                "node_id": node_id,
                "name": display_name,
                "csv_name": row["정류장명"].strip(),
                "service_id": service_id,
                "latitude": float(row["위도"]),
                "longitude": float(row["경도"]),
            }
        )
    return stops


def request_json(url: str, params=None) -> dict:
    if params:
        url = f"{url}?{urlencode(params)}"
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_road_route(first: dict, second: dict) -> dict:
    coordinates = (
        f"{first['longitude']},{first['latitude']};"
        f"{second['longitude']},{second['latitude']}"
    )
    payload = request_json(
        OSRM_ROUTE_URL.format(coordinates=coordinates),
        {"overview": "full", "geometries": "geojson", "steps": "false"},
    )
    routes = payload.get("routes", []) if payload.get("code") == "Ok" else []
    if not routes:
        raise RuntimeError(f"도로 경로 없음: {first['name']} → {second['name']}")
    route = routes[0]
    return {
        "start": first["node_id"],
        "end": second["node_id"],
        "distance_m": round(float(route["distance"]), 1),
        "duration_s": round(float(route["duration"]), 1),
        "coordinates": route["geometry"]["coordinates"],
    }


def world_pixel(longitude: float, latitude: float, zoom: int) -> tuple:
    scale = TILE_SIZE * (2 ** zoom)
    latitude = max(min(latitude, 85.05112878), -85.05112878)
    sin_lat = math.sin(math.radians(latitude))
    x = (longitude + 180.0) / 360.0 * scale
    y = (0.5 - math.log((1 + sin_lat) / (1 - sin_lat)) / (4 * math.pi)) * scale
    return x, y


def fetch_tile(x: int, y: int) -> Image.Image:
    url = OSM_TILE_URL.format(z=ZOOM, x=x, y=y)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=20) as response:
        return Image.open(BytesIO(response.read())).convert("RGB")


def create_basemap(all_coordinates: list):
    world_points = [world_pixel(lon, lat, ZOOM) for lon, lat in all_coordinates]
    padding = 110
    min_world_x = min(point[0] for point in world_points) - padding
    max_world_x = max(point[0] for point in world_points) + padding
    min_world_y = min(point[1] for point in world_points) - padding
    max_world_y = max(point[1] for point in world_points) + padding

    min_tile_x = math.floor(min_world_x / TILE_SIZE)
    max_tile_x = math.floor(max_world_x / TILE_SIZE)
    min_tile_y = math.floor(min_world_y / TILE_SIZE)
    max_tile_y = math.floor(max_world_y / TILE_SIZE)

    width = (max_tile_x - min_tile_x + 1) * TILE_SIZE
    height = (max_tile_y - min_tile_y + 1) * TILE_SIZE
    image = Image.new("RGB", (width, height), (232, 236, 239))

    for tile_x in range(min_tile_x, max_tile_x + 1):
        for tile_y in range(min_tile_y, max_tile_y + 1):
            tile = fetch_tile(tile_x, tile_y)
            image.paste(
                tile,
                ((tile_x - min_tile_x) * TILE_SIZE, (tile_y - min_tile_y) * TILE_SIZE),
            )

    origin_x = min_tile_x * TILE_SIZE
    origin_y = min_tile_y * TILE_SIZE

    def project(longitude: float, latitude: float):
        x, y = world_pixel(longitude, latitude, ZOOM)
        return round(x - origin_x), round(y - origin_y)

    return image, project


def draw_map(stops: list, routes: list) -> None:
    all_coordinates = [
        coordinate
        for route in routes
        for coordinate in route["coordinates"]
    ]
    image, project = create_basemap(all_coordinates)
    image = image.convert("RGBA")

    route_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    route_draw = ImageDraw.Draw(route_layer)
    for route in routes:
        points = [project(lon, lat) for lon, lat in route["coordinates"]]
        route_draw.line(points, fill=(20, 96, 190, 44), width=5, joint="curve")
    image = Image.alpha_composite(image, route_layer)

    draw = ImageDraw.Draw(image)
    title_font = load_font(30, bold=True)
    label_font = load_font(19, bold=True)
    detail_font = load_font(15)
    number_font = load_font(20, bold=True)

    title = "울산 수요응답형 버스 6개 정류장 지도"
    title_box = draw.textbbox((0, 0), title, font=title_font)
    title_width = title_box[2] - title_box[0]
    draw.rounded_rectangle(
        (18, 16, 50 + title_width, 62),
        radius=10,
        fill=(255, 255, 255, 230),
        outline=(30, 70, 110, 150),
        width=2,
    )
    draw.text((34, 25), title, fill=(18, 45, 78, 255), font=title_font)

    label_offsets = {
        "dongbu": (18, -58),
        "suam": (-125, -60),
        "gonguptap": (-150, -62),
        "daldong": (18, 15),
        "hospital": (18, -62),
        "lotte": (-135, 18),
    }

    for stop in stops:
        x, y = project(stop["longitude"], stop["latitude"])
        radius = 17
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(255, 190, 30, 255),
            outline=(18, 45, 78, 255),
            width=4,
        )
        number_text = str(stop["number"])
        draw.text((x, y), number_text, fill=(18, 35, 55, 255), font=number_font, anchor="mm")

        offset_x, offset_y = label_offsets[stop["node_id"]]
        label_x = x + offset_x
        label_y = y + offset_y
        label = stop["name"]
        detail = f"ID {stop['service_id']}"
        label_box = draw.textbbox((label_x, label_y), label, font=label_font)
        detail_box = draw.textbbox((label_x, label_y + 23), detail, font=detail_font)
        box_width = max(label_box[2] - label_x, detail_box[2] - label_x) + 18
        draw.rounded_rectangle(
            (label_x - 8, label_y - 5, label_x + box_width, label_y + 47),
            radius=8,
            fill=(255, 255, 255, 225),
            outline=(35, 65, 95, 140),
            width=1,
        )
        draw.text((label_x, label_y), label, fill=(18, 35, 55, 255), font=label_font)
        draw.text((label_x, label_y + 24), detail, fill=(75, 85, 95, 255), font=detail_font)

    attribution = "지도 © OpenStreetMap contributors · 도로 경로 OSRM · 정류장 좌표 울산광역시 CSV"
    attribution_font = load_font(13)
    attribution_box = draw.textbbox((0, 0), attribution, font=attribution_font)
    attribution_width = attribution_box[2] - attribution_box[0]
    draw.rectangle(
        (10, image.height - 31, 30 + attribution_width, image.height - 7),
        fill=(255, 255, 255, 215),
    )
    draw.text(
        (18, image.height - 27),
        attribution,
        fill=(55, 65, 75, 255),
        font=attribution_font,
    )

    image.convert("RGB").save(OUTPUT_PNG, "PNG", optimize=True)


def save_route_json(stops: list, routes: list) -> None:
    nodes = {
        stop["node_id"]: {
            "name": stop["name"],
            "latitude": stop["latitude"],
            "longitude": stop["longitude"],
            "service_id": stop["service_id"],
            "csv_name": stop["csv_name"],
        }
        for stop in stops
    }
    payload = {
        "start": "dongbu",
        "destinations": {str(stop["number"]): stop["node_id"] for stop in stops},
        "nodes": nodes,
        "routes": routes,
    }
    with OUTPUT_JSON.open("w", encoding="utf-8") as output:
        json.dump(payload, output, ensure_ascii=False, indent=2)


def main() -> None:
    stops = load_stops()
    routes = [
        fetch_road_route(first, second)
        for first, second in itertools.combinations(stops, 2)
    ]
    draw_map(stops, routes)
    save_route_json(stops, routes)
    print(f"PNG: {OUTPUT_PNG}")
    print(f"JSON: {OUTPUT_JSON}")
    print(f"정류장 {len(stops)}개, 양방향 도로 경로 {len(routes)}쌍")


if __name__ == "__main__":
    main()
