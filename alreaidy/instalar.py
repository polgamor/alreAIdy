"""Termina de instalar Alreaidy en este PC, despues de que pip haya puesto el paquete:

    py -m pip install alreaidy
    py -m alreaidy instalar

Por orden: el analisis de la grafica (si no llega para la IA, avisa y deja elegir: seguir con la IA lenta, sin
ella o cancelar), Ollama con su modelo, el registro en Claude Code y en Codex (en los que tengas, para todos tus
proyectos), el comando alreaidy y una prueba final.
Se puede repetir sin miedo, por ejemplo al cambiar de grafica: lo que ya esta hecho se salta.
Aqui tambien esta lo contrario, para 'alreaidy desinstalar'. Solo usa la biblioteca estandar de Python.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

from . import __version__
from . import grafica as analizar_grafica
from . import ollama_local

PAQUETE = os.path.dirname(os.path.abspath(__file__))  # la carpeta alreaidy
AQUI = os.path.dirname(PAQUETE)                       # la que la contiene: site-packages (con pip) o la de un clon
# Lo que se registra en los agentes: este Python y este archivo. No 'python -m alreaidy.servidor': con -m, Python
# busca antes los modulos en la carpeta desde la que se lanza, que aqui es el proyecto del usuario, y un archivo
# suyo que se llamara json.py o mcp.py se ejecutaria en lugar del de verdad.
PYTHON = sys.executable
SERVIDOR = os.path.join(PAQUETE, "servidor_mcp.py")
COMANDO = os.path.join(PAQUETE, "__main__.py")
# Este Python, para ensenarlo en una orden: entre comillas solo si lleva espacios, porque PowerShell no ejecuta una
# ruta entre comillas (le falta un & delante).
PYTHON_A_MANO = f'"{PYTHON}"' if " " in PYTHON else PYTHON


def _nombre() -> str:
    """El nombre con el que se registra: 'alreaidy', u otro con ALREAIDY_NOMBRE, para probar una
    instalacion nueva sin tocar la que ya hay (su comando lo lleva puesto: -X alreaidy=<nombre>).
    Solo letras, numeros, '-' y '_'."""
    nombre = str(sys._xoptions.get("alreaidy") or os.environ.get("ALREAIDY_NOMBRE", "")).strip()
    return nombre if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", nombre) else "alreaidy"


NOMBRE = _nombre()
# Para terminar lo que falte. En un clon, con su Python: el de py no es el suyo.
OTRA_VEZ = f"{PYTHON_A_MANO if analizar_grafica.carpeta_propia(AQUI) else 'py'} -m alreaidy instalar"
# Codex corta una herramienta a los 300 s si no se le dice otra cosa, y preguntar_a_archivo con un
# archivo grande tarda minutos: se le da media hora.
CODEX_ESPERA_SEG = 1800
OLLAMA_INSTALADOR = "https://ollama.com/download/OllamaSetup.exe"  # el oficial: se instala sin administrador
INICIO_CODEX = f"# >>> Alreaidy ({NOMBRE}): lo escribe su instalador y lo rehace cada vez que se instala"
FIN_CODEX = f"# <<< Alreaidy ({NOMBRE})"
PASOS = 6


def paso(n: int, texto: str) -> None:
    print(f"\n[{n}/{PASOS}] {texto}")


def grafica() -> dict:
    paso(1, "Grafica y modelo recomendado")
    _, recomendado = analizar_grafica.analizar(guardar=True, mostrar=True, ruta=analizar_grafica.ruta_config())
    return recomendado


def aviso_grafica(recomendado: dict) -> str:
    """Si la grafica no llega para la IA (menos de 6 GB, integrada o ninguna), avisa de que Alreaidy esta pensado
    para graficas potentes y deja elegir: 'ia' (la IA igualmente, lenta), 'sin_ia' o 'cancelar'. '' si no hace
    falta, tambien si ya se eligio el modelo a mano (por ejemplo, en una instalacion anterior). Sin nadie delante,
    o con 'instalar si', sigue sin IA: no descarga 7 GB para una IA lenta si nadie lo ha elegido."""
    if recomendado.get("nivel") != "sin_ia":
        return ""
    ruta = analizar_grafica.ruta_config()
    if analizar_grafica.leer_seccion(ruta).get("modelo") not in (None, "", "auto"):
        return ""
    pesos = next(gb for nombre, gb, _ in analizar_grafica.MODELOS if nombre == analizar_grafica.MODELO_IA)
    if recomendado.get("instalado"):
        descarga = ""
    elif ollama_local.ejecutable():
        descarga = f"\n       Hay que descargar el modelo ({analizar_grafica._gb(pesos)} GB)."
    else:
        descarga = "\n       Hay que descargar unos 7 GB (Ollama y el modelo)."
    print("\n  AVISO: Alreaidy esta pensado para tarjetas graficas potentes, y la tuya no llega.\n"
          "  Puedes usarlo igual, pero no esperes los resultados de una grafica potente. Elige:\n"
          f"    1. Seguir con la IA: ira unas {round(analizar_grafica.lentitud(0))} veces mas lenta, y los archivos "
          f"muy grandes no los leera con ella.{descarga}\n"
          "    2. Seguir sin la IA: solo el mapa y la busqueda de los archivos, que van al instante.\n"
          "    3. Cancelar: quito lo que se ha instalado.")
    opcion = elegir_opcion("Que prefieres?", ("1", "2", "3"), defecto="2", sin_nadie="2")
    if opcion == "3":
        return "cancelar"
    if opcion == "1":
        analizar_grafica.elegir(ruta, modelo=analizar_grafica.MODELO_IA)
        print(f"  Con la IA. Si va demasiado lenta, la quitas con: {NOMBRE} modelo {analizar_grafica.SIN_IA}")
        return "ia"
    return "sin_ia"


def elegir_opcion(texto: str, opciones: tuple, defecto: str, sin_nadie: str) -> str:
    """Una de las opciones ('1', '2'...); con Enter, defecto. Sin nadie delante, o con ALREAIDY_SI=1, sin_nadie."""
    if os.environ.get("ALREAIDY_SI") == "1":
        print(f"  (Con 'si', la {sin_nadie}.)")
        return sin_nadie
    lista = f"{', '.join(opciones[:-1])} o {opciones[-1]}"
    if sys.stdin and sys.stdin.isatty():
        for _ in range(5):
            try:
                respuesta = input(f"  {texto} ({lista}; con Enter, {defecto}) ").strip()
            except EOFError:  # en Windows, la entrada vacia (NUL) dice ser una consola: se nota aqui
                break
            if respuesta in opciones or not respuesta:
                return respuesta or defecto
            print(f"  Escribe {lista}.")
    print(f"  (Sin nadie que elija: la {sin_nadie}.)")
    return sin_nadie


def _tamano(url: str):
    """Lo que ocupa lo que hay en url, en bytes, sin descargarlo; None si no se sabe."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return int(r.headers.get("Content-Length") or 0) or None
    except Exception:
        return None


