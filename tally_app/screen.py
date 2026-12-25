"""Permissionless lifecycle-bound screen-awake and window-security controller.

Platform behavior:
- Android:
  - Applies WindowManager.LayoutParams.FLAG_SECURE permanently on the active
    window (blocks screenshots, screen recording, unsecure displays, and Recents
    thumbnail snapshots persisted to disk).
  - Enables View.setFilterTouchesWhenObscured(True) on the decor view to block
    tapjacking/overlay touch hijacking without requiring HIDE_OVERLAY_WINDOWS.
  - Applies/clears WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON on the active
    window via the UI thread. Avoids the WAKE_LOCK permission completely.
- iOS: Toggles UIApplication.sharedApplication().idleTimerDisabled via pyobjus.
- Desktop / other: Tracks logical active/hardened state safely without OS calls.

Zero file I/O, zero network imports, zero logging, zero print output.
"""

import importlib
import threading
from typing import Any, Callable, NoReturn, Optional, Tuple

_ANDROID_FLAG_SECURE_DEFAULT = 0x00002000


def _detect_platform() -> str:
    try:
        from kivy.utils import platform as kivy_platform

        return str(kivy_platform)
    except Exception:
        return "unknown"


def _load_android_bridge() -> Tuple[Any, Any, Callable[[Callable[..., Any]], Callable[..., Any]]]:
    runnable_mod = importlib.import_module("android.runnable")
    jnius_mod = importlib.import_module("jnius")
    autoclass = jnius_mod.autoclass

    python_activity = autoclass("org.kivy.android.PythonActivity")
    layout_params = autoclass("android.view.WindowManager$LayoutParams")
    return python_activity, layout_params, runnable_mod.run_on_ui_thread


def _load_ios_bridge() -> Any:
    pyobjus_mod = importlib.import_module("pyobjus")
    dylib_mod = importlib.import_module("pyobjus.dylib_manager")

    dylib_mod.load_framework("/System/Library/Frameworks/UIKit.framework")
    return pyobjus_mod.autoclass("UIApplication")


class ScreenAwakeController:
    """Manages permissionless screen-awake state and permanent window hardening."""

    __slots__ = (
        "_platform",
        "_active",
        "_hardened",
        "_lock",
        "_android_activity_cls",
        "_android_layout_params_cls",
        "_android_run_on_ui_thread",
        "_ios_ui_app_cls",
    )

    _platform: str
    _active: bool
    _hardened: bool
    _lock: threading.Lock
    _android_activity_cls: Any
    _android_layout_params_cls: Any
    _android_run_on_ui_thread: Optional[Callable[[Callable[..., Any]], Callable[..., Any]]]
    _ios_ui_app_cls: Any

    def __init__(
        self,
        platform_name: Optional[str] = None,
        android_bridge: Optional[Tuple[Any, Any, Callable[..., Any]]] = None,
        ios_bridge: Optional[Any] = None,
    ) -> None:
        resolved_platform = _detect_platform() if platform_name is None else platform_name
        object.__setattr__(self, "_platform", resolved_platform)
        object.__setattr__(self, "_active", False)
        object.__setattr__(self, "_hardened", False)
        object.__setattr__(self, "_lock", threading.Lock())
        object.__setattr__(self, "_android_activity_cls", None)
        object.__setattr__(self, "_android_layout_params_cls", None)
        object.__setattr__(self, "_android_run_on_ui_thread", None)
        object.__setattr__(self, "_ios_ui_app_cls", None)

        if resolved_platform == "android":
            activity_cls, layout_params_cls, runner = (
                _load_android_bridge() if android_bridge is None else android_bridge
            )
            object.__setattr__(self, "_android_activity_cls", activity_cls)
            object.__setattr__(self, "_android_layout_params_cls", layout_params_cls)
            object.__setattr__(self, "_android_run_on_ui_thread", runner)
        elif resolved_platform == "ios":
            ui_app_cls = _load_ios_bridge() if ios_bridge is None else ios_bridge
            object.__setattr__(self, "_ios_ui_app_cls", ui_app_cls)

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("ScreenAwakeController attributes are read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("ScreenAwakeController attributes cannot be deleted")

    @property
    def is_active(self) -> bool:
        with self._lock:
            return self._active

    @property
    def is_hardened(self) -> bool:
        with self._lock:
            return self._hardened

    def harden_window(self) -> None:
        """Apply permanent window protections (FLAG_SECURE + tapjacking filter).

        Never cleared on pause/stop so Recents thumbnails remain blanked.
        """
        with self._lock:
            self._apply_window_hardening()
            object.__setattr__(self, "_hardened", True)

    def acquire(self) -> None:
        """Keep the display awake while the app is active in the foreground."""
        with self._lock:
            self._apply_flag(True)
            object.__setattr__(self, "_active", True)

    def release(self) -> None:
        """Restore normal OS screen sleep behavior immediately."""
        with self._lock:
            self._apply_flag(False)
            object.__setattr__(self, "_active", False)

    def _apply_window_hardening(self) -> None:
        if self._platform != "android":
            return

        activity_cls = self._android_activity_cls
        layout_params_cls = self._android_layout_params_cls
        run_on_ui_thread = self._android_run_on_ui_thread
        if activity_cls is None or layout_params_cls is None or run_on_ui_thread is None:
            return

        secure_flag = getattr(layout_params_cls, "FLAG_SECURE", _ANDROID_FLAG_SECURE_DEFAULT)

        @run_on_ui_thread
        def _harden_on_ui_thread() -> None:
            activity = activity_cls.mActivity
            if activity is None:
                return
            window = activity.getWindow()
            if window is None:
                return
            window.addFlags(secure_flag)
            get_decor = getattr(window, "getDecorView", None)
            if callable(get_decor):
                decor_view = get_decor()
                if decor_view is not None:
                    set_filter = getattr(decor_view, "setFilterTouchesWhenObscured", None)
                    if callable(set_filter):
                        set_filter(True)

        _harden_on_ui_thread()

    def _apply_flag(self, keep_on: bool) -> None:
        if self._platform == "android":
            activity_cls = self._android_activity_cls
            layout_params_cls = self._android_layout_params_cls
            run_on_ui_thread = self._android_run_on_ui_thread
            if activity_cls is None or layout_params_cls is None or run_on_ui_thread is None:
                return

            flag = layout_params_cls.FLAG_KEEP_SCREEN_ON

            @run_on_ui_thread
            def _toggle_window_flag() -> None:
                activity = activity_cls.mActivity
                if activity is None:
                    return
                window = activity.getWindow()
                if window is None:
                    return
                if keep_on:
                    window.addFlags(flag)
                else:
                    window.clearFlags(flag)

            _toggle_window_flag()
        elif self._platform == "ios":
            ui_app_cls = self._ios_ui_app_cls
            if ui_app_cls is None:
                return
            shared_app = ui_app_cls.sharedApplication()
            if shared_app is None:
                return
            shared_app.setIdleTimerDisabled_(bool(keep_on))
