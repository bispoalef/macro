import tkinter as tk
import customtkinter as ctk
from typing import Callable, Optional, Tuple
import keyboard
from PIL import Image
from src.core.entities import BoundingBox


class ToolTip:
    def __init__(self, widget: ctk.CTkBaseClass, text: str) -> None:
        self.widget = widget
        self.text = text
        self.tooltip_window = None
        self.widget.bind("<Enter>", self.show_tooltip)
        self.widget.bind("<Leave>", self.hide_tooltip)

    def show_tooltip(self, event=None) -> None:
        x, y, cx, cy = self.widget.bbox("insert")
        x = x + self.widget.winfo_rootx() + 25
        y = y + cy + self.widget.winfo_rooty() + 25

        self.tooltip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tw.attributes("-topmost", True)

        label = tk.Label(
            tw,
            text=self.text,
            justify="left",
            background="#1E1E1E",
            foreground="#D4AF37",
            relief="solid",
            borderwidth=1,
            font=("Arial", 10, "normal"),
            padx=5,
            pady=3,
        )
        label.pack(ipadx=1)

    def hide_tooltip(self, event=None) -> None:
        if self.tooltip_window:
            self.tooltip_window.destroy()
        self.tooltip_window = None


class FloatingBubble(ctk.CTkToplevel):
    """Representação minimizada da interface na forma de uma bolha flutuante (Overlay)."""

    def __init__(
        self,
        master: ctk.CTk,
        logo_img: Optional[ctk.CTkImage],
        window_monitor,
        target_getter: Callable[[], str],
        orchestrator,
    ) -> None:
        super().__init__(master)
        self.overrideredirect(True)

        saved_pos = getattr(master, "_bubble_position", "+100+100")
        self.geometry(f"90x90{saved_pos}")

        self.attributes("-topmost", True)

        transparent_key = "#000001"
        self.attributes("-transparentcolor", transparent_key)
        self.configure(fg_color=transparent_key)

        self._drag_start_x = 0
        self._drag_start_y = 0
        self._initial_click_x = 0
        self._initial_click_y = 0
        self._is_dragging = False
        self._is_visible = True

        self._safe_image = logo_img
        self._window_monitor = window_monitor
        self._target_getter = target_getter
        self._orchestrator = orchestrator

        # Moldura circular que atuará como o indicador visual (Aura/Borda)
        self._border_frame = ctk.CTkFrame(
            self,
            width=90,
            height=90,
            corner_radius=45,  # Círculo perfeito
            fg_color=transparent_key,
            bg_color=transparent_key,
            border_width=3,
            border_color="#FF4C4C",  # Inicia vermelho (pausado)
        )
        self._border_frame.pack(expand=True, fill="both")
        self._border_frame.pack_propagate(False)

        self._label = ctk.CTkLabel(
            self._border_frame,
            text="🤖" if not logo_img else "",
            image=self._safe_image,
            fg_color=transparent_key,
            bg_color=transparent_key,
        )
        # O FIX ESTÁ AQUI: padx e pady impedem que a imagem seja desenhada por cima da borda
        self._label.pack(expand=True, fill="both", padx=6, pady=6)

        ToolTip(self._border_frame, "Clique para restaurar.\nArraste para mover.")

        for widget in (self._label, self._border_frame):
            widget.bind("<ButtonPress-1>", self._start_move)
            widget.bind("<B1-Motion>", self._do_move)
            widget.bind("<ButtonRelease-1>", self._on_release)

        self._check_visibility()

    def _check_visibility(self) -> None:
        """Loop de background da UI. Controla a visibilidade baseada no foco e atualiza a cor de status."""
        target = self._target_getter()
        is_focused = target and self._window_monitor.is_target_focused(target)

        if is_focused and not self._is_visible:
            self.deiconify()
            self._is_visible = True
        elif not is_focused and self._is_visible:
            self.withdraw()
            self._is_visible = False

        if self._is_visible and self._orchestrator:
            is_paused = getattr(self._orchestrator, "_is_paused", True)
            new_color = "#FF4C4C" if is_paused else "#2ECC71"

            if self._border_frame.cget("border_color") != new_color:
                self._border_frame.configure(border_color=new_color)

        self.after(500, self._check_visibility)

    def _start_move(self, event) -> None:
        self._initial_click_x = event.x_root
        self._initial_click_y = event.y_root
        self._drag_start_x = event.x_root - self.winfo_x()
        self._drag_start_y = event.y_root - self.winfo_y()
        self._is_dragging = False

    def _do_move(self, event) -> None:
        dist_x = abs(event.x_root - self._initial_click_x)
        dist_y = abs(event.y_root - self._initial_click_y)

        if dist_x > 5 or dist_y > 5:
            self._is_dragging = True
            x = event.x_root - self._drag_start_x
            y = event.y_root - self._drag_start_y
            self.geometry(f"+{x}+{y}")

    def _on_release(self, event) -> None:
        if not self._is_dragging:
            self._restore()
        else:
            if hasattr(self.master, "_bubble_position"):
                self.master._bubble_position = f"+{self.winfo_x()}+{self.winfo_y()}"
        self._is_dragging = False

    def _restore(self) -> None:
        self.master.deiconify()
        self.destroy()


