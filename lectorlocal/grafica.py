"""Analiza la tarjeta grafica y deja en proyecto.yaml (seccion 'lector') el modelo y
los ajustes con los que LectorLocal no llena la grafica: siempre con margen para
Windows, VS Code y el navegador, para que todo siga fluido mientras trabajas.

    .venv\\Scripts\\python.exe -m lectorlocal.grafica      (en la carpeta de LectorLocal)

No hace falta ejecutarlo a mano: lo hace el instalador y, despues, el servidor, que lo
repite solo si no hay recomendacion o si la grafica ha cambiado (otro PC).
Reconoce graficas NVIDIA, AMD e Intel (estas dos, sin probar). La IA necesita una dedicada de
6 GB o mas (recomendado 8 GB); con menos, integrada o ninguna, LectorLocal funciona sin IA.
Los ajustes van en lector.yaml (se crea solo; donde, en ruta_config), o en proyecto.yaml si la
carpeta de LectorLocal tiene ficha de Agentic OS. No toca tu eleccion: si pones un modelo en vez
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

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # la carpeta de LectorLocal (la del paquete)
# 127.0.0.1 y no localhost: en Windows, localhost prueba antes IPv6 (::1), donde Ollama no escucha, y cada
# llamada esperaba 2 s a que fallara (medido el 29-11-2026).
OLLAMA = os.environ.get("LECTOR_OLLAMA", "http://127.0.0.1:11434").rstrip("/")


def carpeta_propia(carpeta: str = AQUI) -> bool:
    """Si la carpeta es solo de LectorLocal (un clon o un zip descomprimido): tiene su pyproject.toml. Con pip
    no lo es: el paquete va a site-packages, con todos los demas paquetes de Python del usuario, y ahi
    LectorLocal no guarda ni borra nada. Ante la duda, no es suya."""
    try:
        with open(os.path.join(carpeta, "pyproject.toml"), encoding="utf-8") as f:
            return re.search(r'^name = "lectorlocal"\s*$', f.read(), re.M) is not None
    except (OSError, ValueError):
        return False


def carpeta_datos() -> str:
    """La carpeta de LectorLocal en el PC de cada uno, fuera del paquete: %LOCALAPPDATA%\\LectorLocal."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "LectorLocal")


def ruta_config(carpeta: str = AQUI) -> str:
    """Donde van los ajustes. Instalado con pip, en lector.yaml de carpeta_datos(): sobrevive a actualizar el
    paquete. En una copia con carpeta propia, en ella: en la ficha del proyecto (proyecto.yaml) si la hay
    (Agentic OS), para gestionarlos alli, y si no en su lector.yaml. El archivo se crea solo."""
    if not carpeta_propia(carpeta):
        return os.path.join(carpeta_datos(), "lector.yaml")
    ficha = os.path.join(carpeta, "proyecto.yaml")
    return ficha if os.path.isfile(ficha) else os.path.join(carpeta, "lector.yaml")


