---
name: alreaidy
description: Installs and sets up Alreaidy on the user's Windows PC, a free MCP server that lets Claude Code or Codex read big files and code without spending tokens (outline and search with Python, questions with a local AI on the graphics card). Use when the user wants to install, check, update, configure or uninstall Alreaidy, or asks how to stop their agent from spending tokens reading huge files.
version: "1.0"
---

# Alreaidy: read big files without spending tokens

Alreaidy is a free, open-source (MIT) MCP server for Claude Code and Codex on Windows. It gives the agent four tools, so it no longer reads a 5,000-line file from top to bottom:

| Tool | What it does | Needs the local AI |
| --- | --- | --- |
| `mapa_archivo` | The file's outline: functions, classes and sections, with their lines | No |
| `buscar_en_archivo` | An exact search, with the surrounding lines and the function it is in | No |
| `localizar_en_archivo` | Finds where something is handled and returns those lines as they are | Yes |
| `preguntar_a_archivo` | Answers questions about the file, quoting lines that Python checks | Yes |

The local AI is `qwen2.5-coder:7b` running in Ollama on the user's graphics card. The user's files never leave their PC.

Talk to the user in their language and in plain words. Do every step yourself in the terminal, except where it says to ask.

## 1. Check that it fits

Alreaidy needs:

- Windows 10 or 11. On macOS or Linux, tell the user it is not supported yet and stop.
- Python 3.10 or later (`py --version`).
- Claude Code or Codex.
- For the AI: a dedicated graphics card with 6 GB or more (8 GB recommended). With less, it works without AI (outline and search only), or with the AI about 9 times slower.
- Disk space, if the card can run the AI: about 2 GB for Ollama (if missing) and 4.7 GB for the model.

If `py` is missing, offer to install Python with `winget install Python.Python.3.13`, and only run it after the user says yes. Then a new terminal is needed.

## 2. Ask before installing

Before running anything, tell the user in a few lines what will happen and ask for a yes:

- Alreaidy is downloaded from PyPI, the official Python package catalog (`py -m pip install alreaidy`).
- Its installer checks the graphics card. If it can run the AI, it installs Ollama (official installer, no administrator rights) if it is missing and downloads the AI model (4.7 GB).
- It registers Alreaidy in Claude Code and Codex, whichever are installed, for all projects.
- It adds the `alreaidy` command, to see the status, change the model or uninstall.

## 3. Install

1. Run `py -m pip install -U alreaidy`.
2. The installer asks questions. Two ways to run it:
   - **Recommended:** ask the user to type `py -m alreaidy install` in their own PowerShell window. It explains each step and lets them choose, for example what to do if their graphics card is too small.
   - **If the user wants you to do it:** run `py -m alreaidy install yes`. It answers yes to everything. If the graphics card is too small, it installs without AI, and a new graphics card turns the AI on by itself later. The model download can take several minutes, so run it in the background or with a long timeout.
3. The installer speaks the Windows language (English, Spanish or Catalan). Its commands work in all three (`install`, `instalar`, `instal·lar`; `yes` or `si`).
4. Check the result with `py -m alreaidy` (the status: graphics card, model, Ollama, agents). Use `py -m alreaidy` and not `alreaidy`: the command only reaches the PATH of new terminals.
5. Tell the user to open a **new conversation** in Claude Code or Codex: the tools appear there.

## 4. After installing

- Messages from Alreaidy begin with a Spanish word. **ESPERA** (wait): it is downloading the model, the first time only. **AVISO** (warning): the graphics card was busy or the file is too big for the AI, and it says what to use instead. **ERROR:** something is missing, and it says what to do.
- To change the model: `py -m alreaidy model auto`, `py -m alreaidy model none` (no AI) or the name of an Ollama model. Smaller models are faster but their answers are useless.
- To turn it off without deleting anything: `py -m alreaidy disable`. To turn it back on: `py -m alreaidy enable`.
- To update: `py -m pip install -U alreaidy`. The settings stay.
- To uninstall: `py -m alreaidy uninstall`. It asks before removing the model (4.7 GB) and Ollama. Run it only if the user asks to uninstall.

## 5. Using the tools well

When the tools are available, for any file that is long or that you only need part of:

1. Start with `mapa_archivo` (the outline) and `buscar_en_archivo` (exact text). They are instant and need no AI.
2. Use `localizar_en_archivo` to find where something is handled when you don't know the exact words. Use `preguntar_a_archivo` for questions about what the file does.
3. Read with your own tools only the lines these return.

Ollama runs on `127.0.0.1:11434`, on the user's PC. Internet is used only to install and update: pypi.org, ollama.com and the Ollama model registry.