class SelectionOverlay(ctk.CTkToplevel):
    def __init__(
        self, master: ctk.CTk, on_complete_callback: Callable[[BoundingBox], None]
    ) -> None:
        super().__init__(master)
        self._on_complete_callback = on_complete_callback
        self._start_x = 0
        self._start_y = 0
        self._current_rect = None

        self.attributes("-alpha", 0.3)
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.configure(cursor="cross")

        self._canvas = tk.Canvas(self, cursor="cross", bg="gray")
        self._canvas.pack(fill="both", expand=True)

        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)

    def _on_press(self, event) -> None:
        self._start_x = event.x
        self._start_y = event.y
        self._current_rect = self._canvas.create_rectangle(
            self._start_x,
            self._start_y,
            self._start_x,
            self._start_y,
            outline="#D4AF37",
            width=3,
            fill="black",
        )

    def _on_drag(self, event) -> None:
        self._canvas.coords(
            self._current_rect, self._start_x, self._start_y, event.x, event.y
        )

    def _on_release(self, event) -> None:
        x1, y1 = min(self._start_x, event.x), min(self._start_y, event.y)
        x2, y2 = max(self._start_x, event.x), max(self._start_y, event.y)
        self.destroy()
        self._on_complete_callback(BoundingBox(x1, y1, x2, y2))


class FixedStampOverlay(ctk.CTkToplevel):
    def __init__(
        self,
        master: ctk.CTk,
        width: int,
        height: int,
        outline_color: str,
        on_complete_callback: Callable[[BoundingBox], None],
    ) -> None:
        super().__init__(master)
        self._on_complete_callback = on_complete_callback
        self._width = width
        self._height = height
        self._outline_color = outline_color
        self._current_rect = None
        self._last_x = 0
        self._last_y = 0

        self.attributes("-alpha", 0.4)
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)

        self._canvas = tk.Canvas(self, cursor="none", bg="gray")
        self._canvas.pack(fill="both", expand=True)

        self._canvas.bind("<Motion>", self._on_hover)
        self._canvas.bind("<ButtonPress-1>", self._on_click)
        self.bind("<KeyPress>", self._on_key_press)
        self.focus_force()

    def _on_hover(self, event) -> None:
        self._last_x = event.x
        self._last_y = event.y
        self._update_rect()

    def _on_key_press(self, event) -> None:
        step_w = int(self._width * 0.1)
        step_h = int(self._height * 0.1)
        if step_w < 1:
            step_w = 1
        if step_h < 1:
            step_h = 1

        if event.char in ["+", "="]:
            self._width += step_w
            self._height += step_h
        elif event.char in ["-", "_"]:
            if self._width > step_w * 2:
                self._width -= step_w
                self._height -= step_h
        self._update_rect()

    def _update_rect(self) -> None:
        hw, hh = self._width // 2, self._height // 2
        x1, y1 = self._last_x - hw, self._last_y - hh
        x2, y2 = self._last_x + hw, self._last_y + hh

        if self._current_rect:
            self._canvas.coords(self._current_rect, x1, y1, x2, y2)
        else:
            self._current_rect = self._canvas.create_rectangle(
                x1, y1, x2, y2, outline=self._outline_color, width=3, fill="black"
            )

    def _on_click(self, _) -> None:
        hw, hh = self._width // 2, self._height // 2
        self.destroy()
        self._on_complete_callback(
            BoundingBox(
                self._last_x - hw,
                self._last_y - hh,
                self._last_x + hw,
                self._last_y + hh,
            )
        )


