# -*- coding: utf-8 -*-
"""PNG 지도 빌더를 시험하기 위한 예제 노선도를 생성합니다."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


OUTPUT_PATH = Path(__file__).resolve().parent / "example_bus_map.png"
WIDTH = 1000
HEIGHT = 600

STATIONS = [
    (0, "Dongbu Apt", (170, 120)),
    (1, "Suam Market", (500, 120)),
    (2, "Gonguptap", (830, 120)),
    (3, "Daldong Hyundai Apt", (170, 430)),
    (4, "Good Morning Hospital", (500, 430)),
    (5, "Lotte Mart", (830, 430)),
]

ROADS = [
    (0, 1),
    (1, 2),
    (0, 3),
    (3, 4),
    (4, 5),
    (4, 2),
]


def load_font(size: int):
    candidates = [
        "C:/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for font_path in candidates:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size)
    return ImageFont.load_default()


def main() -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    title_font = load_font(34)
    station_font = load_font(24)
    number_font = load_font(26)

    draw.text(
        (WIDTH // 2, 35),
        "MODI+ Example Route Map",
        fill=(25, 45, 75),
        font=title_font,
        anchor="mm",
    )

    positions = {number: position for number, _name, position in STATIONS}

    # 자동차가 이동할 수 있는 길만 굵은 회색 선으로 표시합니다.
    for first, second in ROADS:
        draw.line(
            [positions[first], positions[second]],
            fill=(80, 90, 105),
            width=18,
        )

    # 클릭하기 쉽도록 정류장은 큰 원과 번호로 표시합니다.
    for number, name, (x, y) in STATIONS:
        radius = 30
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(255, 205, 55),
            outline=(25, 45, 75),
            width=5,
        )
        draw.text(
            (x, y),
            str(number),
            fill=(20, 30, 45),
            font=number_font,
            anchor="mm",
        )
        draw.text(
            (x, y + 52),
            name,
            fill=(20, 30, 45),
            font=station_font,
            anchor="mm",
        )

    draw.rounded_rectangle(
        (250, 520, 750, 575),
        radius=12,
        fill=(235, 243, 250),
        outline=(90, 120, 150),
        width=2,
    )
    draw.text(
        (500, 548),
        "Roads: 0-1, 1-2, 0-3, 3-4, 4-5, 4-2",
        fill=(25, 45, 75),
        font=station_font,
        anchor="mm",
    )

    image.save(OUTPUT_PATH, "PNG")
    print(f"Created: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
