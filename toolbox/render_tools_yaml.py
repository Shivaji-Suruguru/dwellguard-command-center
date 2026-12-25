#!/usr/bin/env python3
"""Renders `toolbox/tools.template.yaml` into a ready-to-run MCP Toolbox config
for DwellGuard, resolving the local data directory and keeping any `${...}`
secret placeholders as runtime environment variables (never written to disk).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv() -> None:
    """Loads repo-root .env into os.environ without overwriting explicit exports."""
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


def posix_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/")


def render_tools_yaml(template_path: Path, output_path: Path, data_dir: Path | None = None) -> None:
    data_dir = data_dir or Path(os.environ.get("DWELLGUARD_DATA_DIR", str(ROOT / "data")))
    if not (data_dir / "dwellguard_ops.db").is_file():
        sys.exit(
            f"Error: {data_dir / 'dwellguard_ops.db'} not found. "
            "Run `python3 data/generate_dwellguard_data.py` first."
        )

    subs = {
        "{{DATA_DIR}}": posix_path(data_dir),
        "{{PROJECT_ID}}": os.environ.get("PROJECT_ID", "local"),
    }

    rendered = template_path.read_text(encoding="utf-8")
    for token, value in subs.items():
        rendered = rendered.replace(token, value)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    print(f"[OK] Rendered MCP Toolbox config -> {output_path} (data_dir={posix_path(data_dir)})")


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Render Toolbox tools.yaml from tools.template.yaml.")
    parser.add_argument("--template", default=str(ROOT / "toolbox" / "tools.template.yaml"))
    parser.add_argument("--output", default=str(ROOT / "toolbox" / "tools.yaml"))
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args()
    render_tools_yaml(
        Path(args.template),
        Path(args.output),
        Path(args.data_dir) if args.data_dir else None,
    )


if __name__ == "__main__":
    main()