class SpellManagerOverlay(ctk.CTkToplevel):
    def __init__(self, master: ctk.CTk, orchestrator) -> None:
        super().__init__(master)
        self.title("Gerenciador de Spells")
        self.geometry("320x420")
        self.configure(fg_color="#1E1E1E")

        self.transient(master)
        self.attributes("-topmost", True)
        self.grab_set()
        self.focus_force()

        self._orchestrator = orchestrator

        input_frame = ctk.CTkFrame(self, fg_color="#2B2B2B")
        input_frame.pack(pady=10, padx=10, fill="x")

        self._spell_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Hotkey (ex: F1, 1, r)",
            border_color="#D4AF37",
        )
        self._spell_entry.pack(pady=5, fill="x", padx=5)

        self._cd_entry = ctk.CTkEntry(
            input_frame, placeholder_text="Tempo (ex: 2.5) seg", border_color="#D4AF37"
        )
        self._cd_entry.pack(pady=5, fill="x", padx=5)

        btn_add = ctk.CTkButton(
            input_frame,
            text="Adicionar Hotkey",
            text_color="white",
            fg_color="#004D8C",
            hover_color="#002D5A",
            command=self._add_spell,
        )
        btn_add.pack(pady=10, fill="x", padx=5)

        self._list_frame = ctk.CTkScrollableFrame(
            self, label_text="Hotkeys Ativas", fg_color="#2B2B2B"
        )
        self._list_frame.pack(pady=5, padx=10, fill="both", expand=True)
        self._refresh_list()

    def _add_spell(self) -> None:
        spell_text = self._spell_entry.get()
        try:
            cooldown = float(self._cd_entry.get())
            if spell_text:
                self._orchestrator.add_spell(spell_text, cooldown)
                self._spell_entry.delete(0, "end")
                self._cd_entry.delete(0, "end")
                self._refresh_list()
        except ValueError:
            pass

    def _refresh_list(self) -> None:
        for widget in self._list_frame.winfo_children():
            widget.destroy()

        for idx, spell in enumerate(self._orchestrator.get_spells()):
            row = ctk.CTkFrame(self._list_frame, fg_color="transparent")
            row.pack(fill="x", pady=2)

            lbl = ctk.CTkLabel(
                row,
                text=f"Tecla: {spell['hotkey']} ({spell['cooldown']}s)",
                width=120,
                anchor="w",
                text_color="#E0E0E0",
            )
            lbl.pack(side="left")

            switch = ctk.CTkSwitch(
                row,
                text="",
                width=40,
                progress_color="#D4AF37",
                command=lambda s=spell, sw=row: self._toggle_individual_spell(
                    s, sw.winfo_children()[1]
                ),
            )
            if spell["active"]:
                switch.select()
            switch.pack(side="right")

    def _toggle_individual_spell(self, spell: dict, switch: ctk.CTkSwitch) -> None:
        spell["active"] = switch.get() == 1


