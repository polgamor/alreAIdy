# Pruebas de Alreaidy sin grafica ni SDK de MCP: un MCP falso (stub/) y un Ollama falso.
#   .venv\Scripts\python.exe -B pruebas\pruebas_logica.py      (desde la carpeta del proyecto)
# Usan como ejemplos los archivos inventados de pruebas\ejemplos (una app de prestamos de una
# biblioteca), dos grandes que se generan al empezar y los del propio Alreaidy.
import ast
import atexit
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)                       # la carpeta del proyecto, con el paquete alreaidy
sys.path.insert(0, os.path.join(AQUI, "stub"))       # el MCP falso va primero: no hace falta el de verdad
sys.path.insert(0, RAIZ)
# Lo que se comprueba de los mensajes esta en castellano: se fija, porque el Windows de GitHub esta en ingles.
# Los otros idiomas se prueban aparte, al final.
os.environ["ALREAIDY_IDIOMA"] = "es"
from alreaidy import instalar  # noqa: E402
from alreaidy import servidor as s  # noqa: E402


def lo_de_este_pc():
    """Lo que las pruebas no pueden tocar: el PATH del usuario, la carpeta bin y los ajustes de esta copia."""
    carpeta_bin, ficha = os.path.join(RAIZ, "bin"), os.path.join(RAIZ, "proyecto.yaml")
    archivos = [os.path.join(carpeta_bin, n) for n in sorted(os.listdir(carpeta_bin))] if os.path.isdir(carpeta_bin) else []
    return (leer_path_de_verdad() if os.name == "nt" else None, [(a, os.stat(a).st_mtime_ns) for a in archivos],
            open(ficha, encoding="utf-8").read() if os.path.isfile(ficha) else None)


def path_intocable(valor, tipo):
    raise AssertionError("una prueba iba a cambiar de verdad el PATH de este PC: tiene que simularlo")


leer_path_de_verdad = instalar._leer_path_usuario
instalar._guardar_path_usuario = path_intocable  # del 30-11 al 02-12-2026, una prueba lo cambiaba sin querer
AL_EMPEZAR = lo_de_este_pc()

EJEMPLOS = os.path.join(AQUI, "ejemplos")
if not os.path.isdir(EJEMPLOS):
    sys.exit(f"Faltan los archivos de ejemplo: no existe {EJEMPLOS}")
GENERADOS = tempfile.mkdtemp(prefix="alreaidy-ejemplos-")
atexit.register(shutil.rmtree, GENERADOS, True)
ok = ko = 0


def generar_ejemplos():
    """Los ejemplos grandes se crean al empezar en vez de guardarlos en el repositorio: un
    minificado (lineas larguisimas, como un bundle.js) y un JSON de unos cientos de KB."""
    partes = []
    for nombre in ("Catalogo.jsx", "prestamos.test.mjs"):
        with open(os.path.join(EJEMPLOS, nombre), encoding="utf-8") as f:
            partes += [l for l in f.read().splitlines() if not l.strip().startswith("//")]
    una = re.sub(r"\s+", " ", " ".join(partes))
    minificado = os.path.join(GENERADOS, "bundle.min.js")
    with open(minificado, "w", encoding="utf-8") as f:
        f.write(f"{una * 4}\n{una * 3}\n//# sourceMappingURL=bundle.min.js.map\n")
    libros = [{"id": i, "titulo": f"Libro de prueba {i}", "autor": f"Autora {i % 97}", "isbn": f"978-84-{i:06d}",
               "estado": ("disponible", "prestado", "reservado")[i % 3],
               "etiquetas": ["novela", "infantil", "historia", "ciencia"][: 1 + i % 4]} for i in range(1, 1501)]
    datos = os.path.join(GENERADOS, "datos.json")
    with open(datos, "w", encoding="utf-8") as f:
        json.dump({"version": 3, "generado": "2026-11-28", "libros": libros}, f, ensure_ascii=False, indent=2)
    return minificado, datos


MINIFICADO, DATOS = generar_ejemplos()


def espera(nombre, cond, detalle=""):
    global ok, ko
    ok, ko = (ok + 1, ko) if cond else (ok, ko + 1)
    print(("  OK     " if cond else "  FALLO  ") + nombre + ("" if cond else f"  -> {detalle}"))


ARCHIVOS = [os.path.join(EJEMPLOS, n) for n in sorted(os.listdir(EJEMPLOS))] + [
    MINIFICADO,
    DATOS,
    os.path.join(RAIZ, "carga_masiva.txt"),  # texto de relleno de 0,5 MB; solo en el PC de Pol (si no esta, se salta)
    os.path.join(RAIZ, "alreaidy", "servidor.py"),
    os.path.join(AQUI, "pruebas_logica.py"),
]
ARCHIVOS = [a for a in ARCHIVOS if os.path.isfile(a)]

print("\n== Bloques: cada linea una vez, en orden, completa y sin pasar del tope")
for ruta in ARCHIVOS:
    _, lineas, _ = s._leer(ruta)
    bloques = s._bloques(lineas)
    filas = [f.partition("| ") for _, _, t in bloques for f in t.split("\n")]
    reconstruidas, orden_ok = {}, True
    anterior = 0
    for n, _, t in filas:
        n = int(n)
        if n < anterior:
            orden_ok = False
        anterior = n
        t = re.sub(r"  \[parte \d+ de \d+ de la linea \d+\]$", "", t)
        reconstruidas[n] = reconstruidas.get(n, "") + t
    iguales = all(reconstruidas.get(n) == l for n, l in enumerate(lineas, 1)) and len(reconstruidas) == len(lineas)
    contiguos = all(b[0] == a[1] + 1 or (b[0] == a[1] and len(lineas[a[1] - 1]) > s.CHARS_POR_BLOQUE - 200)
                    for a, b in zip(bloques, bloques[1:]))
    tope = max(len(t) for _, _, t in bloques) <= s.CHARS_POR_BLOQUE
    espera(f"{os.path.basename(ruta)}: {len(lineas)} lineas en {len(bloques)} bloques",
           iguales and orden_ok and contiguos and tope,
           f"iguales={iguales} orden={orden_ok} contiguos={contiguos} tope={tope}")

