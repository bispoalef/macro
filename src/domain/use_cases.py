import time
import math
from src.core.interfaces import IHIDController
import threading
import logging
from typing import Dict, Optional, Callable, Tuple, List
from src.core.fsm import AutomatonState
from src.core.entities import BoundingBox
from src.core.interfaces import (
    IScreenProvider,
    IColorValidator,
    ITemplateMatcher,
    IWindowMonitor,
    IHIDController,
    IConfigRepository,
)


class VisionScannerUseCase:
    """Pipeline de visão validando a cor alvo em uma área específica (Target/Heal)."""

    def __init__(
        self, screen_provider: IScreenProvider, color_validator: IColorValidator
    ) -> None:
        self._screen_provider = screen_provider
        self._color_validator = color_validator

    def check_alert_status(self, bbox: BoundingBox) -> bool:
        image = self._screen_provider.capture_area(bbox)
        return self._color_validator.has_target_color(image)


class LootScannerUseCase:
    """Pipeline de visão espacial para reconhecimento e varredura de padrões múltiplos."""

    def __init__(
        self, screen_provider: IScreenProvider, template_matcher: ITemplateMatcher
    ) -> None:
        self._screen_provider = screen_provider
        self._template_matcher = template_matcher

    def locate_loots(self, bbox: BoundingBox) -> List[Tuple[int, int]]:
        image = self._screen_provider.capture_area(bbox)
        with image:
            local_coords_list = self._template_matcher.find_matches(
                image, threshold=0.88
            )

        absolute_coords = []
        for local_x, local_y in local_coords_list:
            absolute_x = bbox.x1 + local_x
            absolute_y = bbox.y1 + local_y
            absolute_coords.append((absolute_x, absolute_y))

        return absolute_coords


class CavebotScannerUseCase:
    """Pipeline de navegação autônoma utilizando Rastreamento Espacial Contínuo (Spatial Tracking)."""

    def __init__(
        self, screen_provider: IScreenProvider, template_matcher: ITemplateMatcher
    ) -> None:
        self._screen_provider = screen_provider
        self._template_matcher = template_matcher
        self._locked_target_local: Optional[Tuple[int, int]] = None
        self._target_label = "A"
        self._arrival_tolerance = 8.0

    def locate_next_waypoint(self, bbox: BoundingBox) -> Optional[Tuple[int, int, str]]:
        image = self._screen_provider.capture_area(bbox)
        with image:
            coords = self._template_matcher.find_matches(image, threshold=0.85)

        if not coords:
            return None

        center_x = (bbox.x2 - bbox.x1) // 2
        center_y = (bbox.y2 - bbox.y1) // 2

        valid_waypoints = []
        for local_x, local_y in coords:
            if local_y < 25:
                continue
            dist = math.hypot(local_x - center_x, local_y - center_y)
            valid_waypoints.append((local_x, local_y, dist))

        if not valid_waypoints:
            return None

        if self._locked_target_local is None:
            valid_waypoints.sort(key=lambda w: w[2], reverse=True)
            self._locked_target_local = (valid_waypoints[0][0], valid_waypoints[0][1])

        best_match = None
        best_dist = float("inf")
        old_x, old_y = self._locked_target_local

        for wp in valid_waypoints:
            dist_to_old = math.hypot(wp[0] - old_x, wp[1] - old_y)
            if dist_to_old < best_dist:
                best_dist = dist_to_old
                best_match = wp

        if best_dist > 30.0:
            logging.warning("⚠️ Rota perdida por deslocamento brusco. Recalculando...")
            self._locked_target_local = None
            return None

        current_x, current_y, dist_to_center = best_match
        self._locked_target_local = (current_x, current_y)

        if dist_to_center <= self._arrival_tolerance:
            logging.warning(f"🎯 >>> CHEGOU NO PONTO {self._target_label}! <<<")

            if len(valid_waypoints) >= 2:
                valid_waypoints.sort(key=lambda w: w[2], reverse=True)
                next_wp = valid_waypoints[0]
                self._locked_target_local = (next_wp[0], next_wp[1])
                self._target_label = "B" if self._target_label == "A" else "A"
                logging.warning(
                    f"🔄 Invertendo a rota. Novo alvo cravado: PONTO {self._target_label}."
                )

                return (bbox.x1 + next_wp[0], bbox.y1 + next_wp[1], self._target_label)
            else:
                logging.info(
                    f"📍 PONTO {self._target_label} atingido. Aguardando outro aparecer..."
                )
                return None

        return (bbox.x1 + current_x, bbox.y1 + current_y, self._target_label)