class AppUI(ctk.CTk):
    """Interface gráfica principal baseada em CustomTkinter com persistência de estado e atalhos globais."""

    def __init__(
        self,
        window_monitor,
        orchestrator_builder: Callable,
        logo_path: Optional[str] = None,
    ) -> None:
        super().__init__()
        self.title("CleanBot Studio")
        self.geometry("380x780")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.95)

        # Estado de memória para a posição da bolha flutuante
        self._bubble_position = "+100+100"

        self.configure(fg_color="#1E1E1E")
        self._window_monitor = window_monitor

        self._logo_img = None
        if logo_path:
            try:
                pil_image = Image.open(logo_path)
                self._logo_img = ctk.CTkImage(
                    light_image=pil_image, dark_image=pil_image, size=(80, 80)
                )
            except Exception:
                pass

        header_frame = ctk.CTkFrame(self, fg_color="#2B2B2B", corner_radius=0)
        header_frame.pack(fill="x", pady=(0, 10))

        if self._logo_img:
            pil_header = Image.open(logo_path)
            header_img = ctk.CTkImage(
                light_image=pil_header, dark_image=pil_header, size=(45, 45)
            )
            ctk.CTkLabel(header_frame, text="", image=header_img).pack(
                side="left", padx=10, pady=5
            )

        ctk.CTkLabel(
            header_frame,
            text="CleanBot Studio",
            text_color="#D4AF37",
            font=("Arial", 18, "bold"),
        ).pack(side="left")

        btn_minimize = ctk.CTkButton(
            header_frame,
            text="➖",
            width=30,
            height=30,
            fg_color="#4A4A4A",
            hover_color="#D4AF37",
            command=self._minimize_to_bubble,
        )
        btn_minimize.pack(side="right", padx=10)
        ToolTip(btn_minimize, "Minimizar para Bolha Flutuante")

        self._window_selector = ctk.CTkComboBox(
            self,
            values=self._window_monitor.get_active_window_titles(),
            width=320,
            border_color="#004D8C",
            button_color="#004D8C",
        )
        self._window_selector.pack(pady=5)

        self._orchestrator = orchestrator_builder(
            self._window_selector.get, self._update_ui_status
        )

        self._status_label = ctk.CTkLabel(
            self,
            text="PAUSADO (Standby)",
            text_color="#FF4C4C",
            font=("Arial", 16, "bold"),
        )
        self._status_label.pack(pady=2)

        ctk.CTkLabel(
            self,
            text="Atalho Global: [ CTRL + ESPAÇO ]",
            text_color="#888888",
            font=("Arial", 11),
        ).pack(pady=(0, 5))

        modules_frame = ctk.CTkFrame(self, fg_color="transparent")
        modules_frame.pack(pady=2, padx=10, fill="x")

        self._btn_area1 = self._build_module_row(
            modules_frame, "Seguir", 1, "Clica no alvo selecionado na tela de jogo."
        )
        self._btn_area2 = self._build_module_row(
            modules_frame, "Target Help", 2, "Ajuda atacando ou selecionando monstros."
        )
        self._btn_area6 = self._build_module_row(
            modules_frame, "Shooter Helper", 6, "Atira runas ou magias em área na tela."
        )
        self._btn_area3 = self._build_module_row(
            modules_frame, "Auto Loot", 3, "Varre uma grade 3x3 recolhendo espólios."
        )
        self._btn_area4 = self._build_module_row(
            modules_frame, "Cavebot", 4, "Patrulha autonôma pelo minimapa."
        )

        battle_frame = ctk.CTkFrame(modules_frame, fg_color="transparent")
        battle_frame.pack(fill="x", pady=(0, 5), padx=30)
        self._btn_battle = ctk.CTkButton(
            battle_frame,
            text="↳ Mapear Battle",
            height=24,
            fg_color="#333333",
            hover_color="#004D8C",
            text_color="white",
            command=lambda: self._start_selection(5),
        )
        self._btn_battle.pack(side="left", fill="x", expand=True)
        ToolTip(
            self._btn_battle,
            "Trava de Segurança: Obriga o Cavebot a pausar se houver monstros.",
        )

        self._btn_area7, self._entry_area7 = self._build_hotkey_module_row(
            modules_frame,
            "Anti-Lentidão",
            7,
            "Mapeia a barra de status (118x25) e dispara a hotkey ao encontrar a Bota Vermelha.",
        )

        ctk.CTkLabel(self, text="--- Auto Hotkeys ---", text_color="#888888").pack(
            pady=(5, 2)
        )
        spell_frame = ctk.CTkFrame(self, fg_color="transparent")
        spell_frame.pack(fill="x", pady=2, padx=15)

        btn_spell = ctk.CTkButton(
            spell_frame,
            text="Config. Hotkeys",
            width=180,
            fg_color="#004D8C",
            hover_color="#002D5A",
            text_color="white",
            command=self._open_spell_manager,
        )
        btn_spell.pack(side="left", padx=5)

        self._spell_switch = ctk.CTkSwitch(
            spell_frame,
            text="",
            width=50,
            progress_color="#D4AF37",
            command=lambda: self._orchestrator.toggle_module(
                "spells", self._spell_switch.get()
            ),
        )
        self._spell_switch.select()
        self._spell_switch.pack(side="right", padx=5)

        config_frame = ctk.CTkFrame(self, fg_color="transparent")
        config_frame.pack(pady=10, fill="x", padx=10)
        ctk.CTkButton(
            config_frame,
            text="Carregar",
            fg_color="#333333",
            hover_color="#004D8C",
            command=self._load_config,
        ).pack(side="left", expand=True, padx=5)
        ctk.CTkButton(
            config_frame,
            text="Salvar",
            fg_color="#333333",
            hover_color="#D4AF37",
            command=self._save_config,
        ).pack(side="left", expand=True, padx=5)

        keyboard.add_hotkey(
            "ctrl+space", lambda: self._orchestrator.toggle_pause_state()
        )
        self._orchestrator.start_background_task()

    def _minimize_to_bubble(self) -> None:
        self.withdraw()
        FloatingBubble(
            self,
            self._logo_img,
            self._window_monitor,
            self._window_selector.get,
            self._orchestrator,  # Passando o orquestrador para a bolha
        )

    def _build_module_row(self, parent, text, area_id, tooltip_text) -> ctk.CTkButton:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=2, padx=5)

        btn = ctk.CTkButton(
            frame,
            text=f"Mapear {text}",
            width=180,
            fg_color="#004D8C",
            hover_color="#002D5A",
            text_color="white",
            command=lambda: self._start_selection(area_id),
        )
        btn.pack(side="left", padx=5)
        ToolTip(btn, tooltip_text)

        switch = ctk.CTkSwitch(
            frame,
            text="",
            width=50,
            progress_color="#D4AF37",
            command=lambda: self._orchestrator.toggle_module(area_id, switch.get()),
        )
        switch.select()
        switch.pack(side="right", padx=5)

        return btn

    def _build_hotkey_module_row(
        self, parent, text, area_id, tooltip_text
    ) -> Tuple[ctk.CTkButton, ctk.CTkEntry]:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=2, padx=5)

        btn = ctk.CTkButton(
            frame,
            text=f"Mapear {text}",
            width=130,
            fg_color="#004D8C",
            hover_color="#002D5A",
            text_color="white",
            command=lambda: self._start_selection(area_id),
        )
        btn.pack(side="left", padx=5)
        ToolTip(btn, tooltip_text)

        entry = ctk.CTkEntry(
            frame, width=45, placeholder_text="Tecla", border_color="#004D8C"
        )
        entry.pack(side="left", padx=5)

        entry.bind(
            "<KeyRelease>",
            lambda e: self._orchestrator.set_anti_slowness_hotkey(entry.get()),
        )

        switch = ctk.CTkSwitch(
            frame,
            text="",
            width=40,
            progress_color="#D4AF37",
            command=lambda: self._orchestrator.toggle_module(area_id, switch.get()),
        )
        switch.select()
        switch.pack(side="right", padx=5)

        return btn, entry

    def _open_spell_manager(self) -> None:
        SpellManagerOverlay(self, self._orchestrator)

    def _update_ui_status(self, text: str, color: str) -> None:
        color_hex = "#2ECC71" if color == "green" else "#FF4C4C"
        self._status_label.configure(text=text, text_color=color_hex)

    def _start_selection(self, area_id: int) -> None:
        self.withdraw()
        if area_id == 4:
            FixedStampOverlay(
                self,
                190,
                160,
                "#004D8C",
                lambda bbox: self._on_selection_complete(area_id, bbox),
            )
        elif area_id == 7:
            FixedStampOverlay(
                self,
                118,
                25,
                "#D4AF37",
                lambda bbox: self._on_selection_complete(area_id, bbox),
            )
        else:
            SelectionOverlay(
                self, lambda bbox: self._on_selection_complete(area_id, bbox)
            )

    def _on_selection_complete(self, area_id: int, bbox: BoundingBox) -> None:
        self.deiconify()
        if area_id == 3:
            self._orchestrator.set_area(area_id, bbox.expand_to_3x3_grid())
            self._btn_area3.configure(
                text="Loot (3x3) ✓", fg_color="#D4AF37", text_color="black"
            )
        else:
            self._orchestrator.set_area(area_id, bbox)
            btn_map = {
                1: self._btn_area1,
                2: self._btn_area2,
                3: self._btn_area3,
                4: self._btn_area4,
                5: self._btn_battle,
                6: self._btn_area6,
                7: self._btn_area7,
            }
            if area_id in btn_map:
                btn = btn_map[area_id]
                btn.configure(
                    text=f"{btn.cget('text').split(' ✓')[0]} ✓",
                    fg_color="#D4AF37",
                    text_color="black",
                )

    def _save_config(self) -> None:
        self._orchestrator.save_state()

    def _load_config(self) -> None:
        loaded = self._orchestrator.load_state()
        btn_map = {
            1: self._btn_area1,
            2: self._btn_area2,
            3: self._btn_area3,
            4: self._btn_area4,
            5: self._btn_battle,
            6: self._btn_area6,
            7: self._btn_area7,
        }
        for aid in loaded:
            if aid in btn_map:
                btn = btn_map[aid]
                btn.configure(
                    text=f"{btn.cget('text').split(' ✓')[0]} ✓",
                    fg_color="#D4AF37",
                    text_color="black",
                )

        if self._orchestrator.get_anti_slowness_hotkey():
            self._entry_area7.delete(0, "end")
            self._entry_area7.insert(0, self._orchestrator.get_anti_slowness_hotkey())
