# Programari per comparar — mapes de temps

> **Data:** 2026-11-26 · **Abast:** com creen mapes de tempo/compàs els programes
> d'esta llista i què podem aprendre'n per a AUTO CHORDS. És un document de
> recerca: no és contracte. Mana el codi (`app/`, `tests/`) i
> `docs/REGLES_DE_LA_APP.md`.
>
> **Mètode:** documentació oficial i de comunitat + dissecció directa del codi
> obert clonat (ReaWarp, ReaBeat, MADMOM, Beat This!) i lectura del repo públic
> del Tempo Mapper de Music Charts Tools (`spotify-clonehero`).

## Taula original

| Programa | BPM variable | Beats i compassos | Compàs X/X |
|---|---|---|---|
| Song Master | Sí | Sí | Sí, amb correcció manual |
| Logic Smart Tempo | Sí | Sí | Sí, amb intervenció |
| Melodyne | Sí | Parcial | Detecció de mètrica |
| REAPER + ReaWarp | Sí | Sí | Parcial / manual |
| TempoSync | Sí | Beats | No confirmat |
| Music Charts Mapper | Sí | Sí | Manual en casos complexos |

### Nota d'identificació

- **«Music Charts Mapper»** no existix amb eixe nom exacte. L'eina que hi encaixa
  és el **Tempo Mapper de «Music Charts Tools»**
  (`cloneherocharts.vercel.app`), el mapador de tempo per a charts de
  Clone Hero/YARG.
- **«TempoSync»** és ambigu: hi ha el servei web `temposync.site` (tempo maps
  MIDI), el mode de Traktor i un metrònom. Ací s'analitza el servei web.
- **«REAPER + ReaWarp»**: REAPER és propietari, però **ReaWarp** (i ReaBeat, SWS)
  són extensions de codi obert que es poden analitzar.

---

## 1. Com crea cada programa el mapa de temps

### 1.1 Song Master / Song Master Pro (Aurally Sound)

- Obri l'àudio i analitza: proposa seccions, acords, compassos, beats, compàs,
  tonalitat i afinació. No hi ha una «pista de tempo» separada: el tempo es
  **deriva de les posicions de compàs/beat**.
- Correcció sobre les pistes **Bars** i **Time Signature**: Shift Beats
  Left/Right, Halve/Double BPM, Edit bar times, Edit as fixed BPM, Modify bars
  in loop region, afegir/esborrar compàs.
- **Beat mapping per marcadors**: `N` mentre sona deixa *note markers*;
  «Convert selected markers to bars» és el mètode recomanat per a rubato fort.
- L'anàlisi inicial només tria **4/4 o 3/4**; la resta és manual. En canviar de
  compàs cal decidir com redistribuir: keep existing bars / keep existing beats
  / fixed BPM / number of bars.
- Motor ML/DL propietari, sense nom ni mètriques públiques. Exporta tempo map
  **MIDI** (només Pro), MusicXML/PDF/text; **no** CSV de tempo.
- Límit: compàs complex i rubato fort demanen treball manual; error típic de
  doble/meitat BPM.

### 1.2 Logic Pro — Smart Tempo + Beat Mapping

- Tres modes de projecte: **Keep** (el projecte mana), **Adapt** (el projecte
  seguix la interpretació i crea un mapa de tempo variable), **Automatic**.
- **Smart Tempo Editor**: beat markers + **hints** de downbeat, beat i
  **time signature**; Lock Range; edició/escalat de markers.
- **Els canvis de compàs dins una regió només es detecten amb time signature
  hints**. És una limitació explícita d'Apple.
- **Beat Mapping**: connectar notes/transients al ruler → **cada connexió
  inserix un event de tempo**; el tempo s'ajusta perquè les notes caiguen al
  ruler sense moure el seu temps absolut.
- Motor propietari, no documentat; detecció de transients + mapatge bar/beat.
  Sense xifres oficials; falla en compàs complex/rubato extrem.
- **No hi ha «Export Tempo Map» dedicat**: cal exportar una regió MIDI amb la
  Tempo track visible. També hi ha import/export de tempo des d'/cap a àudio.

### 1.3 Melodyne 5

- **Stand-alone** detecta tempo, fluctuacions i compàs i situa el contingut a
  Bar 1 (anacrusi a Bar −1). **Plug-in no edita tempo**; ARA pot compartir o
  importar tempo i compàs.
