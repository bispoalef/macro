import json
import os
import logging
from src.core.interfaces import IConfigRepository


class JsonConfigRepository(IConfigRepository):
    """Implementação concreta de persistência utilizando I/O em formato JSON."""

    def __init__(self, filepath: str) -> None:
        self._filepath = filepath

    def save(self, data: dict) -> None:
        """Serializa o dicionário de coordenadas no disco físico."""
        try:
            with open(self._filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            logging.info(f"Configurações salvas com sucesso em: {self._filepath}")
        except IOError as e:
            logging.error(f"Falha ao salvar arquivo de configuração: {e}")

    def load(self) -> dict:
        """Desserializa as coordenadas retornando um dicionário de estado."""
        if not os.path.exists(self._filepath):
            logging.warning("Nenhum arquivo de configuração prévio localizado.")
            return {}

        try:
            with open(self._filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except (IOError, json.JSONDecodeError) as e:
            logging.error(f"Falha ao ler arquivo de configuração: {e}")
            return {}
