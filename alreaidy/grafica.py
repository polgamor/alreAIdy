"""Analiza la tarjeta grafica y deja en proyecto.yaml (seccion 'alreaidy') el modelo y
los ajustes con los que Alreaidy no llena la grafica: siempre con margen para
Windows, VS Code y el navegador, para que todo siga fluido mientras trabajas.

    py -m alreaidy.grafica

No hace falta ejecutarlo a mano: lo hace 'alreaidy instalar' y, despues, el servidor, que lo
repite solo si no hay recomendacion o si la grafica ha cambiado (otro PC).
Reconoce graficas NVIDIA, AMD e Intel (estas dos, sin probar). La IA necesita una dedicada de
6 GB o mas (recomendado 8 GB); con menos, integrada o ninguna, Alreaidy funciona sin IA.
Los ajustes van en alreaidy.yaml (se crea solo; donde, en ruta_config), o en proyecto.yaml si la
carpeta de Alreaidy tiene ficha de Agentic OS. No toca tu eleccion: si pones un modelo en vez
de 'auto', se respeta.
Solo usa la biblioteca estandar de Python.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import urllib.request

from . import idioma
from .idioma import t

AQUI =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # la carpeta de Alreaidy (la del paquete)
# 127.0.0.1 y no localhost: en Windows, localhost prueba antes IPv6 (::1), donde Ollama no escucha, y cada
# llamada esperaba 2 s a que fallara (medido el 29-11-2026).
OLLAMA = os.environ.get("ALREAIDY_OLLAMA", "http://127.0.0.1:11434").rstrip("/")


def carpeta_propia(carpeta: str = AQUI) -> bool:
    """Si la carpeta es solo de Alreaidy (un clon o un zip descomprimido): tiene su pyproject.toml. Con pip
    no lo es: el paquete va a site-packages, con todos los demas paquetes de Python del usuario, y ahi
    Alreaidy no guarda ni borra nada. Ante la duda, no es suya."""
    try:
        with open(os.path.join(carpeta, "pyproject.toml"), encoding="utf-8") as f:
            return re.search(r'^name = "alreaidy"\s*$', f.read(), re.M) is not None
    except (OSError, ValueError):
        return False


def carpeta_datos() -> str:
    """La carpeta de Alreaidy en el PC de cada uno, fuera del paquete: %LOCALAPPDATA%\\Alreaidy."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "Alreaidy")


def ruta_config(carpeta: str = AQUI) -> str:
    """Donde van los ajustes. Instalado con pip, en alreaidy.yaml de carpeta_datos(): sobrevive a actualizar el
    paquete. En una copia con carpeta propia, en ella: en la ficha del proyecto (proyecto.yaml) si la hay
    (Agentic OS), para gestionarlos alli, y si no en su alreaidy.yaml. El archivo se crea solo."""
    if not carpeta_propia(carpeta):
        return os.path.join(carpeta_datos(), "alreaidy.yaml")
    ficha = os.path.join(carpeta, "proyecto.yaml")
    return ficha if os.path.isfile(ficha) else os.path.join(carpeta, "alreaidy.yaml")


