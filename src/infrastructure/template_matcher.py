import os
import cv2
import numpy as np
from typing import List, Tuple
from PIL import Image
from src.core.interfaces import ITemplateMatcher


class OpenCVTemplateMatcher(ITemplateMatcher):
    """Motor Visual 1: Template Matching focado em formato e textura (Usado para o LOOT)."""

    def __init__(self, template_path: str, strict_mode: bool = False) -> None:
        if not os.path.exists(template_path):
            raise FileNotFoundError(
                f"Arquivo fisico ausente no diretorio especificado: {template_path}"
            )

        file_bytes = np.fromfile(template_path, dtype=np.uint8)
        raw_image = cv2.imdecode(file_bytes, cv2.IMREAD_UNCHANGED)

        if raw_image is None:
            raise ValueError(
                f"Arquivo localizado, porem corrompido ou formato invalido para decodificacao: {template_path}"
            )

        self._mask = None
        if len(raw_image.shape) == 3 and raw_image.shape[2] == 4:
            self._mask = raw_image[:, :, 3]
            self._template = raw_image[:, :, :3]
        else:
            self._template = raw_image

        self._match_method = (
            cv2.TM_CCOEFF_NORMED if strict_mode else cv2.TM_CCORR_NORMED
        )

    def find_matches(
        self, source_image: Image.Image, threshold: float
    ) -> List[Tuple[int, int]]:
        source_array = np.array(source_image)
        source_cv = cv2.cvtColor(source_array, cv2.COLOR_RGB2BGR)

        if self._mask is not None:
            result = cv2.matchTemplate(
                source_cv, self._template, self._match_method, mask=self._mask
            )
        else:
            result = cv2.matchTemplate(source_cv, self._template, self._match_method)

        y_coords, x_coords = np.where(result >= threshold)

        raw_points = []
        for y, x in zip(y_coords, x_coords):
            raw_points.append((x, y, result[y, x]))

        return self._cluster_close_points(raw_points)

    def _cluster_close_points(
        self, raw_points: List[Tuple[int, int, float]]
    ) -> List[Tuple[int, int]]:
        raw_points.sort(key=lambda pt: pt[2], reverse=True)

        accepted_centers = []
        template_height, template_width = self._template.shape[:2]
        min_distance = template_width // 2

        for pt_x, pt_y, score in raw_points:
            center_x = pt_x + (template_width // 2)
            center_y = pt_y + (template_height // 2)

            is_novel = True
            for ax, ay in accepted_centers:
                distance = ((center_x - ax) ** 2 + (center_y - ay) ** 2) ** 0.5
                if distance < min_distance:
                    is_novel = False
                    break

            if is_novel:
                accepted_centers.append((center_x, center_y))

        return accepted_centers


class OpenCVBlobWaypointLocator(ITemplateMatcher):
    """Motor Visual 2: Blob Detection focado em Bounding Box para detecção de micro-pixels (Anti-Gelo/Água)."""

    def __init__(self) -> None:
        pass

    def find_matches(
        self, source_image: Image.Image, threshold: float = 0.0
    ) -> List[Tuple[int, int]]:
        source_array = np.array(source_image)
        hsv_image = cv2.cvtColor(source_array, cv2.COLOR_RGB2HSV)

        # Espectro alargado para garantir a captura de tons pastéis ou vibrantes do azul
        lower_blue = np.array([90, 80, 80])
        upper_blue = np.array([135, 255, 255])

        mask = cv2.inRange(hsv_image, lower_blue, upper_blue)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        valid_centers = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)

            # MUDANÇA ARQUITETURAL: Em vez de contourArea, usamos a área do retângulo (w * h)
            box_area = w * h

            # FILTRO DE MICRO-MASSAS:
            # A interrogação tem footprint de ~ 5x7 pixels (Área 35).
            # w <= 15 e h <= 15 garante que rios finos e compridos sejam destruídos no filtro.
            if 5 <= box_area <= 150 and w <= 15 and h <= 15:
                aspect_ratio = float(w) / float(h)

                # Tolerância de formato elástico (0.3 a 3.0) para suportar a interrogação
                # que costuma ser mais alta do que larga.
                if 0.3 <= aspect_ratio <= 3.0:
                    center_x = x + (w // 2)
                    center_y = y + (h // 2)
                    valid_centers.append((center_x, center_y, 1.0))

        return self._cluster_close_points(valid_centers)

    def _cluster_close_points(
        self, raw_points: List[Tuple[int, int, float]]
    ) -> List[Tuple[int, int]]:
        accepted_centers = []
        min_distance = 7

        for pt_x, pt_y, _ in raw_points:
            is_novel = True
            for ax, ay in accepted_centers:
                distance = ((pt_x - ax) ** 2 + (pt_y - ay) ** 2) ** 0.5
                if distance < min_distance:
                    is_novel = False
                    break

            if is_novel:
                accepted_centers.append((pt_x, pt_y))

        return accepted_centers
