"""Termina de instalar Alreaidy en este PC, despues de que pip haya puesto el paquete:

    py -m pip install alreaidy
    py -m alreaidy instalar

Por orden: el analisis de la grafica (si no llega para la IA, avisa y deja elegir: seguir con la IA lenta, sin
ella o cancelar), Ollama con su modelo, el registro en Claude Code y en Codex (en los que tengas, para todos tus
proyectos), el comando alreaidy y una prueba final.
Se puede repetir sin miedo, por ejemplo al cambiar de grafica: lo que ya esta hecho se salta.
Aqui tambien esta lo contrario, para 'alreaidy desinstalar'. Habla en el idioma de Windows (idioma.py).
Solo usa la biblioteca estandar de Python.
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
from . import idioma
from . import ollama_local
from .idioma import t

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
OTRA_VEZ = (f"{PYTHON_A_MANO if analizar_grafica.carpeta_propia(AQUI) else 'py'} -m alreaidy "
            f"{idioma.orden('instalar')}")
NINGUNO = t(analizar_grafica.SIN_IA, "none", "cap")  # el modelo 'ninguno' (sin IA), como se ensena
# Codex corta una herramienta a los 300 s si no se le dice otra cosa, y preguntar_a_archivo con un
# archivo grande tarda minutos: se le da media hora.
CODEX_ESPERA_SEG = 1800
OLLAMA_INSTALADOR = "https://ollama.com/download/OllamaSetup.exe"  # el oficial: se instala sin administrador
# Las marcas del bloque de Codex, siempre iguales en cualquier idioma: con ellas se encuentra y se quita
INICIO_CODEX = f"# >>> Alreaidy ({NOMBRE}): lo escribe su instalador y lo rehace cada vez que se instala"
FIN_CODEX = f"# <<< Alreaidy ({NOMBRE})"
PASOS = 6


def paso(n: int, texto: str) -> None:
    print(f"\n[{n}/{PASOS}] {texto}")


def grafica() -> dict:
    paso(1, t("Grafica y modelo recomendado", "Graphics card and recommended model", "Gràfica i model recomanat"))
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
    else:
        gb = analizar_grafica._gb(pesos) if ollama_local.ejecutable() else "7"
        descarga = t(f"; descarga {gb} GB", f"; downloads {gb} GB", f"; baixa {gb} GB")
    veces = round(analizar_grafica.lentitud(0))
    print(t("\n  AVISO: Alreaidy esta pensado para graficas potentes, con la tuya no esperes buenos resultados.\n"
            f"    1. Seguir con IA (unas {veces} veces mas lenta{descarga})\n"
            "    2. Seguir sin IA (solo mapa y busqueda)\n"
            "    3. Cancelar",
            "\n  WARNING: Alreaidy is meant for powerful graphics cards; with yours, don't expect good results.\n"
            f"    1. Continue with AI (about {veces} times slower{descarga})\n"
            "    2. Continue without AI (map and search only)\n"
            "    3. Cancel",
            "\n  AVÍS: Alreaidy està pensat per a gràfiques potents, amb la teva no esperis bons resultats.\n"
            f"    1. Continuar amb IA (unes {veces} vegades més lenta{descarga})\n"
            "    2. Continuar sense IA (només mapa i cerca)\n"
            "    3. Cancel·lar"))
    opcion = elegir_opcion(t("Elige", "Choose", "Tria"), ("1", "2", "3"), sin_nadie="2")
    if opcion == "3":
        return "cancelar"
    if opcion == "1":
        analizar_grafica.elegir(ruta, modelo=analizar_grafica.MODELO_IA)
        quitarla = f"{NOMBRE} {idioma.orden('modelo')} {NINGUNO}"
        print(t(f"  Con IA. Para quitarla: {quitarla}", f"  With AI. To remove it: {quitarla}",
                f"  Amb IA. Per treure-la: {quitarla}"))
        return "ia"
    return "sin_ia"


def elegir_opcion(texto: str, opciones: tuple, sin_nadie: str) -> str:
    """Una de las opciones ('1', '2'...): lo pregunta hasta que se elija una (Enter solo no vale). Sin nadie
    delante, o con ALREAIDY_SI=1, sin_nadie."""
    if os.environ.get("ALREAIDY_SI") == "1":
        print(t(f"  (Con 'si', la {sin_nadie}.)", f"  (With 'yes', option {sin_nadie}.)", f"  (Amb 'sí', la {sin_nadie}.)"))
        return sin_nadie
    lista = f"{', '.join(opciones[:-1])} {t('o', 'or', 'o')} {opciones[-1]}"
    if sys.stdin and sys.stdin.isatty():
        while True:
            try:
                respuesta = input(f"  {texto} {lista}: ").strip()
            except EOFError:  # en Windows, la entrada vacia (NUL) dice ser una consola: se nota aqui
                break
            if respuesta in opciones:
                return respuesta
            print(t(f"  Escribe {lista}.", f"  Type {lista}.", f"  Escriu {lista}."))
    print(t(f"  (Sin nadie que elija: la {sin_nadie}.)", f"  (Nobody to choose: option {sin_nadie}.)",
            f"  (Sense ningú que triï: la {sin_nadie}.)"))
    return sin_nadie


def _tamano(url: str):
    """Lo que ocupa lo que hay en url, en bytes, sin descargarlo; None si no se sabe."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return int(r.headers.get("Content-Length") or 0) or None
    except Exception:
        return None


def _porcentaje(valor) -> str:
    """'45 %' en castellano y en catalan, '45%' en ingles."""
    return t(f"{valor} %", f"{valor}%", f"{valor} %")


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
                gb = analizar_grafica._gb(total / 2**30)
                print("\r  " + _porcentaje(ultimo) + t(f" de {gb} GB", f" of {gb} GB", f" de {gb} GB"),
                      end="", flush=True)
    print()


