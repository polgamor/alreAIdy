<p align="center">
  <img src="https://raw.githubusercontent.com/polgamor/alreaidy/main/assets/banner.png?v=2" width="100%" alt="alreAIdy: una targeta gràfica amb cara de robot, al costat del nom i l'eslògan">
</p>

# alreAIdy

> **Your agent has already read it.**

[English](https://github.com/polgamor/alreaidy/blob/main/README.md) · [Español](https://github.com/polgamor/alreaidy/blob/main/README.es.md) · **Català**

Perquè el teu agent de programació (Claude Code o Codex) llegeixi arxius grans i codi sense gastar tokens. El que és exacte, com l'índex d'un arxiu o una cerca, ho fa Python a l'instant. El que demana entendre l'arxiu ho fa una IA que funciona al teu propi PC, amb [Ollama](https://ollama.com).

El teu agent ja no s'ha de llegir sencer un arxiu de 5.000 línies: li demana a Alreaidy l'índex, una cerca o una resposta, i rep només això.

## Instal·lar

1. Obre PowerShell i escriu aquestes dues ordres:

   ```powershell
   py -m pip install alreaidy
   py -m alreaidy instal·lar
   ```

2. Quan acabi, obre una conversa nova a Claude Code o a Codex. Ja està: el teu agent farà servir Alreaidy quan li calgui.

La primera ordre baixa Alreaidy de [PyPI](https://pypi.org/project/alreaidy/), el catàleg oficial de paquets de Python. La segona el deixa a punt al teu PC. T'explica què farà, et pregunta abans de començar i després:

- mira la teva targeta gràfica i et diu si és compatible amb la IA (vegeu [Què necessites](#què-necessites)); si no ho és, t'avisa que Alreaidy està pensat per a gràfiques potents i tries: continuar amb la IA, que anirà molt lenta, continuar sense o cancel·lar (i treu el que s'hagi instal·lat);
- si és compatible i no tens [Ollama](https://ollama.com), que és el que mou la IA al teu PC, et diu quant ocupa, et pregunta i l'instal·la (és gratuït i no necessita permisos d'administrador);
- baixa el model d'IA;
- l'activa a Claude Code i a Codex (als que tinguis), per a tots els teus projectes;
- et deixa l'ordre [`alreaidy`](#lordre-alreaidy), per veure l'estat, canviar el model o desinstal·lar-lo;
- i comprova que funciona.

La pots repetir quan vulguis, per exemple si instal·les Codex més endavant: se salta el que ja està fet.

**Si PowerShell no coneix `py`**, et falta Python. Instal·la'l amb `winget install Python.Python.3.13` (o des de [python.org](https://www.python.org/downloads/)), obre una altra finestra de PowerShell i torna-ho a provar.

**Per actualitzar-lo**, escriu `py -m pip install -U alreaidy`. Els teus ajustos es queden com estaven.

**Si prefereixes el codi**, amb `git clone`, des de la seva carpeta:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m alreaidy instal·lar
```

## Idiomes

L'instal·lador i l'ordre `alreaidy` parlen en l'idioma del teu Windows: català, castellà o anglès (en anglès, si n'és un altre). Les seves ordres valen en tots tres (`instal·lar`, `installar`, `instalar` o `install`). Per triar tu l'idioma, posa la variable d'entorn `ALREAIDY_IDIOMA` a `ca`, `es` o `en`.

El que Alreaidy diu al teu agent és en castellà, com els noms de les seves eines. El teu agent ho entén i et respon en el teu idioma.

## Què necessites

- Windows 10 o 11.
- Python 3.10 o posterior.
- Claude Code o Codex.
- **Per a la IA, una targeta gràfica dedicada de 6 GB o més** (recomanat 8 GB):

  | La teva gràfica | La IA |
  | --- | --- |
  | 8 GB o més | Sencera a la gràfica: ràpida |
  | 6 GB | Una part va al processador: un 20 % més lenta, més o menys |
  | Menys de 6 GB, la integrada del processador o cap | T'avisa en instal·lar i tries: sense IA (l'índex i la cerca funcionen igual de ràpid) o amb la IA, unes 9 vegades més lenta |

  Està provat amb NVIDIA. Amb AMD i Intel hauria de funcionar igual (Ollama les fa servir amb Vulkan), però encara no s'ha provat.
- Espai al disc, si la teva gràfica és compatible: uns 2 GB per a Ollama, si no el tens, i 4,7 GB per al model d'IA.

Mentre la IA treballa, i fins a 5 minuts després, ocupa uns 5 GB de la gràfica. **No convé fer-la servir mentre jugues o fas tasques pesades amb la gràfica:** totes dues coses anirien més lentes. Alreaidy sempre deixa 1,5 GB de la gràfica lliures per a Windows, l'editor i el navegador.

## Què pot fer el teu agent amb Alreaidy

| Eina | Què fa | IA |
| --- | --- | --- |
| `mapa_archivo` | L'índex de l'arxiu: funcions, classes i seccions, amb les seves línies | No |
| `buscar_en_archivo` | Cerca un text exacte i el retorna amb les línies del voltant i la funció on és | No |
| `localizar_en_archivo` | Troba on es tracta alguna cosa («on es valida el correu») i retorna aquestes línies tal qual | Sí |
| `preguntar_a_archivo` | Respon preguntes sobre l'arxiu citant les línies; Python comprova cada cita | Sí |

Llegeix arxius de text de fins a 50 MB: codi, JSON, YAML, Markdown, logs, CSV… Els PDF o els documents de Word s'han de passar abans a text. Les dues primeres eines no necessiten la IA: funcionen encara que no tinguis Ollama.

La IA llegeix uns 13 KB cada pocs segons, així que amb arxius enormes calcula abans quant trigaria. Si passa de 10 minuts, no comença: li diu al teu agent quant trigaria i què fer servir en lloc seu (la cerca, o `localizar_en_archivo` amb un filtre, que només llegeix les parts que el compleixen).

## Què surt del teu PC

- **Els teus arxius, no.** Alreaidy els llegeix al teu PC i la IA funciona a la teva gràfica.
- **El que Alreaidy retorna al teu agent** (l'índex, les línies trobades o la resposta) passa a la conversa, com qualsevol cosa que llegeix el teu agent. I el teu agent sí que funciona al núvol.
- **Internet només cal per instal·lar i actualitzar:** Alreaidy, el paquet `mcp`, Ollama i el model d'IA.

## Missatges que pots veure

El teu agent et pot mostrar aquests missatges d'Alreaidy (són en castellà):

- **ESPERA** (espera): Alreaidy està baixant el seu model d'IA. Només passa la primera vegada. Mentrestant, l'índex i la cerca funcionen.
- **ERROR:** falta alguna cosa, per exemple Ollama. El missatge diu què fer.
- **AVISO: solo el … % de la IA cabia en la grafica** (només hi cabia el …% de la IA a la gràfica): hi havia un joc o un altre programa fent servir la gràfica, i part de la IA ha anat al processador, més lenta. Alreaidy la treu de la gràfica en acabar, així que la vegada següent es torna a carregar sencera si ja hi ha lloc.
- **AVISO: no he empezado** (no he començat): l'arxiu és tan gran que la IA trigaria més de 10 minuts. El missatge diu quant trigaria i què fer servir en lloc seu.

## L'ordre `alreaidy`

La instal·lació deixa l'ordre `alreaidy` al teu PC. Escriu-la en una finestra nova de cmd o PowerShell (al terminal de VS Code, reinicia abans VS Code):

| Escriu | Per |
| --- | --- |
| `alreaidy` | Veure l'estat: la teva gràfica, el model d'IA, si Ollama està obert i a quins agents està activat |
| `alreaidy model` | Veure els models que pots triar, amb el que ocupen i el que s'ha mesurat de cadascun |
| `alreaidy model <nom>` | Canviar el model (mira [Canviar el model](#canviar-el-model-opcional)) |
| `alreaidy instal·lar` | Repetir la instal·lació: només fa el que falti |
| `alreaidy desactivar` | Treure'l de Claude Code i de Codex sense esborrar res |
| `alreaidy activar` | Tornar-lo a posar |
| `alreaidy desinstal·lar` | Treure'l del teu PC (mira [Desinstal·lar](#desinstallar)) |
| `alreaidy ajuda` | Veure tot això |

El que canviïs es nota a la conversa següent del teu agent. També l'hi pots demanar al teu agent («quin model fa servir Alreaidy?», «desactiva Alreaidy»): Alreaidy li explica l'ordre en connectar-se, i l'executa ell. A Claude Code, a més, `/mcp` l'activa i el desactiva des del seu panell.

## Canviar el model (opcional)

Amb `alreaidy model <nom>`, on `<nom>` pot ser:

- `auto`: el que es recomana per a la teva gràfica (`qwen2.5-coder:7b`, o sense IA si la teva gràfica no arriba al mínim).
- `cap`: sense IA, encara que la teva gràfica en sigui capaç.
- El nom d'un model d'Ollama, per exemple `qwen2.5-coder:7b` per fer servir la IA encara que la teva gràfica no arribi al mínim (anirà lenta: de 2 a 10 vegades més). Els models més petits, com `qwen2.5-coder:3b`, van més ràpid, però mesurats amb preguntes de resposta coneguda, les seves respostes no serveixen.

Si el model no està baixat, et pregunta si el baixa. L'ajust es desa a `%LOCALAPPDATA%\Alreaidy\alreaidy.yaml` (si fas servir el codi amb `git clone`, a la seva carpeta); també el pots canviar allà a mà.

## Desinstal·lar

Escriu `alreaidy desinstal·lar`. T'explica què farà i pregunta abans de començar:

- el treu de Claude Code, de Codex i de l'ordre `alreaidy`;
- et pregunta si esborra el model d'IA, que allibera 4,7 GB (si una altra còpia d'Alreaidy el fa servir, no l'esborra);
- et pregunta si desinstal·la Ollama (per defecte no, per si el fan servir altres programes);
- i esborra els seus ajustos i treu el paquet amb pip (si fas servir el codi amb `git clone`, la teva carpeta no la toca).

Si l'ordre no funciona, prova amb `py -m alreaidy desinstal·lar`. I si tampoc, a mà:

1. A Claude Code: `claude mcp remove alreaidy --scope user`
2. A Codex: esborra el bloc que comença per `# >>> Alreaidy (alreaidy)` a `%USERPROFILE%\.codex\config.toml`.
3. Escriu `py -m pip uninstall alreaidy`, esborra la carpeta `%LOCALAPPDATA%\Alreaidy` i treu `%LOCALAPPDATA%\Alreaidy\bin` del teu PATH (a Windows: «Edita les variables d'entorn d'aquest compte»).
4. Si vols alliberar l'espai del model d'IA (4,7 GB): `ollama rm qwen2.5-coder:7b`.
5. Si ja no vols Ollama, desinstal·la'l des de Configuració > Aplicacions, com qualsevol programa.

## Proves

Amb el codi (`git clone`), des de la seva carpeta:

1. `.venv\Scripts\python.exe -B pruebas\pruebas_logica.py`: la lògica, sense la IA de debò.
2. `python -B pruebas\prueba_protocolo.py`: Alreaidy parlant amb un agent com ho faria Claude Code.
3. Amb Ollama obert, `.venv\Scripts\python.exe -B pruebas\prueba_ollama.py`: la IA de debò, amb preguntes de resposta coneguda.

Els exemples de les proves, a `pruebas\ejemplos`, són inventats.

## Llicència

MIT: el pots fer servir, canviar i compartir, mantenint l'avís de copyright. Vegeu [LICENSE](https://github.com/polgamor/alreaidy/blob/main/LICENSE).
