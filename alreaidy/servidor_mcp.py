"""Arranca el servidor MCP (alreaidy.servidor). Es lo que se registra en los agentes: python <este archivo>.
Por que no python -m alreaidy.servidor: ver SERVIDOR en instalar.py."""
import os
import sys

if __name__ == "__main__":
    # Solo por su ruta: Python pone la primera la carpeta de este archivo, donde instalar.py o comando.py taparian
    # a otros modulos con ese nombre. Se quita, y queda la que contiene el paquete.
    aqui = os.path.dirname(os.path.abspath(__file__))
    raiz, igual = os.path.dirname(aqui), lambda a, b: os.path.normcase(os.path.abspath(a)) == os.path.normcase(b)
    sys.path[:] = [p for p in sys.path if not (p and igual(p, aqui))]
    if not any(p and igual(p, raiz) for p in sys.path):
        sys.path.insert(0, raiz)

    from alreaidy.servidor import main

    main()