class BattleListScannerUseCase:
    """Pipeline de visão de estado global responsável pelo bloqueio síncrono de operações conflitantes."""

    def __init__(
        self, screen_provider: IScreenProvider, color_validator: IColorValidator
    ) -> None:
        self._screen_provider = screen_provider
        self._validator = color_validator

    def is_battle_active(self, bbox: BoundingBox) -> bool:
        image = self._screen_provider.capture_area(bbox)
        return self._validator.has_target_color(image)


from src.core.interfaces import ITemplateMatcher


class ConditionScannerUseCase:
    """Pipeline de visão focado no monitoramento de ícones específicos via Reconhecimento de Padrões (OpenCV)."""

    def __init__(
        self, screen_provider: IScreenProvider, template_matcher: ITemplateMatcher
    ) -> None:
        self._screen_provider = screen_provider
        self._template_matcher = template_matcher

    def is_condition_active(self, bbox: BoundingBox) -> bool:
        """Busca a assinatura exata do ícone (ex: Bota Vermelha) ignorando outras cores ao redor."""
        image = self._screen_provider.capture_area(bbox)
        with image:
            # Threshold de 0.85 permite lidar com pequenas variações de opacidade/brilho do jogo
            matches = self._template_matcher.find_matches(image, threshold=0.85)

        return len(matches) > 0


