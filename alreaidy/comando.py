"""El comando alreaidy. 'py -m alreaidy instalar' lo deja en tu PATH, y desde entonces funciona en cualquier
ventana nueva de cmd o PowerShell.

    alreaidy            el estado: tu grafica, el modelo de IA y en que agentes esta activo
    alreaidy instalar   termina la instalacion despues de pip: grafica, Ollama, agentes y este comando
    alreaidy modelo     los modelos que puedes elegir; con un nombre (auto, ninguno...), lo pone
    alreaidy activar    lo pone en Claude Code y en Codex (en los que tengas)
    alreaidy desactivar lo quita de ellos, sin borrar nada
    alreaidy desinstalar  lo quita de este PC (pregunta antes)
    alreaidy ayuda      lo que puede hacer

Habla en el idioma de Windows, y las ordenes valen tambien en ingles y en catalan (install, model, enable...;
la lista, en idioma.py). Sin el comando, es lo mismo:  py -m alreaidy ...
Solo usa la biblioteca estandar de Python (y los modulos de Alreaidy).
"""
import os
import re
import shutil
import subprocess
import sys

from . import __version__
from . import grafica as analizar_grafica
from . import idioma
from . import instalar
from . import ollama_local
from .idioma import t

NOMBRE = instalar.NOMBRE
NINGUNO = instalar.NINGUNO


def _gb(valor) -> str:
    try:
        return analizar_grafica._gb(float(valor))
    except (TypeError, ValueError):
        return "?"


def _con_orden(clave: str) -> str:
    """'alreaidy activar', con la orden en el idioma de la persona."""
    return f"{NOMBRE} {idioma.orden(clave)}"


def _no_instalado() -> str:
    return t("no instalado", "not installed", "no instal·lat")


def _no_activo() -> str:
    return t(f"no activo ({_con_orden('activar')})", f"not enabled ({_con_orden('activar')})",
             f"no activat ({_con_orden('activar')})")


def _activo(otra: str = "") -> str:
    if not otra:
        return t("activo", "enabled", "activat")
    return t(f"activo, pero con otra copia de Alreaidy ({otra})", f"enabled, but with another copy of Alreaidy ({otra})",
             f"activat, però amb una altra còpia d'Alreaidy ({otra})")


