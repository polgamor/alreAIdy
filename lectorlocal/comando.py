"""El comando lectorlocal: lo pone el instalador en tu PATH (bin\\lectorlocal.cmd), asi que funciona en
cualquier ventana nueva de cmd o PowerShell.

    lectorlocal            el estado: tu grafica, el modelo de IA y en que agentes esta activo
    lectorlocal modelo     los modelos que puedes elegir; con un nombre (auto, ninguno...), lo pone
    lectorlocal activar    lo pone en Claude Code y en Codex (en los que tengas)
    lectorlocal desactivar lo quita de ellos, sin borrar nada
    lectorlocal desinstalar  lo quita de este PC (pregunta antes)
    lectorlocal ayuda      lo que puede hacer

Tambien se puede lanzar a mano:  .venv\\Scripts\\python.exe -m lectorlocal  (desde la carpeta de LectorLocal)
Solo usa la biblioteca estandar de Python (y los modulos de LectorLocal).
"""
import json
import os
import re
import shutil
import subprocess
import sys

from . import grafica as analizar_grafica
from . import instalar
from . import ollama_local

AQUI = instalar.AQUI  # la carpeta de LectorLocal (la del paquete)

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


def estado(argumentos=()) -> int:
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


def activar(argumentos=()) -> int:
    return _en_agentes(True)


def desactivar(argumentos=()) -> int:
    return _en_agentes(False)


# Lo medido con pruebas\comparar_modelos.py (29 y 30-11-2026), para elegir con conocimiento
NOTAS = {
    "qwen2.5-coder:32b": "sin medir; mucho mas lento",
    "qwen2.5-coder:14b": "sin medir; mas lento",
    "qwen2.5-coder:7b": "responde bien (medido)",
    "qwen2.5-coder:3b": "rapido, pero sus respuestas no sirven (medido)",
    "qwen2.5-coder:1.5b": "rapido, pero sus respuestas no sirven (medido)",
}
NOMBRE_DE_MODELO = re.compile(r"^[\w.\-/:]+$")  # como los de Ollama: qwen2.5-coder:7b, hf.co/x/y:q4


def _instalados() -> set:
    try:
        return analizar_grafica.modelos_instalados()
    except Exception:
        return set()


def _donde_cabe(seccion: dict, pesos: float, kb: int) -> str:
    grafica = seccion.get("grafica") if isinstance(seccion.get("grafica"), dict) else {}
    try:
        total = float(grafica.get("vram_gb") or 0)
    except (TypeError, ValueError):
        total = 0.0
    if total < analizar_grafica.MINIMO_GB - 0.25:
        return "sin grafica que llegue: muy lento"
    if analizar_grafica.uso_gb(pesos, kb) <= total - analizar_grafica.RESERVA_MIN_GB:
        return "cabe en tu grafica"
    return "no cabe entero en tu grafica: mas lento"


def _ver_modelos(seccion: dict) -> int:
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    elegido = seccion.get("modelo")
    auto = elegido in (None, "", "auto")
    instalados = _instalados()
    print(f"Modelo de IA ahora: {recomendado.get('modelo', '?') if auto else elegido}"
          + (" (auto: el recomendado para tu grafica)" if auto else " (elegido a mano)") + "\n\nPuedes elegir:")
    filas = [("auto", f"el recomendado para tu grafica (ahora, {recomendado.get('modelo', '?')})"),
             (analizar_grafica.SIN_IA, "sin IA: solo el mapa y la busqueda, que van al instante")]
    for nombre, pesos, kb in analizar_grafica.MODELOS:
        filas.append((nombre, f"{_gb(pesos):>4} GB  {'descargado' if nombre in instalados else 'sin bajar':<10}  "
                              f"{NOTAS.get(nombre, '')}; {_donde_cabe(seccion, pesos, kb)}"))
    marcado = "auto" if auto else str(elegido)
    for nombre, texto in filas:
        print(f"  {'>' if nombre == marcado else ' '} {nombre:<19} {texto}")
    print(f"\nTambien vale el nombre de cualquier otro modelo de Ollama.\nPara cambiarlo: {NOMBRE} modelo <nombre> "
          "(se nota en la proxima conversacion de tu agente).")
    return 0


