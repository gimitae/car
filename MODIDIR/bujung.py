# -*- coding: utf-8 -*-
"""AI 교통약자 안심 승하차 시스템.

- AI 웹캠으로 고령자/장애인 카드를 인식합니다.
- 조이스틱과 버튼으로 목적지를 선택하고 안심 승차를 요청합니다.
- 환경 센서가 큰 소리를 감지하면 경고 안내와 현장 사진을 남깁니다.
"""

import time
import cv2
import threading
from datetime import datetime
from pathlib import Path
from ultralytics import YOLO
import modi_plus

# ============================================================
# 1. 설정 및 글로벌 변수
# ============================================================
PLACES = {
    "yellow": ["동부아파트", "수암시장", "공업탑"],  # senior_card (노랑)
    "mint": ["달동현대아파트", "굿모닝병원", "롯데마트"],  # disabled_card (민트)
}
COLOR_KEYS = list(PLACES.keys())
USER_LABELS = {
    "yellow": "고령자",
    "mint": "장애인",
}

# 현재 선택된 상태를 저장하는 글로벌 변수
current_color_idx = 0
current_place_idx = 0
is_running = True

# 모델 설정 (경로를 본인 환경에 맞게 수정하세요)
MODEL_PATH = '26swbest2.pt'
CAM_ID = 0  # USB 웹캠 번호 (화면이 안 나오면 0으로 변경)

# 환경 센서의 소리 크기가 이 값 이상이면 웹캠 사진을 저장합니다.
LOUD_SOUND_THRESHOLD = 90
LOUD_SOUND_RESET_THRESHOLD = 60
SCREENSHOT_DIR = Path(__file__).resolve().parent / "screenshots"
screenshot_requested = threading.Event()


# ============================================================
# 2. 웹캠 스레드 함수 (YOLO 객체 인식)
# ============================================================
def webcam_thread_func():
    global current_color_idx, current_place_idx, is_running

    model = YOLO(MODEL_PATH)
    cap = cv2.VideoCapture(CAM_ID)

    if not cap.isOpened():
        print(f"Error: {CAM_ID}번 카메라를 열 수 없습니다.")
        is_running = False
        return

    while is_running:
        success, frame = cap.read()
        if not success:
            continue

        if screenshot_requested.is_set():
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            screenshot_path = SCREENSHOT_DIR / f"loud_sound_{timestamp}.jpg"
            if cv2.imwrite(str(screenshot_path), frame):
                print(f">> [큰 소리 감지] 스크린샷 저장: {screenshot_path}")
            else:
                print(f">> [오류] 스크린샷 저장 실패: {screenshot_path}")
            screenshot_requested.clear()

        # confidence 0.7 이상만 확실한 결과로 취급
        results = model(frame, conf=0.7, verbose=False)
        annotated_frame = results[0].plot()

        # 탐지된 객체 정보(클래스 이름) 추출
        detected_classes = [model.names[int(box.cls[0])] for box in results[0].boxes]

        # 카드 인식에 따른 상태 변경 로직
        if "senior_card" in detected_classes:
            new_color_idx = COLOR_KEYS.index("yellow")
            if current_color_idx != new_color_idx:
                current_color_idx = new_color_idx
                current_place_idx = 0  # 카드가 바뀌면 장소 초기화
                print(">> [인식됨] 경로 카드 (노랑)")

        elif "disabled_card" in detected_classes:
            new_color_idx = COLOR_KEYS.index("mint")
            if current_color_idx != new_color_idx:
                current_color_idx = new_color_idx
                current_place_idx = 0  # 카드가 바뀌면 장소 초기화
                print(">> [인식됨] 장애인 카드 (민트)")

        # 화면 출력
        cv2.imshow('Bus Display Webcam', annotated_frame)

        # 'q' 누르면 전체 종료
        if cv2.waitKey(1) & 0xFF == ord('q'):
            is_running = False
            break

    cap.release()
    cv2.destroyAllWindows()


