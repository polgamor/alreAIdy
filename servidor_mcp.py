from mcp.server.mcpserver import MCPServer
import urllib.request
import urllib.error
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

mcp = MCPServer("LectorLocal")

URL_OLLAMA = "http://localhost:11434/api/generate"
# Dos modelos: el troceo son decenas de resumenes sencillos y se lleva casi
# todo el tiempo, asi que va con el 3B. La fusion final es una sola llamada
# donde si importa la calidad, y va con el 8B.
MODELO_MAP = "llama3.2:3b"
MODELO_REDUCE = "llama3.1"
# NUM_CTX 8192 es el techo de una GPU de 8 GB con un modelo 8B Q4: medido, a
# 16384 se parte 16% CPU / 84% GPU y la escritura cae de 53 a 33 tok/s.
NUM_CTX = 8192            # ventana explicita; sin esto Ollama usa 4096
CHARS_POR_BLOQUE = 12000  # ~3500 tokens, holgado dentro de NUM_CTX
# Tope de generacion. Escribir es ~50x mas lento que leer, asi que los
# resumenes parciales van cortos: luego se fusionan igual. La respuesta final
# NO puede ir con ese tope o se corta a media frase (paso: se perdia justo el
# riesgo principal de un informe).
NUM_PREDICT_PARCIAL = 120
NUM_PREDICT_FINAL = 1024
PARALELO = 4              # bloques a la vez; medido 1,8x frente a secuencial
TIMEOUT = 600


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
) -> str:
    """Una llamada a Ollama con ventana explicita y deteccion de truncado.

    final=True marca la respuesta que vera el usuario: lleva tope largo y, si
    aun asi se corta, lo dice en vez de devolver media respuesta en silencio.
    """
    num_predict = NUM_PREDICT_FINAL if final else NUM_PREDICT_PARCIAL
    datos = {
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "options": {"num_ctx": NUM_CTX, "num_predict": num_predict},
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

    El 3B (2 GB) y el 8B (5,8 GB) suman 7,8 GB y la tarjeta tiene 8,1 GB: si
    Ollama mantuviera los dos cargados desbordaria a CPU justo en la fusion
    final. Con keep_alive=0 liberamos el 3B al acabar el troceo.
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


def _trocear(texto: str) -> list:
    """Parte el texto en bloques que quepan de sobra en la ventana."""
    bloques = []
    actual = ""
    for parrafo in texto.split("\n\n"):
        # un parrafo mas grande que un bloque se parte a lo bruto
        while len(parrafo) > CHARS_POR_BLOQUE:
            if actual:
                bloques.append(actual)
                actual = ""
            bloques.append(parrafo[:CHARS_POR_BLOQUE])
            parrafo = parrafo[CHARS_POR_BLOQUE:]
        if actual and len(actual) + len(parrafo) + 2 > CHARS_POR_BLOQUE:
            bloques.append(actual)
            actual = parrafo
        else:
            actual = f"{actual}\n\n{parrafo}" if actual else parrafo
    if actual:
        bloques.append(actual)
    return bloques


@mcp.tool()
def procesar_archivo_pesado(
    ruta: str,
    instruccion: str = "Extrae las ideas principales",
) -> str:
    """Lee un archivo grande con la IA local para AHORRAR TOKENS.

    Solo viaja la ruta, nunca el contenido: el archivo no pasa por el contexto
    del orquestador. Un archivo de 550 KB cuesta ~20 tokens en vez de ~138.000.
    A cambio tarda minutos de GPU en vez de segundos.

    USALA PARA tareas semanticas, donde hace falta comprender el texto:
      - resumir un documento largo
      - clasificarlo o etiquetarlo
      - extraer los temas o las ideas principales
      - responder "de que trata esto"

    NO LA USES para busquedas exactas (una palabra, un patron, contar
    apariciones, detectar mayusculas): para eso esta buscar_en_archivo, que es
    exacta, instantanea y tambien gratis en tokens. Un LLM no escanea texto y
    falla en esas tareas; esta comprobado en este proyecto.

    Criterio rapido: si la pregunta se puede escribir como una expresion
    regular, usa buscar_en_archivo. Si hace falta entender, usa esta.
    """
    if not os.path.isfile(ruta):
        return f"ERROR: no existe el archivo {ruta}"

    with open(ruta, encoding="utf-8", errors="replace") as f:
        texto = f.read()
    if not texto.strip():
        return f"ERROR: el archivo {ruta} esta vacio"

    bloques = _trocear(texto)

    # Un solo bloque: no hay nada que fusionar. Una llamada directa al 8B con
    # tope largo, que es la respuesta que vera el usuario.
    if len(bloques) == 1:
        respuesta = _llamar_ollama(_prompt(instruccion, texto), MODELO_REDUCE, final=True)
        return (
            f"[{len(texto)} chars | 1 bloque | num_ctx={NUM_CTX} | "
            f"modelo={MODELO_REDUCE}]\n\n{respuesta}"
        )

    # map: un resumen parcial por bloque, varios a la vez.
    # Leer va a ~2000 tok/s pero escribir a ~50, asi que el cuello de botella
    # es la generacion; lanzar bloques en paralelo la solapa.
    def _uno(par):
        i, bloque = par
        return _llamar_ollama(
            _prompt(f"{instruccion} (bloque {i} de {len(bloques)})", bloque),
            MODELO_MAP,
        )

    with ThreadPoolExecutor(max_workers=PARALELO) as pool:
        parciales = list(pool.map(_uno, enumerate(bloques, 1)))

    # liberamos la VRAM del 3B antes de que entre el 8B a fusionar
    _descargar(MODELO_MAP)

    # reduce: fusionar los parciales, en varias pasadas si no caben de una
    resumen = "\n\n".join(parciales)
    while len(resumen) > CHARS_POR_BLOQUE:
        with ThreadPoolExecutor(max_workers=PARALELO) as pool:
            resumen = "\n\n".join(
                pool.map(
                    lambda t: _llamar_ollama(
                        _prompt(
                            "Fusiona estos resumenes parciales en uno solo, sin repetir",
                            t,
                        )
                    ),
                    _trocear(resumen),
                )
            )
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
    """Procesa texto corto pegado en linea, con la IA local.

    OJO: este texto SI pasa por el contexto del orquestador, asi que aqui no
    hay ahorro de tokens. Uselo solo para fragmentos que ya tienes a mano.
    Si el contenido esta en un archivo, usa procesar_archivo_pesado (semantico)
    o buscar_en_archivo (exacto): esas dos si ahorran tokens.
    """
    if len(_trocear(texto)) > 1:
        return (
            "ERROR: el texto no cabe en un bloque. Guardalo en un archivo y usa "
            "procesar_archivo_pesado(ruta), que no gasta tokens del orquestador."
        )
    return _llamar_ollama(_prompt(instruccion, texto), MODELO_REDUCE, final=True)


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
    para cualquier tarea simbolica, es decir, todo lo que se pueda expresar como
    un patron de caracteres:
      - encontrar una palabra, un nombre, un ID, un email, una fecha
      - contar apariciones
      - localizar mayusculas, acentos o caracteres raros
      - comprobar si algo esta o no esta en el archivo

    NO uses procesar_archivo_pesado para nada de lo anterior: un LLM no escanea
    el texto caracter a caracter y falla en estas busquedas. Medido en este
    proyecto: con un fragmento de 200 caracteres que contenia una sola palabra
    en mayusculas, tanto el modelo 3B como el 8B respondieron que no habia
    ninguna. Esta herramienta la encuentra en milisegundos.

    Devuelve el numero de coincidencias y cada una con su linea y su contexto.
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

    lineas = []
    for m in coincidencias[:max_resultados]:
        n_linea = texto.count("\n", 0, m.start()) + 1
        ini = max(0, m.start() - contexto)
        fin = min(len(texto), m.end() + contexto)
        trozo = texto[ini:fin].replace("\n", " ")
        lineas.append(f"  linea {n_linea}: ...{trozo}...")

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