# Modelos para leer codigo, de mas a menos capaz: (nombre en Ollama, GB de pesos en
# Q4 como los da Ollama, KB de cache por token). La cache sale de la arquitectura de
# cada uno: 2 x capas x cabezas KV x 128 x 2 bytes (f16). Se pueden elegir a mano
# (modelo: en alreaidy.yaml); el recomendado es siempre MODELO_IA.
MODELOS = [
    ("qwen2.5-coder:32b", 20.0, 256),
    ("qwen2.5-coder:14b", 9.0, 192),
    ("qwen2.5-coder:7b", 4.7, 56),
    ("qwen2.5-coder:3b", 1.9, 36),
    ("qwen2.5-coder:1.5b", 1.0, 28),
]
# El modelo de la IA. Medido el 29-11-2026 (pruebas\comparar_modelos.py): el 7b responde bien y los pequenos
# (3b, 1.5b) no sirven para preguntar_a_archivo. Repartido entre grafica y procesador responde igual, solo mas
# despacio: por eso es siempre el 7b, con todas las capas que quepan en la grafica dejando la reserva.
MODELO_IA = "qwen2.5-coder:7b"
SIN_IA = "ninguno"     # modelo: ninguno = Alreaidy sin IA (solo mapa_archivo y buscar_en_archivo)
CAPAS_IA = 28          # capas del 7b: Ollama pone en la grafica las que se le dicen (num_gpu) y el resto en el procesador
FIJO_CAPAS_GB = 0.8    # medido: lo que ocupa el 7b en la grafica aparte de sus capas...
GB_POR_CAPA = 0.15     # ... y cada capa (7 capas, 1,8 GB; 14, 2,8; 21, 3,7; 28, 4,8)
# Cuantas veces mas tarda la IA segun sus capas en la grafica. Medido el 30-11-2026 (comparar_modelos.py, ya sin
# los 2 s que perdia cada llamada con localhost): 21 capas 97 s, 14 122 s, 7 151 s y 0 (solo procesador) 708 s,
# frente a 76 s con las 28.
LENTITUD = {28: 1.0, 21: 1.28, 14: 1.6, 7: 2.0, 0: 9.3}
MINIMO_GB = 6.0        # grafica dedicada minima para la IA: con 6 GB caben 24 de 28 capas (un 20 % mas lenta)
RECOMENDADO_GB = 8.0   # con 8 GB cabe entera
VENTANA = 8192         # tokens por llamada: los bloques de Alreaidy caben de sobra (con 4096 se ahorra 0,1 GB)
FIJO_GB = 0.4          # lo que usa Ollama ademas de pesos y cache; medido con NVIDIA (7b 4,8-5,2 GB; 3b 2,4; 1.5b 1,5)
RESERVA_MIN_GB = 1.5   # para Windows, VS Code y el navegador, aunque ahora no usen la grafica

INICIO = "# >>> Alreaidy: el modelo de IA. El servidor lo lee en cada llamada: lo que cambies vale desde la siguiente."
FIN = "# <<< Alreaidy"


# ---------------------------------------------------------------- la grafica

def _vram_de_ollama() -> float:
    """GB que ocupa ya un modelo cargado en Ollama: no cuentan como 'en uso'."""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/ps", timeout=3) as r:
            return sum(m.get("size_vram", 0) for m in json.loads(r.read()).get("models", [])) / 2**30
    except Exception:
        return 0.0


# Las que Ollama puede usar: NVIDIA con CUDA; AMD e Intel con Vulkan, que Ollama trae activado
# en Windows (y algunas AMD, ademas, con ROCm). Las integradas usan la memoria del PC y Ollama
# avisa de que con Vulkan pueden ir inestables: con ellas la IA va por la CPU.
DEDICADAS = ("nvidia", "amd", "intel")
FABRICANTES = {"10de": "nvidia", "1002": "amd", "8086": "intel"}  # el VEN_ de Windows
# Por el nombre, porque Windows no dice si una grafica es integrada. AMD: las RX y las PRO W son
# dedicadas; las integradas se llaman "Radeon Graphics", "Radeon 780M", "RX Vega 10"... Intel:
# las Arc con modelo (A770, B580) o Pro son dedicadas; "Arc Graphics" y "Arc 140V" son integradas.
_AMD_DEDICADA = re.compile(r"\bRX\s?\d|\bPRO\s?WX?\s?\d|Radeon\s?VII|FirePro|Instinct", re.I)
_INTEL_DEDICADA = re.compile(r"\bArc\b.*\b(?:[AB]\d{3}|Pro)\b", re.I)


