"""Install locked wheels, permitting only the reviewed dkimpy source build."""
import subprocess
import tomllib
from pathlib import Path

lock = tomllib.loads(Path("uv.lock").read_text())
allowed = {"dkimpy": ("1.1.8", "sha256:b5f60fb47bbf5d8d762f134bcea0c388eba6b498342a682a21f1686545094b77")}
command = ["uv", "sync", "--frozen", "--all-packages", "--no-install-workspace"]
for package in lock["package"]:
    if package["name"] in allowed:
        assert (package["version"], package["sdist"]["hash"]) == allowed[package["name"]]
    else:
        command.extend(["--no-build-package", package["name"]])
subprocess.run(command, check=True)
