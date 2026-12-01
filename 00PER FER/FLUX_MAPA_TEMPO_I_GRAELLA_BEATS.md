# Flux acordat per obtenir el mapa de tempo i la graella de beats

## 1. Propòsit i visió general

Fins ara es demanava al detector que passés directament de l’àudio cru al mapa
de compassos (`mapa_tempo.csv`). Aquest enfocament falla quan:

- el detector perd un beat en un *fill*, parada o silenci i queda desfasat la
  resta de la cançó;
- hi ha canvis de compàs (`4/4 → 7/4`, `4/4 → 6/8` o un compàs pont de `2/4`)
  que cap detector pot inferir amb fiabilitat;
- l’entrada té silenci d’estudi, anacrusi o una introducció llarga i el
  «Temps 1» real queda desplaçat.

La solució acordada és situar una **capa intermèdia visual i editable —la
Graella de Beats—** entre l’àudio i el mapa de tempo final:

1. **El detector d’àudio** proposa on són els polsos (beats i onsets).
2. **L’usuari** (que és qui coneix la veritat musical) governa la graella de
   beats: marca `inici_analisi` i `final_analisi`, corregeix beats erronis
   (amb arrossegament de cua / *ripple*, afegint o eliminant beats) i indica
   sobre quin beat exacte canvia el compàs `x/x`.
3. **El constructor del mapa (v2)** fa la matemàtica: llegeix la graella de
   beats ja corregida i les referències de l’usuari, normalitza el prefix
   `0–inici_analisi` a `N` enter, agrupa els compassos, decideix si el BPM és
   constant o variable i proposa el mapa de tempo.

> **Regla d’or del flux (pipeline desacoblat en 3 etapes):**
> `Àudio` ──(detecció)──▶ `Graella de Beats` ──(edició usuari + inici/final + canvis x/x)──▶ `Constructor de Mapa v2` ──(proposta i revisió)──▶ `Mapa de Tempo (BPM/compàs)`.
>
> El constructor del mapa **no torna a executar el detector d’àudio** quan
> genera la proposta: llegeix sempre els beats vigents de la graella (incloses
> les correccions manuals de l’usuari).

---

## 2. Principis invariants

