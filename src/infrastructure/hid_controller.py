import time
import random
import math
import logging
from typing import Tuple, List
import pyautogui
from src.core.interfaces import IHIDController


class BezierPathGenerator:
    """Gerador estocástico de trajetórias baseadas em Curvas de Bézier cúbicas e ruído gaussiano."""

    @staticmethod
    def calculate_path(
        start: Tuple[int, int],
        end: Tuple[int, int],
        segments: int = 20,
        noise_amplitude: float = 2.5,
    ) -> List[Tuple[int, int]]:
        """Gera uma lista de coordenadas interpoladas simulando a imprecisão orgânica humana."""
        ctrl1_x = (
            start[0]
            + (end[0] - start[0]) * random.uniform(0.2, 0.8)
            + random.uniform(-40, 40)
        )
        ctrl1_y = (
            start[1]
            + (end[1] - start[1]) * random.uniform(0.2, 0.8)
            + random.uniform(-40, 40)
        )

        ctrl2_x = (
            start[0]
            + (end[0] - start[0]) * random.uniform(0.2, 0.8)
            + random.uniform(-40, 40)
        )
        ctrl2_y = (
            start[1]
            + (end[1] - start[1]) * random.uniform(0.2, 0.8)
            + random.uniform(-40, 40)
        )

        path = []
        for i in range(segments + 1):
            t = i / segments

            x = (
                (1 - t) ** 3 * start[0]
                + 3 * (1 - t) ** 2 * t * ctrl1_x
                + 3 * (1 - t) * t**2 * ctrl2_x
                + t**3 * end[0]
            )
            y = (
                (1 - t) ** 3 * start[1]
                + 3 * (1 - t) ** 2 * t * ctrl1_y
                + 3 * (1 - t) * t**2 * ctrl2_y
                + t**3 * end[1]
            )

            noise_x = random.gauss(0, noise_amplitude) if i not in (0, segments) else 0
            noise_y = random.gauss(0, noise_amplitude) if i not in (0, segments) else 0

            path.append((int(x + noise_x), int(y + noise_y)))

        return path


class HumanizedHIDController(IHIDController):
    """Controlador de interface humana com cadência estocástica, superando o acoplamento temporal rígido."""

    def __init__(self) -> None:
        """Inicializa o controlador configurando as restrições intrínsecas da biblioteca de I/O."""
        self._last_action_timestamp = time.time()
        self._base_cooldown_seconds = 1.2

        pyautogui.MINIMUM_DURATION = 0.01
        pyautogui.MINIMUM_SLEEP = 0.01
        pyautogui.PAUSE = 0.0
        pyautogui.FAILSAFE = False

    def click_and_restore(self, x: int, y: int, click_count: int, area_id: int) -> None:
        """Desloca o cursor de forma curva, efetua estritamente um único clique primário biológico e restaura a origem."""
        self._execute_action_and_restore(x, y, "left", 1, area_id)

    def right_click_and_restore(
        self, x: int, y: int, click_count: int, area_id: int
    ) -> None:
        """Desloca o cursor de forma curva, efetua o clique secundário biológico e restaura a origem."""
        self._execute_action_and_restore(x, y, "right", click_count, area_id)

    def press_hotkey(self, hotkey: str) -> None:
        """Simula a pressão de uma tecla com tempo de retenção variável, simulando o peso dos dedos."""
        hold_time = random.uniform(0.04, 0.15)
        pyautogui.keyDown(hotkey)
        time.sleep(hold_time)
        pyautogui.keyUp(hotkey)
        self._update_action_timestamp()

    def _execute_action_and_restore(
        self, target_x: int, target_y: int, button: str, click_count: int, area_id: int
    ) -> None:
        """Coordena o fluxo de movimentação, interação e retorno do cursor respeitando o comportamento humano."""
        self._enforce_dynamic_cooldown()

        start_x, start_y = pyautogui.position()
        logging.info(
            f"[HID] Movimentação orgânica iniciada para ÁREA {area_id}. "
            f"Destino: ({target_x}, {target_y}) | Ação: {click_count}x '{button}'"
        )

        self._move_cursor_humanely((start_x, start_y), (target_x, target_y))
        self._perform_human_click(button, click_count)
        self._move_cursor_humanely((target_x, target_y), (start_x, start_y))

        self._update_action_timestamp()

    def _move_cursor_humanely(
        self, start: Tuple[int, int], end: Tuple[int, int]
    ) -> None:
        """Translada o cursor através de um percurso calculado dinamicamente com variação de velocidade."""
        distance = math.hypot(end[0] - start[0], end[1] - start[1])

        segments = max(8, int(distance / 20))
        path = BezierPathGenerator.calculate_path(start, end, segments)

        base_duration = random.uniform(0.2, 0.6)
        segment_duration = base_duration / len(path)

        for point in path:
            pyautogui.moveTo(point[0], point[1], duration=segment_duration)

        self._micro_hesitation(0.03, 0.12)

    def _perform_human_click(self, button: str, click_count: int) -> None:
        """Executa cliques fracionados em eventos de pressionar e soltar para reproduzir a mecânica humana."""
        self._micro_hesitation(0.05, 0.15)

        for i in range(click_count):
            hold_time = random.uniform(0.02, 0.09)
            pyautogui.mouseDown(button=button)
            time.sleep(hold_time)
            pyautogui.mouseUp(button=button)

            if i < click_count - 1:
                time.sleep(random.uniform(0.06, 0.18))

    def _enforce_dynamic_cooldown(self) -> None:
        """Aplica uma janela de tempo variável entre blocos de ações pesadas."""
        elapsed_time = time.time() - self._last_action_timestamp
        dynamic_cooldown = self._base_cooldown_seconds + random.uniform(-0.3, 0.9)

        if elapsed_time < dynamic_cooldown:
            time.sleep(dynamic_cooldown - elapsed_time)

    def _micro_hesitation(self, min_time: float, max_time: float) -> None:
        """Provoca uma pausa estocástica de baixa latência para simular tempo de reação visual."""
        time.sleep(random.uniform(min_time, max_time))

    def _update_action_timestamp(self) -> None:
        """Renova a marcação temporal de conclusão do ciclo de hardware."""
        self._last_action_timestamp = time.time()
