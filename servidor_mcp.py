from mcp.server.mcpserver import MCPServer
import urllib.request
import urllib.error
import bisect
import collections
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

mcp = MCPServer("LectorLocal")

URL_OLLAMA = "http://localhost:11434/api/generate"
# El 8B tambien en la lectura. Con el 3B el troceo iba 1,7x mas rapido, pero en
# una prueba real se dejaba mas de la mitad de la informacion relevante: lo
# que tiene que ser bueno es la lectura, no solo la fusion.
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
# se supera, el filtro es demasiado amplio y se avisa en vez de desbordar.
MAX_CHARS_EVIDENCIAS = 80000
PARALELO = 4              # bloques a la vez; medido 1,8x frente a secuencial
TIMEOUT = 600

# Cabecera de documento en los volcados: "=== carpeta / archivo.pdf ===".
CABECERA = re.compile(r"(?m)^(===.*===)[ \t]*$")

# Deteccion de volcados tabulares: una fila por fragmento, con columnas de
# metadatos (carpeta, archivo, numero...) y la ultima columna el texto, del
# tipo "Clients\tFG-EJEMPLO.pdf\t3\ttexto del fragmento". Frecuente en exports
# de pipelines RAG. Umbrales conservadores para no confundirlo con codigo
# indentado con tabs (ahi el numero de columnas varia y las columnas de
# metadatos quedarian vacias).
_TAB_COLS_MIN, _TAB_COLS_MAX = 2, 8
_TAB_MUESTRA = 200
_TAB_ACIERTO_MINIMO = 0.9


def _prompt(instruccion: str, texto: str) -> str:
    """Monta el prompt con la instruccion AL FINAL.

    Si Ollama tuviera que truncar, descarta el principio del prompt y conserva
    el final. Poniendo la instruccion al final sobrevive siempre.
    """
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
    """Una llamada a Ollama con ventana explicita y deteccion de truncado.

    final=True marca la respuesta que vera el usuario: lleva tope largo y, si
    aun asi se corta, lo dice en vez de devolver media respuesta en silencio.
    """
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
    """Saca un modelo de la VRAM.

    Solo hace falta si lectura y fusion usan modelos distintos: el 3B (2 GB) y
    el 8B (5,8 GB) suman 7,8 GB y la tarjeta tiene 8,1 GB, asi que si Ollama
    mantuviera los dos cargados desbordaria a CPU justo en la fusion final.
    """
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


def _columnas_tabulares(texto: str):
    """Si el archivo tiene pinta de tabla (TSV: metadatos + texto por fila),
    devuelve el numero de columnas. Si no, devuelve None.

    Exige columnas consistentes en un 90% de una muestra de lineas y que las
    columnas de metadatos (todas menos la ultima) no vengan vacias: eso
    descarta codigo indentado con tabs, donde el numero de "columnas" varia
    y las primeras quedarian vacias.
    """
    if "\t" not in texto:
        return None
    lineas = [l for l in texto.split("\n") if l.strip()]
    if len(lineas) < 5:
        return None
    muestra = lineas[:_TAB_MUESTRA]
    conteos = collections.Counter(l.count("\t") + 1 for l in muestra)
    n_cols, aciertos = conteos.most_common(1)[0]
    if not (_TAB_COLS_MIN <= n_cols <= _TAB_COLS_MAX):
        return None
    if aciertos / len(muestra) < _TAB_ACIERTO_MINIMO:
        return None
    filas = [l.split("\t", n_cols - 1) for l in muestra]
    vacios = sum(1 for f in filas if len(f) == n_cols and any(not c.strip() for c in f[:-1]))
    if vacios / len(filas) > 0.1:
        return None
    return n_cols


