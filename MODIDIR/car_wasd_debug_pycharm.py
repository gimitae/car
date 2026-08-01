# -*- coding: utf-8 -*-
"""PyCharm에서 별도 조작 창으로 사용하는 MODI+ BLE 자동차 디버거."""

import tkinter as tk
import time

import modi_plus


NETWORK_UUID = "3272266" #"3272266" "8381707"

LEFT_FORWARD_SPEED = 100
RIGHT_FORWARD_SPEED = -100
TURN_SPEED = 55
LEFT_MOTOR_START_DELAY = 0.00
RIGHT_MOTOR_START_DELAY = 0.0
LEFT_MOTOR_STOP_DELAY = 0.0
RIGHT_MOTOR_STOP_DELAY = 0.0


class CarDebugController:
    def __init__(self, root: tk.Tk, left_motor, right_motor) -> None:
        self.root = root
        self.left_motor = left_motor
        self.right_motor = right_motor
        self.pressed_keys = set()

        self.status_text = tk.StringVar(value="정지")
        self._build_window()
        self._bind_keys()
        self.stop()

    def _build_window(self) -> None:
        self.root.title("MODI+ 자동차 WASD 디버거")
        self.root.geometry("520x390")
        self.root.resizable(False, False)

        tk.Label(
            self.root,
            text="MODI+ 자동차 WASD 디버거",
            font=("맑은 고딕", 20, "bold"),
        ).pack(pady=(24, 8))

        tk.Label(
            self.root,
            text=f"BLE UUID: {NETWORK_UUID}",
            font=("맑은 고딕", 11),
        ).pack()

        controls = tk.Frame(self.root)
        controls.pack(pady=22)

        self._key_box(controls, "W", "전진", 0, 1)
        self._key_box(controls, "A", "왼쪽", 1, 0)
        self._key_box(controls, "S", "후진", 1, 1)
        self._key_box(controls, "D", "오른쪽", 1, 2)

        tk.Label(
            self.root,
            textvariable=self.status_text,
            width=20,
            pady=10,
            bg="#e8eef5",
            fg="#17324d",
            font=("맑은 고딕", 16, "bold"),
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="키를 누르는 동안 이동하고, 키를 떼면 정지합니다.\nSpace: 긴급 정지 · Esc: 종료",
            justify="center",
            font=("맑은 고딕", 11),
        ).pack(pady=10)

        self.root.focus_force()

    @staticmethod
    def _key_box(parent, key: str, action: str, row: int, column: int) -> None:
        frame = tk.Frame(parent, width=105, height=76, bg="#dfe6ee")
        frame.grid(row=row, column=column, padx=6, pady=6)
        frame.grid_propagate(False)
        tk.Label(
            frame,
            text=key,
            bg="#dfe6ee",
            fg="#17324d",
            font=("Arial", 22, "bold"),
        ).pack()
        tk.Label(
            frame,
            text=action,
            bg="#dfe6ee",
            fg="#334e68",
            font=("맑은 고딕", 10),
        ).pack()

    def _bind_keys(self) -> None:
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def send_motor_commands(
        self, left_speed: int, right_speed: int,
        left_delay: float, right_delay: float,
    ) -> None:
        if left_delay <= right_delay:
            time.sleep(left_delay)
            self.left_motor.speed = left_speed
            time.sleep(right_delay - left_delay)
            self.right_motor.speed = right_speed
        else:
            time.sleep(right_delay)
            self.right_motor.speed = right_speed
            time.sleep(left_delay - right_delay)
            self.left_motor.speed = left_speed

    def set_motor_speeds(self, left_speed: int, right_speed: int) -> None:
        self.send_motor_commands(
            left_speed, right_speed,
            LEFT_MOTOR_START_DELAY, RIGHT_MOTOR_START_DELAY,
        )

    def stop(self) -> None:
        self.send_motor_commands(
            0, 0,
            LEFT_MOTOR_STOP_DELAY, RIGHT_MOTOR_STOP_DELAY,
        )
        self.status_text.set("정지")

    def update_movement(self) -> None:
        if "space" in self.pressed_keys:
            self.stop()
        elif "w" in self.pressed_keys:
            self.set_motor_speeds(LEFT_FORWARD_SPEED, RIGHT_FORWARD_SPEED)
            self.status_text.set("전진")
        elif "s" in self.pressed_keys:
            self.set_motor_speeds(-LEFT_FORWARD_SPEED, -RIGHT_FORWARD_SPEED)
            self.status_text.set("후진")
        elif "a" in self.pressed_keys:
            self.set_motor_speeds(-TURN_SPEED, -TURN_SPEED)
            self.status_text.set("왼쪽 회전")
        elif "d" in self.pressed_keys:
            self.set_motor_speeds(TURN_SPEED, TURN_SPEED)
            self.status_text.set("오른쪽 회전")
        else:
            self.stop()

    def on_key_press(self, event) -> None:
        key = event.keysym.lower()
        if key == "escape":
            self.close()
            return
        if key in {"w", "a", "s", "d", "space"}:
            self.pressed_keys.add(key)
            self.update_movement()

    def on_key_release(self, event) -> None:
        key = event.keysym.lower()
        self.pressed_keys.discard(key)
        self.update_movement()

    def close(self) -> None:
        self.pressed_keys.clear()
        self.stop()
        self.root.destroy()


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
    root = tk.Tk()
    controller = CarDebugController(root, left_motor, right_motor)

    try:
        root.mainloop()
    finally:
        controller.stop()
        print("좌우 모터를 정지하고 종료합니다.")


if __name__ == "__main__":
    main()
