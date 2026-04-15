#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtualenv in .venv ..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import pygame" >/dev/null 2>&1; then
  echo "Installing pygame-ce ..."
  .venv/bin/pip install --quiet --upgrade pip
  if ! .venv/bin/pip install --quiet pygame-ce; then
    echo "pygame-ce install failed. Trying pygame ..."
    .venv/bin/pip install --quiet pygame
  fi
fi

exec .venv/bin/python main.py "$@"
