"""Minimal single-screen Kivy UI and lifecycle management.

Contains only:
- Count display label
- Decrement (-) button, disabled whenever count == 0
- Increment (+) button, disabled whenever count == max_count

Zero file I/O, zero network imports, zero logging, zero print output.
"""

from typing import Any, Optional

from kivy.app import App
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label

from tally_app.counter import TallyCounter
from tally_app.screen import ScreenAwakeController

_BG_COLOR = (0.059, 0.090, 0.165, 1.0)
_TEXT_COLOR = (0.973, 0.980, 0.988, 1.0)
_PLUS_BG_COLOR = (0.063, 0.725, 0.506, 1.0)
_MINUS_BG_COLOR = (0.200, 0.255, 0.333, 1.0)
_MINUS_DISABLED_COLOR = (0.118, 0.161, 0.231, 1.0)
_BUTTON_TEXT_COLOR = (1.0, 1.0, 1.0, 1.0)
_BUTTON_DISABLED_TEXT_COLOR = (0.478, 0.541, 0.627, 1.0)


class TallyRoot(BoxLayout):
    """Single-screen layout containing only the count display, +, and - buttons."""

    def __init__(self, counter: Optional[TallyCounter] = None, **kwargs: Any) -> None:
        super().__init__(
            orientation="vertical",
            padding=(dp(20), dp(32), dp(20), dp(32)),
            spacing=dp(16),
            **kwargs,
        )
        self.counter: TallyCounter = TallyCounter() if counter is None else counter

        with self.canvas.before:
            Color(*_BG_COLOR)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.count_label = Label(
            text=str(self.counter.value),
            bold=True,
            color=_TEXT_COLOR,
            halign="center",
            valign="middle",
            size_hint=(1, 0.65),
        )

        button_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(16),
            size_hint=(1, 0.35),
        )

        self.decrement_button = Button(
            text="-",
            bold=True,
            background_normal="",
            background_down="",
            background_disabled_normal="",
            background_color=_MINUS_BG_COLOR,
            color=_BUTTON_TEXT_COLOR,
            disabled_color=_BUTTON_DISABLED_TEXT_COLOR,
        )
        self.decrement_button.bind(on_release=self.handle_decrement)

        self.increment_button = Button(
            text="+",
            bold=True,
            background_normal="",
            background_down="",
            background_disabled_normal="",
            background_color=_PLUS_BG_COLOR,
            color=_BUTTON_TEXT_COLOR,
            disabled_color=_BUTTON_DISABLED_TEXT_COLOR,
        )
        self.increment_button.bind(on_release=self.handle_increment)

        button_row.add_widget(self.decrement_button)
        button_row.add_widget(self.increment_button)

        self.add_widget(self.count_label)
        self.add_widget(button_row)

        self.bind(pos=self._update_background, size=self._update_layout)
        self.sync_ui()
        self._update_font_sizes()

    def _update_background(self, *args: Any) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size

    def _update_layout(self, *args: Any) -> None:
        self._update_background()
        self._update_font_sizes()

    def _update_font_sizes(self) -> None:
        width = max(self.width, 1.0)
        height = max(self.height, 1.0)
        digit_count = max(len(self.count_label.text), 1)

        # Keep large values (up to 999999999) readable without horizontal clipping.
        width_limited = (width * 0.85) / (digit_count * 0.65)
        height_limited = height * 0.28
        self.count_label.font_size = max(min(width_limited, height_limited), dp(24))

        button_font = max(min(width * 0.14, height * 0.14), dp(28))
        self.decrement_button.font_size = button_font
        self.increment_button.font_size = button_font
        self.count_label.text_size = (width * 0.9, None)

    def sync_ui(self) -> None:
        """Synchronize displayed value and button enabled states with counter."""
        self.count_label.text = str(self.counter.value)

        can_dec = self.counter.can_decrement
        self.decrement_button.disabled = not can_dec
        self.decrement_button.background_color = (
            _MINUS_BG_COLOR if can_dec else _MINUS_DISABLED_COLOR
        )

        can_inc = self.counter.can_increment
        self.increment_button.disabled = not can_inc
        self.increment_button.background_color = (
            _PLUS_BG_COLOR if can_inc else _MINUS_DISABLED_COLOR
        )

        self._update_font_sizes()

    def handle_increment(self, *args: Any) -> int:
        new_value = self.counter.increment()
        self.sync_ui()
        return new_value

    def handle_decrement(self, *args: Any) -> int:
        new_value = self.counter.decrement()
        self.sync_ui()
        return new_value


class TallyCounterApp(App):
    """Zero-storage, permissionless keep-screen-on tally counter app."""

    title = "ZeroTally"
    use_kivy_settings = False

    def __init__(
        self,
        counter: Optional[TallyCounter] = None,
        screen_controller: Optional[ScreenAwakeController] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._counter: TallyCounter = TallyCounter() if counter is None else counter
        self._screen: ScreenAwakeController = (
            ScreenAwakeController() if screen_controller is None else screen_controller
        )

    @property
    def user_data_dir(self) -> str:
        # Never resolve or create a writable user data directory on disk.
        return ""

    def get_application_config(self, defaultpath: str = "") -> str:
        # Never read or write an application configuration file on disk.
        return ""

    def open_settings(self, *args: Any, **kwargs: Any) -> bool:
        # Disable the Kivy settings panel to prevent config file creation.
        return False

    def build(self) -> TallyRoot:
        return TallyRoot(counter=self._counter)

    def on_start(self) -> None:
        self._screen.harden_window()
        self._screen.acquire()

    def on_pause(self) -> bool:
        self._screen.release()
        return True

    def on_resume(self) -> None:
        self._screen.harden_window()
        self._screen.acquire()

    def on_stop(self) -> None:
        self._screen.release()
        self._counter.reset()
        if isinstance(self.root, TallyRoot):
            self.root.sync_ui()
