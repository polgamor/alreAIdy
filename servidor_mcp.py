from mcp.server.mcpserver import MCPServer
import urllib.request
import urllib.error
import bisect
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

mcp = MCPServer("LectorLocal")

URL_OLLAMA = "http://localhost:11434/api/generate"
# El 8B tambien en la lectura. Con el 3B el troceo iba 1,7x mas rapido, pero en
# una prueba real (pregunta de las arrugas, 10 activos correctos) se dejaba la
# mitad: lo que tiene que ser bueno es la lectura, no solo la fusion.
MODELO_MAP = "llama3.1"
MODELO_REDUCE = "llama3.1"
# NUM_CTX 8192 es el techo de una GPU de 8 GB con un modelo 8B Q4: medido, a
# 16384 se parte 16% CPU / 84% GPU y la escritura cae de 53 a 33 tok/s.
NUM_CTX = 8192            # ventana explicita; sin esto Ollama usa 4096
CHARS_POR_BLOQUE = 12000  # ~3500 tokens, holgado dentro de NUM_CTX
MAX_FRASE = 400           # los PDF pegan titulares sin punto: se parten aqui
# Tope de generacion. Escribir es ~50x mas lento que leer, asi que los
# resumenes parciales van cortos: luego se fusionan igual. La respuesta final
# NO puede ir con ese tope o se corta a media frase (paso: se perdia justo el
# riesgo principal de un informe).
NUM_PREDICT_PARCIAL = 120
NUM_PREDICT_SELECCION = 400   # lista de numeros de frase: holgado para no perder ninguno
NUM_PREDICT_FINAL = 1024
# Tope de lo que extraer_evidencias devuelve al orquestador (~21k tokens). Si
# se supera, el filtro es demasiado amplio y se avisa en vez de desbordar. La
# prueba de las arrugas sin modelo devuelve ~66.000 chars: cabe.
MAX_CHARS_EVIDENCIAS = 80000
PARALELO = 4              # bloques a la vez; medido 1,8x frente a secuencial
TIMEOUT = 600

# Cabecera de documento en los volcados: "=== carpeta / archivo.pdf ===".
CABECERA = re.compile(r"(?m)^(===.*===)[ \t]*$")


def _prompt(instruccion: str, texto: str) -> str:
    return (
        f"{texto}\n\n"
        f"---\n"
        f"INSTRUCCION: {instruccion}\n"
        f"Responde de forma concisa y en el idioma que se te pregunte."
    )


def _llamar_ollama(
    prompt: str,
    modelo: str = MODELO_REDUCE,
    final: bool = False,
    num_predict: int = None,
) -> str:
    if num_predict is None:
        num_predict = NUM_PREDICT_FINAL if final else NUM_PREDICT_PARCIAL
    datos = {
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        # temperature 0: con la de por defecto (0,8) la misma frase se marcaba
        # unas veces si y otras no; el resultado cambiaba de una pasada a otra.
        "options": {"num_ctx": NUM_CTX, "num_predict": num_predict, "temperature": 0},
    }
    peticion = urllib.request.Request(
        URL_OLLAMA,
        data=json.dumps(datos).encode("utf-8"),
        method="POST",
    )
    peticion.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT) as respuesta:
            cuerpo = json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"No se pudo hablar con Ollama en {URL_OLLAMA}: {e}. "
            "Comprueba que 'ollama serve' esta corriendo."
        )

    # Cuando el prompt no cabe, llama.cpp descarta la MITAD de la ventana y
    # conserva el final, sin avisar: HTTP 200 y un resumen inventado sobre un
    # texto que nunca vio. Lo detectamos comparando los tokens que dice haber
    # leido con los que cabe esperar por longitud (~3,5 chars por token en
    # texto latino; /6 deja margen de sobra para cualquier tokenizacion).
    leidos = cuerpo.get("prompt_eval_count", 0)
    if leidos < len(prompt) / 6:
        raise RuntimeError(
            f"Ollama trunco el prompt: leyo solo {leidos} tokens de un prompt de "
            f"{len(prompt)} chars con num_ctx={NUM_CTX}. "
            "Baja CHARS_POR_BLOQUE o sube NUM_CTX."
        )
    respuesta = cuerpo["response"].strip()
    # done_reason es "stop" si el modelo termino y "length" si lo cortamos.
    if final and cuerpo.get("done_reason") == "length":
        respuesta += (
            f"\n\n[AVISO: respuesta cortada al llegar a {num_predict} tokens; "
            "puede faltar informacion. Sube NUM_PREDICT_FINAL o pide algo mas concreto.]"
        )
    return respuesta