def _columnas_agrupacion(filas: list, n_cols: int) -> list:
    """Que columnas de metadatos identifican un documento (no un fragmento).

    La ultima columna antes del texto suele ser un indice de fragmento (pagina
    o trozo), distinto en cada fila del mismo documento: si sus valores son
    casi todos numericos, se excluye de la clave de agrupacion. Si solo hay
    una columna de metadatos, es la clave y no se descarta aunque sea
    numerica (podria ser un ID de documento legitimo).
    """
    cols = list(range(n_cols - 1))
    if len(cols) < 2:
        return cols
    ultima = cols[-1]
    valores = [f[ultima].strip() for f in filas if len(f) == n_cols]
    if valores and sum(1 for v in valores if v.isdigit()) / len(valores) >= 0.9:
        cols = cols[:-1]
    return cols


def _cabecera_de_fila(campos: list, cols_agrupacion: list) -> str:
    return "=== " + " / ".join(campos[i].strip() for i in cols_agrupacion) + " ==="


def _documentos(texto: str, nombre: str) -> list:
    """Parte un archivo en (cabecera, contenido), agrupando sus fragmentos.

    Reconoce dos formatos, y si no hay ninguno el archivo entero es un unico
    documento:
      - lineas "=== nombre ===" que abren un documento nuevo
      - tabla con una fila por fragmento (ver _columnas_tabulares): se agrupa
        por las columnas de metadatos, en el orden en que aparecen
    """
    n_cols = _columnas_tabulares(texto)
    if n_cols is not None:
        filas = [l.split("\t", n_cols - 1) for l in texto.split("\n") if l.strip()]
        filas = [f for f in filas if len(f) == n_cols]
        cols_agrupacion = _columnas_agrupacion(filas[:_TAB_MUESTRA], n_cols)
        orden, agrupado = [], {}
        for campos in filas:
            cabecera = _cabecera_de_fila(campos, cols_agrupacion)
            if cabecera not in agrupado:
                agrupado[cabecera] = []
                orden.append(cabecera)
            agrupado[cabecera].append(campos[-1].strip())
        return [(c, "\n".join(agrupado[c])) for c in orden if any(agrupado[c])]

    partes = CABECERA.split(texto)
    docs = []
    if partes[0].strip():
        docs.append((f"=== {nombre} ===", partes[0]))
    for i in range(1, len(partes), 2):
        docs.append((partes[i].strip(), partes[i + 1] if i + 1 < len(partes) else ""))
    return [(cabecera, contenido) for cabecera, contenido in docs if contenido.strip()]


