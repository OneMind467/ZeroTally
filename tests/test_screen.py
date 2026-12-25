"""Unit tests for permissionless lifecycle-bound ScreenAwakeController."""

import importlib
from typing import Callable, List, Optional, Tuple

import pytest

from tally_app.screen import ScreenAwakeController, _load_android_bridge, _load_ios_bridge


class _FakeDecorView:
    def __init__(self) -> None:
        self.filter_touches_calls: List[bool] = []

    def setFilterTouchesWhenObscured(self, enabled: bool) -> None:
        self.filter_touches_calls.append(enabled)


class _FakeWindow:
    def __init__(self, decor_view: Optional[_FakeDecorView] = None) -> None:
        self.calls: List[Tuple[str, int]] = []
        self._decor_view = _FakeDecorView() if decor_view is None else decor_view

    def addFlags(self, flag: int) -> None:
        self.calls.append(("add", flag))

    def clearFlags(self, flag: int) -> None:
        self.calls.append(("clear", flag))

    def getDecorView(self) -> Optional[_FakeDecorView]:
        return self._decor_view


class _FakeWindowNoDecor(_FakeWindow):
    def getDecorView(self) -> Optional[_FakeDecorView]:
        return None


class _FakeActivity:
    def __init__(self, window: Optional[_FakeWindow]) -> None:
        self._window = window

    def getWindow(self) -> Optional[_FakeWindow]:
        return self._window


class _FakePythonActivity:
    def __init__(self, activity: Optional[_FakeActivity]) -> None:
        self.mActivity = activity


class _FakeLayoutParams:
    FLAG_KEEP_SCREEN_ON = 128
    FLAG_SECURE = 8192


class _FakeIOSApp:
    def __init__(self) -> None:
        self.calls: List[bool] = []

    def setIdleTimerDisabled_(self, disabled: bool) -> None:
        self.calls.append(disabled)


class _FakeUIApplication:
    def __init__(self, app: Optional[_FakeIOSApp]) -> None:
        self._app = app

    def sharedApplication(self) -> Optional[_FakeIOSApp]:
        return self._app


def test_desktop_state_transitions() -> None:
    controller = ScreenAwakeController(platform_name="win")
    assert controller.is_active is False
    controller.acquire()
    assert controller.is_active is True
    controller.release()
    assert controller.is_active is False


def test_android_flag_keep_screen_on_on_ui_thread() -> None:
    window = _FakeWindow()
    activity_cls = _FakePythonActivity(_FakeActivity(window))
    ui_thread_invocations = 0

    def fake_run_on_ui_thread(fn: Callable[[], None]) -> Callable[[], None]:
        def wrapper() -> None:
            nonlocal ui_thread_invocations
            ui_thread_invocations += 1
            fn()

        return wrapper

    controller = ScreenAwakeController(
        platform_name="android",
        android_bridge=(activity_cls, _FakeLayoutParams, fake_run_on_ui_thread),
    )

    controller.acquire()
    assert controller.is_active is True
    assert window.calls == [("add", 128)]
    assert ui_thread_invocations == 1

    controller.release()
    assert controller.is_active is False
    assert window.calls == [("add", 128), ("clear", 128)]
    assert ui_thread_invocations == 2


def test_android_harden_window_sets_flag_secure_and_tapjacking_filter() -> None:
    decor_view = _FakeDecorView()
    window = _FakeWindow(decor_view=decor_view)
    activity_cls = _FakePythonActivity(_FakeActivity(window))
    ui_thread_invocations = 0

    def fake_run_on_ui_thread(fn: Callable[[], None]) -> Callable[[], None]:
        def wrapper() -> None:
            nonlocal ui_thread_invocations
            ui_thread_invocations += 1
            fn()

        return wrapper

    controller = ScreenAwakeController(
        platform_name="android",
        android_bridge=(activity_cls, _FakeLayoutParams, fake_run_on_ui_thread),
    )

    assert controller.is_hardened is False
    controller.harden_window()
    assert controller.is_hardened is True
    assert window.calls == [("add", 8192)]
    assert decor_view.filter_touches_calls == [True]
    assert ui_thread_invocations == 1

    # Acquiring and releasing FLAG_KEEP_SCREEN_ON must NEVER clear FLAG_SECURE
    # or disable filterTouchesWhenObscured.
    controller.acquire()
    controller.release()
    assert controller.is_hardened is True
    assert window.calls == [("add", 8192), ("add", 128), ("clear", 128)]
    assert decor_view.filter_touches_calls == [True]
    assert ui_thread_invocations == 3


