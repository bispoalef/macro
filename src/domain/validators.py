import gc
from typing import Iterator, Tuple
from PIL import Image
from src.core.interfaces import IColorValidator
import numpy as np


class OptimizedGreenValidator(IColorValidator):
    """Análise de cor baseada em processamento por geradores e short-circuit."""

    def has_target_color(self, image: Image.Image) -> bool:
        """Avalia a presença da cor com liberação imediata de memória não gerenciada."""
        with image:
            width, height = image.size
            pixel_map = image.load()

            has_green = any(
                self._is_green_dominant(r, g, b)
                for r, g, b in self._extract_pixels(pixel_map, width, height)
            )

        gc.collect()
        return has_green

    def _extract_pixels(
        self, pixel_map, width: int, height: int
    ) -> Iterator[Tuple[int, int, int]]:
        """Gerador de pixels com stride para redução de processamento espacial."""
        for y in range(0, height, 2):
            for x in range(0, width, 2):
                yield pixel_map[x, y]

    def _is_green_dominant(self, r: int, g: int, b: int) -> bool:
        """Avalia a dominância relativa do canal verde."""
        return g > 90 and g > (r + 25) and g > (b + 25)


class ActiveBattleValidator(IColorValidator):
    """Validador de espectro isolado focado na assinatura visual de engajamento (Vermelho Puro)."""

    def has_target_color(self, image: Image.Image) -> bool:
        """Processa a matriz RGB buscando bordas ou textos de alvo ativo (Red = 255)."""
        source_array = np.array(image)

        # Extração de canais de cor
        red_channel = source_array[:, :, 0]
        green_channel = source_array[:, :, 1]
        blue_channel = source_array[:, :, 2]

        # Filtro estrito: Vermelho altíssimo, com Verde e Azul quase nulos
        # Isso captura perfeitamente o quadrado vermelho de target e a fonte vermelha do nome
        combat_mask = (red_channel > 200) & (green_channel < 50) & (blue_channel < 50)

        return bool(np.any(combat_mask))
