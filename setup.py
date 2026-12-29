"""Install the same standalone document shipped at the root of the source tree."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildStudio(build_py):
    def run(self):
        super().run()
        if not getattr(self, "editable_mode", False):
            target = Path(self.build_lib) / "gaia_vetting_studio" / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            self.copy_file("index.html", str(target))


setup(cmdclass={"build_py": BuildStudio})
