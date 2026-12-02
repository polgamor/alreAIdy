"""Ollama en este PC: saber si esta abierto, abrirlo si esta cerrado, ver que modelos
tiene y descargar uno. Lo usan el servidor y el instalador. Solo biblioteca estandar."""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

DESCARGA = "https://ollama.com/download"


def nombre_completo(modelo: str) -> str:
    """Ollama llama 'x:latest' a lo que se pide como 'x'."""
    return modelo if ":" in modelo else modelo + ":latest"


def abierto(base: str) -> bool:
    try:
        with urllib.request.urlopen(base + "/api/version", timeout=2):
            return True
    except Exception:
        return False


def modelos(base: str) -> set:
    """Los modelos descargados, o un conjunto vacio si Ollama no responde."""
    try:
        with urllib.request.urlopen(base + "/api/tags", timeout=5) as r:
            return {m["name"] for m in json.loads(r.read()).get("models", [])}
    except Exception:
        return set()


def cargados(base: str) -> list:
    """Los modelos que Ollama tiene cargados ahora, con lo que ocupan en total ('size') y en la grafica
    ('size_vram'), o una lista vacia si no responde."""
    try:
        with urllib.request.urlopen(base + "/api/ps", timeout=3) as r:
            return json.loads(r.read()).get("models", [])
    except Exception:
        return []


def liberar(base: str, modelo: str) -> None:
    """Saca el modelo de la memoria (y de la grafica) ya, sin esperar a los 5 minutos de Ollama."""
    peticion = urllib.request.Request(
        base + "/api/generate", data=json.dumps({"model": modelo, "keep_alive": 0}).encode("utf-8"),
        method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=10):
            pass
    except Exception:
        pass


def borrar(base: str, modelo: str) -> bool:
    """Borra un modelo descargado (como 'ollama rm'). True si ya no esta."""
    peticion = urllib.request.Request(
        base + "/api/delete", data=json.dumps({"model": modelo, "name": modelo}).encode("utf-8"),
        method="DELETE", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=60):
            return True
    except urllib.error.HTTPError as e:
        return e.code == 404  # no estaba
    except Exception:
        return False


def ejecutable():
    """Donde esta Ollama instalado, o None."""
    candidatos = [shutil.which("ollama")]
    if os.name == "nt":
        candidatos += [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
                       os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Ollama", "ollama.exe")]
    return next((c for c in candidatos if c and os.path.isfile(c)), None)


def abrir(base: str, espera: float = 30) -> bool:
    """Si Ollama esta cerrado pero instalado, lo abre como lo abriria el usuario (en Windows,
    su aplicacion de la bandeja) y espera a que responda. Sigue abierto al acabar la conversacion,
    como si se hubiera abierto a mano; se cierra desde su icono."""
    if abierto(base):
        return True
    exe = ejecutable()
    if not exe:
        return False
    nulo = subprocess.DEVNULL
    if os.name == "nt":
        app = os.path.join(os.path.dirname(exe), "ollama app.exe")
        orden = [app] if os.path.isfile(app) else [exe, "serve"]
        # sin ventana y separado de quien lo abre: no se cierra con la conversacion
        subprocess.Popen(orden, stdin=nulo, stdout=nulo, stderr=nulo, close_fds=True,
                         creationflags=0x00000008 | 0x00000200 | 0x08000000)
    else:
        subprocess.Popen([exe, "serve"], stdin=nulo, stdout=nulo, stderr=nulo, start_new_session=True)
    limite = time.time() + espera
    while time.time() < limite:
        if abierto(base):
            return True
        time.sleep(0.5)
    return False


def descargar(base: str, modelo: str):
    """Descarga un modelo y va dando el avance: tuplas (texto del estado, porcentaje o None).
    Si Ollama da un error, lanza RuntimeError con su mensaje."""
    peticion = urllib.request.Request(
        base + "/api/pull", data=json.dumps({"model": modelo, "stream": True}).encode("utf-8"),
        method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=3600) as respuesta:
        for linea in respuesta:
            if not linea.strip():
                continue
            dato = json.loads(linea)
            if dato.get("error"):
                raise RuntimeError(dato["error"])
            total = dato.get("total") or 0
            yield dato.get("status", ""), (round(100 * dato.get("completed", 0) / total) if total else None)
            if dato.get("status") == "success":
                return
