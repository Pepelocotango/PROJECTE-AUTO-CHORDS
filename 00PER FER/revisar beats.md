## 3 motors/algorismes de beats

1. **Nostre** — onsets + programació dinàmica d’Ellis (`app/beats.py:85`).
2. **Queen Mary amb compassos** — `qm-barbeattracker`: retorna beats **i downbeats** (`app/beats.py:166`).
3. **Queen Mary només beats** — `qm-tempotracker`: només polsos, sense compassos (`qm_beats`).

`auto` no és un motor nou: prova estos tres i tria el millor segons p95/cobertura.

## 4 formes d’executar-ho des de la UI

| Forma | Abast | Motors | Resultat |
|---|---|---|---|
| **F7 · Analitza beats, downbeats i BPM** | Cançó sencera | Nostre o QM | Només beats **o** BPM + beats + downbeats |
| **Beats del clip** | Tram de tempo seleccionat | QM fix | Beats i downbeats dins del clip |
| **Beats A–B** | Loop A–B | Nostre o QM | Mateixos modes que F7, sense aplicar BPM al transport |
| **Detecta el tempo per trams** | Cançó o clip | `qm`, `qm_beats`, `nostre` o `auto` | Detecta beats internament si no hi ha graella; després en deriva el mapa |

A més, **«Detecta el mapa de tempo (per beats)»** no torna a detectar beats: reutilitza els beats que ja tens.

## Matís important

- **«Onsets A–B» no és detecció de beats**: detecta atacs/onsets, sense BPM ni compàs.
- **`detecta_compas1()`** pot trobar el primer downbeat amb QM, però no és una acció de la UI; és una funció interna.
- El **compàs i la unitat de pols** no es detecten automàticament: els has de donar amb el compàs actual o un marcador `compas`.

Resum: **3 motors**, **2 modes** (només beats / BPM+beats+downbeats) i **4 vies d’accés**; si només comptes accions que et tornen una llista de beats, són **3** (F7, clip i loop).