# Modelos para leer codigo, de mas a menos capaz: (nombre en Ollama, GB de pesos en
# Q4 como los da Ollama, KB de cache por token). La cache sale de la arquitectura de
# cada uno: 2 x capas x cabezas KV x 128 x 2 bytes (f16). Se pueden elegir a mano
# (modelo: en lector.yaml); el recomendado es siempre MODELO_IA.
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
SIN_IA = "ninguno"     # modelo: ninguno = LectorLocal sin IA (solo mapa_archivo y buscar_en_archivo)
CAPAS_IA = 28          # capas del 7b: Ollama pone en la grafica las que se le dicen (num_gpu) y el resto en el procesador
FIJO_CAPAS_GB = 0.8    # medido: lo que ocupa el 7b en la grafica aparte de sus capas...
GB_POR_CAPA = 0.15     # ... y cada capa (7 capas, 1,8 GB; 14, 2,8; 21, 3,7; 28, 4,8)
# Cuantas veces mas tarda la IA segun sus capas en la grafica. Medido el 30-11-2026 (comparar_modelos.py, ya sin
# los 2 s que perdia cada llamada con localhost): 21 capas 97 s, 14 122 s, 7 151 s y 0 (solo procesador) 708 s,
# frente a 76 s con las 28.
LENTITUD = {28: 1.0, 21: 1.28, 14: 1.6, 7: 2.0, 0: 9.3}
MINIMO_GB = 6.0        # grafica dedicada minima para la IA: con 6 GB caben 24 de 28 capas (un 20 % mas lenta)
RECOMENDADO_GB = 8.0   # con 8 GB cabe entera
VENTANA = 8192         # tokens por llamada: los bloques de LectorLocal caben de sobra (con 4096 se ahorra 0,1 GB)
FIJO_GB = 0.4          # lo que usa Ollama ademas de pesos y cache; medido con NVIDIA (7b 4,8-5,2 GB; 3b 2,4; 1.5b 1,5)
RESERVA_MIN_GB = 1.5   # para Windows, VS Code y el navegador, aunque ahora no usen la grafica

INICIO = "# >>> LectorLocal: el modelo de IA. El servidor lo lee en cada llamada: lo que cambies vale desde la siguiente."
FIN = "# <<< LectorLocal"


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
    sin_probar = (" Sin probar: LectorLocal se ha medido con graficas NVIDIA; con AMD e Intel, Ollama usa Vulkan "
                  "y deberia ir, pero nadie lo ha comprobado aun.") if tipo in ("amd", "intel") else ""
    if tipo not in DEDICADAS or total < MINIMO_GB - 0.25:  # 0,25 de margen: una de "6 GB" a veces dice 5,9
        porque = {"integrada": "este PC solo tiene la grafica integrada del procesador",
                  "ninguna": "este PC no tiene tarjeta grafica"}.get(
                      tipo, "este PC no tiene una grafica dedicada NVIDIA, AMD o Intel")
        if tipo in DEDICADAS:
            porque = f"la grafica de este PC tiene {_gb(total)} GB"
        return {"modelo": SIN_IA, "nivel": "sin_ia", "num_ctx": VENTANA, "capas_grafica": 0, "uso_estimado_gb": 0.0,
                "instalado": instalado,
                "motivo": f"No compatible con la IA: {porque}, y la IA necesita una grafica dedicada de "
                          f"{_gb(MINIMO_GB)} GB o mas (recomendado {_gb(RECOMENDADO_GB)} GB). LectorLocal funciona sin "
                          "ella: mapa_archivo y buscar_en_archivo van igual de rapido." + sin_probar}
    pesos, kb = next((p, k) for nombre, p, k in MODELOS if nombre == MODELO_IA)
    presupuesto, entero = total - RESERVA_MIN_GB, uso_gb(pesos, kb)
    if presupuesto >= entero:
        capas, uso, nivel = CAPAS_IA, entero, "rapida"
        motivo = (f"Compatible: tu grafica ({_gb(total)} GB) tiene sitio para toda la IA (unos {_gb(uso)} GB) y deja "
                  f"{_gb(RESERVA_MIN_GB)} GB libres para Windows, VS Code y el navegador.")
    else:
        capas = max(0, min(CAPAS_IA - 1, int((presupuesto - FIJO_CAPAS_GB) / GB_POR_CAPA + 1e-9)))
        uso, nivel = FIJO_CAPAS_GB + capas * GB_POR_CAPA, "algo_lenta"
        mas = round((lentitud(capas) - 1) * 10) * 10
        motivo = (f"Compatible, algo mas lenta: con {_gb(total)} GB, dejando {_gb(RESERVA_MIN_GB)} GB libres para "
                  f"Windows, caben {capas} de las {CAPAS_IA} partes de la IA en la grafica y el resto va al "
                  f"procesador (un {mas} % mas lenta, mas o menos). Con {_gb(RECOMENDADO_GB)} GB cabria entera.")
    return {"modelo": MODELO_IA, "nivel": nivel, "num_ctx": VENTANA, "capas_grafica": capas,
            "uso_estimado_gb": round(uso, 1), "instalado": instalado, "motivo": motivo + sin_probar}