def _memoria_registro() -> dict:
    """La memoria dedicada de cada grafica segun el registro de Windows: {nombre: bytes}. Es la
    buena: Win32_VideoController la da en 32 bits y no pasa de 4 GB."""
    import winreg
    clase = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    memoria = {}
    try:
        raiz = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, clase)
    except OSError:
        return memoria
    with raiz:
        for i in range(1000):
            try:
                sub = winreg.EnumKey(raiz, i)
            except OSError:
                break
            if not sub.isdigit():  # 'Configuration', 'Properties': no son graficas
                continue
            try:
                with winreg.OpenKey(raiz, sub) as clave:
                    nombre = winreg.QueryValueEx(clave, "DriverDesc")[0]
                    valor = None
                    for campo in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                        try:
                            valor = winreg.QueryValueEx(clave, campo)[0]
                            break
                        except OSError:
                            pass
            except OSError:
                continue
            if isinstance(valor, bytes):  # algunos drivers la guardan como bytes
                valor = int.from_bytes(valor[:8], "little")
            if isinstance(valor, int) and valor > 0:
                memoria[nombre] = max(memoria.get(nombre, 0), valor)
    return memoria


def _adaptadores_windows() -> list:
    """Las graficas que hay ahora en el PC, con su fabricante y su memoria dedicada en bytes (la
    del registro; si no esta, la de Windows). Las virtuales (escritorio remoto...) no cuentan."""
    orden = "Get-CimInstance Win32_VideoController | Select-Object Name,PNPDeviceID,AdapterRAM | ConvertTo-Json -Compress"
    try:
        salida = subprocess.run(["powershell", "-NoProfile", "-Command", orden], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=30).stdout
        datos = json.loads(salida) if salida.strip() else []
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    try:
        registro = _memoria_registro()
    except Exception:  # sin permiso para leer el registro: queda la de Windows
        registro = {}
    adaptadores = []
    for dato in [datos] if isinstance(datos, dict) else datos:
        nombre, pnp = str(dato.get("Name") or "").strip(), str(dato.get("PNPDeviceID") or "")
        if not nombre or not pnp.upper().startswith("PCI\\"):
            continue
        ven = re.search(r"VEN_([0-9A-F]{4})", pnp, re.I)
        adaptadores.append({"nombre": nombre, "fabricante": FABRICANTES.get(ven.group(1).lower(), "") if ven else "",
                            "bytes": registro.get(nombre) or int(dato.get("AdapterRAM") or 0)})
    return adaptadores


def _es_dedicada(fabricante: str, nombre: str) -> bool:
    if fabricante == "nvidia":
        return True
    if fabricante == "amd":
        return _AMD_DEDICADA.search(nombre) is not None
    if fabricante == "intel":
        return _INTEL_DEDICADA.search(nombre) is not None
    return False


def elegir_grafica(adaptadores: list) -> dict:
    """De las graficas del PC, la dedicada con mas memoria. Sin dedicada, 'integrada' si hay una
    integrada (la IA ira por la CPU). Lo que ya esta en uso no se puede medir: queda en 0 y la
    reserva minima hace de margen."""
    dedicadas = [a for a in adaptadores if _es_dedicada(a["fabricante"], a["nombre"])]
    if dedicadas:
        elegida = max(dedicadas, key=lambda a: a["bytes"])
        return {"nombre": elegida["nombre"], "vram_gb": elegida["bytes"] / 2**30, "en_uso_gb": 0.0,
                "tipo": elegida["fabricante"], "medido": False}
    nombres = ", ".join(a["nombre"] for a in adaptadores)
    integrada = any(a["fabricante"] in ("amd", "intel") for a in adaptadores)
    return {"nombre": nombres or "ninguna", "vram_gb": 0.0, "en_uso_gb": 0.0,
            "tipo": "integrada" if integrada else ("otra" if nombres else "ninguna"), "medido": False}