class MacroOrchestratorUseCase:
    """Orquestrador principal que coordena a execução dos scanners e a injeção de hardware baseada em contexto."""

    def __init__(
        self,
        vision_scanner,
        loot_scanner,
        cavebot_scanner,
        battle_scanner,
        window_monitor,
        hid_controller: IHIDController,
        config_repository,
        target_title_getter,
        status_updater,
    ) -> None:
        self._vision_scanner = vision_scanner
        self._loot_scanner = loot_scanner
        self._cavebot_scanner = cavebot_scanner
        self._battle_scanner = battle_scanner
        self._window_monitor = window_monitor
        self._hid_controller = hid_controller
        self._config_repository = config_repository
        self._target_title_getter = target_title_getter
        self._status_updater = status_updater

        self._bboxes: Dict[int, Optional[BoundingBox]] = {
            1: None,
            2: None,
            3: None,
            4: None,
            5: None,
            6: None,
        }

        self._toggles = {1: True, 2: True, 3: True, 4: True, 6: True, "spells": True}
        self._spells: List[Dict] = []

        self._state = AutomatonState.STANDBY
        self._is_running = True
        self._is_paused = True
        self._total_clicks = 0
        self._last_walk_time = 0.0

    def set_anti_slowness_hotkey(self, hotkey: str) -> None:
        """Define e armazena a tecla de atalho para curar lentidão/paralisia."""
        self._anti_slowness_hotkey = hotkey

    def get_anti_slowness_hotkey(self) -> str:
        """Recupera a tecla de atalho definida para curar lentidão."""
        return getattr(self, "_anti_slowness_hotkey", "")

    def _execute_cavebot_navigation(
        self, window_rect: Tuple[int, int, int, int]
    ) -> None:
        """Delega a busca de waypoints para o scanner e invoca o hardware apenas em ambiente seguro."""
        waypoint = self._cavebot_scanner.find_next_waypoint(window_rect)

        if waypoint:
            target_x, target_y = waypoint
            self._hid_controller.click_and_restore(target_x, target_y, 1, area_id=2)
            logging.info(
                f"[CAVEBOT] Waypoint mapeado e clicado nas coordenadas: ({target_x}, {target_y})"
            )

    def start_background_task(self) -> None:
        """Inicializa a thread daemon isolada do contexto gráfico nativo."""
        threading.Thread(target=self._monitor_loop, daemon=True).start()

    def set_area(self, area_id: int, bbox: BoundingBox) -> None:
        """Registra e persiste o envelope geométrico limitador de uma área de análise."""
        self._bboxes[area_id] = bbox
        logging.info(f"Área {area_id} configurada: {bbox.bounds}")

    def toggle_module(self, module_id, state: bool) -> None:
        """Altera o bloqueio lógico individual de um módulo operacional."""
        self._toggles[module_id] = state
        logging.info(
            f"Módulo [{module_id}] alterado para: {'ATIVO' if state else 'INATIVO'}"
        )

    def add_spell(self, hotkey: str, cooldown: float) -> None:
        """Cadastra a métrica temporal de disparo e o mapeamento físico da habilidade."""
        self._spells.append(
            {"hotkey": hotkey, "cooldown": cooldown, "last_cast": 0.0, "active": True}
        )
        logging.info(f"Hotkey cadastrada: '{hotkey}' a cada {cooldown}s")

    def get_spells(self) -> List[Dict]:
        """Expõe a entidade de lista de habilidades como Data Transfer Object."""
        return self._spells

    def toggle_pause_state(self) -> None:
        """Inverte o estado global da Máquina de Estados Finita mediante confirmação de foco no alvo."""
        target = self._target_title_getter()
        if target and self._window_monitor.is_target_focused(target):
            self._is_paused = not self._is_paused
            status = "PAUSADO (Standby)" if self._is_paused else "ATIVO (FSM Rodando)"
            color = "red" if self._is_paused else "green"
            logging.warning(f"=== MACRO {status} ===")
            self._status_updater(status, color)

    def save_state(self) -> None:
        """Serializa a persistência das matrizes espaciais e configurações de atalho em JSON."""
        areas_payload = {
            str(k): v.bounds if v else None for k, v in self._bboxes.items()
        }
        spells_payload = [
            {"hotkey": s["hotkey"], "cooldown": s["cooldown"], "active": s["active"]}
            for s in self._spells
        ]
        payload = {"areas": areas_payload, "spells": spells_payload}
        self._config_repository.save(payload)

    def load_state(self) -> List[int]:
        """Deserializa o schema retrocompatível com instâncias legadas da estrutura."""
        data = self._config_repository.load()
        loaded_areas = []

        if "areas" in data:
            areas_data = data["areas"]
            spells_data = data.get("spells", [])
        else:
            areas_data = data
            spells_data = []

        for area_id_str, coords in areas_data.items():
            if coords:
                area_id = int(area_id_str)
                self._bboxes[area_id] = BoundingBox(*coords)
                loaded_areas.append(area_id)
                logging.info(f"Área {area_id} restaurada do save: {coords}")

        self._spells.clear()
        for sp in spells_data:
            hotkey_val = sp.get("hotkey", sp.get("text", ""))
            self.add_spell(hotkey_val, float(sp["cooldown"]))
            self._spells[-1]["active"] = sp.get("active", True)

        return loaded_areas

    def _monitor_loop(self) -> None:
        """Loop infinito de verificação de barramento, estado subjacente do SO e rastreamento de janela."""
        last_window_rect = None

        while self._is_running:
            target_title = self._target_title_getter()
            current_rect = self._window_monitor.get_window_rect(target_title)

            if current_rect and last_window_rect and current_rect != last_window_rect:
                self._shift_bboxes_on_window_move(last_window_rect, current_rect)
            last_window_rect = current_rect

            if self._is_paused:
                self._state = AutomatonState.STANDBY
                time.sleep(0.5)
                continue

            if self._window_monitor.is_target_focused(target_title):
                self._execute_fsm_cycle()

            time.sleep(0.3)

    def _shift_bboxes_on_window_move(
        self, old_rect: Tuple[int, int, int, int], new_rect: Tuple[int, int, int, int]
    ) -> None:
        """Calcula o deslocamento (delta) da janela do jogo e ajusta todas as áreas mapeadas automaticamente."""
        dx = new_rect[0] - old_rect[0]
        dy = new_rect[1] - old_rect[1]

        if dx == 0 and dy == 0:
            return

        logging.info(
            f"[ORQUESTRADOR] Janela movida (dx:{dx}, dy:{dy}). Reajustando áreas e salvando perfil..."
        )

        for area_id, bbox in self._bboxes.items():
            if bbox:
                x1, y1, x2, y2 = bbox.bounds
                self._bboxes[area_id] = BoundingBox(x1 + dx, y1 + dy, x2 + dx, y2 + dy)

        self.save_state()

    def execute_cycle(self) -> None:
        """Executa um ciclo completo de automação com validação de estado (debounce) para transição de alvos."""
        window_rect = self._window_monitor.get_window_rect(self._target_title_getter())
        if not window_rect:
            return

        has_active_target = self._battle_scanner.scan_for_targets(window_rect)

        if not has_active_target:
            self._await_target_transition_latency()

            is_state_confirmed = not self._battle_scanner.scan_for_targets(window_rect)

            if is_state_confirmed:
                self._execute_cavebot_navigation(window_rect)
            else:
                logging.info(
                    "[ORQUESTRADOR] Falso positivo de fim de batalha evitado. Novo alvo detectado após latência."
                )
                self._execute_combat_routine(window_rect)
        else:
            self._execute_combat_routine(window_rect)

    def _await_target_transition_latency(self) -> None:
        """Introduz uma janela temporal para acomodar o atraso do cliente do jogo na seleção automática de um novo alvo."""
        time.sleep(0.4)

    def _execute_combat_routine(self, window_rect: Tuple[int, int, int, int]) -> None:
        """Delega o fluxo de combate quando uma batalha está ativa."""
        pass

    def _execute_fsm_cycle(self) -> None:
        """Comanda a execução sequencial baseada em prioridade rígida da Máquina de Estados."""
        if self._process_spell_state():
            return

        if self._process_combat_state():
            self._state = AutomatonState.ENGAGING
            return

        if self._process_loot_state():
            self._state = AutomatonState.LOOTING
            return

        if self._process_navigation_state():
            self._state = AutomatonState.NAVIGATING
            return

        self._state = AutomatonState.STANDBY

    def _process_spell_state(self) -> bool:
        """Controla o dispatching cíclico de atalhos e invalida temporizadores vencidos."""
        if not self._toggles.get("spells", True):
            return False

        current_time = time.time()
        for spell in self._spells:
            if spell["active"] and (
                current_time - spell["last_cast"] >= spell["cooldown"]
            ):
                logging.warning(f"[SPELLS] Pressionando hotkey: {spell['hotkey']}")
                self._hid_controller.press_hotkey(spell["hotkey"])
                spell["last_cast"] = current_time
                return True
        return False

    def _process_combat_state(self) -> bool:
        """Avalia buffers multitarefa focados na supressão ou engajamento de alvos hostis."""
        engaged = False
        for area_id in [1, 2, 6]:
            if not self._toggles.get(area_id, True):
                continue

            bbox = self._bboxes.get(area_id)
            if bbox and not self._vision_scanner.check_alert_status(bbox):
                logging.warning(f"[ÁREA {area_id}] Status: ALERTA COMBATE.")
                self._total_clicks += 1
                self._hid_controller.click_and_restore(
                    bbox.center[0], bbox.center[1], self._total_clicks, area_id
                )
                time.sleep(0.3)
                engaged = True
        return engaged

    def _process_loot_state(self) -> bool:
        """Coordena o descarte espacial de falsos positivos na varredura de contorno baseada na grade."""
        if not self._toggles.get(3, True):
            return False

        bbox = self._bboxes.get(3)
        if not bbox:
            return False

        loots = self._loot_scanner.locate_loots(bbox)
        if loots:
            for tx, ty in loots:
                logging.warning(f"[ÁREA 3] Status: LOOT ENCONTRADO.")
                self._total_clicks += 1
                self._hid_controller.right_click_and_restore(
                    tx, ty, self._total_clicks, 3
                )
                time.sleep(0.2)
            return True
        return False

    def _process_navigation_state(self) -> bool:
        """Direciona a patrulha e rastreamento global sob cadeado hierárquico estrito com debounce de batalha."""
        if not self._toggles.get(4, True):
            return False

        battle_bbox = self._bboxes.get(5)
        if battle_bbox:
            if self._battle_scanner.is_battle_active(battle_bbox):
                return False

            self._await_target_transition_latency()

            if self._battle_scanner.is_battle_active(battle_bbox):
                logging.info(
                    "[CAVEBOT] Falso positivo de fim de batalha evitado. Troca de alvo em andamento."
                )
                return False

        bbox = self._bboxes.get(4)
        if not bbox:
            return False

        current_time = time.time()
        if current_time - self._last_walk_time > 2.5:
            waypoint_data = self._cavebot_scanner.locate_next_waypoint(bbox)
            if waypoint_data:
                target_x, target_y, label = waypoint_data
                logging.warning(f"[ÁREA 4] CAVEBOT ATIVO | Ponto {label}.")
                self._total_clicks += 1
                self._hid_controller.click_and_restore(
                    target_x, target_y, self._total_clicks, 4
                )
                self._last_walk_time = current_time
                return True
        return False