def _frases(texto: str) -> list:
    """Parte en frases; las mas largas que MAX_FRASE se cortan por un espacio."""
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
    """Bloques de UN solo documento cada uno, como (cabecera, [frases]).

    La cabecera se repite en cada bloque. Si un documento largo se parte en
    varios bloques, todos siguen sabiendo de donde vienen: sin esto, un
    resumen o una cita puede acabar atribuida al documento equivocado.
    """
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
    """Numeros de frase que el modelo ha marcado.

    Suele responder "3, 7, 12", pero a veces repite las frases con su etiqueta
    ("[3] texto...", una por linea). En ese caso valen las etiquetas del inicio
    de linea; si no, solo la primera linea, para no tomar como numero de frase
    una cifra de una explicacion posterior (un "-21%", por ejemplo).
    """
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
    """Aplica una instruccion libre a un archivo grande con la GPU local, para
    AHORRAR TOKENS DE CONTEXTO. Genera UNA respuesta final fusionada.

    Generica: TU decides la instruccion en cada llamada segun lo que
    necesites -resumir, clasificar, comparar, evaluar, listar...- igual que le
    pedirias a un modelo lo que fuera si el archivo cupiera en tu contexto.
    Usala en cualquier caso donde vayas a gastar muchos tokens leyendo un
    archivo (documentacion, logs, codigo...) y lo que necesitas es
    comprension, no una busqueda exacta.

    Solo viaja la ruta, nunca el contenido: un archivo de 550 KB cuesta ~20
    tokens en vez de ~150.000. A cambio tarda minutos de GPU en vez de
    segundos: el archivo se trocea y cada bloque se procesa con la instruccion,
    luego los resultados parciales se fusionan en una unica respuesta.

    OJO: esa fusion final la hace el modelo local, y ahi puede rellenar
    huecos. Medido: fusionar 10 resumenes parciales dio 4 aciertos y 3 datos
    inventados en una pregunta con respuesta verificable. Si necesitas que
    cada afirmacion se pueda comprobar contra su fuente (citas, "que
    documentos dicen X"), usa extraer_evidencias en su lugar: ahi el texto que
    vuelve es siempre literal del archivo, nunca generado.

    NO LA USES para busquedas exactas (una palabra, un patron, contar
    apariciones): para eso esta buscar_en_archivo, que es exacta, instantanea
    y gratis en tokens. Un LLM no escanea texto caracter a caracter.
    """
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

    # map: un resultado parcial por bloque, varios a la vez.
    # Leer va a ~2000 tok/s pero escribir a ~50, asi que el cuello de botella
    # es la generacion; lanzar bloques en paralelo la solapa.
    def _uno(par):
        i, bloque = par
        parcial = _llamar_ollama(
            _prompt(f"{instruccion} (bloque {i} de {len(bloques)})", _texto(bloque)),
            MODELO_MAP,
        )
        # cada resultado parcial viaja con el nombre de su documento hasta la fusion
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
                            "Fusiona estos resultados parciales en uno solo, sin "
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
            f"{instruccion}. Lo anterior son resultados parciales del mismo "
            f"archivo: fusionalos en una respuesta unica",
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
    """Aplica una instruccion libre a un fragmento de texto corto, con la IA
    local.

    OJO: este texto SI pasa por tu contexto al llamarla, asi que aqui NO hay
    ahorro de tokens; usala solo para algo que ya tienes pegado en la
    conversacion. Si el contenido esta en un archivo, usa
    procesar_archivo_pesado (comprension) o extraer_evidencias (citas
    literales) o buscar_en_archivo (busqueda exacta): esas si ahorran tokens.
    """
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
    """Encuentra en un archivo grande las frases relacionadas con una
    pregunta, sin fusionarlas ni resumirlas.

    NO INVENTA. Funciona en dos pasos:
      1. Python recorre TODAS las frases del archivo y se queda con las que
         cumplen `filtro` (exhaustivo: no se salta ninguna).
      2. Si usar_modelo=True, el modelo local lee esas candidatas y SENALA por
         numero las que tienen relacion con la pregunta; descarta el resto.
    Lo que se devuelve es el texto original, copiado tal cual por Python y
    agrupado bajo la cabecera de su documento: ninguna frase puede ser
    generada ni quedar atribuida a un documento que no es el suyo.

    USALA cuando la respuesta tenga que poder comprobarse contra su fuente:
    "que documentos dicen X", "donde se afirma Y", cualquier pregunta cuya
    respuesta deba citar de donde sale cada dato. Es el complemento de
    procesar_archivo_pesado: aquella sintetiza en una respuesta (puede
    rellenar huecos al fusionar); esta te da los datos crudos con su fuente
    para que TU saques la conclusion.

    filtro (obligatorio): expresion regular, sin distinguir mayusculas, con
    los terminos clave de la pregunta, sus sinonimos y sus traducciones. Es
    obligatorio porque el modelo, solo, no rastrea bien listas largas: medido,
    sin filtro se saltaba entre el 72% y el 86% de las frases relevantes. Si
    el filtro es estrecho se pierden frases; si no sale lo que esperas,
    amplialo antes de concluir que no esta en el archivo.

    usar_modelo: decide si se usa la GPU para descartar candidatas sin
    relacion (mas preciso, tarda mas) o si se devuelven todas las candidatas
    del filtro sin criterio adicional (instantaneo, mas ruido). Usa False si
    la GPU esta ocupada, si hay pocas candidatas o si tienes prisa.

    La respuesta final la redactas TU a partir de estas frases: cita la
    cabecera de su documento y no afirmes nada que no este en ellas.
    """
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
        # Inclusivo a proposito: con "marca SOLO las que responden
        # directamente" el 8B rechazaba pruebas claras. Las exclusiones finas
        # las aplica el orquestador, que ve todas las frases con su documento.
        instruccion = (
            f"Pregunta: {pregunta}\n"
            "Arriba tienes frases numeradas de un documento. Marca las frases que "
            "aportan informacion relacionada con la pregunta. Descarta SOLO las que "
            "claramente no tienen relacion con ella. No apliques ninguna otra "
            "exclusion: eso se hara despues. Responde en UNA linea con los numeros "
            "separados por comas, o con la palabra NINGUNA."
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
    """Busca un patron exacto (expresion regular) dentro de un archivo grande.

    SIN IA: exacta, instantanea y sin coste de tokens. EMPIEZA SIEMPRE POR AQUI
    para cualquier tarea simbolica, es decir, todo lo que se pueda expresar
    como un patron de caracteres: encontrar una palabra, un nombre, un ID, un
    email, una fecha; contar apariciones; localizar mayusculas o caracteres
    raros; comprobar si algo esta o no esta en el archivo.

    NO uses procesar_archivo_pesado ni extraer_evidencias para nada de lo
    anterior: un LLM no escanea el texto caracter a caracter y falla en estas
    busquedas. Medido en este proyecto: con un fragmento de 200 caracteres que
    contenia una sola palabra en mayusculas, el modelo respondio que no habia
    ninguna. Esta herramienta la encuentra en milisegundos.

    Devuelve el numero de coincidencias y cada una con su linea, su contexto
    y el documento al que pertenece, si el archivo tiene lineas "=== nombre
    ===" o es una tabla con una fila por fragmento (metadatos + texto).
    """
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

    n_cols = _columnas_tabulares(texto)
    lineas_texto = cols_agrupacion = None
    if n_cols is not None:
        lineas_texto = texto.split("\n")
        muestra = [l.split("\t", n_cols - 1) for l in lineas_texto[:_TAB_MUESTRA] if l.strip()]
        cols_agrupacion = _columnas_agrupacion([f for f in muestra if len(f) == n_cols], n_cols)
    # posicion de cada cabecera "=== ... ===" para saber de que documento es cada coincidencia
    cabeceras = [(c.start(), c.group(1).strip()) for c in CABECERA.finditer(texto)]
    posiciones = [pos for pos, _ in cabeceras]

    lineas = []
    for m in coincidencias[:max_resultados]:
        n_linea = texto.count("\n", 0, m.start()) + 1
        ini = max(0, m.start() - contexto)
        fin = min(len(texto), m.end() + contexto)
        trozo = texto[ini:fin].replace("\n", " ")
        documento = ""
        if lineas_texto is not None:
            campos = lineas_texto[n_linea - 1].split("\t", n_cols - 1)
            if len(campos) == n_cols:
                documento = f" {_cabecera_de_fila(campos, cols_agrupacion)}"
        if not documento:
            i = bisect.bisect_right(posiciones, m.start()) - 1
            documento = f" {cabeceras[i][1]}" if i >= 0 else ""
        lineas.append(f"  linea {n_linea}{documento}: ...{trozo}...")

    cabecera = f"{len(coincidencias)} coincidencias de {patron!r} en {ruta}"
    if len(coincidencias) > max_resultados:
        cabecera += f" (mostrando las {max_resultados} primeras)"
    return cabecera + "\n" + "\n".join(lineas)


if __name__ == "__main__":
    # Lanzado a mano se queda esperando JSON-RPC por stdin: es lo normal, quien
    # debe arrancarlo es el cliente MCP. Capturamos Ctrl+C para no escupir un
    # traceback de 40 lineas que parece un fallo y no lo es.
    try:
        mcp.run()
    except KeyboardInterrupt:
        print("servidor detenido", file=sys.stderr)
