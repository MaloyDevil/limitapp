"""
LimitApp - Мобильный калькулятор и умный интерактивный репетитор по математическому анализу
Создатель: Нарницкий Роман (никнейм Syrok)
Стек: Python, SymPy, Flet (Material 3 / Flutter Engine), Google Gemini API
Версия: 1.8.0 (Studio UI Redesign)
"""

import sys
import os
import io
import json
import random
import webbrowser
from datetime import datetime
import flet as ft

import engine
import presets
import gemini_solver

_base_dir = os.path.dirname(os.path.abspath(__file__))
ICON_PNG = os.path.join(_base_dir, "icon.png") if os.path.exists(os.path.join(_base_dir, "icon.png")) else os.path.join(_base_dir, "assets", "icon.png")
ICON_ICO = os.path.join(_base_dir, "icon.ico") if os.path.exists(os.path.join(_base_dir, "icon.ico")) else os.path.join(_base_dir, "assets", "icon.ico")
ICON_PATH = ICON_PNG if os.path.exists(ICON_PNG) else (ICON_ICO if os.path.exists(ICON_ICO) else "")

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".limitapp_config.json")

# Centralized Deep Obsidian Studio Palette
PALETTE = {
    "bg": "#090D16",
    "card": "#111827",
    "surface": "#162032",
    "surface_alt": "#1B2840",
    "border": "#22304A",
    "border_strong": "#334155",
    "primary": "#2563EB",
    "primary_soft": "#172554",
    "accent": "#38BDF8",
    "accent_soft": "#0C2548",
    "indigo": "#818CF8",
    "indigo_soft": "#1E1B4B",
    "success": "#10B981",
    "success_soft": "#064E3B",
    "warning": "#F59E0B",
    "warning_soft": "#451A03",
    "danger": "#EF4444",
    "danger_soft": "#3B0D14",
    "purple": "#A78BFA",
    "purple_soft": "#2E1065",
    "text": "#F8FAFC",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
}


class _DirState:
    """Lightweight state holder for limit direction (replaces redundant Dropdown)."""
    def __init__(self, value: str = "+-"):
        self.value = value


class LimitApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.history = []
        self.history_filter = "all"  # "all" or "fav"
        self.handbook_search_query = ""
        self.handbook_category_filter = "Все"
        self.active_keypad_tab = "basic"  # "basic" or "func"
        self.current_tab_idx = 0

        # Dictionaries to track quick-selector chips for active state highlights
        self.var_chip_widgets = {}
        self.point_chip_widgets = {}
        self.dir_chip_widgets = {}

        # Cached last calculation result
        self.last_res = None

        # Load configuration (Gemini API key & selected model)
        self.gemini_api_key, self.gemini_model = self.load_config()

        # Configure window & page
        self.page.title = "LimitApp | Умный репетитор и калькулятор пределов"
        if hasattr(self.page, "window"):
            self.page.window.width = 440
            self.page.window.height = 900
            self.page.window.min_width = 360
            self.page.window.min_height = 640
            self.page.window.resizable = True
            try:
                if os.path.exists(ICON_ICO):
                    self.page.window.icon = ICON_ICO
                elif os.path.exists(ICON_PNG):
                    self.page.window.icon = ICON_PNG
            except Exception:
                pass

        dark_color_scheme = ft.ColorScheme(
            primary=PALETTE["primary"],
            on_primary=ft.Colors.WHITE,
            primary_container="#1D4ED8",
            on_primary_container="#EFF6FF",
            secondary=PALETTE["accent"],
            on_secondary=ft.Colors.BLACK,
            secondary_container=PALETTE["surface_alt"],
            on_secondary_container=PALETTE["text"],
            tertiary=PALETTE["indigo"],
            on_tertiary=ft.Colors.WHITE,
            tertiary_container="#312E81",
            on_tertiary_container="#E0E7FF",
            error=PALETTE["danger"],
            on_error=ft.Colors.WHITE,
            error_container=PALETTE["danger_soft"],
            on_error_container="#FCA5A5",
            surface=PALETTE["card"],
            on_surface=PALETTE["text"],
            surface_bright=PALETTE["surface_alt"],
            surface_dim=PALETTE["bg"],
            surface_container=PALETTE["surface"],
            surface_container_low="#0E1522",
            surface_container_lowest=PALETTE["bg"],
            surface_container_high=PALETTE["surface_alt"],
            surface_container_highest="#283A5E",
            on_surface_variant=PALETTE["text_muted"],
            outline=PALETTE["border"],
            outline_variant="#1A2538",
            surface_tint=ft.Colors.TRANSPARENT,
        )

        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.padding = 0
        self.page.bgcolor = PALETTE["bg"]
        if getattr(self.page, "views", None):
            try:
                self.page.views[0].bgcolor = PALETTE["bg"]
                self.page.views[0].padding = 0
            except Exception:
                pass

        _theme_kwargs = dict(
            color_scheme=dark_color_scheme,
            visual_density=ft.VisualDensity.COMPACT,
            use_material3=True,
            scaffold_bgcolor=PALETTE["bg"],
            card_bgcolor=PALETTE["card"],
            canvas_color=PALETTE["bg"],
            divider_color=PALETTE["border"],
            card_theme=ft.CardTheme(color=PALETTE["card"], elevation=0),
            dialog_theme=ft.DialogTheme(
                bgcolor=PALETTE["card"],
                title_text_style=ft.TextStyle(color=PALETTE["text"], size=16, weight=ft.FontWeight.BOLD),
                content_text_style=ft.TextStyle(color=PALETTE["text_secondary"], size=13),
            ),
            text_theme=ft.TextTheme(
                body_large=ft.TextStyle(color=PALETTE["text"]),
                body_medium=ft.TextStyle(color=PALETTE["text"]),
                body_small=ft.TextStyle(color=PALETTE["text_secondary"]),
            ),
            snackbar_theme=ft.SnackBarTheme(
                bgcolor=PALETTE["surface_alt"],
                content_text_style=ft.TextStyle(color=PALETTE["text"]),
            ),
            divider_theme=ft.DividerTheme(color=PALETTE["border"], thickness=0.6),
            expansion_tile_theme=ft.ExpansionTileTheme(
                bgcolor=PALETTE["surface"],
                collapsed_bgcolor=PALETTE["surface"],
                text_color=PALETTE["text"],
                icon_color=PALETTE["accent"],
            ),
            data_table_theme=ft.DataTableTheme(
                heading_row_color=PALETTE["surface_alt"],
                data_row_color=PALETTE["card"],
            ),
        )
        self.page.theme = ft.Theme(**_theme_kwargs)
        self.page.dark_theme = ft.Theme(**_theme_kwargs)

        # Register services / overlay safely across Flet versions
        self.file_picker = ft.FilePicker(on_result=self.on_photo_file_picked)
        if hasattr(self.page, "services"):
            try:
                if hasattr(ft, "Clipboard"):
                    self.clipboard = ft.Clipboard()
                    self.page.services.append(self.clipboard)
                else:
                    self.clipboard = None
                self.page.services.append(self.file_picker)
            except Exception:
                self.page.overlay.append(self.file_picker)
        else:
            self.clipboard = None
            self.page.overlay.append(self.file_picker)

        # Live Math preview label
        self.live_preview_text = ft.Text(
            "lim (x → 0)  [ sin(x)/x ]",
            size=16,
            weight=ft.FontWeight.BOLD,
            color=PALETTE["accent"],
            no_wrap=True,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        # UI Controls for Calculator
        self.keypad_visible = True
        self.expr_input = ft.TextField(
            label="Функция f(x)",
            hint_text="sin(x)/x, (1+1/x)^x, sqrt(x)...",
            value="sin(x)/x",
            prefix_icon=ft.Icons.FUNCTIONS_ROUNDED,
            border=ft.OutlineInputBorder(border_radius=12),
            dense=True,
            bgcolor=PALETTE["surface"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=14, weight=ft.FontWeight.W_600),
            label_style=ft.TextStyle(color=PALETTE["text_muted"], size=12),
            autofocus=False,
            expand=True,
            on_change=self.on_input_changed,
            on_submit=self.on_calculate_click,
        )

        self.var_input = ft.TextField(
            label="Перем.",
            value="x",
            width=74,
            dense=True,
            bgcolor=PALETTE["surface"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=14, weight=ft.FontWeight.BOLD),
            label_style=ft.TextStyle(color=PALETTE["text_muted"], size=12),
            text_align=ft.TextAlign.CENTER,
            border=ft.OutlineInputBorder(border_radius=12),
            on_change=self.on_input_changed,
        )

        self.point_input = ft.TextField(
            label="Точка x₀",
            value="0",
            hint_text="0, oo, 1, pi...",
            dense=True,
            bgcolor=PALETTE["surface"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=14, weight=ft.FontWeight.W_600),
            label_style=ft.TextStyle(color=PALETTE["text_muted"], size=12),
            border=ft.OutlineInputBorder(border_radius=12),
            expand=True,
            on_change=self.on_input_changed,
            on_submit=self.on_calculate_click,
        )

        # Direction state (controlled by sleek 3-way segmented control)
        self.dir_dropdown = _DirState("+-")

        # Result display container
        self.result_container = ft.Column(spacing=12, visible=False)

        # Explorer / Visual Lab Controls
        self.explorer_slider = ft.Slider(
            min=-0.5,
            max=0.5,
            value=0.05,
            divisions=100,
            label="{value}",
            active_color=PALETTE["accent"],
            thumb_color=PALETTE["text"],
            on_change=self.on_explorer_slider_change,
        )
        self.explorer_x_text = ft.Text("x = 0.05", size=13, weight=ft.FontWeight.BOLD, color=PALETTE["text"])
        self.explorer_dx_text = ft.Text("Δx = +0.05", size=12, color=PALETTE["text_muted"])
        self.explorer_fx_text = ft.Text("f(x) = 0.99958", size=14, weight=ft.FontWeight.BOLD, color=PALETTE["accent"])
        self.explorer_diff_text = ft.Text("|f(x) - L| = 0.00042", size=12, color=PALETTE["success"])
        self.explorer_convergence_bar = ft.ProgressBar(value=0.95, color=PALETTE["success"], bgcolor=PALETTE["surface_alt"])

        # Epsilon-Delta Explorer Controls
        self.eps_slider = ft.Slider(
            min=0.01,
            max=0.3,
            value=0.05,
            divisions=29,
            label="{value}",
            active_color=PALETTE["warning"],
            thumb_color=PALETTE["text"],
            on_change=self.on_eps_slider_change,
        )
        self.eps_val_text = ft.Text("ε = 0.05", size=13, weight=ft.FontWeight.BOLD, color=PALETTE["accent"])
        self.delta_val_text = ft.Text("Рассчитанный δ = 0.5000", size=13, weight=ft.FontWeight.BOLD, color=PALETTE["warning"])
        self.corridor_y_text = ft.Text("Коридор по оси Y: [0.95, 1.05]", size=12, color=PALETTE["text_secondary"])
        self.corridor_x_text = ft.Text("Интервал по оси X: [-0.50, +0.50]", size=12, color=PALETTE["text_secondary"])

        # Tab views
        self.calc_view = self.build_calculator_view()
        self.explorer_view = self.build_explorer_view()
        self.tutor_view = self.build_tutor_view()
        self.handbook_view = self.build_handbook_view()
        self.history_view = self.build_history_view()

        # Update active chip highlights
        self.update_chip_highlights()

        # View container for swapping tabs
        self.content_container = ft.Container(
            content=self.calc_view,
            expand=True,
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            bgcolor=PALETTE["bg"],
        )

        leading_control = (
            ft.Container(
                content=ft.Image(
                    src=ICON_PNG,
                    width=26,
                    height=26,
                    fit=ft.BoxFit.CONTAIN,
                ),
                bgcolor=PALETTE["accent_soft"],
                border=ft.Border.all(1, PALETTE["border"]),
                border_radius=10,
                padding=3,
                width=34,
                height=34,
                alignment=ft.Alignment.CENTER,
            )
            if os.path.exists(ICON_PNG)
            else ft.Container(
                content=ft.Icon(ft.Icons.ALL_INCLUSIVE, color=PALETTE["accent"], size=20),
                bgcolor=PALETTE["accent_soft"],
                border_radius=10,
                width=34,
                height=34,
                alignment=ft.Alignment.CENTER,
            )
        )

        def appbar_icon_btn(icon, tooltip, on_click, color=PALETTE["text_secondary"]):
            return ft.Container(
                content=ft.IconButton(
                    icon=icon,
                    icon_size=18,
                    icon_color=color,
                    tooltip=tooltip,
                    on_click=on_click,
                ),
                bgcolor=PALETTE["card"],
                border=ft.Border.all(0.8, PALETTE["border"]),
                border_radius=10,
                width=36,
                height=36,
                alignment=ft.Alignment.CENTER,
                margin=ft.Margin.only(right=6),
            )

        # Studio Glass AppBar
        self.app_bar = ft.AppBar(
            leading=ft.Container(
                content=leading_control,
                padding=ft.Padding.only(left=12, top=6, bottom=6),
            ),
            title_spacing=6,
            title=ft.Row(
                spacing=8,
                controls=[
                    ft.Text("LimitApp", weight=ft.FontWeight.W_800, size=18, color=PALETTE["text"]),
                    ft.Container(
                        content=ft.Text("STUDIO", size=9, weight=ft.FontWeight.BOLD, color=PALETTE["accent"]),
                        bgcolor=PALETTE["accent_soft"],
                        border=ft.Border.all(0.8, "#1D4ED8"),
                        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                        border_radius=6,
                    ),
                ],
                tight=True,
            ),
            actions=[
                appbar_icon_btn(ft.Icons.CASINO_ROUNDED, "Случайный пример", self.load_random_example),
                appbar_icon_btn(ft.Icons.CAMERA_ALT_ROUNDED, "Ввод по фото (OCR)", self.open_photo_input_dialog),
                ft.Container(
                    content=ft.IconButton(
                        icon=ft.Icons.TUNE_ROUNDED,
                        icon_size=18,
                        icon_color=PALETTE["accent"],
                        tooltip="Настройки Gemini AI",
                        on_click=self.open_gemini_settings,
                    ),
                    bgcolor=PALETTE["card"],
                    border=ft.Border.all(0.8, PALETTE["border"]),
                    border_radius=10,
                    width=36,
                    height=36,
                    alignment=ft.Alignment.CENTER,
                    margin=ft.Margin.only(right=12),
                ),
            ],
            bgcolor=PALETTE["bg"],
            elevation=0,
        )

        # Build Floating Frosted Dock
        self.floating_dock = self.build_floating_dock()

        self.page.appbar = self.app_bar
        self.page.navigation_bar = None
        self.page_layout = ft.Column(
            controls=[
                self.content_container,
                self.floating_dock,
            ],
            expand=True,
            spacing=0,
        )
        self.page.add(self.page_layout)

    # -------------------------------------------------------------
    # UI Helper Builders
    # -------------------------------------------------------------
    def section_header(self, icon, title: str, icon_color: str = PALETTE["accent"], badge_bg: str = PALETTE["accent_soft"], trailing=None) -> ft.Control:
        left = ft.Row(
            controls=[
                ft.Container(
                    content=ft.Icon(icon, color=icon_color, size=16),
                    bgcolor=badge_bg,
                    border_radius=8,
                    width=28,
                    height=28,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(title, weight=ft.FontWeight.BOLD, size=14, color=PALETTE["text"], expand=True),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )
        if trailing is None:
            return left
        return ft.Row(
            controls=[left, trailing],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )

    def dark_md_stylesheet(self) -> ft.MarkdownStyleSheet:
        return ft.MarkdownStyleSheet(
            p_text_style=ft.TextStyle(color=PALETTE["text_secondary"], size=13),
            h1_text_style=ft.TextStyle(color=PALETTE["text"], size=17, weight=ft.FontWeight.BOLD),
            h2_text_style=ft.TextStyle(color=PALETTE["accent"], size=15, weight=ft.FontWeight.BOLD),
            h3_text_style=ft.TextStyle(color="#93C5FD", size=14, weight=ft.FontWeight.BOLD),
            strong_text_style=ft.TextStyle(color=PALETTE["text"], weight=ft.FontWeight.BOLD),
            code_text_style=ft.TextStyle(color=PALETTE["accent"], bgcolor=PALETTE["surface"], size=12),
            list_bullet_text_style=ft.TextStyle(color=PALETTE["accent"], size=13),
            blockquote_text_style=ft.TextStyle(color=PALETTE["text_secondary"], italic=True),
        )

    # -------------------------------------------------------------
    # Configuration / Gemini API key storage
    # -------------------------------------------------------------
    def load_config(self) -> tuple[str, str]:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        model = gemini_solver.DEFAULT_MODEL
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    api_key = data.get("gemini_api_key", api_key)
                    saved_model = data.get("gemini_model", model)
                    valid_models = {m[0] for m in gemini_solver.GEMINI_MODELS}
                    model = saved_model if saved_model in valid_models else gemini_solver.DEFAULT_MODEL
        except Exception:
            pass
        return api_key, model

    def save_config(self, api_key: str, model: str):
        self.gemini_api_key = api_key
        self.gemini_model = model
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"gemini_api_key": api_key, "gemini_model": model}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def open_modal(self, dialog: ft.AlertDialog):
        self._active_dialog = dialog
        try:
            if hasattr(self.page, "open"):
                self.page.open(dialog)
            elif hasattr(self.page, "show_dialog"):
                self.page.show_dialog(dialog)
            else:
                self.page.dialog = dialog
                dialog.open = True
                self.page.update()
        except Exception:
            try:
                self.page.dialog = dialog
                dialog.open = True
                self.page.update()
            except Exception:
                pass

    def close_modal(self):
        dlg = getattr(self, "_active_dialog", None)
        try:
            if dlg and hasattr(self.page, "close"):
                self.page.close(dlg)
            elif hasattr(self.page, "pop_dialog"):
                self.page.pop_dialog()
            elif dlg:
                dlg.open = False
                self.page.update()
        except Exception:
            if dlg:
                try:
                    dlg.open = False
                    self.page.update()
                except Exception:
                    pass

    def copy_to_clipboard(self, text: str, toast_msg: str = "Скопировано в буфер! 📋"):
        try:
            if hasattr(self.page, "set_clipboard"):
                self.page.set_clipboard(text)
            elif getattr(self, "clipboard", None) is not None and hasattr(self.clipboard, "set"):
                self.page.run_task(self.clipboard.set, text)
        except Exception:
            pass
        self.show_toast(toast_msg)

    def open_gemini_settings(self, e=None):
        api_field = ft.TextField(
            label="Google Gemini API Key",
            value=self.gemini_api_key,
            password=True,
            can_reveal_password=True,
            bgcolor=PALETTE["surface"],
            border=ft.OutlineInputBorder(border_radius=12),
            prefix_icon=ft.Icons.KEY,
            hint_text="AIzaSy...",
            helper="Бесплатный ключ из Google AI Studio",
        )

        model_dropdown = ft.Dropdown(
            label="Модель нейросети",
            value=self.gemini_model or gemini_solver.DEFAULT_MODEL,
            bgcolor=PALETTE["surface"],
            filled=True,
            fill_color=PALETTE["surface"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=13),
            menu_style=ft.MenuStyle(bgcolor=PALETTE["surface"]),
            border=ft.OutlineInputBorder(border_radius=12),
            options=[ft.dropdown.Option(m_id, m_label) for m_id, m_label in gemini_solver.GEMINI_MODELS],
        )

        status_text = ft.Text("", size=12, italic=True)

        def on_open_ai_studio(ev):
            try:
                webbrowser.open("https://aistudio.google.com/app/apikey")
            except Exception:
                pass

        def on_test_key(ev):
            test_key = (api_field.value or "").strip()
            if not test_key:
                status_text.value = "⚠️ Введите ключ для проверки"
                status_text.color = PALETTE["warning"]
                self.page.update()
                return

            status_text.value = "⏳ Проверка подключения к Gemini API..."
            status_text.color = PALETTE["accent"]
            self.page.update()

            def test_worker():
                res = gemini_solver.solve_limit_with_gemini(
                    expr="x",
                    var="x",
                    point="0",
                    direction="+-",
                    api_key=test_key,
                    model=model_dropdown.value or gemini_solver.DEFAULT_MODEL,
                    timeout=14.0,
                )
                if res["success"]:
                    status_text.value = f"✅ Ключ активен! Модель: {res.get('model', 'Gemini')}"
                    status_text.color = PALETTE["success"]
                else:
                    err = res.get("error", "Ошибка соединения")
                    status_text.value = f"❌ {err}"
                    status_text.color = PALETTE["danger"]
                self.page.update()

            self.page.run_thread(test_worker)

        def on_save(ev):
            new_key = (api_field.value or "").strip()
            new_model = model_dropdown.value or gemini_solver.DEFAULT_MODEL
            self.save_config(new_key, new_model)
            self.close_modal()
            self.show_toast("Настройки Gemini AI сохранены! ✨")

        def on_close(ev):
            self.close_modal()

        dialog = ft.AlertDialog(
            bgcolor=PALETTE["card"],
            title=self.section_header(ft.Icons.AUTO_AWESOME, "Настройки Gemini AI", PALETTE["warning"], PALETTE["warning_soft"]),
            scrollable=True,
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text(
                            "Для подробного объяснения теорем и распознавания формул по фото используется бесплатный API Google Gemini.",
                            size=12,
                            color=PALETTE["text_muted"],
                        ),
                        api_field,
                        ft.FilledTonalButton(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.OPEN_IN_NEW, size=15),
                                    ft.Text("Получить бесплатный ключ (AI Studio)", size=12),
                                ],
                                spacing=6,
                                tight=True,
                            ),
                            url="https://aistudio.google.com/app/apikey",
                            on_click=on_open_ai_studio,
                        ),
                        model_dropdown,
                        ft.Row(
                            controls=[
                                ft.OutlinedButton(
                                    content=ft.Row(
                                        controls=[ft.Icon(ft.Icons.NETWORK_CHECK, size=15), ft.Text("Проверить ключ", size=12)],
                                        spacing=4,
                                        tight=True,
                                    ),
                                    on_click=on_test_key,
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.START,
                        ),
                        status_text,
                    ],
                    spacing=12,
                    tight=True,
                ),
                width=340,
            ),
            actions=[
                ft.TextButton("Закрыть", on_click=on_close),
                ft.FilledButton("Сохранить", on_click=on_save),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.open_modal(dialog)

    # -------------------------------------------------------------
    # Navigation & General Handlers
    # -------------------------------------------------------------
    def show_toast(self, message: str):
        snack = ft.SnackBar(
            content=ft.Text(message, size=13, weight=ft.FontWeight.W_500, color=PALETTE["text"]),
            bgcolor=PALETTE["surface_alt"],
            behavior=ft.SnackBarBehavior.FLOATING,
            show_close_icon=True,
            duration=2400,
            shape=ft.RoundedRectangleBorder(radius=12),
        )
        try:
            if hasattr(self.page, "open"):
                self.page.open(snack)
            elif hasattr(self.page, "show_dialog"):
                self.page.show_dialog(snack)
            else:
                self.page.snack_bar = snack
                snack.open = True
                self.page.update()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Floating Frosted Dock Navigation
    # -------------------------------------------------------------
    def build_floating_dock(self) -> ft.Control:
        self.dock_items_row = ft.Row(
            controls=[],
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.update_dock_ui()

        dock_card = ft.Container(
            content=self.dock_items_row,
            bgcolor="#101829",
            border=ft.Border.all(width=1, color=PALETTE["border"]),
            border_radius=24,
            padding=ft.Padding.symmetric(horizontal=6, vertical=6),
            shadow=ft.BoxShadow(
                spread_radius=1,
                blur_radius=24,
                color="#B3000000",
                offset=ft.Offset(0, 6),
            ),
        )

        return ft.Container(
            content=dock_card,
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.only(left=12, right=12, bottom=10, top=4),
            bgcolor=PALETTE["bg"],
        )

    def update_dock_ui(self):
        dock_specs = [
            ("Кальк", ft.Icons.CALCULATE_ROUNDED),
            ("График", ft.Icons.AUTO_GRAPH_ROUNDED),
            ("Репетитор", ft.Icons.PSYCHOLOGY_ROUNDED),
            ("Теория", ft.Icons.MENU_BOOK_ROUNDED),
            ("История", ft.Icons.HISTORY_ROUNDED),
        ]

        controls = []
        for i, (label, icon) in enumerate(dock_specs):
            is_active = (i == getattr(self, "current_tab_idx", 0))
            if is_active:
                item = ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(icon, color=ft.Colors.WHITE, size=17),
                            ft.Text(label, color=ft.Colors.WHITE, size=11, weight=ft.FontWeight.BOLD),
                        ],
                        spacing=5,
                        alignment=ft.MainAxisAlignment.CENTER,
                        tight=True,
                    ),
                    bgcolor=PALETTE["primary"],
                    border_radius=18,
                    padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                    ink=True,
                    on_click=lambda e, idx=i: self.switch_dock_tab(idx),
                )
            else:
                item = ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(icon, color=PALETTE["text_muted"], size=18),
                            ft.Text(label, color=PALETTE["text_muted"], size=9, weight=ft.FontWeight.W_500),
                        ],
                        spacing=2,
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        tight=True,
                    ),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                    border_radius=14,
                    ink=True,
                    on_click=lambda e, idx=i: self.switch_dock_tab(idx),
                )
            controls.append(item)

        if hasattr(self, "dock_items_row"):
            self.dock_items_row.controls = controls

    def switch_dock_tab(self, idx: int):
        self.current_tab_idx = idx
        self.update_dock_ui()
        if idx == 0:
            self.content_container.content = self.calc_view
        elif idx == 1:
            self.content_container.content = self.build_explorer_view()
        elif idx == 2:
            self.content_container.content = self.build_tutor_view()
        elif idx == 3:
            self.content_container.content = self.build_handbook_view()
        elif idx == 4:
            self.content_container.content = self.build_history_view()
        self.page.update()

    def on_input_changed(self, e=None):
        self.update_live_preview()
        self.update_chip_highlights()

    def update_live_preview(self):
        expr = (self.expr_input.value or "f(x)").strip()
        var = (self.var_input.value or "x").strip()
        pt = (self.point_input.value or "0").strip()
        d = self.dir_dropdown.value or "+-"

        d_str = "⁺" if d == "+" else ("⁻" if d == "-" else "")
        pt_display = pt.replace("oo", "∞").replace("pi", "π")
        self.live_preview_text.value = f"lim ({var} → {pt_display}{d_str})  [ {expr} ]"
        try:
            self.page.update()
        except Exception:
            pass

    def update_chip_highlights(self):
        cur_var = (self.var_input.value or "").strip()
        cur_pt = (self.point_input.value or "").strip()
        cur_dir = (self.dir_dropdown.value or "+-").strip()

        for v, container in self.var_chip_widgets.items():
            is_active = (cur_var == v)
            container.bgcolor = PALETTE["primary"] if is_active else PALETTE["surface"]
            container.border = ft.Border.all(1, PALETTE["accent"] if is_active else PALETTE["border"])
            if hasattr(container.content, "color"):
                container.content.color = ft.Colors.WHITE if is_active else PALETTE["text_secondary"]

        for p_val, container in self.point_chip_widgets.items():
            is_active = (cur_pt == p_val)
            container.bgcolor = PALETTE["primary"] if is_active else PALETTE["surface"]
            container.border = ft.Border.all(1, PALETTE["accent"] if is_active else PALETTE["border"])
            if hasattr(container.content, "color"):
                container.content.color = ft.Colors.WHITE if is_active else PALETTE["text_secondary"]

        for d_val, container in self.dir_chip_widgets.items():
            is_active = (cur_dir == d_val)
            container.bgcolor = PALETTE["primary"] if is_active else ft.Colors.TRANSPARENT
            if hasattr(container.content, "color"):
                container.content.color = ft.Colors.WHITE if is_active else PALETTE["text_muted"]

        try:
            self.page.update()
        except Exception:
            pass

    # -------------------------------------------------------------
    # Keyboard & Symbol Insertions
    # -------------------------------------------------------------
    def insert_symbol(self, sym: str):
        if sym == "CLEAR":
            self.expr_input.value = ""
        elif sym == "BACK":
            val = self.expr_input.value or ""
            known_tokens = [
                "arcsin(", "arccos(", "arcctg(", "arctg(", "sinh(", "cosh(", "tanh(",
                "sin(", "cos(", "tan(", "cot(", "ctg(",
                "sqrt(", "cbrt(", "abs(", "exp(", "log(", "ln(", "lg(",
                "oo", "pi",
            ]
            deleted = False
            for token in known_tokens:
                if val.endswith(token):
                    self.expr_input.value = val[:-len(token)]
                    deleted = True
                    break
            if not deleted and val:
                self.expr_input.value = val[:-1]
        elif sym == "x^2":
            self.expr_input.value = (self.expr_input.value or "") + "^2"
        elif sym == "x^3":
            self.expr_input.value = (self.expr_input.value or "") + "^3"
        elif sym == "1/x":
            self.expr_input.value = (self.expr_input.value or "") + "1/("
        elif sym == "e^x":
            self.expr_input.value = (self.expr_input.value or "") + "exp("
        else:
            self.expr_input.value = (self.expr_input.value or "") + sym
        self.update_live_preview()

    def select_variable(self, v: str):
        self.var_input.value = v
        if v == "n" and self.point_input.value == "0":
            self.point_input.value = "oo"
        self.update_live_preview()
        self.update_chip_highlights()

    def insert_point(self, val: str):
        self.point_input.value = val
        self.update_live_preview()
        self.update_chip_highlights()

    def select_direction(self, d: str):
        self.dir_dropdown.value = d
        self.update_live_preview()
        self.update_chip_highlights()

    def load_random_example(self, e=None):
        all_items = []
        for cat in presets.CATEGORIES:
            all_items.extend(cat["items"])
        if all_items:
            p = random.choice(all_items)
            self.load_preset(p)
            self.show_toast(f"🎲 Пример: {p['title']}")

    def clear_inputs(self, e=None):
        self.expr_input.value = ""
        self.var_input.value = "x"
        self.point_input.value = "0"
        self.dir_dropdown.value = "+-"
        self.result_container.visible = False
        self.update_live_preview()
        self.update_chip_highlights()

    def toggle_keypad(self, e=None):
        self.keypad_visible = not getattr(self, "keypad_visible", True)
        if hasattr(self, "keypad_container"):
            self.keypad_container.visible = self.keypad_visible
        if hasattr(self, "toggle_keypad_label"):
            self.toggle_keypad_label.value = "Клавиши" if not self.keypad_visible else "Скрыть"
        if hasattr(self, "toggle_keypad_icon"):
            self.toggle_keypad_icon.icon = ft.Icons.KEYBOARD_ROUNDED if not self.keypad_visible else ft.Icons.KEYBOARD_HIDE_ROUNDED
        self.page.update()

    def make_key(self, code: str, label: str, ktype: str) -> ft.Control:
        if len(label) >= 6:
            font_size = 10.5
        elif len(label) >= 4:
            font_size = 12.0
        elif len(label) >= 2:
            font_size = 13.5
        else:
            font_size = 16.0

        border_color = PALETTE["border"]
        if ktype == "clear":
            content = ft.Text(label, weight=ft.FontWeight.BOLD, size=14, color="#FCA5A5", no_wrap=True)
            bgcolor = PALETTE["danger_soft"]
            border_color = "#7F1D1D"
        elif ktype == "back":
            content = ft.Icon(ft.Icons.BACKSPACE_OUTLINED, size=18, color=PALETTE["text_secondary"])
            bgcolor = PALETTE["surface_alt"]
        elif ktype == "var":
            content = ft.Text(label, weight=ft.FontWeight.BOLD, italic=True, size=font_size, color="#C7D2FE", no_wrap=True)
            bgcolor = PALETTE["indigo_soft"]
            border_color = "#3730A3"
        elif ktype == "func":
            content = ft.Text(label, weight=ft.FontWeight.W_600, size=font_size, color="#93C5FD", no_wrap=True)
            bgcolor = PALETTE["surface_alt"]
        elif ktype == "num":
            content = ft.Text(label, weight=ft.FontWeight.BOLD, size=16, color=PALETTE["text"], no_wrap=True)
            bgcolor = PALETTE["surface"]
        else:  # "op"
            content = ft.Text(label, weight=ft.FontWeight.BOLD, size=font_size, color=PALETTE["accent"], no_wrap=True)
            bgcolor = PALETTE["surface_alt"]

        return ft.Container(
            content=content,
            alignment=ft.Alignment.CENTER,
            height=44,
            expand=1,
            bgcolor=bgcolor,
            border=ft.Border.all(0.8, border_color),
            border_radius=10,
            padding=ft.Padding.symmetric(horizontal=2),
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            ink=True,
            on_click=lambda e, s=code: self.insert_symbol(s),
        )

    # -------------------------------------------------------------
    # Photo / Multimodal OCR Input via Gemini Vision
    # -------------------------------------------------------------
    def open_photo_input_dialog(self, e=None):
        def pick_from_files(ev):
            self.close_modal()
            self.file_picker.pick_files(
                dialog_title="Выберите фото примера",
                allowed_extensions=["jpg", "jpeg", "png", "webp"],
                allow_multiple=False,
            )

        def pick_sample(ev, sample_expr, sample_var, sample_pt, sample_dir):
            self.close_modal()
            self.expr_input.value = sample_expr
            self.var_input.value = sample_var
            self.point_input.value = sample_pt
            self.dir_dropdown.value = sample_dir
            self.update_live_preview()
            self.update_chip_highlights()
            self.show_toast(f"Образец загружен: {sample_expr}")
            self.on_calculate_click(None)

        dialog = ft.AlertDialog(
            bgcolor=PALETTE["card"],
            title=self.section_header(ft.Icons.CAMERA_ALT_ROUNDED, "Ввод предела по фото", PALETTE["warning"], PALETTE["warning_soft"]),
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text(
                            "Сфотографируйте рукописный или печатный пример. Gemini Vision распознает формулу и заполнит поля.",
                            size=12,
                            color=PALETTE["text_muted"],
                        ),
                        ft.FilledButton(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.PHOTO_LIBRARY, size=17),
                                    ft.Text("Выбрать фото из галереи", size=13, weight=ft.FontWeight.BOLD),
                                ],
                                spacing=8,
                                tight=True,
                            ),
                            style=ft.ButtonStyle(
                                bgcolor=PALETTE["primary"],
                                shape=ft.RoundedRectangleBorder(radius=12),
                                padding=ft.Padding.symmetric(vertical=12, horizontal=12),
                            ),
                            on_click=pick_from_files,
                        ),
                        ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                        ft.Text("Или тестовый образец:", size=11, weight=ft.FontWeight.BOLD, color=PALETTE["text_muted"]),
                        ft.OutlinedButton(
                            content=ft.Text("lim (x → 0) [ sin(3x)/x ]", size=12),
                            on_click=lambda ev: pick_sample(ev, "sin(3*x)/x", "x", "0", "+-"),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("lim (x → ∞) [ (1 + 1/x)^x ]", size=12),
                            on_click=lambda ev: pick_sample(ev, "(1 + 1/x)^x", "x", "oo", "+-"),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("lim (x → 0) [ (1 - cos(x))/x² ]", size=12),
                            on_click=lambda ev: pick_sample(ev, "(1 - cos(x))/x^2", "x", "0", "+-"),
                        ),
                    ],
                    spacing=10,
                    tight=True,
                ),
                width=340,
            ),
            actions=[
                ft.TextButton("Отмена", on_click=lambda ev: self.close_modal()),
            ],
        )
        self.open_modal(dialog)

    def on_photo_file_picked(self, e: ft.FilePickerResultEvent):
        if not e.files or len(e.files) == 0:
            return

        file_obj = e.files[0]
        file_path = file_obj.path

        if not (self.gemini_api_key or "").strip():
            self.show_toast("Для распознавания фото задайте бесплатный ключ Gemini API")
            self.open_gemini_settings()
            return

        self.show_toast("⏳ Gemini Vision анализирует изображение предела...")

        def ocr_worker():
            try:
                img_bytes = None
                mime = "image/jpeg"

                if file_path and os.path.exists(file_path):
                    with open(file_path, "rb") as f:
                        img_bytes = f.read()
                    ext = os.path.splitext(file_path)[1].lower().replace(".", "")
                    mime = "image/png" if ext == "png" else "image/jpeg"
                elif getattr(file_obj, "bytes", None):
                    img_bytes = file_obj.bytes
                    fname = getattr(file_obj, "name", "")
                    mime = "image/png" if fname.lower().endswith(".png") else "image/jpeg"

                if not img_bytes:
                    self.show_toast("Не удалось прочитать изображение")
                    return

                res = gemini_solver.recognize_limit_from_image(
                    image_bytes=img_bytes,
                    mime_type=mime,
                    api_key=self.gemini_api_key,
                    model=self.gemini_model,
                    timeout=30.0,
                )

                if res["success"]:
                    self.expr_input.value = res["expr"]
                    self.var_input.value = res["var"]
                    self.point_input.value = res["point"]
                    self.dir_dropdown.value = res["direction"]
                    self.update_live_preview()
                    self.update_chip_highlights()
                    self.show_toast(f"✨ Распознано: {res['expr']} (x → {res['point']})")
                    self.on_calculate_click(None)
                else:
                    self.show_toast(f"❌ {res.get('error', 'Ошибка распознавания')}")
            except Exception as ex:
                self.show_toast(f"Ошибка чтения файла: {str(ex)}")

        self.page.run_thread(ocr_worker)

    # -------------------------------------------------------------
    # Calculator View Builder (Clean Studio Layout)
    # -------------------------------------------------------------
    def build_calculator_view(self) -> ft.Control:
        # Single streamlined Quick Examples Carousel (1-Tap instant solutions)
        quick_popular_data = [
            ("sin(x)/x → 1", "sin(x)/x", "x", "0", "+-"),
            ("(1+1/x)ˣ → e", "(1 + 1/x)^x", "x", "oo", "+-"),
            ("(eˣ-1)/x → 1", "(exp(x) - 1)/x", "x", "0", "+-"),
            ("ln(1+x)/x → 1", "ln(1 + x)/x", "x", "0", "+-"),
            ("(1-cos x)/x² → ½", "(1 - cos(x))/x^2", "x", "0", "+-"),
            ("(√x-1)/(x-1) → ½", "(sqrt(x) - 1)/(x - 1)", "x", "1", "+-"),
            ("(x³-1)/(x-1) → 3", "(x^3 - 1)/(x - 1)", "x", "1", "+-"),
            ("x·ln(x) → 0", "x*ln(x)", "x", "0", "+"),
            ("(1+x)^(1/x) → e", "(1 + x)^(1/x)", "x", "0", "+-"),
        ]

        def run_quick_limit(e, expr, var, pt, direction):
            self.expr_input.value = expr
            self.var_input.value = var
            self.point_input.value = pt
            self.dir_dropdown.value = direction
            if getattr(self, "keypad_visible", True):
                self.keypad_visible = False
                if hasattr(self, "keypad_container"):
                    self.keypad_container.visible = False
                if hasattr(self, "toggle_keypad_label"):
                    self.toggle_keypad_label.value = "Клавиши"
                if hasattr(self, "toggle_keypad_icon"):
                    self.toggle_keypad_icon.icon = ft.Icons.KEYBOARD_ROUNDED
            self.update_live_preview()
            self.update_chip_highlights()
            self.on_calculate_click(None)

        popular_chips = []
        for badge_lbl, expr, var, pt, direction in quick_popular_data:
            popular_chips.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.BOLT_ROUNDED, size=13, color=PALETTE["warning"]),
                            ft.Text(badge_lbl, size=12, weight=ft.FontWeight.W_600, color=PALETTE["text"], no_wrap=True),
                        ],
                        spacing=4,
                        tight=True,
                    ),
                    padding=ft.Padding.symmetric(horizontal=11, vertical=7),
                    bgcolor=PALETTE["surface"],
                    border=ft.Border.all(0.8, PALETTE["border"]),
                    border_radius=12,
                    ink=True,
                    on_click=lambda e, ex=expr, v=var, p=pt, d=direction: run_quick_limit(e, ex, v, p, d),
                )
            )

        popular_scroll_row = ft.Row(
            controls=popular_chips,
            spacing=8,
            scroll=ft.ScrollMode.ADAPTIVE,
        )

        # Keypad Rows
        basic_r1 = [("x", "x", "var"), ("n", "n", "var"), ("(", "(", "op"), (")", ")", "op"), ("CLEAR", "C", "clear")]
        basic_r2 = [("7", "7", "num"), ("8", "8", "num"), ("9", "9", "num"), ("/", "÷", "op"), ("BACK", "⌫", "back")]
        basic_r3 = [("4", "4", "num"), ("5", "5", "num"), ("6", "6", "num"), ("*", "×", "op"), ("^", "^", "op")]
        basic_r4 = [("1", "1", "num"), ("2", "2", "num"), ("3", "3", "num"), ("-", "−", "op"), ("sqrt(", "√", "func")]
        basic_r5 = [("0", "0", "num"), (".", ".", "num"), ("oo", "∞", "var"), ("+", "+", "op"), ("abs(", "|x|", "func")]

        func_r1 = [("sin(", "sin", "func"), ("cos(", "cos", "func"), ("tan(", "tg", "func"), ("cot(", "ctg", "func"), ("pi", "π", "var")]
        func_r2 = [("arcsin(", "arcsin", "func"), ("arccos(", "arccos", "func"), ("atan(", "arctg", "func"), ("acot(", "arcctg", "func"), ("e", "e", "var")]
        func_r3 = [("ln(", "ln", "func"), ("lg(", "lg", "func"), ("log(", "log", "func"), ("exp(", "exp", "func"), ("oo", "∞", "var")]
        func_r4 = [("sinh(", "sh", "func"), ("cosh(", "ch", "func"), ("tanh(", "th", "func"), ("!", "n!", "op"), ("BACK", "⌫", "back")]
        func_r5 = [("x^2", "x²", "func"), ("x^3", "x³", "func"), ("1/x", "1/x", "func"), ("e^x", "eˣ", "func"), ("CLEAR", "C", "clear")]

        self.basic_keys_col = ft.Column(
            controls=[
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in basic_r1], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in basic_r2], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in basic_r3], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in basic_r4], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in basic_r5], spacing=6),
            ],
            spacing=6,
            visible=True,
        )

        self.func_keys_col = ft.Column(
            controls=[
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in func_r1], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in func_r2], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in func_r3], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in func_r4], spacing=6),
                ft.Row(controls=[self.make_key(c, l, t) for c, l, t in func_r5], spacing=6),
            ],
            spacing=6,
            visible=False,
        )

        # Segmented Keypad Tab Switcher
        self.tab_basic_text = ft.Text("123 / Алгебра", size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.tab_basic_icon = ft.Icon(ft.Icons.PIN, size=15, color=ft.Colors.WHITE)
        self.tab_basic_btn = ft.Container(
            content=ft.Row(
                controls=[self.tab_basic_icon, self.tab_basic_text],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=5,
                tight=True,
            ),
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(vertical=8),
            bgcolor=PALETTE["primary"],
            border_radius=9,
            expand=True,
            ink=True,
            on_click=lambda e: self.switch_keypad_tab("basic"),
        )

        self.tab_func_text = ft.Text("f(x) Функции", size=12, weight=ft.FontWeight.W_600, color=PALETTE["text_muted"])
        self.tab_func_icon = ft.Icon(ft.Icons.FUNCTIONS, size=15, color=PALETTE["text_muted"])
        self.tab_func_btn = ft.Container(
            content=ft.Row(
                controls=[self.tab_func_icon, self.tab_func_text],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=5,
                tight=True,
            ),
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(vertical=8),
            bgcolor=ft.Colors.TRANSPARENT,
            border_radius=9,
            expand=True,
            ink=True,
            on_click=lambda e: self.switch_keypad_tab("func"),
        )

        segmented_tab_switch = ft.Container(
            content=ft.Row(
                controls=[self.tab_basic_btn, self.tab_func_btn],
                spacing=4,
            ),
            bgcolor=PALETTE["bg"],
            border=ft.Border.all(0.8, PALETTE["border"]),
            padding=3,
            border_radius=12,
        )

        self.keypad_container = ft.Container(
            content=ft.Column(
                controls=[
                    segmented_tab_switch,
                    self.basic_keys_col,
                    self.func_keys_col,
                ],
                spacing=10,
            ),
            padding=12,
            border_radius=18,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            visible=self.keypad_visible,
        )

        # Variable selector chips
        self.var_chip_widgets.clear()
        var_chips = []
        for v in ["x", "n", "t", "y"]:
            chip_text = ft.Text(v, size=12, weight=ft.FontWeight.BOLD, italic=True, color=PALETTE["text_secondary"])
            chip = ft.Container(
                content=chip_text,
                padding=ft.Padding.symmetric(horizontal=11, vertical=5),
                bgcolor=PALETTE["surface"],
                border_radius=8,
                border=ft.Border.all(1, PALETTE["border"]),
                ink=True,
                on_click=lambda e, var_val=v: self.select_variable(var_val),
            )
            self.var_chip_widgets[v] = chip
            var_chips.append(chip)

        # Point chips
        self.point_chip_widgets.clear()
        quick_points = [
            ("0", "0"),
            ("oo", "+∞"),
            ("-oo", "-∞"),
            ("1", "1"),
            ("-1", "-1"),
            ("pi", "π"),
            ("pi/2", "π/2"),
            ("e", "e"),
        ]
        point_chips = []
        for val, label in quick_points:
            chip_text = ft.Text(label, size=12, weight=ft.FontWeight.W_600, color=PALETTE["text_secondary"])
            chip = ft.Container(
                content=chip_text,
                padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                bgcolor=PALETTE["surface"],
                border_radius=8,
                border=ft.Border.all(1, PALETTE["border"]),
                ink=True,
                on_click=lambda e, v=val: self.insert_point(v),
            )
            self.point_chip_widgets[val] = chip
            point_chips.append(chip)

        # Sleek 3-way Segmented Direction Control
        self.dir_chip_widgets.clear()
        dir_segments = []
        for d_code, d_label in [("+-", "x → x₀"), ("+", "x → x₀⁺"), ("-", "x → x₀⁻")]:
            seg_text = ft.Text(d_label, size=12, weight=ft.FontWeight.W_600, color=PALETTE["text_muted"])
            seg = ft.Container(
                content=seg_text,
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(vertical=7),
                border_radius=9,
                expand=True,
                ink=True,
                on_click=lambda e, code=d_code: self.select_direction(code),
            )
            self.dir_chip_widgets[d_code] = seg
            dir_segments.append(seg)

        direction_segmented = ft.Container(
            content=ft.Row(controls=dir_segments, spacing=4),
            bgcolor=PALETTE["bg"],
            border=ft.Border.all(0.8, PALETTE["border"]),
            padding=3,
            border_radius=12,
        )

        # Compact Utility Controls (Reset & Toggle Keypad)
        self.toggle_keypad_label = ft.Text("Скрыть", size=11, weight=ft.FontWeight.W_600, color=PALETTE["text_secondary"])
        self.toggle_keypad_icon = ft.Icon(ft.Icons.KEYBOARD_HIDE_ROUNDED, size=14, color=PALETTE["text_secondary"])
        self.toggle_keypad_btn = ft.Container(
            content=ft.Row(
                controls=[self.toggle_keypad_icon, self.toggle_keypad_label],
                spacing=4,
                tight=True,
            ),
            padding=ft.Padding.symmetric(horizontal=9, vertical=5),
            bgcolor=PALETTE["surface"],
            border=ft.Border.all(0.8, PALETTE["border"]),
            border_radius=8,
            ink=True,
            on_click=self.toggle_keypad,
        )

        clear_chip_btn = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.CLEAR_ALL_ROUNDED, size=14, color=PALETTE["text_secondary"]),
                    ft.Text("Сброс", size=11, weight=ft.FontWeight.W_600, color=PALETTE["text_secondary"]),
                ],
                spacing=4,
                tight=True,
            ),
            padding=ft.Padding.symmetric(horizontal=9, vertical=5),
            bgcolor=PALETTE["surface"],
            border=ft.Border.all(0.8, PALETTE["border"]),
            border_radius=8,
            ink=True,
            on_click=self.clear_inputs,
        )

        def handle_calc_action(e):
            if getattr(self, "keypad_visible", True):
                self.keypad_visible = False
                if hasattr(self, "keypad_container"):
                    self.keypad_container.visible = False
                if hasattr(self, "toggle_keypad_label"):
                    self.toggle_keypad_label.value = "Клавиши"
                if hasattr(self, "toggle_keypad_icon"):
                    self.toggle_keypad_icon.icon = ft.Icons.KEYBOARD_ROUNDED
            self.on_calculate_click(e)

        calc_btn = ft.FilledButton(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, color=ft.Colors.WHITE, size=20),
                    ft.Text("Рассчитать предел", weight=ft.FontWeight.BOLD, size=15, color=ft.Colors.WHITE),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
                tight=True,
            ),
            style=ft.ButtonStyle(
                bgcolor=PALETTE["primary"],
                shape=ft.RoundedRectangleBorder(radius=14),
                padding=ft.Padding.symmetric(vertical=15),
            ),
            expand=True,
            on_click=handle_calc_action,
        )

        gemini_btn = ft.FilledTonalButton(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.AUTO_AWESOME, color=PALETTE["warning"], size=17),
                    ft.Text("Подробное объяснение Gemini AI", weight=ft.FontWeight.BOLD, size=13, color=PALETTE["text"]),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
                tight=True,
            ),
            style=ft.ButtonStyle(
                bgcolor=PALETTE["surface_alt"],
                shape=ft.RoundedRectangleBorder(radius=14),
                padding=ft.Padding.symmetric(vertical=13),
            ),
            expand=True,
            tooltip="Решить с подробным объяснением теорем от Google Gemini AI",
            on_click=self.on_gemini_solve_click,
        )

        def copy_preview_formula(e):
            val = (self.expr_input.value or "").strip()
            if val:
                self.copy_to_clipboard(val, "Формула скопирована! 📋")

        # Hero Live Formula Blackboard Card
        preview_card = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Icon(ft.Icons.FUNCTIONS_ROUNDED, size=16, color=PALETTE["accent"]),
                        bgcolor=PALETTE["accent_soft"],
                        border_radius=8,
                        width=30,
                        height=30,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Container(
                        content=self.live_preview_text,
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.COPY_ROUNDED,
                        icon_size=16,
                        icon_color=PALETTE["text_muted"],
                        tooltip="Скопировать формулу",
                        on_click=copy_preview_formula,
                    ),
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            bgcolor=PALETTE["bg"],
            border=ft.Border.all(1, "#1E3A8A"),
            border_radius=14,
        )

        return ft.ListView(
            expand=True,
            spacing=12,
            padding=ft.Padding.only(bottom=8),
            controls=[
                # Quick Popular Examples Strip
                popular_scroll_row,

                # Main Calculator Input Card
                ft.Container(
                    content=ft.Column(
                        spacing=12,
                        controls=[
                            # Card Top Bar
                            ft.Row(
                                controls=[
                                    ft.Text("Ввод предела", size=13, weight=ft.FontWeight.BOLD, color=PALETTE["text_muted"]),
                                    ft.Row(
                                        controls=[clear_chip_btn, self.toggle_keypad_btn],
                                        spacing=6,
                                        tight=True,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),

                            # Live Formula Preview Blackboard
                            preview_card,

                            # Function & Variable Input Fields
                            ft.Row(controls=[self.expr_input, self.var_input], spacing=8),

                            # Variable selector chips
                            ft.Row(
                                controls=[
                                    ft.Text("Перем.:", size=11, weight=ft.FontWeight.W_600, color=PALETTE["text_muted"]),
                                    *var_chips,
                                ],
                                spacing=6,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                wrap=True,
                            ),

                            ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),

                            # Point & Direction
                            ft.Row(controls=[self.point_input], spacing=8),

                            # Quick Point Chips
                            ft.Row(
                                controls=[
                                    ft.Text("x₀:", size=12, weight=ft.FontWeight.W_600, color=PALETTE["text_muted"]),
                                    *point_chips,
                                ],
                                spacing=6,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                wrap=True,
                            ),

                            # 3-Way Segmented Direction Control
                            direction_segmented,

                            # Primary Action Buttons
                            ft.Column(
                                controls=[
                                    ft.Row(controls=[calc_btn]),
                                    ft.Row(controls=[gemini_btn]),
                                ],
                                spacing=8,
                            ),
                        ],
                    ),
                    padding=16,
                    border_radius=18,
                    bgcolor=PALETTE["card"],
                    border=ft.Border.all(1, PALETTE["border"]),
                ),

                # Touch Mathematical Keypad
                self.keypad_container,

                # Results container
                self.result_container,
            ],
        )

    def switch_keypad_tab(self, tab_name: str):
        self.active_keypad_tab = tab_name
        self.basic_keys_col.visible = (tab_name == "basic")
        self.func_keys_col.visible = (tab_name == "func")

        is_basic = (tab_name == "basic")
        self.tab_basic_btn.bgcolor = PALETTE["primary"] if is_basic else ft.Colors.TRANSPARENT
        self.tab_basic_text.color = ft.Colors.WHITE if is_basic else PALETTE["text_muted"]
        self.tab_basic_icon.color = ft.Colors.WHITE if is_basic else PALETTE["text_muted"]

        self.tab_func_btn.bgcolor = PALETTE["primary"] if not is_basic else ft.Colors.TRANSPARENT
        self.tab_func_text.color = ft.Colors.WHITE if not is_basic else PALETTE["text_muted"]
        self.tab_func_icon.color = ft.Colors.WHITE if not is_basic else PALETTE["text_muted"]

        self.page.update()

    # -------------------------------------------------------------
    # SymPy Analytical Limit Calculation
    # -------------------------------------------------------------
    def on_calculate_click(self, e):
        raw_expr = self.expr_input.value.strip() if self.expr_input.value else ""
        if not raw_expr:
            self.show_toast("Пожалуйста, введите функцию f(x)")
            return

        parsed_full = engine.parse_full_limit(raw_expr)
        if parsed_full:
            self.expr_input.value = parsed_full["expr"]
            self.var_input.value = parsed_full["var"]
            self.point_input.value = parsed_full["point"]
            self.dir_dropdown.value = parsed_full["direction"]
            self.update_live_preview()
            self.update_chip_highlights()

        expr_text = self.expr_input.value.strip()
        var_text = self.var_input.value.strip() if self.var_input.value else "x"
        point_text = self.point_input.value.strip() if self.point_input.value else "0"
        dir_val = self.dir_dropdown.value or "+-"

        res = engine.solve_limit(expr_text, var_text, point_text, dir_val)

        if not res["success"]:
            self.result_container.visible = True
            self.result_container.controls = [
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.ERROR_OUTLINE, "Не удалось вычислить предел", "#F87171", "#450A0A"),
                            ft.Text(res.get("error", "Проверьте синтаксис ввода."), size=12, color=PALETTE["text_secondary"]),
                            ft.Divider(height=1, thickness=0.6, color="#7F1D1D"),
                            ft.Row(
                                controls=[
                                    ft.FilledButton(
                                        content=ft.Row(
                                            controls=[
                                                ft.Icon(ft.Icons.AUTO_AWESOME, color=PALETTE["warning"], size=16),
                                                ft.Text("Решить через Gemini AI", size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                                            ],
                                            spacing=6,
                                            tight=True,
                                        ),
                                        style=ft.ButtonStyle(bgcolor=PALETTE["primary"], shape=ft.RoundedRectangleBorder(radius=10)),
                                        on_click=self.on_gemini_solve_click,
                                    ),
                                    ft.OutlinedButton(
                                        content=ft.Row(
                                            controls=[
                                                ft.Icon(ft.Icons.CLEAR_ALL, size=16, color=PALETTE["text_secondary"]),
                                                ft.Text("Очистить", size=12, color=PALETTE["text_secondary"]),
                                            ],
                                            spacing=4,
                                            tight=True,
                                        ),
                                        on_click=self.clear_inputs,
                                    ),
                                ],
                                spacing=8,
                                wrap=True,
                            ),
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["danger_soft"],
                    border_radius=18,
                    border=ft.Border.all(1, "#7F1D1D"),
                )
            ]
            self.page.update()
            return

        self.last_res = res
        self.render_result(res)

        self.history.insert(0, {
            "id": datetime.now().timestamp(),
            "time": datetime.now().strftime("%H:%M:%S"),
            "expr": expr_text,
            "var": var_text,
            "point": point_text,
            "dir": dir_val,
            "result": res["result_display"],
            "favorite": False,
        })
        if len(self.history) > 50:
            self.history.pop()

        self.page.update()

    def render_result(self, res: dict):
        self.result_container.visible = True
        self.result_container.controls.clear()

        var = res["var"]
        pt = res["point_display"]
        dir_char = "⁺" if res["direction"] == "+" else ("⁻" if res["direction"] == "-" else "")
        lim_notation = f"lim ({var} → {pt}{dir_char})  [{res['expr_display']}]"
        ans_text = res["result_display"]
        numeric_text = res.get("numeric_display")

        def copy_result(e):
            full_text = f"{lim_notation} = {ans_text}\n"
            if res.get("indeterminacy"):
                full_text += f"Тип: {res['indeterminacy']}\n"
            for step in res.get("steps", []):
                full_text += f"\n{step['title']}:\n{step['desc']}\n"
            self.copy_to_clipboard(full_text, "Решение скопировано в буфер!")

        def copy_latex(e):
            latex_code = res.get("latex", "")
            if latex_code:
                self.copy_to_clipboard(latex_code, "LaTeX код скопирован! 📋")

        def open_in_lab(e):
            self.switch_dock_tab(1)
            self.page.update()

        def toggle_favorite(e):
            if self.history:
                self.history[0]["favorite"] = not self.history[0].get("favorite", False)
                fav_btn.icon = ft.Icons.STAR_ROUNDED if self.history[0]["favorite"] else ft.Icons.STAR_BORDER_ROUNDED
                fav_btn.icon_color = PALETTE["warning"] if self.history[0]["favorite"] else PALETTE["text_muted"]
                self.page.update()
                self.show_toast("Добавлено в избранное ⭐" if self.history[0]["favorite"] else "Удалено из избранного")

        fav_btn = ft.IconButton(
            icon=ft.Icons.STAR_BORDER_ROUNDED,
            icon_color=PALETTE["text_muted"],
            icon_size=20,
            tooltip="Добавить в избранное",
            on_click=toggle_favorite,
        )

        # Badges Row (Discontinuity, Indeterminacy, One-sided limits)
        badges = []
        if res.get("discontinuity"):
            disc = res["discontinuity"]
            b_color_map = {
                "green": (PALETTE["success"], PALETTE["success_soft"]),
                "amber": (PALETTE["warning"], PALETTE["warning_soft"]),
                "red": ("#F87171", PALETTE["danger_soft"]),
                "purple": (PALETTE["purple"], PALETTE["purple_soft"]),
            }
            fg, bg = b_color_map.get(disc.get("badge_color", ""), (PALETTE["accent"], PALETTE["accent_soft"]))
            badges.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.AUTO_GRAPH_ROUNDED, size=14, color=fg),
                            ft.Text(disc["tag"], size=11, weight=ft.FontWeight.BOLD, color=fg),
                        ],
                        spacing=5,
                        tight=True,
                    ),
                    bgcolor=bg,
                    padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                    border_radius=8,
                )
            )

        if res.get("indeterminacy"):
            badges.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, size=14, color=PALETTE["warning"]),
                            ft.Text(f"Неопр. {res['indeterminacy']}", weight=ft.FontWeight.BOLD, color=PALETTE["warning"], size=11),
                        ],
                        spacing=5,
                        tight=True,
                    ),
                    bgcolor=PALETTE["warning_soft"],
                    padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                    border_radius=8,
                )
            )

        if res.get("left_limit") and res.get("right_limit"):
            badges.append(
                ft.Container(
                    content=ft.Text(f"L⁻ = {res['left_limit']}  |  L⁺ = {res['right_limit']}", size=11, color=PALETTE["text_secondary"], weight=ft.FontWeight.W_600),
                    bgcolor=PALETTE["surface"],
                    border=ft.Border.all(0.8, PALETTE["border"]),
                    padding=ft.Padding.symmetric(horizontal=10, vertical=5),
                    border_radius=8,
                )
            )

        # 1. Hero Answer Card
        hero_items = [
            ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, size=13, color=PALETTE["success"]),
                                ft.Text("Аналитическое решение", size=11, weight=ft.FontWeight.W_600, color=PALETTE["success"]),
                            ],
                            spacing=5,
                            tight=True,
                        ),
                        bgcolor=PALETTE["success_soft"],
                        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                        border_radius=8,
                    ),
                    fav_btn,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text(lim_notation, size=12, color=PALETTE["text_muted"], italic=True),
                        ft.Row(
                            controls=[
                                ft.Text("L = ", size=28, weight=ft.FontWeight.BOLD, color=PALETTE["accent"]),
                                ft.Text(ans_text, size=30, weight=ft.FontWeight.W_800, color=PALETTE["text"]),
                                ft.Text(f"  ({numeric_text})" if numeric_text else "", size=14, color=PALETTE["text_muted"]),
                            ],
                            alignment=ft.MainAxisAlignment.START,
                            vertical_alignment=ft.CrossAxisAlignment.BASELINE,
                            wrap=True,
                        ),
                    ],
                    spacing=6,
                ),
                padding=ft.Padding.symmetric(horizontal=16, vertical=14),
                bgcolor=PALETTE["bg"],
                border_radius=14,
                border=ft.Border.all(1.2, PALETTE["primary"]),
            ),
        ]

        if badges:
            hero_items.append(ft.Row(controls=badges, spacing=6, run_spacing=6, wrap=True))

        hero_items.append(
            ft.Row(
                controls=[
                    ft.OutlinedButton(
                        content=ft.Row([ft.Icon(ft.Icons.CODE_ROUNDED, size=14), ft.Text("LaTeX", size=12)], spacing=4, tight=True),
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=copy_latex,
                    ),
                    ft.OutlinedButton(
                        content=ft.Row([ft.Icon(ft.Icons.COPY_ROUNDED, size=14), ft.Text("Текст", size=12)], spacing=4, tight=True),
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=copy_result,
                    ),
                    ft.FilledTonalButton(
                        content=ft.Row([ft.Icon(ft.Icons.INSIGHTS_ROUNDED, size=14, color=PALETTE["accent"]), ft.Text("Лаборатория", size=12, color=PALETTE["text"])], spacing=4, tight=True),
                        style=ft.ButtonStyle(bgcolor=PALETTE["surface_alt"], shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=open_in_lab,
                    ),
                ],
                spacing=8,
                wrap=True,
            )
        )

        self.result_container.controls.append(
            ft.Container(
                content=ft.Column(controls=hero_items, spacing=12),
                padding=16,
                bgcolor=PALETTE["card"],
                border_radius=18,
                border=ft.Border.all(1, PALETTE["border"]),
            )
        )

        # 2. Pedagogical Diagnosis of Indeterminacy Card
        if res.get("diagnosis") and res["diagnosis"].get("has_indet"):
            diag = res["diagnosis"]
            self.result_container.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.HEALTH_AND_SAFETY_ROUNDED, "Диагноз неопределенности", PALETTE["warning"], PALETTE["warning_soft"]),
                            ft.Text(diag["diagnosis"], size=12, color=PALETTE["text_secondary"]),
                            ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                            ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.LIGHTBULB_OUTLINE, size=16, color=PALETTE["success"]),
                                    ft.Text(
                                        f"Метод: {diag['recommendation']}",
                                        size=12,
                                        color="#6EE7B7",
                                        weight=ft.FontWeight.W_500,
                                        expand=True,
                                    ),
                                ],
                                spacing=6,
                                vertical_alignment=ft.CrossAxisAlignment.START,
                            ),
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["card"],
                    border_radius=18,
                    border=ft.Border.all(1, PALETTE["border"]),
                )
            )

        # 3. Alternative Paths & Methods Comparison
        if res.get("methods"):
            method_tiles = []
            for idx_m, m in enumerate(res["methods"]):
                desc_box = ft.Container(
                    content=ft.Text(m["desc"], size=12, color=PALETTE["text_secondary"]),
                    padding=ft.Padding.only(top=8),
                    visible=(idx_m == 0),
                )
                arrow_icon = ft.Icon(
                    ft.Icons.KEYBOARD_ARROW_UP_ROUNDED if idx_m == 0 else ft.Icons.KEYBOARD_ARROW_DOWN_ROUNDED,
                    color=PALETTE["text_muted"],
                    size=20,
                )

                def _toggle_method(ev, box=desc_box, ic=arrow_icon):
                    box.visible = not box.visible
                    ic.icon = ft.Icons.KEYBOARD_ARROW_UP_ROUNDED if box.visible else ft.Icons.KEYBOARD_ARROW_DOWN_ROUNDED
                    self.page.update()

                method_tiles.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, color=PALETTE["accent"], size=18),
                                        ft.Text(m["name"], weight=ft.FontWeight.BOLD, size=13, color=PALETTE["text"], expand=True),
                                        arrow_icon,
                                    ],
                                    spacing=8,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                                desc_box,
                            ],
                            spacing=2,
                        ),
                        padding=12,
                        bgcolor=PALETTE["surface"],
                        border_radius=12,
                        border=ft.Border.all(0.8, PALETTE["border"]),
                        ink=True,
                        on_click=_toggle_method,
                    )
                )

            self.result_container.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.ALT_ROUTE_ROUNDED, "Сравнение методов решения", PALETTE["accent"], PALETTE["accent_soft"]),
                            ft.Text("Нажмите на метод, чтобы раскрыть подробности:", size=12, color=PALETTE["text_muted"]),
                            ft.Column(controls=method_tiles, spacing=8),
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["card"],
                    border_radius=18,
                    border=ft.Border.all(1, PALETTE["border"]),
                )
            )

        # 4. Step-by-Step Breakdown Cards
        if res.get("steps"):
            step_controls = []
            for s in res["steps"]:
                step_controls.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Text(s["title"], weight=ft.FontWeight.BOLD, size=13, color=PALETTE["accent"]),
                                ft.Text(s["desc"], size=12, color=PALETTE["text_secondary"]),
                            ],
                            spacing=4,
                        ),
                        padding=12,
                        border_radius=12,
                        bgcolor=PALETTE["surface"],
                        border=ft.Border.all(0.8, PALETTE["border"]),
                    )
                )

            self.result_container.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.RULE_ROUNDED, "Пошаговое решение", PALETTE["accent"], PALETTE["accent_soft"]),
                            ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                            ft.Column(controls=step_controls, spacing=8),
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["card"],
                    border_radius=18,
                    border=ft.Border.all(1, PALETTE["border"]),
                )
            )

        # 5. Neighborhood Convergence Table
        table_rows = res.get("table", [])
        if table_rows:
            grid_rows = [
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Text("Окрестность", size=11, weight=ft.FontWeight.BOLD, color=PALETTE["text_muted"], expand=4),
                            ft.Text(f"{var}", size=12, weight=ft.FontWeight.BOLD, color=PALETTE["text"], expand=3),
                            ft.Text(f"f({var})", size=12, weight=ft.FontWeight.BOLD, color=PALETTE["accent"], expand=3),
                        ],
                        spacing=8,
                    ),
                    bgcolor=PALETTE["surface_alt"],
                    padding=ft.Padding.symmetric(horizontal=12, vertical=9),
                )
            ]
            for r_idx, r in enumerate(table_rows):
                grid_rows.append(
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Text(r["side"], size=11, color=PALETTE["text_muted"], expand=4),
                                ft.Text(r["x"], size=12, weight=ft.FontWeight.W_600, color=PALETTE["text"], expand=3),
                                ft.Text(r["fx"], size=12, weight=ft.FontWeight.W_600, color=PALETTE["accent"], expand=3),
                            ],
                            spacing=8,
                        ),
                        bgcolor=PALETTE["card"] if r_idx % 2 == 0 else "#141D2F",
                        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                        border=ft.Border(top=ft.BorderSide(0.5, PALETTE["border"])),
                    )
                )

            table_box = ft.Container(
                content=ft.Column(controls=grid_rows, spacing=0),
                border=ft.Border.all(1, PALETTE["border"]),
                border_radius=12,
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
            )

            self.result_container.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.TABLE_CHART_OUTLINED, "Численное приближение", PALETTE["accent"], PALETTE["accent_soft"]),
                            ft.Text("Демонстрация сходимости функции к точке:", size=11, color=PALETTE["text_muted"]),
                            table_box,
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["card"],
                    border_radius=18,
                    border=ft.Border.all(1, PALETTE["border"]),
                )
            )

    # -------------------------------------------------------------
    # Google Gemini AI Solver Integration
    # -------------------------------------------------------------
    def on_gemini_solve_click(self, e=None):
        raw_expr = self.expr_input.value.strip() if self.expr_input.value else ""
        if not raw_expr:
            self.show_toast("Пожалуйста, введите функцию f(x)")
            return

        if not (self.gemini_api_key or "").strip():
            self.show_toast("Введите бесплатный ключ Gemini API для решения через ИИ")
            self.open_gemini_settings()
            return

        parsed_full = engine.parse_full_limit(raw_expr)
        if parsed_full:
            self.expr_input.value = parsed_full["expr"]
            self.var_input.value = parsed_full["var"]
            self.point_input.value = parsed_full["point"]
            self.dir_dropdown.value = parsed_full["direction"]
            self.update_live_preview()
            self.update_chip_highlights()

        expr_text = self.expr_input.value.strip()
        var_text = self.var_input.value.strip() if self.var_input.value else "x"
        point_text = self.point_input.value.strip() if self.point_input.value else "0"
        dir_val = self.dir_dropdown.value or "+-"

        self.result_container.visible = True
        self.result_container.controls = [
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.ProgressRing(width=22, height=22, stroke_width=2.5, color=PALETTE["accent"]),
                                ft.Text(
                                    "Gemini AI составляет пошаговое решение...",
                                    size=13,
                                    weight=ft.FontWeight.BOLD,
                                    color=PALETTE["text"],
                                    expand=True,
                                ),
                            ],
                            spacing=12,
                        ),
                        ft.Text(
                            f"Модель: {self.gemini_model} • Анализ теорем и раскрытие неопределенностей...",
                            size=11,
                            color=PALETTE["text_muted"],
                        ),
                    ],
                    spacing=8,
                ),
                padding=16,
                bgcolor=PALETTE["card"],
                border_radius=18,
                border=ft.Border.all(1, PALETTE["border"]),
            )
        ]
        self.page.update()

        def gemini_worker():
            res = gemini_solver.solve_limit_with_gemini(
                expr=expr_text,
                var=var_text,
                point=point_text,
                direction=dir_val,
                api_key=self.gemini_api_key,
                model=self.gemini_model,
                timeout=35.0,
            )
            self.render_gemini_result(res, expr_text, var_text, point_text, dir_val)

        self.page.run_thread(gemini_worker)

    def render_gemini_result(self, res: dict, expr: str, var: str, point: str, direction: str):
        self.result_container.visible = True
        self.result_container.controls.clear()

        dir_char = "⁺" if direction == "+" else ("⁻" if direction == "-" else "")
        pt_display = point.replace("oo", "∞").replace("pi", "π")
        lim_title = f"lim ({var} → {pt_display}{dir_char}) [ {expr} ]"

        if not res["success"]:
            self.result_container.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            self.section_header(ft.Icons.ERROR_OUTLINE, "Ошибка решения Gemini AI", "#F87171", "#450A0A"),
                            ft.Text(res.get("error", "Произошла ошибка при обращении к Gemini API."), size=12, color=PALETTE["text_secondary"]),
                            ft.Row(
                                controls=[
                                    ft.FilledButton(
                                        content=ft.Row([ft.Icon(ft.Icons.SETTINGS, size=15), ft.Text("Настроить API ключ", size=12)], spacing=6, tight=True),
                                        on_click=self.open_gemini_settings,
                                    ),
                                    ft.OutlinedButton(
                                        content=ft.Row([ft.Icon(ft.Icons.FLASH_ON, size=15), ft.Text("Решить через SymPy", size=12)], spacing=6, tight=True),
                                        on_click=self.on_calculate_click,
                                    ),
                                ],
                                spacing=8,
                                wrap=True,
                            ),
                        ],
                        spacing=10,
                    ),
                    padding=16,
                    bgcolor=PALETTE["danger_soft"],
                    border_radius=18,
                    border=ft.Border.all(1, "#7F1D1D"),
                )
            )
            self.page.update()
            return

        ai_text = res.get("text", "")

        def copy_ai_text(e):
            self.copy_to_clipboard(ai_text, "Объяснение Gemini AI скопировано в буфер!")

        model_badge = ft.Container(
            content=ft.Text(res.get("model", "Gemini"), size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
            bgcolor=PALETTE["purple_soft"],
            border=ft.Border.all(0.8, PALETTE["purple"]),
            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
            border_radius=8,
        )

        ai_toolbar = ft.Row(
            controls=[
                ft.OutlinedButton(
                    content=ft.Row([ft.Icon(ft.Icons.COPY, size=14), ft.Text("Скопировать", size=12)], spacing=4, tight=True),
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                    on_click=copy_ai_text,
                ),
                ft.TextButton(
                    content=ft.Row([ft.Icon(ft.Icons.REFRESH, size=14), ft.Text("Повторить", size=12)], spacing=4, tight=True),
                    on_click=self.on_gemini_solve_click,
                ),
                ft.TextButton(
                    content=ft.Row([ft.Icon(ft.Icons.FLASH_ON, size=14), ft.Text("Сверить с SymPy", size=12)], spacing=4, tight=True),
                    on_click=self.on_calculate_click,
                ),
            ],
            spacing=6,
            wrap=True,
        )

        md_view = ft.Markdown(
            value=ai_text,
            selectable=True,
            extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
            code_theme=ft.MarkdownCodeTheme.ATOM_ONE_DARK,
            md_style_sheet=self.dark_md_stylesheet(),
            latex_style=ft.TextStyle(color=PALETTE["accent"], size=14),
            soft_line_break=True,
        )

        self.result_container.controls.append(
            ft.Container(
                content=ft.Column(
                    controls=[
                        self.section_header(ft.Icons.AUTO_AWESOME, "Решение Google Gemini AI", PALETTE["warning"], PALETTE["warning_soft"], trailing=model_badge),
                        ft.Text(lim_title, size=12, italic=True, color=PALETTE["text_muted"]),
                        ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                        md_view,
                        ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                        ai_toolbar,
                    ],
                    spacing=12,
                ),
                padding=16,
                bgcolor=PALETTE["card"],
                border_radius=18,
                border=ft.Border.all(1, PALETTE["primary"]),
            )
        )

        self.history.insert(0, {
            "id": datetime.now().timestamp(),
            "time": datetime.now().strftime("%H:%M:%S"),
            "expr": expr,
            "var": var,
            "point": point,
            "dir": direction,
            "result": "✨ Gemini AI",
            "favorite": False,
        })
        if len(self.history) > 50:
            self.history.pop()

        self.page.update()

    # -------------------------------------------------------------
    # Visual Explorer & Epsilon-Delta Laboratory
    # -------------------------------------------------------------
    def on_explorer_slider_change(self, e=None):
        expr_str = self.expr_input.value.strip() or "sin(x)/x"
        var_str = self.var_input.value.strip() or "x"
        point_str = self.point_input.value.strip() or "0"

        try:
            val_delta = float(self.explorer_slider.value)
            var = engine.sp.Symbol(var_str)
            expr = engine.parse_math(expr_str, var)
            point = engine.parse_math(point_str, var)

            if point in (engine.sp.oo, -engine.sp.oo):
                sign_mult = 1.0 if point == engine.sp.oo else -1.0
                x_curr = sign_mult * (10.0 ** (1.0 + abs(val_delta) * 6.0))
            else:
                pt_val = float(point.evalf())
                x_curr = pt_val + val_delta

            data = engine.evaluate_point_live(expr, var, point, x_curr)
            if data["success"]:
                sign = "+" if data["dx"] >= 0 else ""
                self.explorer_x_text.value = f"{var_str} = {data['x']:.5f}"
                self.explorer_dx_text.value = (
                    f"{var_str} → {engine.format_sym(point)}"
                    if point in (engine.sp.oo, -engine.sp.oo)
                    else f"Δ{var_str} = {sign}{data['dx']:.5f}"
                )
                self.explorer_fx_text.value = f"f({var_str}) = {data['fx']}"
                self.explorer_diff_text.value = f"|f({var_str}) - L| = {data['diff']}"

                try:
                    d_float = float(data["diff"])
                    val_progress = max(0.0, min(1.0, 1.0 / (1.0 + d_float * 5.0)))
                    self.explorer_convergence_bar.value = val_progress
                except Exception:
                    self.explorer_convergence_bar.value = 0.0
            if e is not None:
                self.page.update()
        except Exception:
            pass

    def on_eps_slider_change(self, e=None):
        expr_str = self.expr_input.value.strip() or "sin(x)/x"
        var_str = self.var_input.value.strip() or "x"
        point_str = self.point_input.value.strip() or "0"

        try:
            eps_val = float(self.eps_slider.value)
            var = engine.sp.Symbol(var_str)
            expr = engine.parse_math(expr_str, var)
            point = engine.parse_math(point_str, var)

            res = engine.compute_epsilon_delta(expr, var, point, eps_val)
            if res["success"]:
                self.eps_val_text.value = f"ε = {res['epsilon']:.4f}"
                self.delta_val_text.value = f"Рассчитанный δ = {res['delta']:.5f}"
                self.corridor_y_text.value = f"Коридор по оси Y: [{res['corridor_y'][0]}, {res['corridor_y'][1]}]"
                self.corridor_x_text.value = f"Интервал по оси X: [{res['corridor_x'][0]}, {res['corridor_x'][1]}]"
            else:
                self.eps_val_text.value = f"ε = {eps_val:.4f}"
                self.delta_val_text.value = "δ не существует"
                self.corridor_y_text.value = res.get("error", "Определение Коши неприменимо")
                self.corridor_x_text.value = "—"
            if e is not None:
                self.page.update()
        except Exception:
            pass

    def build_explorer_view(self) -> ft.Control:
        expr_str = self.expr_input.value.strip() or "sin(x)/x"
        var_str = self.var_input.value.strip() or "x"
        point_str = self.point_input.value.strip() or "0"
        self.on_explorer_slider_change(None)
        self.on_eps_slider_change(None)

        disc_info = None
        try:
            var = engine.sp.Symbol(var_str)
            expr = engine.parse_math(expr_str, var)
            point = engine.parse_math(point_str, var)
            disc_info = engine.classify_discontinuity(expr, var, point)
        except Exception:
            pass

        # Active Function Banner
        active_banner = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.FUNCTIONS_ROUNDED, size=16, color=PALETTE["accent"]),
                    ft.Text(
                        f"lim ({var_str} → {point_str.replace('oo', '∞')})  [ {expr_str} ]",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=PALETTE["text"],
                        expand=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=8,
            ),
            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=14,
        )

        # Card 1: Tactile Slider Explorer
        tactile_card = ft.Container(
            content=ft.Column(
                controls=[
                    self.section_header(ft.Icons.TOUCH_APP_ROUNDED, "Тактильный ползунок (x → x₀)", PALETTE["accent"], PALETTE["accent_soft"]),
                    ft.Text("Двигайте ползунок для приближения к пределу слева и справа:", size=12, color=PALETTE["text_muted"]),
                    self.explorer_slider,
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[self.explorer_x_text, self.explorer_dx_text],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                ),
                                ft.Row(
                                    controls=[self.explorer_fx_text, self.explorer_diff_text],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                ),
                                ft.Container(height=4),
                                ft.Row(
                                    controls=[
                                        ft.Text("Сходимость:", size=11, color=PALETTE["text_muted"]),
                                        ft.Container(content=self.explorer_convergence_bar, expand=True),
                                    ],
                                    spacing=8,
                                ),
                            ],
                            spacing=6,
                        ),
                        padding=12,
                        bgcolor=PALETTE["surface"],
                        border=ft.Border.all(0.8, PALETTE["border"]),
                        border_radius=12,
                    ),
                ],
                spacing=10,
            ),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )

        # Card 2: Epsilon-Delta Rigorous Visualizer
        eps_card = ft.Container(
            content=ft.Column(
                controls=[
                    self.section_header(ft.Icons.SHIELD_OUTLINED, "Определение Коши (ε - δ)", PALETTE["warning"], PALETTE["warning_soft"]),
                    ft.Text("Сужайте коридор ε вокруг предела L — алгоритм подберет ширину δ:", size=12, color=PALETTE["text_muted"]),
                    self.eps_slider,
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[self.eps_val_text, self.delta_val_text],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                ),
                                self.corridor_y_text,
                                self.corridor_x_text,
                                ft.Container(height=2),
                                ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color=PALETTE["success"], size=15),
                                        ft.Text("Вся δ-окрестность лежит внутри коридора ε!", size=11, color=PALETTE["success"], weight=ft.FontWeight.BOLD),
                                    ],
                                    spacing=6,
                                    tight=True,
                                ),
                            ],
                            spacing=5,
                        ),
                        padding=12,
                        bgcolor=PALETTE["surface"],
                        border=ft.Border.all(0.8, PALETTE["border"]),
                        border_radius=12,
                    ),
                ],
                spacing=10,
            ),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )

        # Card 3: Discontinuity Analysis Card
        disc_controls = [
            self.section_header(ft.Icons.TIMELINE, "Анализ разрыва и выколотой точки", PALETTE["purple"], PALETTE["purple_soft"]),
        ]

        if disc_info:
            disc_controls.extend([
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.INFO_OUTLINE, size=16, color=ft.Colors.WHITE),
                            ft.Text(disc_info["type"], weight=ft.FontWeight.BOLD, size=13, color=ft.Colors.WHITE, expand=True),
                        ],
                        spacing=8,
                    ),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                    bgcolor=PALETTE["indigo_soft"],
                    border=ft.Border.all(0.8, "#4338CA"),
                    border_radius=10,
                ),
                ft.Text(disc_info["desc"], size=12, color=PALETTE["text_secondary"]),
                ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                ft.Text(f"Значение в точке f({point_str}): {disc_info['val']}", size=12, weight=ft.FontWeight.W_600, color=PALETTE["text"]),
            ])

        def load_disc_sample(e, ex, v, pt):
            self.expr_input.value = ex
            self.var_input.value = v
            self.point_input.value = pt
            self.dir_dropdown.value = "+-"
            self.update_live_preview()
            self.update_chip_highlights()
            self.content_container.content = self.build_explorer_view()
            self.page.update()

        disc_controls.extend([
            ft.Text("Тестовые примеры разрывов:", size=11, weight=ft.FontWeight.BOLD, color=PALETTE["text_muted"]),
            ft.Row(
                controls=[
                    ft.OutlinedButton(
                        content=ft.Text("Выколотая: sin(x)/x", size=11),
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=lambda ev: load_disc_sample(ev, "sin(x)/x", "x", "0"),
                    ),
                    ft.OutlinedButton(
                        content=ft.Text("Скачок: |x|/x", size=11),
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=lambda ev: load_disc_sample(ev, "abs(x)/x", "x", "0"),
                    ),
                    ft.OutlinedButton(
                        content=ft.Text("Асимптота: 1/x", size=11),
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                        on_click=lambda ev: load_disc_sample(ev, "1/x", "x", "0"),
                    ),
                ],
                wrap=True,
                spacing=6,
            ),
        ])

        disc_card = ft.Container(
            content=ft.Column(controls=disc_controls, spacing=10),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )

        return ft.ListView(
            expand=True,
            spacing=12,
            padding=ft.Padding.only(bottom=8),
            controls=[
                active_banner,
                tactile_card,
                eps_card,
                disc_card,
            ],
        )

    # -------------------------------------------------------------
    # AI Tutor & Practice Trainer View
    # -------------------------------------------------------------
    def build_tutor_view(self) -> ft.Control:
        expr_str = self.expr_input.value.strip() or "sin(x)/x"
        var_str = self.var_input.value.strip() or "x"
        point_str = self.point_input.value.strip() or "0"

        user_step_input = ft.TextField(
            label="Ваш ход решения или предположение",
            hint_text="Например: 'Я заменил sin(x) на x и получил 1'...",
            multiline=True,
            min_lines=2,
            max_lines=4,
            bgcolor=PALETTE["surface"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=13),
            border=ft.OutlineInputBorder(border_radius=12),
        )

        feedback_container = ft.Column(spacing=6)

        def on_verify_step(e):
            step_text = user_step_input.value.strip()
            if not step_text:
                self.show_toast("Введите ход решения для проверки")
                return

            if not (self.gemini_api_key or "").strip():
                self.show_toast("Введите бесплатный ключ Gemini API для работы репетитора")
                self.open_gemini_settings()
                return

            feedback_container.controls = [
                ft.Row(
                    controls=[
                        ft.ProgressRing(width=16, height=16, stroke_width=2, color=PALETTE["accent"]),
                        ft.Text("AI-Репетитор анализирует ваш ход решения...", size=12, italic=True, color=PALETTE["text_muted"]),
                    ],
                    spacing=8,
                )
            ]
            self.page.update()

            def tutor_worker():
                res = gemini_solver.check_user_solution(
                    expr=expr_str,
                    var=var_str,
                    point=point_str,
                    direction="+-",
                    user_solution_step=step_text,
                    api_key=self.gemini_api_key,
                    model=self.gemini_model,
                )
                if res["success"]:
                    feedback_container.controls = [
                        ft.Container(
                            content=ft.Column(
                                controls=[
                                    self.section_header(ft.Icons.SCHOOL_ROUNDED, "Отзыв AI-Репетитора", PALETTE["warning"], PALETTE["warning_soft"]),
                                    ft.Markdown(
                                        res["review"],
                                        selectable=True,
                                        md_style_sheet=self.dark_md_stylesheet(),
                                        soft_line_break=True,
                                    ),
                                ],
                                spacing=8,
                            ),
                            padding=14,
                            bgcolor=PALETTE["surface"],
                            border_radius=12,
                            border=ft.Border.all(1, PALETTE["primary"]),
                        )
                    ]
                else:
                    feedback_container.controls = [
                        ft.Text(f"❌ {res.get('error')}", color="#F87171", size=12)
                    ]
                self.page.update()

            self.page.run_thread(tutor_worker)

        tutor_step_card = ft.Container(
            content=ft.Column(
                controls=[
                    self.section_header(ft.Icons.PSYCHOLOGY_ROUNDED, "Проверка хода решения", PALETTE["warning"], PALETTE["warning_soft"]),
                    ft.Container(
                        content=ft.Text(f"lim ({var_str} → {point_str}) [ {expr_str} ]", size=13, color=PALETTE["accent"], weight=ft.FontWeight.BOLD),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                        bgcolor=PALETTE["bg"],
                        border=ft.Border.all(0.8, PALETTE["border"]),
                        border_radius=10,
                    ),
                    ft.Text("Опишите ваш шаг своими словами — AI проверит строгость и укажет на ошибки:", size=12, color=PALETTE["text_muted"]),
                    user_step_input,
                    ft.FilledButton(
                        content=ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.AUTO_AWESOME, size=16),
                                ft.Text("Проверить с репетитором", size=13, weight=ft.FontWeight.BOLD),
                            ],
                            spacing=8,
                            tight=True,
                        ),
                        style=ft.ButtonStyle(
                            bgcolor=PALETTE["primary"],
                            shape=ft.RoundedRectangleBorder(radius=12),
                            padding=ft.Padding.symmetric(vertical=12, horizontal=14),
                        ),
                        on_click=on_verify_step,
                    ),
                    feedback_container,
                ],
                spacing=10,
            ),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )

        # 2. Practice Mode: Similar Problems Generator
        practice_tasks = []
        try:
            var = engine.sp.Symbol(var_str)
            expr = engine.parse_math(expr_str, var)
            point = engine.parse_math(point_str, var)
            indet = engine.detect_indeterminacy(expr, var, point)
            practice_tasks = engine.get_practice_problems(indet, expr_str, var_str)
        except Exception:
            practice_tasks = engine.get_practice_problems(None, expr_str, var_str)

        practice_controls = [
            self.section_header(ft.Icons.FITNESS_CENTER_ROUNDED, "Закрепление: 3 похожие задачи", PALETTE["success"], PALETTE["success_soft"]),
            ft.Text("Решите примеры самостоятельно и введите ответ для самопроверки:", size=12, color=PALETTE["text_muted"]),
        ]

        for i, task in enumerate(practice_tasks, 1):
            ans_input = ft.TextField(
                hint_text="Ваш ответ",
                width=115,
                dense=True,
                bgcolor=PALETTE["bg"],
                    text_style=ft.TextStyle(color=PALETTE["text"], size=13),
                border=ft.OutlineInputBorder(border_radius=10),
            )
            result_label = ft.Text("", size=12, weight=ft.FontWeight.BOLD)

            def check_ans(ev, t=task, inp=ans_input, lbl=result_label):
                u_val = (inp.value or "").strip()
                if engine.check_answers_equivalent(u_val, t["answer"]):
                    lbl.value = "Верно! 🎉"
                    lbl.color = PALETTE["success"]
                else:
                    lbl.value = f"Ответ: {t['answer']}"
                    lbl.color = "#F87171"
                self.page.update()

            def load_task_into_calc(ev, t=task):
                self.expr_input.value = t["expr"]
                self.var_input.value = "x"
                self.point_input.value = t["point"]
                self.dir_dropdown.value = "+-"
                self.update_live_preview()
                self.update_chip_highlights()
                self.switch_dock_tab(0)
                self.on_calculate_click(None)

            practice_controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Text(f"#{i}  lim (x → {task['point']}) [ {task['expr']} ]", weight=ft.FontWeight.BOLD, size=13, color=PALETTE["text"], expand=True),
                                    ft.IconButton(
                                        icon=ft.Icons.PLAY_ARROW_ROUNDED,
                                        icon_size=18,
                                        icon_color=PALETTE["accent"],
                                        tooltip="Решить в калькуляторе",
                                        on_click=lambda ev, t=task: load_task_into_calc(ev, t),
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Text(f"Подсказка: {task['tip']}", size=11, color=PALETTE["text_muted"]),
                            ft.Row(
                                controls=[
                                    ans_input,
                                    ft.OutlinedButton(
                                        "Проверить",
                                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                                        on_click=lambda ev, t=task, inp=ans_input, lbl=result_label: check_ans(ev, t, inp, lbl),
                                    ),
                                    result_label,
                                ],
                                spacing=8,
                                wrap=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ],
                        spacing=6,
                    ),
                    padding=12,
                    bgcolor=PALETTE["surface"],
                    border_radius=12,
                    border=ft.Border.all(0.8, PALETTE["border"]),
                )
            )

        practice_card = ft.Container(
            content=ft.Column(controls=practice_controls, spacing=10),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )

        return ft.ListView(
            expand=True,
            spacing=12,
            padding=ft.Padding.only(bottom=8),
            controls=[
                tutor_step_card,
                practice_card,
            ],
        )

    # -------------------------------------------------------------
    # Handbook View
    # -------------------------------------------------------------
    def load_preset(self, p: dict):
        self.expr_input.value = p["expr"]
        self.var_input.value = p["var"]
        self.point_input.value = p["point"]
        self.dir_dropdown.value = p["dir"]
        self.update_live_preview()
        self.update_chip_highlights()
        self.switch_dock_tab(0)
        self.on_calculate_click(None)

    def on_handbook_search_change(self, e):
        self.handbook_search_query = (e.control.value or "").strip().lower()
        self.content_container.content = self.build_handbook_view()
        self.page.update()

    def set_handbook_category(self, cat_name: str):
        self.handbook_category_filter = cat_name
        self.content_container.content = self.build_handbook_view()
        self.page.update()

    def build_handbook_view(self) -> ft.Control:
        search_field = ft.TextField(
            hint_text="Поиск формул, пределов, функций...",
            value=self.handbook_search_query,
            prefix_icon=ft.Icons.SEARCH,
            border=ft.OutlineInputBorder(border_radius=12),
            dense=True,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            bgcolor=PALETTE["card"],
            text_style=ft.TextStyle(color=PALETTE["text"], size=13),
            on_change=self.on_handbook_search_change,
        )

        cat_chips = []
        all_cats = [
            "Все",
            "Замечательные пределы",
            "Экспоненты и логарифмы",
            "Тригонометрия",
            "Рациональные и иррациональные",
            "Односторонние пределы и разрывы",
        ]
        for cat_name in all_cats:
            is_active = (self.handbook_category_filter == cat_name)
            short_label = cat_name.replace(" и логарифмы", "").replace(" и иррациональные", "").replace(" и разрывы", "")
            cat_chips.append(
                ft.Container(
                    content=ft.Text(
                        short_label,
                        size=11,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.WHITE if is_active else PALETTE["text_muted"],
                    ),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                    bgcolor=PALETTE["primary"] if is_active else PALETTE["card"],
                    border=ft.Border.all(0.8, PALETTE["accent"] if is_active else PALETTE["border"]),
                    border_radius=10,
                    ink=True,
                    on_click=lambda e, c=cat_name: self.set_handbook_category(c),
                )
            )

        cat_chips_row = ft.Row(controls=cat_chips, scroll=ft.ScrollMode.ADAPTIVE, spacing=6)

        items = [search_field, cat_chips_row]
        q = self.handbook_search_query.strip().lower()

        for cat in presets.CATEGORIES:
            cat_name = cat["category"]
            if self.handbook_category_filter != "Все" and self.handbook_category_filter != cat_name:
                continue

            cat_cards = []
            for p in cat["items"]:
                if q and (
                    q not in p["title"].lower()
                    and q not in p["formula"].lower()
                    and q not in p["desc"].lower()
                    and q not in p["expr"].lower()
                ):
                    continue

                cat_cards.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[
                                        ft.Container(
                                            content=ft.Text(
                                                p["title"],
                                                weight=ft.FontWeight.BOLD,
                                                size=13,
                                                color=PALETTE["text"],
                                                overflow=ft.TextOverflow.ELLIPSIS,
                                                max_lines=2,
                                            ),
                                            expand=True,
                                        ),
                                        ft.Container(
                                            content=ft.Text(f"= {p['result']}", size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, no_wrap=True),
                                            bgcolor=PALETTE["indigo_soft"],
                                            border=ft.Border.all(0.8, "#4338CA"),
                                            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                            border_radius=8,
                                        ),
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    spacing=8,
                                ),
                                ft.Text(p["formula"], size=13, color=PALETTE["accent"], weight=ft.FontWeight.W_600),
                                ft.Text(p["desc"], size=11, color=PALETTE["text_muted"]),
                                ft.Row(
                                    controls=[
                                        ft.FilledTonalButton(
                                            content=ft.Row(
                                                controls=[ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, size=15), ft.Text("Решить в калькуляторе", size=11)],
                                                spacing=4,
                                                tight=True,
                                            ),
                                            style=ft.ButtonStyle(
                                                bgcolor=PALETTE["surface_alt"],
                                                shape=ft.RoundedRectangleBorder(radius=10),
                                                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                                            ),
                                            on_click=lambda e, pr=p: self.load_preset(pr),
                                        )
                                    ],
                                    alignment=ft.MainAxisAlignment.END,
                                    tight=True,
                                ),
                            ],
                            spacing=6,
                        ),
                        padding=12,
                        bgcolor=PALETTE["surface"],
                        border=ft.Border.all(0.8, PALETTE["border"]),
                        border_radius=12,
                    )
                )

            if cat_cards:
                count_badge = ft.Container(
                    content=ft.Text(f"{len(cat_cards)} прим.", size=10, weight=ft.FontWeight.W_600, color=PALETTE["text_muted"]),
                    bgcolor=PALETTE["surface"],
                    padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                    border_radius=6,
                )
                items.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                self.section_header(ft.Icons.FUNCTIONS_ROUNDED, cat["category"], PALETTE["indigo"], PALETTE["indigo_soft"], trailing=count_badge),
                                ft.Divider(height=1, thickness=0.6, color=PALETTE["border"]),
                                *cat_cards,
                            ],
                            spacing=10,
                        ),
                        bgcolor=PALETTE["card"],
                        border=ft.Border.all(1, PALETTE["border"]),
                        border_radius=18,
                        padding=14,
                    )
                )

        # Equivalents Table Card
        equiv_grid_rows = [
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Text("Функция", weight=ft.FontWeight.BOLD, color=PALETTE["text"], size=11, expand=4),
                        ft.Text("~", weight=ft.FontWeight.BOLD, color=PALETTE["accent"], size=12, width=14, text_align=ft.TextAlign.CENTER),
                        ft.Text("Эквивалент", weight=ft.FontWeight.BOLD, color="#93C5FD", size=11, expand=3),
                        ft.Text("Условие", weight=ft.FontWeight.BOLD, color=PALETTE["text_muted"], size=11, expand=3),
                    ],
                    spacing=6,
                ),
                bgcolor=PALETTE["surface_alt"],
                padding=ft.Padding.symmetric(horizontal=10, vertical=9),
            )
        ]
        for eq_idx, eq_item in enumerate(presets.EQUIVALENCES):
            equiv_grid_rows.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Text(eq_item["source"], weight=ft.FontWeight.BOLD, size=12, color=PALETTE["text"], expand=4),
                            ft.Text("~", color=PALETTE["accent"], size=13, weight=ft.FontWeight.BOLD, width=14, text_align=ft.TextAlign.CENTER),
                            ft.Text(eq_item["equiv"], color="#93C5FD", weight=ft.FontWeight.BOLD, size=12, expand=3),
                            ft.Text(eq_item["cond"], size=11, color=PALETTE["text_muted"], expand=3),
                        ],
                        spacing=6,
                    ),
                    bgcolor=PALETTE["card"] if eq_idx % 2 == 0 else "#141D2F",
                    padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                    border=ft.Border(top=ft.BorderSide(0.5, PALETTE["border"])),
                )
            )

        equiv_box = ft.Container(
            content=ft.Column(controls=equiv_grid_rows, spacing=0),
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=12,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

        items.append(
            ft.Container(
                content=ft.Column(
                    controls=[
                        self.section_header(ft.Icons.COMPARE_ARROWS_ROUNDED, "Эквивалентные бесконечно малые", PALETTE["warning"], PALETTE["warning_soft"]),
                        ft.Text("При x → 0 заменяйте функции на эквиваленты:", size=11, color=PALETTE["text_muted"]),
                        equiv_box,
                    ],
                    spacing=10,
                ),
                padding=16,
                bgcolor=PALETTE["card"],
                border=ft.Border.all(1, PALETTE["border"]),
                border_radius=18,
            )
        )

        # Indeterminacies Cards
        indet_cards = []
        ind_list = getattr(presets, "INDETERMINACIES", getattr(presets, "INDETERMINACY_TABLE", []))
        for ind in ind_list:
            name_text = ind.get("name", "")
            example_text = ind.get("example", "")
            row_ctrls = [
                ft.Container(
                    content=ft.Text(ind.get("type", ""), weight=ft.FontWeight.BOLD, size=12, color=ft.Colors.WHITE),
                    bgcolor=PALETTE["indigo_soft"],
                    border=ft.Border.all(0.8, "#4338CA"),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                    border_radius=8,
                )
            ]
            if name_text:
                row_ctrls.append(ft.Text(name_text, weight=ft.FontWeight.BOLD, size=12, color=PALETTE["text"]))

            card_ctrls = [ft.Row(controls=row_ctrls, spacing=8, wrap=True)]
            if example_text:
                card_ctrls.append(ft.Text(f"Пример: {example_text}", size=12, color=PALETTE["accent"], italic=True))
            if ind.get("methods"):
                card_ctrls.append(ft.Text(ind.get("methods", ""), size=12, color=PALETTE["text_secondary"]))

            indet_cards.append(
                ft.Container(
                    content=ft.Column(controls=card_ctrls, spacing=6),
                    padding=12,
                    bgcolor=PALETTE["surface"],
                    border=ft.Border.all(0.8, PALETTE["border"]),
                    border_radius=12,
                )
            )

        items.append(
            ft.Container(
                content=ft.Column(
                    controls=[
                        self.section_header(ft.Icons.HELP_OUTLINE_ROUNDED, "7 типов неопределенностей", PALETTE["accent"], PALETTE["accent_soft"]),
                        ft.Text("Методы раскрытия основных неопределенностей:", size=11, color=PALETTE["text_muted"]),
                        *indet_cards,
                    ],
                    spacing=10,
                ),
                padding=16,
                bgcolor=PALETTE["card"],
                border=ft.Border.all(1, PALETTE["border"]),
                border_radius=18,
            )
        )

        return ft.Container(
            content=ft.ListView(
                expand=True,
                spacing=12,
                padding=ft.Padding.only(bottom=8),
                controls=items,
            ),
            bgcolor=PALETTE["bg"],
            expand=True,
        )

    # -------------------------------------------------------------
    # History & About View
    # -------------------------------------------------------------
    def build_history_view(self) -> ft.Control:
        history_items = []

        def clear_history(e):
            def confirm_clear(ev):
                self.history.clear()
                self.close_modal()
                self.content_container.content = self.build_history_view()
                self.page.update()
                self.show_toast("История очищена 🗑️")

            def cancel_clear(ev):
                self.close_modal()

            dialog = ft.AlertDialog(
                bgcolor=PALETTE["card"],
                title=self.section_header(ft.Icons.DELETE_SWEEP, "Очистить историю?", "#F87171", PALETTE["danger_soft"]),
                content=ft.Text("Все сохраненные вычисления будут удалены из истории.", size=13, color=PALETTE["text_secondary"]),
                actions=[
                    ft.TextButton("Отмена", on_click=cancel_clear),
                    ft.FilledButton(
                        "Очистить",
                        style=ft.ButtonStyle(bgcolor=PALETTE["danger"]),
                        on_click=confirm_clear,
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            self.open_modal(dialog)

        def set_history_filter(val: str):
            self.history_filter = val
            self.content_container.content = self.build_history_view()
            self.page.update()

        clear_btn = ft.OutlinedButton(
            content=ft.Row(
                controls=[ft.Icon(ft.Icons.DELETE_SWEEP, size=15), ft.Text("Очистить", size=12)],
                spacing=4,
                tight=True,
            ),
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
            on_click=clear_history,
        )

        fav_count = len([h for h in self.history if h.get("favorite")])
        filter_row = ft.Row(
            controls=[
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Text(
                                f"Все ({len(self.history)})",
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.WHITE if self.history_filter == "all" else PALETTE["text_muted"],
                            ),
                            padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                            bgcolor=PALETTE["primary"] if self.history_filter == "all" else PALETTE["card"],
                            border=ft.Border.all(0.8, PALETTE["accent"] if self.history_filter == "all" else PALETTE["border"]),
                            border_radius=10,
                            ink=True,
                            on_click=lambda e: set_history_filter("all"),
                        ),
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.STAR_ROUNDED, size=14, color=PALETTE["warning"]),
                                    ft.Text(
                                        f"Избранное ({fav_count})",
                                        size=12,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.Colors.WHITE if self.history_filter == "fav" else PALETTE["text_muted"],
                                    ),
                                ],
                                spacing=4,
                                tight=True,
                            ),
                            padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                            bgcolor=PALETTE["primary"] if self.history_filter == "fav" else PALETTE["card"],
                            border=ft.Border.all(0.8, PALETTE["accent"] if self.history_filter == "fav" else PALETTE["border"]),
                            border_radius=10,
                            ink=True,
                            on_click=lambda e: set_history_filter("fav"),
                        ),
                    ],
                    spacing=6,
                    tight=True,
                ),
                clear_btn,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            spacing=8,
            run_spacing=6,
        )
        history_items.append(filter_row)

        displayed_list = self.history if self.history_filter == "all" else [h for h in self.history if h.get("favorite")]

        if not displayed_list:
            history_items.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Container(
                                content=ft.Icon(ft.Icons.HISTORY_ROUNDED, size=44, color=PALETTE["accent"]),
                                padding=16,
                                bgcolor=PALETTE["accent_soft"],
                                shape=ft.BoxShape.CIRCLE,
                            ),
                            ft.Text("История пуста", size=16, weight=ft.FontWeight.BOLD, color=PALETTE["text"]),
                            ft.Text(
                                "Здесь будут сохраняться вычисленные вами пределы с результатами и временем.",
                                size=12,
                                color=PALETTE["text_muted"],
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.FilledTonalButton(
                                content=ft.Row(
                                    controls=[ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, size=15), ft.Text("Решить первый пример", size=12)],
                                    spacing=4,
                                    tight=True,
                                ),
                                style=ft.ButtonStyle(bgcolor=PALETTE["surface_alt"], shape=ft.RoundedRectangleBorder(radius=10)),
                                on_click=self.load_random_example,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=28,
                    bgcolor=PALETTE["card"],
                    border=ft.Border.all(1, PALETTE["border"]),
                    border_radius=18,
                    alignment=ft.Alignment.CENTER,
                )
            )

        for item in displayed_list:
            d_label = "x → " + item["point"]
            if item["dir"] == "+":
                d_label += "⁺"
            elif item["dir"] == "-":
                d_label += "⁻"

            def restore_item(e, it=item):
                self.expr_input.value = it["expr"]
                self.var_input.value = it["var"]
                self.point_input.value = it["point"]
                self.dir_dropdown.value = it["dir"]
                self.update_live_preview()
                self.update_chip_highlights()
                self.switch_dock_tab(0)
                self.on_calculate_click(None)

            def toggle_item_fav(e, it=item):
                it["favorite"] = not it.get("favorite", False)
                self.content_container.content = self.build_history_view()
                self.page.update()

            fav_icon = ft.IconButton(
                icon=ft.Icons.STAR_ROUNDED if item.get("favorite") else ft.Icons.STAR_BORDER_ROUNDED,
                icon_color=PALETTE["warning"] if item.get("favorite") else PALETTE["text_muted"],
                icon_size=18,
                tooltip="В избранное",
                on_click=lambda e, it=item: toggle_item_fav(e, it),
            )

            res_display = item["result"]
            if not res_display.startswith("✨"):
                res_display = f"= {res_display}"

            history_items.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Text(f"lim ({d_label}) [{item['expr']}]", weight=ft.FontWeight.BOLD, size=13, color=PALETTE["text"], overflow=ft.TextOverflow.ELLIPSIS, max_lines=2),
                                    ft.Text(f"Время: {item.get('time', '--:--')}", size=11, color=PALETTE["text_muted"]),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            ft.Row(
                                controls=[
                                    ft.Container(
                                        content=ft.Text(res_display, weight=ft.FontWeight.BOLD, size=12, color=PALETTE["success"]),
                                        padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                                        bgcolor=PALETTE["success_soft"],
                                        border_radius=8,
                                    ),
                                    fav_icon,
                                ],
                                spacing=4,
                                tight=True,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                    bgcolor=PALETTE["card"],
                    border=ft.Border.all(1, PALETTE["border"]),
                    border_radius=14,
                    ink=True,
                    on_click=restore_item,
                )
            )

        # About Card
        about_card = ft.Container(
            content=ft.Column(
                controls=[
                    self.section_header(ft.Icons.VERIFIED_USER_ROUNDED, "Об авторе и проекте", PALETTE["indigo"], PALETTE["indigo_soft"]),
                    ft.Text(
                        "LimitApp v1.8.0 Studio AI Pro — Нарницкий Роман (никнейм Syrok).\n\n"
                        "Умный интерактивный репетитор по высшей математике: пошаговый расчет пределов, "
                        "визуальное исследование ε-δ, сравнение методов и интеграция с Google Gemini AI.",
                        size=12,
                        color=PALETTE["text_muted"],
                    ),
                    ft.Row(
                        controls=[
                            ft.FilledTonalButton(
                                content=ft.Row([ft.Icon(ft.Icons.SEND, size=14), ft.Text("Telegram: @syrok_dev", size=11)], spacing=4, tight=True),
                                style=ft.ButtonStyle(bgcolor=PALETTE["surface_alt"], shape=ft.RoundedRectangleBorder(radius=10)),
                                url="https://t.me/syrok_dev",
                            ),
                            ft.FilledTonalButton(
                                content=ft.Row([ft.Icon(ft.Icons.CODE, size=14), ft.Text("GitHub Репозиторий", size=11)], spacing=4, tight=True),
                                style=ft.ButtonStyle(bgcolor=PALETTE["surface_alt"], shape=ft.RoundedRectangleBorder(radius=10)),
                                url="https://github.com/MaloyDevil/limitapp",
                            ),
                        ],
                        spacing=8,
                        wrap=True,
                    ),
                ],
                spacing=10,
            ),
            padding=16,
            bgcolor=PALETTE["card"],
            border=ft.Border.all(1, PALETTE["border"]),
            border_radius=18,
        )
        history_items.append(about_card)

        return ft.Container(
            content=ft.ListView(
                expand=True,
                spacing=10,
                padding=ft.Padding.only(bottom=8),
                controls=history_items,
            ),
            bgcolor=PALETTE["bg"],
            expand=True,
        )


def main(page: ft.Page):
    LimitApp(page)


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main, assets_dir="assets")
    else:
        ft.app(target=main, assets_dir="assets")