def _poner_modelo(ruta: str, nuevo: str) -> int:
    nuevo = nuevo.strip().strip("\"'")
    if nuevo.lower() in ("auto", analizar_grafica.SIN_IA):
        nuevo = nuevo.lower()
    elif not NOMBRE_DE_MODELO.match(nuevo):
        print(f"'{nuevo}' no parece el nombre de un modelo de Ollama (por ejemplo: qwen2.5-coder:7b).")
        return 2
    seccion = analizar_grafica.elegir(ruta, modelo=nuevo)
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    usado = str(recomendado.get("modelo", "")) if nuevo == "auto" else nuevo
    print(f"Guardado en {ruta}: modelo: {nuevo}" + (f" (ahora, {usado})" if nuevo == "auto" else "") + ".")
    if usado == analizar_grafica.SIN_IA:
        print("LectorLocal ira sin IA: tu agente solo vera el mapa y la busqueda.")
    elif usado:
        completo = ollama_local.nombre_completo(usado)
        if "no sirven" in NOTAS.get(completo, ""):
            print(f"Ojo: {NOTAS[completo]}. El recomendado es {analizar_grafica.MODELO_IA}.")
        if completo not in _instalados():
            base = analizar_grafica.OLLAMA
            if not (ollama_local.ejecutable() or ollama_local.abierto(base)):
                print("Para la IA hace falta Ollama, y no esta instalado: vuelve a ejecutar el instalador.")
            elif instalar.preguntar(f"{completo} no esta descargado. Lo descargo ahora?", True, sin_consola=False):
                if ollama_local.abrir(base):
                    instalar.descargar_modelo(base, completo)
                else:
                    print("Ollama no ha arrancado: lo descargara LectorLocal solo la primera vez que lo use.")
            else:
                print("Lo descargara LectorLocal solo la primera vez que lo use (mientras, avisa con ESPERA).")
    print("Abre una conversacion nueva en tu agente para que lo use.")
    return 0


def modelo(argumentos=()) -> int:
    """Sin nada: los modelos que puedes elegir. Con un nombre (auto, ninguno o un modelo de Ollama): lo pone."""
    ruta = analizar_grafica.ruta_config()
    if argumentos:
        return _poner_modelo(ruta, " ".join(argumentos))
    seccion = analizar_grafica.leer_seccion(ruta)
    if not isinstance(seccion.get("recomendado"), dict):
        seccion = analizar_grafica.elegir(ruta)  # sin analisis aun: lo hace
    return _ver_modelos(seccion)


def _decidir(texto: str, defecto: bool, sin_preguntar: bool) -> bool:
    """Pregunta si o no; con 'si' (o sin nadie delante) vale lo de por defecto, y lo dice."""
    if sin_preguntar:
        print(f"  {texto} -> {'si' if defecto else 'no'} (lo de por defecto)")
        return defecto
    return instalar.preguntar(texto, defecto)


def _modelo_en_uso() -> str:
    seccion = analizar_grafica.leer_seccion(analizar_grafica.ruta_config())
    elegido = seccion.get("modelo")
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    modelo = str(recomendado.get("modelo", "") if elegido in (None, "", "auto") else elegido)
    return "" if modelo in ("", analizar_grafica.SIN_IA) else ollama_local.nombre_completo(modelo)