def _descargar(modelo: str) -> None:
    datos = {"model": modelo, "prompt": "", "keep_alive": 0}
    peticion = urllib.request.Request(
        URL_OLLAMA,
        data=json.dumps(datos).encode("utf-8"),
        method="POST",
    )
    peticion.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(peticion, timeout=30):
            pass
    except urllib.error.URLError:
        pass  # si falla, Ollama acabara reciclandolo por su cuenta


def _documentos(texto: str, nombre: str) -> list:
    partes = CABECERA.split(texto)
    docs = []
    if partes[0].strip():
        docs.append((f"=== {nombre} ===", partes[0]))
    for i in range(1, len(partes), 2):
        docs.append((partes[i].strip(), partes[i + 1] if i + 1 < len(partes) else ""))
    return [(cabecera, contenido) for cabecera, contenido in docs if contenido.strip()]


def _frases(texto: str) -> list:
    frases = []
    for frase in re.split(r"(?<=[.!?])\s+", texto.strip()):
        while len(frase) > MAX_FRASE:
            corte = frase.rfind(" ", 0, MAX_FRASE)
            if corte <= 0:
                corte = MAX_FRASE
            frases.append(frase[:corte])
            frase = frase[corte:].lstrip()
        if frase.strip():
            frases.append(frase.strip())
    return frases


def _bloques(texto: str, nombre: str) -> list:
    bloques = []
    for cabecera, contenido in _documentos(texto, nombre):
        actual, largo = [], 0
        for frase in _frases(contenido):
            if actual and largo + len(frase) + 1 > CHARS_POR_BLOQUE:
                bloques.append((cabecera, actual))
                actual, largo = [], 0
            actual.append(frase)
            largo += len(frase) + 1
        if actual:
            bloques.append((cabecera, actual))
    return bloques


def _texto(bloque: tuple) -> str:
    cabecera, frases = bloque
    return f"{cabecera}\n{' '.join(frases)}"


def _numeros_elegidos(respuesta: str) -> list:
    etiquetas = re.findall(r"(?m)^\s*\[(\d+)\]", respuesta)
    if etiquetas:
        return sorted({int(n) for n in etiquetas})
    lineas = respuesta.strip().splitlines()
    return sorted({int(n) for n in re.findall(r"\d+", lineas[0])}) if lineas else []


def _empaquetar(partes: list) -> list:
    """Agrupa textos cortos en trozos de hasta CHARS_POR_BLOQUE, sin partirlos."""
    trozos, actual = [], ""
    for parte in partes:
        if actual and len(actual) + len(parte) + 2 > CHARS_POR_BLOQUE:
            trozos.append(actual)
            actual = parte
        else:
            actual = f"{actual}\n\n{parte}" if actual else parte
    if actual:
        trozos.append(actual)
    return trozos


