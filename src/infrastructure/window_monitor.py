import ctypes
import pygetwindow as gw
from typing import List
from src.core.interfaces import IWindowMonitor


class ProcessDPIAwareness:
    """Contorno do scaling nativo do Windows em nível de sistema."""

    @staticmethod
    def enable() -> None:
        """Força o bypass de DPI awareness no binário Python ativo."""
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


class PyGetWindowMonitor(IWindowMonitor):
    """Implementação concreta de monitoramento de janelas utilizando PyGetWindow."""

    def is_target_focused(self, target_title: str) -> bool:
        """Valida se a janela em foco atual corresponde ao alvo configurado."""
        if not target_title:
            return False
        active_window = gw.getActiveWindow()
        return active_window is not None and target_title in active_window.title

    def get_active_window_titles(self) -> List[str]:
        """Lista os títulos das janelas abertas atualmente no desktop."""
        return [w.title for w in gw.getAllWindows() if w.title]