def test_android_handles_missing_activity_or_window() -> None:
    def passthrough(fn: Callable[[], None]) -> Callable[[], None]:
        return fn

    no_activity = ScreenAwakeController(
        platform_name="android",
        android_bridge=(_FakePythonActivity(None), _FakeLayoutParams, passthrough),
    )
    no_activity.harden_window()
    no_activity.acquire()
    no_activity.release()

    no_window = ScreenAwakeController(
        platform_name="android",
        android_bridge=(_FakePythonActivity(_FakeActivity(None)), _FakeLayoutParams, passthrough),
    )
    no_window.harden_window()
    no_window.acquire()
    no_window.release()

    no_decor = ScreenAwakeController(
        platform_name="android",
        android_bridge=(
            _FakePythonActivity(_FakeActivity(_FakeWindowNoDecor())),
            _FakeLayoutParams,
            passthrough,
        ),
    )
    no_decor.harden_window()
    assert no_decor.is_hardened is True


def test_ios_idle_timer_toggling() -> None:
    ios_app = _FakeIOSApp()
    controller = ScreenAwakeController(
        platform_name="ios",
        ios_bridge=_FakeUIApplication(ios_app),
    )

    controller.acquire()
    assert controller.is_active is True
    controller.release()
    assert controller.is_active is False
    assert ios_app.calls == [True, False]


def test_dynamic_bridge_loaders(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded: List[str] = []
    sentinel_activity = object()
    sentinel_layout_params = object()
    sentinel_runner = object()
    sentinel_ui_app = object()
    frameworks: List[str] = []

    class _FakeRunnableMod:
        run_on_ui_thread = sentinel_runner

    class _FakeJniusMod:
        @staticmethod
        def autoclass(name: str) -> object:
            if name == "org.kivy.android.PythonActivity":
                return sentinel_activity
            if name == "android.view.WindowManager$LayoutParams":
                return sentinel_layout_params
            raise AssertionError(f"Unexpected Java class: {name}")

    class _FakePyobjusMod:
        @staticmethod
        def autoclass(name: str) -> object:
            assert name == "UIApplication"
            return sentinel_ui_app

    class _FakeDylibMod:
        @staticmethod
        def load_framework(path: str) -> None:
            frameworks.append(path)

    fake_modules = {
        "android.runnable": _FakeRunnableMod,
        "jnius": _FakeJniusMod,
        "pyobjus": _FakePyobjusMod,
        "pyobjus.dylib_manager": _FakeDylibMod,
    }

    def fake_import(name: str) -> object:
        loaded.append(name)
        return fake_modules[name]

    monkeypatch.setattr(importlib, "import_module", fake_import)

    activity_cls, layout_params_cls, runner = _load_android_bridge()
    assert activity_cls is sentinel_activity
    assert layout_params_cls is sentinel_layout_params
    assert runner is sentinel_runner
    assert loaded == ["android.runnable", "jnius"]

    ui_app_cls = _load_ios_bridge()
    assert ui_app_cls is sentinel_ui_app
    assert loaded == ["android.runnable", "jnius", "pyobjus", "pyobjus.dylib_manager"]
    assert frameworks == ["/System/Library/Frameworks/UIKit.framework"]


def test_controller_attributes_immutable() -> None:
    controller = ScreenAwakeController(platform_name="win")
    assert not hasattr(controller, "__dict__")
    with pytest.raises(AttributeError):
        controller._active = True  # type: ignore[misc]
    with pytest.raises(AttributeError):
        controller._hardened = True  # type: ignore[misc]
    with pytest.raises(AttributeError):
        del controller._active  # type: ignore[misc]
    with pytest.raises(AttributeError):
        del controller._hardened  # type: ignore[misc]
