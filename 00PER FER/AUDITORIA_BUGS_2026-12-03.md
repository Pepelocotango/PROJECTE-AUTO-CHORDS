# Auditoria de bugs i incoherències — 2026-12-03

> **Estat:** auditoria oberta. **Cap correcció aplicada.**
> **Baseline:** commit `ed2dd26`; `make check` = **1896 OK (1 skipped)**.
> **Objectiu:** tindre una llista reproduïble i ordenada per revisar i corregir
> els problemes d’un en un, sense regressions.
>
> Aquest document és un full de treball, no contracte. La font de veritat és el
> codi i `docs/REGLES_DE_LA_APP.md`.

## Ordre de revisió proposat

1. **A1 — Edició d’àudio perd els marcadors actius** (crític).
2. **A2 — Esborrar un marcador pel menú contextual deixa metadades òrfenes**.
3. **A3 — «Marcador → compàs» crea un marcador inert**.
4. **A4 — `rang_analisi()` pot retornar un rang invertit**.
5. **A5 — Unitats mixtes: una sola `beat_unit` per als Temps 1**.
6. **A6 — La Guia ràpida no es refresca amb canvis de marcadors**.
7. **A7 — Gràfic BPM: alçada en BPM intern i etiqueta en unitat del tram**.
8. **A8 — Export MIDI sense el text dels marcadors actius**.
9. **Documentació desfasada** (README, ROADMAP, docstrings).
10. **Sospitosos i deute menor** (a confirmar abans de tocar).

---

## A1 — Edició d’àudio perd els marcadors actius

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1901 OK
  (1 skipped), pyflakes i docs-check OK. Pendent de commit quan l’operador ho
  ordene.
- **Severitat:** crítica (pèrdua de dades del model).
- **Fitxers:** `app/audio_edit.py:576`, `app/audio_edit.py:765`,
  `app/visor.py:1523-1530`.
- **Què passa:** `transforma_model()` i `transforma_model_extrems()` retornen
  `marcadors` només com una llista de floats. `_executa_audio_model()` després
  assigna `seccio` a tots els marcadors sense tipus i conserva el text antic
  sense desplaçar-lo.
- **Conseqüència:** en **Retalla inici**, **Retalla final** o **Afegeix
  silenci**, els marcadors `inici_analisi`, `final_analisi` i `compas` passen a
  `seccio`; el text `4/4|negra` queda desalineat o es perd; el rang d’anàlisi
  desapareix. La quadratura té un pedaç parcial a `_marca_extrems_quadratura`,
  però el flux normal d’edició d’extrems no.
- **Reproducció mínima confirmada en memòria:** `transforma_model(...,
  RETALLA_INICI, ...)` retorna les claus `acords`, `seccions`, `trams`,
  `marcadors`, `durada`, `pos`, `loop_*`, però **no** retorna
  `marcador_tipus` ni `marcador_text`; els marcadors resultants són només
  floats.
- **Test:** no n’hi ha cap que preserve tipus/text en editar l’àudio.
- **Criteri de fix:** conservar tipus i text, desplaçar-los amb el mateix delta
  i eliminar els que queden fora de la nova durada; un sol desfer.
- **Proposta inicial (no aprovada):** passar els mapes de tipus/text a les dues
  funcions de transformació i tornar-los al resultat; centralitzar el
  desplaçament/retall en un helper comú; afegir tests de retall inici, retall
  final i silenci amb marcadors actius.

---

## A2 — Esborrar un marcador pel menú contextual deixa metadades òrfenes

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1904 OK
  (1 skipped). Pendent de commit.
- **Severitat:** alta.
- **Fitxers:** `app/visor_marcadors.py:610-619` vs
  `app/visor_marcadors.py:455-456`.
- **Què passa:** la branca del menú contextual fa `M.elimina(...)` i desa el
  CSV, però no fa `pop` de `marcador_tipus` ni `marcador_text`.
- **Conseqüència:** un `inici_analisi`/`final_analisi` esborrat pot continuar
  comptant a `rang_analisi()`; un `compas` esborrat pot continuar comptant a la
  guia. També poden quedar textos antics associats al mateix temps.
- **Reproducció:** crear `inici_analisi` i `final_analisi`, clic dret a la
  llista → «Elimina el marcador», i tornar a detectar: el rang encara apareix.
- **Test:** no cobert. La tecla Del sí que neteja perquè passa per
  `elimina_marcador()`.
- **Criteri de fix:** un únic camí d’esborrat que actualitze llista, tipus,
  text, undo i CSV.

---

## A3 — «Marcador → compàs» crea un marcador inert

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1904 OK
  (1 skipped). Pendent de commit.
- **Severitat:** alta.
- **Fitxers:** `app/visor.py:2555-2573`, `app/visor_marcadors.py:467-488`.
- **Què passa:** l’acció del menú contextual només canvia el tipus a `compas`;
  no obri diàleg ni escriu `marcador_text`.