def _descargar_archivo(url: str, destino: str) -> None:
    """Descarga url en destino, ensenando el avance."""
    with urllib.request.urlopen(url, timeout=60) as r, open(destino, "wb") as f:
        total, hecho, ultimo = int(r.headers.get("Content-Length") or 0), 0, -1
        while True:
            trozo = r.read(1 << 20)
            if not trozo:
                break
            f.write(trozo)
            hecho += len(trozo)
            if total and hecho * 100 // total != ultimo:
                ultimo = hecho * 100 // total
                print(f"\r  {ultimo} % de {analizar_grafica._gb(total / 2**30)} GB", end="", flush=True)
    print()


def instalar_ollama(modelo: str, preguntar_antes: bool = True) -> bool:
    """Si la persona quiere, descarga el instalador oficial de Ollama y lo instala en su usuario, sin
    ventanas ni permisos de administrador (es lo que hace el propio Ollama al actualizarse). Sin
    nadie delante no se instala nada, salvo con 'alreaidy instalar si'. Sin preguntar_antes, si ya lo
    ha elegido en el aviso de la grafica."""
    if os.name != "nt":
        print(f"  Ollama no esta instalado: instalalo desde {ollama_local.DESCARGA} y escribe: {OTRA_VEZ}")
        return False
    tamano = _tamano(OLLAMA_INSTALADOR)
    pesos = next((gb for nombre, gb, _ in analizar_grafica.MODELOS if ollama_local.nombre_completo(nombre) == modelo), None)
    print("  Para la IA hace falta Ollama: es gratis y es lo que mueve el modelo de IA en tu PC. Se instala en tu")
    print("  usuario, sin permisos de administrador" + (f", y ocupa unos {analizar_grafica._gb(tamano / 2**30)} GB" if tamano else "")
          + "." + (f" Despues se descarga su modelo, {modelo}, de {analizar_grafica._gb(pesos)} GB." if pesos else ""))
    if preguntar_antes and not preguntar("Instalo Ollama ahora?", True, sin_consola=False):
        print("  No lo instalo. Alreaidy funciona igual con mapa_archivo y buscar_en_archivo (sin IA); para la IA,")
        print(f"  escribe cuando quieras: {OTRA_VEZ}")
        return False
    destino = os.path.join(tempfile.gettempdir(), "OllamaSetup-alreaidy.exe")
    try:
        if tamano and shutil.disk_usage(tempfile.gettempdir()).free < tamano * 3:
            raise RuntimeError(f"no hay sitio en el disco: hacen falta unos {analizar_grafica._gb(tamano * 3 / 2**30)} GB libres")
        print("  Descargando el instalador de Ollama ...")
        _descargar_archivo(OLLAMA_INSTALADOR, destino)
        print("  Instalando Ollama (un par de minutos) ...")
        codigo = subprocess.run([destino, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], timeout=1800).returncode
    except Exception as e:
        print(f"  No se ha podido instalar Ollama ({e}). Instalalo desde {ollama_local.DESCARGA} y escribe: {OTRA_VEZ}")
        return False
    finally:
        try:
            os.remove(destino)
        except OSError:
            pass
    if codigo != 0 or ollama_local.ejecutable() is None:
        print(f"  El instalador de Ollama no ha acabado bien (codigo {codigo}). Instalalo desde {ollama_local.DESCARGA} "
              f"y escribe: {OTRA_VEZ}")
        return False
    print("  Ollama instalado.")
    return True