def _borrar_modelo(modelo: str, otras: list, sin_preguntar: bool) -> None:
    base = analizar_grafica.OLLAMA
    if not modelo:
        print("  Esta copia no usaba ninguno.")
    elif otras:
        print(f"  Otra copia de LectorLocal ({otras[0]}) lo sigue usando: no lo borro.")
    elif modelo not in _instalados():
        print(f"  {modelo} no estaba descargado.")
    elif _decidir(f"Borro {modelo} para liberar su espacio en disco?", True, sin_preguntar):
        if ollama_local.abrir(base) and ollama_local.borrar(base, modelo):
            print(f"  {modelo} borrado.")
        else:
            print(f"  No he podido borrarlo: hazlo con 'ollama rm {modelo}'.")
    else:
        print(f"  Lo dejo. Para borrarlo despues: ollama rm {modelo}")


def _procesos_en(carpeta: str) -> list:
    """Los programas que se estan ejecutando desde la carpeta (menos este): los servidores de LectorLocal
    de las conversaciones abiertas de Claude Code o Codex. Mientras sigan, la carpeta no se puede borrar."""
    orden = ("Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath } | "
             "Select-Object ProcessId, Name, ExecutablePath | ConvertTo-Json -Compress")
    try:
        salida = subprocess.run(["powershell", "-NoProfile", "-Command", orden], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=60).stdout
        procesos = json.loads(salida) if salida.strip() else []
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    dentro = os.path.normcase(os.path.abspath(carpeta)) + os.sep
    # este proceso y su padre: el python.exe de .venv es un lanzador que abre el Python de verdad y espera
    return [p.get("Name", "?") for p in ([procesos] if isinstance(procesos, dict) else procesos)
            if p.get("ProcessId") not in (os.getpid(), os.getppid())
            and os.path.normcase(str(p.get("ExecutablePath") or "")).startswith(dentro)]


def _programar_borrado(carpeta: str) -> None:
    """Borra la carpeta unos segundos despues de acabar este comando: ahora no se puede, porque este mismo
    Python esta dentro de ella."""
    # Lo borra pythonw.exe (el Python que nunca abre ventana) de la instalacion de Python, fuera de esta
    # carpeta. Antes era 'cmd /c ping ... & rmdir': con DETACHED_PROCESS abria una ventana visible para el
    # ping (el 30-11, en medio de la pantalla de Pol), y las comillas de la ruta llegaban mal a cmd.
    python = os.path.join(sys.base_prefix, "pythonw.exe")
    if not os.path.isfile(python):
        python = os.path.join(sys.base_prefix, "python.exe")
    codigo = ("import shutil, sys, time\n"
              "time.sleep(3)\n"  # a que acaben este comando y su ventana
              "for _ in range(5):\n"
              "    shutil.rmtree(sys.argv[1], ignore_errors=True)\n"
              "    if not __import__('os').path.exists(sys.argv[1]): break\n"
              "    time.sleep(1)\n")
    subprocess.Popen([python, "-I", "-c", codigo, carpeta], cwd=os.environ.get("TEMP") or os.path.expanduser("~"),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=0x00000200 | 0x08000000)  # grupo propio y sin ventana


def _borrar_carpeta() -> bool:
    if os.path.exists(os.path.join(AQUI, ".git")):
        print("  Es una copia de desarrollo (tiene .git): no la borro.")
        return True
    if not analizar_grafica.carpeta_propia(AQUI):  # site-packages: los paquetes de Python del usuario
        print(f"  Se instalo con pip, asi que la quita pip:\n    \"{sys.executable}\" -m pip uninstall lectorlocal")
        return False
    procesos = _procesos_en(AQUI)
    if procesos:
        print(f"  No la puedo borrar aun: la estan usando {len(procesos)} programa(s) ({', '.join(sorted(set(procesos)))}),"
              " seguramente conversaciones abiertas de Claude Code o Codex. Cierralas y borra a mano la carpeta\n"
              f"    {AQUI}")
        return False
    _programar_borrado(AQUI)
    print("  Se borra en unos segundos, cuando acabe este comando.")
    return True


