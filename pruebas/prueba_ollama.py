# Prueba con el modelo de verdad (Ollama + qwen2.5-coder:7b) sobre un ejemplo inventado (pruebas\ejemplos\api.php,
# la API de prestamos de una biblioteca), con respuestas conocidas.
# Con Ollama abierto:  .venv\Scripts\python.exe -B pruebas\prueba_ollama.py [numeros de caso, p. ej. 0 2]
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
import servidor_mcp as s  # noqa: E402

API = os.path.join(AQUI, "ejemplos", "api.php")
# Las lineas que tiene que encontrar: el tope (L19), la cuenta y la comparacion (L118-L123) y donde se usa
# (L142); las seis rutas (L319-L324). Si cambias api.php, comprueba que siguen siendo estas.
CASOS = [
    ("localizar", API, "donde se comprueba el limite diario de prestamos?", {19, 118, 121, 122, 123, 142}),
    ("preguntar", API, "que comprobaciones hace el servidor, y en que orden, antes de prestar un libro?", None),
    ("localizar", API, "donde se registran las rutas de la API?", {319, 320, 321, 322, 323, 324}),
    ("preguntar", API, "que rutas tiene la API y para que sirve cada una?", None),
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
