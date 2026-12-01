"""Instala LectorLocal (lectorlocal.instalar): doble clic en instalar.bat, o, en esta carpeta,

    python instalar.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lectorlocal.instalar import ejecutar  # noqa: E402

ejecutar()
