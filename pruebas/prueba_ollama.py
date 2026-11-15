# Prueba con el modelo de verdad (Ollama + qwen2.5-coder:7b) sobre codigo de un proyecto de ejemplo, con respuestas conocidas.
# Con Ollama abierto:  .venv\Scripts\python.exe -B pruebas\prueba_ollama.py [numeros de caso, p. ej. 0 2]
# Medido el 14-11-2026 (RTX 5050): api.php 3-17 s; funciones.php ~13 s (localizar) y ~25 s (preguntar).
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
LECTOR = os.path.dirname(AQUI)
sys.path.insert(0, LECTOR)
import servidor_mcp as s  # noqa: E402

WEB = os.path.join(os.path.dirname(LECTOR), "proyecto-de-ejemplo")
API = os.path.join(WEB, "api.php")
FUNCIONES = os.path.join(WEB, "funciones.php")
CASOS = [
    ("localizar", API, "donde se comprueba el limite diario de prestamos?", {68, 126, 127, 128, 129, 130}),
    ("preguntar", API, "que comprobaciones hace el servidor, y en que orden, antes de prestar un libro?", None),
    ("localizar", FUNCIONES, "donde se registran las rutas de la API?", None),
    ("preguntar", FUNCIONES, "que rutas tiene la API y para que sirve cada una?", None),
]
solo = sys.argv[1:]  # p. ej.: python prueba_ollama.py 0 1
for i, (tipo, ruta, pregunta, esperadas) in enumerate(CASOS):
    if solo and str(i) not in solo:
        continue
    t = time.time()
    if tipo == "localizar":
        r = s.localizar_en_archivo(ruta, pregunta)
    else:
        r = s.preguntar_a_archivo(ruta, pregunta)
    print(f"\n######## caso {i}: {tipo} | {os.path.basename(ruta)} | {pregunta}  ({time.time() - t:.0f} s)\n")
    print(r[:6000] + ("\n[... recortado en la prueba ...]" if len(r) > 6000 else ""))
    if esperadas:
        vistas = {int(n) for n in re.findall(r"^(\d+)\| ", r, re.M)}
        print(f"\n>>> lineas esperadas encontradas: {sorted(esperadas & vistas)} | que faltan: {sorted(esperadas - vistas)}")
    if tipo == "preguntar":
        # comprobar cada cita contra el archivo: imprime la linea citada para revisarla a mano
        _, lineas, _ = s._leer(ruta)
        citas = sorted({int(m.group(1)) for m in s.CITA.finditer(r)})
        print("\n>>> lineas citadas (primeras 12):")
        for n in citas[:12]:
            print(f"    L{n}: {lineas[n - 1].strip()[:110] if n <= len(lineas) else '(no existe)'}")
