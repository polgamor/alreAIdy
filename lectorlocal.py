"""El comando lectorlocal: lo pone el instalador en tu PATH (bin\\lectorlocal.cmd), asi que funciona en
cualquier ventana nueva de cmd o PowerShell.

    lectorlocal            el estado: tu grafica, el modelo de IA y en que agentes esta activo
    lectorlocal activar    lo pone en Claude Code y en Codex (en los que tengas)
    lectorlocal desactivar lo quita de ellos, sin borrar nada
    lectorlocal ayuda      lo que puede hacer

Tambien se puede lanzar a mano desde la carpeta de LectorLocal:  .venv\\Scripts\\python.exe lectorlocal.py
Solo usa la biblioteca estandar de Python (y los modulos de LectorLocal).
"""
import os
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar_grafica  # noqa: E402
import instalar  # noqa: E402
import ollama_local  # noqa: E402

NOMBRE = instalar.NOMBRE


def _gb(valor) -> str:
    try:
        return analizar_grafica._gb(float(valor))
    except (TypeError, ValueError):
        return "?"


def _claude_code() -> str:
    """Si LectorLocal esta activo en Claude Code, y con que copia."""
    claude = instalar._claude()
    if not claude:
        return "no instalado"
    r = subprocess.run([claude, "mcp", "get", NOMBRE], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0:
        return f"no activo ({NOMBRE} activar)"
    if instalar._registrado_igual(r.stdout, [instalar.PY_VENV, instalar.SERVIDOR]):
        return "activo"
    return f"activo, pero con otra copia de LectorLocal ({instalar._campo(r.stdout, 'Args')})"


def _codex() -> str:
    """Si LectorLocal esta activo en Codex (en su config.toml), y con que copia."""
    carpeta = instalar._carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        return "no instalado"
    try:
        with open(os.path.join(carpeta, "config.toml"), encoding="utf-8-sig") as f:
            texto = f.read()
    except OSError:
        texto = ""
    servidor = instalar._servidor_en_codex(texto)
    if not servidor:
        return f"no activo ({NOMBRE} activar)"
    try:
        import tomllib
        activo = tomllib.loads(texto).get("mcp_servers", {}).get(NOMBRE, {}).get("enabled", True)
    except Exception:
        activo = True
    if not activo:
        return f"desactivado ({NOMBRE} activar)"
    if os.path.normcase(os.path.abspath(servidor)) == os.path.normcase(instalar.SERVIDOR):
        return "activo"
    return f"activo, pero con otra copia de LectorLocal ({servidor})"


def _ollama() -> str:
    if ollama_local.abierto(analizar_grafica.OLLAMA):
        return "abierto"
    if ollama_local.ejecutable():
        return "instalado y cerrado (LectorLocal lo abre solo cuando hace falta)"
    return "no instalado"


def estado() -> int:
    ruta = analizar_grafica.ruta_config()
    seccion = analizar_grafica.leer_seccion(ruta)
    grafica = seccion.get("grafica") if isinstance(seccion.get("grafica"), dict) else {}
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    elegido = seccion.get("modelo")
    auto = elegido in (None, "", "auto")
    modelo = str(recomendado.get("modelo") if auto else elegido) if (recomendado or not auto) else ""

    print(f"LectorLocal ({NOMBRE}) en {AQUI}\n")
    if grafica:
        nivel = str(recomendado.get("motivo", "")).split(":")[0] or "?"
        print(f"  Grafica:      {grafica.get('nombre', '?')} ({_gb(grafica.get('vram_gb'))} GB): {nivel.lower()}")
    else:
        print("  Grafica:      sin analizar (se analiza al instalar y la primera vez que se usa la IA)")
    if not modelo:
        print("  IA:           sin elegir todavia")
    elif modelo == analizar_grafica.SIN_IA:
        print("  IA:           sin IA " + ("(la grafica no llega al minimo)" if auto else "(modelo: ninguno)")
              + ": solo el mapa y la busqueda")
    else:
        try:
            descargado = modelo in analizar_grafica.modelos_instalados()
        except Exception:
            descargado = False
        capas = recomendado.get("capas_grafica")
        donde = ""
        if auto and isinstance(capas, int):
            donde = ("; entera en la grafica" if capas >= analizar_grafica.CAPAS_IA else
                     f"; {capas} de {analizar_grafica.CAPAS_IA} partes en la grafica, el resto en el procesador")
        print(f"  IA:           {modelo}" + (" (la recomendada para tu grafica)" if auto else " (elegido a mano)")
              + ("; descargado" if descargado else "; aun no descargado (se descarga solo)") + donde)
    print(f"  Ollama:       {_ollama()}")
    print(f"  Claude Code:  {_claude_code()}")
    print(f"  Codex:        {_codex()}")
    print(f"  Ajustes:      {ruta} (seccion lector)")
    print(f"\nEscribe '{NOMBRE} ayuda' para ver lo que puedes hacer.")
    return 0


def _en_agentes(activo: bool) -> int:
    """Pone o quita LectorLocal en Claude Code y en Codex (en los que tengas)."""
    print(f"{'Activando' if activo else 'Desactivando'} LectorLocal en tus agentes.\n\nClaude Code:")
    en_claude = instalar.claude_code(titulo=False) if activo else instalar.quitar_de_claude_code()
    print("Codex:")
    en_codex = instalar.codex(activo=activo, titulo=False)
    if en_claude is None and en_codex is None:
        print("\nNo he encontrado ni Claude Code ni Codex.")
        return 1
    if False in (en_claude, en_codex):
        print("\nEn alguno no se ha podido: mira los mensajes de arriba.")
        return 1
    if activo:
        print("\nListo: abre una conversacion nueva en tu agente para que lo vea.")
    else:
        print(f"\nListo: desde la proxima conversacion, tu agente ya no lo vera. Para volver: {NOMBRE} activar")
    return 0


def activar() -> int:
    return _en_agentes(True)


def desactivar() -> int:
    return _en_agentes(False)


def ayuda() -> int:
    print(f"{NOMBRE}: el comando de LectorLocal.\n\n"
          f"  {NOMBRE}               el estado: tu grafica, el modelo de IA y en que agentes esta activo\n"
          f"  {NOMBRE} activar       lo pone en Claude Code y en Codex (en los que tengas)\n"
          f"  {NOMBRE} desactivar    lo quita de ellos, sin borrar nada: tus ajustes y el modelo se quedan\n"
          f"  {NOMBRE} ayuda         esto\n\n"
          "Lo que actives o desactives se nota en la proxima conversacion de tu agente.")
    return 0


ORDENES = {"estado": estado, "activar": activar, "desactivar": desactivar, "ayuda": ayuda}


def main(argumentos: list) -> int:
    orden = argumentos[0].lower() if argumentos else "estado"
    if orden in ("-h", "--help", "/?", "help"):
        orden = "ayuda"
    if orden not in ORDENES:
        print(f"No conozco la orden '{argumentos[0]}'.\n")
        ayuda()
        return 2
    return ORDENES[orden]()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit("\nCancelado.")
