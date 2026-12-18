"""Render the standalone pressure and mass-flow guide when building the package."""

from pathlib import Path

from docutils.core import publish_string
from setuptools import setup
from setuptools.command.build_py import build_py

GUIDE = Path("stoner_measurement_pressure", "guide.html")
SOURCE = Path("docs", "pressure_controllers.rst")


class BuildWithGuide(build_py):
    """Generate the HTML guide with its styles and images embedded."""

    def run(self):
        super().run()
        root = Path("src" if self.editable_mode else self.build_lib)
        target = root / GUIDE
        target.parent.mkdir(parents=True, exist_ok=True)
        # Resolve the image URLs as if the HTML lived next to the RST.
        html = publish_string(
            SOURCE.read_bytes(),
            source_path=str(SOURCE.resolve()),
            destination_path=str(SOURCE.resolve().with_suffix(".html")),
            writer_name="html5",
            settings_overrides={
                "embed_stylesheet": True,
                "image_loading": "embed",
                "halt_level": 2,
            },
        )
        target.write_bytes(html)

    def get_output_mapping(self):
        mapping = super().get_output_mapping()
        mapping[str(Path(self.build_lib) / GUIDE)] = str(Path("src") / GUIDE)
        return mapping


setup(cmdclass={"build_py": BuildWithGuide})