def detectar_grafica() -> dict:
    """La grafica dedicada con mas memoria. NVIDIA, con nvidia-smi, que dice tambien lo que esta
    en uso. AMD, Intel (y NVIDIA si falta nvidia-smi), con lo que dice Windows."""
    smi = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
    try:
        salida = subprocess.run(
            [smi, "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15).stdout
        gpus = [{"nombre": n.strip(), "vram_gb": int(t) / 1024, "en_uso_gb": int(u) / 1024}
                for n, t, u in (f.split(",") for f in salida.strip().splitlines() if f.count(",") == 2)]
    except (OSError, ValueError, subprocess.SubprocessError):
        gpus = []
    if gpus:
        grafica = max(gpus, key=lambda g: g["vram_gb"])
        grafica["en_uso_gb"] = max(0.0, grafica["en_uso_gb"] - _vram_de_ollama())
        grafica["tipo"] = "nvidia"
        return grafica
    if os.name == "nt":
        return elegir_grafica(_adaptadores_windows())
    return {"nombre": "ninguna", "vram_gb": 0.0, "en_uso_gb": 0.0, "tipo": "ninguna"}


def modelos_instalados() -> set:
    """Los modelos que tiene Ollama, preguntandole a el o, si esta cerrado, en su carpeta."""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=3) as r:
            return {m["name"] for m in json.loads(r.read()).get("models", [])}
    except Exception:
        pass
    base = os.environ.get("OLLAMA_MODELS") or os.path.join(os.path.expanduser("~"), ".ollama", "models")
    biblioteca = os.path.join(base, "manifests", "registry.ollama.ai", "library")
    instalados = set()
    if os.path.isdir(biblioteca):
        for nombre in os.listdir(biblioteca):
            carpeta = os.path.join(biblioteca, nombre)
            if os.path.isdir(carpeta):
                instalados |= {f"{nombre}:{etiqueta}" for etiqueta in os.listdir(carpeta)}
    return instalados


# ---------------------------------------------------------------- la recomendacion

def uso_gb(pesos_gb: float, kb_por_token: int, ventana: int = VENTANA) -> float:
    """Memoria de grafica que ocupa un modelo entero: pesos + cache + lo fijo. Ollama atiende las llamadas
    de una en una (OLLAMA_NUM_PARALLEL=1, por defecto), asi que la cache es la de una sola."""
    return pesos_gb * 1e9 / 2**30 + kb_por_token * ventana / 2**20 + FIJO_GB


def lentitud(capas: int) -> float:
    """Cuantas veces mas tarda la IA con esas capas en la grafica que con todas (medido; entre medias, la recta)."""
    puntos = sorted(LENTITUD.items())
    for (a, va), (b, vb) in zip(puntos, puntos[1:]):
        if a <= capas <= b:
            return va + (vb - va) * (capas - a) / (b - a)
    return 1.0


def recomendar(grafica: dict, instalados: set) -> dict:
    """La IA es siempre el 7b. Lo que cambia es donde va:
      - grafica dedicada de 8 GB o mas: entera en la grafica ('rapida');
      - de 6 a 8 GB: las capas que quepan dejando 1,5 GB libres, y el resto en el procesador ('algo_lenta');
      - menos de 6 GB, integrada o ninguna: sin IA ('sin_ia'). Se puede elegir el 7b a mano: ira lenta.
    Lo que la grafica tiene en uso al analizar no cuenta: suele ser pasajero, y la reserva ya deja sitio
    para Windows, VS Code y el navegador."""
    total, tipo = grafica["vram_gb"], grafica["tipo"]
    instalado = MODELO_IA in instalados
    sin_probar = t(" Sin probar: Alreaidy se ha medido con graficas NVIDIA; con AMD e Intel, Ollama usa Vulkan "
                   "y deberia ir, pero nadie lo ha comprobado aun.",
                   " Untested: Alreaidy has been measured on NVIDIA graphics cards; with AMD and Intel, Ollama uses "
                   "Vulkan and should work, but nobody has checked yet.",
                   " Sense provar: Alreaidy s'ha mesurat amb gràfiques NVIDIA; amb AMD i Intel, Ollama fa servir "
                   "Vulkan i hauria de funcionar, però encara no ho ha comprovat ningú.") if tipo in ("amd", "intel") else ""
    if tipo not in DEDICADAS or total < MINIMO_GB - 0.25:  # 0,25 de margen: una de "6 GB" a veces dice 5,9
        porque = {"integrada": t("este PC solo tiene la grafica integrada del procesador",
                                 "this PC only has the graphics built into its processor",
                                 "aquest PC només té la gràfica integrada del processador"),
                  "ninguna": t("este PC no tiene tarjeta grafica", "this PC has no graphics card",
                               "aquest PC no té targeta gràfica")}.get(
                      tipo, t("este PC no tiene una grafica dedicada NVIDIA, AMD o Intel",
                              "this PC has no dedicated NVIDIA, AMD or Intel graphics card",
                              "aquest PC no té cap gràfica dedicada NVIDIA, AMD o Intel"))
        if tipo in DEDICADAS:
            porque = t(f"la grafica de este PC tiene {_gb(total)} GB", f"this PC's graphics card has {_gb(total)} GB",
                       f"la gràfica d'aquest PC té {_gb(total)} GB")
        return {"modelo": SIN_IA, "nivel": "sin_ia", "num_ctx": VENTANA, "capas_grafica": 0, "uso_estimado_gb": 0.0,
                "instalado": instalado,
                "motivo": t(f"No compatible con la IA: {porque}, y la IA necesita una grafica dedicada de "
                            f"{_gb(MINIMO_GB)} GB o mas (recomendado {_gb(RECOMENDADO_GB)} GB). Alreaidy funciona sin "
                            "ella: mapa_archivo y buscar_en_archivo van igual de rapido.",
                            f"Not compatible with the AI: {porque}, and the AI needs a dedicated graphics card with "
                            f"{_gb(MINIMO_GB)} GB or more ({_gb(RECOMENDADO_GB)} GB recommended). Alreaidy works "
                            "without it: mapa_archivo and buscar_en_archivo are just as fast.",
                            f"No compatible amb la IA: {porque}, i la IA necessita una gràfica dedicada de "
                            f"{_gb(MINIMO_GB)} GB o més (recomanat {_gb(RECOMENDADO_GB)} GB). Alreaidy funciona "
                            "sense: mapa_archivo i buscar_en_archivo van igual de ràpid.") + sin_probar}
    pesos, kb = next((p, k) for nombre, p, k in MODELOS if nombre == MODELO_IA)
    presupuesto, entero = total - RESERVA_MIN_GB, uso_gb(pesos, kb)
    if presupuesto >= entero:
        capas, uso, nivel = CAPAS_IA, entero, "rapida"
        motivo = t(f"Compatible: tu grafica ({_gb(total)} GB) tiene sitio para toda la IA (unos {_gb(uso)} GB) y "
                   f"deja {_gb(RESERVA_MIN_GB)} GB libres para Windows, VS Code y el navegador.",
                   f"Compatible: your graphics card ({_gb(total)} GB) has room for the whole AI (about {_gb(uso)} GB) "
                   f"and leaves {_gb(RESERVA_MIN_GB)} GB free for Windows, VS Code and your browser.",
                   f"Compatible: la teva gràfica ({_gb(total)} GB) té lloc per a tota la IA (uns {_gb(uso)} GB) i "
                   f"deixa {_gb(RESERVA_MIN_GB)} GB lliures per a Windows, VS Code i el navegador.")
    else:
        capas = max(0, min(CAPAS_IA - 1, int((presupuesto - FIJO_CAPAS_GB) / GB_POR_CAPA + 1e-9)))
        uso, nivel = FIJO_CAPAS_GB + capas * GB_POR_CAPA, "algo_lenta"
        mas = round((lentitud(capas) - 1) * 10) * 10
        motivo = t(f"Compatible, algo mas lenta: con {_gb(total)} GB, dejando {_gb(RESERVA_MIN_GB)} GB libres para "
                   f"Windows, caben {capas} de las {CAPAS_IA} partes de la IA en la grafica y el resto va al "
                   f"procesador (un {mas} % mas lenta, mas o menos). Con {_gb(RECOMENDADO_GB)} GB cabria entera.",
                   f"Compatible, somewhat slower: with {_gb(total)} GB, leaving {_gb(RESERVA_MIN_GB)} GB free for "
                   f"Windows, {capas} of the AI's {CAPAS_IA} parts fit on the graphics card and the rest runs on the "
                   f"processor (roughly {mas}% slower). With {_gb(RECOMENDADO_GB)} GB it would fit entirely.",
                   f"Compatible, una mica més lenta: amb {_gb(total)} GB, deixant {_gb(RESERVA_MIN_GB)} GB lliures per "
                   f"a Windows, hi caben {capas} de les {CAPAS_IA} parts de la IA a la gràfica i la resta va al "
                   f"processador (un {mas} % més lenta, més o menys). Amb {_gb(RECOMENDADO_GB)} GB hi cabria sencera.")
    return {"modelo": MODELO_IA, "nivel": nivel, "num_ctx": VENTANA, "capas_grafica": capas,
            "uso_estimado_gb": round(uso, 1), "instalado": instalado, "motivo": motivo + sin_probar}


def _gb(valor: float) -> str:
    return idioma.gb(valor)


def nombre_grafica(nombre) -> str:
    """El nombre de la grafica para ensenarlo: 'ninguna' (lo que se guarda sin grafica) en el idioma de la persona."""
    return t("ninguna", "none", "cap") if nombre == "ninguna" else str(nombre)


def nivel(recomendado: dict) -> str:
    """Si la grafica es compatible con la IA, en pocas palabras y en minusculas: para 'alreaidy' (el estado)."""
    return {"rapida": t("compatible", "compatible", "compatible"),
            "algo_lenta": t("compatible, algo mas lenta", "compatible, somewhat slower", "compatible, una mica més lenta"),
            "sin_ia": t("no compatible con la IA", "not compatible with the AI", "no compatible amb la IA")}.get(
                str(recomendado.get("nivel", "")), "?")


# ---------------------------------------------------------------- proyecto.yaml

def _valor(texto: str):
    texto = texto.strip()
    if texto.startswith('"'):
        fin = texto.find('"', 1)
        return texto[1:fin] if fin > 0 else texto[1:]
    texto = "" if texto.startswith("#") else re.sub(r"\s+#.*$", "", texto).strip()
    if texto.lower() in ("true", "false"):
        return texto.lower() == "true"
    for tipo in (int, float):
        try:
            return tipo(texto)
        except ValueError:
            pass
    return texto


def leer_seccion(ruta: str) -> dict:
    """La seccion 'alreaidy' de proyecto.yaml: claves de primer nivel y, dentro de
    'grafica' y 'recomendado', las suyas. Vacia si no hay archivo o seccion."""
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        return {}
    seccion, sub, dentro = {}, None, False
    for linea in lineas:
        if not dentro:
            dentro = re.match(r"^alreaidy:\s*(?:#.*)?$", linea) is not None
            continue
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        if not linea[0].isspace():
            break  # empieza otra seccion
        m = re.match(r"^(\s+)([a-z_]+):\s*(.*)$", linea)
        if not m:
            continue
        sangria, clave, valor = len(m.group(1).expandtabs(2)), m.group(2), _valor(m.group(3))
        if sangria <= 2:
            if clave in ("grafica", "recomendado"):
                sub = seccion[clave] = {}
            else:
                seccion[clave], sub = valor, None
        elif sub is not None:
            sub[clave] = valor
    return seccion


def _yaml(valor) -> str:
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, (int, float)):
        return str(valor)
    if valor == "auto":
        return "auto"
    return '"' + str(valor).replace('"', "'") + '"'


