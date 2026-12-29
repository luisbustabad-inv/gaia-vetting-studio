"""Install the same standalone document shipped at the root of the source tree."""
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildStudio(build_py):
    def run(self):
        super().run()
        target = Path(self.build_lib) / "gaia_vetting_studio" / "index.html"
        self.copy_file("index.html", str(target))


setup(cmdclass={"build_py": BuildStudio})