@mcp.tool()
def procesar_archivo_pesado(
    ruta: str,
    instruccion: str = "Extrae las ideas principales",
) -> str:
    if not os.path.isfile(ruta):
        return f"ERROR: no existe el archivo {ruta}"

    with open(ruta, encoding="utf-8", errors="replace") as f:
        texto = f.read()
    if not texto.strip():
        return f"ERROR: el archivo {ruta} esta vacio"

    bloques = _bloques(texto, os.path.basename(ruta))

    # Un solo bloque: no hay nada que fusionar. Una llamada directa al 8B con
    # tope largo, que es la respuesta que vera el usuario.
    if len(bloques) == 1:
        respuesta = _llamar_ollama(
            _prompt(instruccion, _texto(bloques[0])), MODELO_REDUCE, final=True
        )
        return (
            f"[{len(texto)} chars | 1 bloque | num_ctx={NUM_CTX} | "
            f"modelo={MODELO_REDUCE}]\n\n{respuesta}"
        )

    # map: un resumen parcial por bloque, varios a la vez.
    # Leer va a ~2000 tok/s pero escribir a ~50, asi que el cuello de botella
    # es la generacion; lanzar bloques en paralelo la solapa.
    def _uno(par):
        i, bloque = par
        parcial = _llamar_ollama(
            _prompt(f"{instruccion} (bloque {i} de {len(bloques)})", _texto(bloque)),
            MODELO_MAP,
        )
        # cada resumen parcial viaja con el nombre de su documento hasta la fusion
        return f"{bloque[0]}\n{parcial}"

    with ThreadPoolExecutor(max_workers=PARALELO) as pool:
        parciales = list(pool.map(_uno, enumerate(bloques, 1)))

    # si la lectura uso otro modelo, liberamos su VRAM antes de fusionar
    if MODELO_MAP != MODELO_REDUCE:
        _descargar(MODELO_MAP)

    # reduce: fusionar los parciales, en varias pasadas si no caben de una
    while sum(len(p) + 2 for p in parciales) > CHARS_POR_BLOQUE:
        trozos = _empaquetar(parciales)
        if len(trozos) >= len(parciales):
            break  # no se puede agrupar mas; evita un bucle infinito
        with ThreadPoolExecutor(max_workers=PARALELO) as pool:
            parciales = list(
                pool.map(
                    lambda t: _llamar_ollama(
                        _prompt(
                            "Fusiona estos resumenes parciales en uno solo, sin "
                            "repetir y conservando de que documento sale cada dato",
                            t,
                        )
                    ),
                    trozos,
                )
            )
    resumen = "\n\n".join(parciales)
    # fusion final: la unica respuesta que ve el usuario, con tope largo
    resumen = _llamar_ollama(
        _prompt(
            f"{instruccion}. Lo anterior son resumenes parciales del mismo "
            f"documento: fusionalos en una respuesta unica",
            resumen,
        ),
        MODELO_REDUCE,
        final=True,
    )

    return (
        f"[{len(texto)} chars | {len(bloques)} bloques | num_ctx={NUM_CTX} | "
        f"map={MODELO_MAP} reduce={MODELO_REDUCE}]\n\n{resumen}"
    )


@mcp.tool()
def procesar_texto_pesado(
    texto: str,
    instruccion: str = "Extrae las ideas principales",
) -> str:
    if len(_bloques(texto, "texto")) > 1:
        return (
            "ERROR: el texto no cabe en un bloque. Guardalo en un archivo y usa "
            "procesar_archivo_pesado(ruta), que no gasta tokens del orquestador."
        )
    return _llamar_ollama(_prompt(instruccion, texto), MODELO_REDUCE, final=True)


