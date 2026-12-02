# Compara modelos con los casos de prueba_ollama.py: la nota de cada caso, las citas dudosas, el tiempo y la
# grafica que usa de verdad (lo que dice Ollama y el pico que marca nvidia-smi), junto a lo que estima
# analizar_grafica.py. Sirve para decidir si merece la pena usar menos grafica con un modelo mas pequeno.
# Con Ollama abierto y los modelos descargados (ollama pull ...), desde la carpeta del proyecto:
#   .venv\Scripts\python.exe -B pruebas\comparar_modelos.py qwen2.5-coder:7b/2 qwen2.5-coder:3b/2 qwen2.5-coder:1.5b/1
# Cada variante es modelo/bloques a la vez, y opcionalmente /capas: cuantas capas del modelo van a la grafica
# (el resto, al procesador; 0 = todo en el procesador, como en un PC sin grafica). Por ejemplo,
# qwen2.5-coder:7b/1/14 pone 14 de sus 28 capas en la grafica. Antes de cada variante se vacia la grafica.
# La ventana se cambia con ALREAIDY_NUM_CTX (p. ej. 4096).
#
# Medido el 30-11-2026 (RTX 5050 de 8 GB, i5-14500HX, 16 GB de RAM, Ollama 0.40.5), los 4 casos. Las del
# 29-11 llevaban 2 s de mas en cada llamada (Ollama por localhost). El tiempo de una misma variante cambia de
# una tanda a otra (de 31 a 76 s con las 28 capas): lo que vale es la proporcion dentro de una tanda.
#   7b, 28 de 28 capas en la grafica: 10/12, 7/7, 6/6 | 76 s  | 4,8 GB de grafica
#   7b, 21 capas:                      igual            | 97 s  | 3,7 GB  (1,3 veces mas)
#   7b, 14 capas:                      igual            | 122 s | 3,0 GB  (1,6)
#   7b,  7 capas:                      igual            | 151 s | 1,8 GB  (2,0)
#   7b,  0 capas (solo procesador):    igual            | 708 s | 0,5 GB  (9,3)
#   7b con ventana 4096 (29-11):       11/12, 6/7, 6/6  |       | 4,7 GB (ahorra poco)
#   3b y 1.5b: preguntar_a_archivo no sirve (0/7, 0/6: contestan NADA a los bloques que si tienen que ver).
# Repartir el 7b entre grafica y procesador da las mismas respuestas, solo mas despacio. Con 2 bloques a la
# vez no cambia nada: Ollama atiende de uno en uno (OLLAMA_NUM_PARALLEL=1 por defecto).
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prueba_ollama as p  # noqa: E402  (importa tambien el servidor)

s = p.s
g = s.grafica_local
# Las capas en la grafica las pone este script (num_gpu en cada llamada) sin que el servidor lo sepa: su aviso
# de grafica ocupada creeria que hay un juego abierto y sacaria el modelo tras cada consulta, y medir costaria
# recargarlo cada vez.
s._aviso_grafica = lambda: ""
OLLAMA = s.OLLAMA


def _pedir(ruta, datos=None):
    peticion = urllib.request.Request(OLLAMA + ruta, data=json.dumps(datos).encode() if datos else None,
                                      method="POST" if datos else "GET", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def cargados():
    return _pedir("/api/ps").get("models", [])


def vaciar_grafica():
    for m in cargados():
        _pedir("/api/generate", {"model": m["name"], "keep_alive": 0})
    for _ in range(40):
        if not cargados():
            return
        time.sleep(0.5)


def grafica_en_uso():
    """GB de la grafica en uso ahora (nvidia-smi), o None si no hay nvidia-smi."""
    try:
        salida = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                capture_output=True, text=True, timeout=15).stdout
        return max(int(x) for x in salida.split()) / 1024
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class Pico(threading.Thread):
    """Lo maximo que marca nvidia-smi mientras dura la variante."""

    def __init__(self):
        super().__init__(daemon=True)
        self.maximo, self.parar = None, threading.Event()

    def run(self):
        while not self.parar.is_set():
            ahora = grafica_en_uso()
            if ahora is not None:
                self.maximo = max(self.maximo or 0, ahora)
            self.parar.wait(0.5)


