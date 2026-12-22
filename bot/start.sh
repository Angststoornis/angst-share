#!/bin/sh
# Start de AngstDrop-bot. Maakt bij de eerste keer een eigen Python-omgeving (.venv) en installeert de pakketten.
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv || exit 1
.venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt || exit 1
exec .venv/bin/python angstdrop_bot.py