def ollama(recomendado: dict, ya_elegido: bool = False) -> None:
    """Paso 2. ya_elegido: en el aviso de la grafica ha elegido la IA, sabiendo lo que se descarga."""
    paso(2, "Ollama y su modelo")
    base = analizar_grafica.OLLAMA
    eleccion = analizar_grafica.leer_seccion(analizar_grafica.ruta_config()).get("modelo")
    elegido = str(eleccion if eleccion not in (None, "", "auto") else recomendado["modelo"])
    if elegido == analizar_grafica.SIN_IA:
        print("  Sin IA: tu grafica no llega al minimo, asi que no instalo Ollama ni descargo el modelo (unos 7 GB")
        print("  menos). Alreaidy funciona con mapa_archivo y buscar_en_archivo. Si quieres la IA igualmente (ira")
        print(f"  lenta), escribe '{NOMBRE} modelo {analizar_grafica.MODELO_IA}' en una ventana nueva.")
        return
    modelo = ollama_local.nombre_completo(elegido)
    if (ollama_local.ejecutable() is None and not ollama_local.abierto(base)
            and not instalar_ollama(modelo, preguntar_antes=not ya_elegido)):
        return
    if not ollama_local.abrir(base):
        print(f"  Ollama no ha arrancado en 30 s: abrelo desde el menu Inicio y escribe: {OTRA_VEZ}")
        return
    if modelo in ollama_local.modelos(base):
        print(f"  Ollama abierto y {modelo} ya descargado.")
        return
    descargar_modelo(base, modelo)


def descargar_modelo(base: str, modelo: str) -> bool:
    """Descarga un modelo con Ollama ya abierto, ensenando el avance. True si queda descargado."""
    print(f"  Descargando {modelo}: solo la primera vez, tarda unos minutos ...")
    ultimo = None
    try:
        for estado, porcentaje in ollama_local.descargar(base, modelo):
            texto = f"{porcentaje} %" if porcentaje is not None else estado
            if texto != ultimo:
                print(f"\r  {texto:<40}", end="", flush=True)
                ultimo = texto
        print(f"\r  {modelo} descargado.{' ' * 30}")
        return True
    except Exception as e:
        print(f"\n  No se ha podido descargar ({e}). Alreaidy lo intentara solo la proxima vez que lo use tu agente.")
        return False


def preguntar(texto: str, defecto: bool, sin_consola=None) -> bool:
    """Si o no; defecto es lo que vale si se pulsa Enter. Sin nadie delante (sin consola) vale sin_consola
    (si no se dice, el defecto), salvo con ALREAIDY_SI=1, que es si."""
    if os.environ.get("ALREAIDY_SI") == "1":
        return True
    nadie = defecto if sin_consola is None else sin_consola
    if not sys.stdin or not sys.stdin.isatty():
        return nadie
    try:
        respuesta = input(f"  {texto} ({'S/n' if defecto else 's/N'}) ").strip().lower()
    except EOFError:  # en Windows, la entrada vacia (NUL) dice ser una consola: se nota aqui
        return nadie
    return defecto if not respuesta else respuesta in ("s", "si", "y", "yes")


def _otra_instalacion(servidor: str):
    """Si el servidor registrado es de otra carpeta de Alreaidy que sigue existiendo (por ejemplo, la
    de desarrollo), esa carpeta: no se cambia sin preguntar. Si es esta, o ya no existe, None."""
    servidor = (servidor or "").strip().strip('"')
    if not servidor:
        return None
    ruta = os.path.abspath(servidor)
    if os.path.normcase(ruta) == os.path.normcase(os.path.abspath(SERVIDOR)) or not os.path.isfile(ruta):
        return None
    return os.path.dirname(ruta)


def _campo(salida: str, clave: str) -> str:
    """Un campo de lo que escribe 'claude mcp get' ('Command: ...', 'Args: ...')."""
    m = re.search(rf"^\s*{clave}:\s*(.+?)\s*$", salida, re.M)
    return m.group(1) if m else ""


def _registrado_igual(salida: str, orden: list) -> bool:
    normal = lambda ruta: os.path.normcase(os.path.normpath(ruta.strip('"')))
    return normal(_campo(salida, "Command")) == normal(orden[0]) and normal(_campo(salida, "Args")) == normal(orden[1])


def _claude():
    """Donde esta el comando claude (Claude Code), o None si no lo encuentro."""
    return shutil.which("claude") or next(
        (c for c in (os.path.expanduser(r"~\.local\bin\claude.exe"), os.path.expanduser("~/.local/bin/claude"))
         if os.path.isfile(c)), None)


def _carpeta_codex() -> str:
    return os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")


def _inventario_agentic_os() -> None:
    """Con Agentic OS (el de Pol), su inventario se rehace cuando se pone o se quita un servidor MCP."""
    aos = os.path.join(os.path.expanduser("~"), ".claude", "agentic-os", "aos.js")
    node = shutil.which("node") or next((n for n in (r"C:\Program Files\nodejs\node.exe",) if os.path.isfile(n)), None)
    if os.path.isfile(aos) and node:
        subprocess.run([node, aos, "inventario"], capture_output=True)
        print("  Agentic OS: inventario actualizado.")


