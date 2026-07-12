from PIL import ImageGrab, Image
from src.core.interfaces import IScreenProvider
from src.core.entities import BoundingBox


class PillowScreenProvider(IScreenProvider):
    """Implementação concreta de captura de tela utilizando Pillow."""

    def capture_area(self, bbox: BoundingBox) -> Image.Image:
        """Captura e converte a imagem delimitada para o espectro visível."""
        return ImageGrab.grab(bbox=bbox.bounds).convert("RGB")
