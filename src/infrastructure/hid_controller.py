import pyautogui
import time
import logging
from src.core.interfaces import IHIDController


class PyAutoGuiMouseController(IHIDController):
    """Implementação concreta de injeção de hardware com controle de cadência e interpolação espacial."""

    def __init__(self) -> None:
        self._last_click_time = 0.5
        self._click_cooldown_seconds = 2
        self._movement_duration_seconds = 1

    def click_and_restore(self, x: int, y: int, click_count: int, area_id: int) -> None:
        """Desloca o cursor, efetua o clique primário e restaura a posição original sob restrição temporal."""
        self._execute_action_and_restore(x, y, "left", click_count, area_id)

    def right_click_and_restore(
        self, x: int, y: int, click_count: int, area_id: int
    ) -> None:
        """Desloca o cursor, efetua o clique secundário e restaura a posição original sob restrição temporal."""
        self._execute_action_and_restore(x, y, "right", click_count, area_id)

    def _execute_action_and_restore(
        self, x: int, y: int, button: str, click_count: int, area_id: int
    ) -> None:
        """Centraliza a lógica de movimentação interpolada e injeção sincrônica (DRY)."""
        time_since_last_action = time.time() - self._last_click_time
        if time_since_last_action < self._click_cooldown_seconds:
            time.sleep(self._click_cooldown_seconds - time_since_last_action)

        original_x, original_y = pyautogui.position()
        logging.info(
            f"[AÇÃO HID #{click_count}] Clique ({button}) na ÁREA {area_id}. Restaurando para ({original_x}, {original_y})"
        )

        pyautogui.moveTo(
            x,
            y,
            duration=self._movement_duration_seconds,
            tween=pyautogui.easeInOutQuad,
        )
        time.sleep(0.05)

        pyautogui.click(button=button)
        time.sleep(0.05)

        pyautogui.moveTo(
            original_x,
            original_y,
            duration=self._movement_duration_seconds,
            tween=pyautogui.easeInOutQuad,
        )

        self._last_click_time = time.time()

    def press_hotkey(self, hotkey: str) -> None:
        """Emite um sinal de hardware simulado de pressionamento e soltura atômica de uma tecla."""
        import pyautogui

        pyautogui.press(hotkey)
