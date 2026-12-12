#!/usr/bin/env bash
# Runs irbench from the project's own virtual environment.
# PYTHONPATH is cleared so that packages on it (such as ROS's) do not shadow the venv's.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ ! -x "$here/.venv/bin/python" ]; then
  echo "Install first: python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'" >&2
  exit 1
fi
exec env -u PYTHONPATH "$here/.venv/bin/python" -m irbench "$@"