def instalar_ollama(modelo: str, preguntar_antes: bool = True) -> bool:
    """Si la persona quiere, descarga el instalador oficial de Ollama y lo instala en su usuario, sin
    ventanas ni permisos de administrador (es lo que hace el propio Ollama al actualizarse). Sin
    nadie delante no se instala nada, salvo con 'alreaidy instalar si'. Sin preguntar_antes, si ya lo
    ha elegido en el aviso de la grafica."""
    descarga = ollama_local.DESCARGA
    if os.name != "nt":
        print(t(f"  Ollama no esta instalado: instalalo desde {descarga} y escribe: {OTRA_VEZ}",
                f"  Ollama is not installed: install it from {descarga} and type: {OTRA_VEZ}",
                f"  Ollama no està instal·lat: instal·la'l des de {descarga} i escriu: {OTRA_VEZ}"))
        return False
    tamano = _tamano(OLLAMA_INSTALADOR)
    pesos = next((gb for nombre, gb, _ in analizar_grafica.MODELOS if ollama_local.nombre_completo(nombre) == modelo), None)
    ocupa = analizar_grafica._gb(tamano / 2**30) if tamano else ""
    del_modelo = analizar_grafica._gb(pesos) if pesos else ""
    print(t("  Para la IA hace falta Ollama: es gratis y es lo que mueve el modelo de IA en tu PC. Se instala en tu\n"
            "  usuario, sin permisos de administrador" + (f", y ocupa unos {ocupa} GB" if tamano else "") + "."
            + (f" Despues se descarga su modelo, {modelo}, de {del_modelo} GB." if pesos else ""),
            "  The AI needs Ollama: it's free, and it is what runs the AI model on your PC. It installs for your\n"
            "  user only, without administrator rights" + (f", and takes about {ocupa} GB" if tamano else "") + "."
            + (f" Then its model, {modelo}, is downloaded ({del_modelo} GB)." if pesos else ""),
            "  Per a la IA cal Ollama: és gratuït i és el que mou el model d'IA al teu PC. S'instal·la al teu\n"
            "  usuari, sense permisos d'administrador" + (f", i ocupa uns {ocupa} GB" if tamano else "") + "."
            + (f" Després es baixa el seu model, {modelo}, de {del_modelo} GB." if pesos else "")))
    if preguntar_antes and not preguntar(t("Instalo Ollama ahora?", "Install Ollama now?", "Instal·lo Ollama ara?"),
                                         True, sin_consola=False):
        print(t("  No lo instalo. Alreaidy funciona igual con mapa_archivo y buscar_en_archivo (sin IA); para la IA,\n"
                f"  escribe cuando quieras: {OTRA_VEZ}",
                "  Not installing it. Alreaidy still works with mapa_archivo and buscar_en_archivo (without AI); for\n"
                f"  the AI, type whenever you want: {OTRA_VEZ}",
                "  No l'instal·lo. Alreaidy funciona igual amb mapa_archivo i buscar_en_archivo (sense IA); per a la\n"
                f"  IA, escriu quan vulguis: {OTRA_VEZ}"))
        return False
    destino = os.path.join(tempfile.gettempdir(), "OllamaSetup-alreaidy.exe")
    try:
        if tamano and shutil.disk_usage(tempfile.gettempdir()).free < tamano * 3:
            libres = analizar_grafica._gb(tamano * 3 / 2**30)
            raise RuntimeError(t(f"no hay sitio en el disco: hacen falta unos {libres} GB libres",
                                 f"not enough disk space: about {libres} GB free are needed",
                                 f"no hi ha lloc al disc: calen uns {libres} GB lliures"))
        print(t("  Descargando el instalador de Ollama ...", "  Downloading the Ollama installer ...",
                "  Baixant l'instal·lador d'Ollama ..."))
        _descargar_archivo(OLLAMA_INSTALADOR, destino)
        print(t("  Instalando Ollama (un par de minutos) ...", "  Installing Ollama (a couple of minutes) ...",
                "  Instal·lant Ollama (un parell de minuts) ..."))
        codigo = subprocess.run([destino, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], timeout=1800).returncode
    except Exception as e:
        print(t(f"  No se ha podido instalar Ollama ({e}). Instalalo desde {descarga} y escribe: {OTRA_VEZ}",
                f"  Couldn't install Ollama ({e}). Install it from {descarga} and type: {OTRA_VEZ}",
                f"  No s'ha pogut instal·lar Ollama ({e}). Instal·la'l des de {descarga} i escriu: {OTRA_VEZ}"))
        return False
    finally:
        try:
            os.remove(destino)
        except OSError:
            pass
    if codigo != 0 or ollama_local.ejecutable() is None:
        print(t(f"  El instalador de Ollama no ha acabado bien (codigo {codigo}). Instalalo desde {descarga} "
                f"y escribe: {OTRA_VEZ}",
                f"  The Ollama installer didn't finish properly (code {codigo}). Install it from {descarga} "
                f"and type: {OTRA_VEZ}",
                f"  L'instal·lador d'Ollama no ha acabat bé (codi {codigo}). Instal·la'l des de {descarga} "
                f"i escriu: {OTRA_VEZ}"))
        return False
    print(t("  Ollama instalado.", "  Ollama installed.", "  Ollama instal·lat."))
    return True