- **Conseqüència:** `regions_compas()` només accepta `compas` amb text
  `x/x|unitat` vàlid. El marcador apareix com a compàs a la UI, però la
  detecció l’ignora silenciosament.
- **Reproducció:** crear un marcador lliure, convertir-lo amb el menú
  contextual i executar «Detecta el tempo per trams».
- **Test:** no cobert; el test existent crea el marcador amb
  `afegeix_marcador_compas()`, que sí escriu el text.
- **Criteri de fix:** convertir ha d’obrir el diàleg de compàs/unitat o, com a
  mínim, no deixar un `compas` sense text vàlid.

---

## A4 — `rang_analisi()` pot retornar un rang invertit

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1905 OK
  (1 skipped). Pendent de commit.
- **Severitat:** mitjana.
- **Fitxers:** `app/marcadors.py:236-243`.
- **Què passa:** comprova `b <= a` abans de retallar `b` a la durada. Si
  l’inici ja és fora de la WAV, pot retornar `(25.0, 20.0)` per a una durada de
  20 s.
- **Verificació:** confirmat amb una crida directa.
- **Relacionat (corregit):** `llegeix_marcadors_tipus()` i
  `llegeix_marcadors_text()` ara s’alineen amb la llista normalitzada de
  `llegeix_marcadors()` i descarten temps negatius, duplicats propers o fora
  de la llista.
- **Test:** cobert amb rang fora de durada, metadades òrfenes i CSV amb files
  normalitzades.
- **Criteri de fix:** validar el rang després de retallar i alinear la càrrega
  de tipus/text amb la llista normalitzada.

---

## A5 — Unitats mixtes: una sola `beat_unit` per als Temps 1

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1906 OK
  (1 skipped). Pendent de commit.
- **Severitat:** mitjana.
- **Fitxers:** `app/feines.py:396-440`, `app/main.py:1725-1727`,
  `app/visor_beats.py:59-82`.
- **Què passa:** cada regió es detecta amb la seua unitat, però el resultat
  retorna una sola `beat_unit` global. Quan l’usuari passa a graella manual,
  `_downbeats_derivats()` compta tots els Temps 1 amb eixa unitat única.
- **Conseqüència:** en mapes 6/8 + 4/4, els Temps 1 derivats poden ser
  incorrectes en una de les regions després d’editar un beat.
- **Test:** el test de regions comprova que es crida la detecció per regió,
  però no el `beat_unit` resultant ni els Temps 1.
- **Criteri de fix:** que el càlcul de Temps 1 use la unitat de la regió que
  conté cada beat, no una unitat global.

---

## A6 — La Guia ràpida no es refresca amb canvis de marcadors

- **Estat:** **corregit el 2026-12-03**; `make check` complet = 1907 OK
  (1 skipped). Pendent de commit.
- **Severitat:** mitjana.
- **Fitxers:** `app/panell_guia_tempo.py:310-325`;
  connexions a `app/visor_ui.py:141-146`.
- **Què passa:** la guia només escolta `canvis`, `beatsChanged` i
  `tempoCanviat`. Les accions de marcador (`M`, inici/final des de la barra,
  «Marca un canvi de compàs», esborrar) no emeten `canvis`.
- **Conseqüència:** el comptador de canvis de compàs, el text «Anàlisi» i el
  pas recomanat queden desactualitzats fins que passa una altra edició de
  tempo/beats/model.
- **Test:** no cobert.
- **Criteri de fix:** un senyal únic de canvi de marcadors o emetre `canvis`
  des de totes les operacions, amb un test que comprove `refresca()`.

---

## A7 — Gràfic BPM: alçada en BPM intern i etiqueta en unitat del tram

- **Estat:** **corregit el 2026-12-03**; decisió: Y en BPM intern, etiquetes
  amb BPM intern + unitat de pols. `make check` complet = 1907 OK
  (1 skipped). Pendent de commit.
- **Severitat:** mitjana.
- **Fitxers:** `app/grafic_bpm.py:68-72`, `102-105`, `180-186`, `239`.
- **Què passa:** la Y es calcula amb el BPM intern, però l’etiqueta es
  converteix a la unitat del tram.
- **Exemple verificat:** un tram de `120` BPM en negra i un de `135` BPM intern
  en negra amb punt donen una línia més alta per al segon, però l’etiqueta diu
  `90 BPM · Negra amb punt`.
- **Conseqüència:** amb unitats mixtes, l’alçada contradiu la xifra mostrada.
- **Decisió prèvia:** cal triar si el gràfic és en BPM intern, en BPM mostrat,
  o amb una llegenda d’unitat separada.
- **Test:** `TestGraficBpm` comprova etiquetes i segments per separat, però no
  que la Y corresponga a l’etiqueta.

---

## A8 — Export MIDI sense el text dels marcadors actius

