import abc
from typing import List, Tuple
from PIL import Image
from src.core.entities import BoundingBox


class IScreenProvider(abc.ABC):
    """Contrato de inversão de dependência para captura de tela."""

    @abc.abstractmethod
    def capture_area(self, bbox: BoundingBox) -> Image.Image:
        pass


class IColorValidator(abc.ABC):
    """Contrato de inversão de dependência para análise de cores."""

    @abc.abstractmethod
    def has_target_color(self, image: Image.Image) -> bool:
        pass


class ITemplateMatcher(abc.ABC):
    """Contrato para algoritmos de visão computacional baseados em correspondência de padrões."""

    @abc.abstractmethod
    def find_matches(
        self, source_image: Image.Image, threshold: float
    ) -> List[Tuple[int, int]]:
        pass


class IWindowMonitor(abc.ABC):
    """Contrato para monitoramento de janelas do sistema operacional."""

    @abc.abstractmethod
    def is_target_focused(self, target_title: str) -> bool:
        pass

    @abc.abstractmethod
    def get_active_window_titles(self) -> List[str]:
        pass


class IHIDController(abc.ABC):
    """Contrato para injeção de eventos de hardware."""

    @abc.abstractmethod
    def click_and_restore(self, x: int, y: int, click_count: int, area_id: int) -> None:
        pass

    @abc.abstractmethod
    def right_click_and_restore(
        self, x: int, y: int, click_count: int, area_id: int
    ) -> None:
        pass


class IConfigRepository(abc.ABC):
    """Contrato de domínio para persistência de estado (I/O)."""

    @abc.abstractmethod
    def save(self, data: dict) -> None:
        pass

    @abc.abstractmethod
    def load(self) -> dict:
        pass
