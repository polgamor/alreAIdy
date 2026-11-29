<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
  <path d="M32 14v-5"/>
  <circle cx="32" cy="7" r="3"/>
  <rect x="14" y="14" width="36" height="34" rx="6"/>
  <rect x="4" y="26" width="10" height="12" rx="1"/>
  <rect x="50" y="26" width="10" height="12" rx="1"/>
  <circle cx="24" cy="28" r="5"/>
  <circle cx="40" cy="28" r="5"/>
  <path d="M22 48v6M28 48v6M36 48v6M42 48v6"/>
</svg>

# LectorLocal

Para que tu agente de programación (Claude Code o Codex) lea archivos grandes y código sin gastar tokens. Lo exacto, como el índice de un archivo o una búsqueda, lo hace Python al instante. Lo que pide entender el archivo lo hace una IA que funciona en tu propio PC, con [Ollama](https://ollama.com).

Tu agente ya no tiene que leerse un archivo de 5.000 líneas entero: le pide a LectorLocal el índice, una búsqueda o una respuesta, y recibe solo eso.

## Instalar

1. Abre PowerShell y pega esta línea:

   ```powershell
   irm https://raw.githubusercontent.com/polgamor/lectorlocal/main/instalar.ps1 | iex
   ```

2. Cuando acabe, abre una conversación nueva en Claude Code o en Codex. Ya está: tu agente usará LectorLocal cuando le haga falta.

El instalador te explica lo que va a hacer y te pregunta antes de empezar. Después:

- descarga LectorLocal en tu carpeta de usuario (`%LOCALAPPDATA%\LectorLocal`), sin permisos de administrador;
- si no tienes Python, te pregunta y lo instala;
- mira tu tarjeta gráfica y elige el modelo de IA que irá fluido en ella, dejando sitio para Windows, el editor y el navegador;
- si no tienes [Ollama](https://ollama.com), que es lo que mueve la IA en tu PC, te dice cuánto ocupa, te pregunta y lo instala (es gratis y no necesita permisos de administrador);
- descarga el modelo de IA;
- lo activa en Claude Code y en Codex (en los que tengas), para todos tus proyectos;
- y comprueba que funciona.

Si prefieres ver antes lo que hace, abre [`instalar.ps1`](instalar.ps1): es corto.

**Para actualizarlo**, vuelve a pegar la misma línea. Tus ajustes se quedan como estaban.

**Si ya lo has descargado** (con `git clone`, por ejemplo), haz doble clic en `instalar.bat` o ejecuta `python instalar.py` en su carpeta.

## Qué necesitas

- Windows 10 u 11.
- Claude Code o Codex.
- Espacio en disco: unos 2 GB para Ollama, si no lo tienes, y de 1 a 20 GB para el modelo de IA, según tu gráfica (con una de 8 GB, unos 5 GB).
- Una tarjeta gráfica es opcional. Con una dedicada (NVIDIA, AMD o Intel) la IA va rápida; sin ella, o con la integrada del procesador, funciona igual pero más lenta.

## Qué puede hacer tu agente con LectorLocal

| Herramienta | Qué hace | IA |
| --- | --- | --- |
| `mapa_archivo` | El índice del archivo: funciones, clases y secciones, con sus líneas | No |
| `buscar_en_archivo` | Busca un texto exacto y lo devuelve con las líneas de alrededor y la función en la que está | No |
| `localizar_en_archivo` | Encuentra dónde se trata algo («dónde se valida el email») y devuelve esas líneas tal cual | Sí |
| `preguntar_a_archivo` | Responde preguntas sobre el archivo citando las líneas; Python comprueba cada cita | Sí |

Lee archivos de texto de hasta 50 MB: código, JSON, YAML, Markdown, logs, CSV… Los PDF o los documentos de Word hay que pasarlos antes a texto. Las dos primeras herramientas no necesitan la IA: funcionan aunque no tengas Ollama.

## Qué sale de tu PC

- **Tus archivos, no.** LectorLocal los lee en tu PC y la IA funciona en tu gráfica.
- **Lo que LectorLocal le devuelve a tu agente** (el índice, las líneas encontradas o la respuesta) pasa a la conversación, como cualquier cosa que lee tu agente. Y tu agente sí funciona en la nube.
- **Internet solo hace falta para instalar:** Python, el paquete `mcp`, Ollama y el modelo de IA.

## Mensajes que puedes ver

- **ESPERA:** LectorLocal está descargando su modelo de IA. Solo pasa la primera vez. Mientras, el índice y la búsqueda funcionan.
- **ERROR:** falta algo, por ejemplo Ollama. El mensaje dice qué hacer.

## Cambiar el modelo (opcional)

Los ajustes están en `lector.yaml`, en la carpeta de LectorLocal. Se crean solos al instalar y se vuelven a calcular si cambias de gráfica.

- `auto` usa lo recomendado para tu gráfica.
- Para fijar otro, pon el nombre de un modelo de Ollama, por ejemplo `"qwen2.5-coder:3b"`.

## Desinstalar

1. En Claude Code: `claude mcp remove lectorlocal --scope user`
2. En Codex: borra el bloque que empieza por `# >>> LectorLocal (lectorlocal)` en `%USERPROFILE%\.codex\config.toml`.
3. Borra la carpeta `%LOCALAPPDATA%\LectorLocal`.
4. Si quieres liberar el espacio del modelo de IA: `ollama rm qwen2.5-coder:7b` (o el que te recomendó para tu gráfica).
5. Si ya no quieres Ollama, desinstálalo desde Configuración > Aplicaciones, como cualquier programa.

## Pruebas

Desde la carpeta de LectorLocal:

1. `.venv\Scripts\python.exe -B pruebas\pruebas_lector.py`: la lógica, sin la IA de verdad.
2. `python -B pruebas\prueba_protocolo.py`: LectorLocal hablando con un agente como lo haría Claude Code.
3. Con Ollama abierto, `.venv\Scripts\python.exe -B pruebas\prueba_ollama.py`: la IA de verdad, con preguntas de respuesta conocida.

Los ejemplos de las pruebas, en `pruebas\ejemplos`, son inventados.

## Licencia

MIT: puedes usarlo, cambiarlo y compartirlo, manteniendo el aviso de copyright. Ver [LICENSE](LICENSE).
