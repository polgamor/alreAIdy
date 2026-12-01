"""El comando lectorlocal: python -m lectorlocal ... (o python <carpeta de LectorLocal>\\lectorlocal ...)."""
import os
import sys

if not __package__:  # lanzado como carpeta: el paquete se importa desde la carpeta de LectorLocal
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from lectorlocal.comando import principal  # noqa: E402

principal()
