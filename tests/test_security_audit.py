"""Static AST, runtime zero-filesystem-footprint, and buildozer.spec audits."""

import ast
import configparser
import os
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_IMPORTS = frozenset(
    {
        "logging",
        "sqlite3",
        "shelve",
        "pickle",
        "socket",
        "urllib",
        "http",
        "requests",
        "ssl",
        "ftplib",
        "smtplib",
        "subprocess",
        "shutil",
        "tempfile",
        "pathlib",
        "io",
    }
)


def _source_files() -> list[Path]:
    files = [PROJECT_ROOT / "main.py"]
    files.extend(sorted((PROJECT_ROOT / "tally_app").glob("*.py")))
    return files


def test_ast_forbids_io_network_logging_and_print() -> None:
    for path in _source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in FORBIDDEN_IMPORTS, (
                        f"Forbidden import '{alias.name}' in {path.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                assert root_mod not in FORBIDDEN_IMPORTS, (
                    f"Forbidden from-import '{node.module}' in {path.name}"
                )
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id != "print", f"Forbidden print() in {path.name}"
                assert node.func.id != "open", f"Forbidden open() in {path.name}"


def test_main_sets_kivy_hardening_env_before_import() -> None:
    source = (PROJECT_ROOT / "main.py").read_text(encoding="utf-8")
    import_pos = source.index("from tally_app.ui import TallyCounterApp")
    required_flags = (
        'os.environ["KIVY_NO_CONFIG"] = "1"',
        'os.environ["KIVY_NO_FILELOG"] = "1"',
        'os.environ["KIVY_NO_CONSOLELOG"] = "1"',
        'os.environ["KIVY_NO_ENV_CONFIG"] = "1"',
        'os.environ["KIVY_NO_ARGS"] = "1"',
    )
    for flag in required_flags:
        assert flag in source, f"Missing {flag} in main.py"
        assert source.index(flag) < import_pos, f"{flag} must be set before importing tally_app"


def test_runtime_zero_filesystem_footprint(tmp_path: Path) -> None:
    isolated_home = tmp_path / "isolated_home"
    isolated_home.mkdir()

    env = os.environ.copy()
    env["HOME"] = str(isolated_home)
    env["USERPROFILE"] = str(isolated_home)
    env["KIVY_HOME"] = str(isolated_home / ".kivy")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MESA_SHADER_CACHE_DISABLE"] = "true"

    code = (
        "import main; "
        "app = main.TallyCounterApp(); "
        "assert app.user_data_dir == ''; "
        "root = app.build(); "
        "app.root = root; "
        "app.on_start(); "
        "root.handle_increment(); "
        "root.handle_increment(); "
        "root.handle_decrement(); "
        "app.on_pause(); "
        "app.on_resume(); "
        "app.on_stop(); "
        "assert root.counter.value == 0"
    )

    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Subprocess failed: {result.stderr}"
    assert list(isolated_home.rglob("*")) == [], (
        f"Unexpected files created: {list(isolated_home.rglob('*'))}"
    )


def _read_png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Not a valid PNG: {path}"
    assert data[12:16] == b"IHDR", f"Missing IHDR chunk: {path}"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def _resolve_spec_path(raw_value: str) -> Path:
    return PROJECT_ROOT / raw_value.replace("%(source.dir)s/", "").replace("%(source.dir)s", ".")