def _bloque(eleccion: dict, grafica: dict, recomendado: dict) -> list:
    elegido = lambda clave: _yaml(eleccion.get(clave, "auto") if eleccion.get(clave) not in (None, "") else "auto")
    la_escribe = t("# la escribe Alreaidy", "# written by Alreaidy", "# l'escriu Alreaidy")
    lineas = [
        INICIO,  # siempre igual, en cualquier idioma: es la marca con la que se encuentra la seccion
        t("#     'auto' = lo recomendado para tu grafica. Alreaidy rellena 'grafica' y 'recomendado'.",
          "#     'auto' = what is recommended for your graphics card. Alreaidy fills in 'grafica' and 'recomendado'.",
          "#     'auto' = el que es recomana per a la teva gràfica. Alreaidy omple 'grafica' i 'recomendado'."),
        "alreaidy:",
        f"  modelo: {elegido('modelo'):<22} "
        + t('# auto, ninguno (sin IA) o un modelo de Ollama, p. ej. "qwen2.5-coder:7b"',
            '# auto, ninguno (no AI) or an Ollama model, e.g. "qwen2.5-coder:7b"',
            '# auto, ninguno (sense IA) o un model d\'Ollama, p. ex. "qwen2.5-coder:7b"'),
        f"  num_ctx: {elegido('num_ctx'):<21} "
        + t("# auto, o la ventana en tokens (p. ej. 8192)", "# auto, or the context window in tokens (e.g. 8192)",
            "# auto, o la finestra en tokens (p. ex. 8192)"),
        "  grafica:                       " + la_escribe,
        f"    nombre: {_yaml(grafica['nombre'])}",
        f"    vram_gb: {grafica['vram_gb']:.1f}",
        f"    en_uso_gb: {grafica['en_uso_gb']:.1f}",
        f"    analizada: {_yaml(grafica.get('analizada') or datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))}",
        "  recomendado:                   " + la_escribe,
    ]
    lineas += [f"    {clave}: {_yaml(valor)}" for clave, valor in recomendado.items()]
    return lineas + [FIN]


