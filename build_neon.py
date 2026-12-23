"""Build lightweight Neon Functions archives from the public release files."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent


def build(bootstrap):
    module = "bootstrap_neon" if bootstrap else "neon_runtime"
    target = ROOT / (module + ".zip")
    with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=8) as archive:
        archive.writestr(".neon/function.json", json.dumps(
            {"format": 1, "app": module + ":app", "python": "3.14"}))
        if bootstrap:
            archive.write(ROOT / "bootstrap_neon.py", "bootstrap_neon.py")
        for name in ("neon_app.py", "neon_runtime.py", "neon-wheels.json"):
            archive.write(ROOT / name, name)
        for folder in ("CarrierApp", "Carrier_Counsil", "core", "Student", "templates", "fixtures"):
            for path in sorted((ROOT / folder).rglob("*")):
                if not path.is_file() or path.name.startswith("test") or "__pycache__" in path.parts:
                    continue
                if path.suffix in {".py", ".json", ".txt", ".html", ".js"}:
                    archive.write(path, path.relative_to(ROOT))
        static = ROOT / "CarrierApp/static"
        for path in sorted(static.rglob("*")):
            if path.is_file() and path.suffix in {".css", ".js", ".svg"}:
                archive.write(path, "staticfiles/" + path.relative_to(static).as_posix())
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    build(True)
    build(False)
