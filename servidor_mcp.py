"""Arranca el servidor MCP de Alreaidy (alreaidy.servidor). Es lo que registra el instalador en Claude Code
y en Codex: <carpeta de Alreaidy>\\.venv\\Scripts\\python.exe <carpeta de Alreaidy>\\servidor_mcp.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alreaidy.servidor import main  # noqa: E402

main()