def grafica_cambiada(guardada: dict, actual: dict) -> bool:
    """Otra grafica (otro PC, o una nueva): hay que volver a recomendar."""
    if not guardada:
        return True
    try:
        memoria = abs(float(guardada.get("vram_gb", 0)) - actual["vram_gb"]) > 0.25
    except (TypeError, ValueError):
        memoria = True
    return str(guardada.get("nombre", "")) != actual["nombre"] or memoria


def guardar_seccion(ruta: str, eleccion: dict, grafica: dict, recomendado: dict) -> None:
    """Reescribe solo la seccion 'alreaidy' del archivo; el resto queda tal cual. Si el archivo
    no existe (alreaidy.yaml, sin Agentic OS), lo crea."""
    if not os.path.isfile(ruta):
        cabecera = t("# Ajustes de Alreaidy. Se crean solos al instalar y se rehacen si cambias de grafica:\n"
                     "# no hace falta tocarlos. Para fijar otro modelo, cambia 'auto' por su nombre.\n",
                     "# Alreaidy settings. They are created on install and redone if you change graphics card:\n"
                     "# no need to touch them. To pin another model, replace 'auto' with its name.\n",
                     "# Ajustos d'Alreaidy. Es creen sols en instal·lar i es refan si canvies de gràfica:\n"
                     "# no cal tocar-los. Per fixar un altre model, canvia 'auto' pel seu nom.\n")
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        with open(ruta, "w", encoding="utf-8", newline="") as f:
            f.write(cabecera)
    with open(ruta, encoding="utf-8", newline="") as f:
        texto = f.read()
    salto = "\r\n" if "\r\n" in texto else "\n"
    lineas = texto.split(salto)
    nuevo = _bloque(eleccion, grafica, recomendado)
    if INICIO in lineas and FIN in lineas:
        a, b = lineas.index(INICIO), lineas.index(FIN)
        lineas[a : b + 1] = nuevo
    elif any(re.match(r"^alreaidy:\s*(?:#.*)?$", l) for l in lineas):  # escrita a mano, sin las marcas
        a = next(i for i, l in enumerate(lineas) if re.match(r"^alreaidy:\s*(?:#.*)?$", l))
        b = a + 1
        while b < len(lineas) and (not lineas[b].strip() or lineas[b][0].isspace() or lineas[b].startswith("#")):
            b += 1
        lineas[a:b] = nuevo
    else:
        while lineas and lineas[-1] == "":
            lineas.pop()
        lineas += [""] + nuevo + [""]
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8", newline="") as f:
        f.write(salto.join(lineas))
    os.replace(temporal, ruta)  # de golpe: el servidor nunca lee un archivo a medias


