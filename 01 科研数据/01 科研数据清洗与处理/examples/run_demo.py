#!/usr/bin/env python3
"""Run the bundled synthetic example end to end inside a separate directory."""

from pathlib import Path
import argparse
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    """Invoke a Python script without generating bytecode."""
    subprocess.run([sys.executable, "-B", *map(str, args)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New or empty directory for the example")

    args = parser.parse_args()
    dest_dir = args.destination.resolve()
    if dest_dir.is_relative_to(ROOT) or (
        dest_dir.exists() and (not dest_dir.is_dir() or any(dest_dir.iterdir()))
    ):
        parser.error("Choose a new or empty folder outside this package.")
    input_dir, work_dir, output_dir = (dest_dir / name for name in ("input", "work", "output"))
    shutil.copytree(ROOT / "examples" / "minimal-demo", input_dir)

    engine_path = ROOT / "scripts" / "clean_engine.py"
    spec_path = ROOT / "assets" / "clean-spec-template.json"
    common_args = [
        "--case",
        input_dir / "sample-case.json",
        "--input",
        input_dir,
        "--work",
        work_dir,
        "--output",
        output_dir,
    ]
    run(engine_path, "init", *common_args)
    build_args = ["build", *common_args, "--spec", spec_path, "--strict"]
    build_args.extend(["--index", work_dir / "material-index.json"])
    run(engine_path, *build_args)
    run(output_dir / "verify_delivery.py", "--input-dir", input_dir)
    run(
        output_dir / "reproduce_clean.py",
        "--input-dir",
        input_dir,
        "--output-dir",
        output_dir,
        "--rebuild-dir",
        dest_dir / "replay",
    )
    print("Synthetic example verified.", output_dir)


if __name__ == "__main__":
    main()
