<p align="center">
  <img src="https://raw.githubusercontent.com/polgamor/alreaidy/main/assets/banner.png?v=2" width="100%" alt="alreAIdy: una tarjeta gráfica con cara de robot, junto al nombre y el eslogan">
</p>

# alreAIdy

> **Your agent has already read it.**

[English](https://github.com/polgamor/alreaidy/blob/main/README.md) · **Español** · [Català](https://github.com/polgamor/alreaidy/blob/main/README.ca.md)

Para que tu agente de programación (Claude Code o Codex) lea archivos grandes y código sin gastar tokens. Lo exacto, como el índice de un archivo o una búsqueda, lo hace Python al instante. Lo que pide entender el archivo lo hace una IA que funciona en tu propio PC, con [Ollama](https://ollama.com).

Tu agente ya no tiene que leerse un archivo de 5.000 líneas entero: le pide a Alreaidy el índice, una búsqueda o una respuesta, y recibe solo eso.

## Instalar

1. Abre PowerShell y escribe estas dos órdenes:

   ```powershell
   py -m pip install alreaidy
   py -m alreaidy instalar
   ```

2. Cuando acabe, abre una conversación nueva en Claude Code o en Codex. Ya está: tu agente usará Alreaidy cuando le haga falta.

La primera orden descarga Alreaidy desde [PyPI](https://pypi.org/project/alreaidy/), el catálogo oficial de paquetes de Python. La segunda lo deja listo en tu PC. Te explica lo que va a hacer, te pregunta antes de empezar y después:

- mira tu tarjeta gráfica y te dice si es compatible con la IA (ver [Qué necesitas](#qué-necesitas)); si no lo es, te avisa de que Alreaidy está pensado para gráficas potentes y eliges: seguir con la IA, que irá muy lenta, seguir sin ella o cancelar (y quita lo que se haya instalado);
- si es compatible y no tienes [Ollama](https://ollama.com), que es lo que mueve la IA en tu PC, te dice cuánto ocupa, te pregunta y lo instala (es gratis y no necesita permisos de administrador);
- descarga el modelo de IA;
- lo activa en Claude Code y en Codex (en los que tengas), para todos tus proyectos;
- te deja el comando [`alreaidy`](#el-comando-alreaidy), para ver el estado, cambiar el modelo o desinstalarlo;
- y comprueba que funciona.

La puedes repetir cuando quieras, por ejemplo si instalas Codex más adelante: lo que ya está hecho se lo salta.

**Si PowerShell no conoce `py`**, te falta Python. Instálalo con `winget install Python.Python.3.13` (o desde [python.org](https://www.python.org/downloads/)), abre otra ventana de PowerShell y vuelve a probar.

**Para actualizarlo**, escribe `py -m pip install -U alreaidy`. Tus ajustes se quedan como estaban.

**Si prefieres el código**, con `git clone`, desde su carpeta:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m alreaidy instalar
```

## Idiomas

El instalador y el comando `alreaidy` hablan en el idioma de tu Windows: castellano, inglés o catalán (en inglés, si es otro). Sus órdenes valen en los tres (`instalar`, `install` o `instal·lar`). Para elegir tú el idioma, pon la variable de entorno `ALREAIDY_IDIOMA` a `es`, `en` o `ca`.

## Qué necesitas

- Windows 10 u 11.
- Python 3.10 o posterior.
- Claude Code o Codex.
- **Para la IA, una tarjeta gráfica dedicada de 6 GB o más** (recomendado 8 GB):

  | Tu gráfica | La IA |
  | --- | --- |
  | 8 GB o más | Entera en la gráfica: rápida |
  | 6 GB | Una parte va al procesador: un 20 % más lenta, más o menos |
  | Menos de 6 GB, la integrada del procesador o ninguna | Te avisa al instalar y eliges: sin IA (el índice y la búsqueda funcionan igual de rápido) o con la IA, unas 9 veces más lenta |

  Está probado con NVIDIA. Con AMD e Intel debería funcionar igual (Ollama las usa con Vulkan), pero aún no se ha probado.
- Espacio en disco, si tu gráfica es compatible: unos 2 GB para Ollama, si no lo tienes, y 4,7 GB para el modelo de IA.

Mientras la IA trabaja, y hasta 5 minutos después, ocupa unos 5 GB de la gráfica. **No conviene usarla mientras juegas o haces tareas pesadas con la gráfica:** las dos cosas irían más lentas. Alreaidy siempre deja 1,5 GB de la gráfica libres para Windows, el editor y el navegador.

## Qué puede hacer tu agente con Alreaidy

| Herramienta | Qué hace | IA |
| --- | --- | --- |
| `mapa_archivo` | El índice del archivo: funciones, clases y secciones, con sus líneas | No |
| `buscar_en_archivo` | Busca un texto exacto y lo devuelve con las líneas de alrededor y la función en la que está | No |
| `localizar_en_archivo` | Encuentra dónde se trata algo («dónde se valida el email») y devuelve esas líneas tal cual | Sí |
| `preguntar_a_archivo` | Responde preguntas sobre el archivo citando las líneas; Python comprueba cada cita | Sí |

Lee archivos de texto de hasta 50 MB: código, JSON, YAML, Markdown, logs, CSV… Los PDF o los documentos de Word hay que pasarlos antes a texto. Las dos primeras herramientas no necesitan la IA: funcionan aunque no tengas Ollama.

La IA lee unos 13 KB cada pocos segundos, así que con archivos enormes calcula antes cuánto tardaría. Si pasa de 10 minutos, no empieza: le dice a tu agente cuánto tardaría y qué usar en su lugar (la búsqueda, o `localizar_en_archivo` con un filtro, que solo lee las partes que lo cumplen).

## Qué sale de tu PC

- **Tus archivos, no.** Alreaidy los lee en tu PC y la IA funciona en tu gráfica.
- **Lo que Alreaidy le devuelve a tu agente** (el índice, las líneas encontradas o la respuesta) pasa a la conversación, como cualquier cosa que lee tu agente. Y tu agente sí funciona en la nube.
- **Internet solo hace falta para instalar y actualizar:** Alreaidy, el paquete `mcp`, Ollama y el modelo de IA.

## Mensajes que puedes ver

- **ESPERA:** Alreaidy está descargando su modelo de IA. Solo pasa la primera vez. Mientras, el índice y la búsqueda funcionan.
- **ERROR:** falta algo, por ejemplo Ollama. El mensaje dice qué hacer.
- **AVISO: solo el …% de la IA cabía en la gráfica:** había un juego u otro programa usando la gráfica, y parte de la IA ha ido al procesador, más lenta. Alreaidy la saca de la gráfica al acabar, así que la siguiente vez se vuelve a cargar entera si ya hay sitio.
- **AVISO: no he empezado:** el archivo es tan grande que la IA tardaría más de 10 minutos. El mensaje dice cuánto tardaría y qué usar en su lugar.

## El comando `alreaidy`

La instalación deja el comando `alreaidy` en tu PC. Escríbelo en una ventana nueva de cmd o PowerShell (en la terminal de VS Code, reinicia antes VS Code):

| Escribe | Para |
| --- | --- |
| `alreaidy` | Ver el estado: tu gráfica, el modelo de IA, si Ollama está abierto y en qué agentes está activo |
| `alreaidy modelo` | Ver los modelos que puedes elegir, con lo que ocupan y lo medido de cada uno |
| `alreaidy modelo <nombre>` | Cambiar el modelo (mira [Cambiar el modelo](#cambiar-el-modelo-opcional)) |
| `alreaidy instalar` | Repetir la instalación: hace solo lo que falte |
| `alreaidy desactivar` | Quitarlo de Claude Code y de Codex sin borrar nada |
| `alreaidy activar` | Volver a ponerlo |
| `alreaidy desinstalar` | Quitarlo de tu PC (mira [Desinstalar](#desinstalar)) |
| `alreaidy ayuda` | Ver todo esto |

Lo que cambies se nota en la siguiente conversación de tu agente. También se lo puedes pedir a tu agente («¿qué modelo usa Alreaidy?», «desactiva Alreaidy»): Alreaidy le explica el comando al conectarse, y lo ejecuta él. En Claude Code, además, `/mcp` lo activa y desactiva desde su panel.

## Cambiar el modelo (opcional)

Con `alreaidy modelo <nombre>`, donde `<nombre>` puede ser:

- `auto`: lo recomendado para tu gráfica (`qwen2.5-coder:7b`, o sin IA si tu gráfica no llega al mínimo).
- `ninguno`: sin IA, aunque tu gráfica dé para ella.
- El nombre de un modelo de Ollama, por ejemplo `qwen2.5-coder:7b` para usar la IA aunque tu gráfica no llegue al mínimo (irá lenta: de 2 a 10 veces más). Los modelos más pequeños, como `qwen2.5-coder:3b`, van más rápido, pero medido con preguntas de respuesta conocida, sus respuestas no sirven.

Si el modelo no está descargado, te pregunta si lo descarga. El ajuste se guarda en `%LOCALAPPDATA%\Alreaidy\alreaidy.yaml` (si usas el código con `git clone`, en su carpeta); también lo puedes cambiar ahí a mano.

## Desinstalar

Escribe `alreaidy desinstalar`. Te explica lo que va a hacer y pregunta antes de empezar:

- lo quita de Claude Code, de Codex y del comando `alreaidy`;
- te pregunta si borra el modelo de IA, que libera 4,7 GB (si otra copia de Alreaidy lo usa, no lo borra);
- te pregunta si desinstala Ollama (por defecto no, por si lo usan otros programas);
- y borra sus ajustes y quita el paquete con pip (si usas el código con `git clone`, tu carpeta no la toca).

Si el comando no funciona, prueba con `py -m alreaidy desinstalar`. Y si tampoco, a mano:

1. En Claude Code: `claude mcp remove alreaidy --scope user`
2. En Codex: borra el bloque que empieza por `# >>> Alreaidy (alreaidy)` en `%USERPROFILE%\.codex\config.toml`.
3. Escribe `py -m pip uninstall alreaidy`, borra la carpeta `%LOCALAPPDATA%\Alreaidy` y quita `%LOCALAPPDATA%\Alreaidy\bin` de tu PATH (en Windows: «Editar las variables de entorno de esta cuenta»).
4. Si quieres liberar el espacio del modelo de IA (4,7 GB): `ollama rm qwen2.5-coder:7b`.
5. Si ya no quieres Ollama, desinstálalo desde Configuración > Aplicaciones, como cualquier programa.

## Pruebas

Con el código (`git clone`), desde su carpeta:

1. `.venv\Scripts\python.exe -B pruebas\pruebas_logica.py`: la lógica, sin la IA de verdad.
2. `python -B pruebas\prueba_protocolo.py`: Alreaidy hablando con un agente como lo haría Claude Code.
3. Con Ollama abierto, `.venv\Scripts\python.exe -B pruebas\prueba_ollama.py`: la IA de verdad, con preguntas de respuesta conocida.

Los ejemplos de las pruebas, en `pruebas\ejemplos`, son inventados.

## Licencia

MIT: puedes usarlo, cambiarlo y compartirlo, manteniendo el aviso de copyright. Ver [LICENSE](https://github.com/polgamor/alreaidy/blob/main/LICENSE).
