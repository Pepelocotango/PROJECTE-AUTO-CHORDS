# PROJECTE AUTO CHORDS

<p align="center">
  <img src="icona/auto-chords-512.png" width="170" alt="AUTO CHORDS">
</p>

**AUTO CHORDS** és una aplicació d'escriptori (**Linux · Windows · macOS**) que, a
partir d'una cançó, construeix un **mapa editable de temps/tempo/compàs,
estructura i acords**. L'edició és **conjunta**: tu hi poses el criteri de músic i
els **motors d'autodetecció i recalcul** de l'app hi posen la primera proposta;
l'anàlisi i l'edició manual es van corregint les unes a les altres fins al mapa
final. El model es **persisteix en CSV** i es pot exportar de tres maneres:

- el **mapa de tempo/compàs → MIDI**, importable i llegible per la majoria de DAWs;
- l'**estructura i els acords → clips WAV silenciosos**, ordenats i nomenats, per
  importar-los en **dues pistes** (una per acords, una per estructura) a qualsevol
  DAW (Live, Reaper, Logic, Bitwig, Studio One, Pro Tools, Cubase…);
- el resultat → **partitura de xifrats** (MusicXML; PDF/MSCZ si tens MuseScore).

L'**àudio original no es toca mai**: només s'edita una **còpia de treball** dins el
projecte.

També permet **editar els extrems de la còpia WAV de treball** dins d'un
projecte, sense haver d'analitzar acords: retallar-los o afegir-hi silenci amb
nanses, o **quadrar-los a `N` compassos sencers** (`Edita ▸ Quadra els extrems
de la WAV…`) per a intros, anacrusis, aplaudiments i cues. Tot té
previsualització i desfer/refer. El silenci afegit es marca «N» (sense acord);
les seccions es mantenen. També pots **exportar la còpia editada** a
WAV, MP3, FLAC, AAC/M4A, OGG o Opus des de `Fitxer ▸ Exporta àudio…`. L'abast
acordat és a [`docs/REGLES_DE_LA_APP.md` §13.9](docs/REGLES_DE_LA_APP.md).