- **Estat:** **corregit el 2026-12-03**; decisió: trams automàtics amb
  `x/x|unitat`; `compas`/`inici_analisi`/`final_analisi` sense marker propi;
  text lliure per a marcadors normals/secció. `make check` complet = 1908 OK
  (1 skipped). Pendent de commit.
- **Severitat:** mitjana.
- **Fitxers:** `app/tempo_midi.py:73-82`, `app/export_ui.py:60-64`,
  `app/export_ui.py:295-297`.
- **Què passa:** `_text_marcador()` només mira `(t, tipus)` i assigna textos
  genèrics: `Compàs`, `Secció`, `Marcador`. Ignora el tercer camp de text.
- **Conseqüència:** un `compas` amb `6/8|negra_punt` surt al MIDI com a
  `Compàs`; `inici_analisi` i `final_analisi` surten com a `Marcador`.
- **Test:** no cobert.
- **Criteri de fix:** passar també el text del model a l’exportador i decidir
  com es nomena `inici_analisi`/`final_analisi` al MIDI.

---

## Documentació desfasada — resolta 2026-12-03

- `README.md`: actualitzat el paràgraf dels marcadors (normals vs actius) i el
  comportament de `+` (parteix tempo i estructura).
- `ROADMAP.md`: actualitzats el recompte de tests, l’estat de `make check`, la
  data del relleu i la semàntica dels marcadors.
- `app/visor_marcadors.py`: docstring alineat amb els marcadors actius.
- `docs/recerca/NOTACIO_XIFRAT.md`: la nota de «pendent» s’ha substituït per
  l’estat resolt; el desat del model passa pel xifrat canònic.

---

## Sospitosos a confirmar

- **Detecció no-v2 sempre per regió — RESOLT (2026-12-03):** la detecció
  s’ha limitat al rang `inici_analisi`–`final_analisi` en tots els motors;
  les regions exteriors només serveixen per a cobertura. Fora del rang es
  conserven els trams existents o, si no n’hi ha, es reconstrueixen amb la
  lògica de pickup/cua de v2. Tests d’una i dues regions, conservació
  d’extrems i pickup/cua. `make check` complet = 1913 OK (1 skipped).
- **Fronteres del mateix compàs — RESOLT (2026-12-03):** decisió mantindre
  la fusió de regions adjacents idèntiques. Una frontera de marcador del
  mateix metre no crea un tall addicional; per a canviar de regió cal canviar
  compàs o unitat. Docstring actualitzat i test existent
  `test_regions_compas_fusiona_iguals_i_ompli_forats` alinea’t amb la regla.
- **Fallback de fase local — RESOLT (2026-12-03):** el refit dels inliers
  passa per `_valida_fit()` abans de declarar `ESTABLE` (p95, error final,
  cobertura i `e_bpm`). Si no valida, no es força el mapa constant. Test de
  regressió amb un refit que supera la tolerància d’e_bpm. `make check`
  complet = 1914 OK (1 skipped).
- **`vista` del `.acproj` — RESOLT (2026-12-03):** s’ha eliminat el camp
  mort del constructor i del JSON. Els projectes antics que el porten el
  descarten en obrir i no el tornen a escriure. Test de roundtrip i de
  descart del camp antic. `make check` complet = 1915 OK (1 skipped).
- **Caché d’anàlisi amb només BPM — RESOLT com a decisió (2026-12-03):** no
  és una pèrdua de dades. `analisi` és només caché del cru; el BPM efectiu viu
  a `tempo` i els beats a `analisi_beats`. Sense `chords`/`segments` no hi ha
  res cru a conservar. Documentat i test de regressió. `make check`
  complet = 1916 OK (1 skipped).
- **Gràfic BPM amb zoom — RESOLT (2026-12-03):** el temps del clic es limita
  a `_left` (vora esquerra visible), no a `0.0`. Test amb vista `50–60 s`.
  `make check` complet = 1917 OK (1 skipped).
- **Alineació del gràfic — RESOLT com a decisió (2026-12-03):** no hi ha
  scrollbar vertical (el timeline la té desactivada); la diferència real és el
  marc de l’`QGraphicsView` (1 px per costat, 2 px en total). Es decideix no
  tocar res: el desajust és visual i negligible.
- **Pas 4 de la guia — RESOLT (2026-12-03):** és opcional; `pas_recomanat()`
  no el destaca mai. La targeta ara diu «Canvis de compàs i unitat
  (opcional)» per fer-ho explícit. `make check` complet = 1917 OK
  (1 skipped).

---

## Protocol per a cada correcció

1. Reproduir el bug amb una prova mínima.
2. Escriure abans el test de regressió que ha de fallar.
3. Aplicar el canvi més xicotet possible.
4. Verificar el test nou i els tests del domini afectat.
5. Actualitzar `CHANGELOG.md` i la documentació que corresponga.
6. `make docs` si canvien GUI/docs generats.
7. `make check` complet abans de commit.
8. Commit només amb ordre explícita de l’operador.
