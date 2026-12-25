"""Application entry point.

Disables Kivy configuration files, file logging, console logging, and
environment config parsing BEFORE any Kivy module is imported.
"""

import os

os.environ["KIVY_NO_CONFIG"] = "1"
os.environ["KIVY_NO_FILELOG"] = "1"
os.environ["KIVY_NO_CONSOLELOG"] = "1"
os.environ["KIVY_NO_ENV_CONFIG"] = "1"
os.environ["KIVY_NO_ARGS"] = "1"

from tally_app.ui import TallyCounterApp  # noqa: E402


def main() -> None:
    TallyCounterApp().run()


if __name__ == "__main__":
    main()