def _claude_code() -> str:
    """Si Alreaidy esta activo en Claude Code, y con que copia."""
    claude = instalar._claude()
    if not claude:
        return _no_instalado()
    r = subprocess.run([claude, "mcp", "get", NOMBRE], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0:
        return _no_activo()
    if instalar._registrado_igual(r.stdout, [instalar.PYTHON, instalar.SERVIDOR]):
        return _activo()
    return _activo(instalar._campo(r.stdout, "Args"))


def _codex() -> str:
    """Si Alreaidy esta activo en Codex (en su config.toml), y con que copia."""
    carpeta = instalar._carpeta_codex()
    if not (shutil.which("codex") or os.path.isdir(carpeta)):
        return _no_instalado()
    try:
        with open(os.path.join(carpeta, "config.toml"), encoding="utf-8-sig") as f:
            texto = f.read()
    except OSError:
        texto = ""
    servidor = instalar._servidor_en_codex(texto)
    if not servidor:
        return _no_activo()
    try:
        import tomllib
        activo = tomllib.loads(texto).get("mcp_servers", {}).get(NOMBRE, {}).get("enabled", True)
    except Exception:
        activo = True
    if not activo:
        return t(f"desactivado ({_con_orden('activar')})", f"disabled ({_con_orden('activar')})",
                 f"desactivat ({_con_orden('activar')})")
    if os.path.normcase(os.path.abspath(servidor)) == os.path.normcase(instalar.SERVIDOR):
        return _activo()
    return _activo(servidor)


def _ollama() -> str:
    if ollama_local.abierto(analizar_grafica.OLLAMA):
        return t("abierto", "open", "obert")
    if ollama_local.ejecutable():
        return t("instalado y cerrado (Alreaidy lo abre solo cuando hace falta)",
                 "installed and closed (Alreaidy opens it by itself when needed)",
                 "instal·lat i tancat (Alreaidy l'obre sol quan cal)")
    return _no_instalado()


def _ia(seccion: dict, recomendado: dict, auto: bool, modelo: str) -> str:
    """La linea de la IA del estado."""
    if not modelo:
        return t("sin elegir todavia", "not chosen yet", "encara sense triar")
    if modelo == analizar_grafica.SIN_IA:
        porque = (t("(la grafica no llega al minimo)", "(the graphics card doesn't reach the minimum)",
                    "(la gràfica no arriba al mínim)") if auto else "(modelo: ninguno)")
        return t(f"sin IA {porque}: solo el mapa y la busqueda", f"no AI {porque}: only the map and the search",
                 f"sense IA {porque}: només el mapa i la cerca")
    try:
        descargado = modelo in analizar_grafica.modelos_instalados()
    except Exception:
        descargado = False
    capas, todas = recomendado.get("capas_grafica"), analizar_grafica.CAPAS_IA
    donde = ""
    if auto and isinstance(capas, int):
        donde = (t("; entera en la grafica", "; entirely on the graphics card", "; sencera a la gràfica")
                 if capas >= todas else
                 t(f"; {capas} de {todas} partes en la grafica, el resto en el procesador",
                   f"; {capas} of {todas} parts on the graphics card, the rest on the processor",
                   f"; {capas} de {todas} parts a la gràfica, la resta al processador"))
    return (modelo
            + (t(" (la recomendada para tu grafica)", " (the recommended one for your graphics card)",
                 " (la recomanada per a la teva gràfica)") if auto else
               t(" (elegido a mano)", " (chosen by hand)", " (triat a mà)"))
            + (t("; descargado", "; downloaded", "; baixat") if descargado else
               t("; aun no descargado (se descarga solo)", "; not downloaded yet (it downloads by itself)",
                 "; encara no baixat (es baixa sol)"))
            + donde)


def estado(argumentos=()) -> int:
    ruta = analizar_grafica.ruta_config()
    seccion = analizar_grafica.leer_seccion(ruta)
    grafica = seccion.get("grafica") if isinstance(seccion.get("grafica"), dict) else {}
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    elegido = seccion.get("modelo")
    auto = elegido in (None, "", "auto")
    modelo = str(recomendado.get("modelo") if auto else elegido) if (recomendado or not auto) else ""

    if grafica:
        de_la_grafica = (f"{analizar_grafica.nombre_grafica(grafica.get('nombre', '?'))} "
                         f"({_gb(grafica.get('vram_gb'))} GB): {analizar_grafica.nivel(recomendado)}")
    else:
        de_la_grafica = t("sin analizar (se analiza al instalar y la primera vez que se usa la IA)",
                          "not analyzed yet (it is analyzed on install and the first time the AI is used)",
                          "sense analitzar (s'analitza en instal·lar i la primera vegada que es fa servir la IA)")
    lineas = [(t("Grafica", "Graphics card", "Gràfica"), de_la_grafica),
              (t("IA", "AI", "IA"), _ia(seccion, recomendado, auto, modelo)),
              ("Ollama", _ollama()),
              ("Claude Code", _claude_code()),
              ("Codex", _codex()),
              (t("Ajustes", "Settings", "Ajustos"),
               t(f"{ruta} (seccion alreaidy)", f"{ruta} (alreaidy section)", f"{ruta} (secció alreaidy)"))]
    ancho = max(len(etiqueta) for etiqueta, _ in lineas) + 3  # la etiqueta, los dos puntos y dos espacios
    print(t(f"Alreaidy {__version__} ({NOMBRE}) en {instalar.PAQUETE}\n",
            f"Alreaidy {__version__} ({NOMBRE}) in {instalar.PAQUETE}\n",
            f"Alreaidy {__version__} ({NOMBRE}) a {instalar.PAQUETE}\n"))
    for etiqueta, valor in lineas:
        print(f"  {etiqueta + ':':<{ancho}}{valor}")
    if not grafica:
        print(t(f"\nPara terminar de instalarlo, escribe: {instalar.OTRA_VEZ}",
                f"\nTo finish installing it, type: {instalar.OTRA_VEZ}",
                f"\nPer acabar d'instal·lar-lo, escriu: {instalar.OTRA_VEZ}"))
    print(t(f"\nEscribe '{_con_orden('ayuda')}' para ver lo que puedes hacer.",
            f"\nType '{_con_orden('ayuda')}' to see what you can do.",
            f"\nEscriu '{_con_orden('ayuda')}' per veure què pots fer."))
    return 0


def instalar_aqui(argumentos=()) -> int:
    """Termina la instalacion despues de pip. Con 'si' (o 'yes'), sin preguntar."""
    return instalar.main(sin_preguntar=_dice_si(argumentos))


def _dice_si(argumentos) -> bool:
    return any(idioma.es_si(a) for a in argumentos) or os.environ.get("ALREAIDY_SI") == "1"


def _en_agentes(activo: bool) -> int:
    """Pone o quita Alreaidy en Claude Code y en Codex (en los que tengas)."""
    print(t(f"{'Activando' if activo else 'Desactivando'} Alreaidy en tus agentes.",
            f"{'Enabling' if activo else 'Disabling'} Alreaidy in your agents.",
            f"{'Activant' if activo else 'Desactivant'} Alreaidy als teus agents.") + "\n\nClaude Code:")
    en_claude = instalar.claude_code(titulo=False) if activo else instalar.quitar_de_claude_code()
    print("Codex:")
    en_codex = instalar.codex(activo=activo, titulo=False)
    if en_claude is None and en_codex is None:
        print(t("\nNo he encontrado ni Claude Code ni Codex.", "\nI found neither Claude Code nor Codex.",
                "\nNo he trobat ni Claude Code ni Codex."))
        return 1
    if False in (en_claude, en_codex):
        print(t("\nEn alguno no se ha podido: mira los mensajes de arriba.",
                "\nIt couldn't be done in one of them: see the messages above.",
                "\nEn algun no s'ha pogut: mira els missatges de dalt."))
        return 1
    if activo:
        print(t("\nListo: abre una conversacion nueva en tu agente para que lo vea.",
                "\nDone: open a new conversation in your agent so it can see it.",
                "\nFet: obre una conversa nova al teu agent perquè el vegi."))
    else:
        volver = _con_orden("activar")
        print(t(f"\nListo: desde la proxima conversacion, tu agente ya no lo vera. Para volver: {volver}",
                f"\nDone: from the next conversation on, your agent won't see it. To bring it back: {volver}",
                f"\nFet: des de la pròxima conversa, el teu agent ja no el veurà. Per tornar-lo a posar: {volver}"))
    return 0


def activar(argumentos=()) -> int:
    return _en_agentes(True)


def desactivar(argumentos=()) -> int:
    return _en_agentes(False)


# Lo medido con pruebas\comparar_modelos.py (29 y 30-11-2026), para elegir con conocimiento
NO_SIRVEN = {"qwen2.5-coder:3b", "qwen2.5-coder:1.5b"}  # rapidos, pero sus respuestas no sirven
NOTAS = {
    "qwen2.5-coder:32b": t("sin medir; mucho mas lento", "not measured; much slower", "sense mesurar; molt més lent"),
    "qwen2.5-coder:14b": t("sin medir; mas lento", "not measured; slower", "sense mesurar; més lent"),
    "qwen2.5-coder:7b": t("responde bien (medido)", "answers well (measured)", "respon bé (mesurat)"),
}
NOTAS.update({nombre: t("rapido, pero sus respuestas no sirven (medido)", "fast, but its answers are useless (measured)",
                        "ràpid, però les seves respostes no serveixen (mesurat)") for nombre in NO_SIRVEN})
NOMBRE_DE_MODELO = re.compile(r"^[\w.\-/:]+$")  # como los de Ollama: qwen2.5-coder:7b, hf.co/x/y:q4


def _instalados() -> set:
    try:
        return analizar_grafica.modelos_instalados()
    except Exception:
        return set()


def _donde_cabe(seccion: dict, pesos: float, kb: int) -> str:
    grafica = seccion.get("grafica") if isinstance(seccion.get("grafica"), dict) else {}
    try:
        total = float(grafica.get("vram_gb") or 0)
    except (TypeError, ValueError):
        total = 0.0
    if total < analizar_grafica.MINIMO_GB - 0.25:
        return t("sin grafica que llegue: muy lento", "no graphics card good enough: very slow",
                 "sense gràfica que hi arribi: molt lent")
    if analizar_grafica.uso_gb(pesos, kb) <= total - analizar_grafica.RESERVA_MIN_GB:
        return t("cabe en tu grafica", "fits on your graphics card", "cap a la teva gràfica")
    return t("no cabe entero en tu grafica: mas lento", "doesn't fully fit on your graphics card: slower",
             "no cap sencer a la teva gràfica: més lent")


def _ver_modelos(seccion: dict) -> int:
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    elegido = seccion.get("modelo")
    auto = elegido in (None, "", "auto")
    instalados = _instalados()
    ahora, el_recomendado = (recomendado.get("modelo", "?") if auto else elegido), recomendado.get("modelo", "?")
    print(t(f"Modelo de IA ahora: {ahora}", f"AI model now: {ahora}", f"Model d'IA ara: {ahora}")
          + (t(" (auto: el recomendado para tu grafica)", " (auto: the recommended one for your graphics card)",
               " (auto: el recomanat per a la teva gràfica)") if auto else
             t(" (elegido a mano)", " (chosen by hand)", " (triat a mà)"))
          + t("\n\nPuedes elegir:", "\n\nYou can choose:", "\n\nPots triar:"))
    filas = [("auto", t(f"el recomendado para tu grafica (ahora, {el_recomendado})",
                        f"the recommended one for your graphics card (now, {el_recomendado})",
                        f"el recomanat per a la teva gràfica (ara, {el_recomendado})")),
             (analizar_grafica.SIN_IA, t("sin IA: solo el mapa y la busqueda, que van al instante",
                                         "no AI: only the map and the search, which are instant",
                                         "sense IA: només el mapa i la cerca, que van a l'instant"))]
    bajado, sin_bajar = t("descargado", "downloaded", "baixat"), t("sin bajar", "to download", "sense baixar")
    ancho = max(len(bajado), len(sin_bajar))
    for nombre, pesos, kb in analizar_grafica.MODELOS:
        filas.append((nombre, f"{_gb(pesos):>4} GB  {bajado if nombre in instalados else sin_bajar:<{ancho}}  "
                              f"{NOTAS.get(nombre, '')}; {_donde_cabe(seccion, pesos, kb)}"))
    marcado = "auto" if auto else str(elegido)
    for nombre, texto in filas:
        mostrado = NINGUNO if nombre == analizar_grafica.SIN_IA else nombre
        print(f"  {'>' if nombre == marcado else ' '} {mostrado:<19} {texto}")
    cambiarlo = f"{_con_orden('modelo')} {t('<nombre>', '<name>', '<nom>')}"
    print(t(f"\nTambien vale el nombre de cualquier otro modelo de Ollama.\nPara cambiarlo: {cambiarlo} "
            "(se nota en la proxima conversacion de tu agente).",
            f"\nThe name of any other Ollama model works too.\nTo change it: {cambiarlo} "
            "(it takes effect in your agent's next conversation).",
            f"\nTambé val el nom de qualsevol altre model d'Ollama.\nPer canviar-lo: {cambiarlo} "
            "(es nota a la pròxima conversa del teu agent)."))
    return 0


def _poner_modelo(ruta: str, nuevo: str) -> int:
    nuevo = nuevo.strip().strip("\"'")
    if nuevo.lower() == "auto":
        nuevo = "auto"
    elif nuevo.lower() in idioma.SIN_IA:  # ninguno, none o cap: se guarda siempre como 'ninguno'
        nuevo = analizar_grafica.SIN_IA
    elif not NOMBRE_DE_MODELO.match(nuevo):
        print(t(f"'{nuevo}' no parece el nombre de un modelo de Ollama (por ejemplo: qwen2.5-coder:7b).",
                f"'{nuevo}' doesn't look like an Ollama model name (for example: qwen2.5-coder:7b).",
                f"'{nuevo}' no sembla el nom d'un model d'Ollama (per exemple: qwen2.5-coder:7b)."))
        return 2
    seccion = analizar_grafica.elegir(ruta, modelo=nuevo)
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    usado = str(recomendado.get("modelo", "")) if nuevo == "auto" else nuevo
    print(t(f"Guardado en {ruta}: modelo: {nuevo}", f"Saved in {ruta}: modelo: {nuevo}", f"Desat a {ruta}: modelo: {nuevo}")
          + (t(f" (ahora, {usado})", f" (now, {usado})", f" (ara, {usado})") if nuevo == "auto" else "") + ".")
    if usado == analizar_grafica.SIN_IA:
        print(t("Alreaidy ira sin IA: tu agente solo vera el mapa y la busqueda.",
                "Alreaidy will run without AI: your agent will only see the map and the search.",
                "Alreaidy anirà sense IA: el teu agent només veurà el mapa i la cerca."))
    elif usado:
        completo = ollama_local.nombre_completo(usado)
        if completo in NO_SIRVEN:
            nota, mejor = NOTAS[completo], analizar_grafica.MODELO_IA
            print(t(f"Ojo: {nota}. El recomendado es {mejor}.", f"Careful: {nota}. The recommended one is {mejor}.",
                    f"Compte: {nota}. El recomanat és {mejor}."))
        if completo not in _instalados():
            base = analizar_grafica.OLLAMA
            if not (ollama_local.ejecutable() or ollama_local.abierto(base)):
                print(t(f"Para la IA hace falta Ollama, y no esta instalado. Escribe: {instalar.OTRA_VEZ}",
                        f"The AI needs Ollama, and it isn't installed. Type: {instalar.OTRA_VEZ}",
                        f"Per a la IA cal Ollama, i no està instal·lat. Escriu: {instalar.OTRA_VEZ}"))
            elif instalar.preguntar(t(f"{completo} no esta descargado. Lo descargo ahora?",
                                      f"{completo} isn't downloaded. Download it now?",
                                      f"{completo} no està baixat. El baixo ara?"), True, sin_consola=False):
                if ollama_local.abrir(base):
                    instalar.descargar_modelo(base, completo)
                else:
                    print(t("Ollama no ha arrancado: lo descargara Alreaidy solo la primera vez que lo use.",
                            "Ollama didn't start: Alreaidy will download it by itself the first time it uses it.",
                            "Ollama no ha arrencat: Alreaidy el baixarà sol la primera vegada que el faci servir."))
            else:
                print(t("Lo descargara Alreaidy solo la primera vez que lo use (mientras, avisa con ESPERA).",
                        "Alreaidy will download it by itself the first time it uses it (meanwhile, it warns with "
                        "ESPERA).",
                        "Alreaidy el baixarà sol la primera vegada que el faci servir (mentrestant, avisa amb "
                        "ESPERA)."))
    print(t("Abre una conversacion nueva en tu agente para que lo use.",
            "Open a new conversation in your agent so it uses it.",
            "Obre una conversa nova al teu agent perquè el faci servir."))
    return 0


def modelo(argumentos=()) -> int:
    """Sin nada: los modelos que puedes elegir. Con un nombre (auto, ninguno o un modelo de Ollama): lo pone."""
    ruta = analizar_grafica.ruta_config()
    if argumentos:
        return _poner_modelo(ruta, " ".join(argumentos))
    seccion = analizar_grafica.leer_seccion(ruta)
    if not isinstance(seccion.get("recomendado"), dict):
        seccion = analizar_grafica.elegir(ruta)  # sin analisis aun: lo hace
    return _ver_modelos(seccion)


def _decidir(texto: str, defecto: bool, sin_preguntar: bool) -> bool:
    """Pregunta si o no; con 'si' (o sin nadie delante) vale lo de por defecto, y lo dice."""
    if sin_preguntar:
        print(t(f"  {texto} -> {'si' if defecto else 'no'} (lo de por defecto)",
                f"  {texto} -> {'yes' if defecto else 'no'} (the default)",
                f"  {texto} -> {'sí' if defecto else 'no'} (el valor per defecte)"))
        return defecto
    return instalar.preguntar(texto, defecto)


def _modelo_en_uso() -> str:
    seccion = analizar_grafica.leer_seccion(analizar_grafica.ruta_config())
    elegido = seccion.get("modelo")
    recomendado = seccion.get("recomendado") if isinstance(seccion.get("recomendado"), dict) else {}
    modelo = str(recomendado.get("modelo", "") if elegido in (None, "", "auto") else elegido)
    return "" if modelo in ("", analizar_grafica.SIN_IA) else ollama_local.nombre_completo(modelo)


def _borrar_modelo(modelo: str, otras: list, sin_preguntar: bool) -> None:
    base = analizar_grafica.OLLAMA
    if not modelo:
        print(t("  Esta copia no usaba ninguno.", "  This copy wasn't using any.", "  Aquesta còpia no en feia servir cap."))
    elif otras:
        print(t(f"  Otra copia de Alreaidy ({otras[0]}) lo sigue usando: no lo borro.",
                f"  Another copy of Alreaidy ({otras[0]}) still uses it: I'm not deleting it.",
                f"  Una altra còpia d'Alreaidy ({otras[0]}) encara el fa servir: no l'esborro."))
    elif modelo not in _instalados():
        print(t(f"  {modelo} no estaba descargado.", f"  {modelo} wasn't downloaded.", f"  {modelo} no estava baixat."))
    elif _decidir(t(f"Borro {modelo} para liberar su espacio en disco?", f"Delete {modelo} to free its disk space?",
                    f"Esborro {modelo} per alliberar el seu espai al disc?"), True, sin_preguntar):
        if ollama_local.abrir(base) and ollama_local.borrar(base, modelo):
            print(t(f"  {modelo} borrado.", f"  {modelo} deleted.", f"  {modelo} esborrat."))
        else:
            print(t(f"  No he podido borrarlo: hazlo con 'ollama rm {modelo}'.",
                    f"  I couldn't delete it: do it with 'ollama rm {modelo}'.",
                    f"  No l'he pogut esborrar: fes-ho amb 'ollama rm {modelo}'."))
    else:
        print(t(f"  Lo dejo. Para borrarlo despues: ollama rm {modelo}", f"  Keeping it. To delete it later: ollama rm {modelo}",
                f"  El deixo. Per esborrar-lo després: ollama rm {modelo}"))


def desinstalar(argumentos=()) -> int:
    """Quita Alreaidy de este PC. Con 'si' (o 'yes'), sin preguntar (con lo de por defecto)."""
    sin_preguntar = _dice_si(argumentos)
    propia = analizar_grafica.carpeta_propia(instalar.AQUI)
    print(t(f"Desinstalar Alreaidy ({NOMBRE}) de {instalar.PAQUETE}:\n"
            "  - lo quita de Claude Code, de Codex y del PATH (lo que sea de esta copia)\n"
            + ("  - no borra la carpeta: esta copia tiene la suya propia\n" if propia else
               "  - borra sus ajustes y quita el paquete con pip\n")
            + "  - y te pregunta si borra el modelo de IA (por defecto, si) y si desinstala Ollama (por defecto, no)\n",
            f"Uninstall Alreaidy ({NOMBRE}) from {instalar.PAQUETE}:\n"
            "  - removes it from Claude Code, Codex and the PATH (whatever belongs to this copy)\n"
            + ("  - doesn't delete the folder: this copy has its own\n" if propia else
               "  - deletes its settings and removes the package with pip\n")
            + "  - and asks you whether to delete the AI model (default: yes) and to uninstall Ollama (default: no)\n",
            f"Desinstal·lar Alreaidy ({NOMBRE}) de {instalar.PAQUETE}:\n"
            "  - el treu de Claude Code, de Codex i del PATH (el que sigui d'aquesta còpia)\n"
            + ("  - no esborra la carpeta: aquesta còpia té la seva pròpia\n" if propia else
               "  - esborra els seus ajustos i treu el paquet amb pip\n")
            + "  - i et pregunta si esborra el model d'IA (per defecte, sí) i si desinstal·la Ollama (per defecte, no)\n"))
    if not sin_preguntar and not instalar.preguntar(t("Sigo?", "Go ahead?", "Continuo?"), False):
        print(t("No he tocado nada.", "I haven't touched anything.", "No he tocat res."))
        return 0
    modelo, otras = _modelo_en_uso(), instalar.otras_copias()
    print("\nClaude Code:")
    resultados = [instalar.quitar_de_claude_code(solo_esta=True)]
    print("Codex:")
    resultados.append(instalar.quitar_de_codex())
    print(t(f"El comando {NOMBRE}:", f"The {NOMBRE} command:", f"L'ordre {NOMBRE}:"))
    resultados.append(instalar.quitar_comando())
    print(t("El modelo de IA:", "The AI model:", "El model d'IA:"))
    _borrar_modelo(modelo, otras, sin_preguntar)
    print("Ollama:")
    if not ollama_local.ejecutable():
        print(t("  No esta instalado.", "  It isn't installed.", "  No està instal·lat."))
    elif _decidir(t("Desinstalo tambien Ollama? (si otros programas lo usan, di que no)",
                    "Uninstall Ollama too? (if other programs use it, say no)",
                    "Desinstal·lo també Ollama? (si altres programes el fan servir, digues que no)"), False, sin_preguntar):
        resultados.append(instalar.desinstalar_ollama())
    else:
        print(t("  Lo dejo instalado.", "  Leaving it installed.", "  El deixo instal·lat."))
    print(t("Los ajustes:", "The settings:", "Els ajustos:"))
    resultados.append(instalar.quitar_ajustes())
    print(t("El paquete:", "The package:", "El paquet:"))  # lo ultimo: este mismo programa es parte de el
    resultados.append(instalar.quitar_paquete())
    if False in resultados:
        print(instalar._algo_por_hacer())
        return 1
    print(t("\nAlreaidy desinstalado. Si tenias abierta una conversacion de tu agente, la proxima ya no lo vera.",
            "\nAlreaidy uninstalled. If you had a conversation open in your agent, the next one won't see it.",
            "\nAlreaidy desinstal·lat. Si tenies oberta una conversa del teu agent, la pròxima ja no el veurà."))
    return 0


def ayuda(argumentos=()) -> int:
    nombre = t("<nombre>", "<name>", "<nom>")
    filas = [
        (NOMBRE, t("el estado: tu grafica, el modelo de IA y en que agentes esta activo",
                   "the status: your graphics card, the AI model and which agents it is enabled in",
                   "l'estat: la teva gràfica, el model d'IA i a quins agents està activat")),
        (_con_orden("instalar"), t("termina la instalacion despues de pip (o la repite: no rompe nada)",
                                   "finishes the installation after pip (or repeats it: it breaks nothing)",
                                   "acaba la instal·lació després de pip (o la repeteix: no trenca res)")),
        (_con_orden("modelo"), t("los modelos de IA que puedes elegir, con lo medido de cada uno",
                                 "the AI models you can choose, with what was measured for each",
                                 "els models d'IA que pots triar, amb el que s'ha mesurat de cadascun")),
        (f"{_con_orden('modelo')} {nombre}", t(f"usa ese: auto (el recomendado), {NINGUNO} (sin IA) o un modelo de Ollama",
                                               f"uses that one: auto (the recommended one), {NINGUNO} (no AI) or an "
                                               "Ollama model",
                                               f"fa servir aquest: auto (el recomanat), {NINGUNO} (sense IA) o un model "
                                               "d'Ollama")),
        (_con_orden("activar"), t("lo pone en Claude Code y en Codex (en los que tengas)",
                                  "adds it to Claude Code and Codex (whichever you have)",
                                  "el posa a Claude Code i a Codex (als que tinguis)")),
        (_con_orden("desactivar"), t("lo quita de ellos, sin borrar nada: tus ajustes y el modelo se quedan",
                                     "removes it from them without deleting anything: your settings and the model stay",
                                     "el treu d'ells, sense esborrar res: els teus ajustos i el model es queden")),
        (_con_orden("desinstalar"), t("lo quita de este PC (pregunta antes, y por el modelo y por Ollama)",
                                      "removes it from this PC (it asks first, and about the model and Ollama)",
                                      "el treu d'aquest PC (pregunta abans, i pel model i per Ollama)")),
        (_con_orden("ayuda"), t("esto", "this", "això")),
    ]
    ancho = max(len(orden) for orden, _ in filas) + 3
    print(t(f"{NOMBRE}: el comando de Alreaidy.\n", f"{NOMBRE}: the Alreaidy command.\n", f"{NOMBRE}: l'ordre d'Alreaidy.\n"))
    for orden, que_hace in filas:
        print(f"  {orden:<{ancho}}{que_hace}")
    print(t("\nLo que cambies se nota en la proxima conversacion de tu agente.",
            "\nWhatever you change takes effect in your agent's next conversation.",
            "\nEl que canviïs es nota a la pròxima conversa del teu agent."))
    return 0


ORDENES = {"estado": estado, "instalar": instalar_aqui, "modelo": modelo, "activar": activar,
           "desactivar": desactivar, "desinstalar": desinstalar, "ayuda": ayuda}


def main(argumentos: list) -> int:
    clave = idioma.que_orden(argumentos[0]) if argumentos else "estado"
    if clave not in ORDENES:
        print(t(f"No conozco la orden '{argumentos[0]}'.\n", f"Unknown command '{argumentos[0]}'.\n",
                f"No conec l'ordre '{argumentos[0]}'.\n"))
        ayuda()
        return 2
    return ORDENES[clave](argumentos[1:])


def principal() -> None:
    """La entrada del comando (python -m alreaidy, y el alreaidy que instala pip)."""
    for salida in (sys.stdout, sys.stderr):  # una letra que la consola no tenga sale como '?', sin romper nada
        try:
            salida.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(t("\nCancelado.", "\nCancelled.", "\nCancel·lat."))


if __name__ == "__main__":
    principal()