def _gb(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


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
    """La seccion 'lector' de proyecto.yaml: claves de primer nivel y, dentro de
    'grafica' y 'recomendado', las suyas. Vacia si no hay archivo o seccion."""
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = f.read().splitlines()
    except OSError:
        return {}
    seccion, sub, dentro = {}, None, False
    for linea in lineas:
        if not dentro:
            dentro = re.match(r"^lector:\s*(?:#.*)?$", linea) is not None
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
    lineas = [
        INICIO,
        "#     'auto' = lo recomendado para tu grafica. LectorLocal rellena 'grafica' y 'recomendado'.",
        "lector:",
        f"  modelo: {elegido('modelo'):<22} # auto, ninguno (sin IA) o un modelo de Ollama, p. ej. \"qwen2.5-coder:7b\"",
        f"  num_ctx: {elegido('num_ctx'):<21} # auto, o la ventana en tokens (p. ej. 8192)",
        "  grafica:                       # la escribe LectorLocal",
        f"    nombre: {_yaml(grafica['nombre'])}",
        f"    vram_gb: {grafica['vram_gb']:.1f}",
        f"    en_uso_gb: {grafica['en_uso_gb']:.1f}",
        f"    analizada: {_yaml(grafica.get('analizada') or datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))}",
        "  recomendado:                   # la escribe LectorLocal",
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
    """Reescribe solo la seccion 'lector' del archivo; el resto queda tal cual. Si el archivo
    no existe (lector.yaml, sin Agentic OS), lo crea."""
    if not os.path.isfile(ruta):
        cabecera = ("# Ajustes de LectorLocal. Se crean solos al instalar y se rehacen si cambias de grafica:\n"
                    "# no hace falta tocarlos. Para fijar otro modelo, cambia 'auto' por su nombre.\n")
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
    elif any(re.match(r"^lector:\s*(?:#.*)?$", l) for l in lineas):  # escrita a mano, sin las marcas
        a = next(i for i, l in enumerate(lineas) if re.match(r"^lector:\s*(?:#.*)?$", l))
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
    """Cambia lo elegido a mano en la seccion lector (p. ej. modelo="ninguno") sin tocar el analisis de la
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
        en_uso = (f"en uso ahora: {_gb(grafica['en_uso_gb'])} GB" if grafica.get("medido", True)
                  else "lo que esta en uso no se puede medir")
        print(f"Grafica: {grafica['nombre']}" + (f" ({_gb(grafica['vram_gb'])} GB; {en_uso})" if grafica["vram_gb"] else ""))
        print(recomendado["motivo"])
        if recomendado["modelo"] != SIN_IA:
            print(f"IA: {recomendado['modelo']}, {recomendado['capas_grafica']} de {CAPAS_IA} partes en la grafica"
                  + ("" if recomendado["instalado"] else " (aun no esta descargado: se descarga al instalar)"))
            print(f"Aviso: mientras la IA trabaja, y hasta 5 minutos despues, ocupa unos "
                  f"{_gb(recomendado['uso_estimado_gb'])} GB de la grafica. No conviene usarla mientras juegas o haces "
                  "tareas pesadas con la grafica: las dos cosas irian mas lentas.")
        if guardar:
            eleccion = leer_seccion(ruta)
            print(f"Guardado en {ruta} (seccion lector). Con 'auto' se usa lo recomendado; "
                  f"ahora: modelo={eleccion.get('modelo', 'auto')}, num_ctx={eleccion.get('num_ctx', 'auto')}.")
    return grafica, recomendado


if __name__ == "__main__":
    analizar()
