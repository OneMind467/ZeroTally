"""UI state sync, responsiveness, and app lifecycle tests."""

import os

os.environ["KIVY_NO_CONFIG"] = "1"
os.environ["KIVY_NO_FILELOG"] = "1"
os.environ["KIVY_NO_CONSOLELOG"] = "1"
os.environ["KIVY_NO_ENV_CONFIG"] = "1"
os.environ["KIVY_NO_ARGS"] = "1"

import pytest

from tally_app.counter import TallyCounter
from tally_app.screen import ScreenAwakeController
from tally_app.ui import TallyCounterApp, TallyRoot


def test_initial_ui_state_and_button_sync() -> None:
    root = TallyRoot(counter=TallyCounter())

    assert root.count_label.text == "0"
    assert root.decrement_button.disabled is True
    assert root.increment_button.disabled is False

    root.increment_button.dispatch("on_release")
    assert root.count_label.text == "1"
    assert root.decrement_button.disabled is False

    root.decrement_button.dispatch("on_release")
    assert root.count_label.text == "0"
    assert root.decrement_button.disabled is True

    root.handle_decrement()
    assert root.count_label.text == "0"
    assert root.decrement_button.disabled is True


def test_increment_button_disables_at_cap() -> None:
    root = TallyRoot(counter=TallyCounter(max_count=2))

    root.increment_button.dispatch("on_release")
    assert root.count_label.text == "1"
    assert root.increment_button.disabled is False

    root.increment_button.dispatch("on_release")
    assert root.count_label.text == "2"
    assert root.increment_button.disabled is True

    root.decrement_button.dispatch("on_release")
    assert root.count_label.text == "1"
    assert root.increment_button.disabled is False


@pytest.mark.parametrize(
    "screen_size",
    [(360, 640), (412, 915), (915, 412), (800, 1280)],
)
def test_responsive_layout_across_screen_sizes(screen_size: tuple[int, int]) -> None:
    root = TallyRoot(counter=TallyCounter())
    root.pos = (0, 0)
    root.size = screen_size
    root.do_layout()

    for label_text in ("0", "999999999"):
        root.count_label.text = label_text
        root._update_font_sizes()
        root.do_layout()

        assert root.count_label.width > 0
        assert root.count_label.height > 0
        assert root.count_label.font_size > 0
        assert root.decrement_button.width > 0
        assert root.decrement_button.height > 0
        assert root.increment_button.width > 0
        assert root.increment_button.height > 0

        w, h = screen_size
        assert 0 <= root.count_label.x and root.count_label.right <= w + 1
        assert 0 <= root.count_label.y and root.count_label.top <= h + 1
        assert root.decrement_button.width == pytest.approx(root.increment_button.width, abs=2)


def test_app_lifecycle_resets_state_and_releases_screen() -> None:
    counter = TallyCounter()
    screen = ScreenAwakeController(platform_name="win")
    app = TallyCounterApp(counter=counter, screen_controller=screen)
    app.root = app.build()

    assert isinstance(app.root, TallyRoot)
    assert app.title == "ZeroTally"
    assert app.user_data_dir == ""
    assert app.get_application_config() == ""
    assert app.open_settings() is False

    app.on_start()
    assert screen.is_hardened is True
    assert screen.is_active is True

    for _ in range(5):
        app.root.increment_button.dispatch("on_release")
    assert counter.value == 5
    assert app.root.count_label.text == "5"

    assert app.on_pause() is True
    assert screen.is_active is False
    assert screen.is_hardened is True

    app.on_resume()
    assert screen.is_active is True
    assert screen.is_hardened is True

    app.on_stop()
    assert screen.is_active is False
    assert screen.is_hardened is True
    assert counter.value == 0
    assert app.root.count_label.text == "0"
    assert app.root.decrement_button.disabled is True
