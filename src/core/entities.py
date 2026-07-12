from typing import Tuple


class BoundingBox:
    """Representa coordenadas espaciais imutáveis com inteligência de Grid (SQM)."""

    __slots__ = ("x1", "y1", "x2", "y2")

    def __init__(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2

    @property
    def bounds(self) -> Tuple[int, int, int, int]:
        """Retorna a tupla de coordenadas no formato esperado pelas bibliotecas de imagem."""
        return (self.x1, self.y1, self.x2, self.y2)

    @property
    def center(self) -> Tuple[int, int]:
        """Calcula e retorna o ponto central da área demarcada."""
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

    def expand_to_3x3_grid(self) -> "BoundingBox":
        """
        Gera um novo limite geográfico expandindo a área central (1 SQM)
        para englobar perfeitamente os 8 SQMs adjacentes (Grid 3x3).
        """
        width = self.x2 - self.x1
        height = self.y2 - self.y1

        # Expande exatamente 1 SQM de distância para cada direção cardinal
        new_x1 = self.x1 - width
        new_y1 = self.y1 - height
        new_x2 = self.x2 + width
        new_y2 = self.y2 + height

        return BoundingBox(new_x1, new_y1, new_x2, new_y2)