def ollama(recomendado: dict, ya_elegido: bool = False) -> None:
    """Paso 2. ya_elegido: en el aviso de la grafica ha elegido la IA, sabiendo lo que se descarga."""
    paso(2, t("Ollama y su modelo", "Ollama and its model", "Ollama i el seu model"))
    base = analizar_grafica.OLLAMA
    eleccion = analizar_grafica.leer_seccion(analizar_grafica.ruta_config()).get("modelo")
    elegido = str(eleccion if eleccion not in (None, "", "auto") else recomendado["modelo"])
    if elegido == analizar_grafica.SIN_IA:
        con_ia = f"{NOMBRE} {idioma.orden('modelo')} {analizar_grafica.MODELO_IA}"
        print(t("  Sin IA: tu grafica no llega al minimo, asi que no instalo Ollama ni descargo el modelo (unos 7 GB\n"
                "  menos). Alreaidy funciona con mapa_archivo y buscar_en_archivo. Si quieres la IA igualmente (ira\n"
                f"  lenta), escribe '{con_ia}' en una ventana nueva.",
                "  No AI: your graphics card doesn't reach the minimum, so I'm not installing Ollama or downloading\n"
                "  the model (about 7 GB saved). Alreaidy works with mapa_archivo and buscar_en_archivo. If you want\n"
                f"  the AI anyway (it will be slow), type '{con_ia}' in a new window.",
                "  Sense IA: la teva gràfica no arriba al mínim, així que no instal·lo Ollama ni baixo el model (uns\n"
                "  7 GB menys). Alreaidy funciona amb mapa_archivo i buscar_en_archivo. Si vols la IA igualment\n"
                f"  (anirà lenta), escriu '{con_ia}' en una finestra nova."))
        return
    modelo = ollama_local.nombre_completo(elegido)
    if (ollama_local.ejecutable() is None and not ollama_local.abierto(base)
            and not instalar_ollama(modelo, preguntar_antes=not ya_elegido)):
        return
    if not ollama_local.abrir(base):
        print(t(f"  Ollama no ha arrancado en 30 s: abrelo desde el menu Inicio y escribe: {OTRA_VEZ}",
                f"  Ollama didn't start within 30 s: open it from the Start menu and type: {OTRA_VEZ}",
                f"  Ollama no ha arrencat en 30 s: obre'l des del menú Inici i escriu: {OTRA_VEZ}"))
        return
    if modelo in ollama_local.modelos(base):
        print(t(f"  Ollama abierto y {modelo} ya descargado.", f"  Ollama is open and {modelo} is already downloaded.",
                f"  Ollama obert i {modelo} ja baixat."))
        return
    descargar_modelo(base, modelo)


def descargar_modelo(base: str, modelo: str) -> bool:
    """Descarga un modelo con Ollama ya abierto, ensenando el avance. True si queda descargado."""
    print(t(f"  Descargando {modelo}: solo la primera vez, tarda unos minutos ...",
            f"  Downloading {modelo}: only the first time, it takes a few minutes ...",
            f"  Baixant {modelo}: només la primera vegada, triga uns minuts ..."))
    ultimo = None
    try:
        for estado, porcentaje in ollama_local.descargar(base, modelo):
            texto = _porcentaje(porcentaje) if porcentaje is not None else estado
            if texto != ultimo:
                print(f"\r  {texto:<40}", end="", flush=True)
                ultimo = texto
        print("\r  " + t(f"{modelo} descargado.", f"{modelo} downloaded.", f"{modelo} baixat.") + " " * 30)
        return True
    except Exception as e:
        print(t(f"\n  No se ha podido descargar ({e}). Alreaidy lo intentara solo la proxima vez que lo use tu agente.",
                f"\n  Couldn't download it ({e}). Alreaidy will try again by itself the next time your agent uses it.",
                f"\n  No s'ha pogut baixar ({e}). Alreaidy ho tornarà a provar sol la pròxima vegada que el faci "
                "servir el teu agent."))
        return False


def preguntar(texto: str, defecto: bool, sin_consola=None) -> bool:
    """Si o no; defecto es lo que vale si se pulsa Enter. Sin nadie delante (sin consola) vale sin_consola
    (si no se dice, el defecto), salvo con ALREAIDY_SI=1, que es si."""
    if os.environ.get("ALREAIDY_SI") == "1":
        return True
    nadie = defecto if sin_consola is None else sin_consola
    if not sys.stdin or not sys.stdin.isatty():
        return nadie
    opciones = t("S/n", "Y/n", "S/n") if defecto else t("s/N", "y/N", "s/N")
    try:
        respuesta = input(f"  {texto} ({opciones}) ").strip().lower()
    except EOFError:  # en Windows, la entrada vacia (NUL) dice ser una consola: se nota aqui
        return nadie
    return defecto if not respuesta else idioma.es_si(respuesta)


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