# ============================================================
# 3. 메인 함수 (MODI+ 하드웨어 제어)
# ============================================================
def main():
    global current_color_idx, current_place_idx, is_running

    print("MODI+ 모듈 연결 중...")
    bundle = modi_plus.MODIPlus()

    # 모듈 객체 할당
    button = bundle.buttons[0]
    joystick = bundle.joysticks[0]
    display = bundle.displays[0]
    speaker = bundle.speakers[0]
    led = bundle.leds[0]
    if not bundle.envs:
        raise RuntimeError("연결된 MODI+ 환경 센서가 없습니다.")
    environment = bundle.envs[0]

    # 디스플레이 갱신 상태 추적용 변수 (변경될 때만 화면을 새로고침)
    last_color_idx = -1
    last_place_idx = -1
    loud_sound_armed = True

    def refresh_display():
        color = COLOR_KEYS[current_color_idx]
        places = PLACES[color]
        place = places[current_place_idx]

        display.reset()
        display.write_text(f"[{USER_LABELS[color]}] {place}")

        if color == "yellow":
            led.rgb = (255, 255, 0)
        else:
            led.rgb = (0, 255, 180)

    print("--- AI 교통약자 안심 승하차 시스템 시작 ---")
    print("카드 인식 → 목적지 선택 → 안심 승차 요청")
    print("큰 소리를 감지하면 안전 경고와 함께 사진을 기록합니다.")
    print("종료는 웹캠 창에서 'q' 키를 누르세요.")

    # 웹캠 인식을 처리할 별도의 스레드 시작 (화면과 하드웨어가 동시에 돌아가게 함)
    cam_thread = threading.Thread(target=webcam_thread_func, daemon=True)
    cam_thread.start()

    try:
        while is_running:
            sound_volume = environment.volume

            # 임계값을 처음 넘을 때만 촬영하고, 소리가 작아지면 재무장합니다.
            if loud_sound_armed and sound_volume >= LOUD_SOUND_THRESHOLD:
                print(f">> [안전 경고] 큰 소리 감지: {sound_volume}")
                screenshot_requested.set()
                loud_sound_armed = False

                display.reset()
                display.write_text("[안전 경고] 확인 필요")
                led.rgb = (255, 0, 0)
                speaker.play_music("Siren", 70)
                time.sleep(2.0)

                # 경고 안내 후 현재 이용자와 목적지 화면을 복구합니다.
                last_color_idx = -1
                last_place_idx = -1
            elif (not loud_sound_armed and
                  sound_volume <= LOUD_SOUND_RESET_THRESHOLD):
                loud_sound_armed = True

            # 상태가 변경되었는지 확인하고 디스플레이 갱신 (카메라 또는 조이스틱 입력 시)
            if current_color_idx != last_color_idx or current_place_idx != last_place_idx:
                refresh_display()
                last_color_idx = current_color_idx
                last_place_idx = current_place_idx

            direction = joystick.direction

            # ---- 좌/우: 목적지 탐색 ----
            if direction == "right":
                places = PLACES[COLOR_KEYS[current_color_idx]]
                current_place_idx = (current_place_idx + 1) % len(places)
                while joystick.direction != "origin":
                    time.sleep(0.05)

            elif direction == "left":
                places = PLACES[COLOR_KEYS[current_color_idx]]
                current_place_idx = (current_place_idx - 1) % len(places)
                while joystick.direction != "origin":
                    time.sleep(0.05)

            # ---- 버튼: 안심 승차 요청 ----
            if button.clicked:
                color = COLOR_KEYS[current_color_idx]
                destination = PLACES[color][current_place_idx]
                user_label = USER_LABELS[color]
                print(f"\n[안심 승차 요청] {user_label} / 목적지: {destination}")

                display.reset()
                display.write_text(f"[승차 요청 완료] {destination}")

                led.rgb = (0, 255, 0)  # 확정 표시(초록 LED)
                speaker.play_music("Complete 1", 50)  # 확인음
                time.sleep(2.0)

                # 동작 완료 후 원래 상태 복구
                last_color_idx = -1  # 강제로 리프레시를 유도

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("종료합니다.")
        is_running = False

    finally:
        display.reset()
        cam_thread.join(timeout=1.0)


if __name__ == "__main__":
    main()
