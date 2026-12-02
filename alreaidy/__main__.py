"""El comando alreaidy: python -m alreaidy ... (o python <carpeta de Alreaidy>\\alreaidy ...)."""
import os
import sys

if not __package__:  # lanzado como carpeta: el paquete se importa desde la carpeta de Alreaidy
    sys.path[0] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from alreaidy.comando import principal  # noqa: E402

principal()
