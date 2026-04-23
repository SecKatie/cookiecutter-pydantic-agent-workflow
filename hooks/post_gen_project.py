#!/usr/bin/env python
import subprocess
import sys

subprocess.run(["git", "init"], check=True)
subprocess.run(["uv", "sync"], check=True)
print(f"\nProject ready! Run: cd {{cookiecutter.project_slug}} && uv run {{cookiecutter.cli_name}} --help")