def _mcp_claude(claude: str, *args):
    return subprocess.run([claude, "mcp", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def _sin_claude() -> str:
    return t("  No tienes Claude Code (o no encuentro el comando claude).",
             "  You don't have Claude Code (or I can't find the claude command).",
             "  No tens Claude Code (o no trobo l'ordre claude).")


def _sin_codex() -> str:
    return t("  No tienes Codex (o no lo encuentro).", "  You don't have Codex (or I can't find it).",
             "  No tens Codex (o no el trobo).")


def _de_otra_copia(otra: str) -> str:
    return t(f"  El registrado es el de otra copia de Alreaidy ({otra}): no lo toco.",
             f"  The registered one belongs to another copy of Alreaidy ({otra}): leaving it alone.",
             f"  El registrat és el d'una altra còpia d'Alreaidy ({otra}): no el toco.")


def _ya_registrado() -> str:
    return t(f"  Ya estaba registrado como '{NOMBRE}'.", f"  Already registered as '{NOMBRE}'.",
             f"  Ja estava registrat com a '{NOMBRE}'.")


def _no_estaba_activo() -> str:
    return t("  No estaba activo.", "  It wasn't enabled.", "  No estava activat.")


def _lo_cambio(agente: str, otra: str) -> str:
    """La pregunta de si se cambia el Alreaidy que tiene un agente, que es el de otra carpeta, por este."""
    return t(f"Ya tienes '{NOMBRE}' en {agente}, desde {otra}. Lo cambio a {PAQUETE}?",
             f"You already have '{NOMBRE}' in {agente}, from {otra}. Switch it to {PAQUETE}?",
             f"Ja tens '{NOMBRE}' a {agente}, des de {otra}. El canvio a {PAQUETE}?")


def _lo_dejo(agente: str, otra: str) -> str:
    return t(f"  Lo dejo como estaba: {agente} sigue usando el de {otra}.",
             f"  Leaving it as it was: {agente} keeps using the one in {otra}.",
             f"  Ho deixo com estava: {agente} continua fent servir el de {otra}.")


def claude_code(titulo: bool = True):
    """True si queda registrado, False si no se ha podido y None si no tienes Claude Code. Sin titulo, para el
    comando alreaidy (activar)."""
    if titulo:
        paso(3, t("Registro en Claude Code, para todos tus proyectos", "Registering in Claude Code, for all your projects",
                  "Registre a Claude Code, per a tots els teus projectes"))
    orden = [PYTHON, SERVIDOR]
    a_mano = f'claude mcp add {NOMBRE} --scope user -- "{PYTHON}" "{SERVIDOR}"'
    claude = _claude()
    if not claude:
        print(_sin_claude() + t(" Si lo instalas, escribe despues:", " If you install it, then type:",
                                " Si l'instal·les, escriu després:") + f"\n    {OTRA_VEZ}")
        return None
    ejecutar = lambda *args: _mcp_claude(claude, *args)
    actual = ejecutar("get", NOMBRE)
    if actual.returncode == 0 and _registrado_igual(actual.stdout, orden):
        print(_ya_registrado())
    else:
        if actual.returncode == 0:  # registrado desde otra carpeta o con otro Python
            otra = _otra_instalacion(_campo(actual.stdout, "Args"))
            if otra and not preguntar(_lo_cambio("Claude Code", otra), False):
                print(_lo_dejo("Claude Code", otra))
                return True
            ejecutar("remove", NOMBRE, "--scope", "user")
        r = ejecutar("add", NOMBRE, "--scope", "user", "--", *orden)
        if r.returncode != 0:
            error = (r.stderr or r.stdout).strip()[:300]
            print(t(f"  No se ha podido registrar: {error}\n  Prueba a mano:\n    {a_mano}",
                    f"  Couldn't register it: {error}\n  Try it by hand:\n    {a_mano}",
                    f"  No s'ha pogut registrar: {error}\n  Prova-ho a mà:\n    {a_mano}"))
            return False
        print(t(f"  Registrado como '{NOMBRE}'.", f"  Registered as '{NOMBRE}'.", f"  Registrat com a '{NOMBRE}'."))
    return True


def quitar_de_claude_code(solo_esta: bool = False):
    """Quita Alreaidy de Claude Code (alreaidy desactivar y desinstalar). True si queda quitado (o no
    estaba), False si no se ha podido y None si no tienes Claude Code. Con solo_esta (desinstalar), si el
    registrado es otra copia de Alreaidy que sigue existiendo, no lo toca."""
    claude = _claude()
    if not claude:
        print(_sin_claude())
        return None
    actual = _mcp_claude(claude, "get", NOMBRE)
    if actual.returncode != 0:
        print(_no_estaba_activo())
        return True
    otra = _otra_instalacion(_campo(actual.stdout, "Args")) if solo_esta else None
    if otra:
        print(_de_otra_copia(otra))
        return True
    r = _mcp_claude(claude, "remove", NOMBRE, "--scope", "user")
    if r.returncode != 0:
        error, a_mano = (r.stderr or r.stdout).strip()[:300], f"claude mcp remove {NOMBRE} --scope user"
        print(t(f"  No se ha podido quitar: {error}\n  Prueba a mano:\n    {a_mano}",
                f"  Couldn't remove it: {error}\n  Try it by hand:\n    {a_mano}",
                f"  No s'ha pogut treure: {error}\n  Prova-ho a mà:\n    {a_mano}"))
        return False
    if solo_esta:
        print(t("  Quitado.", "  Removed.", "  Tret."))
    else:
        print(t("  Quitado: tus agentes ya no lo ven (tus ajustes y el modelo se quedan).",
                "  Removed: your agents no longer see it (your settings and the model stay).",
                "  Tret: els teus agents ja no el veuen (els teus ajustos i el model es queden)."))
    return True


def _texto_toml(valor: str) -> str:
    """Una cadena de TOML: literal ('...', sin escapes), para que las barras de las rutas de Windows se
    queden tal cual; si lleva una comilla simple, normal y con sus escapes (los de JSON valen)."""
    return f"'{valor}'" if "'" not in valor and "\n" not in valor else json.dumps(valor)


def bloque_codex(activo: bool = True) -> list:
    desactivar, activar = f"{NOMBRE} {idioma.orden('desactivar')}", f"{NOMBRE} {idioma.orden('activar')}"
    return [
        INICIO_CODEX,
        f"[mcp_servers.{NOMBRE}]",
        f"command = {_texto_toml(PYTHON)}",
        f"args = [{_texto_toml(SERVIDOR)}]",
        "startup_timeout_sec = 60",
        f"tool_timeout_sec = {CODEX_ESPERA_SEG}   "
        + t("# preguntar_a_archivo tarda minutos con archivos grandes",
            "# preguntar_a_archivo takes minutes with big files",
            "# preguntar_a_archivo triga minuts amb arxius grans"),
    ] + ([] if activo else ["enabled = false   "
                            + t(f"# desactivado con '{desactivar}'; '{activar}' lo vuelve a poner",
                                f"# disabled with '{desactivar}'; '{activar}' turns it back on",
                                f"# desactivat amb '{desactivar}'; '{activar}' el torna a posar")]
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
        paso(4, t("Registro en Codex, para todos tus proyectos", "Registering in Codex, for all your projects",
                  "Registre a Codex, per a tots els teus projectes"))
    carpeta = _carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        print(_sin_codex() + (t(f" Si lo instalas, escribe despues: {OTRA_VEZ}", f" If you install it, then type: {OTRA_VEZ}",
                                f" Si l'instal·les, escriu després: {OTRA_VEZ}") if activo else ""))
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
        print(t(f"  Tu {ruta} ya tiene un error ({error}), asi que no lo toco. Arreglalo y escribe "
                f"{OTRA_VEZ}, o anade esto al final a mano:\n{a_mano}",
                f"  Your {ruta} already has an error ({error}), so I'm not touching it. Fix it and type "
                f"{OTRA_VEZ}, or add this at the end by hand:\n{a_mano}",
                f"  El teu {ruta} ja té un error ({error}), així que no el toco. Arregla'l i escriu "
                f"{OTRA_VEZ}, o afegeix això al final a mà:\n{a_mano}"))
        return False
    if not activo and not (_servidor_en_codex(antes) or
                           re.search(rf"^\s*\[\s*mcp_servers\s*\.\s*[\"']?{NOMBRE}[\"']?\s*\]", antes, re.M)):
        print(_no_estaba_activo())
        return True
    nuevo = config_codex(antes, activo)
    if nuevo == antes:
        print(_ya_registrado() if activo else
              t("  Ya estaba desactivado.", "  It was already disabled.", "  Ja estava desactivat."))
        return True
    otra = _otra_instalacion(_servidor_en_codex(antes))
    if activo and otra and not preguntar(_lo_cambio("Codex", otra), False):
        print(_lo_dejo("Codex", otra))
        return True
    error = _error_toml(nuevo)
    if error:
        print(t(f"  No he podido registrarlo sin estropear {ruta} ({error}). Anade esto al final a mano:\n{a_mano}",
                f"  I couldn't register it without breaking {ruta} ({error}). Add this at the end by hand:\n{a_mano}",
                f"  No he pogut registrar-lo sense espatllar {ruta} ({error}). Afegeix això al final a mà:\n{a_mano}"))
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
    minutos = CODEX_ESPERA_SEG // 60
    if activo:
        print(t(f"  Registrado como '{NOMBRE}' en {ruta}, con hasta {minutos} minutos por respuesta.",
                f"  Registered as '{NOMBRE}' in {ruta}, with up to {minutos} minutes per answer.",
                f"  Registrat com a '{NOMBRE}' a {ruta}, amb fins a {minutos} minuts per resposta."))
    else:
        print(t(f"  Desactivado (enabled = false en {ruta}): Codex ya no lo ve; tus ajustes y el modelo se quedan.",
                f"  Disabled (enabled = false in {ruta}): Codex no longer sees it; your settings and the model stay.",
                f"  Desactivat (enabled = false a {ruta}): Codex ja no el veu; els teus ajustos i el model es queden."))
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
    """Crea <nombre>.cmd en carpeta_bin(): lanza este paquete con este Python. Devuelve la carpeta.
    Su texto no se traduce: un .cmd no es Unicode, y 'rem Alreaidy:' es la marca de los de Alreaidy."""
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


def _ruta_entera(a_mano: str) -> str:
    return t(f" Puedes usarlo igual escribiendo la ruta entera:\n    {a_mano}",
             f" You can still use it by typing the full path:\n    {a_mano}",
             f" La pots fer servir igualment escrivint la ruta sencera:\n    {a_mano}")


def comando() -> bool:
    """El comando alreaidy en el PATH de tu usuario. True si queda puesto (o ya lo estaba)."""
    paso(5, t(f"El comando {NOMBRE}: el estado, cambiar ajustes o desinstalarlo",
              f"The {NOMBRE} command: status, settings and uninstalling",
              f"L'ordre {NOMBRE}: l'estat, canviar ajustos o desinstal·lar-lo"))
    if _python_de_la_tienda():
        print(t("  Tu Python es el de la Microsoft Store, que no deja poner comandos en el PATH. Usalo asi:",
                "  Your Python is the Microsoft Store one, which can't add commands to the PATH. Use Alreaidy like this:",
                "  El teu Python és el de la Microsoft Store, que no deixa posar ordres al PATH. Fes servir Alreaidy així:")
              + "\n    py -m alreaidy        " + t("(o: python -m alreaidy)", "(or: python -m alreaidy)",
                                                   "(o: python -m alreaidy)"))
        return True
    try:
        carpeta = escribir_comando()
    except (OSError, UnicodeEncodeError) as e:
        print(t(f"  No he podido crear el comando ({e}). Usalo asi:", f"  I couldn't create the command ({e}). "
                "Use Alreaidy like this:", f"  No he pogut crear l'ordre ({e}). Fes servir Alreaidy així:")
              + "\n    py -m alreaidy")
        return False
    if os.name != "nt":
        print(t(f"  Lo tienes en {carpeta}: anade esa carpeta a tu PATH para usarlo.",
                f"  It's in {carpeta}: add that folder to your PATH to use it.",
                f"  La tens a {carpeta}: afegeix aquesta carpeta al teu PATH per fer-la servir."))
        return True
    a_mano = os.path.join(carpeta, f"{NOMBRE}.cmd")
    try:
        path, tipo = _leer_path_usuario()
    except OSError as e:
        print(t(f"  No he podido leer tu PATH ({e}).", f"  I couldn't read your PATH ({e}).",
                f"  No he pogut llegir el teu PATH ({e}).") + _ruta_entera(a_mano))
        return False
    otra = _otro_comando(path, carpeta)
    if otra and not preguntar(t(f"El comando {NOMBRE} es ahora el de {otra}. Lo cambio al de {carpeta}?",
                                f"The {NOMBRE} command is now the one in {otra}. Switch it to the one in {carpeta}?",
                                f"L'ordre {NOMBRE} ara és la de {otra}. La canvio a la de {carpeta}?"), False):
        print(t(f"  Lo dejo como estaba: {NOMBRE} sigue siendo el de {otra}.",
                f"  Leaving it as it was: {NOMBRE} is still the one in {otra}.",
                f"  Ho deixo com estava: {NOMBRE} continua sent la de {otra}."))
        return True
    nuevo = path_con(path, carpeta, quitar=otra)
    if nuevo == path:
        print(t(f"  Ya estaba: escribe {NOMBRE} en una ventana de cmd o PowerShell.",
                f"  Already there: type {NOMBRE} in a cmd or PowerShell window.",
                f"  Ja hi era: escriu {NOMBRE} en una finestra de cmd o PowerShell."))
        return True
    try:
        _guardar_path_usuario(nuevo, tipo)
    except OSError as e:
        print(t(f"  No he podido ponerlo en tu PATH ({e}).", f"  I couldn't add it to your PATH ({e}).",
                f"  No he pogut posar-la al teu PATH ({e}).") + _ruta_entera(a_mano))
        return False
    print(t(f"  Listo: en una ventana nueva de cmd o PowerShell, escribe {NOMBRE} (en la terminal de VS Code, "
            "cierra y vuelve a abrir VS Code antes).",
            f"  Done: in a new cmd or PowerShell window, type {NOMBRE} (for the VS Code terminal, close and reopen "
            "VS Code first).",
            f"  Fet: en una finestra nova de cmd o PowerShell, escriu {NOMBRE} (al terminal de VS Code, tanca i "
            "torna a obrir VS Code abans)."))
    return True


# ---------------------------------------------------------------- desinstalar (alreaidy desinstalar)

def quitar_comando():
    """Borra el comando de esta copia y, si en su carpeta no queda el de otra, la quita del PATH de tu
    usuario. True si queda quitado (o no estaba)."""
    carpeta = carpeta_bin()
    archivo = os.path.join(carpeta, f"{NOMBRE}.cmd")
    if os.path.isfile(archivo) and not comando_de_esta_copia():
        print(t(f"  El que hay es el de otra copia de Alreaidy ({archivo}): no lo toco.",
                f"  The one there belongs to another copy of Alreaidy ({archivo}): leaving it alone.",
                f"  La que hi ha és la d'una altra còpia d'Alreaidy ({archivo}): no la toco."))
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
        print(t(f"  No he podido quitarlo ({e}): borra {archivo} y quita {carpeta} de tu PATH (Variables de entorno).",
                f"  I couldn't remove it ({e}): delete {archivo} and remove {carpeta} from your PATH "
                "(Environment Variables).",
                f"  No l'he pogut treure ({e}): esborra {archivo} i treu {carpeta} del teu PATH (Variables d'entorn)."))
        return False
    if estaba:
        print(t(f"  Quitado: '{NOMBRE}' ya no existe en las ventanas que abras.",
                f"  Removed: '{NOMBRE}' no longer exists in the windows you open.",
                f"  Tret: '{NOMBRE}' ja no existeix a les finestres que obris."))
    else:
        print(t("  No estaba.", "  It wasn't there.", "  No hi era."))
    return True


def quitar_lo_instalado() -> bool:
    """Al cancelar en el aviso de la grafica: quita lo de esta copia, como 'desinstalar' pero sin el modelo ni
    Ollama, que no los ha instalado (la IA aun no se habia tocado). True si queda todo quitado."""
    resultados = []
    for titulo, quitar in (("Claude Code", lambda: quitar_de_claude_code(solo_esta=True)), ("Codex", quitar_de_codex),
                           (t(f"El comando {NOMBRE}", f"The {NOMBRE} command", f"L'ordre {NOMBRE}"), quitar_comando),
                           (t("Los ajustes", "The settings", "Els ajustos"), quitar_ajustes),
                           (t("El paquete", "The package", "El paquet"), quitar_paquete)):
        # el paquete, lo ultimo: este programa es parte de el
        print(f"{titulo}:")
        resultados.append(quitar())
    return False not in resultados


def quitar_ajustes() -> bool:
    """Borra los ajustes de Alreaidy en este PC (%LOCALAPPDATA%\\Alreaidy), solo sus archivos. Si queda el
    comando de otra copia, los deja: los comparten. Los de un clon van en su carpeta y no se tocan."""
    if analizar_grafica.carpeta_propia(AQUI):
        print(t(f"  Estan en la carpeta de esta copia ({AQUI}): no los toco.",
                f"  They are in this copy's folder ({AQUI}): leaving them alone.",
                f"  Són a la carpeta d'aquesta còpia ({AQUI}): no els toco."))
        return True
    carpeta = analizar_grafica.carpeta_datos()
    ruta = os.path.join(carpeta, "alreaidy.yaml")  # solo este: un proyecto.yaml es la ficha de alguien
    if os.path.isdir(carpeta_bin()):
        print(t("  Los usa otra copia de Alreaidy: no los toco.", "  Another copy of Alreaidy uses them: leaving them alone.",
                "  Els fa servir una altra còpia d'Alreaidy: no els toco."))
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
        print(t(f"  No he podido borrarlos ({e}): borra a mano {ruta}", f"  I couldn't delete them ({e}): delete {ruta} "
                "by hand", f"  No els he pogut esborrar ({e}): esborra a mà {ruta}"))
        return False
    print(t("  Borrados.", "  Deleted.", "  Esborrats.") if habia else
          t("  No habia.", "  There were none.", "  No n'hi havia."))
    return True


def quitar_paquete() -> bool:
    """Quita el paquete con pip. Un clon (con carpeta propia) no se toca: es la copia de alguien."""
    if analizar_grafica.carpeta_propia(AQUI):
        print(t(f"  Esta copia tiene su propia carpeta ({AQUI}): no la borro. Si ya no la quieres, borrala tu.",
                f"  This copy has its own folder ({AQUI}): I'm not deleting it. If you don't want it anymore, delete "
                "it yourself.",
                f"  Aquesta còpia té la seva pròpia carpeta ({AQUI}): no l'esborro. Si ja no la vols, esborra-la tu."))
        return True
    try:  # desde otra carpeta: con -m, Python buscaria antes los modulos en la que este la terminal
        r = subprocess.run([PYTHON, "-m", "pip", "uninstall", "-y", "alreaidy"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300, cwd=tempfile.gettempdir())
        fallo = "" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-300:] or t(
            f"codigo {r.returncode}", f"code {r.returncode}", f"codi {r.returncode}")
    except (OSError, subprocess.SubprocessError) as e:
        fallo = str(e)
    if fallo:
        a_mano = f"{PYTHON_A_MANO} -m pip uninstall alreaidy"
        print(t(f"  No he podido quitarlo con pip ({fallo}). Quitalo con lo que lo instalaste; por ejemplo:\n    {a_mano}",
                f"  I couldn't remove it with pip ({fallo}). Remove it with whatever you installed it with; for "
                f"example:\n    {a_mano}",
                f"  No l'he pogut treure amb pip ({fallo}). Treu-lo amb el que el vas instal·lar; per exemple:\n"
                f"    {a_mano}"))
        return False
    print(t("  Quitado. Los paquetes que pip instalo con el (mcp y los suyos) se quedan: otros programas pueden usarlos.",
            "  Removed. The packages pip installed with it (mcp and its dependencies) stay: other programs may use "
            "them.",
            "  Tret. Els paquets que pip va instal·lar amb ell (mcp i els seus) es queden: altres programes els poden "
            "fer servir."))
    return True


def quitar_de_codex():
    """Quita Alreaidy del config.toml de Codex (desinstalar). True si queda quitado (o no estaba), False si
    no se ha podido y None si no tienes Codex. Si el registrado es otra copia que sigue existiendo, no lo toca."""
    carpeta = _carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        print(_sin_codex())
        return None
    ruta = os.path.join(carpeta, "config.toml")
    try:
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            antes = f.read()
    except FileNotFoundError:
        antes = ""
    nuevo = config_codex_sin(antes)
    if nuevo == antes or not antes.strip():
        print(t("  No estaba.", "  It wasn't there.", "  No hi era."))
        return True
    otra = _otra_instalacion(_servidor_en_codex(antes))
    if otra:
        print(_de_otra_copia(otra))
        return True
    error = _error_toml(nuevo)
    if error:
        print(t(f"  No he podido quitarlo sin estropear {ruta} ({error}): borra a mano el bloque que empieza por\n"
                f"    {INICIO_CODEX}",
                f"  I couldn't remove it without breaking {ruta} ({error}): delete by hand the block that starts with\n"
                f"    {INICIO_CODEX}",
                f"  No l'he pogut treure sense espatllar {ruta} ({error}): esborra a mà el bloc que comença per\n"
                f"    {INICIO_CODEX}"))
        return False
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8", newline="") as f:
        f.write(nuevo)
    os.replace(temporal, ruta)
    print(t(f"  Quitado de {ruta}.", f"  Removed from {ruta}.", f"  Tret de {ruta}."))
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
    a_mano = t("quitalo desde Configuracion > Aplicaciones", "remove it from Settings > Apps",
               "treu-lo des de Configuració > Aplicacions")
    if not os.path.isfile(desinstalador):
        print(t("  No encuentro su desinstalador: ", "  I can't find its uninstaller: ",
                "  No trobo el seu desinstal·lador: ") + a_mano + ".")
        return False
    for proceso in ("ollama app.exe", "ollama.exe"):
        subprocess.run(["taskkill", "/F", "/IM", proceso], capture_output=True)
    try:
        subprocess.run([desinstalador, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        print(t(f"  No se ha podido desinstalar ({e}): ", f"  Couldn't uninstall it ({e}): ",
                f"  No s'ha pogut desinstal·lar ({e}): ") + a_mano + ".")
        return False
    if ollama_local.ejecutable():
        print(t("  No ha acabado bien: ", "  It didn't finish properly: ", "  No ha acabat bé: ") + a_mano + ".")
        return False
    print(t("  Ollama desinstalado. Si tenia otros modelos, siguen en %USERPROFILE%\\.ollama: borra esa carpeta "
            "si quieres el espacio.",
            "  Ollama uninstalled. If it had other models, they are still in %USERPROFILE%\\.ollama: delete that "
            "folder if you want the space back.",
            "  Ollama desinstal·lat. Si tenia altres models, continuen a %USERPROFILE%\\.ollama: esborra aquesta "
            "carpeta si vols recuperar l'espai."))
    return True


def prueba() -> bool:
    paso(6, t("Prueba: el servidor arranca y responde", "Test: the server starts and answers",
              "Prova: el servidor arrenca i respon"))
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
                    raise RuntimeError(p.stderr.read().decode("utf-8", "replace").strip()[-500:]
                                       or t("se ha cerrado", "it closed", "s'ha tancat"))
                respuesta = json.loads(linea)
                if respuesta.get("id") == mensaje["id"]:
                    return respuesta
        pedir({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                          "clientInfo": {"name": "instalar", "version": "1"}}})
        pedir({"method": "notifications/initialized"})
        herramientas = [h["name"] for h in pedir({"id": 2, "method": "tools/list"})["result"]["tools"]]
        lista = ", ".join(herramientas)
        print(t(f"  Responde, con {len(herramientas)} herramientas: {lista}",
                f"  It answers, with {len(herramientas)} tools: {lista}",
                f"  Respon, amb {len(herramientas)} eines: {lista}"))
        return True
    except Exception as e:
        print(t(f"  No responde: {e}", f"  It doesn't answer: {e}", f"  No respon: {e}"))
        return False
    finally:
        reloj.cancel()
        if p.poll() is None:
            p.stdin.close()
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()


def _algo_por_hacer() -> str:
    return t("\nHa quedado algo por hacer: mira los mensajes de arriba.", "\nSomething is left to do: see the messages above.",
             "\nHa quedat alguna cosa per fer: mira els missatges de dalt.")


def main(sin_preguntar: bool = False) -> int:
    """'alreaidy instalar'. Con sin_preguntar ('alreaidy instalar si'), responde que si a todo. Devuelve 0 si
    ha quedado todo hecho."""
    if sin_preguntar:
        os.environ["ALREAIDY_SI"] = "1"
    print(t(f"Alreaidy {__version__}: instalacion\n"
            "  1. Mira tu grafica y te dice si es compatible con la IA (si no, te avisa y eliges)\n"
            "  2. Si lo es, instala Ollama si no lo tienes (te pregunta antes) y descarga el modelo de IA\n"
            "  3. Lo activa en Claude Code y en Codex (en los que tengas)\n"
            f"  4. Te deja el comando {NOMBRE}, para ver el estado, cambiar el modelo o desinstalarlo\n"
            "  5. Comprueba que funciona",
            f"Alreaidy {__version__}: installation\n"
            "  1. Checks your graphics card and tells you if it can run the AI (if not, it warns you and you choose)\n"
            "  2. If it can, installs Ollama if you don't have it (it asks first) and downloads the AI model\n"
            "  3. Enables it in Claude Code and in Codex (whichever you have)\n"
            f"  4. Leaves you the {NOMBRE} command, to see the status, change the model or uninstall it\n"
            "  5. Checks that it works",
            f"Alreaidy {__version__}: instal·lació\n"
            "  1. Mira la teva gràfica i et diu si és compatible amb la IA (si no, t'avisa i tries)\n"
            "  2. Si ho és, instal·la Ollama si no el tens (et pregunta abans) i baixa el model d'IA\n"
            "  3. L'activa a Claude Code i a Codex (als que tinguis)\n"
            f"  4. Et deixa l'ordre {NOMBRE}, per veure l'estat, canviar el model o desinstal·lar-lo\n"
            "  5. Comprova que funciona"))
    if importlib.util.find_spec("mcp") is None:
        que = f'-e "{AQUI}"' if analizar_grafica.carpeta_propia(AQUI) else "alreaidy"
        print(t("\nA este Python le falta el paquete mcp. Instala Alreaidy con pip y vuelve a probar:",
                "\nThis Python is missing the mcp package. Install Alreaidy with pip and try again:",
                "\nA aquest Python li falta el paquet mcp. Instal·la Alreaidy amb pip i torna-ho a provar:")
              + f"\n  {PYTHON_A_MANO} -m pip install {que}")
        return 1
    if not preguntar(t("Seguimos?", "Shall we go on?", "Continuem?"), True):
        print(t("Cancelado: no se ha tocado nada.", "Cancelled: nothing has been touched.", "Cancel·lat: no s'ha tocat res."))
        return 1
    recomendado = grafica()
    eleccion = aviso_grafica(recomendado)
    if eleccion == "cancelar":
        print(t("\nCancelado. Quito lo que se ha instalado:", "\nCancelled. Removing what was installed:",
                "\nCancel·lat. Trec el que s'ha instal·lat:"))
        if quitar_lo_instalado():
            print(t("\nAlreaidy quitado de este PC.", "\nAlreaidy removed from this PC.", "\nAlreaidy tret d'aquest PC."))
        else:
            print(t("\nHa quedado algo por quitar: mira los mensajes de arriba.",
                    "\nSomething is left to remove: see the messages above.",
                    "\nHa quedat alguna cosa per treure: mira els missatges de dalt."))
        return 1
    ollama(recomendado, ya_elegido=eleccion == "ia")
    en_claude, en_codex = claude_code(), codex()
    con_comando = comando()
    funciona = prueba()
    agentes = [nombre for nombre, hecho in (("Claude Code", en_claude), ("Codex", en_codex)) if hecho]
    if funciona and agentes and con_comando and False not in (en_claude, en_codex):
        print(t(f"\nListo. Abre una conversacion nueva en {' o en '.join(agentes)}: ya puede usar Alreaidy "
                "cuando le haga falta.",
                f"\nDone. Open a new conversation in {' or in '.join(agentes)}: it can now use Alreaidy whenever it "
                "needs to.",
                f"\nFet. Obre una conversa nova a {' o a '.join(agentes)}: ja pot fer servir Alreaidy quan li calgui."))
        print(t(f"Para ver el estado, cambiar el modelo o desinstalarlo: {NOMBRE} (en una ventana nueva).",
                f"To see the status, change the model or uninstall it: {NOMBRE} (in a new window).",
                f"Per veure l'estat, canviar el model o desinstal·lar-lo: {NOMBRE} (en una finestra nova)."))
        if not analizar_grafica.carpeta_propia(AQUI):  # un clon se actualiza con git
            print(t("Para actualizarlo: ", "To update it: ", "Per actualitzar-lo: ") + "py -m pip install -U alreaidy")
        return 0
    if not agentes and en_claude is None and en_codex is None:
        print(t(f"\nNo he encontrado ni Claude Code ni Codex: instala uno y escribe despues: {OTRA_VEZ}",
                f"\nI found neither Claude Code nor Codex: install one and then type: {OTRA_VEZ}",
                f"\nNo he trobat ni Claude Code ni Codex: instal·la'n un i després escriu: {OTRA_VEZ}"))
    print(_algo_por_hacer())
    return 1
