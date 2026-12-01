"""Arranca el servidor MCP de LectorLocal (lectorlocal.servidor). Es lo que registra el instalador en Claude Code
y en Codex: <carpeta de LectorLocal>\\.venv\\Scripts\\python.exe <carpeta de LectorLocal>\\servidor_mcp.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lectorlocal.servidor import main  # noqa: E402

main()