- Dos modes: **Assign Tempo** (ajustar graella/clic a la música, sense moure
  notes) i **Edit Tempo** (crear/remodelar tempo; les notes s'adapten).
- **Representació**: corba de tempo contínua + **tempo regions** + graella de
  compassos/polsos; `~` variable, `=` constant; sub-beats (2, 4, 3…). Eines:
  Smooth over bars/beats, Create Linear Progression, Make Tempo Constant,
  **Free Tempo Assignment** per passatges sense atacs.
- **Time Signature Editor**: canvis en qualsevol punt, arrossegables, amb
  **compassos compensatoris automàtics** quan el canvi no encaixa.
- Detecció basada en **notes/onsets** (blobs); sense downbeat-hint separat.
- Export: `File > Export > Tempo Map` (SMF **sense notes**, només corba) i
  `Export > MIDI` (notes + tempo + `.tempo.mid`).

### 1.4 REAPER (+ ReaWarp / ReaBeat / SWS)

- **Model natiu**: tempo envelope al Master + tempo/time-signature markers al
  ruler; cada punt de l'envelope equival a un marker i viceversa. Per mapar
  sense moure àudio cal posar el timebase a **Time** i després tornar-lo a
  Beats.
- **Manual natiu**: tap tempo; markers amb `M`; **«Create measure from time
  selection»** amb quants compassos i nou compàs → REAPER calcula el BPM per
  encabir-hi els compassos; slicing per compassos; SWS Warp Grid; SWS
  «Convert project markers to tempo markers».
- **Automàtic natiu**: no hi ha beat/downbeat tracker natiu. Només detecció de
  transitoris i «detect tempo» a partir d'una selecció. L'automatisme neuronal
  arriba per extensions: **ReaWarp** (Beat This! o detector intern; warp/tempo
  map amb correcció de beats) i **ReaBeat** (motor beat-this, downbeats
  neuronals, modes constant/variable-bars/variable-beats).
- Compàs: diàleg de marker amb tempo i/o time signature, partial measure,
  gradual transition. **Els canvis de compàs s'han de col·locar a l'inici d'un
  compàs**; els markers estan fixats a posició de beat, no de temps.
- Export: `File → Export project MIDI` pot incloure el tempo map; en importar
  un MIDI amb tempo map, REAPER pregunta si vols adoptar-lo.

### 1.5 TempoSync (`temposync.site`)

- Pujar MP3/WAV/FLAC/M4A/OGG (≤25 MB) → **detecció de beats amb MADMOM**
  (RNN + DBN/HMM) → preview amb BPM, timestamps de cada beat, corba de tempo i
  metrònom → export de **WAV click** i **MIDI tempo map**.
- BPM variable: corba **beat a beat** (mapa dens). Un event de tempo per beat.
- **No documenta** detecció ni edició de compàs ni downbeats separats. El compàs
  l'ha de fixar el DAW en importar.
- **No hi ha editor de beats**: només reanalitzar o ajustar el «tempo
  multiplier» (i corregir després al DAW).
- Motor MADMOM, sense mètriques públiques a la pàgina.

### 1.6 Music Charts Tools — Tempo Mapper

- Triar àudio o chart existent → **BS-Roformer** separa bateria → **Beat This!**
  detecta beats/downbeats al mix i al stem → postprocés **KS-WARP /
  REACH-EXTENSION** ancorant la graella als onsets de bombo/caixa → editor
  sobre la forma d'ona.
- Model intern: **mapa de tempo per trams constants `(ms, bpm)`** +
  `timeSignatures[]`; al fitxer final són events BPM a ticks dins
  `[SyncTrack]`.
- El pipeline **assumeix 4/4** i calcula un *meter-confidence*; els canvis de
  compàs es fan a mà. Col·locar un downbeat a mig compàs genera un **canvi de
  compàs real** amb compàs curt.
- Correcció manual: arrossegar beat/bar lines i markers de tempo; **tap tempo**
  amb regressió robusta (descarta dobles cops, outliers, correcció
  meitat/doble); modes KEEP-MS / KEEP-TICKS.
- Mètriques publicades (367 cançons): error mitjà de tempo **10,1%**; **81,4%**
  dels hits de bateria a ≤15 ms; **51%** dels downbeats a ≤30 ms (el punt feble
  és el metre, no la graella).
- Export: `.chart`/`.mid` dins `.zip`/`.sng`; **no** export orientat a DAW/CSV.

---

## 2. Comparativa de fons

### 2.1 Representació i creació

| | AUTO CHORDS | Song Master | Logic | Melodyne | REAPER | TempoSync | Music Charts |
|---|---|---|---|---|---|---|---|
| Representació | Trams saturats `[ini,fi)` amb BPM+compàs | Posicions de compassos/beats | Tempo points + signature track | Corba contínua + tempo regions | Tempo envelope + markers | Corba beat a beat | Trams `(ms,bpm)` + time signatures |
| Tempo variable | Constant per tram | Sí (per posicions) | Sí (Adapt/points) | Sí (corba) | Sí (punts, square/linear) | Sí | Sí |
| Rampes contínues | No | No explícit | Sí (tempo track) | Sí | Sí (linear) | No (punts) | No |
| Compàs X/X | Camp de primera classe + `beat_unit` + agrupació | Manual, inicial 4/4 o 3/4 | Signature track, canvis requereixen hints | Time Signature Editor + compassos compensatoris | Markers d'inici de compàs | No documentat | Manual; pipeline assumix 4/4 |
| `N` enter obligatori | **Sí** (excepte últim) | No | No | No | No | No | No |
| Rubato | Flag de notació (no tempo lliure) | Via beat mapping manual | Via Adapt/points | Corba + Free Tempo | Envelope dens | Corba | Drag manual |
| Motor de detecció | QM + DP d'Ellis propi | ML propietari | Propietari (transients) | Notes/onsets | Cap natiu; ReaWarp/ReaBeat | MADMOM | Beat This! + Roformer |
| Downbeats | QM `bars` (diagnòstic) | Sí | Sí + hints | No hint separat | ReaWarp heurístic / ReaBeat neuronal | No documentat | Sí (51% ≤30 ms) |
| Referència del recalc | **Veí esquerre** | Global/local per bar | Tempo points/regió | Corba/regions | Global o per marker | Global (corba) | Global/local per marker |

### 2.2 Mètodes de creació

| Mètode | Programes | AUTO CHORDS |
|---|---|---|
| Detecció automàtica de beats/downbeats | Song Master, Logic, Melodyne, TempoSync, Music Charts, REAPER via ReaWarp/ReaBeat | QM + DP d'Ellis |
| Derivar BPM d'un tram de N compassos | **REAPER «Create measure from time selection»** (el més proper) | **`recalculca_tram` amb N→BPM** |
| Marcadors/warp a mà | REAPER+SWS, Logic Beat Mapping, Song Master note markers→bars, Music Charts drag | Talls QM, moure fronteres, TAP, `+`/partir |
| Corba/regions de tempo | Melodyne, Logic, REAPER (rampes) | **No**: només trams constants |
| Tap tempo | REAPER, Music Charts | Sí, per tram |
| Restricció de «compassos sencers» | Song Master (redistribució), REAPER (opcional via selecció) | **Sí, forta i global** |

---

## 3. Com crea AUTO CHORDS el mapa (resum del codi viu)

- **Model:** llista saturada de trams `[ini,fi)` amb BPM (negres/minut) i compàs
  constant; `fi` derivat de la contigüitat; l'últim acaba a la durada de la WAV
  (`app/tempo_map.py:9-13`, `337-346`, `905-915`). `agrupacio` i `beat_unit`
  són camps de primera classe (`app/tempo_map.py:84-116`).
- **Mapa buit** → un sol tram `0 → durada` heretat del transport
  (`app/visor_tempo.py:771-775`; `app/pipeline_mapa.py:125-134`). El tram 0 és
  un clip més.
- **Recalcul:** candidats `(N, num, den)`; `BPM = 60·N·num·(4/den)/durada`;
  cost `w_bpm·|log2(BPM/BPM_ref)| + w_compas·distància_compàs +
  w_n·|N−N_ref|/max(1,N_ref) + w_natural·penalització + w_den·(den≠den_ref)`
  amb pesos `1.0/1.5/3.0/0.1/1.5` (`app/tempo_recalc.py:212-240`, `310-315`).
- **Beats com a restricció forta** al camí d'anàlisi: `N·negres_per_compàs ≈
  beats` (±0,25) i regla del múltiple (`app/tempo_recalc.py:390-457`).
- **`N` enter a tots els clips, excepte l'últim**; si no, s'arrodonix `N` i es
  recalcula el BPM o es rebutja (`app/tempo_map.py:1343-1408`; §13.4).
- **Referència = veí esquerre** (`app/visor_tempo.py:16-33`; §13.5).
- **Candaus** BPM / N / compàs, màxim dos, no persistents, validació del mapa
  sencer (`app/dialeg_tram_tempo.py:516-534`; `app/visor.py:704-773`; §13.10).
- **Canvi de compàs** obri compàs nou encara que caiga a mig compàs; **canvi de
  tempo amb la mateixa signatura NO talla el compàs**
  (`app/tempo_map.py:615-673`).
- **Graella/metrònom/export** deriven del mapa: `TempoMap.grid_lines`,
  `app/metronom.py`, `app/tempo_midi.py` (SMF tipus 1, PPQ 480, Set Tempo +
  Time Signature + markers).

### 3.1 On som forts i on som fluixos

**Forts**
- Model determinista i testable; cada edició deixa el model vàlid (regla #1).
- Cobertura, contigüitat i `N` enter → mapa net per a DAW i notació.
- Compàs, agrupació i `beat_unit` de primera classe, amb metrònom per pols i
  accents de grup.
- Candaus i rebuig d'operacions parcials: no hi ha canvis silenciosos.
- Export MIDI conductor complet.

**Fluixos / a vigilar**
- El **`N` enter global** és una restricció que cap altre programa imposa; per a
  rubato real o compassos parcials, ells poden fer servir corba/punts lliures.
- **No tenim rampes de tempo contínues** (`app/tempo_map.py:13` diu que són
  extensió futura).
- **Els beats no governen el recalc manual** (per contracte §13.4): són
  snap/Talls QM/diagnòstic.
- La **segmentació de beats a trams** és més simple que la dels repos oberts:
  blocs fixos (`app/tempo.py:1072-1154`) o mediana local
  (`app/tempo_map.py:2294-2323`).
- Detecció sense xarxa neuronal; QM+DP és reproduïble però menys precís en
  material complex.

---

## 4. Codi obert que podem diseccionar

| Repo | Llengua | Llicència | Compatible amb la nostra GPL-3.0 | Què podem fer |
|---|---|---|---|---|
| `gabrielschuck/reawarp` | Lua + Python | **GPL-3.0-or-later** | Sí | Reimplementar o traduir codi, amb atribució i mantenint GPL |
| `b451c/ReaBeat` | C++ | **MIT** | Sí | Reimplementar o copiar amb avís MIT |
| `CPJKU/madmom` (codi) | Python/Cython | **BSD-2-Clause** | Sí | Reimplementar o portar amb atribució |
| `CPJKU/madmom` (models) | pickle | **CC BY-NC-SA 4.0** | **No** | No bundlejar; només estudiar |
| `CPJKU/beat_this` (codi) | Python/Torch | **MIT** | Sí | Opcional extern; pes ~78 MB + Torch |
| `elicwhite/spotify-clonehero` | TypeScript | **Sense llicència** | **No** | Només idees; no copiar codi |
| `reaper-oss/sws` | C++ | **GPL** | Sí | Pendent si volem manual editing |

> Els pesos de Beat This! figuren com a MIT al repo original, però ReaBeat
> documenta el model com a CC BY-NC-SA 4.0. Cal verificar-ho abans d'incorporar
> cap model.

### 4.1 Peces més rellevants de cada repo

- **ReaWarp**: `used_beats` (`reawarp.lua:2896-2954`), ancoratge `N` enter
  (`reawarp.lua:3286-3293`), `shift half beat` (`reawarp.lua:4105-4293`),
  double/halve reversible (`reawarp.lua:3659-3752`), `anchor_downbeats`
  (`reawarp.lua:874-1031`), detector intern (onset multibanda + ACF + DP
  d'Ellis + snap).
- **ReaBeat**: `BeatInterpolator` (`src/BeatInterpolator.cpp:6-131`),
  `DownbeatCleaner` (`src/DownbeatCleaner.cpp:5-72`), `TimeSigDetector`
  (`src/TimeSigDetector.cpp:5-52`), `TempoEstimator`
  (`src/TempoEstimator.cpp:24-141`), `OnsetRefinement`
  (`src/OnsetRefinement.cpp:105-143`), `buildGridIndices`
  (`src/ReaperActions.cpp:144-157`).
- **MADMOM**: comb filter ressonant (`audio/comb_filters.pyx`),
  `detect_tempo` top-K (`features/tempo.py`), `DBNBarTrackingProcessor`
  (`features/downbeats.py:1038-1154`), mètriques (`evaluation/beats.py`).
- **Beat This!**: postprocés mínim (`model/postprocessor.py:85-136`), chunking
  amb border (`inference.py:100-185`).
- **Music Charts Tools**: PL_LSQ (`converter.ts:306-412`), ancoratge d'origen
  (`converter.ts:423-445`), dedup/gap fill/octave (`converter.ts:519-755`),
  inferència de numerador (`converter.ts:609-655`), meter confidence
  (`meter-confidence.ts:14-65`), tap tempo (`tap-tempo.ts:126-237`),
  `applyMarkerMoveBpms` (`tempo-remap.ts:118-159`).

---

## 5. Idees d'implementació valuoses per a AUTO CHORDS

> Cap d'estes idees s'ha d'aplicar automàticament al recalc manual: el contracte
> §13.4 diu que els beats detectats **no intervenen** a l'Editor, drags,
> recalcs ni diàlegs; només als **Talls QM**. Les idees basades en beats viuen
> al **camí d'anàlisi/proposta** (F5/F7) o als talls QM.

| # | Idea | Origen | On encaixa | Valor | Esforç | Impacte model |
|---|---|---|---|---|---|---|
| P0.1 | Segmentació adaptativa beats→trams (greedy fusion + PL_LSQ) | ReaWarp / Music Charts | `app/tempo.py:1072` i `app/tempo_map.py:2294` | Molt alt | Mitjà | Cap |
| P0.2 | Ancoratge del primer tram a compàs amb `N` enter | ReaWarp | `app/tempo.py:beats_a_trams` | Alt | Baix | Cap |
| P0.3 | Neteja/interpolació de beats (forats 1,35; fals positiu 25%; snap downbeat→beat) | ReaBeat | `app/tempo.py` / `app/beats.py` | Alt | Baix | Cap |
| P1.1 | HMM compacte de fase de compàs + confiança | MADMOM `DBNBarTracking` | `app/beats.py` (diagnòstic) | Alt | Mitjà | Cap |
| P1.2 | `meter_confidence` `frac4` | Music Charts | `app/beats.py` | Alt | Molt baix | Cap |
| P1.3 | Tap tempo per regressió amb índex de beat | Music Charts | `app/tap_ui.py` | Alt | Baix | Cap |
| P1.4 | Comb filter ressonant per a candidats de tempo | MADMOM | `app/tempo.py:571` | Mitjà | Mitjà | Cap |
| P1.5 | Mètriques d'avaluació com a tests | MADMOM | `tests/` | Alt | Baix | Cap |
| P2.1 | Chunking amb border a `segueix_beats` | Beat This / ReaBeat | `app/tempo.py:1023` | Mitjà | Baix | Cap |
| P2.2 | Alineació global a atacs per a beats importats | ReaWarp | `app/tempo.py` | Mitjà | Mitjà | Cap |
| P2.3 | BPM «landed ms» i quantització en editar | Music Charts | `app/mapa_tempo.py:569` | Mitjà | Baix | Cap |
| P2.4 | Shift half beat | ReaWarp | anàlisi/proposta | Mitjà | Alt | Cap |
| P3 | Double/halve reversible amb àncores | ReaWarp | anàlisi/proposta | Baix | Mitjà | Cap |

### 5.1 Segmentació adaptativa beats → trams (la joia)

**Problema actual:** `beats_a_trams` fa blocs fixos de `cada_compassos` i fusiona
per BPM semblant (`app/tempo.py:1106-1145`); `infereix_trams_beat` obri tram
quan la mediana local d'IOI canvia >12% (`app/tempo_map.py:2311-2316`).

**Idea A — Greedy fusion (ReaWarp, clean-room):**

```
ancoratges = {0, n-1} ∪ {beats editats} ∪ {downbeats}
used = [0]
per a cada z en ancoratges ordenats:
    a = used[-1]; b = a+1
    mentre b < z i fits(a, b+1): b += 1
    used.append(b)

fits(a,b): per a k=a+1..b-1:
    esperat = t[a] + (k-a)*(t[b]-t[a])/(b-a)
    si |t[k]-esperat| > tol: retorna False
```

Cada `[used[i], used[i+1]]` dona un tram amb `N_beats = used[i+1]-used[i]` i
`BPM = 60·q_per_beat·N_beats / Δt`.

**Idea B — PL_LSQ (Music Charts, clean-room):**

- Regressió `y = a + b·k` sobre índexs de beat.
- Creixement greedy mentre el residu màxim `<= tol` (8 ms).
- El primer segment és lliure; els següents tenen el pendent **ancorat a
  l'extrem fitted anterior**.
- Sortida: `(beat d'inici, BPM)` per segment.

**Cau fort:** estes idees donen segments amb **beats enters**, no amb
**compassos enters**. El nostre model exigix `N` enter de compassos (excepte
l'últim). Cal un pas posterior:

```
beats_per_bar = (num·4/den) / q_per_beat
si N_beats % beats_per_bar != 0:
    fusionar o dividir el tram fins que ho siga
```

No s'ha d'aplicar mai dins del recalc manual; ha de ser un **candidat** del camí
d'anàlisi.

### 5.2 Ancoratge de `N` enter a compàs (ReaWarp)

Amb `R` = línia de compàs de referència (en nosaltres, 0), `P1` = primer beat,
`beat0 = 60·q_per_beat/BPM`, `want=(j0-d)%group`:

```
N = round(((P1-R)/beat0 - want)/group)*group + want
si N < 1: N += group
BPM_R = 60·N·q_per_beat/(P1-R)
```

Garantix que el primer tram acaba en un nombre enter de beats i que el primer
beat cau a la fase correcta del compàs. En la nostra app, `R=0`; `want` es pot
derivar del downbeat detectat o del primer beat.

### 5.3 HMM compacte de fase de compàs + confiança (MADMOM)

En lloc del DBN de 15.000 estats, n'hi ha prou amb:

```
estats = (metre m, fase p), m ∈ {3,4,6}, p ∈ 0..m-1
transició: (m,p) -> (m,(p+1)%m) amb prob 1
           canvi de metre amb prob 1e-7 (o prohibit si el compàs està candat)
observació: downbeat_score[beat]
Viterbi sobre K beats: O(K·Σm)
confiança = logprob(best) - logprob(second)
```

Dona una **confiança de compàs** explícita i aprofita el `meter_prior` que ja
tenim (`app/tempo_recalc.py:52`). Complement: `frac4` de Music Charts (fracció
d'intervals de downbeat amb exactament 4 beats; ≥16 beats i ≥4 downbeats;
llindar 0,7). Totes dues són **diagnòstic/proposta**, no mutació automàtica.

### 5.4 Neteja i interpolació de beats (ReaBeat)

1. **Forats:** mediana d'IOI; si `gap/mediana > 1.35`, inserir `round(ratio)`
   beats (uniforme o, si tenim onsets QM, emparellar one-to-one per slot).
2. **Fals positiu:** eliminar un beat si els dos intervals veïns desvien >25%
   de la mediana (amb ≥5 beats).
3. **Downbeats:** snap al beat més proper; eliminar gap `<0.6·ref`; omplir gap
   `>1.35·ref` amb `ref = 60·quartersPerBar/BPM`.
4. **Coordenades:** una sola convenció (segons absoluts vs relatius) i un sol
   punt de conversió.

### 5.5 Tap tempo per regressió (Music Charts)

La nostra versió (`app/tap_ui.py:92-116`) fa mediana dels últims 8 intervals i
descarta fora de 0,7–1,3×. Millores:

- `k_i = round((t_i - t0)/period0)` perquè un beat saltat siga `k=2`, no un
  període doble.
- LSQ `t = phase + period·k`; error estàndard del període.
- Un sol outlier si `|resid| > max(0.15·period, 40 ms)` i ≥5 taps (no
  iteratiu).
- Pausa `> max(2500 ms, 4·period)` → reiniciar.
- Doble cop `gap < 0.5·period` → descartar.
- Compensar el **playback rate** si es fa TAP mentre sona (la nostra app té
  factor 0,5–3×).
- Correcció ×2/÷2 a la UI, no dins del fit.

Encaixa amb el contracte: el TAP fixa el BPM del clip seleccionat, sense tocar
beats.

### 5.6 Comb filter ressonant (MADMOM)

Substituir/afegir a `_punt_comb` un banc de filtres IIR:

```
per a cada τ (BPM candidat):
    y[n] = x[n] + α·y[n-τ],  α ≈ 0.79
    act[n,τ] = y[n]
H(τ) = Σ_n act[n,τ] · [τ == argmax_τ' act[n,τ']]
```

Cost `O(N·T)`; amb numpy és assumible. Servix per **generar candidats** de
tempo alternatius en senyals amb onsets débils o syncopats; no substitueix
l'ACF normalitzada que ja tenim (`app/tempo.py:553-568`).

### 5.7 Mètriques d'avaluació com a tests (MADMOM)

Implementar en stdlib: F-measure a ±70 ms, P-score a 20% de la mediana IBI,
Cemgil amb σ=40 ms, CMLc/CMLt i AMLc/AMLt (doble/meitat), information gain.
Són barates i donen una xarxa de seguretat objectiva per als detectors i per als
mapes generats per `beats_a_trams`.

### 5.8 Chunking amb border (Beat This / ReaBeat)

Per a `segueix_beats`, analitzar `[ini-border, fi+border]` i descartar el border
(p. ex. 120 ms) evita artefactes de vora i permet paral·lelitzar per trams.
Encaixa amb la firma actual `segueix_beats(inici, fi)` (`app/tempo.py:1023`).

---

## 6. Què NO portar

| Idea | Motiu |
|---|---|
| Beat This!/ONNX/Torch/BS-Roformer | No és stdlib, ~78 MB, trenca portabilitat; opcional extern |
| Models de MADMOM | CC BY-NC-SA 4.0, incompatible amb GPLv3; a més són pickles |
| KS-WARP/REACH per beat | Requerix un BPM variable dins del tram o milers de trams; xoca amb `N` enter de compassos |
| `variable_beats` de ReaBeat | Un tempo per beat; només com a generador de candidats, no com a mapa final |
| Stretch markers / playrate / timebase de REAPER | API de DAW, no aplicable |
| Lead-in/`musicStartMs`/origen negatiu | El nostre contracte fixa el compàs 1 a 0 s |
| KEEP-MS/KEEP-TICKS | Ja som KEEP-MS per acords/seccions (§13.1) |
| Quantize/nudge de notes MIDI | Fora d'abast (no tenim notes MIDI al model) |
| `r² > 0.99` de ReaBeat | Massa estricte; usar com a confiança, no com a commutador |

---

## 7. Contracte i llicències

1. **§13.4**: els beats detectats no poden entrar a l'Editor, drags, recalcs ni
   diàlegs. Les idees basades en beats (5.1–5.4, 5.6, 5.8) han de viure al
   **camí d'anàlisi/proposta** o als **Talls QM**, mai dins de
   `recalcula_tram`.
2. **`N` enter excepte l'últim**: qualsevol segmentador que produïsca segments
   de beats ha de passar per un pas de «beats → compassos sencers»; si no,
   viola `app/tempo_map.py:1343-1408`.
3. **Candaus**: si una proposta es confirma, els candaus s'apliquen; l'anàlisi
   automàtica pot saltar-se'ls segons §13.10.
4. **Llicències**:
   - ReaWarp GPL-3.0 → podem traduir codi a Python mantenint GPL i atribució.
   - ReaBeat MIT → podem copiar/reimplementar amb avís MIT.
   - MADMOM codi BSD → atribució; models no.
   - Beat This! MIT → atribució; Torch opcional.
   - Music Charts → **no copiar codi**; reimplementar a partir d'algorismes
     públics.
5. Si incorporem codi nou, cal actualitzar `LLICENCIES_TERCERS.md` (avui diu que
   tots els components són compatibles amb GPLv3).

---

## 8. Conclusions

1. **El nostre model no és el d'un DAW ni el d'un detector**: és un **mapa de
   trams amb compassos sencers** governat per una referència local (veí
   esquerre) i per un recalcul amb cost. Això ens fa més propers a **REAPER
   «Create measure from time selection» + tempo envelope** que a la corba
   contínua de Melodyne/Logic.
2. **La restricció `N` enter (excepte l'últim) és el tret més singular** i
   alhora el principal punt de fricció amb rubato/compassos parcials. Cap dels
   sis programes la imposa globalment.
3. **La nostra gestió de compàs és la més rica del conjunt** (`beat_unit`,
   agrupació, accents, rubato flag), mentre que Song Master es limita a 4/4/3/4
   inicial, TempoSync no documenta compàs i Music Charts assumix 4/4.
4. **Ens falta el que tres eines tenen**: representació contínua/rampes de tempo
   i detecció neuronal de beats/downbeats. Ens sobra el que totes troben a
   faltar: model determinista, candaus i rebuig sense canvis silenciosos.
5. **El que més valor aporta no és un detector millor**, sinó **millorar el pas
   de beats a trams i la qualitat de les propostes**, que és just on el nostre
   codi és més fluix respecte del codi obert:
   - **P0**: segmentació adaptativa (greedy fusion de ReaWarp + PL_LSQ de Music
     Charts) amb ancoratge `N` enter i neteja/interpolació de beats. És el canvi
     amb més impacte i **no toca el model ni el contracte**, perquè és
     anàlisi/proposta.
   - **P1**: confiança de compàs (HMM compacte + `frac4`), tap tempo per
     regressió, comb ressonant i mètriques de test.
   - **P2**: chunking amb border, alineació global a atacs, BPM «landed ms».
6. **Oportunitats d'exploració (sense canviar res ara)**: (a) rubato lliure o
   trams sense `N` enter per a passatges no metrats; (b) rampes de tempo o
   interpolació dins un tram; (c) import/export de tempo maps d'altres eines
   (ja tenim lector MIDI); (d) valorar Beat This!/MADMOM com a detector extern
   opcional, no com a dependència del nucli.

---

## 9. Flux d'usuari: AUTO CHORDS vs els sis programes

> **Actualització:** 2026-11-26. Esta secció no mira només els algorismes, sinó
> el **recorregut complet de l'usuari**: des d'obrir l'àudio fins a exportar.
> La diferència de fons és clara: nosaltres som **«model-first»** (clips amb
> `N` enter + recalc), ells són **«evidence-first»** (beats/markers/corba que es
> manipulen directament).

### 9.1 El nostre flux, pas a pas

#### 9.1.1 Arrencada

1. `Ctrl+O` o drag & drop → `_obri_des_de_wav` (`app/projecte_ui.py:561-658`).
2. Projecte nou amb **transport 120 BPM · 4/4** (`app/projecte_ui.py:629-635`).
3. `Projecte.crea` escriu el model inicial i **un sol tram de tempo `0→durada`**
   (`app/projecte.py:286-301`).
4. `Visor.__init__` llig `mapa_tempo.csv` (`app/visor.py:174-179`) i
   `_refresca_tempo_map` crea el tram 0 si cal (`app/visor_tempo.py:771-783`).
5. Els beats guardats es restauren com a capa de diagnòstic
   (`app/analisi_ui.py:326-358`).

**Conseqüència de flux:** l'usuari *sempre* té un mapa vàlid des del primer
segon; no existix un estat «sense mapa».

#### 9.1.2 Camins automàtics

| Camí | Com entra | Què fa | Aplica sol? |
|---|---|---|---|
| **F7 — Analitza beats/BPM** | Diàleg (`app/analisi_ui.py:720-737`) | Motor `nostre` (DP) o `qm`; pinta beats/downbeats; BPM només si marques «Aplica» **i** el mapa té 1 tram (`app/analisi_ui.py:786-787`, `838-843`) | Beats sí (capa); BPM opcional i limitat |
| **Detecta el tempo per trams** | Diàleg (`app/dialeg_tempo_per_trams.py:32-90`) | Fil `FilTempoTrams` → `pipeline.detecta_tempo_per_trams` → `tempo.mapa_tempo_automatic` (`app/main.py:1202-1264`, `app/feines.py:72-109`, `app/pipeline_vamp.py:320-357`) | **Sí, directe**: `aplica_tempo_validat(..., ignora_bloquejos=True)`; un sol undo |
| **Detecta el mapa de tempo (per beats)** | Menú (`app/main.py:1266-1268`) | Agafa beats QM guardats o els detecta; `infereix_trams_beat` (`app/main.py:1159-1200`, `app/tempo_map.py:2294-2323`) | **Sí, directe, sense diàleg ni confirmació**; un sol undo |
| **Guia A–B** | Marcadors d'anàlisi + botons de guia (`app/marcadors_ui.py:162-325`) | Proposa inici/final/BPM/estabilitat/mapa; `proposa_mapa_rang` (`app/mapa_tempo.py:501-558`) | **No**: guarda la proposta a `_guia_mapa_trams`; «Aplica mapa» demana `QMessageBox.question` i llavors aplica |

**Punt clau:** només la Guia A–B separa **proposta** i **aplicació**. Les altres
dos vies automàtiques apliquen directament i salten els candaus
(`ignora_bloquejos=True`), cosa permesa per §13.10 però molt diferent del flux de
Logic/Melodyne, que sempre mostren un pas de previsualització/aplicació.

#### 9.1.3 Camins manuals

- `+` = parteix **tempo i estructura**; `Fin` = només tempo; `0` = només
  estructura; `M` = marcador (`app/dreceres.py:40-55`, `app/main.py:1091-1119`).
- `Afegeix tram` / `Parteix tram al cursor` → despatx únic `executa_edicio` →
  `_afegeix_tall` (`app/edicio_ui.py:126-147`, `app/visor.py:2510-2547`).
- Partir per la meitat / A–B: `app/visor.py:3977-4015`, `app/visor.py:4149-4259`.
- TAP (T) i TAP→ (`.`) sobre el clip seleccionat (`app/tap_ui.py:41-137`);
  una sessió de 2 s = un sol undo.
- Talls QM: només amb **Snap Beats QM + beats** (`app/visor.py:784-794`,
  `app/visor_marcadors.py:226-304`).

#### 9.1.4 Edició i recalc

- **Vores interiors**: sí que es redimensionen per drag
  (`app/timeline_layers.py:720-737`, `840-854`).
- **Cos d'un tram interior**: mou el bloc sencer i recalcula els **dos veïns**
  (`app/visor_tempo.py:1292-1314`, `tempo_map.mou_tram_sencer`).
- **Franja Editor**: BPM/compàs/N amb `[]` = recalc **fix** i `->` = recalc
  **mòbil**; `x2`/`/2`; agrupació; Ini/Fi (`app/visor_editor.py:398-862`,
  `docs/ESQUEMA_UI.md:366-370`).
- **Candaus BPM/N/compàs**: viuen a l'inspector `DialegTramTempo`
  (`app/dialeg_tram_tempo.py:120-127`, `516-534`) i es validen contra **tot el
  mapa**, veïns inclosos (`app/visor_tempo.py:837-853`). La franja Editor no té
  candaus.
- **Ajusta final WAV**: única operació que força `N` enter a l'últim clip
  (`app/edicio_ui.py:34-55`, `app/visor.py:1527-1554`, §13.9).

#### 9.1.5 Persistència i export

- **`mapa_tempo.csv` es desa a cada edició** (`app/visor_tempo.py:863-866`,
  `app/visor.py:1014-1064`).
- `.acproj` **FORMAT 5** atòmic amb `.bak` (`app/projecte.py:37-40`,
  `347-366`); autosave cada 60 s només si `dirty` (`app/projecte_ui.py:359-398`);
  backups rotatius (`app/projecte.py:396-429`, `557-562`).
- Undo de 10 accions; cada operació de tempo n'apila **una**
  (`app/visor.py:1163-1192`); àudio i model comparteixen desfer
  (`app/visor.py:1194-1219`).
- **Exportar és independent de desar**: `Ctrl+E` (`app/export_ui.py:237-264`)
  genera `mapa_tempo/` amb CSV + MIDI (`app/pipeline_export.py:312-326`).
  `Ctrl+Shift+E` desa i exporta.
- MIDI: SMF tipus 1, PPQ 480, `Set Tempo` + `Time Signature` + markers;
  segons→ticks integrant el BPM (`app/tempo_midi.py:85-196`).

### 9.2 Flux dels sis programes (resum)

| Programa | Flux d'usuari | On viu el mapa | Export |
|---|---|---|---|
| **Song Master** | Obrir → anàlisi crea Bars/Beats/Time Signature → corregir (Shift beats, Halve/Double, Edit bar times, note markers→bars) → export MIDI | Pistes Bars + Time Signature | SMF amb tempo map |
| **Logic** | Triar **Adapt/Keep** → importar → Smart Tempo Editor → hints → **Apply Changes** → Beat Mapping opcional → Apply Region Tempo to Project → export regió MIDI | Tempo track + Signature track | SMF via regió MIDI |
| **Melodyne** | Importar → detecció → **Assign Tempo** (graella a la música) o **Edit Tempo** (música a la graella) → Time Signature Editor → export | Corba de tempo + regions + TS Editor | `Export Tempo Map` (SMF sense notes) |
| **REAPER** | Timebase **Time** → tempo aproximat / Create measure from time selection / markers / SWS / ReaWarp → corregir → Timebase **Beats** → export MIDI embed tempo map | Tempo envelope + markers | SMF amb tempo map |
| **TempoSync** | Upload → detecció MADMOM → preview → export | Al núvol (no editable) | MIDI tempo map + WAV click |
| **Music Charts** | Upload → pipeline (Roformer + Beat This! + warp) → primera passada → arrossegar línies → export `.zip`/`.sng` | Dins el chart | `.zip`/`.sng` (no MIDI) |

### 9.3 Comparació per fases

| Fase | AUTO CHORDS | Ells | Comentari |
|---|---|---|---|
| **Ingesta** | Obrir/drag&drop → projecte + tram 0 | Obrir/upload → anàlisi o pipeline | Tots creen un mapa inicial |
| **Primera proposta** | 3 vies: F7, per trams, per beats; a més guia A–B | Una sola pipeline automàtica (excepte REAPER, que és manual) | Tenim més vies, però menys uniformes |
| **Proposta vs aplicació** | Només Guia A–B demana confirmació; les altres apliquen directe | Logic/Melodyne tenen pas explícit d'«Apply»; Song Master/REAPER corregeixen sobre el resultat; TempoSync no edita | **Divergència UX important** |
| **Correcció manual** | Clips + recalc fix/mòbil + Editor + candaus | Bar/beat lines, tempo points/curve, warp grid, note markers | Nosaltres exigim entendre el recalc; ells manipulen evidència directa |
| **Beats detectats** | Capa de diagnòstic + snap + Talls QM; **no** governen l'Editor | Són la base del mapa (Song Master, ReaWarp, Music Charts) | Contracte §13.4; diferència de filosofia |
| **Compàs X/X** | Camp per tram + `beat_unit` + agrupació; canvi a mig compàs permès | Logic: hints; Melodyne: editor + compassos compensatoris; REAPER: inici de compàs; Music Charts: manual/4/4 | **Som els més rics i permissius** |
| **Restricció `N` enter** | Sí, excepte l'últim | No (llevat Song Master en redistribuir) | Principal fricció amb rubato/compassos parcials |
| **Persistència** | CSV a cada edició + `.acproj` + backups + autosave | Projecte propi / chart / corba / núvol | Nosaltres som més granulars i recuperables |
| **Undo** | Una operació = un Ctrl+Z; àudio+model atòmics | Per acció; sovint sense atomicitat àudio+mapa | **Som més estrictes** |
| **Export** | CSV + MIDI (tempo+TS+markers) independent de desar | MIDI (Song Master/Logic/Melodyne/REAPER), chart (Music Charts), click (TempoSync) | Cobertura bona; Music Charts no exporta MIDI |

### 9.4 Divergències de flux que més pesen

1. **Model-first vs evidence-first.**
   - **Nosaltres**: l'usuari edita **trams** que han de contindre compassos
     sencers; el sistema recalcula BPM/N/compàs.
   - **Ells**: l'usuari edita **beats/markers/corba**; el tempo i el compàs en
     deriven.
   - Això ens fa més **deterministes i exportables**, però més **rígids** en
     rubato i compassos parcials. ReaWarp és el pont natural: beats com a
     evidència editable → trams derivats.

2. **Inconsistència proposta/aplicació.**
   - La Guia A–B és l'únic camí que **proposa i espera confirmació**.
   - «Detecta el tempo per trams» i «Detecta el mapa de tempo (per beats)»
     **apliquen directament** i salten els candaus.
   - En comparació, Logic i Melodyne sempre tenen un «Apply» explícit; Song
     Master i REAPER deixen el resultat a la vista per corregir-lo.
   - Risc UX: dos camins que pareixen «detectar» però un aplica en silenci i
     l'altre no. El log i l'undo ho mitiguen, però no és equivalent.

3. **Dues entrades automàtiques vs una pipeline.**
   - Ells solen tenir **una** acció «analitza i proposa mapa» (Song Master,
     Logic, Melodyne, Music Charts).
   - Nosaltres tenim **tres** (F7, per trams, per beats) amb motors i
     paràmetres diferents. És potent, però l'usuari ha de saber quin triar.

4. **Els beats no són el mapa.**
   - A ReaWarp/Music Charts/Song Master, els beats **són** l'evidència mestra.
   - A nosaltres són una **capa de diagnòstic** que només entra als Talls QM i
     al snap.
   - És coherent amb §13.4, però allunya el nostre flux del seu: no podem
     «arrossegar un beat i que el mapa es refa» com ReaWarp.

5. **Persistència i recuperació.**
   - Nosaltres desam **a cada edició** i tenim autosave/backups/undo atòmic.
   - Ells desen al projecte/chart/núvol; TempoSync ni tan sols té projecte
     editable.
   - **Som més robustos**, però el flux de «desa» és menys explícit per a
     l'usuari (més automàtic).

6. **Export.**
   - Nosaltres exportem **MIDI + CSV** del mapa, independentment de desar.
   - Song Master/Logic/Melodyne/REAPER exporten MIDI; Music Charts exporta
     chart; TempoSync exporta MIDI+click.
   - El nostre flux d'import a DAW ja està documentat (importar primer
     `mapa_tempo.mid`, després la WAV; `README.md:108`).

### 9.5 Troballes de coherència (doc/codi)

1. **Comentari obsolet** a `app/visor_tempo.py:1315-1316`: diu que «les vores no
   s'arrosseguen des de la GUI», però `TempoLayer` sí que les redimensiona
   (`app/timeline_layers.py:720-737`, `840-854`). Mana el codi i
   `docs/ESQUEMA_UI.md:350-351`.
2. **README desfasat** a `README.md:95`: diu que «`+` continua creant compàs +
   secció», però el codi fa que `+` parteix **tempo i estructura**
   (`app/dreceres.py:40-43`, `docs/ESQUEMA_UI.md:223-224`).
3. **Candaus fora de la franja Editor**: viuen a l'inspector del clip
   (`DialegTramTempo`), no a la franja; la franja només té `[]`/`->` de recalc.
   Cal que la documentació d'UI no els confonga.

### 9.6 Oportunitats d'alineació (investigació, sense codi)

1. **Unificar proposta/aplicació**: que «Detecta per trams» i «Detecta per
   beats» tinguen un pas de previsualització (beats + trams proposats +
   confiança) amb «Aplica»/«Cancel·la», com la Guia A–B o com
   Logic/Melodyne. Reduïx la sensació de canvi silenciós i fa el flux més
   comparable.
2. **Una sola entrada «Analitza mapa de tempo»** que interne trie motor
   (QM/DP) i mostre el resultat; les vies actuals quedarien com a opcions
   avançades.
3. **Capa d'evidència de beats editable** (estil ReaWarp) com a pas intermedi:
   l'usuari corregeix beats i el sistema re-deriva trams; no substitueix el
   model, l'alimenta. Encaixaria amb §13.4 si només s'usa en anàlisi/proposta i
   Talls QM.
4. **Confiança de compàs visible** (HMM compacte + `frac4`) perquè les
   propostes diguen «compàs ambigu» en lloc d'inventar.
5. **Tap tempo per regressió** i compensació de playback rate (ara mediana dels
   últims 8, `app/tap_ui.py:92-116`).
6. **Millorar el pas beats→trams** (greedy fusion/PL_LSQ + ancoratge `N`
   enter), que és el punt on el nostre flux automàtic queda més lluny del seu.
7. **Documentar el flux d'import a DAW** per a cada programa (ja hi ha la nota
   de REAPER); ajuda a comparar i a reduir errors de timebase.

### 9.7 Conclusió de flux

El nostre flux és **més automàtic en la persistència i més estricte en la
validació**, però **menys uniforme en la creació**: tres vies automàtiques amb
comportaments diferents (una proposa, dos apliquen en silenci) i una edició que
exigix entendre el recalc fix/mòbil. Els programes externs són més **directes i
evidents** (evidència→mapa), però més **fràgils** pel que fa a determinisme,
candaus i exportació.

La comparació no diu que hàgem de canviar el model: diu que **el punt més
millorable és el flux de proposta/aplicació i el pas de beats a trams**, no el
motor de recalc.

---

## 10. Fonts i flux extern detallat

> **Data de consulta:** 2026-11-26. Les URLs poden canviar; per als algorismes
> mana el codi dels repos clonats. Les referències `fitxer:línia` dels repos
> externs són orientatives.

### 10.1 Song Master Pro — flux pas a pas

1. `File > Open` l'àudio; l'app analitza i crea les pistes **Bars**, **Beats** i
   **Time Signature**.
2. Revisa el compàs a la **Time Signature Track** (`Alt+T` per mostrar/amagar).
3. Corregeix la graella amb la **Bar menu**: `Shift Beats Left/Right`,
   `Halve/Double BPM`, `Modify bars in loop region…`, `Edit bar times`
   (`Shift+drag` una línia, `drag` totes, `Ctrl+Alt+drag` només les de la dreta).
4. Per rubato o errors grossos: **Notes Track** → `N` als inicis de compàs →
   `Right-click > Convert selected markers to bars`.
5. Exporta des de **Pitches** (Pro): `Add Meta Data > Meta Options…` → marca
   **Tempo Map** → `Save MIDI` o `Drag MIDI`.
6. Importa **primer** el tempo map al DAW; alguns DAWs només l'adopten en un
   projecte nou.

**On viu:** pistes Bars + Time Signature, dins `.smsong`.
**Export:** SMF amb tempo map (i notes/metadata si vols).

Fonts:
- https://docs.aurallysound.com/docs/tracks/bar-track
- https://docs.aurallysound.com/docs/tracks/time-signature-track
- https://docs.aurallysound.com/docs/song-master-pro/pitch
- https://docs.aurallysound.com/docs/basics/File%20Management
- https://docs.aurallysound.com/docs/release-notes/release_notes_5.2
- https://docs.aurallysound.com/blog/version%202.0
- https://docs.aurallysound.com/docs/song-master-pro/exporting-songs

### 10.2 Logic Pro — Smart Tempo + Beat Mapping

1. Tria **Project Tempo mode**: **Adapt** (el projecte seguix el fitxer) o
   **Keep** (el projecte mana).
2. Importa l'àudio; amb Smart Tempo actiu, la regió s'adapta o el projecte
   s'adapta segons el mode.
3. Obri el **Smart Tempo Editor** (`Right-click` a la regió > `Tempo >
   Show/Hide Smart Tempo Editor`).
4. **Hint mode**: afig **downbeat hints**, **beat hints** i **time signature
   hints** (o `D`/`T` durant el preview).
5. `Apply Changes` per reanalitzar; els hints només actuen després d'una nova
   anàlisi.
6. Si cal, **Beat Marker mode** per moure/escalar marcadors; `Lock Range` per
   protegir un tram verificat.
7. `Edit > Apply Region Tempo to Project Tempo` per transferir el mapa al
   projecte.
8. Alternativa: **Beat Mapping track** amb `Beats from Region` o arrossegant
   línies de compàs als transitoris.

**On viu:** Tempo track + Signature track; l'anàlisi Smart Tempo es desa dins
el fitxer d'àudio.
**Export:** regió MIDI (`File > Export > Selection as MIDI File`); alguns DAWs
requereixen obrir el SMF en un projecte nou.

Fonts:
- https://support.apple.com/en-us/102165
- https://support.apple.com/guide/logicpro/choose-the-project-tempo-mode-lgcpca199cf6/mac
- https://support.apple.com/guide/logicpro/work-in-the-smart-tempo-editor-lgcp2a428fed/mac
- https://support.apple.com/guide/logicpro/improve-the-tempo-analysis-using-hints-lgcpb99c36d7/mac
- https://support.apple.com/guide/logicpro/choose-the-smart-tempo-setting-lgcpb7abb9cc/mac
- https://support.apple.com/guide/logicpro/smart-tempo-overview-lgcp9281e70c/mac
- https://support.apple.com/guide/logicpro/correct-tempo-analysis-results-beat-markers-lgcp644481aa/mac
- https://support.apple.com/guide/logicpro/automatic-beat-mapping-lgcp85d272f0/mac
- https://support.apple.com/guide/logicpro/export-midi-regions-lgcp77376cad/mac
- https://support.apple.com/guide/logicpro/standard-midi-files-lgcpdf6a3851/mac
- https://www.soundonsound.com/techniques/logic-pro-using-smart-tempo
- https://logicpro.skydocu.com/en/make-global-changes-to-a-project/work-with-beat-mapping/beat-mapping-overview/
- https://logicpro.skydocu.com/en/make-global-changes-to-a-project/work-with-beat-mapping/automatic-beat-mapping/

### 10.3 Melodyne 5 — Tempo Editor

1. Importa l'àudio al **standalone**; Melodyne detecta tempo i compàs.
2. Obri el **Tempo Editor**: `Options > Show Tempo Editor > Assign Tempo`.
3. Comprova el compàs i que el «1» caiga a l'inici.
4. **Assign Tempo** (graella a la música): mou la corba/graella, Wave Tool,
   inserir/eliminar beats, regions de tempo; **les notes no es mouen**.
5. **Edit Tempo** (música a la graella): dona forma a la corba; les notes
   s'adapten.
6. **Time Signature Editor**: canviar/inserir/moure compassos; compassos
   compensatoris automàtics.
7. Exporta `File > Export > Format: Tempo Map` (SMF sense notes) o `MIDI`.

**On viu:** corba de tempo + tempo regions + Time Signature Editor.
**Export:** `Tempo Map` (SMF només tempo) o `MIDI` (notes + tempo; també
`.tempo.mid`).

Fonts:
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_TempoDetectionIntro_2?env=standAlone
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_TempoEditorDefinition?env=standAlone
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_TempoEditorEditing_2?env=standAlone
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_TempoEditingSignature?env=standAlone
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_ExportMIDI_standalone?env=standAlone
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_WorkingWithARA?env=dawsWithAra
- https://helpcenter.celemony.com/M5/doc/melodyneStudio5/en/M5tour_AudioAlgorithms?env=standAlone

### 10.4 REAPER — tempo map manual o amb extensions

1. Insereix l'àudio.
2. `File > Project settings` (`Alt+Enter`): **Timebase for
   items/envelopes/markers = Time** per mapar sense moure l'àudio.
3. Fixa un tempo aproximat o fes una time selection d'1 compàs i
   `Right-click > Create measure from time selection (detect tempo)`.
4. Marca compassos/beats amb `M` o amb les accions SWS/BR.
5. Converteix a tempo markers: `SWS/BR: Convert project markers to tempo
   markers`, `Create measure from time selection` per tram, o **ReaWarp**
   (`Analyze beats` → corregeix markers `RW` → `Tempo map`).
6. Corregeix amb drag de markers, SWS warp grid o les accions de ReaWarp.
7. Torna el timebase a **Beats** per treballar amb MIDI/graella musical.
8. `File > Export project MIDI` amb **Embed tempo map**.

**On viu:** tempo envelope + tempo/time-signature markers del master.
**Export:** SMF amb tempo map; els canvis graduals es discretitzen a «square».

Fonts:
- https://dlx.reaper.fm/userguide/ReaperUserGuide781c.pdf
- https://www.reaper.fm/userguide/ReaperUserGuide742l.pdf
- http://dl.reaper.fm/userguide/ReaperUserGuide470C.pdf
- https://www.reaper.fm/guides/REAPER%20Quick%20Start.pdf
- https://www.soundonsound.com/techniques/tempo-mapping
- https://web.archive.org/web/20240917120251/https://wiki.cockos.com/wiki/index.php/Tempo_mapping_with_SWS
- https://web.archive.org/web/20240917132351/https://wiki.cockos.com/wiki/index.php/Warp_grid_with_SWS
- https://web.archive.org/web/20240914065427/https://wiki.cockos.com/wiki/index.php/Tempo_manipulation_with_SWS
- https://reaper.blog/2021/06/export-midi
- https://midimusic.github.io/tech/midispec.html
- https://github.com/gabrielschuck/reawarp
- https://github.com/b451c/ReaBeat
- https://b451c.github.io/ReaBeat/guide.html
- https://github.com/reaper-oss/sws

### 10.5 TempoSync (`temposync.site`)

1. `Upload` MP3/WAV/FLAC/M4A/OGG (≤25 MB).
2. Detecció automàtica de beats amb **MADMOM**.
3. Preview: BPM, timestamps de cada beat, corba de tempo i metrònom.
4. Ajust opcional del **tempo multiplier**.
5. Export: **WAV click** (sol o amb música) i **MIDI tempo map**.
6. Importa el MIDI al DAW (a REAPER, marca la casella d'importar el tempo map).

**On viu:** al núvol; l'àudio s'esborra després.
**Export:** MIDI tempo map + WAV click; **no** hi ha editor manual de beats ni
projecte editable.

Fonts:
- https://www.temposync.site/
- https://www.temposync.site/live-recording-tempo-map
- https://www.temposync.site/tempo-mapping/reaper
- https://github.com/CPJKU/madmom

### 10.6 Music Charts Tools — Tempo Mapper

1. Obri `https://cloneherocharts.vercel.app/tempo`.
2. Tria un àudio (mp3/ogg/opus/wav/flac…) o un chart existent
   (`.sng`/`.zip`/carpeta).
3. La primera execució baixa **~515 MB** de models i necessita **WebGPU**.
4. Pipeline: **BS-Roformer** separa bateria → **Beat This!** detecta
   beats/downbeats → postprocés **KS-WARP/REACH** → editor.
5. Reprodueix, comprova i **arrossega beat/bar lines** per corregir.
6. Exporta **`.zip`/`.sng`** (chart + àudio + artwork). No exporta MIDI.

**On viu:** dins el chart (editor al navegador).
**Límit:** 4/4 amb drift sol funcionar; metre irregular/canvis a mà.

Fonts:
- https://cloneherocharts.vercel.app/tempo
- https://cloneherocharts.vercel.app/chart
- https://cloneherocharts.vercel.app/why
- https://musiccharts.tools/chart
- https://musiccharts.tools/storage
- https://github.com/elicwhite/spotify-clonehero

### 10.7 Repos de codi obert: llicències i camins clau

| Repo | Llicència | Camins clau |
|---|---|---|
| `gabrielschuck/reawarp` | **GPL-3.0-or-later** | `reawarp.lua` (`used_beats`, ancoratge `N`, `shift half beat`, double/halve), `backend/reawarp_beat_this.py`, `tests/` |
| `b451c/ReaBeat` | **MIT** | `src/BeatInterpolator.cpp`, `DownbeatCleaner.cpp`, `TimeSigDetector.cpp`, `TempoEstimator.cpp`, `OnsetRefinement.cpp`, `ReaperActions.cpp` |
| `CPJKU/madmom` (codi) | **BSD-2-Clause** | `madmom/features/tempo.py`, `beats.py`, `downbeats.py`, `beats_hmm.py`, `audio/comb_filters.pyx`, `evaluation/beats.py` |
| `CPJKU/madmom` (models) | **CC BY-NC-SA 4.0** | No bundlejar; pickles |
| `CPJKU/beat_this` | **MIT** (codi i pesos publicats) | `beat_this/model/postprocessor.py`, `inference.py` |
| `elicwhite/spotify-clonehero` | **Sense llicència** | `packages/core/src/tempo-map/` (`converter.ts`, `ks-warp.ts`, `tap-tempo.ts`, `meter-confidence.ts`, `swap-synctrack.ts`) |
| `reaper-oss/sws` | **GPL** | Accions de tempo/warp grid (pendent d'analitzar) |

> Els pesos de Beat This! figuren com a MIT al repo original, però ReaBeat
> documenta el model com a CC BY-NC-SA 4.0. Cal verificar-ho abans d'incorporar
> cap model.

---

## 11. Detall de les idees P2/P3

### 11.1 Alineació global a atacs (ReaWarp)

**Problema:** els detectors (QM, Beat This!, MADMOM) solen arribar 10–40 ms
tard o aviat; el biaix és sistemàtic, no aleatori.

**Algorisme (clean-room):**
1. Calcula un perfil d'atac (`rise`) a partir de l'envolupant d'onsets.
2. Per a cada beat, busca el pic d'atac més proper dins ±50 ms.
3. Offset = mediana de tots els desfasaments (o mediana de 9 offsets locals).
4. Aplica l'offset global; opcionalment, snap fi a ±12 ms si el pic supera
   `0.8×` la mitjana local.
5. Si el millor offset no supera `1.3×` la mitjana, deixa l'offset a 0.

**On encaixa:** `app/tempo.py` (etapa prèvia a la segmentació). Ja tenim
`_envolupant_onsets` i `refina_inici_atac`; falta aplicar-ho com a **offset
global** abans de `beats_a_trams`.

**Risc:** baix; és anàlisi/proposta.

### 11.2 BPM «landed ms» (Music Charts)

**Problema:** en moure un marker i quantitzar el BPM, el residu d'arrodoniment
del tram anterior es propaga al següent si es calcula des de la ms demanada.

**Algorisme:**
```
beats_before = (tick_cur - tick_prev) / resolution
bpm_prev = quantitza(beats_before / ((ms_demanada - ms_prev) / 60000))
ms_landed = ms_prev + beats_before / bpm_prev * 60000
bpm_cur = (ms_next - ms_landed) / 60000 / beats_after
```
El punt clau és derivar el tram següent de `ms_landed`, no de `ms_demanada`.

**On encaixa:** `app/mapa_tempo.py:569` (`quantitza_bpm`) i els camins
d'edició de fronteres/BPM. Ja quantitzem el BPM; falta fer-ho en el moment de
l'edició i usar la ms «landed».

**Risc:** baix; evita acumulació d'error en edicions encadenades.

### 11.3 Shift half beat (ReaWarp)

**Problema:** el detector marca els contratemps com si foren temps; el tram
sencer queda desplaçat mig beat.

**Algorisme:**
1. Mira les vores d'un tram (finestra ±3 beats) i detecta salts de 1,5 o 0,5
   beats.
2. Cost d'un salt `delta`:
   `off(v) = |v - round(v)| + 0.1·(round(v)-1)`; `cost = off((t[x]-t[x-1]+delta)/P) + off((t[z+1]-t[z]-delta)/P)`.
3. Accepta si el guany respecte de `delta=0` és `>= 0.25`.
4. Mou cada beat del tram **mig interval local** (no un valor global).
5. Si la separació resultant és `>= 1.75·P`, inserix els beats que falten.
6. Conserva la numeració de compassos del segment més llarg dels tres
   (abans, tram, després).

**On encaixa:** anàlisi/proposta, amb una llista de beats. No dins del recalc
manual.

**Risc:** mitjà-alt; requereix evidència de beats fiable.

### 11.4 Double/halve reversible (ReaWarp)

**Problema:** canviar el tempo a meitat/doble és una operació freqüent, però
destructiva si no es poden recuperar els beats descartats.

**Algorisme:**
- **Double:** conserva cada beat antic; entre dos beats, si hi ha un beat real
  guardat a `alt` dins del 25–75% de l'interval, l'usa; si no, posa el punt
  mig.
- **Halve:** conserva els índexs en fase amb el downbeat (`(j-d)%2==0`) i
  guarda els altres a `alt`.
- No halvis si el gap de downbeats és senar en 3/4 (crearia compassos d'1,5
  beats).
- En warp, «double» de la graella equival a «halve» de la durada de la cançó.

**On encaixa:** anàlisi/proposta; `alt` és una llista auxiliar de beats, no un
camp del model.

**Risc:** mitjà; cal una capa d'evidència per guardar `alt`.

---

## 12. Mapa d'implementació

### 12.1 On encaixa cada peça al codi

| Peça | Mòdul | Naturalesa |
|---|---|---|
| Segmentació adaptativa (greedy/PL_LSQ) | `app/tempo.py` (+ mòdul pur si cal) | numpy/stdlib; anàlisi |
| Ancoratge `N` enter | `app/tempo.py` / `app/tempo_map.py` | stdlib |
| Neteja/interpolació de beats | `app/tempo.py`, `app/beats.py` | numpy |
| Confiança de compàs (`frac4` + HMM) | `app/beats.py` | numpy/stdlib |
| Tap tempo per regressió | `app/tap_ui.py` | stdlib |
| Comb filter ressonant | `app/tempo.py` | numpy |
| Mètriques d'avaluació | `tests/` | stdlib |
| Previsualització/aplicació unificada | `app/main.py`, `app/analisi_ui.py`, `app/marcadors_ui.py` | UI |
| BPM «landed ms» | `app/mapa_tempo.py` | stdlib |
| Alineació global a atacs | `app/tempo.py` | numpy |
| Shift half beat / double-halve | anàlisi/proposta + llista de beats | numpy |

**Regla d'or:** les idees basades en beats viuen al **camí d'anàlisi/proposta**
o als **Talls QM**. Mai dins de `recalcula_tram` ni de l'Editor (§13.4). I
qualsevol segmentació ha de passar per «beats → compassos sencers» abans
d'entrar al model (`N` enter excepte l'últim).

### 12.2 Ordre recomanat

1. **P0.1 + P0.2 + P0.3** junts: segmentació adaptativa, ancoratge `N` i neteja
   de beats. És el canvi amb més impacte i no toca el model.
2. **P1.4** abans o alhora: mètriques objectives per validar la millora.
3. **P0.4** després: unificar proposta/aplicació perquè el flux siga coherent.
4. **P1.2 + P1.1**: TAP per regressió i confiança de compàs.
5. **P1.3 + P1.5 + P2**: comb ressonant, alineació a atacs, chunking, landed ms,
   shift half beat i double/halve.

### 12.3 Tres lliçons de fons

1. **Evidència vs model.** No cal convertir els beats en el model; cal millorar
   l'evidència que alimenta les propostes. El model de trams amb `N` enter es
   manté.
2. **Proposta vs aplicació.** Una detecció ha de poder previsualitzar-se i
   rebutjar-se. La Guia A–B ja ho fa; les altres dos vies automàtiques haurien
   de convergir-hi.
3. **Segmentació minimalista.** Pocs trams, fronteres en beat/compàs enter i
   residu controlat és millor que blocs fixos o mediana local: menys deriva,
   menys feina manual i millor export.

---

## 13. Estat del document

- **Cobert:** flux de creació de cada programa, comparativa de models i
  creació, com crea AUTO CHORDS el mapa, inventari de codi obert i llicències,
  idees P0–P3, què no portar, contracte §13, conclusions, flux d'usuari
  comparat, fonts i flux extern detallat, mapa d'implementació.
- **Naturalesa:** document de recerca. No és contracte; mana el codi
  (`app/`, `tests/`) i `docs/REGLES_DE_LA_APP.md`.
- **Pendent si es vol aprofundir:** detall intern exhaustiu de cada repo
  (mides d'estat, tots els paràmetres), SWS tempo actions i una prova pilot
  aïllada de PL_LSQ/greedy fusion amb beats QM reals.
