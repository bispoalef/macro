import logging
import sys
from pathlib import Path

from src.infrastructure.window_monitor import ProcessDPIAwareness, PyGetWindowMonitor
from src.infrastructure.screen_provider import PillowScreenProvider
from src.infrastructure.hid_controller import PyAutoGuiMouseController
from src.infrastructure.template_matcher import (
    OpenCVTemplateMatcher,
    OpenCVBlobWaypointLocator,
)
from src.infrastructure.repositories import JsonConfigRepository
from src.domain.validators import OptimizedGreenValidator, ActiveBattleValidator

from src.domain.use_cases import (
    VisionScannerUseCase,
    LootScannerUseCase,
    CavebotScannerUseCase,
    BattleListScannerUseCase,
    MacroOrchestratorUseCase,
)
from src.presentation.ui_components import AppUI

logging.basicConfig(
    level=logging.INFO, format="[%(asctime)s] %(message)s", datefmt="%H:%M:%S"
)


def get_resource_path() -> Path:
    """Resolve a extração de arquivos estáticos em ambiente de compilação temporária."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def get_persistent_path() -> Path:
    """Garante que dados salvos pelo usuário sejam escritos ao lado do executável."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def build_orchestrator(target_getter, status_updater) -> MacroOrchestratorUseCase:
    """Composition Root responsável pela montagem do grafo de dependências do sistema."""
    screen_provider = PillowScreenProvider()

    color_validator = OptimizedGreenValidator()
    red_validator = ActiveBattleValidator()

    vision_scanner = VisionScannerUseCase(screen_provider, color_validator)
    battle_scanner = BattleListScannerUseCase(screen_provider, red_validator)

    resource_root = get_resource_path()
    persistent_root = get_persistent_path()

    template_loot_path = resource_root / "assets" / "loot_closed.png"
    config_path = persistent_root / "profile.json"

    loot_matcher = OpenCVTemplateMatcher(str(template_loot_path), strict_mode=True)
    waypoint_matcher = OpenCVBlobWaypointLocator()

    loot_scanner = LootScannerUseCase(screen_provider, loot_matcher)
    cavebot_scanner = CavebotScannerUseCase(screen_provider, waypoint_matcher)

    window_monitor = PyGetWindowMonitor()
    hid_controller = PyAutoGuiMouseController()
    config_repo = JsonConfigRepository(str(config_path))

    return MacroOrchestratorUseCase(
        vision_scanner=vision_scanner,
        loot_scanner=loot_scanner,
        cavebot_scanner=cavebot_scanner,
        battle_scanner=battle_scanner,
        window_monitor=window_monitor,
        hid_controller=hid_controller,
        config_repository=config_repo,
        target_title_getter=target_getter,
        status_updater=status_updater,
    )


def main() -> None:
    """Ponto de entrada do runtime da aplicação com injeção de assets."""
    ProcessDPIAwareness.enable()
    window_monitor = PyGetWindowMonitor()

    # Esta linha garante que o caminho da imagem seja relativo ao binário,
    # funcionando tanto em ambiente de desenvolvimento quanto em .exe
    logo_path = get_resource_path() / "assets" / "logo.png"

    app = AppUI(
        window_monitor=window_monitor,
        orchestrator_builder=build_orchestrator,
        logo_path=str(logo_path),
    )
    app.mainloop()


if __name__ == "__main__":
    main()
