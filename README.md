# LectorLocal

Servidor MCP para que Claude Code lea archivos grandes y código sin gastar tokens. Lo exacto (el mapa del archivo y las búsquedas) lo hace Python al instante; lo que pide comprensión, una IA local en tu gráfica, con Ollama.

## Instalar

1. Instala [Ollama](https://ollama.com/download).
2. Haz doble clic en `instalar.bat` (o ejecuta `python instalar.py`).
3. Abre una conversación nueva en Claude Code. Ya está: Claude lo usará cuando le haga falta.

El instalador:
- analiza tu gráfica;
- elige el modelo que va fluido en ella, dejando sitio para Windows, VS Code y el navegador;
- lo descarga;
- y registra LectorLocal en Claude Code para todos tus proyectos.

Puedes repetirlo cuando quieras, por ejemplo al cambiar de PC.

Después no hay que tocar nada:
- si Ollama está cerrado, se abre solo;
- si falta el modelo, se descarga solo;
- si cambias de gráfica, se vuelve a analizar.

## Cambiar el modelo (opcional)

Los ajustes están en la sección `lector` de `lector.yaml`, o de `proyecto.yaml` si usas Agentic OS.

- `auto` usa lo recomendado para tu gráfica.
- Para fijar otro modelo, pon el nombre de un modelo de Ollama, por ejemplo `"qwen2.5-coder:3b"`.

## Herramientas

| Herramienta | Qué hace | IA |
|---|---|---|
| `mapa_archivo` | Funciones, clases y secciones, con sus líneas | No |
| `buscar_en_archivo` | Búsqueda exacta, con contexto y la función en la que está | No |
| `localizar_en_archivo` | Dónde se trata algo; devuelve las líneas tal cual | Sí |
| `preguntar_a_archivo` | Responde preguntas sobre el archivo, citando las líneas | Sí |

Lee archivos de texto de hasta 50 MB: código, JSON, YAML, Markdown, logs, CSV… Los PDF o Word hay que pasarlos antes a texto.

## Licencia

MIT: puedes usarlo, cambiarlo y compartirlo, manteniendo el aviso de copyright. Ver [LICENSE](LICENSE).