> 📖 **Aquest README és la vista de producte.** L'abast canònic és
> [`AGENTS.md` §«Abast i flux»](AGENTS.md#-abast-i-flux-de-lusuari--font-única) i les
> regles invariants són a [`docs/REGLES_DE_LA_APP.md`](docs/REGLES_DE_LA_APP.md).
> Si divergeixen, manen aquests i el codi.

> **Novetats de la v0.9.0 — checkpoint «mapa de temps resolt»** — els clips
> de BPM/compàs es validen per **beats sencers** de la graella del Snap (QM o
> BPM/compàs) · fronteres interiors a la graella, amb inici del primer clip i
> final de l’últim lliures · **1/4 vàlid a tota l’app** · `+` sempre al beat
> QM més pròxim · ajust que prioritza conservar el BPM i canviar el compàs ·
> botó explícit **Ajusta** per obrir el diàleg de recalcul fix del tram ·
> **rubato**, detecció de BPM per tram, tap tempo, marcadors i quantització
> conservats. Historial complet: [`CHANGELOG.md`](CHANGELOG.md).

> ⚠️ **Beta:** una versió nova pot rebutjar un projecte vell amb un missatge
> clar. L'app no modifica ni esborra mai el projecte rebutjat. Detall:
> [`AGENTS.md`](AGENTS.md).

<p align="center">
  <img src="icona/captura.png" alt="El visor d'AUTO CHORDS: el timeline amb l'ona, els acords (C, G, F, G) i les seccions (A, B: intro, tornada, final), el regle amb el BPM i el compàs, les llistes i el transport">
</p>

👉 **Portal de projectes:** [pepelocotango.github.io](https://pepelocotango.github.io)

---

## 📥 Descarrega i instal·la

Tot és a **➡️ [Releases](https://github.com/Pepelocotango/PROJECTE-AUTO-CHORDS/releases)**
(els noms són `AutoChords-<versió>-build<NN>-linux-x86_64.tar.gz` · `…-win-x64.zip` · `…-macos-x86_64.dmg`).

| SO | Paquet | Com s'instal·la |
|----|--------|-----------------|
| 🐧 **Linux** (x86_64) | **`.tar.gz`** (conté l'**AppImage**) | `tar -xzf AutoChords-*-linux-x86_64.tar.gz` → `chmod +x AutoChords-*.AppImage` → `./AutoChords-*.AppImage` (o **doble clic**). **No cal instal·lar res** (ni Python, ni `libfuse2`). |
| 🪟 **Windows 10/11** (x64) | **`.zip`** portable | Descomprimeix en una carpeta i executa **`AutoChords.exe`**. Si SmartScreen avisa: *Més informació ▸ Executa igualment*. **No cal instal·lar res** (runtime a dins). |
| 🍎 **macOS** (10.13 High Sierra o +) | **`.dmg`** | Obre el `.dmg` i arrossega **`AUTO_CHORDS.app`** a **Applications**. Al primer cop: **clic dret ▸ Obre** (o `xattr -dr com.apple.quarantine AUTO_CHORDS.app`). |

> 🎧 **Per ESCOLTAR**: a **Linux** cal **PipeWire** o **PulseAudio**; a **Windows/macOS**
> l'àudio va amb el sistema (PortAudio). Sense àudio, l'app fa tota la resta (analitzar,
> editar, exportar) — només avisa que no pot sonar.
>
> 🎼 **Partitura**: **MusicXML sempre**; **PDF i MSCZ només si tens [MuseScore](https://musescore.org)**
> instal·lat (en aquest projecte s'ha provat amb **MuseScore 4.6.x**; el 4.7+ no hi va).
>
> 📄 **Build, CI i validació**: [`DEVELOPING.md`](DEVELOPING.md).

## 🚀 Flux de treball (5 passos)

1. **Obre l'àudio** (`Fitxer ▸ Obre…`, `Ctrl+O`, o **arrossegant-lo** des de l'explorador de fitxers) — si no és WAV, es converteix sol amb **ffmpeg** i en queda una còpia dins el projecte. En obrir-lo es crea/obre el **projecte** (et demana la carpeta si cal).
2. **Opcional: ajusta el temps i analitza** — **Analitza beats, downbeats i BPM** (`F7`) per a beats/downbeats/BPM i **Analitza** (`F5`) per a acords + estructura, en l'ordre que vulguis. També pots treballar a mà des del model inicial (1 acord `N` + 1 secció `A`). **L'anàlisi i l'edició manual són complementaris**: l'anàlisi proposa i tu corregeixes, o al revés, fins al mapa final.
3. **Revisa i edita** els acords, les seccions i el **mapa de BPM/compàs** al visor (timeline estil DAW amb **tres pistes**, llistes i franja Editor).
Les **dreceres** es poden veure i canviar a **Ajuda ▸ Configura les dreceres…**; es desen entre sessions.

4. **`Exporta WAV's…`** (`Ctrl+E`): WAVs silenciosos en **dues carpetes** (acords i
   estructura), CSV, `mapa_tempo/` (CSV + **MIDI**), guia i, si vols,
   **`Exporta partitura`**. Per a una còpia en un altre format, **`Fitxer ▸ Exporta
   àudio…`**; per al mapa sol, **`Fitxer ▸ Exporta mapa de tempo (MIDI)…`**.
5. **Desa el projecte** (`Ctrl+S`): `.acproj` + `audio/` + CSV + backups. Els **CSV del model es desen a cada edició**; `Ctrl+S` desa el document i el backup, i l'autosave/recuperació són automàtics.

## 🎛️ Què fa

- **Importa** WAV, MP3, FLAC i **16 formats més** (vegeu [§ Formats](#-formats-dàudio-acceptats)) convertint-los amb `ffmpeg`. També pots **arrossegar la cançó des de l'explorador de fitxers** directament sobre la finestra (Windows, macOS i Linux).
- **Analitza** (`F5`) els acords amb **Chordino** (NNLS-Chroma) i l'estructura amb **qm-segmenter** (Queen Mary), tots dos **dins l'app** (Vamp). El BPM i els beats tenen una acció separada, **Analitza beats, downbeats i BPM** (`F7`).
- **Analitza beats, downbeats i BPM** amb motors **nostre** o **Queen Mary**, sensibilitat ajustable 0–100 i línies de **beats/downbeats** sobre l'ona; el motor per defecte és **Queen Mary només beats** (`qm_beats`, `qm-tempotracker`), de manera que el resultat per defecte és **només beats** (sense BPM, compàs ni downbeats). El botó **Beats del clip** analitza només el tram de tempo seleccionat amb QM; **Beats A–B** analitza només el loop amb el mateix diàleg de F7 (amb context i tolerància de vora per no perdre el primer/últim beat), i **Onsets A–B** detecta només onsets del loop sense BPM ni compassos; QM rep el BPM/compàs en la unitat de pols del clip i el resultat es reconverteix a BPM intern. El diàleg de F7 proposa la pols percebuda segons el compàs i permet canviar-la abans de detectar. Hi ha **TAP** (fronteres fixes) i **TAP→** (mou el fi del clip seleccionat). Els **marcadors normals** (`marcador`, `seccio`) són anotacions visuals; els **marcadors actius** `inici_analisi`, `final_analisi` i `compas` (amb `x/x` i unitat) sí que participen en la detecció del mapa. **`M`** obri un diàleg per triar el tipus de marcador i editar-ne el text, l’inici/final d’anàlisi o el compàs. Diversos tipus poden coincidir al mateix instant (per exemple `inici_analisi` + `compas 6/8` + text), cadascun amb el seu ID. `+` parteix tempo i estructura al cursor.
- **Timeline estil DAW** amb **tres pistes**: **acords**, **estructura** i **BPM/compàs** (mapa de tempo per trams). Ona, regle, cursor, zoom; mode **BPM · compàs**, **Lliure (hh:mm:ss)** o **Beats** (amaga la graella de compassos i mostra només les línies de beats); graella fixa de **temps absolut hh:mm:ss** sota l'ona, independent del tempo; metrònom; loop A/B. El **BPM intern sempre és en negres/minut**, com als DAW, però es mostra en la **unitat de pols de cada tram** (`beat_unit`): en `6/8` una negra amb punt a `60` equival a `90` negres/min. El metrònom, per defecte, clica el **denominador** de cada tram i accentua els inicis de grup de l’agrupació (`6/8 = 3+3` → 6 corxeres amb accents a 1 i 4; `9/8` → 9; `12/8` → 12; `4/4` → 4 negres; `2/2` → 2 blanques). També pot marcar els **beats detectats per QM** sense accents, encara que no coincidisquen amb la graella.
- **Edició completa** de les tres pistes: **moure/partir/duplicar/redimensionar** acords i seccions, i **moure/partir/duplicar** els **trams de tempo**; **multi-selecció** (`Ctrl`/`Shift+clic`), **copiar/retallar/enganxar**, **desfer/refer** (`Ctrl+Z`/`Ctrl+Y`). Les tres comparteixen les mateixes eines (regla d'or #11).
- **Quantitza BPM** a 1 decimal (`BPM 0,1`): conserva barres enteres de cada clip, recalcula finals i desplaça els inicis posteriors; els rubatos es quantitzen igual que els trams normals.
- **El model es persisteix en CSV**: `acords.csv`, `estructura_ABC.csv` i
  `mapa_tempo.csv` són les tres capes editables; el visor hi treballa a sobre, es
  desen a cada edició i són el que s'exporta. El `.acproj` és el **document** que
  les acompanya i fa de caché de l'anàlisi.
- **Exporta clips WAV silenciosos** ordenats i nomenats per acord (`1-1-1_C.wav`, a
  `wavs_acords/`) i per secció (`1-1-1_3-2-1_A.wav`, a `wavs_estructura/`) → els
  importes en **dues pistes** del teu DAW (una per acords, una per estructura) i hi
  tens l'harmonia i la forma marcades.
- **Exporta el mapa de tempo** a `mapa_tempo/` (`mapa_tempo.csv` + `mapa_tempo.mid`) i una **guia d'acords** (`guia_acords.html`) per imprimir. La partitura MusicXML desa el tempo **intern** a `<sound tempo>` (negres/minut) i mostra la **unitat de pulsació** del tram a `<metronome>` (p. ex. `♩.=80` en `6/8`).
- **REAPER / DAW**: per conservar la durada de la WAV, importa **primer** `mapa_tempo.mid`, accepta **«Importar mapa de tempo al proyecto»** i després importa la WAV en una segona pista. Si importes la WAV abans del MIDI, el *timebase* per defecte (**Beats**) pot canviar-ne la longitud/velocitat.
- **Rubato**: selecciona un rang A–B o un clip del carril de BPM/compàs i marca’l com a rubato; només canvia la notació (`tipus=rubato`). El BPM, els compassos i la graella són els mateixos que els d’un tram normal, i no es genera cap avís d’aproximació.
- **Projectes autocontinguts** («com un DAW»): en obrir un WAV, l'app pot crear una **carpeta que ho conté tot** (`.acproj` + còpia de l'`audio/` + CSVs + `backup/`); **Obre projecte / Obre recent**, **Desa** (`Ctrl+S`), **Desa com…**, **autosave** cada 60 s i **recuperació** si l'app cau. Detall: `app/projecte.py`.
- **Edició d'àudio bàsica**: nanses per retallar els extrems o afegir-hi silenci a la còpia del projecte, amb snap commutable, previsualització i desfer/refer sincronitzat amb el model; l'original queda intacte. **Quadratura guiada** d'inici/final a `N` compassos (intros, anacrusis, aplaudiments i cues), amb presets, protecció del darrer temps fort i edició del BPM en la unitat de pols percebuda (negra, negra amb punt, blanca…). **`Exporta àudio…`** desa la còpia editada a WAV (16/24/32 bits), MP3, FLAC, AAC/M4A, OGG o Opus, amb els perfils que el `ffmpeg` del paquet sap escriure; vegeu [`docs/REGLES_DE_LA_APP.md` §13.9](docs/REGLES_DE_LA_APP.md).
- **Partitura de xifrats**: MusicXML sempre; PDF/MSCZ amb MuseScore.
- La interfície (menús, barres, dreceres) és a [`docs/ESQUEMA_UI.md`](docs/ESQUEMA_UI.md).

## 💻 Requisits

### ✅ Usuari final (els 3 paquets)

| SO | Sistema | CPU | RAM / disc | Llibreries | Paquet |
|----|---------|-----|-----------|-----------|--------|
| 🐧 **Linux** | **x86_64** amb **glibc ≥ 2.35** (Ubuntu 22.04+, Debian 12+, Fedora 36+…) | x86_64 amb **SSE2** | ~1 GB RAM · ~170 MB | **Cap** — tot a dins. Per escoltar: **PipeWire/PulseAudio** | `.tar.gz` (runtime estàtic: **no cal `libfuse2`**) |
| 🪟 **Windows** | **10 o 11 x64** | x86_64 amb **SSE2** | ~1 GB RAM · ~170 MB | **Cap** (runtime a dins) | `.zip` portable |
| 🍎 **macOS** | **10.13 High Sierra o posterior** (Intel x86_64) | x86_64 amb **SSE2** | ~1 GB RAM · ~180 MB | **Cap** (frameworks a dins) | `.dmg` |

> ✨ **No cal instal·lar res més**: ni Python, ni Qt, ni ffmpeg, ni els plugins — tot va **dins** el paquet.
> 💡 **CPU antiga**: provada en un **Core 2 Quad Q9400 sense AVX** ✅ (per això `numpy < 2` és obligatori i el `minos` de macOS es fixa a 10.13).
> ⚠️ **Fitxers llargs**: el visor carrega **tot el PCM a memòria** (≈3× la mida del fitxer; una hora ≈ 2 GB). A partir de **45 min** l'app t'ho avisa pel log.

### 🛠️ Des del codi (desenvolupament)

- **Python 3.10+** + **PyQt5** + **numpy < 2** → o, més fàcil: `bash instal·la_local.sh` (crea `.venv/` + les dependències, **sense `sudo`**) i `./AUTO_CHORDS.sh`.
- **Host Vamp propi** (`eines/vamp_host.cpp`, compilat a `vamp_host_local`) + els **plugins Vamp** dins el projecte (Chordino i Queen Mary).
- **`ffmpeg`** (opcional, només per importar formats que no siguin WAV).

Els requisits de **build** (compilador, SDK, llibreries natives, `appimagetool`) i tot el
procés són a **[`DEVELOPING.md`](DEVELOPING.md)** i a `.github/workflows/`.

## 📚 Documentació

| Document | Què hi trobaràs |
|---|---|
| [`AGENTS.md`](AGENTS.md) | Contracte operatiu per a agents i **font única d'abast i flux** |
| [`ROADMAP.md`](ROADMAP.md) | Estat actual i full de ruta |
| [`ARBRE_DIRECTORIS.md`](ARBRE_DIRECTORIS.md) | Mapa de carpetes i fitxers |
| [`docs/README.md`](docs/README.md) | **Índex** de tota la documentació |
| [`docs/REGLES_DE_LA_APP.md`](docs/REGLES_DE_LA_APP.md) | **Invariants** del producte |
| [`DEVELOPING.md`](DEVELOPING.md) | Entorn, build i CI |
| [`CHANGELOG.md`](CHANGELOG.md) | Historial de versions |

## 🎼 Formats d'àudio acceptats (importació actual)

<!-- GENERAT: formats — no editar a mà -->
L'app treballa amb **WAV PCM 16 bits** internament, però `Obre…` accepta **19 formats**
i els converteix automàticament amb **ffmpeg** (vegeu `app/ffmpeg.py`):

`WAV` · `MP3` · `AIFF/AIF/AIFC` · `FLAC` · `M4A` · `AAC` · `OGG/OGA` · `Opus` · `WMA` ·
`MP2` · `CAF` · `W64` · `AU` · `WV` · `APE` · `ALAC`
<!-- /GENERAT: formats -->

En obrir un àudio, el projecte desa la WAV PCM 16 bits a `audio/`: si cal,
converteix l'original directament en un temporal dins del projecte, sense crear
`<nom>_convertit.wav` al costat de l'original. L'original no es modifica. La
retallada dels extrems i l'exportació de la còpia editada (WAV, MP3, FLAC,
AAC/M4A, OGG o Opus) ja estan implementades. Vegeu
[`docs/REGLES_DE_LA_APP.md` §13.9](docs/REGLES_DE_LA_APP.md).

## 👤 Autoria

**Autor:** **Pëp** — [pepelocotango@gmail.com](mailto:pepelocotango@gmail.com)

Aquest projecte s'ha desenvolupat **en col·laboració amb agents i assistents
d'intel·ligència artificial**, que hi han dedicat moltes hores de feina. Volem
reconèixer-ho explícitament:

- 🤖 **[opencode](https://opencode.ai)** (agent `OC`) — el gruix del desenvolupament
  d'aquesta darrera etapa: l'**AppImage autocontinguda**, els **workflows de GitHub
  Actions** (build + release), els **plugins Vamp de Queen Mary**, l'**host Vamp propi**,
  les **icones professionals**, la coherència del play i bona part de la resta. Amb
  models com **DeepSeek** (que va fer una feinada enorme 💙), **Claude** i **Gemini**.
- 🧠 **[Claude](https://claude.ai)** (Anthropic) — també hi ha ajudat.
- ✨ **[Gemini](https://gemini.google.com)** i **[Google AI Studio](https://aistudio.google.com)** (agent `GM`)
- 🧭 **Devin** (agent `DV`) · 💬 **[Chatbox](https://chatboxai.app)** (agent `CB`)
- 🛠️ **[VS Code](https://code.visualstudio.com)** amb **[GitHub Copilot](https://github.com/features/copilot)** (agent `VS`)
- 🌊 **[Windsurf](https://windsurf.com)** amb el model **SWE** (agent `WS`) · ⚡ **Spark** (`SPARK`, primeres versions)

> **Nota legal**: els sistemes d'IA no són titulars de drets d'autor (UE/EUA); la
> **titularitat i la responsabilitat del projecte són de l'autor humà**. El
> reconeixement de dalt és, per tant, un **agraïment honest**, no una atribució jurídica.

## 📜 Agraïments i llicències de tercers

Aquest projecte depèn de treballs previs d'altres persones i equips. **El detall
complet de components, llicències i autoria és a
[`LLICENCIES_TERCERS.md`](LLICENCIES_TERCERS.md).** Les icones de la UI són de
**Lucide** (ISC) i algunes deriven de **Feather** (MIT); el text és a
[`icones/LICENSE`](icones/LICENSE).

Sense aquest ecosistema, aquest projecte no seria possible. Els agraïments i el
reconeixement formal són part de la forma de treball i del respecte que es mereixen
les eines i els desenvolupadors que ens han donat base i inspiració.

## Llicència

**GPL-3.0-or-later** (GPLv3 o posterior) — vegeu [`LICENSE`](LICENSE).
Copyright (c) 2026 Pëp <pepelocotango@gmail.com>.


-