print("\n== Mapa: los finales de bloque caen en un cierre y Python coincide con ast")
for ruta in ARCHIVOS:
    _, lineas, _ = s._leer(ruta)
    lenguaje = s._lenguaje(ruta)
    entradas = s._mapa(lineas, lenguaje)
    if ruta == MINIFICADO:
        espera("bundle.min.js (minificado): mapa_archivo lo dice y no da un mapa sin sentido",
               "Parece minificado" in s.mapa_archivo(ruta), s.mapa_archivo(ruta)[:300])
    elif lenguaje in s.LLAVES and lenguaje != "json":
        largas = [e for e in entradas if e.fin > e.ini]
        malas = [e for e in largas if not lineas[e.fin - 1].strip()[:1] in "})]"]
        espera(f"{os.path.basename(ruta)} ({lenguaje}): {len(entradas)} partes; los bloques acaban en '}}', ')' o ']'",
               entradas and not malas, [f"L{e.ini}-L{e.fin} {e.texto[:40]} -> {lineas[e.fin - 1][:40]!r}" for e in malas[:3]])
    elif lenguaje == "python":
        arbol = ast.parse("\n".join(lineas))
        # el rango empieza en el decorador (@mcp.tool()), si lo hay
        reales = {(min([n.lineno] + [d.lineno for d in n.decorator_list]), n.end_lineno)
                  for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        vistas = {(e.ini, e.fin) for e in entradas}
        espera(f"{os.path.basename(ruta)}: {len(entradas)} partes, todas las funciones con su rango exacto",
               reales <= vistas, sorted(reales - vistas)[:3])
    else:
        espera(f"{os.path.basename(ruta)} ({lenguaje}): {len(entradas)} partes", True)

api = os.path.join(EJEMPLOS, "api.php")
_, lineas_api, _ = s._leer(api)
mapa_api = s._mapa(lineas_api, "php")
resp = [e for e in mapa_api if "function biblioteca_prestar" in e.texto]
espera("api.php: biblioteca_prestar esta en el mapa y acaba en una '}' sin sangria",
       len(resp) == 1 and lineas_api[resp[0].fin - 1] == "}", resp)
clase = [e for e in mapa_api if e.texto.startswith("class Rutas")]
metodos = [e for e in mapa_api if e.nivel == 1 and "public function" in e.texto]
espera("api.php: la clase Rutas y sus dos metodos, dentro de ella",
       len(clase) == 1 and len(metodos) == 2 and all(clase[0].ini < m.ini and m.fin < clase[0].fin for m in metodos),
       (clase, metodos))

print("\n== Recorrido del codigo: llaves dentro de cadenas, comentarios y casos raros")
for caso, lenguaje, codigo, cierre, dentro in [
    ("una llave dentro de una cadena con comilla escapada no cuenta", "javascript",
     ['const s = "a \\" { b";', "function f() {", "  return 1;", "}"], {1: 3}, set()),
    ("un comentario /* */ de varias lineas con llaves no cuenta", "javascript",
     ["/* {", " } */", "function g() {", "}"], {2: 3}, {1}),
    ("una cadena `...` de varias lineas con llaves no cuenta", "javascript",
     ["const t = `a {", "b }`;", "if (x) {", "}"], {2: 3}, {1}),
    ("Rust: 'a es un tiempo de vida (no abre una cadena)", "rust",
     ["fn f<'a>(x: &'a str) -> &'a str {", "    x", "}"], {0: 2}, set()),
    ("Rust: '{' es un caracter (la llave no cuenta)", "rust", ["fn g() {", "    let c = '{';", "}"], {0: 2}, set()),
    ("CSS: // no es un comentario (url(//cdn/...))", "css", ["a {", "  background: url(//cdn/x.png);", "}"], {0: 2}, set()),
    ("PHP: # es un comentario", "php", ["# {", "function h() {", "}"], {1: 2}, set()),
]:
    c, _, d = s._estructura(codigo, lenguaje)
    espera(caso, (c, d) == (cierre, dentro), (c, d))

print("\n== Salida de mapa_archivo (muestras)")
for nombre in ("api.php", "Catalogo.jsx", "estilos.css", "NOTAS.md", "carga_masiva.txt", "bundle.min.js", "datos.json"):
    ruta = next((a for a in ARCHIVOS if os.path.basename(a) == nombre), None)
    if ruta:
        salida = s.mapa_archivo(ruta)
        print("\n".join(salida.splitlines()[:14]), "\n   ...", f"({len(salida)} caracteres en total)\n")

print("\n== buscar_en_archivo")
r = s.buscar_en_archivo(api, r"biblioteca_texto_error\(", lineas_contexto=1, max_resultados=3)
print(r[:1500])
espera("busca con contexto, marca las lineas que coinciden y dice en que funcion estan",
       re.search(r"^>\d+\| ", r, re.M) and "(en: " in r and "apariciones" in r, r[:200])
espera("patron no valido -> ERROR claro", s.buscar_en_archivo(api, "(").startswith("ERROR: patron no valido"))
espera("sin coincidencias -> 0 lineas", s.buscar_en_archivo(api, "zzzz_no_existe").startswith("0 lineas"))
r = s.buscar_en_archivo(MINIFICADO, "prestar", max_resultados=2)
larga = max(len(l) for l in r.splitlines())
espera("en un minificado recorta la linea alrededor de la coincidencia", larga < s.MAX_LINEA + 120, larga)

print("\n== Lectura: codificaciones, binarios, vacios y rutas")
tmp = tempfile.mkdtemp()
def archivo(nombre, datos):
    p = os.path.join(tmp, nombre)
    with open(p, "wb") as f:
        f.write(datos)
    return p
p = archivo("utf16.txt", "hola\r\nadiós\r\n".encode("utf-16"))
_, l, c = s._leer(p)
espera("UTF-16 con BOM (PowerShell 5.1) -> 2 lineas, utf-16", l == ["hola", "adiós"] and c == "utf-16", (l, c))
p = archivo("ansi.txt", "año\nñu\n".encode("cp1252"))
_, l, c = s._leer(p)
espera("ANSI (cp1252) -> se lee bien", l == ["año", "ñu"] and c == "cp1252", (l, c))
p = archivo("bom.txt", "\ufeffuno\ndos".encode("utf-8"))
_, l, c = s._leer(p)
espera("UTF-8 con BOM y sin salto final -> sin BOM, 2 lineas", l == ["uno", "dos"] and c == "utf-8", (l, c))
espera("binario -> ERROR que explica que hay que pasarlo a texto",
       "binario" in s.mapa_archivo(archivo("x.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00")))
pdf = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Length 900 /Filter /FlateDecode >>\nstream\n" + bytes(range(256)) * 4
espera("PDF normal -> ERROR que dice que es un PDF y como pasarlo a texto",
       "es un PDF" in s.mapa_archivo(archivo("normal.pdf", pdf)) and "pdftotext" in s.mapa_archivo(archivo("normal.pdf", pdf)))
metadatos = (b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Metadata >>\nstream\n<x:xmpmeta>"
             + b'<rdf:Description dc:title="Informe de la biblioteca"/>\n' * 300 + b"</x:xmpmeta>\nendstream\n")
r = s.mapa_archivo(archivo("con_metadatos.pdf", metadatos + bytes(range(256)) * 4))
espera("PDF con 16 KB de texto delante (sin nulos en los primeros 8 KB) -> tambien lo reconoce",
       b"\x00" not in metadatos and r.startswith("ERROR:") and "es un PDF" in r, r[:200])
espera("PDF sin extension .pdf -> lo reconoce igual (por como empieza)",
       "es un PDF" in s.mapa_archivo(archivo("descarga", metadatos + bytes(range(256)))))
espera("vacio -> ERROR", "vacio" in s.mapa_archivo(archivo("vacio.txt", b"\n\n  \n")))
espera("no existe -> ERROR con la ruta", s.mapa_archivo(os.path.join(tmp, "no.txt")).startswith("ERROR: no existe"))
r = s.mapa_archivo(tmp)
espera("una carpeta -> ERROR que dice que es una carpeta (no que no existe)",
       r.startswith("ERROR:") and "es una carpeta" in r and "no existe" not in r, r)
espera("ruta entre comillas simples (como la pone PowerShell) -> se lee",
       not s.mapa_archivo(f"'{api}'").startswith("ERROR"), s.mapa_archivo(f"'{api}'")[:200])


def sin_permiso(*args, **kwargs):
    raise PermissionError(13, "Permission denied")


s.open = sin_permiso  # el open del servidor: como un archivo bloqueado por otro programa
r = s.buscar_en_archivo(api, "prestar")
del s.open
espera("sin permiso o bloqueado -> ERROR en castellano que lo explica",
       r.startswith("ERROR: no puedo abrir") and "bloqueado" in r, r)
sql = archivo("volcado.sql", ("CREATE TABLE `socios` (\n  id int\n);\n"
                              + "".join(f"INSERT INTO `socios` VALUES ({i});\n" for i in range(500))
                              + "INSERT INTO `libros` VALUES (1);\n").encode())
m = s.mapa_archivo(sql)
espera("volcado SQL: junta las INSERT seguidas de la misma tabla", "(500 sentencias)" in m and "libros" in m, m[-300:])
log = archivo("app.log", ("2026-11-14 10:00 INFO arranca\n" * 50 + "2026-11-14 10:01 ERROR fallo\n"
                          + "2026-11-14 10:02 WARNING lento\n").encode())
m = s.mapa_archivo(log)
espera("log: cuenta las lineas de ERROR y AVISO con la primera",
       "ERROR: 1 lineas (la primera, L51)" in m and "AVISO: 1 lineas (la primera, L52)" in m, m)
calculos = []
mapa_real = s._mapa
s._mapa = lambda lineas, lenguaje: calculos.append(lenguaje) or mapa_real(lineas, lenguaje)
recordado = archivo("recordado.py", b"def uno():\n    return 1\n")
s.mapa_archivo(recordado)
s.buscar_en_archivo(recordado, "return")
r = s.buscar_en_archivo(recordado, "uno")
espera("el mapa se calcula una vez: el mapa y dos busquedas en el mismo archivo lo reutilizan",
       len(calculos) == 1 and "(en: def uno():" in r, (calculos, r))
with open(recordado, "w") as f:
    f.write("def dos():\n    return 2\n\n\ndef tres():\n    return 3\n")
r = s.buscar_en_archivo(recordado, "return 3")
espera("si el archivo cambia, el mapa se rehace (y la busqueda dice la funcion nueva)",
       len(calculos) == 2 and "(en: def tres():" in r, (calculos, r))
for i in range(s.MAPAS_GUARDADOS + 5):
    s.mapa_archivo(archivo(f"muchos{i}.py", f"def f{i}():\n    pass\n".encode()))
espera(f"no se acumulan mapas: como mucho los de {s.MAPAS_GUARDADOS} archivos", len(s._mapas) == s.MAPAS_GUARDADOS,
       len(s._mapas))
s._mapa = mapa_real
codigo = archivo("errores.py", b'ERROR = "algo ha fallado"\n\n\ndef avisar():\n    raise ValueError(ERROR)\n')
m = s.mapa_archivo(codigo)
espera("en codigo no busca niveles de log (aunque salga la palabra ERROR)", "Niveles de log" not in m, m)

print("\n== Ollama falso: localizar_en_archivo y preguntar_a_archivo")
llamadas = []
CLAVE = re.compile(r"biblioteca_texto_error|cupo", re.I)

def ollama_falso(ruta, datos):
    prompt = datos["prompt"]
    llamadas.append(prompt)
    numeradas = re.findall(r"^(\d+)\| (.*)$", prompt, re.M)
    if "Que lineas de este fragmento" in prompt:
        hits = [n for n, t in numeradas if CLAVE.search(t)]
        respuesta = ", ".join(hits) if hits else "NINGUNA"
    elif "Anota solo lo que dice este fragmento" in prompt:
        hits = [n for n, t in numeradas if CLAVE.search(t)]
        respuesta = f"El texto de error sale de biblioteca_texto_error [L{hits[0]}]." if hits else "NADA"
    elif "NOTAS SOBRE CADA PARTE" in prompt:
        citas = re.findall(r"\[L\d+\]", prompt)
        respuesta = "Resumen: " + " ".join(citas) + " y un dato inventado [L99999]."
    else:
        respuesta = "Respuesta directa [L1]."
    return {"response": respuesta, "prompt_eval_count": len(prompt) // 3, "done_reason": "stop"}

s._post = ollama_falso
s.OLLAMA = "http://127.0.0.1:9"  # nada del Ollama de verdad en estas pruebas (ni para ver si la grafica esta ocupada)
s._preparar = lambda: None  # los ajustes de la prueba, sin proyecto.yaml ni Ollama de verdad
s.CHARS_POR_BLOQUE = 3000  # bloques pequenos para que api.php salga en varios
r = s.localizar_en_archivo(api, "donde se elige el texto de error?")
print(r[:1400])
hits = [n for n, l in enumerate(lineas_api, 1) if CLAVE.search(l)]
espera("localizar devuelve las lineas senaladas, literales y con su numero",
       hits and all(f"{n}| {lineas_api[n - 1]}" in r for n in hits),
       [n for n in hits if f"{n}| {lineas_api[n - 1]}" not in r])
espera("localizar dice cuantos bloques ha leido y que nada es generado", "nada generado" in r and "bloques leidos" in r)
antes = len(llamadas)
r = s.localizar_en_archivo(api, "texto de error", filtro=r"cupo")
leidos = len(llamadas) - antes
espera("con filtro solo lee los bloques que lo cumplen", 0 < leidos < len(s._bloques(lineas_api)), leidos)
# Archivos que tardarian demasiado: con un tope de 3 s y 6 s por bloque, api.php (varios bloques) no cabe
limite_antes, s.LIMITE_IA_MIN, s.LENTITUD = s.LIMITE_IA_MIN, 0.05, 1.0
s._ritmo.clear()
antes = len(llamadas)
r = s.localizar_en_archivo(api, "donde se elige el texto de error?")
r2 = s.preguntar_a_archivo(api, "de donde sale el texto de error?")
r3 = s.localizar_en_archivo(api, "texto de error", filtro=".")
espera("si tardaria demasiado no empieza (ni llama a la IA) y dice cuanto tardaria y que usar en su lugar",
       len(llamadas) == antes and all(x.startswith("AVISO: no he empezado") for x in (r, r2, r3))
       and "buscar_en_archivo" in r and "filtro" in r and "leer_todo=true" in r and "minuto" in r, r)
espera("si ya lleva filtro, pide uno mas concreto", "filtro mas concreto" in r3 and "filtro mas concreto" not in r, r3)
r = s.localizar_en_archivo(api, "donde se elige el texto de error?", leer_todo=True)
espera("con leer_todo=true lo lee igualmente", "nada generado" in r and len(llamadas) > antes, r[:200])
r = s.localizar_en_archivo(api, "donde se elige el texto de error?")
espera("despues de leer, usa el ritmo medido en este PC (aqui, el Ollama falso, rapidisimo) y ya no avisa",
       0 < s._ritmo["localizar"] < 1 and "nada generado" in r, (s._ritmo, r[:200]))
s.LIMITE_IA_MIN = limite_antes
s._ritmo.clear()
s.LENTITUD = 2.0
espera("con parte de la IA en el procesador (LENTITUD 2) calcula el doble", s._estimar("preguntar", 6) == 120.0,
       s._estimar("preguntar", 6))
s.LENTITUD = 1.0
espera("dice el tiempo en minutos o en horas", (s._duracion(30), s._duracion(45 * 60), s._duracion(4 * 3600))
       == ("un minuto", "unos 45 minutos", "unas 4 horas"), (s._duracion(30), s._duracion(45 * 60)))
r = s.preguntar_a_archivo(api, "de donde sale el texto de error?")
print(r)
espera("preguntar: la cita inventada [L99999] sale marcada con '?' y avisa",
       "[L99999?]" in r and "marcadas con '?'): 1" in r, r[-400:])
espera("preguntar: las citas buenas quedan sin marcar", re.search(r"\[L\d+\](?!\?)", r) is not None)
espera("preguntar: los bloques sin nada que ver (NADA) no llegan a la fusion",
       "NADA" not in [p for p in llamadas if "NOTAS SOBRE CADA PARTE" in p][-1])
dos_funciones = os.path.join(GENERADOS, "dos_funciones.php")
with open(dos_funciones, "w", encoding="utf-8") as f:
    # el contexto de 2 lineas antes de L8 empieza en L6, el cierre de uno()
    f.write("<?php\nfunction uno()\n{\n    $x = 1;\n    return $x;\n}\nfunction dos() {\n    return cupo();\n}\n")
r = s.buscar_en_archivo(dos_funciones, "cupo")
espera("buscar: la funcion es la de la linea encontrada, no la de las lineas de contexto de antes (que son de otra)",
       "(en: function dos(), L7-L9)" in r and "function uno" not in r, r)
r = s.localizar_en_archivo(dos_funciones, "donde se mira el cupo?")
espera("localizar: igual, la funcion de la linea senalada", "(en: function dos(), L7-L9)" in r
       and "function uno" not in r, r)
s.CHARS_POR_BLOQUE = 100000
r = s.preguntar_a_archivo(api, "que hace?")
espera("archivo de un bloque -> una sola llamada y respuesta con cita valida",
       "bloques: 1" in r and "[L1]" in r and "AVISO" not in r, r[:300])

print("\n== Citas: Python las comprueba con el trozo literal que llevan")
normales = [" ".join(l.split()) for l in lineas_api]
total_api = len(lineas_api)
linea_con = lambda texto: next(n for n, l in enumerate(lineas_api, 1) if texto in l)
deuda, tope = linea_con("biblioteca_deuda($socio) >= MULTA_BLOQUEO"), linea_con("return $hechos < PRESTAMOS_MAX_DIA")
en_el_archivo = lambda a, b: 1 <= a and b <= total_api
for caso, texto, queda, dudosas, corregidas in [
    ("trozo en la linea citada -> la cita vale tal cual",
     f"Bloquea con deuda: `biblioteca_deuda($socio) >= MULTA_BLOQUEO` [L{deuda}]", f"[L{deuda}]", 0, 0),
    ("trozo en otra linea -> Python pone el numero bueno",
     f"- `biblioteca_deuda($socio) >= MULTA_BLOQUEO` [L{deuda + 6}-L{deuda + 15}]", f"[L{deuda}]", 0, 1),
    ("tambien con el trozo detras de la cita",
     f"- [L{tope + 30}] El tope diario: `$hechos < PRESTAMOS_MAX_DIA`", f"[L{tope}]", 0, 1),
    ("trozo que no esta en el archivo -> cita marcada con '?'",
     "Paga la multa con `biblioteca_pagar_multa($socio)` [L200]", "[L200?]", 1, 0),
    ("trozo copiado con cambios: vale el nombre mas largo que lleva",
     f"La deuda: `biblioteca_deuda(socio) >= 5` [L{deuda}]", f"[L{deuda}]", 0, 0),
    ("trozo tan corriente que no dice de que linea es -> como antes", "Usa `$socio` [L300]", "[L300]", 0, 0),
]:
    t, d, c = s._verificar_citas(texto, normales, 1, total_api, en_el_archivo)
    espera(caso, queda in t and (d, c) == (dudosas, corregidas), (t, d, c))
inventadas = "\n".join(f"- [L{135 + 10 * i}-L{144 + 10 * i}] Comprueba la condicion {i}." for i in range(6))
t, d, c = s._verificar_citas(inventadas, normales, 1, total_api, en_el_archivo)
espera("sin trozo, de 10 en 10 y del mismo ancho (lo que se inventaba el modelo) -> todas con '?'",
       (d, c) == (6, 0) and t.count("?]") == 6, t)
t, d, c = s._verificar_citas("- dato [L20-L29]\n- otro [L60-L64]\n- y otro [L100-L119]", normales, 1, total_api,
                             en_el_archivo)
espera("sin trozo y sin ese patron -> como antes", (d, c) == (0, 0) and "?" not in t, t)


def ollama_trozos(ruta, datos):
    prompt = datos["prompt"]
    if "Anota solo" in prompt:  # la nota del bloque que tiene la linea, con el numero mal
        respuesta = (f"Con deuda no presta: `biblioteca_deuda($socio) >= MULTA_BLOQUEO` [L{deuda + 9}]"
                     if "biblioteca_deuda($socio) >= MULTA_BLOQUEO" in prompt else "NADA")
    else:  # la respuesta final copia los trozos y las citas de las notas
        respuesta = "Resumen: " + " ".join(re.findall(r"`[^`]+` \[L\d+\]", prompt))
    return {"response": respuesta, "prompt_eval_count": len(prompt) // 3, "done_reason": "stop"}


s._post = ollama_trozos
s.CHARS_POR_BLOQUE = 3000
r = s.preguntar_a_archivo(api, "cuando no se presta un libro?")
espera("preguntar: la nota cita mal, Python la corrige, la respuesta la copia bien y lo dice",
       f"[L{deuda}]" in r and f"[L{deuda + 9}]" not in r and "Python ha corregido 1 cita" in r and "AVISO" not in r, r)

print("\n== Lo que lee el agente vale para Claude Code y para Codex")
for nombre, funcion in sorted(s.mcp.herramientas.items()):
    doc = funcion.__doc__ or ""
    espera(f"{nombre}: si explica como leer un trozo, lo explica para los dos",
           "Read" not in doc or ("Claude Code" in doc and "Codex" in doc), doc[:300])
espera("mapa_archivo: al final dice como leer un rango en los dos", "Codex" in s.mapa_archivo(api).splitlines()[-1])


def ollama_marca(cada):
    """Un Ollama falso que senala una de cada 'cada' lineas de cada bloque (con 1, el bloque entero)."""
    def responder(ruta, datos):
        m = re.search(r"\(de la (\d+) a la (\d+)\)", datos["prompt"])
        if not m:  # la segunda pasada, la que afina los tramos largos: no se aclara
            respuesta = "NINGUNA"
        elif cada == 1:
            respuesta = f"{m.group(1)}-{m.group(2)}"
        else:
            respuesta = ", ".join(str(n) for n in range(int(m.group(1)), int(m.group(2)) + 1) if n % cada == 0)
        return {"response": respuesta or "NINGUNA", "prompt_eval_count": len(datos["prompt"]) // 3,
                "done_reason": "stop"}
    return responder


s._post = ollama_marca(1)
r = s.localizar_en_archivo(api, "todo")
espera("localizar: si un rango es demasiado largo, dice como leer el resto en los dos",
       "rango largo" in r and "Codex" in r, r[-300:])
s._post = ollama_marca(50)  # unos 340 rangos: el doble de lo que cabe
r = s.localizar_en_archivo(DATOS, "una de cada cincuenta")
espera("localizar: si no cabe todo, dice como leer lo que falta en los dos", "tope de salida" in r and "Codex" in r,
       r[-300:])

print("\n== Truncado y cache de Ollama")
cuenta = {"n": 0}
def cache_falsa(ruta, datos):
    cuenta["n"] += 1
    leidos = 5 if cuenta["n"] == 1 else len(datos["prompt"]) // 3   # 1a: cache; 2a: lo lee entero
    return {"response": "vale", "prompt_eval_count": leidos, "done_reason": "stop"}
s._post = cache_falsa
espera("si cuenta pocos tokens (cache), repite una vez y sigue", s._llamar("x" * 6000, 10) == "vale" and cuenta["n"] == 2)
s._post = lambda ruta, datos: {"response": "x", "prompt_eval_count": 5, "done_reason": "stop"}
try:
    s._llamar("x" * 6000, 10)
    espera("si tras repetir sigue leyendo poco -> ERROR de truncado", False)
except s.ErrorAlreaidy as e:
    espera("si tras repetir sigue leyendo poco -> ERROR de truncado", "corto el texto" in str(e), e)
s._post = lambda ruta, datos: {"response": "media", "prompt_eval_count": 9999, "done_reason": "length"}
espera("respuesta final cortada por el tope -> lo avisa", "AVISO: respuesta cortada" in s._llamar("x", 10, final=True))

print("\n== Grafica ocupada: si parte de la IA ha ido al procesador, avisa y la saca de la grafica")


class OllamaCargado:
    """Lo que dice Ollama de lo que tiene cargado: el modelo, cuanto ocupa y cuanto de eso esta en la grafica."""
    nombre_completo = staticmethod(s.ollama_local.nombre_completo)

    def __init__(self, en_grafica_gb, total_gb=5.0, modelo="qwen2.5-coder:7b"):
        self.lista = [{"name": modelo, "model": modelo, "size": int(total_gb * 2**30),
                       "size_vram": int(en_grafica_gb * 2**30)}]
        self.liberados = []

    def cargados(self, base):
        return self.lista

    def liberar(self, base, modelo):
        self.liberados.append(modelo)


guardado = (s.ollama_local, s.MODELO, s.GRAFICA_ESPERADA, s.CHARS_POR_BLOQUE)
s.MODELO, s.GRAFICA_ESPERADA = "qwen2.5-coder:7b", 1.0
s.ollama_local = o = OllamaCargado(5.0)
espera("entera en la grafica: sin aviso", s._aviso_grafica() == "" and not o.liberados)
s.ollama_local = o = OllamaCargado(2.5)
r = s._aviso_grafica()
espera("solo la mitad en la grafica (un juego abierto): avisa, dice cuanto mas lenta y la saca de la grafica",
       "50 %" in r and "juego" in r and "veces mas lenta" in r and o.liberados == ["qwen2.5-coder:7b"], r)
s.GRAFICA_ESPERADA = 24 / 28
s.ollama_local = OllamaCargado(4.3)
espera("grafica de 6 GB con sus 24 de 28 capas (lo esperado): sin aviso", s._aviso_grafica() == "")
s.ollama_local = OllamaCargado(2.0)
espera("grafica de 6 GB con menos de lo esperado: avisa", "AVISO" in s._aviso_grafica())
s.GRAFICA_ESPERADA = 0.0
s.ollama_local = o = OllamaCargado(0.0)
espera("IA forzada sin grafica que llegue: no avisa (ya se sabe que va por el procesador)",
       s._aviso_grafica() == "" and not o.liberados)
s.GRAFICA_ESPERADA = 1.0
s.ollama_local = OllamaCargado(2.5, modelo="otro:1b")
espera("si el modelo no esta cargado (o el cargado es otro), no avisa", s._aviso_grafica() == "")
s._post, s.CHARS_POR_BLOQUE = ollama_falso, 3000
s.ollama_local = OllamaCargado(2.5)
s._ritmo.clear()
r = s.localizar_en_archivo(api, "donde se elige el texto de error?")
r2 = s.preguntar_a_archivo(api, "de donde sale el texto de error?")
espera("localizar y preguntar con la grafica ocupada: la respuesta lleva el aviso al final y no apuntan ese ritmo",
       r.endswith("hay sitio.]") and r2.endswith("hay sitio.]") and not s._ritmo, (r[-200:], r2[-200:], s._ritmo))
s.ollama_local, s.MODELO, s.GRAFICA_ESPERADA, s.CHARS_POR_BLOQUE = guardado

print("\n== Errores reales de HTTP (servidor de pruebas local)")
import importlib
s = importlib.reload(s)
preparar_de_verdad = s._preparar  # se prueba aparte, con archivos temporales y Ollama simulado
s._preparar = lambda: None
class Falso(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        cuerpo = json.dumps({"error": "model 'qwen2.5-coder:7b' not found"}).encode()
        self.send_response(404); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(cuerpo)
    def log_message(self, *a):
        pass
srv = http.server.HTTPServer(("127.0.0.1", 0), Falso)
threading.Thread(target=srv.serve_forever, daemon=True).start()
s.OLLAMA = f"http://127.0.0.1:{srv.server_address[1]}"
r = s.preguntar_a_archivo(api, "que hace?")
espera("modelo que no esta en Ollama -> dice como descargarlo", "ollama pull" in r, r)
srv.shutdown()
s.OLLAMA = "http://127.0.0.1:9"
r = s.localizar_en_archivo(api, "algo")
espera("Ollama apagado -> ERROR que lo dice", r.startswith("ERROR: no se pudo hablar con Ollama"), r)

print("\n== proyecto.yaml (seccion alreaidy) y analizar_grafica.py")
from alreaidy import grafica as g  # noqa: E402
todos = {m[0] for m in g.MODELOS}
nvidia = lambda vram, uso: {"nombre": "NVIDIA de prueba", "vram_gb": vram, "en_uso_gb": uso, "tipo": "nvidia"}
# Requisitos (medido el 29-11-2026): la IA es siempre el 7b; con 8 GB o mas, entero en la grafica; de 6 a 8 GB,
# las capas que quepan dejando 1,5 GB libres; con menos, sin IA.
for vram, nivel, capas in [(24.0, "rapida", 28), (12.0, "rapida", 28), (8.0, "rapida", 28), (7.96, "rapida", 28),
                           (6.0, "algo_lenta", 24), (5.9, "algo_lenta", 24), (4.0, "sin_ia", 0), (2.0, "sin_ia", 0)]:
    r = g.recomendar(nvidia(vram, 0.2), todos)
    modelo = "ninguno" if nivel == "sin_ia" else "qwen2.5-coder:7b"
    espera(f"grafica de {vram:g} GB -> {nivel}: {modelo}, {capas} de 28 capas en la grafica, con 1,5 GB libres",
           (r["modelo"], r["nivel"], r["capas_grafica"]) == (modelo, nivel, capas)
           and r["uso_estimado_gb"] <= max(0.0, vram - 1.5) and "paralelo" not in r, r)
r = g.recomendar(nvidia(6.0, 0.2), todos)
espera("con 6 GB dice cuanto mas lenta ira (un 20 %) y que con 8 GB cabria entera",
       "algo mas lenta" in r["motivo"] and "20 %" in r["motivo"] and "8,0 GB" in r["motivo"], r["motivo"])
r = g.recomendar(nvidia(4.0, 0.1), todos)
espera("con 4 GB: sin IA, explicando el minimo (6 GB, recomendado 8) y que el mapa y la busqueda van igual",
       "No compatible" in r["motivo"] and "4,0 GB" in r["motivo"] and "6,0 GB" in r["motivo"]
       and "8,0 GB" in r["motivo"] and "mapa_archivo" in r["motivo"], r["motivo"])
r = g.recomendar(nvidia(8.0, 3.0), todos)
espera("lo que la grafica tiene en uso al analizar (un juego abierto) no cambia la recomendacion",
       (r["modelo"], r["capas_grafica"]) == ("qwen2.5-coder:7b", 28), r)
r = g.recomendar({"nombre": "VMware SVGA 3D", "vram_gb": 0.0, "en_uso_gb": 0.0, "tipo": "otra"}, todos)
espera("sin grafica dedicada -> sin IA", r["modelo"] == "ninguno" and "dedicada" in r["motivo"], r)
r = g.recomendar(nvidia(8.0, 0.2), {"qwen2.5-coder:3b"})
espera("aunque tenga un modelo mas pequeno descargado, recomienda el 7b (los pequenos no sirven para preguntar)",
       r["modelo"] == "qwen2.5-coder:7b" and not r["instalado"], r)
espera("lentitud medida: 28 capas 1x, 21 capas 1,28x, 0 capas 9,3x; entre medias, la recta",
       (g.lentitud(28), g.lentitud(21), g.lentitud(0)) == (1.0, 1.28, 9.3) and 1.0 < g.lentitud(24) < 1.28,
       [g.lentitud(c) for c in (28, 24, 21, 0)])

print("\n== Graficas que no son NVIDIA (o NVIDIA sin nvidia-smi): lo que dice Windows")
adaptador = lambda nombre, fabricante, gb: {"nombre": nombre, "fabricante": fabricante, "bytes": int(gb * 2**30)}
for caso, adaptadores, tipo, vram in [
    ("portatil como este, Intel UHD + RTX 5050, sin nvidia-smi: la RTX",
     [adaptador("Intel(R) UHD Graphics", "intel", 2.0), adaptador("NVIDIA GeForce RTX 5050 Laptop GPU", "nvidia", 7.96)],
     "nvidia", 7.96),
    ("AMD RX 7800 XT con la integrada del Ryzen: la RX",
     [adaptador("AMD Radeon(TM) Graphics", "amd", 0.5), adaptador("AMD Radeon RX 7800 XT", "amd", 16.0)], "amd", 16.0),
    ("AMD Radeon RX 6600M de portatil", [adaptador("AMD Radeon RX 6600M", "amd", 8.0)], "amd", 8.0),
    ("AMD Radeon PRO W7600", [adaptador("AMD Radeon PRO W7600", "amd", 8.0)], "amd", 8.0),
    ("Intel Arc B580", [adaptador("Intel(R) Arc(TM) B580 Graphics", "intel", 12.0)], "intel", 12.0),
    ("Intel Arc A770 con la integrada Intel UHD: la Arc",
     [adaptador("Intel(R) UHD Graphics 770", "intel", 2.0), adaptador("Intel(R) Arc(TM) A770 Graphics", "intel", 16.0)],
     "intel", 16.0),
    ("solo la integrada Radeon 780M, aunque tenga 4 GB reservados", [adaptador("AMD Radeon 780M Graphics", "amd", 4.0)],
     "integrada", 0.0),
    ("Radeon RX Vega 10 es la integrada de un Ryzen", [adaptador("AMD Radeon(TM) RX Vega 10 Graphics", "amd", 2.0)],
     "integrada", 0.0),
    ("Intel Arc Graphics (sin modelo) es la integrada de un portatil", [adaptador("Intel(R) Arc(TM) Graphics", "intel", 0.1)],
     "integrada", 0.0),
    ("Intel Arc 140V es integrada", [adaptador("Intel(R) Arc(TM) 140V GPU (16GB)", "intel", 0.1)], "integrada", 0.0),
    ("una de otro fabricante (maquina virtual)", [adaptador("VMware SVGA 3D", "", 0.1)], "otra", 0.0),
    ("ninguna", [], "ninguna", 0.0),
]:
    e = g.elegir_grafica(adaptadores)
    espera(f"{caso} -> {tipo}", e["tipo"] == tipo and abs(e["vram_gb"] - vram) < 0.01 and e["medido"] is False, e)
amd = {"nombre": "AMD Radeon RX 6600M", "vram_gb": 8.0, "en_uso_gb": 0.0, "tipo": "amd", "medido": False}
r = g.recomendar(amd, todos)
espera("AMD de 8 GB -> lo mismo que una NVIDIA de 8 GB, avisando de que esta sin probar (va con Vulkan)",
       (r["modelo"], r["nivel"], r["capas_grafica"]) == ("qwen2.5-coder:7b", "rapida", 28)
       and "Sin probar" in r["motivo"] and "Vulkan" in r["motivo"], r)
r = g.recomendar(dict(amd, nombre="Intel(R) Arc(TM) A580 Graphics", vram_gb=8.0, tipo="intel"), todos)
espera("Intel Arc de 8 GB -> igual, tambien sin probar", r["nivel"] == "rapida" and "Sin probar" in r["motivo"], r)
r = g.recomendar(nvidia(8.0, 0.2), todos)
espera("NVIDIA no lleva el aviso de sin probar", "Sin probar" not in r["motivo"], r["motivo"])
r = g.recomendar(dict(amd, nombre="AMD Radeon RX 550", vram_gb=2.0), todos)
espera("una AMD dedicada de 2 GB -> sin IA, diciendo cuanta tiene", r["modelo"] == "ninguno" and "2,0 GB" in r["motivo"], r)
r = g.recomendar({"nombre": "AMD Radeon 780M Graphics", "vram_gb": 0.0, "en_uso_gb": 0.0, "tipo": "integrada"}, todos)
espera("solo integrada -> sin IA, y dice que es integrada", r["modelo"] == "ninguno" and "integrada" in r["motivo"], r)
real = g.detectar_grafica()
if os.name == "nt" and real["tipo"] == "nvidia" and real.get("medido", True):
    windows = g.elegir_grafica(g._adaptadores_windows())
    espera(f"en este PC, Windows ve la misma grafica que nvidia-smi ({real['nombre']}, {real['vram_gb']:.1f} GB)",
           windows["nombre"] == real["nombre"] and abs(windows["vram_gb"] - real["vram_gb"]) < 0.25, windows)
else:
    print("  (este PC no tiene NVIDIA con nvidia-smi: no hay con que comparar lo que dice Windows)")

base = 'nombre: "X"\nestado: desarrollo       # idea | desarrollo\ndescripcion: "algo"\nrepositorio: ""\n'
grafica = nvidia(8.0, 0.2)
for salto in ("\n", "\r\n"):
    tipo = "CRLF" if salto == "\r\n" else "LF"
    ficha = archivo(f"ficha_{tipo}.yaml", base.replace("\n", salto).encode())
    rec = g.recomendar(grafica, todos)
    g.guardar_seccion(ficha, g.leer_seccion(ficha), grafica, rec)
    texto = open(ficha, encoding="utf-8", newline="").read()
    espera(f"guardar ({tipo}): lo que habia queda igual y la seccion va al final, una vez",
           texto.startswith(base.replace("\n", salto)) and texto.count(g.INICIO) == 1 and texto.count(g.FIN) == 1
           and ("\r\n" in texto) == (salto == "\r\n"), texto[:160])
    sec = g.leer_seccion(ficha)
    espera(f"leer ({tipo}): 'auto' y la recomendacion, con numeros y si/no de verdad",
           sec.get("modelo") == "auto" and sec["recomendado"]["modelo"] == "qwen2.5-coder:7b"
           and sec["recomendado"]["capas_grafica"] == 28 and sec["recomendado"]["instalado"] is True
           and sec["grafica"]["vram_gb"] == 8.0, sec)
with open(ficha, encoding="utf-8", newline="") as f:
    texto = f.read().replace("  modelo: auto", '  modelo: "qwen2.5-coder:3b"', 1)
with open(ficha, "w", encoding="utf-8", newline="") as f:
    f.write(texto)
g.guardar_seccion(ficha, g.leer_seccion(ficha), grafica, rec)
texto = open(ficha, encoding="utf-8", newline="").read()
espera("volver a analizar respeta el modelo que elegiste y no duplica la seccion",
       g.leer_seccion(ficha).get("modelo") == "qwen2.5-coder:3b" and texto.count(g.INICIO) == 1, g.leer_seccion(ficha))
arriba = {m.group(1): m.group(2) for m in (re.match(r"^([a-z_]+):\s*(.*)$", l, re.I) for l in texto.splitlines()) if m}
espera("aos.js (que solo lee lo que no tiene sangria) sigue viendo lo mismo, mas 'alreaidy' vacio",
       set(arriba) == {"nombre", "estado", "descripcion", "repositorio", "alreaidy"} and arriba["estado"].startswith("desarrollo")
       and arriba["alreaidy"] == "", arriba)

print("\n== Preparacion automatica del servidor, con la grafica y Ollama simulados")
con_ao, sin_ao, con_pip = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
for carpeta in (con_ao, sin_ao):  # copias con carpeta propia: un clon o un zip de Alreaidy
    shutil.copy(os.path.join(RAIZ, "pyproject.toml"), carpeta)
with open(os.path.join(con_pip, "pyproject.toml"), "w") as f:  # site-packages, con el que se ha dejado otro paquete
    f.write('[project]\nname = "otro"\ndependencies = ["alreaidy"]\n')
for carpeta in (con_ao, con_pip):
    with open(os.path.join(carpeta, "proyecto.yaml"), "w") as f:
        f.write('nombre: "X"\n')
espera("una copia con carpeta propia guarda los ajustes en ella: en proyecto.yaml con Agentic OS y, sin el, en alreaidy.yaml",
       g.ruta_config(con_ao) == os.path.join(con_ao, "proyecto.yaml")
       and g.ruta_config(sin_ao) == os.path.join(sin_ao, "alreaidy.yaml"), (g.ruta_config(con_ao), g.ruta_config(sin_ao)))
local_antes, os.environ["LOCALAPPDATA"] = os.environ.get("LOCALAPPDATA"), os.path.join(con_pip, "Local")
ruta_pip = g.ruta_config(con_pip)
espera("instalado con pip, en %LOCALAPPDATA%\\Alreaidy, y nunca en la carpeta de los paquetes de Python",
       ruta_pip == os.path.join(con_pip, "Local", "Alreaidy", "alreaidy.yaml"), ruta_pip)
g.guardar_seccion(ruta_pip, {}, nvidia(8.0, 0.2), g.recomendar(nvidia(8.0, 0.2), todos))
espera("y esa carpeta se crea sola", g.leer_seccion(ruta_pip)["recomendado"]["modelo"] == "qwen2.5-coder:7b")
if local_antes is None:
    del os.environ["LOCALAPPDATA"]
else:
    os.environ["LOCALAPPDATA"] = local_antes
config = os.path.join(sin_ao, "alreaidy.yaml")
g.ruta_config = lambda carpeta=None: config
g.detectar_grafica = lambda: nvidia(8.0, 0.2)
g.modelos_instalados = lambda: todos
ollama_real, s.ollama_local = s.ollama_local, None  # primero, solo los ajustes
s._revisada = False
preparar_de_verdad()
texto = open(config, encoding="utf-8").read() if os.path.isfile(config) else ""
espera("recien instalado, sin Agentic OS: crea alreaidy.yaml con la recomendacion y la usa",
       texto.startswith("# Ajustes de Alreaidy") and g.INICIO in texto
       and (s.MODELO, s.NUM_CTX, s.PARALELO) == ("qwen2.5-coder:7b", 8192, 1), texto[:200])
with open(config, encoding="utf-8") as f:
    texto = f.read().replace('"NVIDIA de prueba"', '"Otra grafica"').replace("vram_gb: 8.0", "vram_gb: 4.0")
with open(config, "w", encoding="utf-8") as f:
    f.write(texto)
s._revisada = False
preparar_de_verdad()
espera("si cambia la grafica (otro PC), lo nota y vuelve a analizar",
       g.leer_seccion(config)["grafica"]["nombre"] == "NVIDIA de prueba", g.leer_seccion(config).get("grafica"))
with open(config, encoding="utf-8") as f:
    texto = f.read().replace("  modelo: auto", '  modelo: "qwen2.5-coder:3b"', 1)
with open(config, "w", encoding="utf-8") as f:
    f.write(texto)
preparar_de_verdad()
espera("usa el modelo elegido en el archivo y, en lo que es 'auto', lo recomendado (sin decir capas: es otro)",
       (s.MODELO, s.NUM_CTX, s.PARALELO, s.NUM_GPU) == ("qwen2.5-coder:3b", 8192, 1, None),
       (s.MODELO, s.NUM_CTX, s.PARALELO, s.NUM_GPU))
os.environ["ALREAIDY_MODELO"] = "otro:1b"
preparar_de_verdad()
espera("la variable ALREAIDY_MODELO manda sobre el archivo", s.MODELO == "otro:1b", s.MODELO)
del os.environ["ALREAIDY_MODELO"]


def lo_que_se_envia():
    """Las opciones que le llegarian a Ollama en una llamada al modelo."""
    enviado, post_real = {}, s._post
    s._post = lambda ruta, datos: enviado.update(datos) or {"response": "vale", "prompt_eval_count": 10**6}
    try:
        s._llamar("hola", 10)
    finally:
        s._post = post_real
    return enviado["options"]


def con_grafica(vram, eleccion=None):
    """alreaidy.yaml como lo dejaria el analisis de una grafica NVIDIA de vram GB."""
    g.detectar_grafica = lambda: nvidia(vram, 0.2)
    g.guardar_seccion(config, eleccion or {}, nvidia(vram, 0.2), g.recomendar(nvidia(vram, 0.2), todos))


con_grafica(6.0)
s._revisada = True
preparar_de_verdad()
opciones = lo_que_se_envia()
espera("grafica de 6 GB: le pide a Ollama 24 capas en la grafica (num_gpu) y el resto al procesador",
       (s.MODELO, s.NUM_GPU, opciones.get("num_gpu")) == ("qwen2.5-coder:7b", 24, 24), (s.MODELO, s.NUM_GPU, opciones))
con_grafica(8.0)
preparar_de_verdad()
espera("con 8 GB cabe entera: no le dice nada de capas a Ollama", s.NUM_GPU is None and "num_gpu" not in lo_que_se_envia())
with open(config, encoding="utf-8") as f:
    texto = f.read().replace('    nivel: "rapida"', "    paralelo: 2")  # como la dejaba la version anterior
with open(config, "w", encoding="utf-8") as f:
    f.write(texto)
s._revisada = False
preparar_de_verdad()
espera("una recomendacion de la version anterior (sin 'nivel', con 'paralelo') se rehace sola",
       g.leer_seccion(config)["recomendado"].get("nivel") == "rapida"
       and "paralelo" not in g.leer_seccion(config)["recomendado"] and s.PARALELO == 1, g.leer_seccion(config))

con_grafica(4.0)
try:
    preparar_de_verdad()
    error = ""
except s.ErrorAlreaidy as e:
    error = str(e)
espera("sin IA (4 GB): si se llaman, las herramientas con IA dicen que esta desactivada y como activarla",
       "desactivada" in error and "mapa_archivo" in error and "conversacion nueva" in error, error)
espera("sin IA: al arrancar, el agente no ve las herramientas con IA", s._ia_activada() is False)
os.environ["ALREAIDY_MODELO"] = "qwen2.5-coder:7b"
por_variable = s._ia_activada()
del os.environ["ALREAIDY_MODELO"]
con_grafica(4.0, {"modelo": "qwen2.5-coder:7b"})
a_mano = s._ia_activada()
preparar_de_verdad()
espera("sin IA pero con el 7b elegido a mano (o en ALREAIDY_MODELO): la usa, y Ollama decide cuantas capas caben",
       por_variable and a_mano and (s.MODELO, s.NUM_GPU) == ("qwen2.5-coder:7b", None), (por_variable, a_mano, s.NUM_GPU))
con_grafica(8.0, {"modelo": "ninguno"})
espera("con modelo: ninguno se desactiva aunque la grafica de para ella", s._ia_activada() is False)
con_grafica(4.0)
g.detectar_grafica = lambda: nvidia(8.0, 0.2)  # el mismo Alreaidy, ahora en un PC con grafica de 8 GB
espera("era sin IA y ahora hay una grafica de 8 GB (otro PC): al arrancar lo nota y la activa",
       s._ia_activada() is True and g.leer_seccion(config)["recomendado"]["modelo"] == "qwen2.5-coder:7b")
# como estaba para las pruebas de despues: el 3b elegido a mano
g.guardar_seccion(config, {"modelo": "qwen2.5-coder:3b"}, nvidia(8.0, 0.2), g.recomendar(nvidia(8.0, 0.2), todos))


class OllamaSimulado:
    DESCARGA = ollama_real.DESCARGA
    nombre_completo = staticmethod(ollama_real.nombre_completo)

    def __init__(self, abierto=False, instalado=True, arranca=True, tiene=("qwen2.5-coder:3b",), falla=None):
        self.esta_abierto, self.instalado, self.arranca, self.lista, self.falla = abierto, instalado, arranca, set(tiene), falla
        self.aperturas = 0

    def abierto(self, base):
        return self.esta_abierto

    def ejecutable(self):
        return "ollama.exe" if self.instalado else None

    def abrir(self, base):
        self.aperturas += 1
        self.esta_abierto = self.arranca
        return self.arranca

    def modelos(self, base):
        return set(self.lista)

    def descargar(self, base, modelo):
        if self.falla:
            raise RuntimeError(self.falla)
        yield "pulling manifest", None
        yield "downloading", 50
        self.lista.add(modelo)
        yield "success", 100


def preparar():
    """(None, '') si queda listo; si no, (tipo de aviso, texto) como lo veria Claude."""
    try:
        preparar_de_verdad()
        return None, ""
    except s.ErrorAlreaidy as e:
        return s._fallo(e).split(":")[0], str(e)


def esperar_descarga():
    for _ in range(100):
        if s._descarga.get("terminada"):
            return
        time.sleep(0.05)


import time  # noqa: E402
s.ollama_local = simulado = OllamaSimulado()
espera("Ollama cerrado pero instalado: lo abre solo y sigue", preparar() == (None, "") and simulado.aperturas == 1,
       (preparar(), simulado.aperturas))
s.ollama_local = OllamaSimulado(instalado=False)
tipo, texto = preparar()
espera("sin Ollama instalado: ERROR con el enlace de descarga (y el mapa y la busqueda siguen)",
       tipo == "ERROR" and "ollama.com/download" in texto and "mapa_archivo" in texto, texto)
s.ollama_local = OllamaSimulado(arranca=False)
tipo, texto = preparar()
espera("instalado pero no arranca: ERROR que dice abrirlo a mano", tipo == "ERROR" and "no ha arrancado" in texto, texto)
s.ollama_local = simulado = OllamaSimulado(abierto=True, tiene=())
s._descarga.clear()
tipo, texto = preparar()
espera("falta el modelo: lo descarga en segundo plano y avisa con ESPERA (no es un fallo)",
       tipo == "ESPERA" and "descargando" in texto and "qwen2.5-coder:3b" in texto, (tipo, texto))
esperar_descarga()
espera("al acabar la descarga, la siguiente llamada ya funciona", preparar() == (None, ""), preparar())
s.ollama_local = fallido = OllamaSimulado(abierto=True, tiene=(), falla="sin conexion")
s._descarga.clear()
preparar()
esperar_descarga()
tipo, texto = preparar()
fallido.falla = None  # vuelve la conexion
reintento = preparar()[0]
espera("si la descarga falla: ERROR con el motivo, y la siguiente llamada lo reintenta",
       tipo == "ERROR" and "sin conexion" in texto and reintento == "ESPERA", (tipo, texto, reintento))
s._preparar = preparar_de_verdad
s.ollama_local = OllamaSimulado(abierto=True, tiene=())
s._descarga.clear()
r = s.localizar_en_archivo(api, "algo")
espera("lo que ve Claude mientras se descarga: 'ESPERA: ...'", r.startswith("ESPERA: Alreaidy esta descargando"), r)
s.ollama_local = cerrado = OllamaSimulado()  # instalado y cerrado: abrirlo tardaria
r = s.localizar_en_archivo(os.path.join(tmp, "no.txt"), "algo")
r2 = s.preguntar_a_archivo(tmp, "algo")
r3 = s.localizar_en_archivo(api, "algo", filtro="(")
espera("con IA y una ruta o un filtro mal puestos: lo dice al momento, sin abrir Ollama",
       r.startswith("ERROR: no existe") and "es una carpeta" in r2 and "filtro no valido" in r3
       and cerrado.aperturas == 0, (r, r2, r3, cerrado.aperturas))
s.ollama_local = OllamaSimulado(instalado=False)
r = s.preguntar_a_archivo(os.path.join(tmp, "no.txt"), "algo")
espera("sin Ollama y con la ruta mal: dice lo de la ruta, que es lo que hay que arreglar primero",
       r.startswith("ERROR: no existe"), r)

print("\n== Registro en Codex (su config.toml), con media hora de espera por respuesta")
import tomllib  # noqa: E402
from alreaidy import instalar  # noqa: E402
casa_codex = tempfile.mkdtemp()
codex_antes = os.environ.get("CODEX_HOME")
os.environ["CODEX_HOME"] = casa_codex
config_codex = os.path.join(casa_codex, "config.toml")


def leer_config():
    with open(config_codex, encoding="utf-8", newline="") as f:
        return f.read()


bueno = {"command": instalar.PYTHON, "args": [instalar.SERVIDOR], "startup_timeout_sec": 60,
         "tool_timeout_sec": instalar.CODEX_ESPERA_SEG}
r = instalar.codex()
espera("sin config.toml: lo crea con Alreaidy y media hora de espera",
       r is True and tomllib.loads(leer_config())["mcp_servers"]["alreaidy"] == bueno, leer_config())
previo = ('model = "gpt-5"\r\n\r\n[mcp_servers.otro]\r\ncommand = "otro.exe"\r\n\r\n'
          '[mcp_servers.alreaidy]\r\ncommand = "C:\\\\viejo\\\\python.exe"\r\nargs = ["viejo.py"]\r\n\r\n'
          '[mcp_servers.alreaidy.env]\r\nX = "1"\r\n\r\n[profiles.rapido]\r\nmodel = "o4-mini"\r\n')
with open(config_codex, "w", encoding="utf-8", newline="") as f:
    f.write(previo)
r = instalar.codex()
texto = leer_config()
datos = tomllib.loads(texto)
espera("con uno puesto a mano: lo cambia por el bueno y deja lo demas igual, con los saltos de Windows",
       r is True and datos["mcp_servers"]["alreaidy"] == bueno and datos["mcp_servers"]["otro"] == {"command": "otro.exe"}
       and datos["model"] == "gpt-5" and datos["profiles"]["rapido"] == {"model": "o4-mini"}
       and "\n" not in texto.replace("\r\n", ""), texto)
with open(config_codex + ".antes-de-alreaidy", encoding="utf-8", newline="") as f:
    espera("la primera vez guarda una copia de como estaba", f.read() == previo)
antes = leer_config()
espera("volver a instalar no cambia nada ni duplica el bloque",
       instalar.codex() is True and leer_config() == antes and antes.count(instalar.INICIO_CODEX) == 1)
roto = 'model = "gpt-5\n[sin cerrar\n'
with open(config_codex, "w", encoding="utf-8", newline="") as f:
    f.write(roto)
espera("si su config.toml ya estaba roto, no lo toca", instalar.codex() is False and leer_config() == roto)
ruta_rara = "C:\\Users\\O'Neil\\python.exe"
espera("una ruta con comilla simple tambien queda bien escrita",
       tomllib.loads("x = " + instalar._texto_toml(ruta_rara))["x"] == ruta_rara)
quien, instalar.shutil.which = instalar.shutil.which, lambda nombre: None
os.environ["CODEX_HOME"] = os.path.join(casa_codex, "no-existe")
espera("sin Codex: no cuenta como fallo y no crea nada",
       instalar.codex() is None and not os.path.exists(os.environ["CODEX_HOME"]))
instalar.shutil.which = quien
if codex_antes is None:
    del os.environ["CODEX_HOME"]
else:
    os.environ["CODEX_HOME"] = codex_antes
shutil.rmtree(casa_codex, ignore_errors=True)


def instalar_con(en_claude, en_codex, funciona=True, seguimos=True, con_mcp=True, orden=("instalar",), aviso="",
                 quitado=True):
    """'alreaidy instalar' segun lo que haya salido de cada paso (los pasos, simulados: si no, registrarian
    Alreaidy y pondrian el comando en el PATH de verdad). Devuelve tambien con que se ha llamado a cada paso."""
    import contextlib
    import io
    from alreaidy import comando
    hechos, llamadas = [], {}
    pasos = {"grafica": {}, "aviso_grafica": aviso, "ollama": None, "claude_code": en_claude, "codex": en_codex,
             "comando": True, "prueba": funciona, "quitar_lo_instalado": quitado}
    guardados = {n: getattr(instalar, n) for n in (*pasos, "preguntar")}

    def simulado(n, sale):
        def paso(*a, **k):
            hechos.append(n)
            llamadas[n] = k
            return sale
        return paso
    for n, sale in pasos.items():
        setattr(instalar, n, simulado(n, sale))
    instalar.preguntar = lambda texto, defecto, sin_consola=None: seguimos
    buscar, si_antes = instalar.importlib.util.find_spec, os.environ.pop("ALREAIDY_SI", None)
    if not con_mcp:
        instalar.importlib.util.find_spec = lambda nombre: None
    salida = io.StringIO()
    try:
        with contextlib.redirect_stdout(salida):
            codigo = comando.main(list(orden))
        dice_si = os.environ.get("ALREAIDY_SI") == "1"
    finally:
        instalar.importlib.util.find_spec = buscar
        os.environ.pop("ALREAIDY_SI", None)
        if si_antes is not None:
            os.environ["ALREAIDY_SI"] = si_antes
        for n, f in guardados.items():
            setattr(instalar, n, f)
    return codigo, salida.getvalue(), hechos, dice_si, llamadas


for caso, claude, cdx, codigo, dice in [
    ("solo Claude Code: listo", True, None, 0, "conversacion nueva en Claude Code:"),
    ("solo Codex: listo, no es un fallo no tener Claude Code", None, True, 0, "conversacion nueva en Codex:"),
    ("los dos: listo en los dos", True, True, 0, "en Claude Code o en Codex:"),
    ("ninguno: lo dice y acaba con error", None, None, 1, "ni Claude Code ni Codex"),
    ("uno ha fallado: acaba con error", False, True, 1, "Ha quedado algo por hacer"),
]:
    r = instalar_con(claude, cdx)
    espera(f"alreaidy instalar, {caso}", r[0] == codigo and dice in r[1] and r[2] == [
        "grafica", "aviso_grafica", "ollama", "claude_code", "codex", "comando", "prueba"], r)
r = instalar_con(True, True, seguimos=False)
espera("alreaidy instalar cuenta lo que va a hacer y, si se le dice que no, no toca nada",
       r[0] == 1 and not r[2] and "instala Ollama si no lo tienes (te pregunta antes)" in r[1] and "no se ha tocado nada" in r[1], r)
r = instalar_con(True, True, con_mcp=False)
espera("sin el paquete mcp: no toca nada y da la orden de pip que lo arregla",
       r[0] == 1 and not r[2] and f"{instalar.PYTHON_A_MANO} -m pip install" in r[1], r)
espera("alreaidy instalar si: dice que si a todo; sin el 'si', no",
       instalar_con(True, None, orden=("instalar", "si"))[3] is True and instalar_con(True, None)[3] is False)
r = instalar_con(True, True, aviso="cancelar")
espera("grafica que no llega y cancela: quita lo instalado y no sigue (ni Ollama, ni los agentes, ni el comando)",
       r[0] == 1 and r[2] == ["grafica", "aviso_grafica", "quitar_lo_instalado"] and "Alreaidy quitado" in r[1], r)
r = instalar_con(True, True, aviso="cancelar", quitado=False)
espera("y si no ha podido quitarlo todo, lo dice", r[0] == 1 and "algo por quitar" in r[1], r)
r = instalar_con(True, True, aviso="ia")
espera("si elige la IA igualmente: no le vuelve a preguntar por Ollama (ya sabe lo que se descarga)",
       r[0] == 0 and r[4]["ollama"] == {"ya_elegido": True}, r)
r = instalar_con(True, True, aviso="sin_ia")
espera("si elige sin IA, o la grafica llega: Ollama pregunta como siempre",
       r[0] == 0 and r[4]["ollama"] == {"ya_elegido": False} and instalar_con(True, True)[4]["ollama"] == {"ya_elegido": False}, r)

print("\n== Instalar sin pisar otra instalacion (por ejemplo, la de desarrollo)")
import importlib  # noqa: E402
import io  # noqa: E402
os.environ["ALREAIDY_NOMBRE"] = "alreaidy-prueba"
espera("con ALREAIDY_NOMBRE se registra con otro nombre", instalar._nombre() == "alreaidy-prueba")
importlib.reload(instalar)
con_prueba = instalar.config_codex("")  # el bloque de Codex de una instalacion de prueba
os.environ["ALREAIDY_NOMBRE"] = "mal nombre!"
espera("un nombre raro no vale: se queda 'alreaidy'", instalar._nombre() == "alreaidy")
del os.environ["ALREAIDY_NOMBRE"]
importlib.reload(instalar)
servidores = tomllib.loads(instalar.config_codex(con_prueba))["mcp_servers"]
espera("en Codex, la de prueba y la de siempre conviven: cada una con su bloque",
       set(servidores) == {"alreaidy", "alreaidy-prueba"}, servidores)
stdin_antes, sys.stdin = sys.stdin, io.StringIO("")  # sin nadie delante
espera("sin nadie delante, preguntar se queda con lo que diga por defecto",
       instalar.preguntar("x", False) is False and instalar.preguntar("x", True) is True)
os.environ["ALREAIDY_SI"] = "1"
espera("con 'alreaidy instalar si' (ALREAIDY_SI=1), preguntar dice que si", instalar.preguntar("x", False) is True)
del os.environ["ALREAIDY_SI"]
otra_copia = tempfile.mkdtemp()  # otra carpeta de Alreaidy, como la de desarrollo
servidor_otro = os.path.join(otra_copia, "servidor_mcp.py")
open(servidor_otro, "w").close()
espera("una carpeta de Alreaidy que existe y no es esta: es otra instalacion",
       instalar._otra_instalacion(servidor_otro) == os.path.abspath(otra_copia))
espera("esta misma, una que ya no existe o ninguna: no lo es",
       (instalar._otra_instalacion(instalar.SERVIDOR), instalar._otra_instalacion(os.path.join(otra_copia, "no.py")),
        instalar._otra_instalacion("")) == (None, None, None))

llamadas_claude = []


def claude_falso(orden, **kw):  # 'claude mcp ...': lo tiene registrado desde la otra carpeta
    llamadas_claude.append(orden[1:3])
    salida = f"Command: {sys.executable}\nArgs: {servidor_otro}\n" if orden[1:3] == ["mcp", "get"] else ""
    return subprocess.CompletedProcess(orden, 0, stdout=salida, stderr="")


quien, ejecutar_de_verdad = instalar.shutil.which, instalar.subprocess.run
instalar.shutil.which, instalar.subprocess.run = (lambda nombre: "claude.exe"), claude_falso
r = instalar.claude_code()
espera("Claude Code con alreaidy desde otra carpeta: sin nadie delante, lo deja como estaba",
       r is True and ["mcp", "remove"] not in llamadas_claude and ["mcp", "add"] not in llamadas_claude, llamadas_claude)
llamadas_claude.clear()
os.environ["ALREAIDY_SI"] = "1"
r = instalar.claude_code()
espera("y si se le dice que si, lo cambia a esta carpeta",
       r is True and ["mcp", "remove"] in llamadas_claude and ["mcp", "add"] in llamadas_claude, llamadas_claude)
del os.environ["ALREAIDY_SI"]
instalar.shutil.which, instalar.subprocess.run = quien, ejecutar_de_verdad

casa_codex = tempfile.mkdtemp()
os.environ["CODEX_HOME"] = casa_codex
config_codex = os.path.join(casa_codex, "config.toml")
de_otra = f"[mcp_servers.alreaidy]\ncommand = 'python.exe'\nargs = ['{servidor_otro}']\n"
with open(config_codex, "w", encoding="utf-8", newline="") as f:
    f.write(de_otra)
r = instalar.codex()
espera("Codex con alreaidy desde otra carpeta: sin nadie delante, lo deja como estaba",
       r is True and leer_config() == de_otra, leer_config())
shutil.rmtree(otra_copia, ignore_errors=True)
r = instalar.codex()
espera("si esa carpeta ya no existe, lo cambia por esta sin preguntar",
       r is True and tomllib.loads(leer_config())["mcp_servers"]["alreaidy"]["args"] == [instalar.SERVIDOR], leer_config())
sys.stdin = stdin_antes
if codex_antes is None:
    del os.environ["CODEX_HOME"]
else:
    os.environ["CODEX_HOME"] = codex_antes
shutil.rmtree(casa_codex, ignore_errors=True)

print("\n== Instalar Ollama si falta, pidiendo permiso (con el instalador simulado)")
import contextlib  # noqa: E402


class OllamaQueFalta:
    DESCARGA = ollama_real.DESCARGA
    nombre_completo = staticmethod(ollama_real.nombre_completo)

    def __init__(self):
        self.instalado = False

    def ejecutable(self):
        return "ollama.exe" if self.instalado else None

    def abierto(self, base):
        return False


hechos = {"descargas": [], "ordenes": []}


def descargar_falso(url, destino):
    hechos["descargas"].append(url)
    open(destino, "wb").close()


def instalador_falso(codigo, instala=True):
    def run(orden, **kw):
        hechos["ordenes"].append(orden)
        falso.instalado = instala
        return subprocess.CompletedProcess(orden, codigo)
    return run


def con_ollama_que_falta(run, preguntar_antes=True, **cambios):
    """instalar_ollama con todo simulado: lo que devuelve y lo que escribe en pantalla."""
    global falso
    falso = OllamaQueFalta()
    guardados = {n: getattr(instalar, n) for n in ("ollama_local", "_tamano", "_descargar_archivo")}
    run_antes, disco_antes = instalar.subprocess.run, instalar.shutil.disk_usage
    instalar.ollama_local, instalar._tamano, instalar._descargar_archivo = falso, (lambda url: 2 * 10**9), descargar_falso
    instalar.subprocess.run = run
    if "libre" in cambios:
        instalar.shutil.disk_usage = lambda ruta: __import__("types").SimpleNamespace(free=cambios["libre"])
    hechos["descargas"].clear()
    hechos["ordenes"].clear()
    salida = io.StringIO()
    try:
        with contextlib.redirect_stdout(salida):
            r = instalar.instalar_ollama("qwen2.5-coder:7b", preguntar_antes=preguntar_antes)
    finally:
        for n, f in guardados.items():
            setattr(instalar, n, f)
        instalar.subprocess.run, instalar.shutil.disk_usage = run_antes, disco_antes
    return r, salida.getvalue()


stdin_antes, sys.stdin = sys.stdin, io.StringIO("")  # sin nadie delante
r, texto = con_ollama_que_falta(instalador_falso(0))
espera("sin nadie delante no instala nada, y avisa de lo que ocupa Ollama y su modelo",
       r is False and not hechos["descargas"] and "1,9 GB" in texto and "4,7 GB" in texto and "No lo instalo" in texto, texto)
r, texto = con_ollama_que_falta(instalador_falso(0), preguntar_antes=False)
espera("si ya ha elegido la IA en el aviso de la grafica, no vuelve a preguntar: lo instala",
       r is True and hechos["descargas"] == [instalar.OLLAMA_INSTALADOR] and "Ollama instalado" in texto, (r, texto))
os.environ["ALREAIDY_SI"] = "1"  # alguien que dice que si
r, texto = con_ollama_que_falta(instalador_falso(0))
setup = os.path.join(tempfile.gettempdir(), "OllamaSetup-alreaidy.exe")
espera("si se le dice que si: descarga el instalador oficial, lo instala sin ventanas y borra el instalador",
       r is True and hechos["descargas"] == [instalar.OLLAMA_INSTALADOR] and "/VERYSILENT" in hechos["ordenes"][0]
       and not os.path.exists(setup) and "Ollama instalado" in texto, (r, hechos, texto))
r, texto = con_ollama_que_falta(instalador_falso(2, instala=False))
espera("si el instalador de Ollama falla: lo dice y da el enlace", r is False and "no ha acabado bien" in texto
       and "ollama.com" in texto, texto)
r, texto = con_ollama_que_falta(instalador_falso(0), libre=10**9)
espera("sin sitio en el disco: no descarga y lo dice", r is False and not hechos["descargas"] and "no hay sitio" in texto,
       texto)
con_grafica(4.0)  # un PC que no llega al minimo para la IA
intentos, guardados = [], (instalar.ollama_local, instalar.instalar_ollama)
instalar.ollama_local, instalar.instalar_ollama = OllamaQueFalta(), lambda modelo, **k: intentos.append(modelo) or False
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    instalar.ollama(g.recomendar(nvidia(4.0, 0.1), todos))
instalar.ollama_local, instalar.instalar_ollama = guardados
texto = salida.getvalue()
espera("sin IA (4 GB): no instala Ollama ni descarga el modelo, aunque se diga que si a todo, y explica como activarla",
       not intentos and "Sin IA" in texto and "qwen2.5-coder:7b" in texto, texto)
del os.environ["ALREAIDY_SI"]
sys.stdin = stdin_antes

print("\n== Aviso si la grafica no llega para la IA (con alguien delante simulado)")


class Consola:
    """Alguien delante que responde, por orden, lo que haya en respuestas (y despues, nada: EOF)."""
    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)

    def isatty(self):
        return True

    def responder(self, texto=""):
        if not self.respuestas:
            raise EOFError
        return self.respuestas.pop(0)


def aviso_con(vram, *respuestas, eleccion=None, consola=True, instalados=todos, ollama=False, grafica=None):
    """Lo que devuelve y escribe aviso_grafica con una grafica NVIDIA de vram GB (u otra), y el modelo que
    queda elegido. ollama: si Ollama esta instalado."""
    con_grafica(vram, eleccion)
    recomendado = g.recomendar(grafica or nvidia(vram, 0.2), instalados)
    falso_ollama = OllamaQueFalta()
    falso_ollama.instalado = ollama
    stdin_antes, sys.stdin = sys.stdin, (Consola(*respuestas) if consola else io.StringIO(""))
    ollama_antes, instalar.ollama_local = instalar.ollama_local, falso_ollama
    instalar.input = sys.stdin.responder if consola else (lambda texto="": "")
    salida = io.StringIO()
    try:
        with contextlib.redirect_stdout(salida):
            r = instalar.aviso_grafica(recomendado)
    finally:
        sys.stdin, instalar.ollama_local = stdin_antes, ollama_antes
        del instalar.input
    return r, salida.getvalue(), g.leer_seccion(config).get("modelo")


r = aviso_con(8.0)
espera("con una grafica que llega (8 GB o 6 GB) no avisa de nada", r[:2] == ("", "") and aviso_con(6.0)[:2] == ("", ""), r)
r = aviso_con(4.0, "3")
espera("con 4 GB avisa de que esta pensado para graficas potentes, de que no espere buenos resultados y de "
       "cuanto mas lenta ira; con 3, cancelar (sin tocar el modelo elegido)",
       r[0] == "cancelar" and "pensado para graficas potentes" in r[1] and "no esperes buenos resultados" in r[1]
       and "9 veces mas lenta" in r[1] and r[2] in (None, "auto"), r)
r = aviso_con(4.0, "1")
espera("con 1, la IA igualmente: la deja elegida (el 7b) y dice como quitarla",
       r[0] == "ia" and r[2] == "qwen2.5-coder:7b" and "modelo ninguno" in r[1], r)
r = aviso_con(4.0, "2")
espera("con 2, sin IA, y el modelo sigue en auto: si cambia la grafica, la usara",
       r[0] == "sin_ia" and r[2] in (None, "auto"), r)
r = aviso_con(4.0, "", "", "3")
espera("Enter solo no elige nada: lo vuelve a preguntar hasta que elija", r[0] == "cancelar"
       and r[1].count("Escribe 1, 2 o 3") == 2 and "Enter" not in r[1], r)
r = aviso_con(4.0, "x", "1")
espera("si responde otra cosa, se lo vuelve a preguntar", r[0] == "ia" and "Escribe 1, 2 o 3" in r[1], r)
r = aviso_con(4.0, consola=False)
espera("sin nadie delante: avisa igual y sigue sin IA", r[0] == "sin_ia" and "AVISO" in r[1]
       and "Sin nadie que elija" in r[1], r)
os.environ["ALREAIDY_SI"] = "1"
r = aviso_con(4.0, "1")
del os.environ["ALREAIDY_SI"]
espera("con 'instalar si', tambien sin IA: no descarga 7 GB para una IA lenta si nadie lo ha elegido",
       r[0] == "sin_ia" and r[2] in (None, "auto"), r)
espera("si ya se eligio el modelo a mano (otra instalacion), no vuelve a preguntar",
       aviso_con(4.0, eleccion={"modelo": "ninguno"})[:2] == ("", "")
       and aviso_con(4.0, eleccion={"modelo": "qwen2.5-coder:7b"})[:2] == ("", ""))
espera("dice lo que hay que descargar: 7 GB sin Ollama, solo el modelo con Ollama y nada si ya esta",
       "descarga 7 GB" in aviso_con(4.0, "2", instalados=set())[1]
       and "descarga 4,7 GB" in aviso_con(4.0, "2", instalados=set(), ollama=True)[1]
       and "descarga" not in aviso_con(4.0, "2")[1])
r = aviso_con(0.0, "2", grafica={"nombre": "Intel UHD", "vram_gb": 0.0, "en_uso_gb": 0.0, "tipo": "integrada"})
espera("con solo la grafica integrada, tambien avisa", r[0] == "sin_ia" and "AVISO" in r[1], r)
con_grafica(8.0, {"modelo": "qwen2.5-coder:3b"})  # como estaba

print("\n== El comando alreaidy: en el PATH de tu usuario (simulado) y su estado")
AL_PATH = (instalar.carpeta_bin, instalar.COMANDO, os.environ.get("LOCALAPPDATA"))
casa = os.path.join(tempfile.mkdtemp(), "Jos\u00e9 P\u00e9rez")  # una carpeta de usuario con acentos y un espacio
os.environ["LOCALAPPDATA"] = os.path.join(casa, "AppData", "Local")
paquete = os.path.join(os.environ["LOCALAPPDATA"], "Python", "al 100%", "alreaidy")
os.makedirs(paquete)
instalar.COMANDO = os.path.join(paquete, "__main__.py")
with open(instalar.COMANDO, "w") as f:
    f.write("import os, sys\nos.remove(sys.argv.pop())\nprint(sys._xoptions['alreaidy'], sys.argv[1:])\nsys.exit(3)\n")
espera("instalado con pip, el comando va a %LOCALAPPDATA%\\Alreaidy\\bin; en un clon, a su carpeta bin",
       instalar.carpeta_bin() == os.path.join(instalar.AQUI, "bin"), instalar.carpeta_bin())
AQUI_ANTES, instalar.AQUI = instalar.AQUI, con_pip
carpeta_bin = instalar.carpeta_bin()
espera("(la de pip)", carpeta_bin == os.path.join(os.environ["LOCALAPPDATA"], "Alreaidy", "bin"), carpeta_bin)
espera("antes de instalarlo no hay comando de esta copia", instalar.comando_de_esta_copia() == "")
instalar.escribir_comando()
propio = os.path.join(carpeta_bin, "alreaidy.cmd")
with open(propio, "rb") as f:
    cmd = f.read()
espera("alreaidy.cmd lanza este paquete con este Python, sin el nombre del usuario y con saltos de linea de Windows",
       b' -B -X alreaidy=alreaidy "%LOCALAPPDATA%\\Python\\al 100%%\\alreaidy\\__main__.py" %*\r\n' in cmd
       and b"Jos" not in cmd and b"\n" not in cmd.replace(b"\r\n", b""), cmd)
espera("reconoce el comando como suyo", instalar.comando_de_esta_copia() == propio, instalar.comando_de_esta_copia())
p = subprocess.run([propio, "modelo", "dos palabras", propio], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
                   creationflags=subprocess.CREATE_NO_WINDOW)
espera("y funciona de verdad en cmd, con acentos, espacios y un % en la ruta: pasa la orden, devuelve su codigo de "
       "salida y no se queja si se borra a si mismo (desinstalar)",
       p.stdout.strip() == "alreaidy ['modelo', 'dos palabras']" and p.returncode == 3 and not p.stderr
       and not os.path.exists(propio), (p.returncode, p.stdout, p.stderr))
instalar.escribir_comando()
instalar.COMANDO = os.path.join(tempfile.gettempdir(), "otro", "alreaidy", "__main__.py")
espera("y el de otra copia, no", instalar.comando_de_esta_copia() == "")
instalar.AQUI = AQUI_ANTES
instalar.carpeta_bin, instalar.COMANDO = AL_PATH[:2]
if AL_PATH[2] is None:
    del os.environ["LOCALAPPDATA"]
else:
    os.environ["LOCALAPPDATA"] = AL_PATH[2]
espera("PATH: la carpeta bin va al final, una sola vez, y lo demas (con sus %VARIABLES%) queda igual",
       instalar.path_con(r"C:\Windows;%USERPROFILE%\bin", carpeta_bin) == rf"C:\Windows;%USERPROFILE%\bin;{carpeta_bin}"
       and instalar.path_con(rf"C:\Windows;{carpeta_bin.upper()}", carpeta_bin) == rf"C:\Windows;{carpeta_bin.upper()}")
espera("PATH vacio, o con ';' al final", instalar.path_con("", carpeta_bin) == carpeta_bin
       and instalar.path_con("C:\\A;", carpeta_bin) == f"C:\\A;{carpeta_bin}")
espera("PATH: quitarla deja lo demas igual", instalar.path_sin(rf"C:\A;{carpeta_bin};C:\B", carpeta_bin) == r"C:\A;C:\B")
otra_bin, ajena = tempfile.mkdtemp(), tempfile.mkdtemp()
with open(os.path.join(otra_bin, "alreaidy.cmd"), "w") as f:
    f.write("@echo off\nrem Alreaidy: lo escribe su instalacion.\n")
with open(os.path.join(ajena, "alreaidy.cmd"), "w") as f:
    f.write("@echo off\nrem un comando de otro programa\n")
espera("reconoce el comando de otra instalacion de Alreaidy en el PATH (y no confunde la propia ni un programa ajeno)",
       instalar._otro_comando(f"C:\\A;{ajena};{otra_bin}", carpeta_bin) == otra_bin
       and instalar._otro_comando(f"C:\\A;{ajena};{carpeta_bin}", carpeta_bin) is None)
registro = {"path": r"C:\Windows", "tipo": 2}
guardados = (instalar._leer_path_usuario, instalar._guardar_path_usuario, instalar.escribir_comando)
instalar._leer_path_usuario = lambda: (registro["path"], registro["tipo"])
instalar._guardar_path_usuario = lambda valor, tipo: registro.update(path=valor, tipo=tipo)
instalar.escribir_comando = lambda: carpeta_bin
stdin_antes, sys.stdin = sys.stdin, io.StringIO("")  # sin nadie delante
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    puesto, otra_vez = instalar.comando(), instalar.comando()
espera("el instalador lo pone en tu PATH una vez, y dice que se usa en una ventana nueva",
       puesto and otra_vez and registro["path"] == rf"C:\Windows;{carpeta_bin}" and registro["tipo"] == 2
       and "ventana nueva" in salida.getvalue() and "Ya estaba" in salida.getvalue(), (registro, salida.getvalue()))
registro["path"] = rf"C:\Windows;{otra_bin}"
with contextlib.redirect_stdout(io.StringIO()):
    instalar.comando()
espera("si el comando es el de otra instalacion, sin nadie delante lo deja como estaba",
       registro["path"] == rf"C:\Windows;{otra_bin}", registro)
os.environ["ALREAIDY_SI"] = "1"
with contextlib.redirect_stdout(io.StringIO()):
    instalar.comando()
del os.environ["ALREAIDY_SI"]
espera("y si se le dice que si, cambia la otra por esta", registro["path"] == rf"C:\Windows;{carpeta_bin}", registro)
registro["path"], base = r"C:\Windows", sys.base_prefix
sys.base_prefix = r"C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.13_3.13.2544.0_x64__qbz5n2kfra8p0"
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    puesto = instalar.comando()
sys.base_prefix = base
espera("con el Python de la Microsoft Store (no deja tocar el PATH): no lo intenta y dice como usarlo sin el comando",
       puesto and registro["path"] == r"C:\Windows" and "py -m alreaidy" in salida.getvalue(), (registro, salida.getvalue()))
sys.stdin = stdin_antes
instalar._leer_path_usuario, instalar._guardar_path_usuario, instalar.escribir_comando = guardados

from alreaidy import comando as alreaidy  # noqa: E402
guardados = (instalar._claude, alreaidy._ollama, alreaidy._codex, g.modelos_instalados)
instalar._claude, alreaidy._ollama, alreaidy._codex = (lambda: None), (lambda: "abierto"), (lambda: "no instalado")
g.modelos_instalados = lambda: {"qwen2.5-coder:7b"}


def estado_con(vram, eleccion=None):
    """Lo que escribe 'alreaidy' (sin nada mas) con una grafica NVIDIA de vram GB."""
    con_grafica(vram, eleccion)
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        codigo = alreaidy.main([])
    return codigo, salida.getvalue()


codigo, texto = estado_con(6.0)
espera("alreaidy: el estado, con la grafica, donde va la IA, si esta descargada y los agentes",
       codigo == 0 and "(6,0 GB): compatible, algo mas lenta" in texto and "24 de 28 partes en la grafica" in texto
       and "; descargado" in texto and "Claude Code:  no instalado" in texto and "Ollama:       abierto" in texto, texto)
codigo, texto = estado_con(4.0)
espera("con una grafica que no llega: dice que va sin IA y por que", "sin IA (la grafica no llega al minimo)" in texto, texto)
codigo, texto = estado_con(8.0, {"modelo": "ninguno"})
espera("con modelo: ninguno: dice que la IA esta quitada a mano", "sin IA (modelo: ninguno)" in texto, texto)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    codigo = alreaidy.main(["inventada"])
espera("una orden que no existe: lo dice, ensena la ayuda y acaba con error",
       codigo == 2 and "No conozco la orden" in salida.getvalue() and "ayuda" in salida.getvalue(), salida.getvalue())

print("\n== Idiomas: el instalador y el comando hablan en el de Windows (castellano, ingles o catalan)")
from alreaidy import idioma  # noqa: E402
espera("el idioma de Windows: castellano, catalan (tambien valenciano) e ingles; otro, ninguno (sera el ingles)",
       [idioma.de_windows(n) for n in (0x0C0A, 0x080A, 0x0403, 0x0803, 0x0409, 0x0809, 0x040C)]
       == ["es", "es", "ca", "ca", "en", "en", ""])
fijado = os.environ["ALREAIDY_IDIOMA"]
for valor, esperado in (("en", "en"), ("CA-es", "ca"), ("es", "es")):
    os.environ["ALREAIDY_IDIOMA"] = valor
    espera(f"ALREAIDY_IDIOMA={valor} lo fija", idioma.detectar() == esperado, idioma.detectar())
os.environ["ALREAIDY_IDIOMA"] = "fr"
espera("ALREAIDY_IDIOMA con otro idioma no vale: el de Windows, o el ingles", idioma.detectar() in idioma.IDIOMAS)
os.environ["ALREAIDY_IDIOMA"] = fijado
ordenes = {p: idioma.que_orden(p) for p in ("install", "instal·lar", "installar", "UNINSTALL", "desinstal·lar", "estat",
                                            "status", "help", "-h", "ajuda", "enable", "disable", "model", "inventada")}
espera("las ordenes valen en los tres idiomas (y sin el punto volado del catalan)",
       ordenes == {"install": "instalar", "instal·lar": "instalar", "installar": "instalar", "UNINSTALL": "desinstalar",
                   "desinstal·lar": "desinstalar", "estat": "estado", "status": "estado", "help": "ayuda", "-h": "ayuda",
                   "ajuda": "ayuda", "enable": "activar", "disable": "desactivar", "model": "modelo", "inventada": None},
       ordenes)
espera("'si' para no preguntar, en los tres idiomas", all(map(idioma.es_si, ("si", "sí", "yes", "y", "-si")))
       and not idioma.es_si("no"))


def en_idioma(codigo, orden):
    """Lo que escribe una orden del comando en ese idioma."""
    antes, idioma.IDIOMA = idioma.IDIOMA, codigo
    salida = io.StringIO()
    try:
        with contextlib.redirect_stdout(salida):
            resultado = alreaidy.main(orden)
    finally:
        idioma.IDIOMA = antes
    return resultado, salida.getvalue()


con_grafica(6.0)
_, texto = en_idioma("en", [])
espera("en ingles: el estado, con punto decimal y la orden de la ayuda en ingles",
       "Graphics card:" in texto and "(6.0 GB): compatible, somewhat slower" in texto
       and "24 of 28 parts on the graphics card" in texto and f"{alreaidy.NOMBRE} help" in texto, texto)
_, texto = en_idioma("ca", [])
espera("en catalan: el estado", "Gràfica:" in texto and "(6,0 GB): compatible, una mica més lenta" in texto
       and f"{alreaidy.NOMBRE} ajuda" in texto, texto)
_, texto = en_idioma("en", ["help"])
espera("la ayuda en ingles, con las ordenes en ingles", "the Alreaidy command" in texto and " uninstall " in texto
       and " install " in texto and " enable " in texto, texto)
_, texto = en_idioma("ca", ["ajuda"])
espera("la ayuda en catalan, con las ordenes en catalan", "l'ordre d'Alreaidy" in texto and " desinstal·lar " in texto, texto)
codigo, texto = en_idioma("en", ["inventada"])
espera("una orden que no existe, en ingles", codigo == 2 and "Unknown command 'inventada'" in texto, texto)
antes, idioma.IDIOMA = idioma.IDIOMA, "en"
motivo = g.recomendar(nvidia(4.0, 0.2), todos)["motivo"]
idioma.IDIOMA = antes
espera("el motivo de la recomendacion, en ingles", motivo.startswith("Not compatible with the AI:") and "4.0 GB" in motivo,
       motivo)


def textos_traducidos(ruta):
    """Las llamadas a t() de un archivo que no tienen sus tres textos (castellano, ingles y catalan) o que no usan
    las mismas variables en los tres: un dato que falte en un idioma no daria error hasta que saliera ese mensaje."""
    with open(ruta, encoding="utf-8") as f:
        arbol = ast.parse(f.read())
    mal = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "t":
            if len(nodo.args) != 3 or nodo.keywords:
                mal.append(f"{os.path.basename(ruta)}:{nodo.lineno} no tiene 3 textos")
                continue
            variables = [{n.id for v in ast.walk(texto) if isinstance(v, ast.FormattedValue)
                          for n in ast.walk(v.value) if isinstance(n, ast.Name)} for texto in nodo.args]
            if not variables[0] == variables[1] == variables[2]:
                mal.append(f"{os.path.basename(ruta)}:{nodo.lineno} {variables}")
    return mal


mal = [m for nombre in ("instalar.py", "comando.py", "grafica.py")
       for m in textos_traducidos(os.path.join(RAIZ, "alreaidy", nombre))]
espera("cada mensaje esta en los tres idiomas y con los mismos datos", not mal, mal)
instalar._claude, alreaidy._ollama, alreaidy._codex, g.modelos_instalados = guardados
con_grafica(8.0, {"modelo": "qwen2.5-coder:3b"})  # como estaba

print("\n== alreaidy activar y desactivar (Claude Code simulado y un config.toml de Codex de prueba)")
import tomllib  # noqa: E402
casa = tempfile.mkdtemp()
toml = os.path.join(casa, "config.toml")
codex_antes = os.environ.get("CODEX_HOME")
os.environ["CODEX_HOME"] = casa
mio = '[mcp_servers.otro]\ncommand = "otro.exe"\n'


def en_codex():
    """La tabla de Alreaidy en el config.toml de prueba ({} si no esta)."""
    with open(toml, encoding="utf-8") as f:
        return tomllib.loads(f.read()).get("mcp_servers", {}).get("alreaidy", {})


with open(toml, "w", encoding="utf-8") as f:
    f.write(mio)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    r = instalar.codex(activo=False, titulo=False)
espera("desactivar en Codex sin Alreaidy registrado: dice que no estaba y no toca el archivo",
       r is True and "No estaba activo" in salida.getvalue() and open(toml, encoding="utf-8").read() == mio, salida.getvalue())
with contextlib.redirect_stdout(io.StringIO()):
    instalar.codex(activo=True, titulo=False)
    r = instalar.codex(activo=False, titulo=False)
with open(toml, encoding="utf-8") as f:
    texto = f.read()
espera("desactivar en Codex: el mismo bloque con enabled = false; lo demas del archivo, igual",
       r is True and en_codex().get("enabled") is False and en_codex().get("tool_timeout_sec") == 1800
       and texto.startswith(mio) and texto.count(instalar.INICIO_CODEX) == 1, texto)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    instalar.codex(activo=False, titulo=False)
    instalar.codex(activo=True, titulo=False)
espera("desactivar dos veces: 'ya estaba'; activar: quita el enabled = false",
       "Ya estaba desactivado" in salida.getvalue() and "enabled" not in en_codex(), salida.getvalue())

llamadas_claude, registrado = [], {"si": True}


def claude_simulado(orden, **kw):
    """'claude mcp get/remove/add' sin Claude Code de verdad (y el resto de ordenes, sin hacer nada)."""
    if orden[:2] == ["claude.exe", "mcp"]:
        llamadas_claude.append(orden[2])
        if orden[2] == "get":
            return subprocess.CompletedProcess(orden, 0 if registrado["si"] else 1, stdout="", stderr="")
        registrado["si"] = orden[2] == "add"
    return subprocess.CompletedProcess(orden, 0, stdout="", stderr="")


guardados = (instalar._claude, subprocess.run)
instalar._claude, subprocess.run = (lambda: "claude.exe"), claude_simulado
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    codigo = alreaidy.main(["desactivar"])
texto = salida.getvalue()
espera("alreaidy desactivar: lo quita de Claude Code y pone enabled = false en Codex, y dice como volver",
       codigo == 0 and "remove" in llamadas_claude and not registrado["si"] and en_codex().get("enabled") is False
       and "alreaidy activar" in texto, texto)
llamadas_claude.clear()
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    otra_vez = alreaidy.main(["desactivar"])
espera("desactivar otra vez: en Claude Code no estaba (no quita nada) y en Codex ya estaba desactivado",
       otra_vez == 0 and "remove" not in llamadas_claude and "No estaba activo" in salida.getvalue()
       and "Ya estaba desactivado" in salida.getvalue(), salida.getvalue())
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    codigo = alreaidy.main(["activar"])
espera("alreaidy activar: lo vuelve a poner en los dos y dice que se nota en una conversacion nueva",
       codigo == 0 and "add" in llamadas_claude and registrado["si"] and "enabled" not in en_codex()
       and "conversacion nueva" in salida.getvalue(), salida.getvalue())
instalar._claude = lambda: None
shutil.rmtree(casa)
os.environ["CODEX_HOME"] = os.path.join(casa, "no-existe")
quien, shutil.which = shutil.which, (lambda nombre: None)  # tampoco el comando codex
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    codigo = alreaidy.main(["desactivar"])
shutil.which = quien
espera("sin Claude Code ni Codex: lo dice y acaba con error", codigo == 1 and "ni Claude Code ni Codex" in salida.getvalue(),
       salida.getvalue())
instalar._claude, subprocess.run = guardados
if codex_antes is None:
    del os.environ["CODEX_HOME"]
else:
    os.environ["CODEX_HOME"] = codex_antes

print("\n== alreaidy modelo: ver los modelos y cambiar el que se usa")


def alreaidy_dice(*argumentos):
    """Lo que devuelve y escribe 'alreaidy ...'."""
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        codigo = alreaidy.main(list(argumentos))
    return codigo, salida.getvalue()


class OllamaParaModelo:
    nombre_completo = staticmethod(ollama_real.nombre_completo)

    def ejecutable(self):
        return "ollama.exe"

    def abierto(self, base):
        return True

    def abrir(self, base):
        return True


guardados = (g.modelos_instalados, alreaidy.ollama_local, instalar.descargar_modelo)
g.modelos_instalados = lambda: {"qwen2.5-coder:7b", "qwen2.5-coder:3b"}
descargas = []
alreaidy.ollama_local = OllamaParaModelo()
instalar.descargar_modelo = lambda base, modelo: descargas.append(modelo) or True
con_grafica(8.0)
codigo, texto = alreaidy_dice("modelo")
espera("alreaidy modelo: el de ahora (auto) y los que se pueden elegir, con lo medido de cada uno",
       codigo == 0 and "> auto" in texto and "ninguno" in texto and "responde bien (medido)" in texto
       and "no sirven" in texto and re.search(r"qwen2\.5-coder:7b +4,7 GB  descargado", texto) is not None, texto)
analizada = g.leer_seccion(config)["grafica"]["analizada"]
codigo, texto = alreaidy_dice("modelo", "ninguno")
sec = g.leer_seccion(config)
espera("alreaidy modelo ninguno: lo guarda sin tocar el analisis de la grafica (ni su fecha) y dice lo que cambia",
       codigo == 0 and sec["modelo"] == "ninguno" and sec["recomendado"]["nivel"] == "rapida"
       and sec["grafica"]["analizada"] == analizada and "sin IA" in texto and "conversacion nueva" in texto, (sec, texto))
codigo, texto = alreaidy_dice("modelo", "qwen2.5-coder:3b")
espera("elegir el 3b avisa de que sus respuestas no sirven, y cual es el recomendado",
       g.leer_seccion(config)["modelo"] == "qwen2.5-coder:3b" and "Ojo" in texto and "qwen2.5-coder:7b" in texto, texto)
stdin_antes, sys.stdin = sys.stdin, io.StringIO("")  # sin nadie delante (por ejemplo, lo lanza el agente)
codigo, texto = alreaidy_dice("modelo", "qwen2.5-coder:14b")
espera("un modelo sin descargar, sin nadie delante: no lo descarga, y dice que lo hara Alreaidy al usarlo",
       codigo == 0 and not descargas and "la primera vez que lo use" in texto, texto)
os.environ["ALREAIDY_SI"] = "1"
alreaidy_dice("modelo", "qwen2.5-coder:14b")
del os.environ["ALREAIDY_SI"]
espera("y si se le dice que si, lo descarga ya", descargas == ["qwen2.5-coder:14b"], descargas)
sys.stdin = stdin_antes
codigo, texto = alreaidy_dice("modelo", "mal nombre!")
espera("un nombre que no es de un modelo: lo dice y no cambia nada",
       codigo == 2 and "no parece" in texto and g.leer_seccion(config)["modelo"] == "qwen2.5-coder:14b", texto)
codigo, texto = alreaidy_dice("modelo", "AUTO")
espera("alreaidy modelo auto: vuelve al recomendado y dice cual es",
       g.leer_seccion(config)["modelo"] == "auto" and "(ahora, qwen2.5-coder:7b)" in texto, texto)
g.modelos_instalados, alreaidy.ollama_local, instalar.descargar_modelo = guardados
con_grafica(8.0, {"modelo": "qwen2.5-coder:3b"})  # como estaba

print("\n== Lo que lee el agente al conectarse: como usar Alreaidy y su comando")
propio_antes = instalar.comando_de_esta_copia
instalar.comando_de_esta_copia = lambda: r"C:\Alreaidy\bin\alreaidy.cmd"
espera("el comando va con su ruta entera (la terminal del agente puede no tenerlo aun en el PATH)",
       s._comando() == r'"C:\Alreaidy\bin\alreaidy.cmd"', s._comando())
instalar.comando_de_esta_copia = lambda: ""
espera("si no esta, con su Python y el paquete alreaidy", s._comando() == f'"{sys.executable}" "{instalar.COMANDO}"', s._comando())
instalar.comando_de_esta_copia = propio_antes
texto = s._instrucciones()
espera("las instrucciones dicen por donde empezar, como cambiar los ajustes y que desinstalar solo si se pide",
       "mapa_archivo" in texto and "buscar_en_archivo" in texto and "modelo auto|ninguno" in texto
       and "desactivar" in texto and "desinstalar si (solo si pide desinstalarlo)" in texto, texto)
propio_antes = instalar.comando_de_esta_copia  # la ruta de un usuario cualquiera, no la de esta carpeta
instalar.comando_de_esta_copia = lambda: r"C:\Users\Usuario\AppData\Local\Alreaidy\bin\alreaidy.cmd"
texto = s._instrucciones()
instalar.comando_de_esta_copia = propio_antes
espera("y son cortas: van en todas las conversaciones (menos de 600 caracteres, unos 150 tokens)", len(texto) < 600,
       len(texto))

print("\n== alreaidy desinstalar (todo lo que borra, simulado)")
otra_copia = os.path.join(tempfile.mkdtemp(), "Ana Maria", "alreaidy")  # otra copia que sigue existiendo, con un espacio
os.makedirs(otra_copia)
open(os.path.join(otra_copia, "servidor_mcp.py"), "w").close()
servidor_otra = os.path.join(otra_copia, "servidor_mcp.py")
casa = tempfile.mkdtemp()
toml = os.path.join(casa, "config.toml")
codex_antes = os.environ.get("CODEX_HOME")
os.environ["CODEX_HOME"] = casa
mio = '[mcp_servers.otro]\ncommand = "otro.exe"\n'
espera("config.toml sin Alreaidy: quita su bloque y las tablas puestas a mano; lo demas, tal cual",
       instalar.config_codex_sin(instalar.config_codex(mio) + "[mcp_servers.alreaidy.env]\nX = '1'\n") == mio)
with open(toml, "w", encoding="utf-8") as f:
    f.write(instalar.config_codex(mio))
with contextlib.redirect_stdout(io.StringIO()):
    r = instalar.quitar_de_codex()
espera("quitar de Codex: el config.toml queda como antes de instalar", r is True and open(toml, encoding="utf-8").read() == mio)
ajeno = mio + f"[mcp_servers.alreaidy]\ncommand = 'python.exe'\nargs = ['{servidor_otra}']\n"
with open(toml, "w", encoding="utf-8") as f:
    f.write(ajeno)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    instalar.quitar_de_codex()
espera("si en Codex esta registrada otra copia que existe, no la toca",
       open(toml, encoding="utf-8").read() == ajeno and "otra copia" in salida.getvalue(), salida.getvalue())


def claude_con(args_registrado, lista=""):
    """'claude mcp ...' simulado: get dice que esta registrado con ese servidor; list ensena 'lista'."""
    def run(orden, **kw):
        if orden[:2] == ["claude.exe", "mcp"]:
            llamadas_claude.append(orden[2])
            salida = {"get": f"Command: python.exe\nArgs: {args_registrado}\n", "list": lista}.get(orden[2], "")
            return subprocess.CompletedProcess(orden, 0, stdout=salida, stderr="")
        return subprocess.CompletedProcess(orden, 0, stdout="", stderr="")
    return run


guardados = (instalar._claude, subprocess.run)
instalar._claude = lambda: "claude.exe"
llamadas_claude.clear()
subprocess.run = claude_con(servidor_otra)
salida = io.StringIO()
with contextlib.redirect_stdout(salida):
    instalar.quitar_de_claude_code(solo_esta=True)
espera("desinstalar no quita de Claude Code el registro de otra copia que existe",
       "remove" not in llamadas_claude and "otra copia" in salida.getvalue(), (llamadas_claude, salida.getvalue()))
subprocess.run = claude_con(instalar.SERVIDOR)
with contextlib.redirect_stdout(io.StringIO()):
    instalar.quitar_de_claude_code(solo_esta=True)
espera("y el de esta copia, si", "remove" in llamadas_claude, llamadas_claude)
lista = (f"alreaidy: C:/x/python.exe {instalar.SERVIDOR.replace(os.sep, '/')} - Connected\n"
         f"alreaidy-prueba: C:/y/python.exe {servidor_otra.replace(os.sep, '/')} - Connected\n"
         "borrada: C:/z/python.exe C:/no/existe/servidor_mcp.py - Failed\n")
subprocess.run = claude_con("", lista)
espera("reconoce otras copias de Alreaidy registradas con cualquier nombre (y no cuenta esta ni las borradas)",
       [os.path.normcase(c) for c in instalar.otras_copias()] == [os.path.normcase(otra_copia)], instalar.otras_copias())
instalar._claude, subprocess.run = guardados
if codex_antes is None:
    del os.environ["CODEX_HOME"]
else:
    os.environ["CODEX_HOME"] = codex_antes



def quitar(funcion):
    """Lo que devuelve y escribe uno de los pasos de desinstalar."""
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        r = funcion()
    return r, salida.getvalue()


# Una copia instalada con pip, con todo en carpetas de prueba: su comando, el de otra copia con otro nombre y sus ajustes
paquetes = tempfile.mkdtemp()  # su site-packages
open(os.path.join(paquetes, "otro_paquete.py"), "w").close()
local_antes, os.environ["LOCALAPPDATA"] = os.environ.get("LOCALAPPDATA"), tempfile.mkdtemp()
AQUI_ANTES, instalar.AQUI = instalar.AQUI, paquetes
datos, carpeta_bin = g.carpeta_datos(), instalar.carpeta_bin()
propio, de_otra = os.path.join(carpeta_bin, "alreaidy.cmd"), os.path.join(carpeta_bin, "alreaidy-prueba.cmd")
registro = {"path": rf"C:\Windows;{carpeta_bin}", "tipo": 2}
guardados_path = (instalar._leer_path_usuario, instalar._guardar_path_usuario)
instalar._leer_path_usuario = lambda: (registro["path"], registro["tipo"])
instalar._guardar_path_usuario = lambda valor, tipo: registro.update(path=valor)
instalar.escribir_comando()
for ruta in (de_otra, os.path.join(datos, "alreaidy.yaml")):
    open(ruta, "w").close()
r, texto = quitar(instalar.quitar_comando)
espera("quitar el comando: borra el de esta copia; si queda el de otra, la carpeta sigue en el PATH",
       r is True and not os.path.exists(propio) and os.path.exists(de_otra) and carpeta_bin in registro["path"], (registro, texto))
r, texto = quitar(instalar.quitar_ajustes)
espera("y los ajustes, que comparten, se quedan", r is True and os.path.isfile(os.path.join(datos, "alreaidy.yaml")), texto)
os.replace(de_otra, propio)  # un alreaidy.cmd que no lanza este paquete
r, texto = quitar(instalar.quitar_comando)
espera("si el comando es el de otra copia, no lo toca", r is True and os.path.exists(propio) and "otra copia" in texto, texto)
instalar.escribir_comando()
r, texto = quitar(instalar.quitar_comando)
espera("sin mas copias: la carpeta del comando sale del PATH, lo demas del PATH queda",
       r is True and registro["path"] == r"C:\Windows" and not os.path.exists(carpeta_bin), (registro, texto))
espera("quitarlo otra vez: dice que no estaba", quitar(instalar.quitar_comando) == (True, "  No estaba.\n"))
open(os.path.join(datos, "mis notas.txt"), "w").close()
r, texto = quitar(instalar.quitar_ajustes)
espera("los ajustes: borra solo su archivo; si hay algo tuyo en la carpeta, se queda",
       r is True and os.listdir(datos) == ["mis notas.txt"], (os.listdir(datos), texto))
os.remove(os.path.join(datos, "mis notas.txt"))
quitar(instalar.quitar_ajustes)
espera("y si no queda nada, quita tambien la carpeta", not os.path.exists(datos))
instalar._leer_path_usuario, instalar._guardar_path_usuario = guardados_path

con_pip_hecho, sale_de_pip = [], {"codigo": 0}


def pip_falso(orden, **kw):
    con_pip_hecho.append((orden, kw.get("cwd")))
    return subprocess.CompletedProcess(orden, sale_de_pip["codigo"], stdout="", stderr="externally-managed-environment")


run_antes, subprocess.run = subprocess.run, pip_falso
r, texto = quitar(instalar.quitar_paquete)
espera("instalado con pip: lo quita pip, sin tocar los demas paquetes de Python, y desde una carpeta neutra",
       r is True and con_pip_hecho == [([sys.executable, "-m", "pip", "uninstall", "-y", "alreaidy"], tempfile.gettempdir())]
       and os.listdir(paquetes) == ["otro_paquete.py"], (con_pip_hecho, texto))
sale_de_pip["codigo"] = 1
r, texto = quitar(instalar.quitar_paquete)
espera("si pip no puede (o se instalo con uv, pipx...): dice por que y como hacerlo",
       r is False and "externally-managed" in texto and "-m pip uninstall alreaidy" in texto, texto)
con_pip_hecho.clear()
instalar.AQUI = AQUI_ANTES
r, texto = quitar(instalar.quitar_paquete)
r2, texto2 = quitar(instalar.quitar_ajustes)
subprocess.run = run_antes
espera("una copia con su propia carpeta (un clon): ni pip, ni se borra la carpeta, ni sus ajustes",
       r is True and r2 is True and not con_pip_hecho and "no la borro" in texto and "no los toco" in texto2, (texto, texto2))
if local_antes is None:
    del os.environ["LOCALAPPDATA"]
else:
    os.environ["LOCALAPPDATA"] = local_antes


class OllamaParaDesinstalar:
    nombre_completo = staticmethod(ollama_real.nombre_completo)
    borrados = []

    def ejecutable(self):
        return "ollama.exe"

    def abrir(self, base):
        return True

    def borrar(self, base, modelo):
        self.borrados.append(modelo)
        return True


hecho = {}
pasos = ("quitar_de_claude_code", "quitar_de_codex", "quitar_comando", "quitar_ajustes", "quitar_paquete", "otras_copias",
         "desinstalar_ollama", "AQUI")
guardados = {n: getattr(instalar, n) for n in pasos}
guardados_mas = (alreaidy.ollama_local, g.modelos_instalados)
instalar.quitar_de_claude_code = lambda solo_esta=False: hecho.setdefault("claude", solo_esta)
for nombre, paso in (("quitar_de_codex", "codex"), ("quitar_comando", "path"), ("quitar_ajustes", "ajustes"),
                     ("desinstalar_ollama", "ollama")):
    setattr(instalar, nombre, lambda paso=paso: hecho.setdefault(paso, True))
instalar.quitar_paquete = lambda: hecho.setdefault("paquete", hecho_pip["bien"])
hecho_pip = {"bien": True}
alreaidy.ollama_local = ollama_desinst = OllamaParaDesinstalar()
instalar.AQUI = paquetes  # instalado con pip
g.modelos_instalados = lambda: {"qwen2.5-coder:7b"}
con_grafica(8.0)


def desinstalar(*argumentos, otras=()):
    hecho.clear()
    OllamaParaDesinstalar.borrados = []
    instalar.otras_copias = lambda: list(otras)
    return alreaidy_dice("desinstalar", *argumentos)


stdin_antes, sys.stdin = sys.stdin, io.StringIO("")  # sin nadie delante
codigo, texto = desinstalar()
espera("desinstalar sin nadie delante (y sin 'si'): no toca nada", codigo == 0 and not hecho
       and "No he tocado nada" in texto, (hecho, texto))
codigo, texto = desinstalar("si")
espera("desinstalar si: lo quita de los agentes y del PATH, borra el modelo (por defecto si) y los ajustes, deja "
       "Ollama (por defecto no) y quita el paquete lo ultimo",
       codigo == 0 and list(hecho) == ["claude", "codex", "path", "ajustes", "paquete"] and hecho["claude"] is True
       and ollama_desinst.borrados == ["qwen2.5-coder:7b"] and "Alreaidy desinstalado" in texto, (hecho, texto))
codigo, texto = desinstalar("si", otras=[otra_copia])
espera("si otra copia de Alreaidy sigue registrada, no borra el modelo (lo comparten)",
       not ollama_desinst.borrados and "Otra copia de Alreaidy" in texto and "paquete" in hecho, texto)
hecho_pip["bien"] = False
codigo, texto = desinstalar("si")
espera("si algo no se ha podido quitar: acaba con error y lo dice", codigo == 1 and "algo por hacer" in texto, texto)
hecho_pip["bien"] = True
instalar.AQUI = guardados["AQUI"]  # este clon
codigo, texto = desinstalar("si")
espera("en un clon avisa de que su carpeta no se borra", codigo == 0 and "no borra la carpeta" in texto, texto)
hecho.clear()
OllamaParaDesinstalar.borrados = []
with contextlib.redirect_stdout(io.StringIO()):
    todo = instalar.quitar_lo_instalado()
espera("cancelar en el aviso de la grafica quita lo mismo que desinstalar (el paquete, lo ultimo), menos el modelo "
       "y Ollama, que no los ha instalado",
       todo is True and list(hecho) == ["claude", "codex", "path", "ajustes", "paquete"] and hecho["claude"] is True
       and not OllamaParaDesinstalar.borrados, hecho)
hecho.clear()
hecho_pip["bien"] = False
with contextlib.redirect_stdout(io.StringIO()):
    todo = instalar.quitar_lo_instalado()
hecho_pip["bien"] = True
espera("y si algo no se ha podido quitar, lo dice", todo is False, hecho)
sys.stdin = stdin_antes
for nombre, valor in guardados.items():
    setattr(instalar, nombre, valor)
alreaidy.ollama_local, g.modelos_instalados = guardados_mas
con_grafica(8.0, {"modelo": "qwen2.5-coder:3b"})  # como estaba

print("\n== Paquete mcp que falta o que no sirve: el servidor no arranca y dice por que")
falso = tempfile.mkdtemp()  # un mcp inventado de la version 3.0.0, sin lo que usa el servidor
os.makedirs(os.path.join(falso, "mcp"))
open(os.path.join(falso, "mcp", "__init__.py"), "w").close()
os.makedirs(os.path.join(falso, "mcp-3.0.0.dist-info"))
with open(os.path.join(falso, "mcp-3.0.0.dist-info", "METADATA"), "w") as f:
    f.write("Metadata-Version: 2.1\nName: mcp\nVersion: 3.0.0\n")


def arrancar(*rutas):
    """El servidor de verdad, sin los paquetes del entorno (-S) y solo con las rutas que se le pasan."""
    entorno = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if rutas:
        entorno["PYTHONPATH"] = os.pathsep.join(rutas)
    p = subprocess.run([sys.executable, "-S", instalar.SERVIDOR], capture_output=True,
                       text=True, env=entorno, stdin=subprocess.DEVNULL, timeout=60)
    return p.returncode, p.stderr.strip()


codigo, error = arrancar(falso)
arreglo = f"{instalar.PYTHON_A_MANO} -m pip install -U alreaidy"
espera("con un mcp que no sirve (3.0.0): dice la version, cual hace falta y la orden que lo arregla",
       codigo != 0 and "mcp 3.0.0" in error and "no sirve" in error and arreglo in error, (codigo, error))
codigo, error = arrancar()
espera("sin el paquete mcp: dice que falta y la orden que lo arregla",
       codigo != 0 and "falta el paquete mcp" in error and arreglo in error, (codigo, error))

print("\n== Lanzado desde el proyecto de alguien: sus archivos no se cuelan en lugar de los de Python")
proyecto = tempfile.mkdtemp()  # con nombres como los de modulos que usan Alreaidy y Python
for nombre in ("json.py", "mcp.py", "instalar.py", "grafica.py", "alreaidy.py"):
    with open(os.path.join(proyecto, nombre), "w") as f:
        f.write("raise SystemExit('se ha colado ' + __file__)\n")
entorno = dict(os.environ, PYTHONPATH=os.path.join(AQUI, "stub"))
p = subprocess.run([sys.executable, "-B", instalar.COMANDO, "ayuda"], capture_output=True, text=True, cwd=proyecto, env=entorno,
                   stdin=subprocess.DEVNULL, timeout=60)
espera("el comando", p.returncode == 0 and "desinstalar" in p.stdout, (p.returncode, p.stdout[-300:], p.stderr[-300:]))
ver = ("import runpy, sys; sys.path[0] = {0!r}; sys.argv = [{1!r}]; "
       "import mcp.server.mcpserver as m; m.MCPServer.run = lambda self, *a, **k: print('arranca', [p for p in sys.path if p == {0!r}]); "
       "runpy.run_path({1!r}, run_name='__main__')").format(instalar.PAQUETE, instalar.SERVIDOR)
p = subprocess.run([sys.executable, "-B", "-c", ver], capture_output=True, text=True, cwd=proyecto, env=entorno,
                   stdin=subprocess.DEVNULL, timeout=60)
espera("el servidor (y quita de la busqueda de modulos la carpeta del paquete, que tiene un instalar.py)",
       p.stdout.strip() == "arranca []", (p.returncode, p.stdout[-300:], p.stderr[-300:]))
shutil.rmtree(falso, ignore_errors=True)


def timeout_con(valor):
    """El TIMEOUT con el que arranca el servidor si ALREAIDY_TIMEOUT vale esto (o el error, si no arranca)."""
    entorno = dict(os.environ, ALREAIDY_TIMEOUT=valor, PYTHONPATH=os.pathsep.join([os.path.join(AQUI, "stub"), RAIZ]))
    p = subprocess.run([sys.executable, "-B", "-c", "from alreaidy import servidor; print(servidor.TIMEOUT)"],
                       capture_output=True, text=True, env=entorno, stdin=subprocess.DEVNULL, timeout=60)
    return p.stdout.strip() if p.returncode == 0 else p.stderr.strip()[-200:]


valores = {v: timeout_con(v) for v in ("900", "diez", "", "0", "-5")}
espera("ALREAIDY_TIMEOUT: un numero lo usa; texto, vacio, 0 o negativo no impiden arrancar (usa 600)",
       valores == {"900": "900", "diez": "600", "": "600", "0": "600", "-5": "600"}, valores)

espera("las pruebas no han tocado nada de este PC: ni el PATH, ni la carpeta bin, ni sus ajustes",
       lo_de_este_pc() == AL_EMPEZAR, "han cambiado el PATH del usuario, la carpeta bin o proyecto.yaml")
print(f"\nRESULTADO: {ok} OK, {ko} fallos")
sys.exit(1 if ko else 0)
