"""El idioma de lo que Alreaidy escribe para la persona (el instalador, el comando alreaidy y sus ajustes): el
de Windows si es castellano, ingles o catalan; con cualquier otro, ingles. ALREAIDY_IDIOMA=es|en|ca lo fija
(las pruebas lo usan para ir en castellano).

El servidor no se traduce: lo que escribe lo lee el agente, no la persona.
Solo usa la biblioteca estandar de Python.
"""
import os

IDIOMAS = ("es", "en", "ca")
# Windows: el idioma principal (los 10 bits bajos) del de su interfaz. El catalan incluye el valenciano.
_DE_WINDOWS = {0x0A: "es", 0x09: "en", 0x03: "ca"}

# Las ordenes del comando en cada idioma (es, en, ca). Valen todas en cualquier idioma: la de la lista se ensena.
ORDENES = {
    "estado": ("estado", "status", "estat"),
    "instalar": ("instalar", "install", "instal·lar"),
    "modelo": ("modelo", "model", "model"),
    "activar": ("activar", "enable", "activar"),
    "desactivar": ("desactivar", "disable", "desactivar"),
    "desinstalar": ("desinstalar", "uninstall", "desinstal·lar"),
    "ayuda": ("ayuda", "help", "ajuda"),
}
# Otras formas que tambien valen: sin el punto volado del catalan, que no todos los teclados tienen a mano.
OTRAS_FORMAS = {"installar": "instalar", "instal.lar": "instalar", "desinstallar": "desinstalar",
                "desinstal.lar": "desinstalar", "-h": "ayuda", "--help": "ayuda", "/?": "ayuda"}
SI = ("si", "sí", "s", "yes", "y")                 # 'instalar si', 'desinstalar si' y las preguntas de si o no
SIN_IA = ("ninguno", "none", "cap", "ningun")      # el modelo 'ninguno' (sin IA), como se escriba


def de_windows(langid: int) -> str:
    """El idioma ('es', 'en' o 'ca') de un LANGID de Windows (0x0C0A, castellano de Espana), o '' si es otro."""
    return _DE_WINDOWS.get(langid & 0x3FF, "")


def detectar() -> str:
    """'es', 'en' o 'ca': ALREAIDY_IDIOMA, si lo hay; si no, el de Windows (o, fuera de Windows, el de LANG)."""
    fijado = os.environ.get("ALREAIDY_IDIOMA", "").strip().lower()[:2]
    if fijado in IDIOMAS:
        return fijado
    codigo = ""
    if os.name == "nt":
        try:
            import ctypes
            codigo = de_windows(ctypes.windll.kernel32.GetUserDefaultUILanguage())
        except Exception:
            pass
    else:
        codigo = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "")[:2].lower()
    return codigo if codigo in IDIOMAS else "en"


IDIOMA = detectar()


def t(es: str, en: str, ca: str) -> str:
    """El texto en el idioma de la persona. Siempre en este orden: castellano, ingles y catalan."""
    return {"es": es, "en": en, "ca": ca}.get(IDIOMA, en)


def orden(clave: str) -> str:
    """El nombre de una orden del comando en el idioma de la persona: orden('instalar') = 'install' en ingles."""
    return t(*ORDENES[clave])


def que_orden(palabra: str):
    """La orden (su clave: 'instalar', 'modelo'...) que es esa palabra en cualquier idioma, o None."""
    palabra = palabra.strip().lower()
    palabra = OTRAS_FORMAS.get(palabra, palabra)
    return next((clave for clave, nombres in ORDENES.items() if palabra == clave or palabra in nombres), None)


def es_si(palabra: str) -> bool:
    return palabra.strip().lower().lstrip("-/") in SI


def gb(valor: float) -> str:
    """Un numero con un decimal: con coma en castellano y en catalan (6,0) y con punto en ingles (6.0)."""
    texto = f"{valor:.1f}"
    return texto if IDIOMA == "en" else texto.replace(".", ",")
