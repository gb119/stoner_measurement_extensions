"""Compile the operator and sequence command guides before packaging extensions."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess  # nosec B404 - run the documentation build tools
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = ("motor", "pressure", "xray", "daq_magnet")
PLUGIN_GROUP = "stoner_measurement.plugins"


def find_compiler(explicit: str | None) -> Path:
    """Find HTML Help Workshop in the selected or standard location."""
    requested = explicit or os.environ.get("HHC") or shutil.which("hhc.exe")
    if requested:
        candidate = Path(requested).resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"HTML Help compiler not found: {requested}")
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        directory = os.environ.get(variable)
        if directory:
            candidate = Path(directory) / "HTML Help Workshop" / "hhc.exe"
            if candidate.is_file():
                return candidate
    raise FileNotFoundError("Install HTML Help Workshop or pass --hhc PATH_TO_HHC.EXE.")


def check_contents(project: Path, output: Path) -> None:
    """Require a linked help topic for every registered sequence command."""
    metadata = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    commands = metadata["project"]["entry-points"][PLUGIN_GROUP]
    contents = (output / "guide.hhc").read_bytes()
    for command, entry in commands.items():
        topic = f"commands/{command}.html"
        target = entry.replace(":", ".").encode("utf-8")
        if (
            topic.encode("utf-8") not in contents
            or target not in (output / topic).read_bytes()
        ):
            raise RuntimeError(
                f"{project.name}: the compiled help is missing the {command} reference."
            )


def build_guide(project: Path, compiler: Path) -> Path:
    """Build and stage one extension's CHM for its wheel and Conda package."""
    build = project / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="help-", dir=build) as temporary:
        output = Path(temporary)
        subprocess.run(  # nosec B603 - fixed Sphinx builder and local paths
            [
                sys.executable,
                "-m",
                "sphinx",
                "-q",
                "-W",
                "-b",
                "htmlhelp",
                "-D",
                "htmlhelp_basename=guide",
                str(project / "docs"),
                str(output),
            ],
            check=True,
        )
        check_contents(project, output)
        # HHC returns 1 on a successful compilation. Also check the new file.
        result = subprocess.run(  # nosec B603 - developer-selected build tool
            [str(compiler), "guide.hhp"],
            cwd=output,
            check=False,
        )
        compiled = output / "guide.chm"
        if result.returncode not in (0, 1) or not compiled.is_file():
            raise RuntimeError(
                f"{project.name}: HTML Help compilation failed ({result.returncode})."
            )
        with compiled.open("rb") as stream:
            if stream.read(4) != b"ITSF":
                raise RuntimeError(f"{project.name}: invalid CHM file.")
        target = project / "src" / f"stoner_measurement_{project.name}" / "guide.chm"
        shutil.copyfile(compiled, target)
    return target


def main() -> None:
    """Build the requested extension guides, or all four by default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extensions", metavar="EXTENSION", nargs="*")
    parser.add_argument("--hhc", help="Path to Microsoft HTML Help Workshop hhc.exe")
    args = parser.parse_args()
    for name in args.extensions:
        if name not in EXTENSIONS:
            parser.error(
                f"unknown extension {name!r}; choose from {', '.join(EXTENSIONS)}"
            )
    try:
        compiler = find_compiler(args.hhc)
        for name in args.extensions or EXTENSIONS:
            print(build_guide(ROOT / name, compiler))
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Extension help build failed: {exc}\n")


if __name__ == "__main__":
    main()