def test_buildozer_spec_hardening() -> None:
    spec_path = PROJECT_ROOT / "buildozer.spec"
    assert spec_path.is_file()

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(spec_path, encoding="utf-8")

    assert parser.get("app", "title").strip() == "ZeroTally"
    assert parser.get("app", "package.name").strip() == "zerotally"
    assert parser.get("app", "android.permissions").strip() == ""
    assert parser.getboolean("app", "android.wakelock") is False
    assert parser.getboolean("app", "android.allow_backup") is False
    assert parser.getint("app", "android.api") == 36
    assert parser.getint("app", "android.minapi") == 24
    assert parser.getint("app", "android.ndk_api") == 24

    requirements = {
        item.strip() for item in parser.get("app", "requirements").split(",")
    }
    assert "kivy==2.3.2" in requirements
    assert "pyjnius" in requirements
    assert parser.getint("buildozer", "log_level") == 0

    exclude_dirs = {
        entry.strip() for entry in parser.get("app", "source.exclude_dirs").split(",")
    }
    assert "tests" in exclude_dirs
    assert ".github" in exclude_dirs
    assert ".venv" in exclude_dirs
    assert "android_res" in exclude_dirs
    assert "assets" in exclude_dirs
    assert "p4a_recipes" in exclude_dirs

    local_recipes_dir = _resolve_spec_path(parser.get("app", "p4a.local_recipes").strip())
    kivy_recipe_file = local_recipes_dir / "kivy" / "__init__.py"
    assert kivy_recipe_file.is_file()
    assert "needs_no_ast_str_patch" in kivy_recipe_file.read_text(encoding="utf-8")

    # Verify Android 12/13+ data extraction rules XML excludes all domains.
    add_resources = parser.get("app", "android.add_resources").strip()
    assert "data_extraction_rules.xml" in add_resources
    rules_src = _resolve_spec_path(add_resources.split(":", 1)[0].strip())
    assert rules_src.is_file()
    rules_root = ET.fromstring(rules_src.read_text(encoding="utf-8"))
    expected_domains = {"root", "file", "database", "sharedpref", "external"}
    for section in ("cloud-backup", "device-transfer"):
        section_el = rules_root.find(section)
        assert section_el is not None, f"Missing <{section}> in data_extraction_rules.xml"
        excluded = {el.attrib.get("domain") for el in section_el.findall("exclude")}
        assert expected_domains.issubset(excluded), (
            f"<{section}> missing exclusions: {expected_domains - excluded}"
        )

    # Verify extra manifest application arguments file.
    extra_args_raw = parser.get("app", "android.extra_manifest_application_arguments").strip()
    extra_args_path = _resolve_spec_path(extra_args_raw)
    assert extra_args_path.is_file()
    extra_args_text = extra_args_path.read_text(encoding="utf-8")
    assert 'android:fullBackupContent="false"' in extra_args_text
    assert 'android:dataExtractionRules="@xml/data_extraction_rules"' in extra_args_text
    assert 'android:usesCleartextTraffic="false"' in extra_args_text

    # Verify legacy & adaptive icons exist and are valid 512x512 PNGs.
    for key in (
        "icon.filename",
        "icon.adaptive_foreground.filename",
        "icon.adaptive_background.filename",
    ):
        icon_path = _resolve_spec_path(parser.get("app", key).strip())
        assert icon_path.is_file(), f"Missing icon for {key}: {icon_path}"
        assert _read_png_dimensions(icon_path) == (512, 512), f"Icon must be 512x512: {icon_path}"

    # Verify release signing disables legacy v1 JAR signing and enables v2/v3.
    build_script = (PROJECT_ROOT / "scripts" / "build_and_sign.sh").read_text(encoding="utf-8")
    assert "--v1-signing-enabled false" in build_script
    assert "--v2-signing-enabled true" in build_script
    assert "--v3-signing-enabled true" in build_script

    # Verify GitHub Actions workflow enforces least-privilege, manifest audit, and v2/v3 signing.
    workflow_path = PROJECT_ROOT / ".github" / "workflows" / "build-android.yml"
    assert workflow_path.is_file()
    workflow_text = workflow_path.read_text(encoding="utf-8")
    assert "contents: read" in workflow_text
    assert "audit_manifest.sh" in workflow_text
    assert "--v1-signing-enabled false" in workflow_text
    assert "--v2-signing-enabled true" in workflow_text
    assert "--v3-signing-enabled true" in workflow_text