def _mcp_claude(claude: str, *args):
    return subprocess.run([claude, "mcp", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def claude_code(titulo: bool = True):
    """True si queda registrado, False si no se ha podido y None si no tienes Claude Code. Sin titulo, para el
    comando alreaidy (activar)."""
    if titulo:
        paso(3, "Registro en Claude Code, para todos tus proyectos")
    orden = [PYTHON, SERVIDOR]
    a_mano = f'claude mcp add {NOMBRE} --scope user -- "{PYTHON}" "{SERVIDOR}"'
    claude = _claude()
    if not claude:
        print(f"  No tienes Claude Code (o no encuentro el comando claude). Si lo instalas, escribe despues:\n"
              f"    {OTRA_VEZ}")
        return None
    ejecutar = lambda *args: _mcp_claude(claude, *args)
    actual = ejecutar("get", NOMBRE)
    if actual.returncode == 0 and _registrado_igual(actual.stdout, orden):
        print(f"  Ya estaba registrado como '{NOMBRE}'.")
    else:
        if actual.returncode == 0:  # registrado desde otra carpeta o con otro Python
            otra = _otra_instalacion(_campo(actual.stdout, "Args"))
            if otra and not preguntar(f"Ya tienes '{NOMBRE}' en Claude Code, desde {otra}. Lo cambio a {PAQUETE}?", False):
                print(f"  Lo dejo como estaba: Claude Code sigue usando el de {otra}.")
                return True
            ejecutar("remove", NOMBRE, "--scope", "user")
        r = ejecutar("add", NOMBRE, "--scope", "user", "--", *orden)
        if r.returncode != 0:
            print(f"  No se ha podido registrar: {(r.stderr or r.stdout).strip()[:300]}\n  Prueba a mano:\n    {a_mano}")
            return False
        print(f"  Registrado como '{NOMBRE}'.")
    _inventario_agentic_os()
    return True


def quitar_de_claude_code(solo_esta: bool = False):
    """Quita Alreaidy de Claude Code (alreaidy desactivar y desinstalar). True si queda quitado (o no
    estaba), False si no se ha podido y None si no tienes Claude Code. Con solo_esta (desinstalar), si el
    registrado es otra copia de Alreaidy que sigue existiendo, no lo toca."""
    claude = _claude()
    if not claude:
        print("  No tienes Claude Code (o no encuentro el comando claude).")
        return None
    actual = _mcp_claude(claude, "get", NOMBRE)
    if actual.returncode != 0:
        print("  No estaba activo.")
        return True
    otra = _otra_instalacion(_campo(actual.stdout, "Args")) if solo_esta else None
    if otra:
        print(f"  El registrado es el de otra copia de Alreaidy ({otra}): no lo toco.")
        return True
    r = _mcp_claude(claude, "remove", NOMBRE, "--scope", "user")
    if r.returncode != 0:
        print(f"  No se ha podido quitar: {(r.stderr or r.stdout).strip()[:300]}\n"
              f"  Prueba a mano:\n    claude mcp remove {NOMBRE} --scope user")
        return False
    print("  Quitado." if solo_esta else "  Quitado: tus agentes ya no lo ven (tus ajustes y el modelo se quedan).")
    _inventario_agentic_os()
    return True


def _texto_toml(valor: str) -> str:
    """Una cadena de TOML: literal ('...', sin escapes), para que las barras de las rutas de Windows se
    queden tal cual; si lleva una comilla simple, normal y con sus escapes (los de JSON valen)."""
    return f"'{valor}'" if "'" not in valor and "\n" not in valor else json.dumps(valor)


def bloque_codex(activo: bool = True) -> list:
    return [
        INICIO_CODEX,
        f"[mcp_servers.{NOMBRE}]",
        f"command = {_texto_toml(PYTHON)}",
        f"args = [{_texto_toml(SERVIDOR)}]",
        "startup_timeout_sec = 60",
        f"tool_timeout_sec = {CODEX_ESPERA_SEG}   # preguntar_a_archivo tarda minutos con archivos grandes",
    ] + ([] if activo else [f"enabled = false   # desactivado con '{NOMBRE} desactivar'; '{NOMBRE} activar' lo vuelve a poner"]
         ) + [FIN_CODEX]


def config_codex(texto: str, activo: bool = True) -> str:
    """El config.toml de Codex con Alreaidy registrado (activo o con enabled = false). Quita el bloque de
    una instalacion anterior y cualquier tabla [mcp_servers.alreaidy] puesta a mano (dos tablas con el
    mismo nombre rompen el archivo) y pone el bloque al final. Lo demas queda tal cual, con sus saltos de linea."""
    lineas, salto = _sin_alreaidy(texto)
    return salto.join(lineas + ([""] if lineas else []) + bloque_codex(activo)) + salto


def config_codex_sin(texto: str) -> str:
    """El config.toml de Codex sin Alreaidy (desinstalar): lo demas queda tal cual."""
    lineas, salto = _sin_alreaidy(texto)
    return salto.join(lineas) + (salto if lineas else "")


def _sin_alreaidy(texto: str):
    """Las lineas del config.toml sin el bloque de Alreaidy ni tablas [mcp_servers.alreaidy] puestas a
    mano, sin lineas en blanco al final; y el salto de linea que usa el archivo."""
    salto = "\r\n" if "\r\n" in texto else "\n"
    tabla = re.compile(rf"^\s*\[\s*mcp_servers\s*\.\s*[\"']?{NOMBRE}[\"']?\s*[.\]]")
    lineas, en_bloque, en_tabla = [], False, False
    for linea in texto.split(salto) if texto else []:
        if linea.strip() == INICIO_CODEX:
            en_bloque = True
        if en_bloque:
            en_bloque = linea.strip() != FIN_CODEX
            continue
        if re.match(r"^\s*\[", linea):  # empieza otra tabla
            en_tabla = tabla.match(linea) is not None
        if not en_tabla:
            lineas.append(linea)
    while lineas and not lineas[-1].strip():
        lineas.pop()
    return lineas, salto


def _error_toml(texto: str):
    """Por que el texto no es un TOML valido, o None si lo es (o si este Python no trae tomllib: 3.11+)."""
    try:
        import tomllib
    except ImportError:
        return None
    try:
        tomllib.loads(texto)
        return None
    except tomllib.TOMLDecodeError as e:
        return str(e)


def _servidor_en_codex(texto: str) -> str:
    """El servidor_mcp.py que tiene registrado Codex con este nombre, o '' (tampoco si no hay tomllib)."""
    try:
        import tomllib
        args = tomllib.loads(texto).get("mcp_servers", {}).get(NOMBRE, {}).get("args") or [""]
        return str(args[0])
    except Exception:
        return ""


def codex(activo: bool = True, titulo: bool = True):
    """True si queda registrado (o, con activo=False, desactivado), False si no se ha podido y None si no
    tienes Codex. Se escribe en su config.toml porque 'codex mcp add' no deja poner el tiempo de espera.
    Desactivado = el mismo bloque con enabled = false: Codex lo salta sin perder nada. Sin titulo, para el
    comando alreaidy."""
    if titulo:
        paso(4, "Registro en Codex, para todos tus proyectos")
    carpeta = _carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        print("  No tienes Codex (o no lo encuentro)."
              + (f" Si lo instalas, escribe despues: {OTRA_VEZ}" if activo else ""))
        return None
    ruta = os.path.join(carpeta, "config.toml")
    try:
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            antes = f.read()
    except FileNotFoundError:
        antes = ""
    a_mano = "\n".join("    " + l for l in bloque_codex()[1:-1])
    error = _error_toml(antes) if antes.strip() else None
    if error:
        print(f"  Tu {ruta} ya tiene un error ({error}), asi que no lo toco. Arreglalo y escribe "
              f"{OTRA_VEZ}, o anade esto al final a mano:\n{a_mano}")
        return False
    if not activo and not (_servidor_en_codex(antes) or
                           re.search(rf"^\s*\[\s*mcp_servers\s*\.\s*[\"']?{NOMBRE}[\"']?\s*\]", antes, re.M)):
        print("  No estaba activo.")
        return True
    nuevo = config_codex(antes, activo)
    if nuevo == antes:
        print(f"  Ya estaba registrado como '{NOMBRE}'." if activo else "  Ya estaba desactivado.")
        return True
    otra = _otra_instalacion(_servidor_en_codex(antes))
    if activo and otra and not preguntar(f"Ya tienes '{NOMBRE}' en Codex, desde {otra}. Lo cambio a {PAQUETE}?", False):
        print(f"  Lo dejo como estaba: Codex sigue usando el de {otra}.")
        return True
    error = _error_toml(nuevo)
    if error:
        print(f"  No he podido registrarlo sin estropear {ruta} ({error}). Anade esto al final a mano:\n{a_mano}")
        return False
    os.makedirs(carpeta, exist_ok=True)
    copia = ruta + ".antes-de-alreaidy"
    if antes and not os.path.exists(copia):  # la primera vez, una copia de como estaba
        with open(copia, "w", encoding="utf-8", newline="") as f:
            f.write(antes)
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8", newline="") as f:
        f.write(nuevo)
    os.replace(temporal, ruta)  # de golpe: Codex nunca lee un archivo a medias
    if activo:
        print(f"  Registrado como '{NOMBRE}' en {ruta}, con hasta {CODEX_ESPERA_SEG // 60} minutos por respuesta.")
    else:
        print(f"  Desactivado (enabled = false en {ruta}): Codex ya no lo ve; tus ajustes y el modelo se quedan.")
    return True


# ---------------------------------------------------------------- el comando alreaidy

def carpeta_bin() -> str:
    """La carpeta del comando, la unica que va al PATH: en la de Alreaidy de este PC (%LOCALAPPDATA%\\Alreaidy)
    o, en un clon, en la suya. No la Scripts de Python: traeria al PATH todos los comandos de ese Python."""
    return os.path.join(AQUI if analizar_grafica.carpeta_propia(AQUI) else analizar_grafica.carpeta_datos(), "bin")


def _para_cmd(ruta: str) -> str:
    """Una ruta para un .cmd: con %LOCALAPPDATA% y similares en vez de la carpeta del usuario, para que su
    nombre pueda llevar acentos (un .cmd no es Unicode), y con los demas % dobles."""
    for variable in ("LOCALAPPDATA", "APPDATA", "USERPROFILE", "ProgramFiles"):
        base = os.environ.get(variable, "").rstrip("\\")
        if base and os.path.normcase(ruta).startswith(os.path.normcase(base) + "\\"):
            return f"%{variable}%" + ruta[len(base):].replace("%", "%%")
    return ruta.replace("%", "%%")


def escribir_comando() -> str:
    """Crea <nombre>.cmd en carpeta_bin(): lanza este paquete con este Python. Devuelve la carpeta."""
    carpeta = carpeta_bin()
    contenido = ("@echo off\n"
                 f"rem Alreaidy: lo escribe su instalacion. Escribe '{NOMBRE} ayuda' para ver lo que hace.\n"
                 "rem (goto) cierra este archivo antes de seguir: asi 'desinstalar' lo puede borrar, y quien lo\n"
                 "rem llame recibe el codigo de salida de Python.\n"
                 f'(goto) 2>nul & "{_para_cmd(PYTHON)}" -B -X alreaidy={NOMBRE} "{_para_cmd(COMANDO)}" %*\n')
    datos = contenido.replace("\n", "\r\n").encode("oem" if os.name == "nt" else "utf-8")  # como los lee cmd
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, f"{NOMBRE}.cmd"), "wb") as f:
        f.write(datos)
    return carpeta