def elegir(ruta: str, **cambios) -> dict:
    """Cambia lo elegido a mano en la seccion alreaidy (p. ej. modelo="ninguno") sin tocar el analisis de la
    grafica ni la recomendacion; si aun no hay analisis, lo hace antes. Devuelve la seccion como queda."""
    seccion = leer_seccion(ruta)
    if not isinstance(seccion.get("grafica"), dict) or not isinstance(seccion.get("recomendado"), dict):
        analizar(guardar=True, mostrar=False, ruta=ruta)
        seccion = leer_seccion(ruta)
    eleccion = {clave: valor for clave, valor in seccion.items() if not isinstance(valor, dict)}
    eleccion.update(cambios)
    guardar_seccion(ruta, eleccion, seccion["grafica"], seccion["recomendado"])
    return leer_seccion(ruta)


# ---------------------------------------------------------------- todo junto

def analizar(guardar: bool = True, mostrar: bool = True, ruta: str = None, grafica: dict = None):
    ruta = ruta or ruta_config()
    grafica = grafica or detectar_grafica()
    recomendado = recomendar(grafica, modelos_instalados())
    if guardar:
        guardar_seccion(ruta, leer_seccion(ruta), grafica, recomendado)
    if mostrar:
        en_uso_gb = _gb(grafica["en_uso_gb"])
        en_uso = (t(f"en uso ahora: {en_uso_gb} GB", f"in use now: {en_uso_gb} GB", f"en ús ara: {en_uso_gb} GB")
                  if grafica.get("medido", True) else
                  t("lo que esta en uso no se puede medir", "how much is in use can't be measured",
                    "no es pot mesurar quant n'hi ha en ús"))
        print(t("Grafica: ", "Graphics card: ", "Gràfica: ") + nombre_grafica(grafica["nombre"])
              + (f" ({_gb(grafica['vram_gb'])} GB; {en_uso})" if grafica["vram_gb"] else ""))
        print(recomendado["motivo"])
        if recomendado["modelo"] != SIN_IA:
            modelo, capas, uso = recomendado["modelo"], recomendado["capas_grafica"], _gb(recomendado["uso_estimado_gb"])
            print(t(f"IA: {modelo}, {capas} de {CAPAS_IA} partes en la grafica",
                    f"AI: {modelo}, {capas} of {CAPAS_IA} parts on the graphics card",
                    f"IA: {modelo}, {capas} de {CAPAS_IA} parts a la gràfica")
                  + ("" if recomendado["instalado"] else
                     t(" (aun no esta descargado: se descarga al instalar)",
                       " (not downloaded yet: it is downloaded on install)",
                       " (encara no està baixat: es baixa en instal·lar)")))
            print(t(f"Aviso: mientras la IA trabaja, y hasta 5 minutos despues, ocupa unos {uso} GB de la grafica. "
                    "No conviene usarla mientras juegas o haces tareas pesadas con la grafica: las dos cosas irian "
                    "mas lentas.",
                    f"Note: while the AI is working, and for up to 5 minutes afterwards, it takes about {uso} GB of "
                    "the graphics card. Better not to use it while gaming or doing other heavy graphics work: both "
                    "would run slower.",
                    f"Avís: mentre la IA treballa, i fins a 5 minuts després, ocupa uns {uso} GB de la gràfica. No "
                    "convé fer-la servir mentre jugues o fas tasques pesades amb la gràfica: totes dues coses anirien "
                    "més lentes."))
        if guardar:
            eleccion = leer_seccion(ruta)
            ahora = f"modelo={eleccion.get('modelo', 'auto')}, num_ctx={eleccion.get('num_ctx', 'auto')}"
            print(t(f"Guardado en {ruta} (seccion alreaidy). Con 'auto' se usa lo recomendado; ahora: {ahora}.",
                    f"Saved in {ruta} (alreaidy section). With 'auto', the recommended setting is used; now: {ahora}.",
                    f"Desat a {ruta} (secció alreaidy). Amb 'auto' es fa servir el recomanat; ara: {ahora}."))
    return grafica, recomendado


if __name__ == "__main__":
    analizar()
