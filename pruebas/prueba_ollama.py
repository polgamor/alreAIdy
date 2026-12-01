# Prueba con el modelo de verdad (Ollama + qwen2.5-coder:7b) sobre un ejemplo inventado (pruebas\ejemplos\api.php,
# la API de prestamos de una biblioteca), con respuestas conocidas.
# Con Ollama abierto:  .venv\Scripts\python.exe -B pruebas\prueba_ollama.py [numeros de caso, p. ej. 0 2]
# Para comparar modelos con estos mismos casos: pruebas\comparar_modelos.py
# Medido el 28-11-2026 (RTX 5050): localizar 7-10 s; encuentra las 6 rutas y 4 de las 6 lineas del limite
# diario (se deja L19 y L142). Preguntar, con un trozo literal en cada cita: 32-36 s (sin trozos eran 14-17 s,
# pero las citas iban de 10 en 10 y no cuadraban). El modelo sigue inventandose los numeros; Python los corrige
# con el trozo (6 por pregunta) y las 7 comprobaciones y las 6 rutas caen cada una en su linea.
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
LECTOR = os.path.dirname(AQUI)
sys.path.insert(0, LECTOR)
from lectorlocal import servidor as s  # noqa: E402

API = os.path.join(AQUI, "ejemplos", "api.php")
# Lo que tiene que decir cada respuesta de preguntar_a_archivo, en el orden del codigo: (dato, expresion que lo
# reconoce, sus lineas). Cuenta si lo nombra con el codigo o si cita sus lineas: medido, a veces lo explica con
# palabras ("comprueba si el socio existe [L135]") sin copiar el codigo, y la respuesta es igual de buena.
# Las comprobaciones de biblioteca_prestar (L135-L157) y las seis rutas (L319-L324).
COMPROBACIONES = [
    ("socio desconocido", r"socio_desconocido|biblioteca_socio\b|datos_socio", (135, 137)),
    ("socio bloqueado por deuda", r"socio_bloqueado|MULTA_BLOQUEO|biblioteca_deuda", (139, 140)),
    ("cupo del dia", r"cupo_agotado|cupo_del_dia", (142, 143)),
    ("demasiados activos", r"demasiados_activos|PRESTAMOS_MAX_ACTIVOS", (145, 146)),
    ("libro desconocido", r"libro_desconocido|biblioteca_libro\b", (148, 150)),
    ("libro ya prestado", r"libro_prestado|\['estado'\]", (152, 153)),
    ("libro reservado por otro", r"libro_reservado|reservado_por", (155, 156)),
]
RUTAS = [
    ("GET /api/libros", r"/api/libros(?![/\w])", (319, 319)),
    ("GET /api/libros/{id}", r"/api/libros/\{id\}", (320, 320)),
    ("POST /api/prestamos", r"/api/prestamos", (321, 321)),
    ("POST /api/devoluciones", r"/api/devoluciones", (322, 322)),
    ("POST /api/renovaciones", r"/api/renovaciones", (323, 323)),
    ("GET /api/socios/{id}/prestamos", r"/api/socios/\{id\}/prestamos", (324, 324)),
]
# Las lineas que tiene que encontrar localizar_en_archivo: el tope (L19), la cuenta y la comparacion
# (L118-L123) y donde se usa (L142); las seis rutas (L319-L324). Si cambias api.php, comprueba que siguen
# siendo estas.
CASOS = [
    ("localizar", API, "donde se comprueba el limite diario de prestamos?", {19, 118, 121, 122, 123, 142}),
    ("preguntar", API, "que comprobaciones hace el servidor, y en que orden, antes de prestar un libro?", COMPROBACIONES),
    ("localizar", API, "donde se registran las rutas de la API?", {319, 320, 321, 322, 323, 324}),
    ("preguntar", API, "que rutas tiene la API y para que sirve cada una?", RUTAS),
]


def puntuar(tipo: str, respuesta: str, esperadas) -> dict:
    """La nota de una respuesta: cuantas cosas esperadas tiene y cuales faltan. En preguntar, ademas, si las
    dice en el orden del codigo y cuantas citas ha marcado Python con '?' o ha tenido que corregir."""
    if tipo == "localizar":
        vistas = {int(n) for n in re.findall(r"^(\d+)\| ", respuesta, re.M)}
        return {"aciertos": len(esperadas & vistas), "total": len(esperadas), "faltan": sorted(esperadas - vistas)}
    citas = [(m.start(), int(m.group(1)), int(m.group(2) or m.group(1))) for m in s.CITA.finditer(respuesta)]
    donde = []  # (dato, primera posicion en la que sale, o None)
    for dato, patron, (ini, fin) in esperadas:
        m = re.search(patron, respuesta, re.I)
        sitios = ([m.start()] if m else []) + [p for p, a, b in citas if a <= fin and ini <= b]
        donde.append((dato, min(sitios) if sitios else None))
    posiciones = [p for _, p in donde if p is not None]
    corregidas = re.search(r"Python ha corregido (\d+)", respuesta)
    return {"aciertos": len(posiciones), "total": len(esperadas), "faltan": [dato for dato, p in donde if p is None],
            "en_orden": posiciones == sorted(posiciones), "dudosas": len(s.CITA_DUDOSA.findall(respuesta)),
            "corregidas": int(corregidas.group(1)) if corregidas else 0}


def ejecutar(tipo: str, ruta: str, pregunta: str) -> str:
    return s.localizar_en_archivo(ruta, pregunta) if tipo == "localizar" else s.preguntar_a_archivo(ruta, pregunta)


if __name__ == "__main__":
    solo = sys.argv[1:]  # p. ej.: python prueba_ollama.py 0 1
    for i, (tipo, ruta, pregunta, esperadas) in enumerate(CASOS):
        if solo and str(i) not in solo:
            continue
        t = time.time()
        r = ejecutar(tipo, ruta, pregunta)
        print(f"\n######## caso {i}: {tipo} | {os.path.basename(ruta)} | {pregunta}  ({time.time() - t:.0f} s)\n")
        print(r[:6000] + ("\n[... recortado en la prueba ...]" if len(r) > 6000 else ""))
        print(f"\n>>> nota: {puntuar(tipo, r, esperadas)}")
        if tipo == "preguntar":
            # cada cita contra el archivo: la linea citada, para revisarla a mano
            _, lineas, _ = s._leer(ruta)
            citas = sorted({int(m.group(1)) for m in s.CITA.finditer(r)})
            print("\n>>> lineas citadas (primeras 12):")
            for n in citas[:12]:
                print(f"    L{n}: {lineas[n - 1].strip()[:110] if n <= len(lineas) else '(no existe)'}")