def desinstalar(argumentos=()) -> int:
    """Quita LectorLocal de este PC. Con 'si', sin preguntar (con lo de por defecto)."""
    sin_preguntar = (any(a.lower().lstrip("-/") == "si" for a in argumentos)
                     or os.environ.get("LECTORLOCAL_SI") == "1")
    desarrollo = os.path.exists(os.path.join(AQUI, ".git"))
    print(f"Desinstalar LectorLocal ({NOMBRE}) de {AQUI}:\n"
          "  - lo quita de Claude Code, de Codex y del PATH (lo que sea de esta copia)\n"
          + ("  - no borra la carpeta: es una copia de desarrollo (tiene .git)\n" if desarrollo else
             "  - borra esta carpeta\n" if analizar_grafica.carpeta_propia(AQUI) else
             "  - te dice como quitar el paquete con pip\n")
          + "  - y te pregunta si borra el modelo de IA (por defecto, si) y si desinstala Ollama (por defecto, no)\n")
    if not sin_preguntar and not instalar.preguntar("Sigo?", False):
        print("No he tocado nada.")
        return 0
    modelo, otras = _modelo_en_uso(), instalar.otras_copias()
    print("\nClaude Code:")
    resultados = [instalar.quitar_de_claude_code(solo_esta=True)]
    print("Codex:")
    resultados.append(instalar.quitar_de_codex())
    print(f"El comando {NOMBRE}:")
    resultados.append(instalar.quitar_comando())
    print("El modelo de IA:")
    _borrar_modelo(modelo, otras, sin_preguntar)
    print("Ollama:")
    if not ollama_local.ejecutable():
        print("  No esta instalado.")
    elif _decidir("Desinstalo tambien Ollama? (si otros programas lo usan, di que no)", False, sin_preguntar):
        resultados.append(instalar.desinstalar_ollama())
    else:
        print("  Lo dejo instalado.")
    print("La carpeta de LectorLocal:")
    resultados.append(_borrar_carpeta())
    if False in resultados:
        print("\nHa quedado algo por hacer: mira los mensajes de arriba.")
        return 1
    print("\nLectorLocal desinstalado. Si tenias abierta una conversacion de tu agente, la proxima ya no lo vera.")
    return 0


def ayuda(argumentos=()) -> int:
    print(f"{NOMBRE}: el comando de LectorLocal.\n\n"
          f"  {NOMBRE}                   el estado: tu grafica, el modelo de IA y en que agentes esta activo\n"
          f"  {NOMBRE} modelo            los modelos de IA que puedes elegir, con lo medido de cada uno\n"
          f"  {NOMBRE} modelo <nombre>   usa ese: auto (el recomendado), ninguno (sin IA) o un modelo de Ollama\n"
          f"  {NOMBRE} activar           lo pone en Claude Code y en Codex (en los que tengas)\n"
          f"  {NOMBRE} desactivar        lo quita de ellos, sin borrar nada: tus ajustes y el modelo se quedan\n"
          f"  {NOMBRE} desinstalar       lo quita de este PC (pregunta antes, y por el modelo y por Ollama)\n"
          f"  {NOMBRE} ayuda             esto\n\n"
          "Lo que cambies se nota en la proxima conversacion de tu agente.")
    return 0


ORDENES = {"estado": estado, "modelo": modelo, "activar": activar, "desactivar": desactivar,
           "desinstalar": desinstalar, "ayuda": ayuda}


def main(argumentos: list) -> int:
    orden = argumentos[0].lower() if argumentos else "estado"
    if orden in ("-h", "--help", "/?", "help"):
        orden = "ayuda"
    if orden not in ORDENES:
        print(f"No conozco la orden '{argumentos[0]}'.\n")
        ayuda()
        return 2
    return ORDENES[orden](argumentos[1:])


def principal() -> None:
    """La entrada del comando (python -m lectorlocal, y el lectorlocal que instala pip)."""
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit("\nCancelado.")


if __name__ == "__main__":
    principal()