def gb(x):
    return "-" if x is None else f"{x:.1f}".replace(".", ",")


_post_de_verdad = s._post


def medir(modelo, paralelo, capas=None):
    os.environ["ALREAIDY_MODELO"], os.environ["ALREAIDY_PARALELO"] = modelo, str(paralelo)

    def post(ruta, datos):  # las capas en la grafica van en cada llamada al modelo (num_gpu de Ollama)
        if capas is not None and ruta == "/api/generate":
            datos = {**datos, "options": {**datos.get("options", {}), "num_gpu": capas}}
        return _post_de_verdad(ruta, datos)

    s._post = post
    vaciar_grafica()
    base = grafica_en_uso()
    pico = Pico()
    pico.start()
    inicio, notas = time.time(), []
    for tipo, ruta, pregunta, esperadas in p.CASOS:
        t = time.time()
        respuesta = p.ejecutar(tipo, ruta, pregunta)
        nota = p.puntuar(tipo, respuesta, esperadas)
        nota.update(tipo=tipo, segundos=time.time() - t, error=respuesta[:200] if respuesta.startswith(("ERROR", "ESPERA")) else "")
        notas.append(nota)
    total = time.time() - inicio
    ollama_gb = sum(m.get("size_vram", 0) for m in cargados()) / 2**30
    pico.parar.set()
    pico.join()
    pesos = next(((w, kb) for nombre, w, kb in g.MODELOS if nombre == modelo), None)
    estimada = g.uso_gb(pesos[0], pesos[1], s.NUM_CTX) if pesos else None
    medida = (pico.maximo - base) if pico.maximo is not None and base is not None else None
    s._post = _post_de_verdad
    if capas is not None:
        estimada = None  # la estimacion es para el modelo entero en la grafica
    return {"variante": f"{modelo} x{paralelo}" + (f" {capas} capas" if capas is not None else ""),
            "notas": notas, "total": total,
            "estimada": estimada, "ollama": ollama_gb, "medida": medida}


def informe(resultados):
    print("\nvariante                  localizar  comprobaciones  rutas  citas '?'  corregidas  tiempo   "
          "grafica GB: estimada / Ollama / medida")
    for r in resultados:
        loc = [n for n in r["notas"] if n["tipo"] == "localizar"]
        pre = [n for n in r["notas"] if n["tipo"] == "preguntar"]
        comp, rutas = pre
        print(f"{r['variante']:<25} {sum(n['aciertos'] for n in loc):>2}/{sum(n['total'] for n in loc):<6}"
              f"{comp['aciertos']:>3}/{comp['total']}{' en orden' if comp['en_orden'] else ' DESORDEN'}  "
              f"{rutas['aciertos']:>2}/{rutas['total']}  {sum(n['dudosas'] for n in pre):>6}  "
              f"{sum(n['corregidas'] for n in pre):>9}  {r['total']:>5.0f} s   "
              f"{gb(r['estimada'])} / {gb(r['ollama'])} / {gb(r['medida'])}")
    print("\nDetalle (lo que falta y el tiempo de cada caso):")
    for r in resultados:
        print(f"  {r['variante']}")
        for i, n in enumerate(r["notas"]):
            print(f"    caso {i} ({n['tipo']}, {n['segundos']:.0f} s): {n['aciertos']}/{n['total']}"
                  + (f", faltan {n['faltan']}" if n["faltan"] else "") + (f"  {n['error']}" if n["error"] else ""))


if __name__ == "__main__":
    variantes = sys.argv[1:] or ["qwen2.5-coder:7b/2"]
    resultados = []
    for v in variantes:
        modelo, paralelo, capas = (v.split("/") + ["", ""])[:3]
        print(f"Midiendo {modelo} con {paralelo or 1} bloque(s) a la vez"
              + (f" y {capas} capas en la grafica" if capas else "") + " ...", flush=True)
        resultados.append(medir(modelo, int(paralelo or 1), int(capas) if capas else None))
    vaciar_grafica()
    informe(resultados)