def comando_de_esta_copia() -> str:
    """La ruta del .cmd si es el que lanza este paquete; '' si no lo hay o es el de otra copia de Alreaidy."""
    archivo = os.path.join(carpeta_bin(), f"{NOMBRE}.cmd")
    try:
        with open(archivo, encoding="oem" if os.name == "nt" else "utf-8", errors="replace") as f:
            return archivo if _para_cmd(COMANDO).lower() in f.read().lower() else ""
    except OSError:
        return ""


def _misma_carpeta(entrada: str, carpeta: str) -> bool:
    entrada = os.path.expandvars(entrada.strip().strip('"'))
    return bool(entrada) and os.path.normcase(os.path.normpath(entrada)) == os.path.normcase(os.path.normpath(carpeta))


def path_con(path: str, carpeta: str, quitar: str = None) -> str:
    """El PATH con carpeta al final (si no estaba) y sin quitar (la de otra instalacion). Lo demas, tal cual."""
    partes = [p for p in (path.split(";") if path else []) if not (quitar and _misma_carpeta(p, quitar))]
    if not any(_misma_carpeta(p, carpeta) for p in partes):
        while partes and not partes[-1].strip():  # sin ';' colgando antes de la nueva
            partes.pop()
        partes.append(carpeta)
    return ";".join(partes)


