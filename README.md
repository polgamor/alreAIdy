<p align="center">
  <img src="https://raw.githubusercontent.com/polgamor/alreaidy/main/assets/banner.png?v=2" width="100%" alt="alreAIdy: a graphics card with a robot face, next to the name and the tagline">
</p>

# alreAIdy

> **Your agent has already read it.**

**English** · [Español](https://github.com/polgamor/alreaidy/blob/main/README.es.md) · [Català](https://github.com/polgamor/alreaidy/blob/main/README.ca.md)

Alreaidy lets your coding agent (Claude Code or Codex) read big files and code without spending tokens. The exact work, like a file's outline or a search, is done instantly by Python. The work that needs to understand the file is done by an AI running on your own PC, with [Ollama](https://ollama.com).

Your agent no longer has to read a 5,000-line file from top to bottom: it asks Alreaidy for the outline, a search or an answer, and gets only that.

## Install

1. Open PowerShell and type these two commands:

   ```powershell
   py -m pip install alreaidy
   py -m alreaidy install
   ```

2. When it finishes, open a new conversation in Claude Code or Codex. That's it: your agent will use Alreaidy whenever it needs to.

The first command downloads Alreaidy from [PyPI](https://pypi.org/project/alreaidy/), the official catalog of Python packages. The second one sets it up on your PC. It explains what it is going to do and asks before starting. Then it:

- checks your graphics card and tells you whether it can run the AI (see [What you need](#what-you-need)). If it can't, it warns you that Alreaidy is meant for powerful graphics cards, and you choose: continue with the AI, which will be very slow; continue without it; or cancel, which removes whatever was installed;
- if your card can run it and you don't have [Ollama](https://ollama.com), the program that runs the AI on your PC, tells you how much space it takes, asks you and installs it (it's free and doesn't need administrator rights);
- downloads the AI model;
- enables Alreaidy in Claude Code and in Codex (whichever you have), for all your projects;
- leaves you the [`alreaidy`](#the-alreaidy-command) command, to see the status, change the model or uninstall it;
- and checks that everything works.

You can run it again whenever you want, for example if you install Codex later: it skips whatever is already done.

**If PowerShell doesn't know `py`**, you don't have Python. Install it with `winget install Python.Python.3.13` (or from [python.org](https://www.python.org/downloads/)), open a new PowerShell window and try again.

**To update it**, type `py -m pip install -U alreaidy`. Your settings stay as they were.

**If you prefer the source code**, after `git clone`, from its folder:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m alreaidy install
```

## Languages

The installer and the `alreaidy` command speak your Windows language: English, Spanish or Catalan (English for any other language). Their commands work in all three (`install`, `instalar` or `instal·lar`). To choose a language yourself, set the `ALREAIDY_IDIOMA` environment variable to `en`, `es` or `ca`.

What Alreaidy tells your agent is in Spanish, like the names of its tools. Your agent understands it and answers you in your language.

## What you need

- Windows 10 or 11.
- Python 3.10 or later.
- Claude Code or Codex.
- **For the AI, a dedicated graphics card with 6 GB or more** (8 GB recommended):

  | Your graphics card | The AI |
  | --- | --- |
  | 8 GB or more | Entirely on the graphics card: fast |
  | 6 GB | Part of it runs on the processor: about 20% slower |
  | Less than 6 GB, the processor's built-in graphics, or none | It warns you on install and you choose: no AI (the outline and the search work just as fast) or the AI, about 9 times slower |

  Tested with NVIDIA. With AMD and Intel it should work the same (Ollama uses them through Vulkan), but it hasn't been tested yet.
- Disk space, if your graphics card can run the AI: about 2 GB for Ollama, if you don't have it, and 4.7 GB for the AI model.

While the AI is working, and for up to 5 minutes afterwards, it takes about 5 GB of the graphics card. **Better not to use it while gaming or doing other heavy graphics work:** both would run slower. Alreaidy always leaves 1.5 GB of the graphics card free for Windows, your editor and your browser.

## What your agent can do with Alreaidy

| Tool | What it does | AI |
| --- | --- | --- |
| `mapa_archivo` | The file's outline: functions, classes and sections, with their lines | No |
| `buscar_en_archivo` | Searches for an exact text and returns it with the surrounding lines and the function it's in | No |
| `localizar_en_archivo` | Finds where something is handled ("where is the email validated") and returns those lines as they are | Yes |
| `preguntar_a_archivo` | Answers questions about the file, quoting the lines; Python checks every quote | Yes |

It reads text files of up to 50 MB: code, JSON, YAML, Markdown, logs, CSV… PDFs and Word documents have to be converted to text first. The first two tools don't need the AI: they work even without Ollama.

The AI reads about 13 KB every few seconds, so with huge files it first works out how long it would take. If that's more than 10 minutes, it doesn't start: it tells your agent how long it would take and what to use instead (the search, or `localizar_en_archivo` with a filter, which only reads the parts that match it).

## What leaves your PC

- **Your files don't.** Alreaidy reads them on your PC and the AI runs on your graphics card.
- **What Alreaidy returns to your agent** (the outline, the lines found or the answer) goes into the conversation, like anything else your agent reads. And your agent does run in the cloud.
- **Internet is only needed to install and update:** Alreaidy, the `mcp` package, Ollama and the AI model.

## Messages you may see

Your agent may show you these messages from Alreaidy (they begin with a Spanish word):

- **ESPERA** (wait): Alreaidy is downloading its AI model. It only happens the first time. Meanwhile, the outline and the search work.
- **ERROR:** something is missing, for example Ollama. The message says what to do.
- **AVISO: solo el … % de la IA cabia en la grafica** (only …% of the AI fit on the graphics card): a game or another program was using the graphics card, and part of the AI ran on the processor, slower. Alreaidy takes the AI off the graphics card when it finishes, so next time it loads entirely again if there's room.
- **AVISO: no he empezado** (I haven't started): the file is so big that the AI would take more than 10 minutes. The message says how long it would take and what to use instead.

## The `alreaidy` command

The installation leaves the `alreaidy` command on your PC. Type it in a new cmd or PowerShell window (for the VS Code terminal, restart VS Code first):

| Type | To |
| --- | --- |
| `alreaidy` | See the status: your graphics card, the AI model, whether Ollama is open and which agents it's enabled in |
| `alreaidy model` | See the models you can choose, with their size and what was measured for each |
| `alreaidy model <name>` | Change the model (see [Changing the model](#changing-the-model-optional)) |
| `alreaidy install` | Run the installation again: it only does what's missing |
| `alreaidy disable` | Remove it from Claude Code and Codex without deleting anything |
| `alreaidy enable` | Put it back |
| `alreaidy uninstall` | Remove it from your PC (see [Uninstall](#uninstall)) |
| `alreaidy help` | See all of this |

Whatever you change takes effect in your agent's next conversation. You can also ask your agent ("which model does Alreaidy use?", "disable Alreaidy"): Alreaidy explains the command to it when it connects, and your agent runs it. In Claude Code, `/mcp` also enables and disables it from its panel.

## Changing the model (optional)

With `alreaidy model <name>`, where `<name>` can be:

- `auto`: what is recommended for your graphics card (`qwen2.5-coder:7b`, or no AI if your card doesn't reach the minimum).
- `none`: no AI, even if your graphics card can run it.
- The name of an Ollama model, for example `qwen2.5-coder:7b`, to use the AI even if your graphics card doesn't reach the minimum (it will be slow: 2 to 10 times slower). Smaller models, like `qwen2.5-coder:3b`, are faster, but when measured with questions whose answers are known, their answers are useless.

If the model isn't downloaded, it asks whether to download it. The setting is saved in `%LOCALAPPDATA%\Alreaidy\alreaidy.yaml` (if you use the source code with `git clone`, in its folder); you can also change it there by hand.

## Uninstall

Type `alreaidy uninstall`. It explains what it is going to do and asks before starting:

- it removes Alreaidy from Claude Code, from Codex and the `alreaidy` command;
- it asks whether to delete the AI model, which frees 4.7 GB (if another copy of Alreaidy uses it, it doesn't delete it);
- it asks whether to uninstall Ollama (no by default, in case other programs use it);
- and it deletes its settings and removes the package with pip (if you use the source code with `git clone`, your folder isn't touched).

If the command doesn't work, try `py -m alreaidy uninstall`. And if that doesn't work either, by hand:

1. In Claude Code: `claude mcp remove alreaidy --scope user`
2. In Codex: delete the block that starts with `# >>> Alreaidy (alreaidy)` in `%USERPROFILE%\.codex\config.toml`.
3. Type `py -m pip uninstall alreaidy`, delete the `%LOCALAPPDATA%\Alreaidy` folder and remove `%LOCALAPPDATA%\Alreaidy\bin` from your PATH (in Windows: "Edit environment variables for your account").
4. To free the AI model's space (4.7 GB): `ollama rm qwen2.5-coder:7b`.
5. If you no longer want Ollama, uninstall it from Settings > Apps, like any other program.

## Tests

With the source code (`git clone`), from its folder:

1. `.venv\Scripts\python.exe -B pruebas\pruebas_logica.py`: the logic, without the real AI.
2. `python -B pruebas\prueba_protocolo.py`: Alreaidy talking to an agent the way Claude Code would.
3. With Ollama open, `.venv\Scripts\python.exe -B pruebas\prueba_ollama.py`: the real AI, with questions whose answers are known.

The test examples, in `pruebas\ejemplos`, are made up.

## License

MIT: you can use it, change it and share it, keeping the copyright notice. See [LICENSE](https://github.com/polgamor/alreaidy/blob/main/LICENSE).