@mcp.tool()
def extraer_evidencias(
    ruta: str,
    pregunta: str,
    filtro: str,
    usar_modelo: bool = True,
) -> str:
    if not os.path.isfile(ruta):
        return f"ERROR: no existe el archivo {ruta}"
    try:
        regex = re.compile(filtro, re.IGNORECASE)
    except re.error as e:
        return f"ERROR: filtro invalido ({e})"
    with open(ruta, encoding="utf-8", errors="replace") as f:
        texto = f.read()
    if not texto.strip():
        return f"ERROR: el archivo {ruta} esta vacio"

    inicio = time.time()
    bloques = _bloques(texto, os.path.basename(ruta))
    candidatos = [(c, [f for f in fs if regex.search(f)]) for c, fs in bloques]
    candidatos = [(c, fs) for c, fs in candidatos if fs]
    n_candidatas = sum(len(fs) for _, fs in candidatos)
    if not candidatos:
        return (
            f"0 frases cumplen el filtro {filtro!r} en {ruta}. Eso NO significa que "
            "el archivo no lo diga: amplia el filtro con sinonimos y traducciones."
        )

    def _juzgar(par):
        cabecera, frases = par
        numeradas = "\n".join(f"[{n}] {frase}" for n, frase in enumerate(frases, 1))
        instruccion = (
            f"Pregunta: {pregunta}\n"
        )
        respuesta = _llamar_ollama(
            _prompt(instruccion, f"{cabecera}\n{numeradas}"),
            MODELO_MAP,
            num_predict=NUM_PREDICT_SELECCION,
        )
        numeros = _numeros_elegidos(respuesta)
        return cabecera, [frases[n - 1] for n in numeros if 1 <= n <= len(frases)]

    if usar_modelo:
        with ThreadPoolExecutor(max_workers=PARALELO) as pool:
            seleccion = list(pool.map(_juzgar, candidatos))
    else:
        seleccion = candidatos

    # agrupar por documento, en orden de aparicion y sin repetir frases
    por_doc = {}
    for cabecera, frases in seleccion:
        lista = por_doc.setdefault(cabecera, [])
        lista.extend(f for f in frases if f not in lista)
    por_doc = {c: fs for c, fs in por_doc.items() if fs}

    n_frases = sum(len(fs) for fs in por_doc.values())
    resumen = (
        f"[{n_frases} frases de {len(por_doc)} documentos | {n_candidatas} candidatas "
        f"por filtro en {len({c for c, _ in candidatos})} documentos | "
        f"modelo={MODELO_MAP if usar_modelo else 'ninguno, solo filtro'} | "
        f"{time.time() - inicio:.0f} s | "
        f"frases literales, ninguna generada]"
    )
    if not por_doc:
        return (
            resumen + "\n\nEl modelo no considero que ninguna candidata tuviera "
            "relacion. Repite con usar_modelo=False para verlas todas."
        )

    secciones, usados = [], 0
    for cabecera, frases in por_doc.items():
        seccion = cabecera + "\n" + "\n".join(f"- {f}" for f in frases)
        if usados + len(seccion) > MAX_CHARS_EVIDENCIAS:
            secciones.append(
                f"[AVISO: resultado cortado en {MAX_CHARS_EVIDENCIAS} caracteres; faltan "
                f"{len(por_doc) - len(secciones)} documentos. Haz el filtro mas concreto.]"
            )
            break
        secciones.append(seccion)
        usados += len(seccion)
    return resumen + "\n\n" + "\n\n".join(secciones)


@mcp.tool()
def buscar_en_archivo(
    ruta: str,
    patron: str,
    ignorar_mayusculas: bool = False,
    contexto: int = 60,
    max_resultados: int = 50,
) -> str:
    if not os.path.isfile(ruta):
        return f"ERROR: no existe el archivo {ruta}"

    try:
        regex = re.compile(patron, re.IGNORECASE if ignorar_mayusculas else 0)
    except re.error as e:
        return f"ERROR: patron invalido ({e})"

    with open(ruta, encoding="utf-8", errors="replace") as f:
        texto = f.read()

    coincidencias = list(regex.finditer(texto))
    if not coincidencias:
        return f"0 coincidencias de {patron!r} en {ruta}"

    # posicion de cada cabecera "=== ... ===" para saber de que documento es cada coincidencia
    cabeceras = [(c.start(), c.group(1).strip()) for c in CABECERA.finditer(texto)]
    posiciones = [pos for pos, _ in cabeceras]

    lineas = []
    for m in coincidencias[:max_resultados]:
        n_linea = texto.count("\n", 0, m.start()) + 1
        ini = max(0, m.start() - contexto)
        fin = min(len(texto), m.end() + contexto)
        trozo = texto[ini:fin].replace("\n", " ")
        i = bisect.bisect_right(posiciones, m.start()) - 1
        documento = f" {cabeceras[i][1]}" if i >= 0 else ""
        lineas.append(f"  linea {n_linea}{documento}: ...{trozo}...")

    cabecera = f"{len(coincidencias)} coincidencias de {patron!r} en {ruta}"
    if len(coincidencias) > max_resultados:
        cabecera += f" (mostrando las {max_resultados} primeras)"
    return cabecera + "\n" + "\n".join(lineas)


if __name__ == "__main__":
    try:
        mcp.run()
    except KeyboardInterrupt:
        print("servidor detenido", file=sys.stderr)
