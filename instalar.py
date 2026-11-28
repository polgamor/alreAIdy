"""Instala LectorLocal para Claude Code de una vez: doble clic en instalar.bat, o

    python instalar.py

Por orden: el entorno de Python con el paquete mcp, el analisis de la grafica, Ollama
con su modelo, el registro en Claude Code (para todos tus proyectos) y una prueba final.
Se puede repetir sin miedo, por ejemplo al cambiar de PC: lo que ya esta hecho se salta.
Solo usa la biblioteca estandar de Python.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
SERVIDOR = os.path.join(AQUI, "servidor_mcp.py")
VENV = os.path.join(AQUI, ".venv")
PY_VENV = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
NOMBRE = "lectorlocal"
# Las versiones del paquete mcp con las que funciona el servidor: la 1.x desde la 1.2 (FastMCP) y la 2.x
# (MCPServer). Una version mayor nueva puede cambiar por dentro: probarla antes de subir el tope.
MCP_COMPATIBLE = "mcp>=1.2,<3"
PASOS = 5

sys.path.insert(0, AQUI)
import analizar_grafica  # noqa: E402
import ollama_local  # noqa: E402


def paso(n: int, texto: str) -> None:
    print(f"\n[{n}/{PASOS}] {texto}")


def entorno() -> None:
    paso(1, "Entorno de Python con el paquete mcp")
    if sys.version_info < (3, 10):
        sys.exit(f"  Hace falta Python 3.10 o superior (este es el {sys.version.split()[0]}): "
                 "https://www.python.org/downloads/")
    if not os.path.isfile(PY_VENV):
        print("  Creando el entorno .venv ...")
        subprocess.run([sys.executable, "-m", "venv", VENV], check=True)
    hay_mcp = subprocess.run([PY_VENV, "-c", "import mcp"], capture_output=True).returncode == 0
    print("  Comprobando la version del paquete mcp ..." if hay_mcp
          else "  Instalando el paquete mcp (cosa de un minuto) ...")
    # Siempre con el tope: si ya hay una version que sirve no se toca; si hay una que no, se cambia
    subprocess.run([PY_VENV, "-m", "pip", "install", "--disable-pip-version-check", "-q", MCP_COMPATIBLE], check=True)
    version = subprocess.run([PY_VENV, "-c", "import importlib.metadata as m; print(m.version('mcp'))"],
                             capture_output=True, text=True).stdout.strip()
    print(f"  Listo: mcp {version} en {VENV}")


def grafica() -> dict:
    paso(2, "Grafica y modelo recomendado")
    _, recomendado = analizar_grafica.analizar(guardar=True, mostrar=True, ruta=analizar_grafica.ruta_config())
    return recomendado


def ollama(recomendado: dict) -> None:
    paso(3, "Ollama y su modelo")
    base = analizar_grafica.OLLAMA
    if ollama_local.ejecutable() is None and not ollama_local.abierto(base):
        print(f"  Ollama no esta instalado: descargalo de {ollama_local.DESCARGA} y vuelve a ejecutar el instalador.")
        print("  Mientras, LectorLocal ya funciona con mapa_archivo y buscar_en_archivo (sin IA).")
        return
    if not ollama_local.abrir(base):
        print("  Ollama no ha arrancado en 30 s: abrelo desde el menu Inicio y vuelve a ejecutar el instalador.")
        return
    eleccion = analizar_grafica.leer_seccion(analizar_grafica.ruta_config()).get("modelo")
    modelo = ollama_local.nombre_completo(str(eleccion if eleccion not in (None, "", "auto") else recomendado["modelo"]))
    if modelo in ollama_local.modelos(base):
        print(f"  Ollama abierto y {modelo} ya descargado.")
        return
    print(f"  Descargando {modelo}: solo la primera vez, tarda unos minutos ...")
    ultimo = None
    try:
        for estado, porcentaje in ollama_local.descargar(base, modelo):
            texto = f"{porcentaje} %" if porcentaje is not None else estado
            if texto != ultimo:
                print(f"\r  {texto:<40}", end="", flush=True)
                ultimo = texto
        print(f"\r  {modelo} descargado.{' ' * 30}")
    except Exception as e:
        print(f"\n  No se ha podido descargar ({e}). LectorLocal lo intentara solo la proxima vez que lo use Claude.")


def _registrado_igual(salida: str, orden: list) -> bool:
    def valor(clave):
        m = re.search(rf"^\s*{clave}:\s*(.+?)\s*$", salida, re.M)
        return m.group(1) if m else ""
    normal = lambda ruta: os.path.normcase(os.path.normpath(ruta.strip('"')))
    return normal(valor("Command")) == normal(orden[0]) and normal(valor("Args")) == normal(orden[1])


def claude_code() -> bool:
    paso(4, "Registro en Claude Code, para todos tus proyectos")
    orden = [PY_VENV, SERVIDOR]
    a_mano = f'claude mcp add {NOMBRE} --scope user -- "{PY_VENV}" "{SERVIDOR}"'
    claude = shutil.which("claude") or next(
        (c for c in (os.path.expanduser(r"~\.local\bin\claude.exe"), os.path.expanduser("~/.local/bin/claude"))
         if os.path.isfile(c)), None)
    if not claude:
        print(f"  No encuentro Claude Code (el comando claude). Cuando lo tengas, ejecuta:\n    {a_mano}")
        return False
    ejecutar = lambda *args: subprocess.run([claude, "mcp", *args], capture_output=True, text=True,
                                            encoding="utf-8", errors="replace")
    actual = ejecutar("get", NOMBRE)
    if actual.returncode == 0 and _registrado_igual(actual.stdout, orden):
        print(f"  Ya estaba registrado como '{NOMBRE}' con esta carpeta.")
    else:
        if actual.returncode == 0:  # registrado desde otra carpeta o con otro Python: se rehace
            ejecutar("remove", NOMBRE, "--scope", "user")
        r = ejecutar("add", NOMBRE, "--scope", "user", "--", *orden)
        if r.returncode != 0:
            print(f"  No se ha podido registrar: {(r.stderr or r.stdout).strip()[:300]}\n  Prueba a mano:\n    {a_mano}")
            return False
        print(f"  Registrado como '{NOMBRE}'.")
    aos = os.path.join(os.path.expanduser("~"), ".claude", "agentic-os", "aos.js")
    node = shutil.which("node") or next((n for n in (r"C:\Program Files\nodejs\node.exe",) if os.path.isfile(n)), None)
    if os.path.isfile(aos) and node:
        subprocess.run([node, aos, "inventario"], capture_output=True)
        print("  Agentic OS: inventario actualizado.")
    return True


def prueba() -> bool:
    paso(5, "Prueba: el servidor arranca y responde")
    p = subprocess.Popen([PY_VENV, SERVIDOR], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    reloj = threading.Timer(90, p.kill)
    reloj.start()
    try:
        def pedir(mensaje):
            p.stdin.write((json.dumps({"jsonrpc": "2.0", **mensaje}) + "\n").encode("utf-8"))
            p.stdin.flush()
            while "id" in mensaje:
                linea = p.stdout.readline()
                if not linea:
                    raise RuntimeError(p.stderr.read().decode("utf-8", "replace").strip()[-500:] or "se ha cerrado")
                respuesta = json.loads(linea)
                if respuesta.get("id") == mensaje["id"]:
                    return respuesta
        pedir({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                          "clientInfo": {"name": "instalar", "version": "1"}}})
        pedir({"method": "notifications/initialized"})
        herramientas = [h["name"] for h in pedir({"id": 2, "method": "tools/list"})["result"]["tools"]]
        print(f"  Responde, con {len(herramientas)} herramientas: {', '.join(herramientas)}")
        return True
    except Exception as e:
        print(f"  No responde: {e}")
        return False
    finally:
        reloj.cancel()
        if p.poll() is None:
            p.stdin.close()
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()


def main() -> None:
    print("LectorLocal: instalacion")
    entorno()
    recomendado = grafica()
    ollama(recomendado)
    registrado = claude_code()
    funciona = prueba()
    if registrado and funciona:
        print("\nListo. Abre una conversacion nueva en Claude Code: ya puede usar LectorLocal cuando le haga falta.")
    else:
        print("\nHa quedado algo por hacer: mira los mensajes de arriba.")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"\nHa fallado un paso: {e}")
    except KeyboardInterrupt:
        sys.exit("\nCancelado.")
