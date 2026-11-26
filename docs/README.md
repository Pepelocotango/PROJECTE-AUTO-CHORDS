# Índex de la documentació (`docs/`)

> Aquesta carpeta conté el contracte, els documents que no es poden derivar del
> codi i el mapa d'ús de l'aplicació. Per a l'abast, la font de veritat i
> l'excepció de les regles d'or, vegeu **`../AGENTS.md`**. La resta de
> documentació (història, plans executats, guies operatives) viu al
> `CHANGELOG.md`, `ROADMAP_HISTORIA.md` i els docstrings dels mòduls.
>
> L'estat de la sessió és a **`../ROADMAP.md` §2**. Per crear o moure
> documentació, vegeu **`../AGENTS.md` §«Crear documentació nova»**.
>
> 📖 **Punt d'entrada de producte:** [`../README.md`](../README.md) ·
> **Contracte operatiu:** [`../AGENTS.md`](../AGENTS.md).

<!-- GENERAT: index_docs — no editar a mà -->
## Contracte i documents vius

| Doc | Què explica |
|---|---|
| **`REGLES_DE_LA_APP.md`** | 🔴 **Regles d'or (invariants)**: 1–12 i el §13 (temps, compàs i graella). Si el codi no les compleix, és un bug del codi. |
| `ESQUEMA_UI.md` (`.html` · `.svg`) | Esquema de la interfície. Les vistes `.html`/`.svg` es **generen** (`eines/genera_esquema_ui.py`) — no editar-les a mà. |
| `TIPUS_XIFRAT_ACORDS.md` | Catàleg de tipus d'acord, variants, graus i `<kind>` MusicXML. |
| `COMPONENTS_I_VERSIONS.md` | Inventari de components i versions. El **genera** `eines/genera_inventari.py` — no editar-lo a mà. |
| **`FUNCIONALITATS_AUTO_CHORDS.ods`** | Mapa complet d'ús: totes les accions d'usuari, què fan, des d'on s'executen (menú, botó, drecera, contextual, ratolí, diàleg o automàtic), disponibilitat i límits. 9 fulls: resum, llegenda, mapa mental, 200 fitxes, menús, botons, dreceres, diàlegs i flux de treball. El **genera** `eines/genera_funcionalitats.py` des de `eines/funcionalitats_dades.json` — no editar l'ODS a mà. |

## Recerca (`recerca/`)

Documents de referència i propostes que **no** descriuen l'estat actual del codi:

| Doc | Què explica |
|---|---|
| `recerca/guia_tecnica_downbeat_onsets_beats.md` | Teoria d'onsets, beats i downbeats; criteris per a la detecció. |
| `recerca/NOTACIO_XIFRAT.md` | Forma canònica del xifrat i les seues variants. |
| `recerca/GRAELLA_PPQ_TEMPS.md` | Proposta de PPQ/ticks i swing (no implementada). |
| `recerca/PLA_MAPA_TEMPS.md` | Pla de simplificació del mapa de temps: referència del veí esquerre, recalcul guiat i model permissiu. |
| `recerca/COMPASSOS_COMPOSTOS_BPM_METRONOM.md` | Recerca sobre compassos compostos, BPM (negra vs negra amb punt) i metrònom en DAWs i editors de partitures. |
| `recerca/TAULA_COMPASSOS_X_X.md` | Mapa complet dels compassos acceptats (`1…12` / `2, 4, 8, 16`): BPM intern, BPM percebut, pols, metrònom, exportació i buits actuals. |
| `recerca/software per comparar.md` | — |
<!-- /GENERAT: index_docs -->

---

> 📌 **Convencions**: documentació en català; cada doc porta data/versió a dalt.
> Si un document descriu codi que ja no existeix, **s'esborra**: no es mantenen
> documents històrics dins `docs/`.
