# El servidor de verdad, con el Python de su .venv y sin forzar UTF-8, hablando por MCP (stdio) como Claude Code.
#   python -B pruebas\prueba_protocolo.py
# Si Ollama esta cerrado, localizar devuelve el ERROR que lo explica: tambien vale como prueba.
import json
import os
import subprocess

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(RAIZ, ".venv", "Scripts", "python.exe")
SERVIDOR = os.path.join(RAIZ, "alreaidy", "servidor_mcp.py")
EJEMPLOS = os.path.join(RAIZ, "pruebas", "ejemplos")  # archivos inventados: una app de prestamos de una biblioteca
NOTAS = os.path.join(EJEMPLOS, "NOTAS.md")
API = os.path.join(EJEMPLOS, "api.php")

entorno = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
p = subprocess.Popen([PY, SERVIDOR], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=entorno)
n = 0


def pedir(metodo, params=None, notificacion=False):
    global n
    m = {"jsonrpc": "2.0", "method": metodo, **({"params": params} if params is not None else {})}
    if not notificacion:
        n += 1
        m["id"] = n
    p.stdin.write((json.dumps(m) + "\n").encode("utf-8"))
    p.stdin.flush()
    while not notificacion:
        linea = p.stdout.readline()
        if not linea:
            raise SystemExit("se cerro: " + p.stderr.read().decode("utf-8", "replace")[-1500:])
        r = json.loads(linea.decode("utf-8"))
        if r.get("id") == n:
            return r


inicio = pedir("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                             "clientInfo": {"name": "prueba", "version": "1"}})
print("instrucciones para el agente:", inicio["result"].get("instructions"), "\n")
pedir("notifications/initialized", notificacion=True)
print("herramientas:", [h["name"] for h in pedir("tools/list")["result"]["tools"]])
texto = pedir("tools/call", {"name": "mapa_archivo", "arguments": {"ruta": NOTAS}})["result"]["content"][0]["text"]
print("\n".join(texto.splitlines()[:6]))
print("\nacentos intactos (revisión, Qué se ha cambiado):", "revisión" in texto and "Qué se ha cambiado" in texto)
texto = pedir("tools/call", {"name": "localizar_en_archivo",
                             "arguments": {"ruta": API, "pregunta": "donde se comprueba el limite diario de prestamos?"}})["result"]["content"][0]["text"]
print("\nlocalizar con Ollama de verdad:\n" + "\n".join(texto.splitlines()[:8]))
p.stdin.close()
p.wait(timeout=20)
print("\nservidor cerrado, codigo", p.returncode)