def path_sin(path: str, carpeta: str) -> str:
    """El PATH sin carpeta. Lo demas, tal cual."""
    return ";".join(p for p in (path.split(";") if path else []) if not _misma_carpeta(p, carpeta))


def _otro_comando(path: str, carpeta: str):
    """La carpeta bin de otra instalacion de Alreaidy que ya pone este mismo comando en el PATH, o None."""
    for entrada in path.split(";") if path else []:
        entrada = os.path.expandvars(entrada.strip().strip('"'))
        if not entrada or _misma_carpeta(entrada, carpeta):
            continue
        try:
            with open(os.path.join(entrada, f"{NOMBRE}.cmd"), encoding="utf-8", errors="replace") as f:
                if "rem Alreaidy:" in f.read():
                    return os.path.abspath(entrada)
        except OSError:
            pass
    return None


def _python_de_la_tienda() -> bool:
    """El Python de la Microsoft Store: Windows le guarda aparte lo que escribe en el registro y en AppData,
    asi que no puede poner un comando en el PATH (el resto funciona)."""
    return "\\windowsapps\\" in os.path.normcase(sys.base_prefix + "\\")


def _leer_path_usuario():
    """(valor, tipo) del PATH de tu usuario, tal cual esta en el registro (con sus %VARIABLES% sin cambiar)."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as clave:
        try:
            return winreg.QueryValueEx(clave, "Path")
        except FileNotFoundError:
            return "", winreg.REG_EXPAND_SZ


def _guardar_path_usuario(valor: str, tipo: int) -> None:
    """Guarda el PATH de tu usuario (sin permisos de administrador) y avisa a Windows: las ventanas que se
    abran desde ahora ya lo ven."""
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as clave:
        winreg.SetValueEx(clave, "Path", 0, tipo, valor)
    try:  # WM_SETTINGCHANGE a todas las ventanas, como hace Windows al cambiarlo a mano
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000,
                                                 ctypes.byref(ctypes.c_ulong()))
    except Exception:
        pass


def comando() -> bool:
    """El comando alreaidy en el PATH de tu usuario. True si queda puesto (o ya lo estaba)."""
    paso(5, f"El comando {NOMBRE}: el estado, cambiar ajustes o desinstalarlo")
    if _python_de_la_tienda():
        print("  Tu Python es el de la Microsoft Store, que no deja poner comandos en el PATH. Usalo asi:\n"
              "    py -m alreaidy        (o: python -m alreaidy)")
        return True
    try:
        carpeta = escribir_comando()
    except (OSError, UnicodeEncodeError) as e:
        print(f"  No he podido crear el comando ({e}). Usalo asi:\n    py -m alreaidy")
        return False
    if os.name != "nt":
        print(f"  Lo tienes en {carpeta}: anade esa carpeta a tu PATH para usarlo.")
        return True
    a_mano = os.path.join(carpeta, f"{NOMBRE}.cmd")
    try:
        path, tipo = _leer_path_usuario()
    except OSError as e:
        print(f"  No he podido leer tu PATH ({e}). Puedes usarlo igual escribiendo la ruta entera:\n    {a_mano}")
        return False
    otra = _otro_comando(path, carpeta)
    if otra and not preguntar(f"El comando {NOMBRE} es ahora el de {otra}. Lo cambio al de {carpeta}?", False):
        print(f"  Lo dejo como estaba: {NOMBRE} sigue siendo el de {otra}.")
        return True
    nuevo = path_con(path, carpeta, quitar=otra)
    if nuevo == path:
        print(f"  Ya estaba: escribe {NOMBRE} en una ventana de cmd o PowerShell.")
        return True
    try:
        _guardar_path_usuario(nuevo, tipo)
    except OSError as e:
        print(f"  No he podido ponerlo en tu PATH ({e}). Puedes usarlo igual escribiendo la ruta entera:\n    {a_mano}")
        return False
    print(f"  Listo: en una ventana nueva de cmd o PowerShell, escribe {NOMBRE} (en la terminal de VS Code, "
          "cierra y vuelve a abrir VS Code antes).")
    return True


# ---------------------------------------------------------------- desinstalar (alreaidy desinstalar)

def quitar_comando():
    """Borra el comando de esta copia y, si en su carpeta no queda el de otra, la quita del PATH de tu
    usuario. True si queda quitado (o no estaba)."""
    carpeta = carpeta_bin()
    archivo = os.path.join(carpeta, f"{NOMBRE}.cmd")
    if os.path.isfile(archivo) and not comando_de_esta_copia():
        print(f"  El que hay es el de otra copia de Alreaidy ({archivo}): no lo toco.")
        return True
    estaba = os.path.isfile(archivo)
    try:
        if estaba:
            os.remove(archivo)
        if not (os.path.isdir(carpeta) and os.listdir(carpeta)):  # no queda el comando de otra copia
            if os.path.isdir(carpeta):
                os.rmdir(carpeta)
            if os.name == "nt":
                path, tipo = _leer_path_usuario()
                nuevo = path_sin(path, carpeta)
                if nuevo != path:
                    _guardar_path_usuario(nuevo, tipo)
                    estaba = True
    except OSError as e:
        print(f"  No he podido quitarlo ({e}): borra {archivo} y quita {carpeta} de tu PATH (Variables de entorno).")
        return False
    print(f"  Quitado: '{NOMBRE}' ya no existe en las ventanas que abras." if estaba else "  No estaba.")
    return True


def quitar_lo_instalado() -> bool:
    """Al cancelar en el aviso de la grafica: quita lo de esta copia, como 'desinstalar' pero sin el modelo ni
    Ollama, que no los ha instalado (la IA aun no se habia tocado). True si queda todo quitado."""
    resultados = []
    for titulo, quitar in (("Claude Code", lambda: quitar_de_claude_code(solo_esta=True)), ("Codex", quitar_de_codex),
                           (f"El comando {NOMBRE}", quitar_comando), ("Los ajustes", quitar_ajustes),
                           ("El paquete", quitar_paquete)):  # el paquete, lo ultimo: este programa es parte de el
        print(f"{titulo}:")
        resultados.append(quitar())
    return False not in resultados


def quitar_ajustes() -> bool:
    """Borra los ajustes de Alreaidy en este PC (%LOCALAPPDATA%\\Alreaidy), solo sus archivos. Si queda el
    comando de otra copia, los deja: los comparten. Los de un clon van en su carpeta y no se tocan."""
    if analizar_grafica.carpeta_propia(AQUI):
        print(f"  Estan en la carpeta de esta copia ({AQUI}): no los toco.")
        return True
    carpeta = analizar_grafica.carpeta_datos()
    ruta = os.path.join(carpeta, "alreaidy.yaml")  # solo este: un proyecto.yaml es la ficha de alguien
    if os.path.isdir(carpeta_bin()):
        print("  Los usa otra copia de Alreaidy: no los toco.")
        return True
    habia = False
    try:
        for archivo in (ruta, ruta + ".tmp"):
            if os.path.isfile(archivo):
                os.remove(archivo)
                habia = True
        if os.path.isdir(carpeta) and not os.listdir(carpeta):  # con algo tuyo dentro, se queda
            os.rmdir(carpeta)
    except OSError as e:
        print(f"  No he podido borrarlos ({e}): borra a mano {ruta}")
        return False
    print("  Borrados." if habia else "  No habia.")
    return True


def quitar_paquete() -> bool:
    """Quita el paquete con pip. Un clon (con carpeta propia) no se toca: es la copia de alguien."""
    if analizar_grafica.carpeta_propia(AQUI):
        print(f"  Esta copia tiene su propia carpeta ({AQUI}): no la borro. Si ya no la quieres, borrala tu.")
        return True
    try:  # desde otra carpeta: con -m, Python buscaria antes los modulos en la que este la terminal
        r = subprocess.run([PYTHON, "-m", "pip", "uninstall", "-y", "alreaidy"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300, cwd=tempfile.gettempdir())
        fallo = "" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-300:] or f"codigo {r.returncode}"
    except (OSError, subprocess.SubprocessError) as e:
        fallo = str(e)
    if fallo:
        print(f"  No he podido quitarlo con pip ({fallo}). Quitalo con lo que lo instalaste; por ejemplo:\n"
              f"    {PYTHON_A_MANO} -m pip uninstall alreaidy")
        return False
    print("  Quitado. Los paquetes que pip instalo con el (mcp y los suyos) se quedan: otros programas pueden usarlos.")
    return True


def quitar_de_codex():
    """Quita Alreaidy del config.toml de Codex (desinstalar). True si queda quitado (o no estaba), False si
    no se ha podido y None si no tienes Codex. Si el registrado es otra copia que sigue existiendo, no lo toca."""
    carpeta = _carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        print("  No tienes Codex (o no lo encuentro).")
        return None
    ruta = os.path.join(carpeta, "config.toml")
    try:
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            antes = f.read()
    except FileNotFoundError:
        antes = ""
    nuevo = config_codex_sin(antes)
    if nuevo == antes or not antes.strip():
        print("  No estaba.")
        return True
    otra = _otra_instalacion(_servidor_en_codex(antes))
    if otra:
        print(f"  El registrado es el de otra copia de Alreaidy ({otra}): no lo toco.")
        return True
    error = _error_toml(nuevo)
    if error:
        print(f"  No he podido quitarlo sin estropear {ruta} ({error}): borra a mano el bloque que empieza por\n"
              f"    {INICIO_CODEX}")
        return False
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8", newline="") as f:
        f.write(nuevo)
    os.replace(temporal, ruta)
    print(f"  Quitado de {ruta}.")
    return True


def otras_copias() -> list:
    """Las carpetas de otras copias de Alreaidy que siguen registradas en Claude Code o en Codex, con
    cualquier nombre (la de desarrollo, una de prueba...): comparten el modelo de IA de Ollama."""
    rutas = []
    claude = _claude()
    if claude:
        # "nombre: C:/.../python.exe C:/.../servidor_mcp.py - Connected": desde la ultima letra de unidad, porque
        # la carpeta del usuario puede llevar espacios
        rutas += re.findall(r"((?<![A-Za-z])[A-Za-z]:[\\/](?:(?!(?<![A-Za-z])[A-Za-z]:[\\/])[^\"'\n])*servidor_mcp\.py)",
                            _mcp_claude(claude, "list").stdout or "")
    try:
        import tomllib
        with open(os.path.join(_carpeta_codex(), "config.toml"), encoding="utf-8-sig") as f:
            for tabla in tomllib.loads(f.read()).get("mcp_servers", {}).values():
                rutas += [str(a) for a in tabla.get("args") or [] if str(a).endswith("servidor_mcp.py")]
    except Exception:  # sin Codex, sin tomllib o con un config.toml roto: lo de Claude Code basta
        pass
    carpetas = []
    for ruta in rutas:
        carpeta = os.path.dirname(os.path.abspath(ruta))
        if (os.path.isfile(ruta) and os.path.normcase(carpeta) != os.path.normcase(PAQUETE)
                and carpeta not in carpetas):
            carpetas.append(carpeta)
    return carpetas


def desinstalar_ollama() -> bool:
    """Desinstala Ollama con su propio desinstalador, sin ventanas. Antes lo cierra (si no, no se borra)."""
    exe = ollama_local.ejecutable()
    desinstalador = os.path.join(os.path.dirname(exe), "unins000.exe") if exe else ""
    if not os.path.isfile(desinstalador):
        print("  No encuentro su desinstalador: quitalo desde Configuracion > Aplicaciones.")
        return False
    for proceso in ("ollama app.exe", "ollama.exe"):
        subprocess.run(["taskkill", "/F", "/IM", proceso], capture_output=True)
    try:
        subprocess.run([desinstalador, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"  No se ha podido desinstalar ({e}): quitalo desde Configuracion > Aplicaciones.")
        return False
    if ollama_local.ejecutable():
        print("  No ha acabado bien: quitalo desde Configuracion > Aplicaciones.")
        return False
    print("  Ollama desinstalado. Si tenia otros modelos, siguen en %USERPROFILE%\\.ollama: borra esa carpeta "
          "si quieres el espacio.")
    return True


def prueba() -> bool:
    paso(6, "Prueba: el servidor arranca y responde")
    p = subprocess.Popen([PYTHON, SERVIDOR], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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


def main(sin_preguntar: bool = False) -> int:
    """'alreaidy instalar'. Con sin_preguntar ('alreaidy instalar si'), responde que si a todo. Devuelve 0 si
    ha quedado todo hecho."""
    if sin_preguntar:
        os.environ["ALREAIDY_SI"] = "1"
    print(f"Alreaidy {__version__}: instalacion\n"
          "  1. Mira tu grafica y te dice si es compatible con la IA (si no, te avisa y eliges)\n"
          "  2. Si lo es, instala Ollama si no lo tienes (te pregunta antes) y descarga el modelo de IA\n"
          "  3. Lo activa en Claude Code y en Codex (en los que tengas)\n"
          f"  4. Te deja el comando {NOMBRE}, para ver el estado, cambiar el modelo o desinstalarlo\n"
          "  5. Comprueba que funciona")
    if importlib.util.find_spec("mcp") is None:
        que = f'-e "{AQUI}"' if analizar_grafica.carpeta_propia(AQUI) else "alreaidy"
        print("\nA este Python le falta el paquete mcp. Instala Alreaidy con pip y vuelve a probar:\n"
              f"  {PYTHON_A_MANO} -m pip install {que}")
        return 1
    if not preguntar("Seguimos?", True):
        print("Cancelado: no se ha tocado nada.")
        return 1
    recomendado = grafica()
    eleccion = aviso_grafica(recomendado)
    if eleccion == "cancelar":
        print("\nCancelado. Quito lo que se ha instalado:")
        if quitar_lo_instalado():
            print("\nAlreaidy quitado de este PC.")
        else:
            print("\nHa quedado algo por quitar: mira los mensajes de arriba.")
        return 1
    ollama(recomendado, ya_elegido=eleccion == "ia")
    en_claude, en_codex = claude_code(), codex()
    con_comando = comando()
    funciona = prueba()
    agentes = [nombre for nombre, hecho in (("Claude Code", en_claude), ("Codex", en_codex)) if hecho]
    if funciona and agentes and con_comando and False not in (en_claude, en_codex):
        print(f"\nListo. Abre una conversacion nueva en {' o en '.join(agentes)}: ya puede usar Alreaidy "
              "cuando le haga falta.")
        print(f"Para ver el estado, cambiar el modelo o desinstalarlo: {NOMBRE} (en una ventana nueva).")
        if not analizar_grafica.carpeta_propia(AQUI):  # un clon se actualiza con git
            print("Para actualizarlo: py -m pip install -U alreaidy")
        return 0
    if not agentes and en_claude is None and en_codex is None:
        print(f"\nNo he encontrado ni Claude Code ni Codex: instala uno y escribe despues: {OTRA_VEZ}")
    print("\nHa quedado algo por hacer: mira los mensajes de arriba.")
    return 1