- **La WAV original no es toca.**
- **El compàs 1 continua sent sempre al segon 0** (regla d’or #8 intacta): no
  es renumera l’origen del mapa ni existeixen compassos negatius al model.
- **`inici_analisi` NO és sempre el compàs 1**: marca el **temps 1 del compàs
  `x`** (on `x` pot ser 1, 2, 3, 45…), després d’un silenci, anacrusi o
  introducció.
- **L’usuari marca `inici_analisi` en un punt i l’app recalcula després per
  `N` enter** (excepte si és l’únic o l’últim clip) prenent com a base les
  referències que l’usuari ja ha posat.
- **Regla d’`N` enter vs `N` fraccionari a l’únic o últim tram (§13.4):**
  - **Tot tram que tingui un altre tram a la seva dreta (tram interior o
    prefix)** ha de tenir obligatòriament **`N` enter (`N ≥ 1`)**. *Per què?*
    Perquè la seva frontera final és l’inici (Temps 1) del tram musical
    següent; si no tingués un nombre enter de compassos, el tram següent
    arrencaria a meitat de compàs i tota la graella musical quedaria trencada.
  - **Si el tram és l’únic del mapa (`[0, durada]`) o és l’últim tram
    (`[ini, durada]`)**, **`N` pot ser fraccionari**. *Per què?* Perquè la seva
    frontera final no és un canvi musical, sinó el **final físic del fitxer
    WAV (`durada`)**, i una gravació real gairebé mai s’acaba exactament en una
    línia de compàs (té *fade-out*, ressonància final o silenci). Com que els
    clips han de cobrir exactament `[0, durada]` sense retallar la WAV, si
    obliguéssim l’únic o l’últim tram a tenir `N` enter s’hauria de deformar el
    BPM real per estirar o encongir la graella fins al final del fitxer, cosa
    que desquadraria tots els beats respecte de l’àudio. Deixant `N`
    fraccionari a l’únic/últim tram, el **BPM real queda intacte** i el fitxer
    d’àudio no es toca.
- **L’app no infereix mai el compàs `x/x`**: el compàs inicial i els canvis de
  compàs els indica l’usuari.
- **L’app no inventa beats** si el detector falla.
- **L’app proposa; l’usuari revisa i aplica** amb un sol desfer (`Ctrl+Z`).
- **Els beats editats a mà no es perden**: una nova detecció d’àudio no
  sobreescriu mai els beats manuals sense confirmació explícita.

---

## 3. Les tres graelles i el snap

L’app treballa amb tres tipus de graella clarament diferenciats i un **snap**
independent de la graella visible:

1. **Graella `hh:mm:ss` (Temps absolut)**
   - Sempre disponible des del moment d’obrir l’àudio.
   - Serveix per orientar-se en segons i situar referències inicials.

2. **Graella de `Beats` (Polsos detectats / editables)**
   - Mostra els beats (i opcionalment onsets) sobre l’ona.
   - És una **capa de treball interactiva**: permet seleccionar beats,
     moure’ls amb cua (*ripple*), afegir-ne, eliminar-ne i marcar-hi a sobre
     `inici_analisi` i els canvis de compàs `x/x`.
   - Determina i mostra els **Temps 1 (downbeats)** de manera determinista
     comptant els beats segons el compàs de l’usuari a partir d’`inici_analisi`
     i de cada canvi `x/x`.

3. **Graella de `BPM / compàs` (Mapa de tempo)**
   - Mostra la graella musical resultant del mapa de tempo vigent o proposat
     (`compàs.beat`, amb el compàs 1 al segon 0).
   - Serveix per revisar el mapa amb el metrònom, editar clips i exportar.

**Snap independent:** l’usuari pot encaixar a *Temps*, *Onsets*, *Beats* o
*Compàs*.

---

## 4. Flux de treball complet pas a pas

### Pas 1 — Obrir l’àudio
- **Usuari:** obre l’àudio (`Ctrl+O` o drag & drop).
- **App:** crea/obre el projecte i mostra el visor amb la graella **`hh:mm:ss`**.

### Pas 2 — Referències inicials (compàs i BPM opcional)
- **Usuari:**
  - Indica el **compàs inicial** (per defecte `4/4`).
  - Opcionalment, dona un **BPM orientatiu** (escrivint-lo o amb **TAP**).
- **App:**
  - Guarda el compàs inicial i el BPM com a referències del projecte.
  - Si l’usuari no sap el BPM, no és obligatori: l’app el detectarà i el
    proposarà perquè l’usuari el pugui validar o corregir.

### Pas 3 — Detecció inicial i càrrega de la Graella de Beats
- **App:**
  - Analitza beats, downbeats i onsets.
  - Carrega i activa la **Graella de Beats** sobre l’ona.
  - Si ja existien marcadors `inici_analisi` i `final_analisi`, la detecció es
    fa dins d’eixe rang; si encara no n’hi ha, fa una passada inicial sobre el
    WAV com a guia visual.

### Pas 4 — Marcar `inici_analisi` i `final_analisi`
- **Usuari:**
  - Amb l’ona i la graella de beats/onsets visibles, marca:
    - **`inici_analisi`**: el punt on comença el temps fort (Temps 1 del compàs
      `x`) a partir del qual vol analitzar (després de silenci, anacrusi o
      introducció). No cal que caigui sobre una línia de compàs prèvia: l’app
      el normalitzarà després a `N` enter.
    - **`final_analisi`**: on acaba la música a analitzar (abans de la cua o
      aplaudiments).
- **Recomanació de flux (re-detecció neta opcional):**
  - Si la cançó tenia una introducció llarga sense pols o aplaudiments que
    han embrutat la passada preliminar, un cop posats `inici_analisi` i
    `final_analisi` l’app pot re-detectar els beats **només entre
    `inici_analisi` i `final_analisi`** abans que l’usuari comenci a editar-los
    manualment.

### Pas 5 — Numeració determinista dels «Temps 1» sobre la Graella de Beats
- **App:**
  - En comptes de fiar-se dels downbeats automàtics de QM (que fallen fora del
    `4/4` o es desfasen), la Graella de Beats pren el beat d’`inici_analisi`
    com a **Temps 1** i compta els beats segons el compàs vigent (p. ex. en
    `4/4`: **`1`**`- 2 - 3 - 4 |` **`1`**`- 2 - 3 - 4...`), destacant
    visualment cada Temps 1.
  - Així l’usuari veu a l’instant si, a meitat de cançó, els Temps 1 deixen de
    caure sobre el cop fort de l’ona (perquè el detector s’ha deixat un beat,
    n’ha afegit un de més, o hi ha hagut un canvi de compàs).

### Pas 6 — Editar els beats i corregir desfasaments (*Ripple Edit*)
- **Usuari:** si els beats detectats tenen errors, els corregeix directament
  sobre la Graella de Beats:
  1. **Arrossegar un beat amb moviment de cua (*ripple*):**
     - Selecciona un beat `C` i l’arrossega endavant o endarrere un delta `δ`.
     - **Tots els beats a la dreta de `C` (`D, E...`) es mouen exactament el
       mateix delta `δ`**, mantenint intacta la relació i les distàncies que
       tenien entre ells:

     ```text
     Abans:      A --- B --- C --- D --- E
     Mou C +δ:   A --- B ------- C' --- D' --- E'
     ```

     - `C'–D' = C–D` i `D'–E' = D–E`.
     - Només canvia la distància entre el beat anterior i el seleccionat
       (`B–C` passa a ser `B–C'`).
     - *Casos d’ús immediats:*
       - Si es mou el primer beat (`inici_analisi`), tota la graella de la
         cançó es posa en fase amb l’ona en un sol gest.
       - Si el detector s’ha desfasat a meitat de cançó després d’una parada o
         *fill*, arrossegar el primer beat després de la parada posa en fase
         tota la resta de la cançó de cop.
  2. **Afegir o eliminar un beat puntual:**
     - Si el detector s’ha menjat un cop o n’ha posat un de doble, l’usuari
       afegeix o elimina el beat i el recompte de Temps 1 es reencaixa sol.
  3. **Encaixar (*snap*) i desfer (`Ctrl+Z`):**
     - Cada edició de beats és una operació amb `Ctrl+Z`/`Ctrl+Y` i es desa al
       projecte com a graella editada.

### Pas 7 — Ensenyar a l’app on canvia el compàs (`x/x`) sobre la Graella de Beats
- **Usuari:**
  - Quan la cançó canvia de compàs (p. ex. de `4/4` a `7/4`, `6/8` o un compàs
    pont de `2/4`), selecciona el beat exacte on entra el nou compàs i indica
    **«Canvia el compàs aquí → `x/x`»**.
- **App:**
  - Ancora el canvi de compàs **a aquell beat** (si més tard es fa un *ripple*
    d’un beat anterior, el canvi de compàs es mou amb el seu beat i no perd
    l’alineació).
  - A partir d’aquell beat, la Graella de Beats passa a comptar els Temps 1 amb
    el nou compàs (`1..7` per a `7/4`, etc.).
  - Si entre l’inici d’una regió i el següent canvi de compàs el nombre de
    beats no completa un nombre enter de compassos (p. ex. 18 beats en `4/4` =
    4 compassos + 2 beats), la graella ho evidencia visualment perquè l’usuari
    vegi si falta un beat o si hi ha un compàs pont de `2/4`.

### Pas 8 — Normalització d’`inici_analisi` i construcció de la proposta de mapa
- **App (sense tornar a detectar l’àudio):**
  1. **Normalització del prefix `0–inici_analisi`:**
     - Parteix al punt d’`inici_analisi` i conserva el prefix existent.
     - Recalcula el prefix a **`N` enter** (excepte si fos l’únic o l’últim
       clip) en base a les referències de l’usuari (compàs inicial, BPM/TAP i
       mapa previ).
     - `inici_analisi` queda convertit en frontera exacta de compàs: el
       **temps 1 del compàs `x`** (`x = N_prefix + 1`), mantenint el compàs 1
       al segon 0.
     - Si amb les referències actuals és matemàticament impossible obtenir `N`
       enter dins dels límits de BPM (30–350), l’app avisa clarament en lloc
       d’inventar valors.
  2. **Construcció del cos del mapa (`inici_analisi`–`final_analisi`):**
     - Pren els **beats vigents de la Graella de Beats** (amb totes les
       edicions i *ripples* de l’usuari) i les **regions de compàs `x/x`**
       marcades sobre els beats.
     - Si un sol BPM per regió explica els beats dins la tolerància (`p95`),
       genera un tram de **BPM constant**.
     - Si hi ha deriva real de tempo o un salt de fase (com un *ripple*
       intermedi per una cesura o ritardando), divideix en **trams de BPM
       variable** sempre sobre línies de compàs i amb `N` enter.
  3. **Tram únic o últim tram (`final_analisi`–`durada` o `[0, durada]`):**
     - Si el mapa té un sol tram o arribem a l’últim tram que tanca fins a
       `durada`, el seu **`N` pot quedar fraccionari** (§13.4). Així es
       conserva exactament el BPM real de la música sense haver de retallar ni
       allargar la WAV i sense deformar la graella perquè encaixi amb el final
       físic del fitxer.

### Pas 9 — Previsualització i aplicació
- **App:**
  - Mostra la **proposta de mapa** (trams, BPM, compàs `x` d’`inici_analisi`,
    nombre de compassos `N` i avisos si n’hi ha) abans de consolidar-la.
- **Usuari:**
  - Escolta i revisa la proposta.
  - Prem **Aplica** (que consolida el mapa i passa a la graella `BPM/compàs` en
    una sola operació de `Ctrl+Z`) o **Cancel·la** (que deixa el mapa anterior
    intacte i permet seguir retocant la graella de beats).

### Pas 10 — Revisió musical final i exportació
- **Usuari:**
  - Escolta amb el metrònom sobre la graella `BPM/compàs`.
  - Si vol afinar algun tram, té totes les eines d’edició del carril de tempo
    (`+1`/`−1` compassos, `×2`/`÷2`, recalc fix/mòbil, rubato).
  - Desa (`Ctrl+S`) i exporta (`Ctrl+E`).

---

## 5. Resum de responsabilitats

| Què decideix l’usuari | Què fa l’app automàticament | Què NO ha de fer mai l’app |
|---|---|---|
| Compàs inicial (`4/4`, `3/4`, `6/8`…) | Detectar beats i onsets i pintar la Graella de Beats | Inferir o canviar `x/x` pel seu compte |
| BPM orientatiu opcional o TAP | Comptar i destacar els Temps 1 a partir d’`inici_analisi` i dels canvis `x/x` | Renumerar el compàs 1 fora del segon 0 |
| Punt d’`inici_analisi` i `final_analisi` | Moure en bloc tots els beats de la dreta (*ripple*) quan l’usuari arrossega un beat | Tornar a detectar l’àudio i esborrar els beats editats quan construeix el mapa |
| Corregir beats erronis (*ripple*, afegir, eliminar) | Normalitzar `0–inici_analisi` a `N` enter (excepte únic/últim) amb les referències | Modificar la durada de la WAV per fer quadrar un mapa |
| Sobre quin beat canvia el compàs `x/x` | Construir la proposta de mapa (BPM constant o variable) a partir dels beats editats | Inventar beats quan el detector no troba pols |
| Revisar la proposta i aplicar-la | Garantir `N` enter a tots els trams interiors i un sol `Ctrl+Z` en aplicar | Aplicar canvis destructius sense desfer |

---

## 6. Estat actual i blocs pendents d’implementar

### Ja disponible a l’app
- Regle `hh:mm:ss` i graella `BPM/compàs`.
- Marcadors `inici_analisi` i `final_analisi`, i detecció de beats acotada al
  rang dels marcadors.
- Normalització del prefix `0–inici_analisi` amb recalc normal (`N` enter) i
  preservació del lead-in.
- Motor v2 amb suport de regions de compàs de l’usuari i priorització del BPM
  de referència.

### Blocs nous a implementar per completar aquest flux
1. **Bloc 1 — Mode de Graella de Beats i Temps 1 deterministes:**
   - Selector clar de les 3 graelles (`hh:mm:ss` · `Beats` · `BPM/compàs`).
   - Càlcul visual dels Temps 1 sobre la graella de beats comptant des
     d’`inici_analisi` i des dels canvis de compàs `x/x`.
2. **Bloc 2 — Edició interactiva de beats amb moviment de cua (*Ripple*):**
   - Seleccionar un beat i arrossegar-lo desplaçant tots els beats de la seva
     dreta el mateix `±δ` (`C'–D' = C–D`).
   - Afegir i eliminar un beat individual, amb `Ctrl+Z`/`Ctrl+Y` i persistència
     al projecte.
3. **Bloc 3 — Canvis de compàs `x/x` ancorats a beats:**
   - Acció sobre qualsevol beat de la graella («Canvia el compàs aquí…») que
     ancora el nou compàs `x/x` a aquell beat i actualitza el recompte de
     compassos de la graella de beats.
4. **Bloc 4 — Constructor de proposta des de la Graella de Beats + Preview:**
   - Alimentar `mapa_tempo_v2` directament amb els beats vigents (editats) i
     les marques `x/x` de la graella, sense re-executar el detector d’àudio.
   - Previsualització de la proposta abans d’aplicar-la amb un sol desfer.

---

## 7. Estat d'implementació (2026-12-01)

Implementat en el codi:

- **Edita beats** a la barra **Treball**.
- Drag d'un beat amb **moviment de cua** (*ripple*): la cua conserva les
  distàncies i només canvia l'interval anterior.
- Afegir/eliminar beats, undo/refer i persistència de la graella manual.
- Menú contextual del beat: moure, afegir, eliminar, canviar el compàs `x/x`
  o obrir una frontera de compàs.
- **Temps 1 deterministes** des d'`inici_analisi` i els canvis de compàs.
- El constructor del mapa rep la graella vigent i no torna a detectar àudio
  damunt de les edicions de l'usuari.
- Selector de vista de **tres graelles** (`hh:mm:ss`, `Beats`, `BPM·compàs`);
  el mode Beats activa l'eina i el snap.
- **Previsualització visual** de la proposta: el timeline i la pista de
  BPM/compàs es pinten temporalment amb el mapa proposat; en cancel·lar es
  restaura la vista i el model queda intacte.
- Resum de confirmació (trams, BPM, rang) abans d'aplicar.
- Tests de ripple, intervals, undo, Temps 1, mapa amb beats fixos i preview.

Pendent:

- Proves amb el corpus real de canvis de compàs i tempo variable.

