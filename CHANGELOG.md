# Registre de canvis — PROJECTE AUTO CHORDS

Format [Keep a Changelog](https://keepachangelog.com/ca/1.0.0/).
Versions amb tag git (`v0.1-punt-control` … `v0.9.2-checkpoint`).

## [0.9.4] — 2026-11-18

### Corregit — Compàs fix en un clip curt deriva el BPM en lloc de rebutjar (2026-12-04)
- Canviar el compàs d’un clip amb fronteres fixes (per exemple el primer clip
  de `2/4` a `4/4`) ja no falla amb «N ha de ser com a mínim 1» quan la duració
  real no arriba a un compàs sencer del compàs nou.
- Ara s’imposa `N=1` i es **deriva el BPM** que encaixa en la duració: el clip
  de l’exemple (2,043 s) passa a `4/4`, `N=1`, **117,454 BPM**, sense moure
  fronteres ni tocar el veí.
- Test de regressió: `test_fix_compas_4_4_en_clip_curt_deriva_bpm`.

### Canviat — Marcadors amb ID al visor i a la UI (fase 2, 2026-12-04)
- El visor carrega i desa `marcadors.csv` amb `id,t_s,tipus,text`.
- La llista de marcadors mostra **una fila per registre**: al mateix instant poden
  conviure `inici_analisi`, `compas`, `marcador` i `seccio`.
- Moure, editar o eliminar des de la llista afecta **només eixe ID**.
- El diàleg `M` crea el tipus triat sense convertir ni esborrar els altres tipus
  del mateix instant.
- Rang d’anàlisi, regions de compàs, guia i export MIDI passen a llegir el model
  amb ID.
- Edició d’àudio d’extrems i quadratura traslladen o retallen els registres
  conservant els IDs.
- Limitació coneguda: l’arrossegament directe del timeline continua movent el
  primer registre d’un instant si n’hi ha diversos; la llista permet moure’ls
  individualment.

### Afegit — Model de marcadors amb ID (fase 1, 2026-12-04)
- Nou model pur `Marcador(id, t, tipus, text)` a `app/marcadors.py`, amb
  categories (`analisi`, `compas`, `anotacio`) i validacions:
  - un sol `inici_analisi` i un sol `final_analisi` globals;
  - com a màxim un marcador per `(temps, tipus)`;
  - diversos tipus diferents poden compartir el mateix instant.
- Funcions d’alta, baixa, moviment individual per ID, normalització, rang
  d’anàlisi i regions de compàs sobre registres amb ID.
- Persistència nova `id,t_s,tipus,text` i lectura tolerant del CSV antic de
  2/3 columnes (`t_s,tipus,text`).
- Exportador MIDI adaptat via `registres_a_tuples`: dos marcadors de text al
  mateix instant poden generar dos markers MIDI al mateix tick.
- Encara no s’ha connectat a la UI ni al model viu del visor.

### Canviat — `M` obri un diàleg per crear qualsevol tipus de marcador (2026-12-04)
- `M` i **Analitza ▸ Afegeix un marcador…** ja no creen un marcador lliure
  directament: obrin un diàleg amb tots els tipus (`marcador`, `seccio`,
  `inici_analisi`, `final_analisi`, `compas`).
- Segons el tipus, el diàleg permet editar el **text**, no demana res més per a
  inici/final d’anàlisi, o mostra **x/x + unitat de pols** per al compàs.
- Els marcadors de text guarden el contingut al CSV i a l’undo.

### Canviat — El mode Beats amaga la graella de compassos (2026-12-04)
- En activar **Beats** al selector de vista, s’amaga la graella de
  compassos/subdivisions i queden visibles només les línies de beats.
- En tornar a **BPM · compàs** o **hh:mm:ss**, la graella torna a aparéixer.

### Canviat — Motor de beats per defecte: `qm_beats` (2026-12-04)
- El motor per defecte de `Analitza beats, downbeats i BPM`, `Beats A–B`,
  `Beats del clip` i `Detecta el tempo per trams` és **Queen Mary només
  beats** (`qm_beats`, `qm-tempotracker`), el que millor alinea els inicis
  dels clips al corpus.
- `qm_beats` no genera downbeats; si es volen downbeats o compassos, cal triar
  explícitament **QM amb compassos** o `auto`.
- `beats.detecta()` accepta l’àlies `qm_beats`; el defecte de fàbrica i el
  diàleg mostren esta opció.

### Corregit — Detecció de beats amb context i tolerància de vora (2026-12-04)
- Les deteccions que no cobreixen tota la cançó (`Beats del clip`, `Beats A–B`
  i els rangs de `Detecta el tempo per trams`) ara analitzen amb **context**
  abans i després del rang, perquè el tracker no perda la fase a les vores.
- Si un beat cau a menys de la tolerància d’una vora, el rang s’amplia fins a
  eixe beat. La tolerància és adaptativa: **10 % del període del pols**, amb
  mínim **20 ms** i màxim **80 ms**; el context és de **2 polsos**, entre
  **0,5 i 2 s**.
- Això evita que un inici d’anàlisi ajustat uns ms després del primer beat
  deixe el tram amb un beat menys. El compàs no s’infereix del nombre de beats:
  continua venint del clip o del marcador.

### Canviat — El gràfic BPM passa al menú Visualitza (2026-12-04)
- Eliminat el botó **Gràfic BPM** de la barra **Treball**.
- La mateixa funció és ara una acció commutable del menú **Visualitza**,
  activa per defecte i desactivada sense WAV.

### Canviat — El pas de canvis de compàs s’indica com a opcional (2026-12-03)
- La targeta 4 de la guia de tempo ara diu **«Canvis de compàs i unitat
  (opcional)»**, perquè el flux automàtic no la recomana si no cal.

### Corregit — El gràfic BPM no salta a 0 amb zoom (2026-12-03)
- Clicar al marge esquerre del gràfic amb una vista desplaçada ja no envia el
  cursor a l’inici de la cançó: el temps es limita a la vora esquerra visible.
- Test de regressió amb vista `50–60 s`.

### Documentat — La caché `analisi` només guarda dades crues (2026-12-03)
- `saneja_analisi()` descarta la caché si només hi ha metadades o BPM; el BPM
  efectiu viu a `tempo` i els beats a `analisi_beats`.
- Test que comprova que una anàlisi només de BPM no deixa `analisi` al
  `.acproj` però conserva el BPM del projecte.

### Canviat — El `.acproj` ja no guarda el camp mort `vista` (2026-12-03)
- S’elimina `vista` del document de projecte i del constructor de `Projecte`.
- En obrir projectes antics, el camp es descarta; no s’aplica ni es torna a
  escriure.
- El missatge de canvis sense desar ja no promet recuperar la vista.
- Tests de roundtrip i de descart del camp antic.

### Corregit — El fallback de fase local revalida el refit (2026-12-03)
- Després de llevar el tram desplaçat, el model constant reajustat ha de passar
  les mateixes comprovacions que un constant normal: p95, error final,
  cobertura i `e_bpm`.
- Si el refit no les passa, no es declara `ESTABLE`; es continua amb la
  segmentació normal o es retorna `RUBATO`.
- Test de regressió amb un refit que supera la tolerància d’e_bpm.

### Corregit — La detecció per trams respecta inici/final a tots els motors (2026-12-03)
- En modes `fixa`, `encaix` i `adaptatiu`, la detecció deixa d’executar-se
  sobre regions de cobertura que inclouen la introducció o la cua: només
  detecta dins de `inici_analisi`–`final_analisi`.
- Fora del rang es conserven els trams que ja hi ha al model; si no n’hi ha,
  es reconstrueixen amb la lògica de pickup i cua de v2, sense tornar a
  detectar l’àudio.
- També s’aplica a la detecció v2 per regions i al fallback global.
- Tests d’una regió, dues regions retallades, conservació d’extrems i
  pickup/cua quan el model no en té.

### Corregit — MIDI: compàs als trams i marcadors actius filtrats (2026-12-03)
- Els markers automàtics de cada tram porten el compàs i la unitat:
  `Tram 1 · 4/4|negra`, `Tram 2 · 6/8|negra_punt` (i `· rubato` si escau).
- Els marcadors humans `compas`, `inici_analisi` i `final_analisi` ja no
  generen un `Marker` propi: el compàs viatja als trams automàtics i
  inici/final són referències internes d’anàlisi.
- Els marcadors normals i de secció exporten el seu text lliure
  (`Solo`, `Tornada`…); si no en tenen, mantenen `Marcador`/`Secció`.
- L’export usa els mapes vius de tipus/text del visor, no només el CSV.
- Tests de markers automàtics, filtrage d’actius, text lliure i export des
  del visor.

### Canviat — Gràfic BPM: escala en BPM intern i etiqueta amb unitat (2026-12-03)
- L'escala vertical del gràfic torna a ser el **BPM intern** (negres/minut),
  coherent amb el mapa i amb el timeline.
- Cada etiqueta mostra el BPM intern del tram i la seua **unitat de pols**
  (`135 BPM · Negra amb punt`, etc.), perquè la unitat no es perda quan
  l'escala és interna.
- Tooltip i docstring actualitzats; test de segments i etiquetes ajustat.

### Corregit — La Guia ràpida s’actualitza amb els marcadors (2026-12-03)
- El visor emet `marcadorsCanviats` sempre que es repinta la llista de
  marcadors: alta, edició, moviment, conversió, esborrat i undo/refer.
- La finestra connecta eixe senyal a `_refresca_guia`, així que el comptador
  de canvis de compàs, el rang d’anàlisi i el pas recomanat no queden vells
  quan el marcador es crea des de la barra, el menú o la llista.
- Test de senyal de refresc.

### Corregit — Temps 1 amb regions d’unitats diferents (2026-12-03)
- En mapes amb regions de compàs de pols diferent (p. ex. 6/8 amb negra amb
  punt i 4/4 amb negra), el càlcul dels Temps 1 usa la unitat del tram que
  conté cada beat, no una única unitat global.
- Això evita que, després d’editar un beat, una regió compti amb el nombre de
  polsos de l’altra.
- Test de regressió amb 6/8 + 4/4 i unitat global diferent.

### Corregit — El rang d’anàlisi només compta marcadors vius (2026-12-03)
- `rang_analisi()` ara filtra les metadades pels temps que existeixen a la
  llista de marcadors, retalla el rang a la durada de la WAV i rebutja el rang
  si queda invertit o buit.
- En carregar `marcadors.csv`, els tipus i textos s’alineen amb la llista
  normalitzada: s’ignoren duplicats propers, temps negatius i temps que la
  llista ha descartat.
- Tests de rang fora de durada, metadades òrfenes i CSV amb files
  normalitzades.

### Corregit — Convertir un marcador a compàs demana compàs i unitat (2026-12-03)
- L’acció **Marcador → compàs** del menú contextual ja no deixa un marcador
  inert: obri el diàleg de compàs/unitat i desa el text canònic
  (`6/8|negra_punt`, etc.).
- En convertir un `compas` a un altre tipus s’elimina el text de compàs perquè
  no quede com a anotació enganyosa.
- Tests de conversió amb diàleg i de neteja del text.

### Corregit — Esborrar un marcador pel menú contextual neteja les metadades (2026-12-03)
- El menú contextual de la llista de marcadors ja passa pel mateix camí que la
  tecla Del: elimina el temps, el tipus i el text, actualitza la vista i desa
  `marcadors.csv`.
- Un `inici_analisi`, `final_analisi` o `compas` esborrat ja no continua
  comptant a la detecció ni a la Guia ràpida.
- Test de regressió amb desfer/refer i comprovació del CSV.

### Corregit — Editar l’àudio conserva els marcadors actius (2026-12-03)
- Retallar l’inici/final o afegir silenci ja no converteix
  `inici_analisi`, `final_analisi` ni `compas` en `seccio`.
- El tipus i el text dels marcadors es desplacen amb l’edició, es descarten si
  queden fora de la nova durada i entren a l’undo/refer amb la resta del model.
- La quadratura d’extrems conserva el mateix comportament i els seus textos.
- Tests de transformació pura i del visor amb desat/recàrrega de
  `marcadors.csv`.

### Afegit — Graella de beats editable per construir el mapa (2026-12-01)
- Nova eina **Edita beats** a la barra **Treball**: activa la selecció i el
  drag de beats sobre l'ona. Arrossegar un beat mou **tota la cua** el mateix
  delta, conservant les distàncies entre els beats de la dreta (`C'–D' = C–D`,
  `D'–E' = D–E`); només canvia l'interval anterior al beat seleccionat.
- Menú contextual del beat: moure'l, afegir-ne un, eliminar-lo, canviar el
  compàs `x/x` en eixe beat o obrir només una frontera de compàs.
- Els **Temps 1** es calculen de manera determinista des d'`inici_analisi` i
  els canvis de compàs de l'usuari; els downbeats de QM no són la veritat.
- Les edicions de beats tenen desfer/refer i es guarden com a graella manual;
  una detecció posterior (F7, Beats del clip o A–B) demana confirmació abans
  de substituir eixa graella.
- El constructor del mapa (**Detecta el tempo per trams**) rep la graella de
  beats vigent i **no torna a detectar àudio** damunt de les correccions de
  l'usuari. Si no hi ha graella, continua detectant dins dels marcadors.
- `N` fraccionari només a l'últim o únic tram; la resta continua exigint `N`
  enter.
- Selector de vista de **tres graelles**: `hh:mm:ss`, `Beats` i `BPM·compàs`.
  El mode **Beats** activa la graella editable i el snap a beats.
- Abans d'aplicar una proposta de mapa, el timeline i la pista de BPM/compàs
  es pinten temporalment amb el mapa proposat (previsualització visual) i es
  mostra un resum (trams, BPM, rang); cancel·lar restaura la vista i deixa el
  model intacte.
- La unitat de pols de la graella editada es conserva en construir el mapa;
  el canvi de compàs des del beat és una sola operació de desfer.
- Els botons **Ajusta inici WAV** i **Ajusta final WAV** creen ara
  directament `inici_analisi`/`final_analisi`; només hi ha un tipus de
  marcador per a l'inici i un per al final. Els projectes antics amb
  `inici`/`final` es migren en llegir-los.
- **v2 robust per a fase local:** si un tram de beats està desplaçat però els
  seus intervals continuen sent els mateixos (phase slip del tracker), el
  classificador no el converteix en `RUBATO K=0`: ignora eixe tram per a la
  graella, valida el BPM constant amb la resta i avisa amb la cobertura
  original. Si el tram canvia de periodicitat, continua rebutjant-lo.
- La **Guia ràpida** passa a ser un **panell integrat** dins la finestra
  principal, no un diàleg emergent: viu en un `QDockWidget` a la dreta,
  no flotant, i es mostra o s'amaga amb el botó o el menú **Visualitza**.
  Té 6 targetes (àudio/referències → graella de beats → inici/final →
  correcció de beats i compàs → proposta de mapa → revisió/desar/exportar)
  amb el **pas recomanat** destacat segons l'estat. Els botons deleguen en
  les accions existents i es pot treballar al timeline sense tancar-lo.

### Canviat — Metrònom: «Temps» clica tots els temps del denominador (2026-11-27)
- El patró **Temps** ara clica sempre el denominador (`4/den`) de cada tram,
  independentment de la unitat de pols: `6/8` → 6 corxeres, `3/8` → 3,
  `9/8` → 9 i `12/8` → 12.
- Accentua **només el primer temps** de cada compàs; no afig accents de grup.
- `Auto` no canvia: continua clicant la unitat de pols del tram i accentuant
  compàs i inicis de grup.

### Afegit — Classificador v2 a «Detecta el tempo per trams» (2026-11-27)
- Nou mode **«Classificador v2 (mínim trams)»**: usa el p95 dels residus i
  la cobertura en lloc del màxim, prova K=1 sense topall, fusiona trams amb
  BPM quasi igual i tracta els extrems parcials com a pickup/cua. Per defecte
  posa 60 ms en seleccionar-lo.
- Si hi ha `inici_analisi`/`final_analisi`, el mode v2 analitza només eixe
  rang i crea el pickup/cua amb el primer/últim BPM. `pipeline.mapa_tempo_v2`
  fa la conversió al mapa de l'app i valida compassos.
- Motor **Auto** només per al mode v2: prova QM (amb compassos), QM
  (només beats) i el motor intern, amb unitats que dividixen tots els
  compassos de l'usuari; descarta candidats amb p95/cobertura fora de
  tolerància i prioritza el BPM del tram principal abans del p95. Cada intent
  surt al log/progrés.
- La fusió de trams de la v2 es revalida: no es fusiona si el tram resultant
  incomplix p95, residu final o cobertura.
- El pickup i la cua de `mapa_tempo_v2` usen el compàs del primer/últim tram
  actual de l'usuari (Tina: pickup 1/4), no el compàs principal.
- El **mapa de compàs de l'usuari mana**: les seues regions i fronteres
  s'usen per generar les línies de compàs i per dividir els clips (Foo:
  4/4→7/4→4/4→7/4→4/4; Tina: 2/4). L'app no infereix cap `x/x`; si una unitat
  no dividix tots els compassos, el candidat es descarta amb avís.
- El tall al primer beat amb Snap QM cau al **recalc normal** si el costat
  esquerre no té beats: el lead-in pot quedar en `1/8`, `1/4`, etc. amb `N`
  enter, sense tocar la WAV ni el BPM/compàs del cos.
- La v2 **preserva el lead-in** ja calculat (`0–inici_analisi`) i comença el
  cos a `inici_analisi`; no el torna a inventar amb el BPM del cos. Si el
  lead-in encara no està tallat, el crea automàticament amb el recalc normal.
- La v2 detecta els beats **només dins de `inici_analisi`–`final_analisi`**;
  el silenci inicial i la cua ja no entren al tracking.
- `pipeline.mapa_tempo_v2` permet l'últim tram fraccionari i el pickup/cua;
  també s'ha corregit este permís al mapa fix/encaix.
- Tests: `tests/test_tempo_v2_pipeline.py` i casos de GUI/fil; la resta de
  modes queden intactes.

### Afegit — Botons directes per als marcadors d'anàlisi (2026-11-27)
- A la barra **Treball**, dos botons d'icona (`arrow-left-to-line` /
  `arrow-right-to-line`) posen el marcador únic `inici_analisi` /
  `final_analisi` al cursor, amb el snap actual. Són equivalents a les
  accions del menú **Analitza** i queden desactivats sense WAV.

### Afegit — Progrés visible a «Detecta el tempo per trams» (2026-11-27)
- En iniciar qualsevol detecció per trams (tota la cançó o clip; qualsevol
  motor/mode) s'obre un popup **window-modal** amb barra indeterminada, temps
  transcorregut, l'últim missatge del motor i botó «Cancel·la».
- En acabar es tanca sol i la barra d'estat mostra el resultat («mapa
  aplicat» o «cancel·lada»). El cancel és cooperatiu: deixa acabar el pas de
  Vamp actual i després atura el fil; la X equival a cancel·lar.

### Afegit — Gràfic de canvis de BPM (2026-12-01)
- Nou `GraficBpm` davall del timeline: esglaó per tram del `mapa_tempo`,
  alineat amb el zoom/pan i amb etiqueta `BPM · unitat` de cada tram.
- Botó **Gràfic BPM** a la barra de treball per mostrar-lo o amagar-lo; és
  només vista i no modifica el model, els CSV ni l'exportació.
- Clic o arrossegament al gràfic salta al temps corresponent.

### Canviat — Guia ràpida adaptada al flux de mapa de temps (2026-12-01)
- La guia passa a explicar el flux complet: BPM orientatiu, inici/final,
  graella de beats, **canvis de compàs i unitat**, proposta de mapa i revisió.
- La targeta de canvis de compàs inclou l'acció **Marca canvi de compàs** i
  explica que el marcador mana sobre el clip; si no n'hi ha, mana el clip.
- El pas recomanat ja no demana la graella abans del rang d'anàlisi.

### Afegit — Marcadors actius de compàs i unitat (2026-12-01)
- Els marcadors `compas` ara poden portar `x/x` i `beat_unit` en el text
  (`4/4|negra`, `6/8|negra_punt`). Són actius: la detecció usa eixe compàs i
  eixa unitat des del marcador fins al següent, o fins al final del rang.
- Si no hi ha marcador de compàs, mana el clip. Si el marcador cau dins d'un
  clip, la detecció parteix la regió en eixe punt; en aplicar, el clip que
  comença al marcador rep el compàs i la unitat del marcador.
- Els beats i downbeats no validen el canvi de compàs: el marcador és la font
  de veritat per al compàs/unitat; els beats només situen les línies i
  calculen el BPM.
- `inici_analisi`/`final_analisi` continuen delimitant el rang de detecció.
- Els marcadors normals (`marcador`, `seccio`) continuen sent independents.
- El BPM no es marca: el TAP o el BPM del clip és només un *hint*.

### Canviat — Default de «Detecta el tempo per trams»: Auto + v2 (2026-12-01)
- El diàleg arranca amb **Auto + Classificador v2** per a qualsevol cançó
  (també amb un sol tram): motor **Auto**, mode **v2**, sensibilitat **50**,
  marge **80 ms**, mínim **2** i màxim **32 compassos**.
- «Nova mesura cada» (**62**) i «Fusió» (**0,500 %**) queden com a valors
  de reserva per si l'usuari canvia a un mode de graella; en v2 no
  s'apliquen.
- La unitat de pols continua sent la per defecte del compàs (6/8 → negra
  amb punt) i l'abast per defecte és tota la cançó; si hi ha un clip
  seleccionat, el diàleg oferix re-segmentar només eixe clip.
- Quan el mapa de compàs de l'usuari té **diverses unitats**, la detecció
  es fa **per regió** amb la unitat de cada regió; si `v2` no resol una
  regió, s'usa **encaix** en eixa regió.
- Si `v2` no genera cap mapa, l'app prova un **fallback encaix global**
  abans de deixar el resultat buit.
- És un **punt de partida robust**, no una garantia per a qualsevol
  material: els casos amb canvi de compàs o cua half-time poden requerir
  correcció manual.

### Canviat — Defaults de «Detecta el tempo per trams» calibrats amb tot el corpus (2026-11-27)
- Anàlisi de les **10 cançons** de `CORPUS/XXPROVES I ANALISIS/proves autochords`
  puntuant **tota la cançó**: si el mapa té 1 sol tram, es puntua sencer; si en
  té 2 o més, el primer és **manual** i no es puntua, però la resta es puntua
  tota, **incloent-hi els canvis de compàs** (4/4, 7/4, 3/4, 5/4).
- Per defecte **condicional** en «tota la cançó»:
  - **1 tram**: `nostre` + `fixa` + cada 4 + fusió 0,500 % + últim fraccionari;
    unitat per defecte del compàs (6/8 → negra amb punt).
  - **2+ trams**: `qm` (beats + compassos) + `encaix` + cada 62 + fusió
    0,500 % + últim fraccionari; compàs/pols/BPM del tram principal.
- La fusió es pot apujar fins a **1,000 %** (abans 0,100 %).
- Resultats: 1 tram MAPE 0,00 % i F1 1,00; 2+ trams MAPE 3,54 %, p95 14,83 %,
  F1 0,608; aplicat condicionalment a les 10 cançons MAPE 3,18 %, F1 0,647
  (score 6,71 vs 8,37 del millor default únic).
- Residual: Alabama 4/4 ~20,9 % (canvi 6/8→4/4 i BPM 43–103), Foo Fighters
  ~9,0 % (final manual a 67,5 BPM) i F1 baix a Gary/Radiohead per les
  fronteres de compàs. Les millors configuracions per cançó i les taules
  completes són a l'informe del corpus.

### Corregit — Selecció del clip de tempo en desfer/refer i en aplicar (2026-11-27)
- Desfer/refer restaura la selecció activa (i la multi-selecció) si els clips
  continuen existint; el clip de tempo ja no desapareix després d'un Ctrl+Z.
- En aplicar un mapa en mode «Només el clip», es re-selecciona el primer
  sub-tram resultant perquè el diàleg torne a oferir l'abast «clip».

### Canviat — Diàleg de tempo: controls actius segons el mode (2026-11-27)
- En **Adaptativa** s'activen deriva i mín/màx de compassos; «Nova mesura
  cada» i «Fusió» queden desactivats (no s'apliquen).
- En **Graella fixa** i **Encaixa** s'activen «Nova mesura cada» i «Fusió»;
  deriva/mín/màx queden desactivats.
- Ajuda contextual sota el formulari i tooltips corregits (la fusió també
  s'aplica a Encaixa).

### Corregit — Unitats derivades en drags i eliminació (2026-11-26)
- Els drags només passen al recalcul les unitats de pols **explícites**; les
  derivades es deixen adaptar al compàs nou.
- En eliminar un tram, la unitat del veí absorbit es rederiva o es valida
  després de reenganxar les metadades; ja no pot quedar un compàs amb una
  unitat incompatible.

### Afegit — Mode «Encaixa a beats» (minimax) (2026-11-26)
- Nou mode al diàleg de tempo per trams: manté la segmentació de la graella
  fixa, però el BPM de cada tram s'**ajusta per minimax** als beats detectats
  (fase ancorada al primer beat), en lloc de derivar-lo dels extrems del tram.
- Amb **Queen Mary (només beats)** i «cada 62» dona 97,88 BPM al tema de prova.

### Canviat — Detecta el tempo per trams: defaults per a tempo constant (2026-11-26)
- Per defecte: motor **Queen Mary (només beats)**, mode **Graella fixa** i
  «Nova mesura cada» **62**, pensat perquè un tema de tempo constant done un
  sol tram (al tema de prova: 97,89 BPM; amb «Encaixa a beats», 97,88).
- «Fusiona si el BPM difereix menys de» amplia el rang a **0–0,100 %** (abans
  0–0,010 %), amb defecte 0,010 %.

### Canviat — Informació de hover centralitzada a la caixa d'informació (2026-11-26)
- Tota l'ajuda que surt en passar el ratolí per sobre d'un control o zona (tant de la finestra principal com dels diàlegs emergents) es mostra únicament a `info_box`.
- Es bloquegen globalment els tooltips flotants de Qt (`QEvent.ToolTip`) i s'elimina la línia d'ajuda de hover incrustada als diàlegs (`InfoDialogMixin` i `DialegTramTempo`).

### Afegit — Anotacions de text als marcadors (2026-11-26)
- Cada marcador pot portar un **text** editable des de la taula de marcadors
  (columna «Text») i **visible al visor** al costat del banderí.
- `marcadors.csv` passa a `t_s,tipus,text`; els CSV antics de dues columnes
  segueixen llegint-se (text buit).
- El text es desa, s'exporta amb els marcadors, es mou amb el marcador i entra
  a l'undo/refer.

### Canviat — Diàleg de tempo per trams: sliders i espai fix (2026-11-26)
- Les opcions numèriques (sensibilitat, deriva, mín/màx de compassos, cada N
  compassos i fusió) ara són **sliders** amb el valor visible.
- Totes les opcions es poden modificar en qualsevol mode; les que no apliquen
  al mode triat ho indiquen al tooltip.
- L'espai d'informació sota «Cancel·la / Detecta» té **alçada fixa**: la
  finestra ja no es redimensiona en obrir-se amb o sense clip seleccionat.

### Canviat — QM amb compassos i ancoratge a downbeats (2026-11-26)
- El motor de beats del diàleg té ara tres opcions: **Queen Mary (beats +
  compassos)** —per defecte—, Queen Mary (només beats) i Nostre.
- Quan hi ha downbeats de QM, les fronteres del mapa s'**ancoren a les línies
  de compàs reals** en lloc de comptar cada N beats; el pickup inicial va com a
  tram propi. Així s'eviten trams espuris (p. ex. 77 BPM al primer tram o
  101 BPM al final) que produïa el tempotracker en mode només-beats.
- L'etiqueta del motor ja reflecteix el plugin que s'executa.

### Afegit — Detecta el tempo per trams adaptatiu (2026-11-26)
- Nou mode **«Adaptativa»**: en lloc de mesurar cada N compassos, tria trams de
  durada variable amb una **deriva màxima per tram** (per defecte 25 ms) i un
  mínim/màxim de compassos. S'allarga on el tempo és estable i s'escurta on
  doblega.
- Fronteres sempre a línia de compàs i `N` enter; si un punt irregular obliga,
  pot fer un tram d'1 compàs per aïllar-lo en lloc de fallar.
- Es manté la **graella fixa** («cada N compassos») com a mode alternatiu.

### Afegit — Detecta el tempo per trams: motor, abast i beats (2026-11-26)
- El diàleg ara té **abast** («Tota la cançó» o «Només el clip de tempo
  seleccionat»), **motor de beats** (Queen Mary o l'intern), **sensibilitat** i
  fusió acotada a **0,01 %** (abans 2 %, que col·lapsava el mapa).
- Quan s'usa el motor nou, els beats detectats es mostren al visor
  (`qm_beats`) i «mostra els beats» + «aplica el mapa» comparteixen **un sol
  desfer**.
- El mode clip re-segmenta només el tram seleccionat amb les **fronteres
  fixes**: si no hi cap un `N` enter s'ajusta `N`/BPM; només l'últim clip del
  mapa pot quedar amb `N` fraccionari (§13.4).
- Si no es detecta cap beat, no es toca el model ni es crea entrada d'undo.

### Corregit — Metrònom amb figures de punt (2026-11-26)
- `click_unit="pols"` genera els clics amb el factor exacte de la unitat de
  cada tram; `negra_punt` i `corxera_punt` ja no queden muts ni fan patrons
  irregulars.

### Canviat — CSV amb qualsevol línia malmesa es rebutja (2026-11-26)
- `llegeix_acords()` i `llegeix_abc()` ja no descarten files malmeses: una
  línia no numèrica, amb columnes insuficients o una capçalera invàlida fan
  fallar l’obertura del projecte amb un error clar.
- El fitxer no es modifica i la Finestra mostra l’error en lloc d’obrir un
  model retallat.
- Actualitzades la regla #1 i §13.4.

### Corregit — Export directe del visor amb la unitat del tram 0 (2026-11-26)
- `Visor.exporta()` ja no usa la unitat del clip seleccionat: passa
  `unitat_tram0()` a la guia, el manifest i `exporta_total()`.
- La branca sense seccions també rep `beat_unit`/`bpm_unit` del tram 0.

### Corregit — Undo en editar l’inici de l’acord 0 (2026-11-26)
- `_aplica_editor()` normalitza la cobertura abans de `_undo_commit()`.
- La capçalera «N» a `0.0` ja forma part de l’estat d’undo; una segona
  edició i Ctrl+Z no restauren un forat inicial.

### Corregit — Graella visual i snap en mapes constants asimètrics (2026-11-26)
- `grid_plan` i `grid_positions` fan servir el mapa també quan és constant
  (5/8, 7/8, 6/8…), no només quan és variable.
- Les divisions manuals respecten la unitat absoluta (p. ex. Negra en 5/8).
- `snap_time` també consulta el mapa constant, de manera que graella, regle i
  snap comparteixen l’ancoratge del compàs.

### Canviat — Regla #11: talls de tempo fora de compàs (2026-11-26)
- Partir un tram en una línia de compàs conserva BPM i compàs.
- Fora de línia, cada meitat es recalcula perquè tinga `N` enter (§13.4) i
  poden quedar amb compàs/BPM diferents. Exemple acceptat:
  `0–3 s · 120 BPM · 3/4` + `3–10 s · 120 BPM · 7/4`.

### Corregit — Talls QM: les vies ràpides validen els beats (2026-11-26)
- `_tall_simple_si_enter` i `_tall_qm_si_es_facil` comproven el nombre de
  beats QM per cada costat abans d’acceptar el tall.
- Si no quadra amb el `bq` proposat, cauen al motor `tall_qm` (restricció
  forta de §13.5).
- «Partir per la meitat» ja no mostra un avís fals quan es cancel·la el
  diàleg QM.

### Corregit — Candaus del diàleg globals i BPM+N (2026-11-26)
- El diàleg permet activar BPM i N alhora, com qualsevol parella de §13.10.
- Els candaus temporals del diàleg protegeixen tot el mapa, també el veí
  recalculat en mode mòbil.
- Els avisos de bloqueig indiquen el clip afectat.
- El canvi d’unitat en mode «mantenir número» respecta el candau de BPM.

### Corregit — Recalc fix del diàleg i unitat explícita (2026-11-26)
- «Aplica N» del diàleg usa el mateix motor que Fix N de l’Editor: busca un
  compàs que conserve el BPM quan el compàs no s’ha canviat.
- «Aplica BPM» pot adaptar el compàs si el candau de compàs està obert.
- Quan el compàs sí és explícit (canviat o bloquejat), mana; el BPM o N es
  deriva i la unitat de pols es recalcula segons §13.4.
- `_resol_fix_bpm` filtra candidats per la unitat explícita abans de triar-los.

### Corregit — Veí dret ancorat a la referència esquerra (2026-11-26)
- `recalcula_tram_c()` usa `ref_base` per al veí dret, com §13.5.
- Si el veí dret és l’últim clip, conserva BPM i compàs encara que abans
  tinguera `N` enter; pot quedar amb `N` fraccionari, com §13.4.
- El TAP mòbil també conserva eixa cua fraccionària.
- Quan el veí dret canvia de compàs, la seua `beat_unit` es deriva o es
  valida; no es copia una unitat incompatible.
- L’Editor multi-camp aplica la mateixa regla a l’últim clip.
- Actualitzats els tests de recalcul i la redacció de §13.4 del metrònom.

### Corregit — Cobertura, enganxat de tempo i exportació (2026-11-25)
- Editar l’inici de la primera secció ja no deixa un forat: la cobertura es
  normalitza immediatament.
- Enganxar un bloc de tempo conserva `tipus` (rubato), `agrupacio`, `n` i
  `beat_unit`, i no exigeix fronteres en línia de beat.
- Les reparacions de cobertura emeten un avís visible i no només un log.
- L’exportació i la partitura usen la unitat de pols del tram 0, no la del
  clip seleccionat.

### Corregit — Candaus i atomicitat de les operacions (2026-11-25)
- L’anàlisi automàtica aplica el BPM detectat ignorant els candaus, com marca
  §13.10; l’aplicació confirmada per l’usuari sí que els respecta.
- Les edicions de tempo no muten el transport si el mapa és rebutjat.
- Duplicar i enganxar comproven els candaus abans de tocar acords o seccions.
- Les edicions d’àudio validen el mapa resultant abans d’escriure la WAV.

### Canviat — Eliminada l’acció de rubato per rang (2026-11-25)
- Eliminada `crea_rubato_rang()` i l’acció «Marca el rang A–B com a rubato».
- El rubato queda com una anotació d’un sol clip: només canvia `tipus` i
  conserva BPM, compàs, N, unitat de pols i agrupació.

### Canviat — Metrònom amb la unitat de pols explícita (2026-11-25)
- El metrònom normal usa la unitat de pols de cada tram; si no encaixa amb el
  compàs, cau al denominador. Així `6/8` amb `negra_punt` clica 2 cops per
  compàs, no 6.

### Canviat — Inspector únic del clip de tempo (2026-11-25)
- El diàleg del clip de tempo ara reuneix el mode **recalcul fix / mòbil**, els
  camps **BPM, compàs i N** amb candaus (màxim 2), unitat de pols i rubato.
- Les accions deleguen en els motors existents; el diàleg no calcula N/BPM ni
  prioritza camps pel seu compte.
- `Aplica BPM` usa el compàs escrit com a objectiu en els modes fix i mòbil;
  si el BPM exacte no dona un `N` enter, no s'aplica res.
- Les operacions **+1/−1/×2/÷2** mantenen el compàs i els segons, canvien N i
  BPM, i respecten el `N` fraccionari de l'últim clip.

### Corregit — Cua fraccionària a totes les edicions d'àudio (2026-11-25)
- `transforma_model` ja no força `N` enter a l'últim clip en retallar o afegir
  silenci; només «Ajusta final WAV» (`transforma_model_extrems` amb
  `aplica_final=True`) tanca la cua a compassos sencers.
- `quantitza_bpm` conserva el BPM quantitzat de l'últim clip i permet `N`
  fraccionari.
- La normalització comprova la durada mínima de 43 ms també quan l'últim clip
  queda fraccionari.
- Retallar l'inici desplaça els beats/downbeats/onsets QM cap a l'esquerra.

### Corregit — Frontera de l'últim clip de tempo (2026-11-25)
- En moure la frontera d'entrada de l'últim clip, el costat dret conserva
  BPM/compàs i pot quedar amb `N` fraccionari; ja no se'l força a un `N` enter.

### Corregit — Eliminació abans de l'últim clip de tempo (2026-11-25)
- Si el veí dret que absorbeix el buit és l'últim clip, conserva BPM, compàs i
  unitat, i queda amb `N` fraccionari.
- Ja no es recalcula a un compàs/BPM diferent ni el candau de BPM bloqueja una
  eliminació que no canvia el BPM dels clips supervivents.
- El candau compara només els clips que sobreviuen; els clips eliminats no
  falsegen el canvi de BPM.

### Canviat — Beats QM només als talls amb beats detectats (2026-11-25)
- QM queda limitat als **Talls QM**: `+`, `Fin`, Afegeix/Parteix aquí, Partir
  per la meitat i A–B.
- Només s'activa amb Snap = Beats QM, snap encès i beats detectats.
- Sense beats, estos talls usen la graella del mapa.
- L'Editor, els drags, els `+1/-1`, els recalcs, les eliminacions, els diàlegs i
  el TAP ja no consulten QM.

### Afegit — Arrossegar marcadors humans al timeline (2026-11-25)
- Els marcadors humans es poden **moure arrossegant-los** des de la **franja
  de davall dels carrils** (també el regle de temps absolut): el punter canvia
  a ↔ quan hi ha un marcador davall, i la resta del timeline continua igual.
- El moviment aplica el **snap actiu** (graella, marcadors, onsets o QM). Amb
  «Marcadors» no s'enganxa al propi marcador i no fusiona dos marcadors.
- Es conserva el **tipus** del marcador (`compas`, `seccio`, `inici`/`final`,
  `inici_analisi`/`final_analisi`, `marcador`) i no es toquen acords, seccions
  ni el mapa de tempo.
- El drag és una sola operació de desfer; en desfer/refer també es reescriu
  `marcadors.csv` perquè el CSV seguisca el model.
- Tests de regressió de zona d'agafada, snap, tipus, separació mínima i undo.

### Canviat — Eliminació de clips amb absorció pel veí dret (2026-11-25)
- En eliminar un clip d'acords, estructura o tempo, el buit l'absorbeix el
  clip de la **dreta**, que passa a començar on començava el clip eliminat.
- Si s'elimina l'últim clip, l'anterior s'estira fins al final.
- Si el carril queda buit, es conserva el forat canònic (`N` o `-`).
- Al mapa de tempo no es permet eliminar l'únic clip.
- L'eliminació múltiple valida abans el mapa de tempo i evita canvis parcials.

### Canviat — Unitat de pols en canviar de compàs (2026-11-25)
- Un canvi de compàs conserva sempre el **BPM intern**; només es recalcula el
  BPM visible/pols.
- La unitat derivada passa a la derivada del compàs nou.
- Una unitat explícita compatible es conserva.
- Una unitat explícita incompatible rebutja el canvi i proposa la derivada.
- Nova acció **Canvia unitat de pols…** al menú contextual del clip de tempo i
  al diàleg del tram, amb els modes **Mantén el tempo** i **Mantén el número**.

### Corregit — Moviment de bloc del mapa de tempo (2026-11-25)
- Arrossegar el cos d'un clip mou el bloc sencer i recalcula **els dos veïns**.
- Si qualsevol dels dos veïns no pot quedar amb `N` enter i una unitat
  compatible, es rebutja el moviment sencer sense canvi parcial; l'últim veí
  pot quedar amb `N` fraccionari.
- La referència del recalc en moure el `fi` d'un clip seleccionat és el clip
  anterior, no el propi clip.
- Test de regressió per al rebuig d'un veí impossible i per a la referència
  del `fi` amb tres clips.

### Corregit — l'últim clip pot quedar fraccionari a les edicions (2026-11-25)
- Tallar (`+`), partir, fusionar, enganxar i altres edicions del mapa ja no
  forcen `N` enter a l'últim clip.
- El tall conserva el BPM i el compàs del clip original i deixa la cua amb
  `N` fraccionari; això permet tallar a 4.1.1 amb el BPM bloquejat.
- Excepció mantinguda: **Ajusta final WAV** continua tancant l'últim clip amb
  `N` enter.
- Test de regressió amb el mapa real de `The Human League – Don't You Want Me`.

### Afegit — Candaus globals de BPM, N i compàs (2026-11-25)
- Tres botons checkables a la barra «Temps»: **BPM**, **N** i **x/x**.
- Bloquegen els canvis d'eixe camp a tot el mapa; màxim dos actius.
- Comencen desactivats i no es guarden entre sessions.
- L’anàlisi automàtica pot executar-se i aplicar-se sense tindre’ls en compte;
  les aplicacions confirmades per l’usuari sí que els respecten.
- Undo/redo no queden bloquejats.
- Rebuig complet si una operació canvia un camp bloquejat.

### Afegit — Snap a marcadors i a onsets (2026-11-25)
- El selector de graella incorpora **Marcadors** i **Onsets**.
- El cursor i les edicions s'encaixen a l'element més pròxim d'eixa capa.
- Si la capa és buida, no es mou el temps.
- Test de regressió a `tests/test_tempo_map.py`.

### Afegit — Marcadors d'anàlisi independents (2026-11-24)
- Nous tipus de marcador **`inici_analisi`** i **`final_analisi`**.
- Nous accents **Analitza ▸ Marca l'inici de l'anàlisi** i **Marca el final de
  l'anàlisi**; no tallen clips ni modifiquen el mapa.
- Es desen a `marcadors.csv` i s'etiqueten al timeline.
- Nova funció `marcadors.rang_analisi` per obtindre el rang sense tocar el
  model de tempo.
- Nova funció `tempo.proposa_onsets` i botons **Proposa inici** / **Proposa
  final** dins la **Guia ràpida**; proposen candidats i l'usuari tria.
- Nou botó **Proposa BPM** dins la **Guia ràpida**: usa el rang
  `inici_analisi`/`final_analisi` i mostra fins a 3 candidats de BPM; no aplica
  res automàticament.
- Nou botó **Comprova estabilitat** i funció `tempo.diagnostica_estabilitat`:
  ajusta un BPM constant als onsets del rang i mostra `ESTABLE` o
  `ESTABLE AMB RESERVA` amb `e_max`, `e_final`, gap i inliers; no aplica res.
- El diagnòstic calcula el **gap** entre el marcador d'inici i la graella
  ajustada; si supera 20 ms, la Guia ho avisa.
- Nova funció `tempo.proposa_mapa_bpm` i botó **Proposa mapa** a la Guia:
  mostra N, BPM ajustat i si N és enter; no aplica cap mapa.
- Nou botó **Aplica BPM** a la Guia: aplica el BPM triat amb confirmació. Si
  hi ha un clip de tempo seleccionat, l’aplica a eixe clip sense moure
  fronteres; si no, avisa que substituirà el mapa per un sol clip.

### Afegit — Proposta i aplicació de mapa des de la Guia (2026-11-24)
- La Guia ràpida proposa un mapa d'un sol BPM per al rang d'anàlisi.
- Si ja hi ha mapa, substituïx només els clips del rang i conserva els de
  fora; si els marcadors no cauen en una frontera, rebutja la proposta.
- Nou botó **Aplica mapa**, amb confirmació i un sol pas de desfer.
- Sense mapa, proposa un clip de tota la WAV.
- Tests de la proposta, preservació i rebuig de rangs no alineats.

### Afegit — Transitori mínim a les opcions de Beats/Onsets (2026-11-24)
- El diàleg «Analitza BPM» incorpora **Transitori mínim (dB)**.
- Les propostes de la Guia i els onsets A–B el passen al detector quan és > 0.
- Es desa amb la resta d'opcions de beats; 0 = desactivat.

### Afegit — Gate de transitori opcional als onsets (2026-11-24)
- `detecta_onsets` accepta `transiente_db`: compara el RMS de 20 ms abans i
  després del candidat.
- Permet descartar soroll, tons sostinguts i cues sense atac.
- És opcional i no canvia el resultat per defecte.
- Test amb soroll i clic.

### Afegit — Prominència a les propostes de la Guia (2026-11-24)
- `tempo.proposa_onsets` accepta `prominencia_db`.
- La Guia ràpida aplica la prominència configurada a **Proposa inici** i
  **Proposa final**.

### Afegit — Prominència configurable a Onsets A–B (2026-11-24)
- El diàleg d'anàlisi de beats incorpora **Prominència mínima (dB)**.
- `Onsets A–B` la passa a `onsets_ab`; 0 = desactivada.
- Es desa amb les opcions de beats i amb el resultat de l'anàlisi.

### Afegit — Prominència mínima opcional als onsets (2026-11-24)
- `detecta_onsets` i `onsets_ab` accepten `prominencia_db` (opcional).
- El filtre compara el pic amb el percentil 90 del flux; permet descartar
  soroll o tons sostinguts.
- Test de regressió amb soroll blanc i llindar de 8 dB.

### Corregit — Rebuig explícit de float32 als onsets (2026-11-24)
- La comprovació de PCM16 es fa abans d'obrir el contingut amb `wave`.
- Un WAV float32 o un contenidor no suportat dona un error clar, no una
  llista buida silenciosa.

### Corregit — Format PCM16 explícit als onsets (2026-11-24)
- El detector d'onsets rebutja explícitament WAV que no siguen PCM16.
- `detecta_onsets` ja no convertix un error de format en una llista buida.
- Test de regressió amb un WAV PCM24.

### Corregit — Estèreo en oposició de fase als onsets (2026-11-24)
- L'envolupant d'onsets passa a mono amb **màxim del valor absolut dels
  canals**, no amb la mitjana. Un senyal `L = −R` ja no desapareix.
- Test de regressió amb dos clics en oposició de fase.

### Canviat — Onsets A–B amb context i marge (2026-11-24)
- `tempo.detecta_onsets` llig **50 ms de context previ** per tindre terra de
  soroll i refinar l'atac; el resultat continua filtrat estrictament dins
  `[inici, fi)`.
- Nova funció pura **`tempo.onsets_ab`**: inclou els onsets fins a **30 ms
  abans d'A**, perquè un atac confirmat amb snap no desaparega.
- **Onsets A–B** usa eixa funció; la resta de beats i downbeats no es toquen.
- El paràmetre `marge_inici` es desa amb l'anàlisi d'onsets.

### Canviat — Drag dels clips de tempo (2026-11-22)
- El **cos** d’un tram de tempo **interior** mou el bloc sencer: conserva
  durada, BPM, compàs i `N`. Els veïns dret i esquerre es recalculen.
- Les **vores interiors** continuen redimensionant una frontera; el cos mou
  el bloc sencer. Coexisteixen els dos gestos.
- El primer i l’últim tram no es mouen com a bloc perquè tenen l’inici o el
  final de la WAV ancorats. Amb només dos clips, no es pot moure cap bloc,
  però les vores interiors es poden redimensionar.
- Si el moviment deixaria un veí per davall d’un compàs, s’atura en eixe
  límit.

### Canviat — Tall de tempo amb Fin (2026-11-22)
- La drecera per **partir només el tempo** passa de **Enter** a **Fin**.
- **Enter** continua funcionant per a botons, combos i diàlegs que tenen la
  seua pròpia acció; ja no talla el tempo.
- `Fin` es pot reconfigurar a **Ajuda ▸ Configura les dreceres…**.

### Canviat — Dreceres TAP (2026-11-22)
- **T** continua fent TAP amb fronteres fixes.
- El **`.` del teclat numèric** ara fa **TAP→** (mòbil), no el TAP normal.
- El `.` de la fila superior continua sense ser drecera.

### Canviat — barra Treball més neta (2026-11-22)
- Trecs de la barra Treball els botons **«＋ Temps+Secció»** i **«＋ Marcador»**.
  La funcionalitat es conserva als menús i a les tecles **+**, **Enter** i **M**.

### Afegit — Tap tempo amb «.» del teclat numèric (2026-11-22)
- Nova drecera **`global.tap_numpad`** (es pot canviar a *Ajuda ▸ Dreceres*):
  el **`.` del teclat numèric** fa el mateix **tap tempo** que **`T`**, també
  amb **`,`** si el layout europeu envia la coma.
- Passa pel filtre d'esdeveniments, no per un `QShortcut`: **mentre s'escriu
  en un camp** (BPM, nom d'acord…) el punt s'hi escriu i **no** fa cap tap.
  El punt de la fila superior no hi és afectat.
- Regressió a `tests/test_pipeline.py` (`TapTempoTests`).

### Afegit — Beats al loop A–B (2026-11-22)
- Nou botó **«Beats A–B»** a la barra Treball. Analitza només el rang A–B
  seleccionat, no la WAV sencera.
- Reutilitza el diàleg de F7: permet triar **motor** (Nostre o Queen Mary),
  **sensibilitat 0–100**, mode (`només beats` o `BPM + beats + downbeats`) i
  pols percebuda.
- Retalla temporalment el loop (mínim 1 s), detecta i **fusiona** els beats
  dins `[A, B)`; els beats de fora es conserven.
- No mou fronteres ni aplica el BPM al transport: el BPM detectat només
  informa. El resultat es desa a `analisi_beats` i entra a l’undo.
- Regressió a `tests/test_pipeline.py`.

### Afegit — Onsets A–B (2026-11-22)
- Nou botó **«Onsets A–B»** al costat de «Beats A–B». Detecta **només
  onsets** dins del loop, sense calcula BPM ni compassos.
- Usa l'envolupant de flux d'energia amb llindar adaptatiu (sensibilitat de
  les opcions de beats) i una separació mínima de 50 ms.
- Els onsets es guarden com una **capa independent** dins `[A,B)`; no toquen
  els beats ni els downbeats. No aplica cap BPM.
- Eixos beats es pinten amb un **color propi** (`theme.TL_BEAT_ONSET`, lila)
  per no confondre'ls amb els beats detectats normals ni amb els downbeats.
- L'atac es refina a **resolució de mostra** (opcional; actiu a Onsets A–B)
  amb una envolupant de 12 ms i un llindar del 10 %. La sortida és estricta
  dins `[A,B)`: si l'atac comença abans d'A, no es marca.
- Onsets A–B accepta loops de **0,1–2 s**; els més llargs es rebutgen per
  limitar el cost de refinar cada onset.
- **Beats i onsets són capes independents**: generar beats no esborra els
  onsets, i generar onsets no toca els beats ni els downbeats. Si cauen al
  mateix instant, es dibuixen les dues línies amb colors semitransparents i
  el resultat es veu com una mescla.
- Regressió a `tests/test_pipeline.py`.

### Afegit — Metrònom: patrons «BPM percebuts» i «BPM interns» (2026-11-21)
- El selector de **patró** del metrònom incorpora dos modes nous, tots dos
  **sense accents**:
  - **BPM percebuts**: clica la **pols percebuda de cada tram** (`6/8` →
    negra amb punt, `4/4` → negra…). Fora del mapa, usa la pols derivada del
    compàs del transport.
  - **BPM interns**: clica **negres** (el BPM intern en negres/minut), sense
    exigir que la negra òmpliga el compàs; a `3/8` un clic pot caure a cavall
    de compàs.
- Tots dos respecten el mapa de tempo/compàs, el loop, qualsevol posició i la
  velocitat 0,5–3×. Canviar de patró no reinicia el reproductor.

### Corregit — BPM: refinament per fase i meitat/doble (2026-11-21)
- `tempo.detecta_bpm()` ja no decidix només per la graella de 0,25 BPM:
  usa un tempograma d'harmònics (DFT normalitzada) per a l'octava, la família
  meitat/doble i un refinament fi de BPM i fase.
- El **tempograma decidix l'octava**; la fase només refina les alternatives.
  No es promou el doble per densitat d'onsets: 90,6 no cau a 181,2 (train16)
  ni 174 a 87.
- `detecta_bpm()` usa el valor nominal del tempograma, no el de la suma de
  fase: 56,9 no es desvia a 57,4 (train7) i 187,7 no cau a 93,7 (train19).
- La detecció és independent del compàs i no es veu afectada pel silenci
  inicial/final.
- Verificat amb el tema de sessió a 110 BPM i variants generades amb `ffmpeg`
  a 120, 128, 140, 144,7 i 174 BPM: els resultats són els objectius.
- Verificat amb cançons reals: Foo Fighters 144,7; Otis 103,2; Radiohead 89,3;
  Commodores 65,7; Chemical Brothers 132; TOMA FREZZ 110.
- **Rang per defecte de la GUI ampliat de 60–180 a 40–200** (mín./màx. i
  botó «Valors recomanats»), amb OK de l'operador (2026-11-21). Això permet
  detectar 56,18 i 188,088 sense plegar-los a 112/94.
- **Gate d'octava en música llarga (>120 s)**: si el tempograma dona un pic
  >180 i la meitat (85–150) té almenys el 55 % de la puntuació, es tria la
  meitat. Corregix els falsos dobles de Gary Wright 195,9→97,9, Tina Turner
  195,3→97,6 i Bob Marley 193,8→96,8, sense tocar els clips de 60 s de MIREX
  (train19 continua 187,7).
- **Gate als trams amb context de cançó**: la detecció d'un tram de 24–40 s
  rep `context_s` (durada total) i `context_bpm` (transport); si el global és
  ~98 i el tram ~196, es plega a ~98. També cobrix el cas sense candidat mig
  al tempograma (Tina 140–170 s).
- **Unitat 6/8**: decisió: normalitzar a la **frontera d'aplicació**
  (`pipeline`/GUI), no al nucli `tempo`, que no coneix el compàs.
  `detecta_bpm` i `detecta_bpm_tram` accepten `beat_unit`: amb `negra_punt`,
  De res 55 → **82,5**; amb `negra`, 55. La GUI passa la unitat del tram
  objectiu; sense context, el nucli continua retornant el pols (55).
- **Trams 6/8**: `context_bpm` es convertix a unitat de pols abans del gate
  (82,5 / 1,5 = 55). El gate amb context accepta qualsevol ratio musical
  (×2, ×3, ÷2, ÷3…) i no només top>180. Els trams de De res passen de
  110→165 a **55→82,5**; Gary/Tina/Bob es mantenen 98/97,7/96,9.
- MIREX (20 temes): amb el rang per defecte **40–200**, **10/20 exactes** i
  **17/20 de família**; amb 60–180, 8/20 i 17/20.
- Regressions noves a `tests/test_pipeline.py` per a BPM fora de graella,
  tempo ràpid, octava 90,6, rang ample 56/188 i silenci final.
- `make check` complet: **1707 tests** (1 omès) i `pyflakes` net.

### Afegit — llançador de Windows (2026-11-20)
- `AUTO_CHORDS.bat`: equivalent a `AUTO_CHORDS.sh` per a Windows; posa
  `portable/win-dlls` al `PATH` i `PYTHONUTF8=1` abans de cridar
  `python -m app.main`, i usa el `.venv` si hi és (si no, `py`).
- El fitxer de bloqueig d'instància única (`auto_chords_single_instance_*.lock`)
  ja no apareix com a `??` en arrencar des del repo.

### Corregit — edicions de tempo amb `TramMapa` i unitat de pols (2026-11-20)
- Les edicions que lliguen `num`/`den`/`tipus` ara accepten tuples antigues de
  5 camps del motor/desfer i les converteixen a `TramMapa`; abans petaven amb
  `AttributeError: 'tuple' object has no attribute 'num'`.
- En `edita_tempo_objectiu`/`edita_n_compassos`, el compàs vell es guarda
  **abans** de resetar l'agrupació: així `_unitat_en_canvi_compas` compara
  realment el compàs vell amb el nou i recalcula la unitat de pols (abans la
  comparació sempre sortia igual i la unitat no es tornava a derivar).
- Regressionat a `tests/test_gui.py`.

### Corregit — flux de treball (6 greus) (2026-11-20)
- **F7 + Ctrl+Z** ja no esborra els beats detectats: _posa_beats_analisi() consolida
  la base d'undo després de set_beats/set_snap_beats (regla d'or #4).
- **«Desa com…»** activa del tot el projecte nou via _activa_projecte(); abans
  només canviava self.projecte/self.sortida i les edicions anaven a la carpeta vella.
- **«Sobreescriu»** rebutja l'operació si l'àudio obert és la còpia de treball
  del projecte (no envia mai a la paperera un fitxer de l'usuari).
- **Projecte amb mapa_tempo.csv invàlid** avisa de manera visible i restaura la
  sessió anterior en lloc de deixar la finestra a mig obrir.
- **Ctrl+E** no corre si ja hi ha una exportació en fil (isRunning()).
- **«Exporta la partitura…»** reescriu acords.csv/estructura_ABC.csv des del
  model viu (pipeline.desa_csvs_model()) abans de generar la partitura.
- Tests de regressió: tests/test_gui.py, tests/test_pipeline.py.

### Corregit — revisió del flux i documentació multiplataforma (2026-11-20)
- El test de `Ctrl+E` durant una exportació en fil ja no deixa una `_Feina`
  falsa sense `wait()`; la suite pot acabar neta.
- `Exporta la partitura…` també rebutja l'operació si hi ha una exportació
  asíncrona en curs, per no escriure els CSV alhora.
- `_audio_dins_projecte()` resol enllaços i normalitza majúscules/minúscules
  abans de decidir si un àudio és dins del projecte.
- `AUTO_CHORDS.bat` conserva el codi de retorn en eixir del `setlocal`.
- `ARBRE_DIRECTORIS.md` i `docs/COMPONENTS_I_VERSIONS.md` es generen només amb
  fitxers versionats i rutes amb `/`, de manera que `make docs-check` és estable
  a Linux, macOS i Windows.
- `make docs` no reescriu l'ODS si el contingut ja és equivalent.
- Verificació local: `make check` amb **1681 tests** (1 omès) i `pyflakes` net.

### Millora — tooltips i infobox centralitzada (2026-11-22)
- Botons de la franja Editor amb icones (Fix, Mobil, x2, /2, Aplica, Ajusta).
- Tooltips afegits a tots els controls sense cobertura dels dialegs.
- Nou InfoDialogMixin: linia d'informacio a baix de cada dialeg modal.
- Dreceres de l'infobox corregides (Desfer, Refer, Reanomena).
- Terminologia unificada: recalc fix/mobil en minuscula.

### Corregit — dialeg de dreceres (2026-11-22)
- El dialeg "Dreceres de teclat" (nomes info) ara es un QDialog amb
  QTextEdit amb scroll, en lloc d'un QMessageBox que es tallava.
- La taula de l'editable te barra de scroll sempre visible i alcada maxima 320.
- restaura() descarta la geometria desada si no cap a la pantalla.

### Estat — versió estable i punt de recuperació
- Aquesta versió es considera **estable almenys a Linux** i queda com a
  **punt de recuperació** per a futures iteracions.
- No implica que macOS i Windows estiguen validats amb el mateix nivell; la
  estabilitat multi-SO continua pendent de verificació.
- Recull la feina de la línia 0.9.3 i els ajustos de tempo, quadratura i
  exportació fets fins al 2026-11-18.

### Corregit — «BPM…» obri el selector de decimals (2026-11-18)
- El botó **BPM…** de la barra de transport connectava el senyal `clicked`
  directament i rebia el booleà de Qt com a `decimals`, de manera que aplicava
  **0 decimals** sense obrir cap diàleg.
- Ara passa `None` explícitament i obri el selector **Sense decimals / 1
  decimal / 2 decimals**; si es cancel·la, no toca el mapa.
- Regressió afegida per comprovar que el diàleg s'obri i que el valor triat
  arriba a `visor.quantitza_bpm()`.

### Canviat — franja Editor: recalc fix i mòbil per camp (2026-11-18)
- A la franja Editor dels clips de tempo, **BPM**, **Compàs** i **N** tenen
  ara dos botons: **`[]`** (recalc fix, conserva les fronteres) i **`->`**
  (recalc mòbil, mou la frontera compartida amb el veí).
- Els `[]` apliquen el camp exacte: en canviar `4/4 N=14` a `7/4`, el N passa
  a **8** i el BPM no canvia; les fronteres `ini/fi` no es mouen. Si el camp
  exacte no permet un N enter a l’interior, es rebutja amb un avís.
- **Agrupació** conserva un sol **`Aplica`**, perquè no recalcula tempo.
- El **`Aplica` general** i **`Ajusta`** es mantenen.
- A l’últim clip, els botons `->` de BPM, Compàs i N queden desactivats perquè
  la fi de la WAV no es pot moure; els `[]` continuen disponibles.

### Afegit — selector de pols percebuda a «Analitza beats, downbeats i BPM» (2026-11-18)
- El diàleg de F7 proposa automàticament la unitat de pols segons el compàs
  (`6/8` → negra amb punt, `4/4` → negra, etc.) i mostra quin és el BPM
  percebut equivalent a l’intern.
- L’usuari pot canviar la pols a negra, negra amb punt, corxera… abans de
  detectar; la tria s’envia al motor QM i afecta `bpb`/`inputtempo`.
- La pols triada es desa amb les opcions de beats i queda reflectida al
  diagnòstic de `analisi_beats`.

### Corregit — QM amb la unitat de pols del compàs (2026-11-18)
- QM ara rep una parella coherent de `bpb` i `inputtempo`: `bpb` és el nombre
  de beats QM per compàs i `inputtempo` el BPM d’eixos beats, calculats a partir
  de la unitat de pols del clip.
- En `6/8` amb negra amb punt i 120 negres/minut interns, QM rep `bpb=2` i
  `inputtempo=80` (abans rebia `bpb=6` i `120`).
- El BPM que retorna QM es torna a convertir a negres/minut abans de guardar-lo.
- S’aplica a F7 i a **Beats del clip**; si la unitat no cap al rang 2–16 de QM,
  es fa el fallback a la unitat del denominador o a `qm-tempotracker` sense bars.

### Afegit — «Beats del clip»: anàlisi QM del tram seleccionat (2026-11-18)
- Nou botó **Beats del clip** a la barra superior. Analitza amb **Queen Mary
  només el rang del clip de tempo seleccionat**, no tota la WAV.
- Els beats/downbeats detectats es desplacen a temps absoluts i se substitueixen
  només dins d’eixe rang; la resta de beats del tema es conserva.
- El resultat actualitza les línies del visor, el Snap QM i
  `analisi_beats` del projecte, sense tocar el mapa de tempo ni aplicar cap BPM.
- Si no hi ha cap clip de tempo seleccionat, el botó ho indica i no analitza res.

### Canviat — BPM percebut a «Quadra els extrems de la WAV» (2026-11-18)
- El diàleg mostra i edita el **BPM en la unitat de pols** de cada extrem
  (`negra`, `negra amb punt`, `blanca`, `corxera`…), no només el BPM intern en
  negres/minut.
- Cada costat té el seu selector d’unitat; canviar-lo conserva el tempo intern
  i actualitza el número visible. Editar el número recalcula el BPM intern i
  el pla de quadratura (N, durada objectiu i retall/silenci).
- La unitat triada es propaga al tram d’introducció i al tram de cua del model;
  si no encaixa amb el compàs, el diàleg rebutja el pla amb un missatge clar.
- La previsualització mostra el BPM percebut i l’intern per a cada extrem.

### Corregit — cua fraccionària de l’últim clip al motor de talls QM (2026-11-18)
- El motor de candidats de `tall_qm` ara afig una opció específica per al
  costat dret de l’últim clip: conserva el BPM i el compàs del clip i deixa
  `N` fraccionari, sense obligar a buscar un nombre enter.
- Si l’esquerra té una única opció i la dreta és l’últim clip, el tall
  s’aplica sense obrir `DialegTallQM`; la cua resultant pot tindre un `N` com
  `48.696` i conservar el BPM local.
- El comportament també s’aplica al camí de graella sense beats QM.
- Regressions afegides per al motor pur i per al tall complet sense diàleg.

### Afegit — metrònom amb beats QM sense accents (2026-11-18)
- El selector de patró del metrònom incorpora **Beats QM**: marca els instants
  detectats per QM (`analisi_beats.beats`) un a un i **sense accents**.
- No depén de la graella del mapa de tempo: si els beats QM no hi coincideixen,
  el clic sona igualment en l’instant detectat.
- Si no hi ha beats QM, el mode no genera clics i ho indica al log; la resta de
  patrons (Auto, Compàs, Temps i Grup) no canvien.
- El clic respecta el volum, el loop, la posició de reproducció i la velocitat
  (factor), com la resta de patrons.

### Canviat — x2 i ÷2 mantenen N enter amb recalc fix (2026-11-18)
- Quan `x2` o `/2` donen un N fraccionari en un clip interior, s’arredoneix
  N a l’enter més pròxim i s’ajusta el BPM perquè les fronteres continuen
  fixes; el log indica el BPM real aplicat.
- Si N ja és enter, el factor s’aplica exactament.

### Afegit — N amb QM infereix el compàs i botons x2/÷2 (2026-11-18)
- Amb **Snap Beats QM**, canviar N ja no valida només el compàs actual: el
  motor busca el compàs que fa encaixar N amb els beats. Un clip `4/4 N=14`
  amb 56 beats, en posar `N=8`, passa a **7/4**.
- La franja Editor incorpora **`x2`** i **`/2`** per doblar o dividir el BPM
  amb **recalc fix** (fronteres fixes i N recalculat).
- Les proves cobreixen la inferència QM i els dos factors.

### Canviat — taula única de pols percebuda (2026-11-18)
- La unitat per defecte ja no depén de `6/9/12` ni de l’agrupació:
  - `x/8`: només `3/8`, `6/8`, `9/8`, `12/8` → negra amb punt; la resta → corxera.
  - `x/4`: sempre negra.
  - `x/2`: sempre blanca.
  - `x/16`: sempre semicorxera.
- Afecta els valors per defecte de BPM percebut, QM, TAP, mapa de tempo,
  metrònom i exportació. Una unitat explícita del tram continua manant.
- Actualitzats els tests de `bpm_unit`, `mapa_tempo` i `tempo_map`.

### Canviat — recalc fix amb adaptació de BPM/Compàs/N (2026-11-18)
- `[]` BPM: BPM exacte; busca N enter i compàs que encaixen. Si no n’hi ha,
  rebutja sense tocar res.
- `[]` Compàs: compàs exacte; ajusta N a l’enter més pròxim i recalcula BPM si
  cal.
- `[]` N: N exacte; busca un compàs que conserve el BPM actual; si no n’hi ha,
  conserva el compàs i recalcula el BPM.
- `x2`/`/2` usen la mateixa lògica del BPM fix.
- QM no intervé en estos recàlculs.

### Canviat — en canviar compàs, la unitat percebuda es recalcula sempre (2026-11-18)
- Si un clip passa de `6/8` a `4/4`, la unitat passa de la que corresponga a
  `6/8` a **negra**; si passa a `7/4`, també a **negra**; si passa a `12/8`,
  a **negra amb punt**.
- Una unitat explícita ja no es conserva en canviar de compàs: es recalcula
  segons la taula de pols percebuda.
- Amb unitat derivada es conserva el BPM visible (Cas B); amb unitat explícita
  es conserva el BPM intern i canvia el número percebut.

### Canviat — QM només als Talls QM (2026-11-18)
- BPM, Compàs, N, `[]`, `->`, `x2`, `/2`, `Aplica` general i `Ajusta` ja **no
  consulten ni validen QM**.
- QM continua actiu als **Talls QM** (`+`, intro i talls normals), inclosa la
  cua final, quan **Snap = Beats QM** i hi ha beats detectats.
- `F7` i **Beats del clip** continuen generant/mostrant els beats QM.

### Canviat — canvi de compàs reseteja agrupació i pols (2026-11-18)
- En canviar el compàs d’un clip de tempo, l’agrupació i la unitat percebuda
  (`beat_unit`) es recalculen sempre amb els valors per defecte del compàs nou.
- S’aplica a tots els camins: editor, `[]`/`->`, BPM/Compàs/N, `Ajusta`,
  arrossegament de fronteres, `edita_tempo_objectiu`, `edita_n_compassos` i
  els recalculs interns.
- Una agrupació explícita antiga no es conserva si el compàs canvia.

### Afegit — segon TAP tempo amb frontera mòbil (2026-11-18)
- Es manté el **TAP** normal: BPM i N amb les fronteres fixes; el N de
  l’últim clip també es manté enter.
- Nou **TAP→**: BPM exacte; mou el `fi` del clip seleccionat a la línia de
  compàs més pròxima amb el BPM nou, recalcula N i desplaça l’inici del veí.
  Si el clip és l’últim, la fi de la WAV no es mou i N queda fraccionari.
- Les dues sessions comparteixen la mediana robusta, el límit de 2 s i un sol
  undo per sessió.

## [0.9.3] — 2026-11-16

### Afegit — marcadors «Inici» i «Final» de la quadratura (2026-11-18)
- En aplicar la quadratura, s’afig un marcador **`inici`** al temps 1 i/o un
  marcador **`final`** a l'inici de la cua, amb text visible al timeline.
- Els marcadors poden caure als extrems `0` i `durada` (només la quadratura els
  crea ahí; `M` continua refusant els extrems).
- Els tipus de marcador es conserven en desar, en desfer/refer i en editar
  l’àudio.

### Canviat — accessos directes i textos clars per quadrar extrems (2026-11-18)
- Afegits a la barra **Treball** els botons **Ajusta inici WAV** i **Ajusta
  final WAV**; obrin `DialegQuadratura` amb només la part corresponent activa.
- El rotatori de la caixa d’informació explica estos botons i les opcions del
  diàleg (temps 1, final de la música, cua, presets i previsualització).
- Textos del diàleg reescrits per a músics: «On comença la cançó», «Quants
  compassos abans de la cançó», «Conserva el so i afig silenci», «Retalla el
  tros sobrant», «Conserva tota la cua i afig silenci», etc.

### Corregit — la llista de marcadors segueix la quadratura i l’undo (2026-11-18)
- En aplicar inici/final, els marcadors **Inici/Final** apareixen també a la
  llista de marcadors, no només al timeline.
- En desfer/refer es refresca la llista i es conserven els tipus `inici`/`final`
  al CSV i a l’estat del projecte.

### Canviat — recalcul musical: un camp, QM hard i N mana OFF (2026-11-18)
- La franja Editor recalcula els camps que no s’han tocat si només canvies
  BPM, compàs o N: prioritat **compàs > BPM > N**, amb la referència com a
  desempat.
- `N mana` ara està **desactivat per defecte** al diàleg del tram.
- Amb **Snap = Beats QM**, els beats són una **restricció dura** per a Editor,
  TAP, talls, fronteres i diàlegs: compàs i N han de quadrar amb els beats.
- Sense Snap QM, els beats no intervenen.
- El `+` torna a recalcular sempre els dos costats amb la referència del clip,
  com a `v0.9.1`, en lloc de provar primer una partició sense recalcul.

### Canviat — el tall final és el cursor i la cua es calcula allà (2026-11-18)
- En obrir `Ajusta final WAV`, el punt de tall per defecte és el cursor.
- La previsualització diu quants segons queden fins al final, quants compassos
  hi caben amb el compàs/BPM triats i quin serà el `N` final.
- L’usuari pot canviar lliurement `N`, `BPM` i compàs de la cua; el tall no es
  mou. En aplicar, la cançó s’allarga o s’escurça pel final.
- Els clips de tempo que quedaven després del tall s’eliminen; només queda el
  tram normal anterior + el tram final de cua.

### Afegit — progrés visible durant l’anàlisi (2026-11-18)
- En analitzar acords/estructura o beats QM, s’obri una finestra de progrés
  modal («Auto Chords — treballant») a més de la barra d’estat.
- Evita que l’app semble penjada mentre els plugins triguen; els botons queden
  desactivats i la finestra es tanca en acabar o fallar.

### Canviat — el «+» tampoc pregunta si el tall QM és clar (2026-11-18)
- Amb Snap Beats QM, si el cursor cau sobre un beat detectat i el costat
  esquerre queda a prop d'un `N` enter, es talla directament amb el BPM i
  compàs del clip.
- El costat dret, si és l'últim clip, conserva eixe BPM/compàs i pot quedar
  amb `N` fraccionari.
- El diàleg QM queda només per als talls on l'esquerra no és clara.

### Canviat — el «+» no pregunta si el tall ja és de compàs (2026-11-18)
- Abans de obrir el diàleg QM, si el cursor cau en una línia de compàs del
  clip actual i els dos costats queden amb `N` enter, es parteix directament
  conservant BPM i compàs.
- Així un tall clar `4/4 N=4` no demana res; el diàleg QM queda només per als
  talls ambigüits.

### Canviat — el TAP mana i l’últim clip pot ser fraccionari (2026-11-18)
- El TAP ja no consulta ni bloqueja per QM: sempre aplica el BPM percebut.
- L’últim clip de tempo pot quedar amb `N` fraccionari perquè el final de la
  WAV és fix; la resta de clips continuen exigint `N` enter. L’excepció val per
  a totes les edicions de la GUI (Editor, TAP, fronteres, talls, `+` i diàlegs).
- Ajustat el contracte §13.4 i els normalitzadors per a esta excepció.

### Canviat — el tall final deixa només el clip final (2026-11-18)
- En aplicar `Ajusta final WAV`, a partir del punt de tall es descarten els
  clips d’acords i seccions que hi havia (es retallen els que creuen el punt)
  i només queda un clip final buit (`N`) fins al nou final de la WAV.
- Es mantenen els trams de tempo: tram normal a l’esquerra + tram de cua.

### Canviat — el final es quadra com una cua independent (2026-11-18)
- `Ajusta final WAV` ara demana **on s’acaba la música** i quants compassos
  de **cua** es volen. L’app talla l’últim tram exactament en eixe
  punt, recalcula el tram normal de l’esquerra a compassos sencers i deixa el
  tram final de cua; després ajusta la WAV pel final.
- `N final` passa a ser el nombre de compassos **de la cua** (1, 2…), no el
  total del tram de tempo.
- El marcador **Final** es posa a l’inici de la cua, igual que **Inici** es
  posa al temps 1.
- El **BPM i el compàs de la cua** són editables, com els de l’inici; el tram
  normal de l’esquerra es recalcula perquè tinga compassos sencers.
- Presets i previsualització actualitzats; el cas real amb 6 s de cua dona
  **1–2 compassos**, no 67.

### Corregit — quadratura final rebutjada i 74 compassos per defecte (2026-11-18)
- El final es rebutjava falsament perquè comparava el BPM exacte del tram amb
  el valor arrodonit que mostrava el camp de només lectura.
- `ceil`/`floor` ara toleren el soroll de coma flotant: un final que ja és
  exactament `73` compassos no es convertix en `74`.
- Regressions amb el cas real `68.617874 BPM` / `258.856471 s`.
- El diàleg mostra com a `N final` els **compassos de cua** i la previsualització
  separa l’objectiu del resultat real.

### Corregit — els beats QM es desplacen amb l’àudio (2026-11-18)
- En afegir/retallar al inici, els beats i downbeats QM es desplacen el mateix
  `Δ` que l’àudio; en retallar el final s’eliminen els que queden fora.
- També s’actualitza la còpia del projecte (`analisi_beats`), no només la línia
  visual, i tot entra al mateix `Ctrl+Z`/`Ctrl+Y`.

### Corregit — primer play desincronitzat amb l’ona (2026-11-18)
- La primera reproducció tardava perquè `_mono_bytes()` tornava a convertir
  estèreo→mono; el rellotge del cursor ja havia començat a córrer. Ara reutilitza
  la mescla mono que `llegeix_wav()` ja calcula per a la forma d’ona.
- El primer play queda alineat; els següents ja ho estaven perquè el buffer
  quedava cachejat.

### Corregit — reproducció desincronitzada després d’editar la WAV (2026-11-18)
- En editar o desfer una edició d’extrems, s’invalida el PCM mono cachejat i
  els buffers de velocitat. Abans es continuava reproduint l’àudio anterior:
  es veia el silenci nou a la representació, però no se sentia.
- La invalidació també s’aplica en restaurar un snapshot d’undo.

### Afegit — quadratura guiada dels extrems a compassos sencers (2026-11-18)
- Nou diàleg **`Edita ▸ Quadra els extrems de la WAV…`** per ajustar el bloc
  inicial (silenci, anacrusi, introducció o aplaudiments) i el final (cua o
  aplaudiments) a `N` compassos sencers, amb presets `ceil`/`floor`, `N=0`,
  valor manual i protecció del darrer temps fort.
- El càlcul és a mostra (`round` a 44,1/48 kHz), treballa només sobre la còpia
  WAV i fa una sola escriptura atòmica amb fades de 4 ms.
- Acords, seccions, mapa de tempo i marcadors es desplacen/retallen junts;
  WAV + model + CSVs formen **un sol `Ctrl+Z`/`Ctrl+Y`**. Si una validació
  falla, no es modifica res.
- Previsualització en viu de segons/mostres, durada nova i compassos/BPM.

### Canviat — `3/8` amb pols de negra amb punt (2026-11-17)
- `3/8` ara deriva **una sola pols de negra amb punt** (`negra_punt`) en
  lloc de tres corxeres: 1 pols per compàs i BPM visible a 1,5 negres per pols.
  Afecta la unitat per defecte del clip, el TAP, la graella de pols, el CSV
  quan `beat_unit` és buit i l'exportació MIDI/MusicXML.
- Una agrupació explícita que no siga de 3 (p. ex. `1+1+1`) continua derivant
  `corxera`, i una `beat_unit` explícita sempre mana.
- Reconcilia el canvi anterior del 2026-11-16 («`3/8` simple triple →
  corxera») amb esta decisió de producte; el metrònom continua clicant el
  denominador (3 corxeres) amb accent al pols de negra amb punt.

### Corregit — numeració de la graella en x/8 i x/16 (2026-11-16)
- La numeració del regle usava el BPM intern com si tots els compassos foren
  `x/4`: en `6/8` la línia de compàs sortia cada dos compassos (efecte `12/8`),
  i en `x/16` pitjor. Ara `fmt_pos` usa el `TempoMap` també quan el mapa és
  constant, i les divisions manuals i el snap entenen les figures absolutes
  (`negra`, `corxera`…) sobre qualsevol denominador.
- El rètol de mode del regle mostra el compàs del mapa (`6/8`, `12/8`…) i no
  un transport `4/4` alié.

### Canviat — rubato només de notació (2026-11-18)
- Eliminat `AVIS_APROXIMACIO.txt` de l’exportació: el rubato no canvia BPM,
  compassos ni graella i no ha de generar cap avís d’aproximació.
- Alineats `README.md`, `docs/ESQUEMA_UI.md` i `docs/REGLES_DE_LA_APP.md`:
  `tipus=rubato` només afecta la notació/exportació.

### Netejat — restes internes de trams «en segons» (2026-11-18)
- Eliminats `Tram.lliure`, `TempoMap.es_lliure` i les branques de graella /
  validació que tractaven trams amb `num/den = 0/0`.
- `Tram` també rebutja compàs no positiu; no queda cap camí intern que puga
  crear un tram «en segons».

### Corregit — caixa d’informació: dreceres configurables i rotació (2026-11-18)
- El rotatori de consells mostra les dreceres reals de `_valor_drecera` per a
  play, TAP, eina, copiar/retallar/enganxar, duplicar, desfer/refer,
  reanomenar, eliminar, Esc i nudge.
- La rotació real és de **8 s**; actualitzats el docstring i
  `docs/ESQUEMA_UI.md`, que deien 14 s.

### Canviat — `0/0` i «en segons» fora del model (2026-11-18)
- `valida_tempo`, el parseig de la barra i `TempoMap` rebutgen `0/0`. El
  rubato és només `tipus=rubato` amb un compàs normal.
- El normalitzador d’entrades antigues amb `0/0` el repara a `4/4` amb un BPM
  vàlid; ja no es conserva cap tram «en segons».
- L’avaluador ja no convertix les anotacions de rubato a `0/0`.

### Corregit — fuita de widgets en recarregar el visor (2026-11-18)
- `_carrega_visor` tanca i elimina el visor anterior abans de crear-ne un de
  nou; els widgets vells ja no s’acumulen a `_stack`.
- El placeholder es crea una sola vegada i es reutilitza; tampoc no s’acumulen
  pàgines buides.

### Corregit — transport independent del clip seleccionat (2026-11-18)
- Afegits `_transport_vals()`, `_transport_bpm()`, `_transport_bpb()` i
  `_transport_beat_type()`: llegixen sempre el **tram 0**, no els camps de la
  barra, que poden mostrar el clip seleccionat.
- Analitza, Exporta, la recàrrega del visor i el desat del `.acproj` usen eixa
  referència de transport. La barra continua editant el clip seleccionat.
- Eliminat el pegat específic de `projecte_ui`.

### Tret — enganxar sense snap (`Ctrl+Alt+V`) (2026-11-18)
- Eliminada l’opció d’enganxar saltant-se el snap i la drecera `Ctrl+Alt+V`,
  que no era abastable. `Ctrl+V` sempre aplica el snap normal.

### Corregit — BPM decimal a la guia HTML (2026-11-17)
- La capçalera de `guia_acords.html` ja no trunca el BPM amb `%d`: `82.5`
  es conserva com a `82.5 BPM`, i `llegeix_bpm_bpb_de_guia` el recupera
  sense perdre decimals.

### Corregit — validació de BPM, N i referència de fronteres (2026-11-17)
- `TramMapa` rebutja BPM fora de **30–350**.
- `normalitza_trams_map` valida `N` enter de manera **estricta**; si no hi ha
  cap combinació vàlida, rebutja el mapa amb error clar en lloc de deixar un
  `N` fraccionari.
- `_recalcula_costats` prova els candidats alternatius quan el millor no
  encaixa amb la `beat_unit`, abans de conservar el valor anterior.
- `mou_frontera_retempo(..., ref_base=None)` usa el clip a l’esquerra del
  seleccionat com a referència, segons §13.5.
- Les còpies trencades del visor amb BPM 0 es reparen amb el transport; els
  mapes desats invàlids es rebutgen.

### Corregit — acords.csv en notació canònica (2026-11-17)
- `desa_acords_csv` normalitza cada xifrat amb `saneja_nom_acord` abans
  d’escriure (`Am` → `A-`, `Cmaj7` → `CMaj7`). Així el CSV i els WAVs
  exportats coincidixen amb MusicXML.
- Quan l’anàlisi no aplica cap opció de neteja, el CSV també es reescriu en
  notació canònica; la caché crua de l’anàlisi es conserva sense tocar.

### Corregit — exportació d’estructura amb mapa viu i denominador (2026-11-17)
- `exporta_total` passa `mapa_viu` i `den` a `desa_abc_csv` i `fer_abc`, tant
  si l’estructura ve del model viu com de `segments.csv`.
- Així `estructura_ABC.csv` calcula `compas_ini`/`compas_fi` amb el mapa i el
  compàs correctes; abans podia assumir tempo constant i `4/4`.

### Corregit — graella pulse i metrònom ancorats al compàs (2026-11-17)
- La graella `pulse` comença cada tram a l’inici del seu compàs, no en
  múltiples globals de `q=0`. Així un mapa `5/8 → 6/8` no desplaça les línies
  de negra amb punt 0,5 negres.
- El metrònom amb unitat explícita recorre els compassos del mapa i hi ancorà
  els clics; els accents de compàs i grup no canvien.

### Corregit — conversions C.B ↔ segons segons el compàs (2026-11-17)
- Les conversions `C.B ↔ segons` ara usen el **denominador** del compàs:
  `6/8` → cada temps és una corxera; `2/2` → una blanca. Abans s'assumia
  sempre una negra, i `6/8`/`2/2` donaven el doble o la meitat.
- Eliminat el truncament a **60 s** de `temps_ui._cb_a_secs`.
- Unificades les conversions a `app/temps_ui.py`; el fallback de `visor.py`
  i `_fmt_compas` les usen també.

### Canviat — el detector de beats rep la unitat de pols (2026-11-17)
- `beats_a_trams` ara rep `beat_unit` i calcula quants beats detectats hi ha
  per compàs (`beats_per_bar = bq / factor(beat_unit)`), en lloc d'assumir que
  tots els beats són negres.
- `mapa_tempo_automatic`, `detecta_tempo_per_trams` i `FilTempoTrams`
  transporten eixa unitat; per defecte s'usa la del compàs.
- El diàleg **«Detecta el tempo per trams»** té un selector **«Pols que segueix
  el detector»** filtrat per les unitats que encaixen en el compàs. En `3/8`
  es pot triar corxera (3 per compàs) o negra amb punt (1 per compàs); en
  `2/2`, blanca (2) o negra (4).
- El BPM intern continua calculant-se en negres/minut.

### Corregit — beats_a_trams en compassos 2/2 i blocs enters (2026-11-17)
- Els blocs de `beats_a_trams` ja no assumixen que cada beat siga un temps del
  denominador: trien el primer nombre de compassos que equival a un nombre
  enter de negres. Així `2/2` amb `cada_compassos=1` dona 120 BPM i no 240,
  i `3/8` continua agrupant dos compassos per bloc.
- El fallback de pocs beats usa el BPM dels beats seguits, no el compàs.

### Corregit — canvi de compàs amb Enter/Aplica a l'Editor (2026-11-17)
- Canviar el compàs amb el botó general **Aplica** o **Enter** ja aplica el
  **Cas B**: conserva el BPM visible, deriva la unitat nova (si era
  automàtica) i recalcula el BPM intern. Abans es quedava la unitat vella i el
  BPM intern del camp, i no coincidia amb el botó petit de **Compàs**.
- Si la unitat era explícita, es respecta.

### Canviat — diàleg del tram reduït a informació + recalcul fix (2026-11-17)
- El diàleg de doble clic d’un tram de tempo ja no edita el mapa: mostra la
  **informació del clip** i un únic bloc **Recalcul fix** amb N, compàs, BPM,
  la casella **N mana** i el botó **Recalcula**.
- Eliminats del diàleg el **recalcul mòbil**, les opcions (Beats QM, Segons,
  Unitat, Canviar compàs, N fix, En segons, Silencia avís), el Beat/TAP, el
  canvi d’unitat, «Mantenir la pulsació», les alternatives, «Escolta la
  proposta», «Ajusta» i OK/Cancel. El recalcul s’aplica amb **un sol desfer**;
  el botó final és **Tanca**.
- El recalcul mòbil continua a la franja Editor i arrossegant les fronteres.
- El recalcul fix respecta els camps N i compàs; usa els beats QM si n’hi ha.

### Corregit — metrònom en compassos x/16 (2026-11-17)
- El camí de mapa variable o amb agrupació explícita recorre la graella a
  **1/16** (0,25 negres) en lloc de 0,5. Així `4/16`, `6/16`, `7/16` i
  `12/16` fan tots els clics del denominador; abans se'n perdia la meitat.
- Afegit un test de regressió per a `4/16`, `6/16` i `7/16` amb agrupació
  explícita.

### Canviat — carpetes antigues: esborrar i crear nou, sense migració (2026-11-17)
- En obrir un WAV amb una carpeta `AUTOCHORDS_<nom>/` que no conté un
  projecte carregable, l'app avisa que **no hi ha retrocompatibilitat** i
  oferix **enviar la carpeta a la paperera i crear un projecte nou** o
  cancel·lar. No s'importen CSVs ni es migra cap dada.
- Eliminada `importa_autochords()` i la lògica de migració *in situ*.
- `Projecte.crea()` ja no accepta carpetes amb contingut ni paràmetres de
  migració; sempre crea un projecte nou net.

### Tret — format intern de tupla completa de 8 camps (2026-11-17)
- Eliminades `a_tupla_completa` i `a_tuples_complets`: no s'usaven al flux de
  l'app i no es vol mantindre compatibilitat amb formats interns antics.
- `des_de_tupla` accepta només `TramMapa`/objectes amb atributs o tuples de
  **5 camps** `(ini, fi, bpm, num, den)`; les tuples més llargues es rebutgen
  amb un error clar. Les metadades viatgen en `TramMapa` o en columnes de CSV.

### Corregit — N enter i metadades a l'edició d'àudio (2026-11-17)
- Retallar o afegir silenci als extrems ja no deixa cap tram de tempo amb `N`
  fraccionari: les fronteres temporals es mantenen i el BPM es recalcula
  perquè `N` siga enter (si no hi ha cap BPM vàlid, l'operació es rebutja).
- L'edició d'àudio conserva `tipus`, `agrupacio` i `beat_unit`; si el retall
  elimina el primer tram, el nou primer tram pren la unitat del tram que
  sobreviu, no la del tram esborrat.

### Corregit — metadades en recalcul fix, duplicar i eliminar tempo (2026-11-17)
- El «Recalcul fix», duplicar una selecció i eliminar trams de tempo ja no
  perden `tipus` (rubato), `agrupacio` ni `beat_unit` en passar per funcions
  que retornen 5 tuples; el resultat es reenganxa amb el mapa original.
- En duplicar un bloc de tempo, la còpia hereta les metadades del bloc
  d'origen desplaçades a la seua posició.
- El `N` continua derivant-se de la durada i el compàs resultants; no es copia
  cegament el valor antic.

### Tret — diàleg global «Mapa de tempo i compàs» (2026-11-17)
- Eliminat `DialegTempoMapa` i l'acció «Analitza ▸ Mapa de tempo i compàs…».
  L'edició del mapa continua pel visor: tram seleccionat + «Ajusta», afegir
  tram de tempo/compàs, partir/eliminar clips i arrossegar fronteres.

### Corregit — Desfer als quatre botons «Aplica» de l'Editor (2026-11-17)
- Els botons individuals `BPM`, `Compàs`, `Agrupació` i `N` obrin una operació
  d'undo pròpia; cada clic es pot desfer amb `Ctrl+Z`.
- Si l'aplicació falla o no canvia res, no es crea cap pas d'undo ni queda cap
  marca `_undo_pending` penjada.
- Els camins de partir/fusionar acords i seccions, i les edicions de l'Editor
  que poden fallar amb `ValueError`, tanquen sempre l'operació amb
  `finally: _undo_commit()`; un error ja no bloqueja el Desfer següent.

### Canviat — agrupació explícita a l'Editor i purga d'offset (2026-11-17)
- La franja Editor té un **Aplica** propi per a **Agrupació**; canviar-la només
  actualitza eixa variable i, si la unitat era automàtica, deriva la pols
  corresponent.
- Suggeriments d'agrupació per als compassos irregulars (`5/8`, `7/8`, `8/8`,
  `10/8`, `11/8`, `5/4`, `7/4`); no s'imposa cap agrupació universal.
- Tret l'**offset de tempo** del model, la UI, `TimelineView`, el pipeline de
  derivats, l'exportació i la construcció de `TempoMap`: el compàs 1 sempre és
  a **0 s**. També s'ha tret del detector per trams, `FilTempoTrams`, `Feina`
  i l'avaluador; l'alineació del primer beat queda com a detall intern de la
  detecció. `tempo_map` i `audio_edit` ja no tenen offset de compàs.
- Corregida una crida latent amb `offset` a la neteja d'acords d'un rang A–B
  quan el snap estava actiu; ara `_snap_a_graella` rep només els paràmetres
  vigents.
- Corregida la prova de MusicXML `test_canvi_de_compas`: els events van en
  negres i el mapa en segons; ara el canvi `4/4 → 3/4` s'exporta al compàs 3.
- En canviar el compàs des de la franja Editor, l'agrupació passa al valor per
  defecte del compàs nou (`7/8` → `7`, `3/4` → `3`, etc.).
- `5/8`, `7/8` i `8/8` tenen agrupació per defecte `5`, `7` i `8`, a
  corxera; les agrupacions irregulars (`3+2`, `2+2+3`, `3+3+2`…) queden com a
  tries explícites.
- El regle evita repetir la mateixa etiqueta en línies consecutives; això
  elimina els casos de `7.1 7.1 7.1` que podien aparéixer en alguns zooms.

### Canviat — unitats de pols per a tots els compassos acceptats (2026-11-16)
- Afegides `rodona_punt`, `blanca_punt` i `corxera_punt` a `bpm_unit`, i la
  derivació de la pols ara té en compte `6/9/12` amb **qualsevol** denominador
  (`6/4` = blanca amb punt, `6/16` = corxera amb punt, `6/2` = rodona amb punt).
- `3/8` ja no es tracta com a compost: és simple triple i la pols és la corxera.
- `agrupacio_compas` agrupa en `3+3…` tots els compostos, no només els `x/8`;
  el metrònom i la graella reben els accents correctes.
- Nova recerca completa: `docs/recerca/TAULA_COMPASSOS_X_X.md` (48 compassos
  acceptats, BPM intern/percebut, pols, clics i exportació).

### Canviat — Cas B per defecte en canviar el compàs (2026-11-16)
- En canviar només el **compàs** des de la franja Editor o el diàleg del clip,
  per defecte es conserva el **BPM visible** (la pulsació) i es recalcula el
  BPM intern. Exemple: `4/4` a 90 → `6/8` amb `♩.=90` i **135 negres/min**.
- El diàleg del clip afig «Mantenir la pulsació (BPM visible)», activat per
  defecte, i una previsualització dels dos BPM. Desactivar-lo conserva el
  tempo intern (Cas A).
- El metrònom continua clicant el **denominador** amb accents d’agrupació:
  `6/8` → 6 corxeres amb accents a 1 i 4.
- La **graella** afig una línia pròpia de **pols musical** (`beat_unit`) a més
  del compàs i les subdivisions: en `6/8` marca la negra amb punt (2 pulsacions)
  i manté les corxeres com a subdivisions. També funciona amb mapa variable.

### Canviat — renumeració de la línia 9.x a 0.9.x (2026-11-16)
- El projecte passa a numerar-se **0.9.x** (versió actual **0.9.3**) perquè encara
  és beta; `pyproject.toml`, `app/__init__.py`, `README.md` i `ROADMAP.md` s'hi
  alineen.
- La línia 9.x s'ha renumerat a 0.9.x: `v9.0` → `v0.9.0`, `v9.1-checkpoint` →
  `v0.9.1-checkpoint` i `v9.2-checkpoint` → `v0.9.2-checkpoint`. Són tags
  **locals**: cap era al remot ni tenia release a GitHub.

### Canviat — README com a vista de producte i mapa de docs (2026-11-16)
- `README.md` queda com a **punt d'entrada de producte** (què és i què fa l'app);
  l'abast canònic i el flux viuen a `AGENTS.md` §«Abast i flux» i els invariants a
  `docs/REGLES_DE_LA_APP.md`.
- La resta de docs principals (`DEVELOPING`, `ROADMAP`, `ARBRE_DIRECTORIS`,
  `docs/README.md` i el capçal de les regles) hi apunten amb punters, sense
  duplicar la descripció de producte.

### Corregit — coherència entre documentació i codi (2026-11-16)
- `AGENTS.md` alineat amb la realitat: el **mapa de tempo a MIDI**
  (`mapa_tempo.mid`) és **dins d'abast**; l'ajornat és l'**export MIDI
  d'acords/seccions** i l'export de projecte DAW.
- `README.md`: el model es **persisteix en CSV** (no hi «viu»): el model viu al
  backend (regla #5) i els CSV en són la serialització.
- `ROADMAP.md`: l'export MIDI d'acords/seccions queda com a pendent, separat del
  mapa de tempo ja implementat.
- `docs/ESQUEMA_UI.md`: el README és **vista de producte**, no l'«Estat actual»
  (que viu a `ROADMAP.md` §2).

### Corregit — graella i metrònom amb el compàs del mapa (2026-11-16)
- `grid_plan` i el snap usen el **mapa de tempo/compàs** també quan el mapa és
  constant; abans podien caure en el BPM/compàs global i dibuixar un compàs de
  `6/8` com si fóra de negres (barra de 3,417 s en lloc d'1,708 s).
- Els clics del metrònom continuen usant la unitat de pols del tram; ara cada
  clic cau sobre la graella del mapa.
- Test de regressió: `6/8` amb barra d'1,5 s i subdivisions de corxera.

### Afegit — botons d'aplicació per variable a l'Editor (2026-11-16)
- A la franja Editor del clip de tempo, **Aplica** al costat de **BPM**,
  **Compàs** i **N** aplica només eixa variable; els altres camps de la fila
  s'ignoren. El botó **Aplica** general continua aplicant tots els camps.
- En `BPM` i `Compàs`, el model conserva les regles de `N` enter i recalc mòbil;
  en `N`, el BPM es deriva i el compàs es conserva.

### Canviat — fora pre-roll, offset i Ref. recalc (2026-11-16)
- **Eliminats** el **pre-roll**, l'**offset** i la **Ref. recalc** de la UI, del
  model, del projecte i de la documentació. El compàs 1 cau sempre a **0 s**.
- El recalcul usa com a referència el **veí esquerre** del clip seleccionat
  (`clip − 1`); si el clip és el primer, s'usa ell mateix. No hi ha cap
  BPM/compàs global.
- `.acproj` puja a **FORMAT 5** i rebutja els projectes amb format anterior
  sense tocar-los.
- Eliminats els botons/dreceres de «Marca el compàs 1», «Detecta el compàs 1»
  i els camps `offset`/`Ref. recalc` de la barra Temps.
- Tests: s'han retirat les proves de les funcions eliminades i s'ha afegit la
  referència del veí esquerre.

### Corregit — pols percebut en compassos compostos (2026-11-16)
- **BPM i metrònom en 6/8, 9/8 i 12/8**: el camp mostra el BPM en la unitat de
  pols de cada tram (negra amb punt) i el metrònom clica el denominador amb
  accents de grup: `6/8` → 6 corxeres (accents a 1 i 4), `9/8` → 9 i `12/8`
  → 12.
  L'intern continua en negres/minut (`60 ♩. = 90 negres/min`) i una unitat
  explícita (`corxera`, etc.) mana sobre la derivada.
- **Independència de la selecció**: el clic del metrònom i les etiquetes de
  BPM ixen de la unitat de cada tram, no de la del clip seleccionat al visor.
  El selector Beat/TAP se sincronitza en canviar de clip.
- **Canvi de signatura**: si la unitat era la derivada (p. ex. un 4/4 en
  negra), passar a 6/8 l'actualitza a negra amb punt; una tria explícita es
  conserva si encaixa.
- **Diàleg del mapa**: cada fila mostra i interpreta el BPM amb la seua unitat
  (abans totes les files usaven la unitat global).
- Tests: `MetronomTests` (6/8, 9/8, 12/8, mapa mixt i corxera explícita),
  `TestDialegTempoMapa.test_unitat_bpm_per_fila` i
  `test_canvi_de_compas_deriva_la_unitat_de_pols`.


## [9.0.0] — 2026-11-04 · tag `v9.0` (renumerat a `v0.9.0`) — checkpoint «mapa de temps resolt»

### Afegit — «Desa i exporta-ho tot…» (2026-11-15)
- **`Fitxer ▸ Desa i exporta-ho tot…`** (`Ctrl+Shift+E`): desa primer el
  projecte i, si el desat va bé, exporta **en un fil** el paquet complet
  (`acords.csv` + `wavs_acords/`, `estructura_ABC.csv` + `wavs_estructura/`,
  `mapa_tempo/` amb CSV i MIDI, guia i manifest) i la **partitura sempre**
  (MusicXML; PDF/MSCZ si hi ha MuseScore), encara que «Inclou la partitura»
  estiga desmarcada.
- **No exporta la WAV sencera** (per a això hi ha `Exporta àudio…`). Els
  derivats existents se sobreescriuen i, en acabar, s'obri la carpeta del
  projecte. Si no hi ha projecte o el desat falla, no s'exporta res.
- Tests: `TestDesaIExportaTot` (ordre desa→exporta, desat fallit, sense
  projecte i partitura forçada amb la marca OFF).

### Corregit — l'export torna a incloure l'estructura (2026-11-15)
- **«Inclou estructura» és una opció d'ANÀLISI, no d'exportació.** Si el model
  té estructura, `Ctrl+E` torna a generar `estructura_ABC.csv` +
  `wavs_estructura/` encara que l'opció d'anàlisi estiga desactivada (p. ex.
  després d'usar «Analitza només els acords»/F6). Abans l'export només traïa
  els acords i el mapa, incomplint la paritat de la regla d'or #12.
- Ja no s'ofereix esborrar `wavs_estructura/` segons eixa opció: l'export no
  toca mai els derivats existents si no els ha de regenerar.
- Tests: `TestExportEstructuraIndependentDeAnalisi` (export amb l'opció
  d'anàlisi OFF → estructura generada).

### Afegit — dreceres configurables i persistents (2026-11-14)
- **Ajuda ▸ Configura les dreceres…**: taula amb totes les dreceres (menú,
  globals, editor i timeline), cerca, edició amb `QKeySequenceEdit`,
  esborrar, restaurar una/totes i control de conflictes.
- Es desen a `dreceres.json` dins `DADES_DIR` i es tornen a aplicar en
  obrir l'app; un valor buit deixa l'acció sense drecera.
- `+`, Enter, `0`, `M`, `Space`, `T`, `E`, nudge, Esc i les accions de menú
  (`Copia`, `Retalla`, `Enganxa`, `Duplica`, `Elimina`…) comparteixen el mapa
  configurable; el timeline i els `QAction`/`QShortcut` s'actualitzen alhora.
- Es mantenen les excepcions de context: els camps de text no s'intercepten
  i Enter respecta botons, combos i diàlegs. Suite: **1619 OK** (1 skip).

### Afegit — motor de talls amb Snap QM (2026-11-14)
- **`app/tall_qm.py`**: motor pur que compta els beats QM de cada costat, els
  convertix a negres (`Bq`) i proposa BPM, compàs i `N` exactes. Inclou base
  pura, base + un compàs extrany, secció sencera extranya i canvi a
  denominador 4 (base + `/4`), amb màxim 2 clips per costat, filtre de `1/4`,
  mínim 2 opcions `/4` al diàleg i ordre per musicalitat. Les fronteres
  internes cauen als **temps reals dels beats QM** (interpolació si cal) i el
  diàleg mostra la diferència de BPM respecte de la Ref.
- **Diàleg conjunt** (`app/dialeg_tall_qm.py`): dues columnes, fins a 6
  opcions per costat, costat fix si només n'hi ha una, sense preselecció i
  Aplica desactivat fins triar els costats ambigus.
- **Integració**: `+`, Enter, Afegeix/Parteix aquí, Partir per la meitat i
  Partir A–B; si el tempo falla o es cancel·la, no es parteix l'estructura.
  El play es pausa en obrir el diàleg i es reprén en aplicar; cancel·lar el
  deixa en pausa.
- **Sense QM**: amb Snap QM i cap beat detectat, el cursor usa la graella
  actual i el motor compta els polsos de metrònom del mapa; si no n'hi ha,
  cau a la Ref. pura amb `N` arrodonit.
- **Tests**: `tests/test_tall_qm.py`, `tests/test_dialeg_tall_qm.py` i proves
  GUI de motor, diàleg, cancel·lació atòmica i represa del play.

### Canviat — dreceres `+` i Enter des de qualsevol focus (2026-11-14)
- **`+`** (parteix tempo i estructura) i **Enter** (parteix només tempo) ja no
  exigixen que el focus siga al timeline: funcionen des de llistes, l'editor o
  qualsevol racó de la finestra. Es mantenen les excepcions dels **camps de
  text** (no s'hi intercepta res) i, per a Enter, dels **botons, combos i
  diàlegs** que tenen una acció pròpia.
- **Corregit**: el `+` del **teclat numèric** (`Key_Plus` +
  `KeypadModifier`) i el dels layouts que l'envien com a `Key_Plus` +
  `Shift` ja es reconeixen; abans només funcionava el `+` sense modificadors
  o `Shift`+`=`. `Ctrl`/`Alt`/`Meta`+`+` continuen sense disparar-lo.
- **Corregit**: la partitura amb canvi de compàs/unitat calculava la unitat
  del tram a partir de segons en lloc de negres; el 4/4 després d'un 6/8 podia
  mostrar `♩. = 80` en compte de `♩ = 120`. També s'evita un compàs final
  buit quan el mapa acaba exactament a l'últim compàs.

### Afegit — export MIDI del mapa i restauració de còpies (2026-11-14)
- **Export MIDI**: `mapa_tempo.mid` (Standard MIDI File tipus 1, pista de
  conductor) amb `Set Tempo`, `Time Signature`, markers de tram i marcadors de
  compàs/secció; l'offset/anacrusi s'anota amb un marker. S'inclou
  automàticament a `mapa_tempo/` del paquet de `Ctrl+E` i també es pot
  exportar sol amb **Fitxer ▸ Exporta mapa de tempo (MIDI)…**. Lector propi
  per validar el fitxer. **Corregit**: el `End of Track` cau al **final de
  l'últim tram** (no al seu inici), de manera que el MIDI dura el mateix que
  la WAV. Perquè els DAW que dimensionen l'item pel darrer event (REAPER)
  arriben fins al final, s'hi afig un **`Set Tempo` redundant al final** amb
  el mateix BPM; el marker **«Fi»** s'ha eliminat perquè REAPER el desplaçava
  a un altre compàs. Flux DAW verificat amb REAPER 7.80: importar **primer**
  el MIDI, acceptar «Importar mapa de tempo» i després la WAV; així WAV i
  MIDI queden a **256,534 s**. Si la WAV va primer, el *timebase* Beats pot
  canviar-ne la longitud.
- **MIDI**: el `cc` del `Time Signature` ara ix de `beat_unit` (24 negra,
  36 negra amb punt, 12 corxera…), no fix a 24. Així un 6/8 pot indicar al DAW
  que el clic és de negra amb punt; alguns DAWs l'ignoren, però el hint és
  correcte.
- **Restauració de backups**: **Fitxer ▸ Restaura una còpia de seguretat…**
  llista `backup/`, crea una còpia de l'estat actual abans de tocar res i
  restaura document, model i `audio/`; els exports no es toquen. Els enllaços
  de audio es publiquen amb temporal + `os.replace` perquè la restauració
  funcione amb hardlinks i amb el destí ja existent. Suite: **1615 OK**
  (1 skip).

### Canviat — unitat de pols per tram, Ref. amb unitat i format 4 (2026-11-13)
- **S1 — model i format (breaking)**: cada tram té `beat_unit` (`negra`,
  `negra_punt`, `corxera`, `semicorxera`, `blanca`); el BPM canònic continua
  sent negres/minut i el BPM de TAP és derivat. `mapa_tempo.csv` afig
  `beat_unit` al final i es llig **per noms**; columna absent o valor
  desconegut = rebuig, valor buit = derivar+avisar. `.acproj` passa a
  **FORMAT 4** amb `tempo.ref.beat_unit`; els projectes de format 3 es
  rebutgen sense tocar-los.
- **S1 — presentació i Ref.**: BPM/TAP del clip es mostren en la unitat del
  tram; la Ref. té selectors d'unitat propis (`cb_ref_beat`) i es mostra en la
  seua unitat. Canvi d'unitat explícit amb «Mantén el tempo (canvia el
  número)» / «Mantén el número (canvia el tempo)»; TAP = Mantén el número,
  BPM manual = Mantén el tempo. El TAP no toca la Ref. si el compàs és
  diferent (L1); el rang 30–350 es valida en l'espai intern i s'informa amb
  les dues xifres. `semicorxera` afegida per a `x/16`.
- **S3 — recalc**: `recalculca_tram(..., meter_prior=None)` separa el compàs
  **local** de cada costat (mana en `n_previst`, regla del múltiple i
  `bloca_compas`) del compàs **global** de la Ref. (només desempata el cost).
  Classificador **ALT/MITJÀ/BAIX** i candidats/alternatives: ALT només en
  acció explícita; MITJÀ amb alternatives o canvi estructural; BAIX només per
  condició dura (cap candidat, rang, octava, conflicte real unitat/compàs,
  frontera ambigua o beats no resolubles). La sospita 1,5×/2/3 és MITJÀ i no
  s'auto-aplica. L3 no canvia la unitat en silenci; L4 avisa si no alinea amb
  l'agrupació.
- **S2 — export**: `manifest.csv` passa a **10 columnes** (les 7 històriques +
  `bpm_quarter`, `beat_unit`, `bpm_mostra` al final; estat a l'inici del
  segment; `mapa_tempo.csv` canònic). La guia HTML mostra les dues xifres. La
  partitura usa la unitat de cada mesura (`TempoMap.unitat`), emet
  `<metronome>` en canvi de compàs o d'unitat encara que no canvie el BPM, i
  `<sound tempo>` només quan canvia el BPM; `semicorxera` → `16th`. El
  fallback constant usa `bar_quarters(num,den)` i `beat_type` (6/8 no es
  converteix en 6/4).
- **Doc/UX**: terminologia «pols/unitat del pols»; Assistència per context
  amb motius i alternatives; un sol desfer per acció; `bar_quarters`/
  `beat_quarters` públics a `limits`.
- **Refinaments UX**: canvi d'unitat **inline** al diàleg del tram (radios +
  preview; s'aplica amb Ajusta/OK), selector d'unitat de la Ref. dins el
  diàleg, casella per **silenciar l'avís 1,5×/2/3 per tram/sessió** i llista
  d'**alternatives clicable** a l'Assistència i botó **«Escolta la
  proposta»** (bucle + metrònom amb el BPM/compàs/unitat proposats, que
  restaura l'estat previ en aturar o aplicar). Suite: **1609 OK** (1 skip).

### Afegit — informació completa del clip al diàleg de tram de tempo (2026-11-12)
- El diàleg **BPM, compàs i compassos** es divideix en **2 columnes**: a
  l'esquerra, l'edició/recalcul; a la dreta, un panell compacte de **només
  lectura** amb tota la informació derivada del clip: rol, inici/fi (s i
  compàs), durada, compàs i agrupació efectiva, `N` real/enter i camp desat,
  BPM en la unitat visible i intern, offset, Ref. recalc i desviació, unitats
  de BPM/beat, snap i beats QM del clip, veïns i validació (BPM, durada mínima
  i `N` enter). El panell es mostra **sense scroll**.
- La columna esquerra es presenta en **3 blocs**: **Recalcul fix** i
  **Recalcul mòbil** (tots dos amb N, compàs, BPM i botó **Recalcula**) i
  **Opcions** (Beats QM, Ref. recalc, Segons del tram, Unitat del beat,
  Canviar compàs, N fix, En segons). Els dos jocs de camps estan
  **sincronitzats**; el mode el tria el botó.
- **Recalcula (fix)** manté `ini`/`fi` i deriva el BPM; **Recalcula (mòbil)**
  mou la frontera compartida amb l'N/compàs resultants i el BPM del camp. Les
  opcions són comunes i indiquen què ha de tindre en compte cada càlcul.
- Sota la informació del clip hi ha una fila **Ajuda** que mostra el tooltip
  del camp, botó o casella sota el ratolí (la mateixa informació que la
  infobox de la finestra).
- Les caselles d'**Opcions** tenen un **indicador visible** (quadre buit/ple)
  sobre fons fosc, perquè es vega clar on s'activa cada opció.
- La **Ref. recalc** es pot editar des del diàleg (**BPM ref**, **Compàs ref**
  i **Aplica ref.**). El canvi actualitza el visor i la barra 2, i no
  recalcula cap clip per si sol.
- Afegit el selector **Beat/TAP** al diàleg (negra, negra amb punt, corxera o
  blanca), sincronitzat amb la barra 2.
- Nou botó **Ajusta** al costat d'**OK** i **Cancel**: aplica els canvis
  d'edició/recalcul **sense tancar** el diàleg i refresca el panell
  d'informació (i els camps) amb l'estat real del model. Si després d'un
  Ajusta no es toca res, OK només tanca.
- El panell és informatiu: no participa en l'acceptació del diàleg ni mou cap
  frontera. El comportament d'edició existent no canvia.

### Canviat — REGLES només amb invariants (2026-11-12)
- `docs/REGLES_DE_LA_APP.md` queda **només amb regles i invariants** (regles
  1–12 i §13.1–§13.9): s'hi ha tret la narrativa, els exemples llargs, els noms
  de funcions i els detalls d'implementació.
- Els **detalls operatius** de tempo/compàs i d'edició d'àudio passen a
  `docs/EDICIO_OPERACIONS.md` §9; el **mapa regla → codi → test** i les notes
  d'implementació, a `DEVELOPING.md`; l'**estat de §13.9**, a `ROADMAP.md` §2.
- **Correcció de contradicció**: §13.5 ara diu que la referència del recalcul és
  la **manual/global de «Ref. recalc»**, no la dels clips veïns, d'acord amb el
  codi i `EDICIO_OPERACIONS.md`.

### Canviat — geometria persistent de finestres (2026-11-12)
- La **finestra principal** recorda posició, mida, estat maximitzat i layout de
  docks/toolbars entre sessions.
- Els **diàlegs propis** recorden la seua geometria per classe. Si no n'hi ha
  o queda fora de pantalla, es **centren** a la pantalla actual.
- L'estat viu a `finestres.json` dins `config.DADES_DIR`; és local (ignorat per
  git) i no s'escriu en la suite offscreen.
- El diàleg de **BPM, compàs i compassos** centra després que el gestor de
  finestres haja aplicat la mida final (`QTimer.singleShot(0, …)`).

### Canviat — Aplica recalc mòbil i botó Ajusta amb diàleg (2026-11-11)
- **Aplica** és ara **recalc mòbil**: el clip seleccionat rep exactament el
  BPM, compàs i `N`; la seua `fi` passa a l'`ini` del veí dret. El veí es
  recalcula des de **Ref. recalc** conservant `x/x` si pot i ajustant BPM/`N`;
  només canvia de signatura si no hi ha cap `N` vàlid. Si no hi ha combinació,
  es rebutja tota l'operació.
- **Aplica** està deshabilitat a l'últim/únic clip (la fi de la WAV és fixa);
  Enter també ho respecta.
- El botó **«Ajusta BPM al compàs»** passa a dir-se **«Ajusta»** i obre el
  mateix diàleg que el doble clic sobre el tram (BPM, compàs i compassos).
- El diàleg de tram de tempo s'obri **centrat a la pantalla** i per damunt de
  l'app.
- Documentada la terminologia **«recalc fix» / «recalc mòbil»** a §13.6 i a
  `AGENTS.md`.

### Arreglat — Snap QM desactivat bloquejava el cursor (2026-11-11)
- Amb el **Snap desactivat** i la graella en «Beats QM» sense beats detectats,
  `M`/Enter/`0`/`+` rebutjaven l'acció amb «El cursor no cau dins el tema».
  Ara, amb Snap desactivat, s'usa el cursor cru.
- Amb Snap actiu i «Beats QM» sense beats, l'avís és específic: cal analitzar
  els beats o canviar la graella.

### Tret — funcions de tempo a partir de marcadors (2026-11-11)
- Eliminades les accions que calculaven o ajustaven el tempo amb els
  **marcadors**: «BPM a partir dels marcadors…», «Ajusta BPMs a partir dels
  marcadors per trams», «Ajusta un BPM (mínims quadrats)», «Ajusta la graella
  als beats QM» i «Compàs del marcador».
- Eliminats `app/tempo_ajust.py`, `app/dialeg_bpm_marcadors.py`,
  `app/dialeg_revisio_snap.py`, `marcadors.candidats_bpm`,
  `marcadors.snap_a_objectius`, `tempo_map.ajusta_trams_a_marcadors`, el camí
  de compatibilitat `afegeix_marcador`/`_afegeix_marcador` i els mètodes
  associats del visor i de la finestra.
- Els **marcadors queden com a anotacions visuals**: M, llista, moure i
  esborrar. Cap recalcul de tempo els consulta.

### Canviat — tots els clips de temps amb compassos sencers (2026-11-11)
- **Contracte nou** (`docs/REGLES_DE_LA_APP.md` §13.4–§13.6): **tots** els
  clips de tempo/compàs —primer, interiors, últim/únic i rubato— han de tindre
  un **nombre enter de compassos** (`N ≥ 1`). Ja no existix l'estat amb `N`
  fraccionari ni l'excepció de pre-roll.
- **Primer inici i últim final fixes**: el primer clip comença a **0** i
  l'últim acaba a la **durada de la WAV**; no s'editen. L'offset/pre-roll és
  independent i **no** eximeix de `N` enter.
- **BPM derivat**: si l'usuari escriu un BPM o un compàs que no dona `N` enter
  amb la duració actual, es **rebutja amb avís**. En canvis de frontera o
  càrrega, si `N` queda fraccionari s'arrodoneix i es recalcula el BPM; si ix
  de 30–350 BPM o el clip queda massa curt, es rebutja.
- **Nou mínim**: un compàs **`1/16` a 350 BPM** (≈43 ms) en lloc de `1/8`
  (≈86 ms). S'afig el denominador **16** als compàs admesos.

### Canviat — `CORPUS/` fora de l'arbre generat (2026-11-11)
- `eines/genera_arbre.py` **exclou `CORPUS/`** del tot: és una carpeta local
  d'avaluació (1,4 GB, no versionada) que canvia sovint i feia ballar
  `ARBRE_DIRECTORIS.md` i `docs-check` sense cap canvi de codi.
- No afecta l'app ni els tests: cap test no usa `CORPUS/`, i
  `eines/avalua_tempo.py` continua acceptant `--corpus <ruta>`.
- Nou test de regressió a `tests/test_arbre_al_dia.py`.

### Tret — botons ×2/÷2 de la barra «Temps» (2026-11-11)
- Eliminats els botons **×2** i **÷2** de la barra. La mateixa funció ja és al
  **menú contextual del clip de tempo** («Doblar compassos (×2)» / «Dividir
  compassos (÷2)»), que canvia els compassos amb els **segons fixos** i el BPM
  s'adapta.
- Eliminat el codi mort associat (`_dobla_bpm`); actualitzats
  `docs/ESQUEMA_UI.md`, els tests i els missatges de la GUI.

### Canviat — fora els camps BPM i Compàs de la barra «Temps» (2026-11-11)
- La barra **Temps** ja no mostra els camps `BPM:` ni `Compàs:`. Es veuen i
  s'editen a la **franja Editor** en seleccionar el clip de tempo (tram 0
  inclòs), igual que la resta de camps del clip.
- Es queden a la barra **×2/÷2**, **TAP**, **Ref. recalc**, **Beat/TAP**,
  **En segons** i **Offset**. El destí visible passa a `Edita a la franja:
  tram N` / `transport (tram 0)`.
- Els camps BPM/compàs continuen com a **estat intern del transport** (no
  visibles) perquè obrir projecte i analitzar encara en llig el tempo abans
  de crear el visor.
- **TAP tempo** (`T`) ara també **re-ancora el BPM de Ref. recalc** amb el
  valor mesurat (el compàs de referència no canvia), a més d'aplicar-lo al
  clip de tempo seleccionat. La referència entra al desfer/refer.
- Actualitzats `docs/ESQUEMA_UI.md`, `docs/REGLES_DE_LA_APP.md` (§13.2) i el
  test d'auditoria de la barra.

### Afegit — més documentació generada (2026-11-11)
- **`README.md` › formats d'àudio**: el recompte i la llista d'extensions surten
  de `app/ffmpeg.EXTENSIONS` amb `eines/genera_formats.py` (`--check` a
  `make docs-check`); si el codi afig un format, el README s'actualitza amb
  `make docs`.
- **`DEVELOPING.md` › comandes essencials**: el bloc es genera de l'objectiu
  `help` del `Makefile` amb `eines/genera_comandes.py`; ja no pot quedar-se
  sense cap comanda ni amb textos antics.
- **`docs/README.md` › índex**: les taules del contracte i de `docs/recerca/`
  es generen amb `eines/genera_index_docs.py`; els recomptes (`9 fulls`,
  `198 fitxes`) surten de `eines/funcionalitats_dades.json` i qualsevol `.md`
  nou de `docs/` apareix automàticament a l'índex.
- Nou test `tests/test_docs_al_dia.py`: els tres generadors (`--check`) i el
  recompte de formats han de coincidir amb `AGENTS.md`, `README.md` i el JSON
  de funcionalitats.
- Suite: **1568 OK** (1 skip), `pyflakes` net i `docs-check` verd (8 generadors).
- **`make commit MSG="..."`**: una sola ordre local que afegix tots els canvis,
  regenera la documentació amb `make docs`, passa `make commit-check` (compile +
  pyflakes + docs-check) i només aleshores fa el commit; si falla, no commiteja.
  La suite sencera queda per a `make check` (abans de pujar o plegar) i cap agent
  la llança sense avisar l'operador.
- **`AGENTS.md`**: documenta `make commit` (ordre `git add` → `make docs` →
  `make commit-check` → commit, sense push), el protocol «tanca sessió» i la
  taula de subagents/skills de `.opencode/` (config local, no versionada).

### Afegit — `ARBRE_DIRECTORIS.md` generat (2026-11-10)
- Nou generador **`eines/genera_arbre.py`**: l'arbre complet del projecte dins
  `ARBRE_DIRECTORIS.md` ja no és un snapshot manual; es genera entre els
  marcadors `<!-- GENERAT: arbre -->` i `<!-- /GENERAT: arbre -->`.
- Estructura i 🟢/🟡 (versionat) des del disc + `git ls-files`; les carpetes
  grans o locals (`00PER FER`, `.opencode`, `CORPUS`, `portable`, `temp`,
  `.venv`, `.deps`) es resumen amb recurs directe i recompte de fitxers; els
  fitxers efímers de l'arrel (logs, recents…) no es llisten.
- Descripcions: diccionari del generador per als fitxers no-Python i docstring
  per als `app/*.py` i `tests/*.py` (com `genera_moduls.py`); les entrades que
  ja no existeixen al disc s'ignoren.
- `--check` per a `make docs-check` i inclusió a `make docs`; nou test
  `tests/test_arbre_al_dia.py` amb el patró de `test_moduls_al_dia.py`.
- Immediatament útil: la versió anterior estava desfasada (`app/rubato.py` i
  `tests/test_rubato.py` encara hi apareixien, `vamp_host_local` constava com
  a local, el recompte de `CORPUS` era 623 vs 783 reals…).
- Suite: **1564 OK** (1 skip), `pyflakes` net i `docs-check` verd.

### Tret — botó «Detecta» de la barra de temps (2026-11-10)
- Eliminat el botó **◎ Detecta** (després de **×2/÷2**). La detecció de BPM
  continua disponible amb **Analitza** (etapa de BPM) i **Beats/BPM** (`F7`).
- El destí visible de la barra ja no mostra `Detecta:`; queda **TAP** i
  **BPM/Compàs**.
- Actualitzats `docs/ESQUEMA_UI.md`, `docs/EDICIO_OPERACIONS.md` i la doc de
  recerca.

### Canviat — la GUI torna a tindre 3 files de barres (2026-11-10)
- Eliminada la barra **Edició** (4a fila): **BPM…**, **Graella:** (Snap +
  selector de divisió) i **Eina: intel·ligent** passen a la barra de
  **Transport**, que torna a ser la **3a fila**.
- El selector de divisió de la graella s'ha compactat perquè el Transport
  capiga a l'ample habitual de la finestra.
- Actualitzats `docs/ESQUEMA_UI.md` i les vistes generades.

### Canviat — franja Editor del clip de tempo (2026-11-10)
- Treta la icona del clip i, en mode tempo, els camps **Tipus**, **Inici (s)**
  i **Fi (s)**: estes dades ja es veuen a la llista/carril.
- La franja de tempo queda amb BPM, compàs, agrupació, N, rol, **Ini (c)** i
  **Fi (c)** (editables per moure les fronteres en compàs.beat), Aplica i
  Ajusta BPM al compàs.
- Tots els camps de text de l'app mostren **l'inici** del contingut quan la
  dada no hi cap (abans s'amagaven les xifres senceres i es veien els decimals:
  `83.000` es llegia `3.000`).
- Eliminats els SVG `music` i `piano`, que ja no tenien referència.
- Afegits a la franja Editor: **N compassos** i **rol derivat** (`primer`,
  `últim`, `únic`, `interior`, `preroll`).
- BPM/Compàs/N usen el motor C/B/A; **Ini (c)** i **Fi (c)** mouen la frontera.
- Barrejar canvis de BPM/N amb canvis d’Inici/Fi en un mateix Aplica es rebutja
  amb un avís per no tenir dos criteris contradictoris.
- En interiors, N fraccionari es rebutja; l’últim/únic el permet.
- Rubato es pot canviar des de l’editor: només afecta el flag de notació.

### Canviat — «Analitza beats, downbeats i BPM» (2026-11-10)
- El menú **Analitza** ja no diu «Analitza BPM»: ara diu **Analitza beats,
  downbeats i BPM** (`F7`), que és el que realment fa.
- Afegit el botó visible **Beats/BPM** a la barra de treball, al costat
  d’Analitza, amb la mateixa acció i desactivat fins que hi ha WAV.
- Actualitzats el títol del diàleg, missatges d’usuari, `README` i docs de GUI.

### Canviat — motor C/B/A per editar trams de temps (2026-11-10)
- Edició directa de `N`, BPM o `x/x` d’un tram **interior**: els tres camps són
  exactes i es recalcula `fi`; el veí conserva `N`/`x/x` i recalcula el BPM.
- **Últim/únic**: BPM i `x/x` exactes i `N` derivat (pot ser fraccionari). Si
  s’escriu `N`, N és exacte i es recalcula el BPM amb el final fix.
- El TAP en viu continua conservant les fronteres; l’edició manual de camps usa
  el motor C/B/A.
- `mapa_tempo.recalcula_tram_c()` i helpers de `tempo_recalc` per a les tres
  magnituds. Actualitzades regles §13.5, tests de GUI i tests unitaris.
- Suite: **1558 OK** (1 skip).

### Canviat — rubato com a flag i N per tram (2026-11-10)
- El rubato deixa de ser un model derivat: `tipus=rubato` només marca la
  notació/exportació. Mateixos camps, mateixa graella i mateixes regles que un
  tram normal.
- Fora `0/0` i seqüències (`4/4*3+3/4`); els projectes antics amb estes dades es
  rebutgen amb error clar.
- Eliminats `app/rubato.py` i `tests/test_rubato.py`; conversió a rubato/normal
  només canvia el flag.
- `mapa_tempo.csv` afegix la columna `n` i `TramMapa` guarda el nombre de
  compassos. Rols `unic`/`primer`/`ultim`/`interior` i preroll són derivats.
- La partitura continua marcant “Rubato”, però sense graella aproximada.
- Actualitzats regles, README, docs d’edició i tests. Suite: **1555 OK** (1
  skip).

### Canviat — destí visible de BPM/Compàs (2026-11-10)
- La barra mostra `BPM/Compàs: tram N` o `BPM/Compàs: transport (tram 0)` al
  costat de `Detecta:` i `TAP:`, perquè no es confonga quin clip s’edita quan
  no hi ha cap tram de tempo seleccionat.
- Actualitzat el docstring de `edita_tempo_objectiu`: conserva fronteres, no
  mou veïns i no força compassos sencers.

### Unificat — motor de recalcul amb modes graella/beats/mixt (2026-11-10)
- `tempo_recalc.recalculca_tram()` és l’únic motor de decisió `N/BPM/compàs`.
  `mode="graella"` ignora beats i treballa amb durada + BPM/compàs;
  `mode="beats"` obliga els beats detectats; `mode="mixt"` és el
  comportament anterior (beats si n’hi ha, inferència si és a prop, o graella).
- `bloca_compas=True` impedix canviar la signatura; les accions que només
  recalculen BPM amb el compàs triat el fan servir.
- `ajusta_bpm_a_compassos`, `retempo_tram_detectat`,
  `canvia_compassos_tram` i `_part_normal_retempo` deleguen en el motor únic.
- Tests dels tres modes i de `bloca_compas`; la resta de tests de recalcul
  continuen verds.

### Corregit — el TAP no obri l’avís de mapa inconsistent (2026-11-10)
- Durant una sessió de TAP el visor no emet `mapaInconsistent`: el BPM en viu
  pot deixar clips fraccionaris a posta i el diàleg modal bloquejava els taps
  següents. L’avís continua actiu per a la resta d’edicions.
- `Visor._tap_en_curs` es tanca en finalitzar la sessió; `comprova_mapa_sencers`
  actualitza l’estat sense emetre el senyal mentre el TAP està obert.
- Test de regressió: TAP a 101 BPM sobre 10 s no emet l’avís; fora del TAP,
  `comprova_mapa_sencers(forca=True)` continua emetent-lo.

### Unificat — extracció QM i downbeats (2026-11-10)
- `pipeline_vamp.qm_temps()` és l’**única** extracció de temps QM: ordena,
  deduplica i arredona a 6 decimals. La comparteixen `beats`, `detecta_beats`,
  `detecta_compas1`, els onsets i els bars.
- `beats._qm_temps` queda com a àlies del helper únic; s’elimina la còpia local.
- «Detecta el mapa de tempo (per beats)» reutilitza els beats d’Analitza BPM si
  ja existeixen, sense tornar a detectar.
- «Detecta el compàs 1» usa el primer downbeat del resultat d’Analitza BPM; si
  no n’hi ha, manté el camí QM d’onsets + bars.
- Tests de normalització QM, caché de beats per al mapa i caché de downbeat per
  al compàs 1. Sense canvis en el model ni en els CSV.

### Canviat — BPM sempre en negres/minut (2026-11-09)
- Eliminat el selector **Unitat BPM** i el camp `unit` del `.acproj`. El BPM
  del transport, els clips, els diàlegs i el regle sempre es mostren i
  s’entren en **negres/minut**, com Cubase/Logic/Pro Tools.
- En `6/8`, una negra amb punt a `80` s’escriu `120` BPM; el compàs i
  l’agrupació continuen decidint el grid i els accents.
- `Beat/TAP` es manté com a valor de nota dels taps/detector, separat del BPM.
- La partitura MusicXML ix amb el tempo en negres/minut.
- Actualitzats `README.md`, `docs/ESQUEMA_UI.md` i les vistes generades.

### Canviat — fora la unitat de clic global del metrònom (2026-11-09)
- Eliminat el selector **`Clic:`** i el camp `metro_unit` del `.acproj`. El
  metrònom no té cap unitat global: el beat és sempre el **denominador** del
  compàs (`4/den`) i els accents de **Grup** ixen de l’agrupació efectiva de
  cada tram.
- `Auto` = Compàs + Grup + Temps; `Compàs` = només el primer temps;
  `Temps` = Compàs + Temps; `Grup` = Compàs + inici de cada grup.
- Es conserva la API interna `click_unit` de `metronom.mescla_metronom` per als
  tests de baix nivell, però la GUI i el projecte ja no l’exposen ni la desen.
- Actualitzats `docs/ESQUEMA_UI.md` i les vistes generades.

### Afegit — agrupació de temps per compàs i per tram (2026-11-09)
- El metrònom ja no assumix que tot grup de corxeres és de 3. L’agrupació pot
  ser **explícita per tram** (`TramMapa.agrupacio`, p. ex. `3+2+2`) o quedar
  buida per heretar el valor automàtic: `6/8 = 3+3`, `9/8 = 3+3+3`,
  `12/8 = 3+3+3+3`, `7/8 = 2+2+3`, `5/8 = 3+2`, `8/8 = 3+3+2`; la resta de
  compassos només accentuen el compàs.
- `mapa_tempo.csv` afegix la columna opcional **`agrupacio`**; els fitxers de
  5 columnes continuen carregant-se amb agrupació automàtica.
- La franja Editor del clip de tempo té el camp **Agrupació** (buit = Auto);
  `DialegTempoMapa`, els rubatos i les operacions de re-tempo preserven el
  valor per solapament temporal.
- `Auto` i `Grup` del metrònom usen estos inicis de grup; `Temps` continua
  sense accents de grup i `Compàs` només accentua el primer temps.
- Afegits tests de `7/8` (`2+2+3` i override `3+2+2`), `5/8` (`3+2`),
  round-trip CSV, normalització i editor.

### Corregit — TAP respecta el valor del beat/TAP (2026-11-09)
- El TAP de la barra 2 multiplica els taps/min pel valor de **Beat/TAP**
  (`negra`, `negra amb punt`, `corxera` o `blanca`) abans d’escriure el BPM
  intern en negres/min. Així, en `6/8`, **80 taps/min** cada grup de 3 corxeres
  donen **120 BPM**, no 80.
- El selector existent **Beat detectat** passa a mostrar-se com **Beat/TAP**:
  continua governant el recalcul de beats i ara també el TAP. El TAP no llig el
  patró del metrònom; només el valor de nota triat.
- Actualitzats `docs/ESQUEMA_UI.md`, `docs/EDICIO_OPERACIONS.md` i el test de
  regressió del TAP en `6/8`.

### Eines — base de subagents i skills d'OpenCode (2026-11-04)
- Config d'agents a `opencode.json` (l'arrel; és l'únic que OpenCode llig:
  `.opencode/config.json` era inert) i `.opencode/` passa a ser local
  (`.gitignore`). **6 subagents** (`explorer`, `tester`, `reviewer`, `docs`,
  `audio-dsp`, `pipeline`, tots amb `deepseek-v4.1-flash`), **5 skills** amb
  frontmatter (`name` + `description`; abans es filtraven i no es carregaven) i
  els commands `/qualitat`, `/estat`, `/regles`.
- Permisos reescrits amb `"*"` primer i les excepcions després: OpenCode avalua
  l'**última** regla que casa, i el `"*": deny` final dels esbossos ho denegava
  tot. `audio-dsp` recupera `ancoratges`/`marcadors`/`limits` i `pipeline` cobrix
  la cadena d'anàlisi. Detall: `.opencode/README.md` (local, no versionat).

### Canviat — contracte de clips de BPM/compàs per beats (2026-11-04)
- **Decisió explícita de l’operador**: un clip de BPM/compàs ja no ha de
  resoldre a compassos sencers. És vàlid si conté **almenys un beat sencer**
  dins del clip; no basta que la durada siga més gran que un beat.
- La graella que valida depén del **Snap**: amb **Beats QM** mana QM; amb
  qualsevol altre mode (o Snap desactivat) mana BPM/compàs.
- Les fronteres interiors han de caure en una línia de beat de la graella
  seleccionada. Excepcions: el primer inici i l’últim final poden ser lliures;
  amb un sol clip, tots dos.
- L’ajust prioritza **conservar el BPM** i canviar el compàs (`4/4` → `4/8`…);
  només com a últim recurs s’ajusta el BPM a un valor proper, sense anar a la
  meitat ni al doble ni fora de 30–350.
- **Analitza BPM** arranca per defecte amb el motor **Queen Mary**; «Nostre»
  queda com a alternativa.
- **Fronteres de tempo 2–3 i 3–4**: ja no es confonen amb el pre-roll; només
  la frontera 0→1 es tracta com a «Compàs 1». Això permet moure lliurement
  qualsevol frontera interior quan el Snap està desactivat.
- En fixar l’offset, el **primer clip** es recalcula com un compàs sencer amb
  el compàs admissible que deixa el BPM més pròxim al clip següent. Per al
  pre-roll real de `0,742667 s`, tria `2/4` a `161,58 BPM` (no `4/4` a
  `323 BPM`). L’offset es desa immediatament al `.acproj`.
- El `+` seguix la graella del Snap: amb **Beats QM** usa el beat QM més
  pròxim; amb una altra graella usa BPM/compàs. Sense beats QM en mode QM no
  crea res i avisa. Els clips afectats es recalculen.
- Actualitzats `docs/REGLES_DE_LA_APP.md` §13.4–13.6, `docs/ANALISI_BPM.md`,
  el validador, el re-tempo, els marcadors i els tests.
- **`1/4` és un compàs vàlid a tota l’app**: validador, TempoMap, graella,
  ancoratges, diàlegs de tram/mapa, guiat i metrònom. S’afig als presets i es
  cobreix amb tests (sense canviar el límit general 1–12).
- Nou botó **«Ajusta BPM al compàs»** a la franja Editor dels clips de tempo:
  conserva fronteres i compàs i recalcula el BPM perquè el clip tinga un nombre
  enter de compassos. És explícit; no canvia el flux automàtic.
- **Selecció centrada a les llistes**: en triar un acord, una secció o un
  clip de tempo, la llista desplaça el scroll per deixar la fila blava al
  centre sempre que hi haja espai, amb files anteriors i posteriors visibles.
  Durant el **play**, l’acord i la secció que sonen també es centren
  automàticament a les llistes.
- **Offset sense pèrdua de precisió**: la GUI continua mostrant 3 decimals,
  però `1.207438` ja no es converteix en `1.207` en recarregar el visor ni en
  analitzar només acords. Això evita que el primer clip de `1/4` quede fora
  de quadre sense que l’usuari haja tocat l’offset.

### Afegit — Analitza BPM separat, motors i sensibilitat (2026-11-04)
- «Analitza» queda dedicat a **acords + estructura**; el BPM té l’acció
  separada **«Analitza BPM…»** (F7).
- Nous motors intercanviables: **nostre** (`app/tempo.py`) i **Queen Mary**
  (`qm-barbeattracker`), amb sensibilitat 0–100 (estable → flexible).
- Mode **«només beats»** per defecte: només retorna la seqüència de polsos,
  sense BPM, compàs ni downbeats; QM usa `qm-tempotracker:beats` i no
  `qm-barbeattracker:bars`.
- Els beats i downbeats es mostren com a línies de diagnòstic sobre l’ona i es
  guarden dins el `.acproj` (`analisi_beats`); no modifiquen el model.
- El BPM només s’aplica al transport si l’usuari ho demana.
- Nova acció **Ajusta la graella als beats QM…**: snap reversible dels
  marcadors de compàs als bars/beats de QM, amb tolerància i un sol desfer;
  `+` continua creant compàs + secció i l’estructura queda independent.
- Revisió no modal dels talls dubtosos (`DialegRevisioSnap`) i acció
  **Compàs del marcador…** per canviar el metre del clip que comença en un
  marcador.
- Snap **Beats QM** al selector del transport; el `+` encaixa **sempre** el
  marcador al beat de QM més pròxim.
- **Ajusta la graella als beats QM** prova l’offset actual i el primer
  marcador, i tria el que fa que més marcadors caiguen en línies de compàs.
  També dona missatge quan un `+` no s’afig perquè ja hi ha un marcador a prop.
- Nous `app/beats.py`, `DialegAnalitzaBPM`, `BeatLayer` i
  `docs/ANALISI_BPM.md`; tests de sensibilitat i motors.
- Suite completa: **1.599 tests**, 1 omés; `pyflakes` net.

### Optimitzat — backups d'àudio amb hardlinks (2026-11-04)
- `Projecte.fes_backup` enllaça el WAV de treball amb **hardlink** quan el
  sistema de fitxers ho permet; si no, fa la còpia tradicional.
- Els canvis de model (acords, estructura, tempo) ja no dupliquen el WAV: les
  còpies comparteixen el mateix inode.
- L'àudio es publica sempre amb `os.replace`, de manera que una edició no pot
  modificar un backup hardlinkat.
- Tests: inode compartit, supervivència del backup antic després d'una edició
  atòmica i fallback sense hardlinks.

### Afegit — fase 12: congelació, higiene i CI no bloquejant (2026-11-03)
- Congelades les funcions laterals **afinador de guitarra** i
  **`Gt_ALL_Chords_app`** fins que la fase 10 estiga estable; no s'eliminen.
- Tots els mòduls `tests/test_*.py` importen `tests/_temporals.py`; la suite no
  deixa temporals propis.
- Nou workflow manual **`.github/workflows/qualitat.yml`**: fuzzer
  `TestFuzzerReglesIVista` i proves sintètiques de tempo amb
  `continue-on-error: true`; no usa cap corpus real.
- Actualitzats `ROADMAP`, `PLA_SIMPLIFICACIO_TEMPO`, `NOTES_VERIFICACIO`,
  `CI_WORKFLOWS` i `DEVELOPING`.
- Pendent el tancament final quan la fase 10 estiga estable.

### Afegit — avaluador de beats/downbeats i guia tècnica (2026-11-03)
- `eines/avalua_tempo.py` accepta `beats`, `downbeats` i `onsets` a les
  anotacions del corpus.
- Calcula **beat F**, **downbeat F**, precisió, recall, error mitjà i error
  màxim d'alineació (tolerància ±70 ms, emparellament un-a-un).
- Si una anotació no porta beats/downbeats, les columnes queden buides; no es
  fabrica cap referència a partir del detector.
- Documentada la guia tècnica `docs/guia_tecnica_downbeat_onsets_beats.md` i
  enllaçada al pla de la fase 10 i a l'índex de documentació.
- Tests de l'avaluador: **10**; suite completa: **1.541 tests**, 1 omés;
  `pyflakes` net.

### Canviat — barres d'eines de dalt més compactes (2026-11-04)
- Les accions (**Analitza**, exportacions, carpeta, desfer/refer) passen a la
  fila de treball, després dels botons d'obertura/anàlisi.
- La fila **Temps** continua tenint BPM/Unitat/Compàs/Offset.
- La fila **Edició** agrupa **BPM 0,1**, el selector de graella (**Beats QM**)
  i **Eina: intel·ligent/selecció**.
- El transport queda separat i deixa de fer una cinquena fila per overflow.
- Actualitzat `docs/ESQUEMA_UI.md` i les seues vistes generades.

### Afegit — graella fixa de temps absolut i quantització BPM (2026-11-04)
- Nova `TimeRulerLayer` sota l'ona amb temps absolut `hh:mm:ss`.
- És independent de BPM, offset, compàs i rubato; només el zoom canvia la
  resolució visual dels tics i les etiquetes.
- La graella mètrica de dalt continua sent la de BPM/compàs.
- Nou botó **BPM 0,1** i acció **Analitza ▸ Quantitza BPM a 1 decimal**:
  arredoneix el BPM dels clips normals, conserva barres enteres, recalcula
  finals i desplaça els inicis posteriors. Els rubatos no es quantitzen.
- Tests de format `hh:mm:ss`, pas per zoom, presència al timeline i
  quantització BPM.

### Afegit — unitat de BPM (negra amb punt, corxera, blanca) (2026-11-03)
- Selector global de **unitat del BPM** a la barra: `Negra` (per defecte),
  `Negra amb punt`, `Corxera` i `Blanca`.
- El model continua en **negres/minut**; canvia només la visualització i
  l'entrada. `55` negres amb punt equival a `82.5` negres/min.
- La unitat es desa al `.acproj` (`tempo.unit`) i es conserva en reobrir.
- La llista de tempo, la franja Editor, el diàleg de tram, el regle i la pista
  de tempo mostren el BPM en la unitat triada.
- El metrònom té una **unitat de clic** independent: auto (denominador),
  negra, negra amb punt, corxera o blanca.
- Les unitats que no dividixen exactament tots els compassos del mapa es
  desactiven; si un canvi de compàs les invalida, es torna a `auto` amb avís.
- El bloc **BPM / Unitat / Compàs / TAP** s'ha separat en una fila pròpia:
  abans superava l'amplada de la barra i `QToolBar` l'amagava a l'overflow.
- Corregit el `+` en mapes amb rubato: el guard d'operacions ja no bloqueja
  el tall, i el rubato es conserva per interval temporal (no per índex).
- Eliminar o fusionar trams normals en un mapa amb rubato tampoc no queda
  bloquejat; el rubato es conserva.
- Corregida una concatenació accidental del docstring de `afegeix_marcador`
  dins del camp `tipus` dels marcadors.
- La graella i els CSV no canvien. La partitura MusicXML
  exporta la unitat triada: per exemple, `negra amb punt = 55` amb
  `<sound tempo="82.5">` perquè MuseScore mostre la notació del PDF i mantenir
  la reproducció correcta.
- Tests de conversió, diàleg, transport, regle, persistència i MusicXML.
- Suite completa: **1.553 tests**, 1 omés; `pyflakes` net.

### Corregit — metrònom amb denominador i compassos compostos (2026-11-03)
- El metrònom ja no clica sempre negres: el beat és `4/den` negres. `6/8`,
  `9/8` i `12/8` cliquen corxeres; `2/2` clica blanques.
- `12/8` a 120 BPM fa 12 clics per compàs (0,25 s) amb accents de compàs i
  de grup a 1, 4, 7 i 10.
- Nous patrons `Auto` (per defecte), `Compàs`, `Temps` i `Grup`, amb selector
  a la barra de transport.
- El metrònom forçat del guiat conserva el denominador i el patró.
- Tests de `4/4`, `2/2`, `6/8`, `12/8`, modes, mapa de tempo i canvi de compàs.
- Suite completa: **1.524 tests**, 1 omés; `pyflakes` net.

### Documentació — anàlisi del projecte de prova i límits del rubato (2026-11-03)
- Analitzat `AUTOCHORDS_01 POLICE_convertit` (format 3): les tres pistes
  cobreixen `0–255.216327 s` sense forats; rubato inicial `0–4.160585 s`
  (`4/4*2`, 115.368392 BPM) i tram normal `4.160585–255.216327 s`
  (117.583449 BPM). Cap canvi de codi.
- Documentat que la **partitura comença al compàs 1** i no nota els compassos
  negatius del pre-roll del rubato inicial; el `<credit>` ho identifica com a
  aproximat, però el tram inicial i la secció `A` queden fora.
- Documentat que l'**anàlisi encara pot deixar noms crus** al `acords.csv`
  (`Fm`, `C#maj7`, `Ebm`…) tot i que la notació canònica és el contracte; la
  normalització s'aplica en editar i a la partitura.
- Documentada la diferència de precisió de l'offset (`.acproj` `4.161` vs mapa
  `4.160585`) i que el projecte de prova no tenia l'exportació WAV executada.
- Documentat el **corpus manual de tempo** de la fase 10: només BPM, compàs 1,
  canvis i rubatos; sense acords ni estructura. Es començarà amb 3–5 cançons i
  s'ampliarà a 15–20.
- Afegit `CORPUS/` al `.gitignore` perquè els WAVs i projectes d'anotació
  locals no es versionen.
- Actualitzats `DECISIONS_RUBATO`, `PARTITURA_EXPORT`, `NOTACIO_XIFRAT`,
  `NOTES_VERIFICACIO`, `PLA_SIMPLIFICACIO_TEMPO`, `AGENTS` i `ROADMAP`.
- Suite completa: **1.518 tests**, 1 omés; `pyflakes` net.

### Documentació — rubato: subplà complet (fase 5) (2026-11-02)
- Actualitzats `REGLES_DE_LA_APP` §13.7, `FLUX_DE_DADES`, `PARTITURA_EXPORT`,
  `EDICIO_OPERACIONS`, `ESQUEMA_UI`, `README`, `AGENTS`, `ROADMAP` i este
  `CHANGELOG`.
- Suite completa: **1.518 tests**, 1 omés; `pyflakes` net.
- El subplà de rubato queda complet; el pla de simplificació continua per la
  fase 10 (motor de detecció) i la 12 (CI/congelació).

### Afegit — rubato: exportació (fase 4) (2026-11-02)
- `mapa_tempo/mapa_tempo.csv` conserva `tipus=rubato` i la seqüència de
  compassos (abans l'exportació convertia els trams a 5 tuples i perdia el
  tipus).
- Si hi ha rubatos, es genera `mapa_tempo/AVIS_APROXIMACIO.txt` amb els
  intervals, el BPM derivat i l'avís de graella aproximada.
- El MusicXML inclou un `<credit>` «Rubato — graella aproximada».
- Suite completa: **1.518 tests**, 1 omés.

### Afegit — rubato: accions d’usuari (fase 3.2) (2026-11-02)
- `Marca el rang A–B com a rubato`: parteix el mapa, crea el rubato amb la
  referència anterior → següent → transport i un sol desfer.
- `Converteix el tram de tempo a rubato` i `Converteix el rubato a normal`
  (aquest des del menú contextual i el menú Analitza).
- Rubatos adjacents es fusionen; si el rubato és inicial, l’offset passa al
  primer clip mètric.
- Accions també al menú contextual del carril ③ i documentades a l’ESQUEMA_UI.
- Suite completa: **1.516 tests**, 1 omés.

### Afegit — rubato: visor i graella (fase 3.1) (2026-11-02)
- `TempoMap` expandix la seqüència d’un rubato en sub-trams de compàs; la
  graella, el regle i el snap ja la interpreten.
- `tempo_trams` del visor són `TramMapa` i conserven `tipus`/`compassos` en
  carregar, normalitzar, desar i editar un veí.
- La llista ⑭ i l’Editor mostren el rubato com a derivat i de només lectura
  (`R 4/4 × 8 + 2/4`).
- El commutador «En segons» i `0/0` manual es rebutgen amb avís; les accions
  de crear/convertir rubato són la fase 3.2.
- Suite completa: **1.507 tests**, 1 omés.

### Corregit — rubato: BPM en negres i denominadors barrejables (2026-11-02)
- El motor de rubato i el model `mapa_tempo.csv` alineen el BPM amb
  `tempo_map` i el metrònom: **negres per minut**.
- `6/8` i `2/2` es calculen pel seu equivalent en negres; ja no s'usa el pols
  del denominador com a unitat.
- Es poden barrejar denominadors dins d’un rubato (`4/4*2+6/8`).
- Actualitzats `app/rubato.py`, `app/mapa_tempo.py`, les decisions i els tests.

### Canviat — model unificat `mapa_tempo.csv` i FORMAT 3 (rubato, fase 2) (2026-11-02)
- `tempo.csv` + `compas.csv` es substitueixen per un sol **`mapa_tempo.csv`**
  (`inici,fi,bpm,tipus,compassos`).
- `tipus`: `normal` o `rubato`; `compassos` en forma canònica ASCII
  (`4/4`, `4/4*3+3/4`).
- `FORMAT = 3`: qualsevol `.acproj` anterior es **rebutja**; també els
  projectes amb el model antic de dos fitxers. **Sense migració.**
- L’exportació `mapa_tempo/` passa a portar un sol `mapa_tempo.csv`.
- Els clips normals funcionen de punta a punta. Els rubatos existeixen a la
  capa de dades, però el visor encara els rebutja fins a la fase 3.
- Nous `app/mapa_tempo.py` i `tests/test_mapa_tempo.py`; actualitzats
  `pipeline`, `projecte`, `visor`, tests, regla 12 i documentació.
- Suite completa: **1.499 tests**, 1 omés.

### Afegit — rubato: motor pur de derivació (fase 1) (2026-11-02)
- Nou `app/rubato.py`: càlcul del nombre de pulsos, BPM derivat i seqüència
  de compassos (màxim 4 segments, 999 compassos), amb referència
  anterior → següent → transport.
- Sintaxi canònica ASCII (`4/4*3+3/4`), presentació per a la UI
  (`4/4 × 3 + 3/4`) i validació estricta.
- Pressupost global de cerca perquè un rubato impossible no bloquege la GUI.
- **32 tests** a `tests/test_rubato.py`; suite completa verda (1.484 tests).
- Encara sense model `mapa_tempo.csv`, `FORMAT = 3`, UI ni exportació.

### Documentació — subplà de rubato prioritari (2026-11-02)
- El disseny complet del rubato (29 decisions) viu a
  `00PER FER/DECISIONS_RUBATO.md`.
- S'ha d'executar **abans** de continuar amb la fase 7 del pla de
  simplificació. Les fases **7, 10 i 12** queden aturades fins que el subplà
  estiga complet i verificat.

### Política — la retrocompatibilitat no és prioritat (2026-11-02)
- Decisió global de l'operador: els canvis de format poden **rebutjar**
  projectes vells amb un error clar; no es fan migracions, lectors tolerants ni
  capes de compatibilitat.
- **Cap agent ha de preguntar per retrocompatibilitat** en una modificació de
  codi: la resposta per defecte és **no** i el canvi es documenta ací.
- Excepció de seguretat: un projecte no suportat es rebutja **sense tocar-lo**;
  mai se sobreescriu ni s'esborra.
- Documentat a `AGENTS.md`, `DEVELOPING.md`, `ROADMAP.md`, `README.md`,
  `docs/FLUX_DE_DADES.md` i `docs/PROJECTES.md`.

### Afegit — Fase 6: exportació de l'àudio editat (2026-11-02)
- **`Fitxer ▸ Exporta àudio…`** obri el diàleg natiu de desar i exporta la
  còpia WAV de treball a un fitxer nou.
- Perfils: **WAV** PCM 16 bits (mostreig original, 44,1 o 48 kHz), 24 bits i
  32 bits float; **MP3** 128/192/320 kbps; **FLAC** 16 bits; **AAC/M4A**
  256 kbps; **OGG Vorbis** q6; **Opus** 160 kbps.
- La llista de perfils es filtra amb `ffmpeg -encoders` en temps d'execució:
  només s'ofereix el que el paquet de cada SO pot escriure de debò.
- Exportació en un **fil** amb estat visible al log; escriptura **atòmica**
  (temporal + `os.replace`) i cap fitxer a mitges si falla.
- Protecció de la **còpia de treball**: no es pot exportar damunt d'ella.
  Qualsevol altre fitxer existent passa per la **confirmació de sobreescriptura
  del diàleg natiu** (com els DAWs); el projecte no guarda rutes absolutes de
  l'original.
- Nous tests: perfils i filtres, rebuig de destí/extensió/còdec, fallada sense
  temporals, exportació real WAV/MP3 i activació de l'acció a la GUI.

### Corregit — indicador del TAP i suite al dia (2026-11-02)
- L'indicador de destí ja no anuncia «TAP: tram 0» quan no hi ha cap tram de
  tempo seleccionat: mostra «TAP: tria un tram de tempo», coherent amb el
  comportament del 2026-11-01.
- Actualitzats els tests del TAP (ara seleccionen el tram; un parteix d'un BPM
  diferent perquè no passe pel valor per defecte), el test de l'offset absolut
  i les vistes generades (`ESQUEMA_UI.html`).
- Docstrings i documentació (`MARCADORS`, `EDICIO_OPERACIONS`, `ESQUEMA_UI`)
  alineats amb l'offset absolut i el TAP només amb tram seleccionat.

### Corregit — T (tap tempo) només amb clip de tempo seleccionat (2026-11-01)
- La hotkey `T` i la funció de tap tempo només actuen quan hi ha un clip de
  BPM/compàs seleccionat; sense selecció o amb acords/seccions seleccionats,
  no fan res.

### Corregit — downbeat (offset) absolut (2026-11-01)
- Les operacions d'ajust de BPM a partir de marcadors (`bpm_dels_marcadors`,
  `ajusta_bpms_marcadors`, `ajusta_bpm_minims_quadrats`) ja no desplacen
  l'offset (downbeat). L'offset només canvia quan l'usuari l'edita
  explícitament.

### Afegit — Fase 5: ajust d'un sol BPM i fusió amb tolerància (2026-11-01)
- Nou mòdul `app/tempo_ajust.py`: ajust per mínims quadrats i partició
  recursiva per llindar (40 ms per defecte).
- Acció «Ajusta un BPM (mínims quadrats) a partir dels marcadors» al menú
  Analitza, amb missatge i un sol desfer.
- Tests sintètics a `tests/test_tempo_ajust.py`.

### Afegit — Fase 4: compàs vs secció (2026-11-01)
- Dos botons: «＋ Compàs» (frontera només al mapa de tempo) i «＋ Secció»
  (frontera al mapa de tempo i a l'estructura).
- `marcadors.csv` guanya columna `tipus` (`compas` | `seccio`); lectura de
  tipus amb `pipeline.llegeix_marcadors_tipus`.
- Marcadors pintats amb colors diferents segons el tipus.
- Menú contextual del carril de tempo permet convertir un marcador entre
  compàs i secció.
- Format nou sense migració dels marcadors antics.

### Afegit — Fase 3: TAP robust i destí visible (2026-11-01)
- TAP de la barra principal usa mediana i descart d'intervals anòmals
  (rang 30–350, límits compartits).
- Afegit indicador visible del destí de Detecta i TAP (`lb_desti_accions`),
  actualitzat amb la selecció.
- Test `TestDestiAccionsFase3`.

### Netejat — documentació obsoleta (2026-11-01)
- Eliminat `docs/PROPOSTA_REGLES_v2.md` (contingut fusionat al contracte).

### Canviat — contracte: fusió de la proposta v2 (aprovada per l'operador) (2026-11-01)
- Afegits els grups de regles (plataforma/paritat/tempo) sense canviar la
  numeració vigent.
- Afegida la secció «Cobertura i invariants (proposta v2)» amb la taula I1–I7.
- Aplicat I7 al §13.7 i a la regla 12: el rubato es conserva com `0/0` al
  projecte; l'exportació pot generar una graella mètrica aproximada
  identificada com a tal, sense canviar els CSV del model.

### Afegit — Fase 1: constants i validació unificades (2026-11-01)
- Centralitzats els límits a `app/limits.py`: BPM 30–350, numerador 1–12,
  denominadors 2, 4 o 8.
- `tempo_map.valida_tempo` retorna valors normalitzats o aixeca `ValueError`.
- Totes les superfícies hi passen; entrada incorrecta s'avisa i no es converteix
  silenciosament en 4/4.
- Actualitzat §13.4 de `docs/REGLES_DE_LA_APP.md`.

### Afegit — Fase 0: línia base i corpus de prova (2026-11-01)
- Avaluador `eines/avalua_tempo.py` amb mètriques sintètiques i casos buits.
- Notes de verificació a `docs/NOTES_VERIFICACIO.md`.

### Afegit — Fase 2: fuzzer d'invariants i proposta de regles (2026-11-01)
- Estès `tests/test_gui.py` (`TestFuzzerReglesIVista`) amb ≥ 20 seeds deterministes
  (`test_tongada_amplia`, seeds 1–20, n=30) i l'operació `quantitza tot`.
- Afegida `docs/PROPOSTA_REGLES_v2.md` amb els invariants candidats I1–I7, la
  cobertura actual i la proposta de reorganització de regles (sense aplicar).
- No s'ha modificat `docs/REGLES_DE_LA_APP.md`.

### Canviat — validació unificada del tempo i el compàs (2026-11-01)
- Els valors d'edició comparteixen ara els límits BPM 30–350, numerador 1–12
  i denominadors 2, 4 o 8; `0/0` continua sent l'opció explícita per al rubato.
- Els camps de la barra, els diàlegs, l'Editor, el TAP, els marcadors i l'anàlisi
  guiada rebutgen entrades invàlides en lloc de convertir-les silenciosament en
  4/4; ×2/÷2 no canvia el valor si el resultat queda fora del límit. En carregar
  un mapa de CSV mal format, es repara amb un avís visible i una traça al registre.
- Afegides proves per als límits, l'absència de mutació parcial i la reparació
  avisada dels CSV.

### Afegit — avaluació del tempo sobre corpus local (2026-11-01)
- `eines/avalua_tempo.py` calcula error de BPM i downbeat, alineació dels
  compassos dins ±70 ms, compassos sobrants/absents, error màxim i deriva.
- El corpus d'àudio queda local i opcional; la prova sintètica no necessita
  plugins ni fitxers comercials. Sense anotacions, l'eina informa que no hi ha
  dades en lloc d'inventar una línia base.
- Validats els camps opcionals de les anotacions per evitar errors de tipus
  (`None` cap a `float`/`int`); l'avaluador queda sense diagnòstics Pylance.
- Les notes de verificació i el format de les anotacions són a
  `docs/NOTES_VERIFICACIO.md`.

### Afegit — edició bàsica dels extrems d'àudio (2026-11-01)
- Les nanses de la forma d'ona retallen o afegeixen silenci a l'inici i al final;
  la previsualització acompanya el gest i reutilitza el snap del timeline.
- En deixar anar, la còpia WAV, acords, seccions, mapa, offset i marcadors
  s'actualitzen plegats. Els fades de 4 ms es mantenen a les vores noves.
- Desfer/refer inclou snapshots temporals d'àudio i comparteix el límit de 10
  accions amb les edicions musicals. Les fallades durant la publicació restauren
  els CSV i mantenen l'àudio anterior.
- Els backups versionats inclouen també `marcadors.csv`.
- Afegides proves de les quatre nanses, retall/afegit, offset, cobertura,
  desfer/refer mixt i fallada de publicació. L'exportació d'àudio continua
  pendent.

### Canviat — backups coherents amb l'àudio de treball (2026-11-01)
- Els backups versionats ara inclouen `audio/` i es publiquen només després
  d'haver copiat tots els fitxers, de manera que no queda una còpia parcial
  visible si falla l'operació.
- La detecció de canvis d'àudio usa mida i data de modificació, evitant llegir
  WAVs grans sencers a cada autosave. Afegides proves de còpia i canvi del WAV.

### Canviat — importació directament dins del projecte (2026-11-01)
- Els formats d'entrada incompatibles es converteixen en un temporal dins
  `audio/`, es validen i després es publiquen com a WAV de treball. No es deixa
  cap `<nom>_convertit.wav` al costat de l'original, que es conserva intacte.
- Afegides proves de conversió dins del projecte i de fallada sense deixar
  àudio parcial.

### Canviat (2026-11-01) — fades curts als talls d'àudio
- El contracte del §13.9 passa de buscar passos per zero a tallar al fotograma
  més pròxim i aplicar fades d'entrada/eixida de 4 ms a les vores noves entre
  àudio i silenci, seguint el patró de protecció contra clics d'Ableton Live.
- El crossfade entre clips amb àudio queda ajornat: l'abast inicial continua
  sent un únic WAV editat només als extrems.

### Canviat (2026-11-01) — historial de desfer limitat a 10 accions
- L'historial global conserva les 10 accions més recents, tant musicals com
  d'àudio; superar el límit avisa que l'acció més antiga s'ha descartat.
- La limitació manté àudio i model sincronitzats quan una edició del WAV es
  desfà o es refà junt amb els canvis musicals.

### Corregit (2026-11-01) — el mapa conserva la graella amb offset negatiu
- `TempoMap` extrapola el primer tram abans de l'inici de la WAV. Això manté
  les línies de compàs i la validació correctes si es retalla l'àudio més enllà
  de l'offset del compàs 1.
- Afegides regressions per a la posició musical, les fronteres i el re-tempo
  amb offset negatiu.

### Canviat (2026-11-01) — contracte per a edició bàsica d'àudio
- **`docs/REGLES_DE_LA_APP.md`**: aclarit que la regla #6 protegeix els WAVs
  musicals silenciosos generats, no la còpia WAV font del projecte.
- Afegit el §13.9, aprovat per l'operador, per definir com retallar i afegir
  silenci als extrems transformant alhora l'àudio, els temps del model, els
  marcadors i l'offset. Es mantenen la cobertura total, l'àudio original i els
  WAVs musicals exportats intactes; cada canvi és atòmic i desferable.
- Els backups versionats hauran d'incloure el WAV de treball perquè l'àudio i el
  model es restauren sempre des del mateix estat.
- El §13.9 és un requisit documentat, encara no implementat; els tests i el
  codi s'afegiran en la fase corresponent.

### Corregit (2026-10-25) — les edicions mètriques mantenen la duració en segons
- **`app/tempo_map.py`**: afegit paràmetre opcional `preserva_fi_idx` a
  `neteja_trams()`, `normalitza_trams()` i `valida_i_normalitza_compassos()` per
  poder preservar el `fi` original d'un tram específic quan es fa una edició
  mètrica que ha de conservar els segons. Abans, normalitza_trams() re-derivava
  tots els fi des dels ini següents, fent que el fi del clip editat es perdés i
  el clip s'estirés o encogia incorrectament.
- **Edicions mètriques**: `canvia_compassos_tram()` i `canvia_bpm_local()`
  passen `preserva_fi_idx=i` en validar/normalitzar el mapa (inclòs el camí del
  diàleg/barra en canviar la signatura: per exemple, passar de 3/4 a 7/8 no
  altera els segons d'inici i final del clip.
- **Exemple**: clip 0-8s a 120 BPM (4 compassos)
  - ×2 → 0-8s a 240 BPM (8 compassos, mateixa duració)
  - ÷2 → 0-8s a 60 BPM (2 compassos, mateixa duració)
- **Test**: `test_tempo_trams` › `test_compassos_mes_menys_i_doblar` ara verifica
  que `out[0][1]` (el fi) es manté en 8.0s per a totes les operacions (+1, -1,
  ×2, ÷2).
- **Regressió**: canvi de signatura 3/4→7/8 provat al backend i des de
  `Visor.edita_tempo_objectiu()`, incloent-hi trams interiors i finals.
- **Docs**: `docs/EDICIO_OPERACIONS.md` actualitzat per especificar que ×2/÷2
  mantenen els segons immòbils i només recalculen el BPM.
- Suite **1.386 OK** (1 skip), pyflakes net.

### Documentació (2026-10-23, 11p) — les regles de temps/compàs, al canònic
- **`docs/REGLES_DE_LA_APP.md`** incorpora el **§13 «Temps, compàs i graella»**
  (13.1–13.8 + notes d'aplicació): els segons com a font de veritat, el mapa com
  a amo de la graella, cobertura/contigüitat, compassos enters i valors, re-tempo
  local (**sense *ripple***), fronteres i marcadors, **clips en segons (`0/0`)** i
  detecció/export del mapa. Passa a ser l'**únic document normatiu**.
- **Fusionats i arxivats** a `docs/archive/`: `REGLES_TEMPS_GRID.md` (contracte
  vell) i `FLUX DE TEMPO VARIABLE.md` (especificació del re-tempo; el seu §5, amb
  el «mínim de 0,5 s», ja estava superat). Les **referències repuntades** a
  `§13.x` a tot el codi, els tests, `AGENTS.md`, `ROADMAP`, `docs/` i
  `concatena.py` (19 ocurrències).
- **Tres contradiccions eliminades** (el codi ja no les feia): «el BPM
  arrossega les fronteres següents» (§13 antic), «el marcador és independent»
  (`MARCADORS.md`, `ESQUEMA_UI.md`, `ANALISI_GUIAT_v3.md` → ara §13.6) i «el tram
  de tempo només s'edita amb diàleg emergent» (§11 → també franja Editor i
  llista ⑭).
- Suite **1.368 OK** (1 skip), pyflakes net.

### Corregit (2026-10-23, 11v) — regla #5: la UI no fabrica trams
- **`visor._desa_csvs_base`** muntava a mà el tram únic a partir del transport
  (`self.bpm`/`self.bpb`) i **no** refrescava `self.tempo_map`: es podia desar
  un `tempo.csv` a 140 BPM mentre la graella encara anava a 120 (dues fonts de
  veritat). Ara la sincronització la fa el **punt únic**
  (`_refresca_tempo_map`), que rederiva model **i** mapa alhora.
- **Test**: `test_edicio` › `TestLlistaTempo.test_desar_no_deixa_el_mapa_derivat_endarrerit`
  (comprova model, mapa derivat **i** el `tempo.csv` del disc).
- Docs: regla #5 (punt únic + «la UI no munta trams»). Suite **1.385 OK**.

### Corregit (2026-10-23, 11u) — regla #4: sense durada, el mapa no es destrossa
- **`tempo_map.neteja_trams`** amb `durada == 0` (WAV absent o encara no
  carregat) posava el `fi` de l'últim tram a **0**: el tram quedava **invertit**
  (10 → 0) i el mapa es desava així (un projecte amb l'àudio il·legible perdia
  el mapa). Ara, si la durada no es coneix, la cobertura **no s'imposa** i es
  conserva el `fi` propi. Amb durada > 0 tot igual (l'últim acaba a la WAV).
- **Test**: `test_tempo_map` › `test_sense_durada_el_mapa_no_es_destrossa`.
- Docs: §13.3. Suite **1.384 OK** (1 skip).

### Canviat (2026-10-23, 11t) — regla #3: banda de BPM al re-tempo (decisió)
- **Arrossegar una frontera** ja no pot deixar un tram **amb compàs** fora de
  **30–350 BPM**: com que N es conserva, un clip d'1 ms demanava **1.200.000
  BPM** (i el veí, 80). Ara el gest **es rebutja** i l'avís diu **entre quins
  segons** sí que hi cap. Continua **sense** mínim de 0,5 s.
- **Els clips rubato (`0/0`) no tenen cap regla**: es mouen lliurement (sense
  mínim ni banda). Però **el seu veí amb compàs sí**: abans la branca «algun
  costat va en segons» deixava eixe costat amb el BPM vell i, per tant, amb un
  **nombre de compassos fraccionari** (fora de graella). Ara conserva N, en
  deriva el BPM i respecta la banda.
- **`_bar_quarters(0, 0)`** ja no peta (`ZeroDivisionError`): un tram en segons
  val 4 de notació.
- **Tests**: 2 reescrits (codificaven la decisió del 22-10 «drag sense banda»:
  `test_arrossegar_dins_de_la_banda_es_lliure`,
  `test_no_es_pot_deixar_un_tram_fora_de_la_banda`) + 3 de nous (veí mètric d'un
  rubato re-tempa, veí mètric respecta la banda, dos rubatos són lliures) i 2
  actualitzats (vora d'un mètric i test del visor).
- Docs: §13.5 (banda), §13.6 («arrossegar és lliure» + taula), §13.7 (vores del
  rubato). Suite **1.383 OK** (1 skip).

### Corregit (2026-10-23, 11s) — regla #2: la contigüitat del mapa, estructural
- **`TempoMap.__init__`** re-deriva el `fi` de cada tram a partir de l'`ini` del
  següent (l'últim conserva el seu): una llista amb **forats o encavalcaments**
  (CSV editat a mà, client antic) ja **no pot** produir una graella trencada.
  És el mateix criteri que `neteja_trams` al model, però a la capa derivada, de
  manera que quede garantit encara que un camí nou s'oblide de normalitzar.
- **`visor._refresca_tempo_map`**: comentari del punt únic de reparació
  reescrit (havia quedat tallat en fusionar les regles #1 i #2).
- **Tests**: +2 (`TempoMap` amb forat i amb encavalcament → contigu; i la
  bateria al visor —afegir tall, desfer, refer, moure la frontera, eliminar,
  desfer— amb la invariant comprovada després de **cada** gest).
- Docs: `REGLES_DE_LA_APP.md` #2 i §13.3. Suite **1.379 OK** (1 skip).

### Documentació (2026-10-23, 11r) — les referències de tests, al dia
- El canònic citava **fitxers de test que no existeixen** (eren noms de *classes*
  de la ronda de fusió de suites): `test_regles_or.py`, `test_regla12_export.py`,
  `test_requirements.py`, `test_vista_segueix_model.py`, `test_regla11_paritat.py`,
  `test_seccions_contigues`, `test_cobertura_viu`. Ara apunten al **fitxer real ›
  classe real** (`test_edicio.py` › `TestRegla1OrdreEstricte`…,
  `_regla11_paritat___Base`, `TestCoberturaViu`; `test_pipeline.py` ›
  `GuardAvxTests`, `TestRegla12ParitatExport`, `CoberturaTests`; `test_gui.py` ›
  `_vista_segueix_model___Base`).
- Mateixa correcció a `PROJECTES.md`, `PARTITURA_EXPORT.md`, `SEGURETAT.md`,
  `ESQUEMA_UI.md` i `PORTABILITAT_WINDOWS.md` (aquest, a més, ja no proposa
  `unittest tests.test_pipeline_export …`: mana `discover -s tests`, com el CI).
- Suite **1.377 OK** (1 skip), pyflakes net.

### Afegit (2026-10-23, 11q) — regla #1: l'estat invàlid no pot existir
- **`tempo_map.neteja_trams(trams, durada)`** → `(trams, avisos)`: el punt únic
  de reparació del mapa (inici negatiu → 0; inici repetit, descartat; inici fora
  del tema, descartat; fi abans de l'inici, recalculat). `normalitza_trams`
  queda com a embolcall sense avisos.
- **`visor._refresca_tempo_map`** mostra els avisos (caixa d'informació + log,
  **sense repetir-los** a cada refresc): reparar mai no és silenciós.
- **Inici duplicat impossible per construcció**: `tempo_map.afegeix_tall` no
  crea el tall si ja hi ha una frontera en eixe instant.
- **`Inici (s)` i `Fi (s)` a la franja Editor** (només en mode tempo, camp nou
  `ed_fi`): mouen **la frontera** (§13.6) amb re-tempo local del clip i del veí;
  l'**inici del 1r** clip i la **fi de l'últim** es **rebutgen amb avís**; si
  l'instant demanat no és possible, s'aplica el més a prop i s'avisa; amb un
  costat en segons (`0/0`) no es recalcula cap BPM. Si el BPM/compàs del
  formulari no s'ha tocat, no es reimposa (desfaria el moviment).
- **Docs**: `REGLES_DE_LA_APP.md` #1 (repara i avisa) i §13.6 (taula
  d'inicis/fis), `ESQUEMA_UI.md` ⑫, `EDICIO_OPERACIONS.md` #13.
- **Tests**: +8 (avisos de `neteja_trams`, `afegeix_tall` sense duplicat,
  moviment d'inici/fi amb recalcul del veí, rebuig dels extrems, rubato intacte,
  camp Fi visible només en tempo). Suite **1.377 OK** (1 skip), pyflakes net.

### Afegit (2026-10-22, 11o) — llista de clips de **tempo/compàs** editable
- **Tercera llista** a l'Inspector, al costat d'acords i seccions:
  `QTableWidget` amb **Inici (s) · Fi (s) · BPM · Compàs** (a un clip rubato, la
  columna Compàs diu «segons»). Una fila per tram del mapa.
- **Mateix tracte que les altres dues** (regla d'or #11): clic → selecciona el
  clip al timeline i hi porta el cursor; **doble-clic → franja Editor**; botó
  dret → el **mateix** menú contextual del carril (`_menu_de_llista`).
- **Franja Editor amb mode tempo**: les etiquetes passen a **BPM:** i
  **Compàs:** (el camp de compàs accepta `4/4`, `0/0` o «segons»); «Aplica»
  crida `edita_tempo_objectiu` (re-tempo local + desfer). *(11q: Inici i Fi ja
  s'hi poden escriure.)*
- **`_on_clip_selected`**: seleccionar un clip de tempo ja **no buida** la
  franja (abans ho feia perquè no hi havia editor de tempo).
- **Tests**: +6 (`TestLlistaTempo`: files/columnes, clic, doble-clic, aplicar
  BPM/compàs, `0/0`, compàs invàlid amb avís) i actualitzat el de
  `test_despatx_edicio` a la conducta nova → **1.368 OK** (1 skip), pyflakes net.

### Afegit (2026-10-22, 11n) — clips **en segons** (rubato) al carril de tempo
- **Regla nova de l'operador**: qualsevol clip de tempo/compàs pot existir **en
  segons** (compàs `0/0`), al mig del tema. Dura el que diu l'àudio; no té
  graella, ni compassos enters, ni obligació de caure en una línia.
- **`tempo_map.py`**: `Tram.lliure` / `num_ef` / `den_ef` / `bpm_ef` (0/0 →
  100 BPM 4/4 per a l'aritmètica). `normalitza_trams` i `TempoMap` conserven el
  0/0; `grid_lines` no dibuixa res dins del clip (sí la línia que l'obri);
  `label`/`fmt_pos` mostren temps; `snap` no encaixa res; el validador de
  compassos enters ignora les fronteres i els intervals que toquen un clip
  lliure. `canvia_bpm_local` accepta entrar i eixir del mode segons;
  `mou_frontera_retempo` mou la frontera sense tocar cap BPM quan un costat va
  en segons; `canvia_compassos_tram` i el pre-roll el rebutgen amb avís.
- **`dialegs.py`**: casella «En segons (sense compàs: rubato)» al diàleg del
  clip (apaga el camp del compàs).
- **`timeline_layers.py`**: el clip en segons es pinta amb color propi i
  l'etiqueta «segons · N s».
- **`visor.py`**: el transport (BPM/compàs/beat_type) només pren valors d'un
  primer clip **amb** compàs (0/0 no deixa `bpb=0`).
- **Partitura**: els clips en segons s'exporten com a compassos a 100 BPM
  (últim compàs parcial si cal).
- **Tests**: +14 (model, CSV, diàlegs, barra) → **1.362 OK** (1 skip), pyflakes net.
- **Barra de temps** (`main.py`): casella **«En segons»** al costat del compàs
  (aplica `0/0` al clip objectiu). Escriure **0 BPM** ja no es converteix en 30
  en silenci: avisa i indica la casella.
- **Corregit el bloquejador real** (`visor._refresca_tempo_map`): el mapa es
  reconstruïa des del transport i **forçava el tram 0 a 4/4 al BPM de la
  barra**; amb un sol tram, a més, el substituïa sencer. Per això un clip en
  segons «no es quedava». Ara un 0/0 es respecta (transport inclòs).
- **`DialegTempoMapa`** («Mapa de tempo i compàs»): la columna «Compàs» també
  accepta `0/0` (= clip en segons) i una fila amb BPM 0 ja no desapareix en
  silenci.
- Docs: `REGLES_TEMPS_GRID.md` §4, §5 i §10 reescrita.

## [Unreleased]

### Documentació — mapa complet de funcionalitats (2026-11-09)
- Nou `docs/FUNCIONALITATS_AUTO_CHORDS.ods`: 9 fulls (resum, llegenda, mapa
  mental, 198 fitxes d'acció, menús, botons, dreceres, diàlegs i flux de
  treball) amb què fa cada acció, des d'on s'executa (menú, botó, drecera,
  contextual, ratolí, diàleg o automàtic), disponibilitat i límits.
- El full **Funcionalitats** té autofiltre a la capçalera i el **Mapa mental**
  presenta la jerarquia àrea → grup → acció. Generat a partir del codi
  (menús, barres, visor, timeline, diàlegs i export).
- **Automatitzat**: `eines/genera_funcionalitats.py` genera l'ODS des de
  `eines/funcionalitats_dades.json` (una fila per línia, editable). Integrat a
  `make docs` i `make docs-check`; el guardat és determinista (dates fixes al
  ZIP), així que regenerar sense canvis no deixa diff binari.
- Nova dependència de desenvolupament: `odfpy==1.4.1`.

### Canviat — model de tempo simplificat (2026-11-07)
- **El tram 0 és un clip normal**: `_refresca_tempo_map` ja no el sobreescriu
  amb el transport. El transport (`bpm`, `bpb`, `beat_type`) és només una
  vista/editor que se sincronitza des del clip 0; només es crea un tram des del
  transport si el mapa és buit.
- **Model permissiu**: `aplica_tempo_validat`, `_normalitza_mapa_viu` i
  `mou_frontera_retempo(..., permissiu=True)` només exigixen BPM/compàs vàlids,
  contigüitat, cobertura i una durada mínima de **86 ms** (`1/8` a 350 BPM,
  `limits.TEMPS_MIN_CLIP`). Ja no cal «almenys un beat sencer» ni que les
  fronteres interiors caiguen en una línia de beat: són lliures i el snap és
  opcional. El primer clip pot ser pre-roll i queda exempt del mínim.
- **Referència base manual per al recalcul**: la barra 2 té `Ref. recalc`
  (BPM + compàs `x/x`). És una referència **global i manual** per a tots els
  recalcs; ja no s'agafa el BPM/compàs del clip pare, del veí ni del transport.
  Es desa a `tempo.ref` del `.acproj` i, si no hi és, s'hereta el tempo/compàs
  del projecte. `tempo_recalc.recalculca_tram()` busca compassos sencers i pot
  canviar BPM, compàs o `N`; si no hi ha solució, es queda el valor anterior i
  s'avisa. Si hi ha **beats detectats** dins del clip, el seu nombre és una
  restricció forta i **pot corregir la base**: 7 beats → `7/4`; 14 → `7/4`
  N=2 (no `2/4` N=7); 8 → `4/4` N=2 (no `8/4` N=1). Sense beats detectats,
  s'inferixen de la referència BPM (`D × BPM_ref / 60`) quan cauen a prop d'un
  enter (±0,2); si no, es calcula per durada.
- **Marcadors com a `N` fix**: «BPM dels marcadors» usa el nombre de compassos de
  cada interval de marcadors com a `N` fix i la **referència base** per al
  BPM/compàs. Si hi ha beats detectats dins l'interval, el seu nombre mana
  sobre el `N` estimat i pot corregir el compàs (7 beats → `7/4`; 14 → `7/4`
  N=2; 8 → `4/4` N=2). L'acció `+` també recalcula els dos costats del tall
  amb la referència base.
- La validació estricta (`valida_i_normalitza_compassos`,
  `_millora_signatures_clips`, `ajusta_bpm_a_compassos`,
  `retempo_tram_detectat`) es conserva per a detectors i accions explícites, però
  **no** és el camí general d'edició.
- **Rubato i pre-roll** continuen com estaven: segons invariables, BPM/compàs
  derivats i pre-roll només a la frontera `0→1`.
- Docs: `docs/REGLES_DE_LA_APP.md` §5, §8 i §13 reescrits al model nou;
  `docs/EDICIO_OPERACIONS.md` i `docs/recerca/PLA_MAPA_TEMPS.md` actualitzats
  amb la referència base manual.
- Suite: **1517 OK** (1 skip), `pyflakes` net.

### Corregit — graella i metrònom amb edicions manuals (2026-11-08)
- Un canvi de compàs a **≤20 ms** d'una línia de compàs s'imanta a la línia:
  no es duplica el compàs, no salta la numeració i el metrònom continua. El
  cas real era un canvi 4/4→7/4 a `125.998042 s` quan la línia 4/4 era a
  `125.997924 s`.
- `TempoMap.pos()` arredoneix la distància a la subdivisió de 1/32 abans de
  calcular beat/subdivisió; així els offsets d'integració (~1e-8 negra) no
  fan que `metronom.mescla_metronom()` perda el sample de beat.
- **Regla del múltiple al recalcul**: si la signatura de la referència base
  encaixa exacta amb els beats del clip, mana ella. 20/24/28 beats amb base
  4/4 → 4/4 N=5/6/7 (no 5/4/6/4/7/4); 12/36 amb base 3/4 → 3/4 N=4/12; 6/12
  amb base 6/8 → 6/8 N=2/4. Amb `n_fix`, només val si `N` coincidix; la
  signatura base n'està exempta de `n_max` (clips llargs).
- **Fusionar/eliminar una frontera recalcula el clip afectat** amb la
  referència base i els beats. Cas real: 40 beats fusionats a 4/4 → 4/4 N=10 a
  144.732 BPM, sense moure la frontera. Si no pot quedar sencer, avisa.
- **Canvi manual de compàs amb N no enter**: es rebutja i s'obri un diàleg amb
  opcions per reparar-lo (ajustar el BPM a N enter o canviar a la signatura
  canònica del recalcul). Així una edició manual no deixa el clip fraccionari.
- **Candidats degenerats i K±1**: s'exclouen `2/8`/`1/8`/`1/4` amb `N>1`; si
  `K` no factoritza (13, 17, 19, 23…), es prova `K−1`/`K+1`, es prefereix el
  múltiple de la referència i s'informa amb `beats_detectats`/`beats_ajustats`.
- **Avisos de BPM i octava**: cada recalcul informa de desviacions >12 % i de
  sospita d'octava (ratio ≈2 o ≈0,5); les GUI ho mostren amb `avis_editor` i
  també s'aplica a «BPM dels marcadors».
- Tests de regressió amb canvis de compàs a ±0,1 ms i ±10 ms, canvi de tempo a
  mig compàs, regla del múltiple, fusió de 40 beats i diàleg de reparació.
- Suite: **1534 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Afegit — N compassos al diàleg de tempo (2026-11-08)
- El diàleg d'un clip de tempo incorpora **N compassos**. Quan «N mana», N i
  el compàs `x/x` són l'entrada i el BPM es recalcula automàticament
  (`N · bq · 60 / durada`); les fronteres en segons no es mouen i els veïns no
  es toquen. És el mode A; el mode B (mantindre BPM i moure la frontera del
  veí) queda pendent.
- Tests del diàleg i de `edita_n_compassos`; suite **1537 OK** (1 skip).
- `edita_n_compassos` valida **localment** el clip editat (permisiu) i no es
  bloqueja per altres clips del mapa que estiguen fora de graella; el
  grid/metrònom robustos toleren la resta.

### Millorat — sincronització global de reproducció (2026-11-08)
- El cursor, el lliscador, el temps, el ressaltat i les llistes d'acords,
  estructura i tempo s'actualitzen a **16 ms** (~60 fps). `_tiquet` ja no
  repobla el model: només llig l'estat viu i pinta, perquè 16 ms siga viable.
- Nou calibratge **«Retard global de reproducció…»** al menú Edita: el mateix
  desplaçament s'aplica a tot el que seguix el play (cursor, llistes, temps i
  ressaltat), per compensar el buffer de cada equip; es desa a les opcions del
  projecte. El cursor no retrocedix per davall de l'àncora de reproducció,
  seek o loop.
- Suite: **1539 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Afegit — avís emergent de grid trencat (2026-11-09)
- `tempo_map.problemes_compassos_sencers()` detecta clips normals amb `N`
  fraccionari, sense comptar rubatos ni el pre-roll vàlid.
- El visor comprova el mapa **cada vegada que reconstrueix la graella**
  (`_refresca_tempo_map`) i emet `mapaInconsistent`.
- La finestra mostra un `QMessageBox` amb els clips afectats, BPM/compàs i
  `N`; s'executa en carregar i després de cada canvi de mapa. Només es repeteix
  quan el text de l'estat trencat canvia.
- El diàleg permet **conservar el canvi** o **descartar-lo**: descartar executa
  l'undo de tota l'operació que va deixar el mapa trencat.
- Tests del diagnòstic i del senyal; suite: **1579 OK** (1 skip), `pyflakes` i
  `docs-check` nets.

### Netejat — botó «Obre àudio» retirat de la barra (2026-11-09)
- **Obre àudio** desapareix de la barra de Treball; continua a
  **Fitxer ▸ Obre àudio…** (`Ctrl+O`).
- La guia ràpida ja indica el camí del menú.
- Suite: **1577 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Netejat — botons sense equivalent propi, icones als talls (2026-11-09)
- Retirats de la barra els botons **Detecta el compàs 1**, **Exporta WAV's**,
  **Exporta partitura** i **Obre la carpeta de sortida**; les funcions
  continuen als menús **Analitza** i **Fitxer**.
- **＋ Temps+Secció** i **＋ Marcador** ara tenen icones (`compass` i
  `map-pin`) sense perdre el text.
- Suite: **1577 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Canviat — quatre llistes en una fila i panell d'acords tancat (2026-11-09)
- Les llistes d'acords, seccions, tempo i marcadors comparteixen **una sola
  fila**, en compte de tres dalt i els marcadors davall.
- El panell **Tipus d'acord** arrenca **tancat per defecte**; s'obri des de
  *Visualitza ▸ Mostra els tipus d'acord*.
- Suite: **1577 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Corregit — Quantitza BPM preserva el pre-roll i l'offset (2026-11-09)
- La quantització de BPM ja **no tracta el pre-roll com un compàs musical**:
  conserva el primer clip `0 → offset` i comença a quantitzar a l'offset.
- Això evita que el compàs 1 quede dins el segon clip, que el grid es trenque
  i que el metrònom accentue malament.
- Si el pre-roll acaba abans de l'offset (mapa ja inconsistent), s'avisa i no
  es toca res.
- Tests de pre-roll preservat i de pre-roll inconsistent.
- Suite: **1576 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Afegit — quantització de BPM amb 0, 1 o 2 decimals (2026-11-09)
- L'acció **Quantitza BPM** ara oferix **Sense decimals**, **1 decimal** i
  **2 decimals**, tant al submenú com al botó **BPM…**.
- `quantitza_bpm(0/1/2)` continua conservant els compassos i reencaixant les
  fronteres; els rubatos no es quantitzen.
- Els empats s'arredonixen amb **ROUND_HALF_UP**: `144,5 → 145`, `145,25 → 145,3`.
- Suite: **1574 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Corregit — Enter/+ tornen a recalcular si el tall deixa compassos fraccionaris (2026-11-09)
- `talla_tempo()` intenta primer conservar BPM/compàs; si el tall deixa un
  clip amb un nombre no enter de compassos, aplica el recalcul guiat amb la
  referència del clip (no la referència global).
- Així `Enter` i `+` no es queden amb clips fraccionaris quan cal ajustar-los.
- Test de regressió: tall a `12,5 s` en un clip de `60 s` a 120 BPM.

### Canviat — marcadors independents i talls separats (2026-11-09)
- Els **marcadors ja no estan lligats** al tempo ni a l'estructura: no es mouen
  amb les fronteres ni s'esborren quan una frontera desapareix.
- **`M`** crea només un marcador lliure; **`Enter`** parteix només el tempo;
  **`0`** parteix només l'estructura; **`+`** parteix tempo i estructura.
  Cap d'estes accions crea marcadors automàticament.
- Nova **llista de marcadors** (`Temps (s)`, `Tipus`) amb doble-clic per editar
  i menú contextual per eliminar; els canvis entren a desfer/refer.
- `marcador_tipus` s'inclou a l'estat de desfer; tipus nou `marcador`.
- `afegeix_marcador` antic queda només com a camí de compatibilitat intern.
- Suite: **1571 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Corregit — Snap Auto no ha d'usar els beats QM (2026-11-09)
- Els talls, canvis de frontera, afegir tram, partir i recalcular clips
  passaven els beats QM encara que el Snap estiguera en **Auto**. Ara només
  s'usen amb **Snap Beats QM**; en Auto mana la graella BPM/compàs.
- Això evita que un tall a una línia de compàs d'un tema a 55 negres amb punt
  canvie el BPM (p. ex. 82,522 o 73,324) només perquè hi ha un beat QM prop.
- La reparació de compàs també respecta el mode de Snap.
- Test de regressió: amb Snap Auto, `mou_frontera_retempo` rep
  `beats_qm=None`.
- Suite: **1566 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Corregit — recompte robust en talls sense snap (2026-11-08)
- Nova tolerància operativa `TOL_TALL = 50 ms` per classificar els beats
  pròxims a una frontera moguda sense snap. Així un moviment d'1 ms no canvia
  el nombre de negres d'un clip.
- Si un beat cau dins la franja de 50 ms, s'avisa del recompte ambigu; si el
  recompte exacte abans/després canvia en moure la vora, també s'avisa.
- El criteri és únic a `_recalcula_costats`, marcadors i reparació; el snap
  continua sent opcional i no es mou cap frontera automàticament.
- Tests de tolerància, frontera exacta i avisos de tall.
- Suite: **1565 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Corregit — unitat del beat en el recalcul (2026-11-08)
- El recompte de beats d'un clip passa per un helper únic
  (`tempo_recalc.n_negres_del_clip`) amb una sola tolerància de frontera i
  retorna `None` si no hi ha cap beat, en compte de `0`.
- S'eliminen els arredoniments prematurs de `K`: 3 beats de negra amb punt
  (4,5 negres) donen **9/8 N=1**, i 5 corxeres (2,5 negres) donen **5/8 N=1**.
- La reparació de compàs també aplica el `beat_factor`; abans no ho feia.
- El fallback avança un **beat detectat** (1,5 negres amb negra amb punt,
  0,5 amb corxera; 1,0 si els beats són inferits), no una negra fixa.
- L'avís distingix els beats inferits: «sense beats detectats; durada
  incompatible amb compassos sencers» en compte de «beats ajustats».
- Tests de contracte entre `_recalcula_costats`, marcadors i reparació, més
  9/8, 5/8, frontera i `n_beats=0`.
- Validació inicial amb `De res - cop de sort_55bpm_C12_8`: QM dona 273
  beats amb intervals de ~1,091 s (54,98 negres amb punt/min), coherent amb
  el 6/8 real; queda provar el flux complet de mapa/reparació.
- Suite: **1562 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Afegit — unitat del beat detectat (2026-11-08)
- Nou selector **Beat detectat** a la barra 2: `negra` (defecte), `negra amb
  punt`, `corxera` o `blanca`. El recalcul convertix K a negres abans de
  repartir compassos; per defecte el comportament és idèntic a l'anterior.
- Permet treballar 6/8 amb el detector en negra amb punt (2 beats → 3 negres
  → 6/8 N=1) sense que els compassos estàndard canvien.
- Es desa a `tempo.beat_unit` del `.acproj`; els projectes vells queden en
  `negra`.
- Suite: **1542 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Afegit — anàlisi d'acords al rang A–B (2026-11-08)
- Nova acció **Analitza ▸ Analitza acords al rang A–B…**: amb un loop A–B
  marcat, analitza només eixe tram (retall PCM amb 2 s de pre-roll i 1 s de
  post-roll), aplica la neteja i la graella de «Quantitza» i **fusiona només
  els acords del rang**. No toca BPM, estructura ni els acords de fora.
- Actualització en viu del visor amb **una sola operació de desfer** (no
  recarrega el projecte ni buida l'historial).
- Mínim 0,5 s de rang; el model resultant continua cobrint 0 → durada.
- Suite: **1551 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Canviat — encaix de l'anàlisi unificat amb Quantitza (2026-11-08)
- «Encaixar a graella» de l'anàlisi d'acords usa el **mateix nucli**
  (`graella.quantitza_boundaries`) i les **mateixes graelles** que «Quantitza el
  model»: absorció de col·lisions, finals derivats i cobertura.
- La graella per defecte passa a **corxera = 1/2 temps** (2 posicions per
  temps). Els projectes/opcions vells amb `divisio` es migren.
- L'anàlisi rep una **còpia del `TempoMap`** en llançar-se; si és variable,
  cada acord es quantitza amb la graella del seu tram.
- Corregit: `Feina` no guardava eixa còpia (`self.mapa`) i l'encaix petava
  amb `'Feina' object has no attribute 'mapa'`.
- Suite: **1544 OK** (1 skip), `pyflakes` i `docs-check` nets.

### Refactor — modularització completa (2026-11-06)
- `app/main.py`: 4.858 → **1.511 línies**; extret a `*_ui` (`analisi_ui`,
  `barres`, `edicio_ui`, `export_ui`, `marcadors_ui`, `menus`, `opcions`,
  `projecte_ui`, `tap_ui`, `temps_ui`), `feines.py`, `info_box.py` i
  `drag_drop_ui.py`. Els overrides de Qt es queden a `Finestra`.
- `app/pipeline.py`: 2.235 → **89 línies** (façana); dividit en
  `pipeline_model/io/vamp/edicio/mapa/derivats/estructura/export`.
- `app/visor.py`: 5.602 → **4.447 línies**; extret a `visor_editor`,
  `visor_io`, `visor_llistes`, `visor_marcadors`, `visor_tempo`,
  `visor_transport` i `visor_ui`.
- `app/timeline.py`: 2.189 → **2.135 línies**; extret `timeline_geometry.py`.
- `app/dialegs.py`: queda en **25 línies** (façana); extret a `dialeg_*`.
- Tests de contracte: `test_pipeline_contracte.py` i
  `test_timeline_contracte.py`.
- Suite: **1.490 tests OK** (1 skip), `pyflakes` net i smoke OK.

### Canviat — neteja de codi mort, fix multiplataforma i guardrail de BPM (2026-11-06)
- `app/vamp_params.py` resol els descriptors `.n3` amb `pipeline.VAMP_DIRS`
  (Linux/Windows/macOS) en lloc de rutes Linux hardcodejades. A Windows i
  macOS els paràmetres del Chordino ja no queden buits en silenci.
- Retirat el subsistema d'anàlisi guiat v1/v2/v3: `_guia_*`,
  `_analisi_guitat`, `_analisi_ancoratges`, `FilGuiaBpm`,
  `DialegGuiaDownbeat`, `DialegGuiaBpm`, `app/ancoratges.py` i
  `app/dialeg_ancoratges.py`. El flux viu són els **marcadors en viu** (`+`).
- El botó de la barra passa a dir **«Guia ràpida»** i obri
  `DialegGuiaRapida` (només informació, no toca el model).
- Eliminats orfes: `pipeline.duplica_acord`/`duplica_seccio`,
  `plataforma.proces_viu`, `tempo_map.clip_te_temps_sencer`,
  `metronom._ha_de_sonar`/`_es_accent`/`beats_a_temps`, `main._idx_*`,
  `ffmpeg.VELOCITATS`/`estira_a_wav` i `Visor.aplica_ancoratges`.
- `beats._bpm_de_beats` descarta BPM fora de `limits.BPM_MIN..BPM_MAX`
  (evita mapes amb BPM absurd per beats dispersos).
- Docs: model de **4 CSV** (`marcadors.csv` inclòs), `docs/ESQUEMA_UI`
  regenerat i documents de guiat marcats com a **històrics/retirats**.
- Suite: **1478 OK** (1 skip), `pyflakes` net.

### Afegit — arrossegar un àudio a la finestra (drag & drop) (2026-11-05)
- Es pot **arrossegar un fitxer d'àudio des de l'explorador del sistema**
  (Explorer, Finder, Nautilus, Dolphin, Thunar…) directament sobre
  AUTO CHORDS. S'obre amb el mateix flux que `Fitxer ▸ Obre àudio…`
  (conversió amb ffmpeg si cal, pregunta on crear el projecte i reutilització
  del projecte existent).
- **Compatibilitat amb els 3 SO**: es llig `text/uri-list` via
  `QMimeData.urls()` + `QUrl.toLocalFile()` (rutes natives, amb accents i
  espais desescapats) i hi ha *fallback* per a apps que només publiquen la
  ruta com a text pla. Només s'accepten fitxers locals existents amb una
  extensió de la llista d'`app.ffmpeg`.
- El drag s'accepta com a **còpia** (mai es mou ni s'esborra l'original) i la
  feina s'executa **fora del `dropEvent`** (`QTimer.singleShot`): els gestors
  de fitxers dels 3 SO no es queden penjats mentre l'app obri diàlegs o
  convertisca l'àudio.
- Funciona sobre qualsevol part de la finestra: els camps de text i el log
  **no accepten drops** (així no hi enganxen la ruta) i l'`eventFilter` també
  desvia qualsevol fill que, per alguna raó, els acceptara.
- Mòdul nou `app/drag_drop.py` (lectura del MIME, sense GUI) i 11 tests
  (`tests/test_drag_drop.py`). Suite: **1.610 OK** (1 skip), `pyflakes` net.

### Afegit — alterats amb 11 i 13 i `7alt` explícit (2026-11-04)
- `TAULA_TIPUS` passa de **80 a 92 tipus** amb 12 variants noves d'11/13:
  `7b9#11`, `7#9#11`, `7b9b13`, `7b5b13`, `7#5b13`, `9b13`, `13b5`,
  `13#5`, `13b5#9`, `13#5b9`, `13b9#11` i `13#9#11`.
- `7alt` deixa de ser un text opac (`+alt`): `TIPUS["7alt"]` el desplega a
  **b9/#9/#5** (`dominant` + `<degree>`), i l'àudio i la partitura ja no el
  toquen com un `7` sense alteracions.
- Tests: +2 → **1.599 OK** (1 skip), `pyflakes` net.
- Docs: `docs/TIPUS_XIFRAT_ACORDS.md`, `docs/NOTACIO_XIFRAT.md` i
  `docs/ESQUEMA_UI.md` (92 tipus).

### Documentat — edició automàtica de la WAV pendent (2026-11-04)
- L’edició automàtica/directa de la WAV per completar el pre-roll o el primer
  compàs queda **pendent**. No s’ha implementat cap inserció automàtica de
  silenci ni cap canvi al flux manual de retall/afegit de les nanses.
- Documentat a `docs/EDICIO_AUDIO.md`, `docs/REGLES_DE_LA_APP.md` §13.9,
  `ROADMAP.md` i `AGENTS.md`.

### Canviat (2026-10-22, 11m) — regla: edició lliure dels talls de tempo
- **Regla nova de l'operador**: tots els clips de tempo/compàs admeten moure
  l'inici o el fi **lliurement** (amb el snap apagat); l'extrem contrari no es
  mou i es **recalcula el BPM de dins**. Excepcions: l'inici del primer clip i
  el final de l'últim (marquen la WAV) — ara amb avís explícit.
- `mou_frontera_retempo()` i `mou_frontera_preroll()` ja **no apliquen la banda
  30–350**: eixa banda queda només per a l'edició manual del BPM. Només es
  rebutja una durada zero (`_bpm_de_n`).
- Tests: 2 reescrits (el drag de 0,6 s i el de 0,25 s ara s'accepten) →
  **1.347 OK** (1 skip), pyflakes net.

### Corregit (2026-10-22, 11l) — arrossegar el compàs 1 i fora la guarda de 0,5 s
- **`tempo_map.mou_frontera_retempo()`**: fora el mínim arbitrari
  `FRONTERA_MIN_S` (0,5 s) als dos costats. Impedia moure una frontera que ja
  hi era més a prop (compàs 1 a 0,036 s) i, amb el guard, cap posició era
  vàlida. El que bloqueja ara és la banda de BPM (30–350) i un tram de durada
  zero.
- **Pre-roll**: si el primer tram no té cap compàs (§5), arrossegar-ne la fi
  **mou el compàs 1** (`mou_frontera_preroll` + `es_frontera_preroll`): el
  pre-roll continua de 0 compassos, el tram de música conserva els seus i se'n
  recalcula el BPM. Abans es forçava `N=1` i eixien 606 BPM → rebutjat.
- `Visor._on_tempo_mogut()` encamina eixe cas al compàs 1 (un sol desfer).
- **Tests**: +4 → **1.347 OK** (1 skip), pyflakes net.

### Canviat (2026-10-21, 11k) — la roda del ratolí fa zoom al punter
- **`Timeline.wheelEvent()`**: el zoom seguix el **punt del ratolí** (el temps
  davall el cursor es queda a la mateixa columna), com en qualsevol DAW. Abans
  centrava la vista al clip seleccionat o al **playhead** («sempre seguix el
  cursor vermell»). `Shift`+roda continua fent *pan* horitzontal.
- Els botons **+/−** no canvien: zoomen al centre del clip seleccionat i, si no
  n'hi ha, al playhead.
- **Tests**: +1 → **1.343 OK** (1 skip), pyflakes net.

### Corregit (2026-10-21, 11j) — eliminar trams amb micro-trams i tornar a 4/4
- **`tempo_map.repara_fronteres()`** neteja abans de validar els trams de menys
  de **50 ms** (`neteja_trams_curts`): un `+` a 0,7 ms d'una frontera deixava un
  micro-tram i **cap** «Elimina tempo» passava («La frontera 0.273773s no cau
  en una línia de compàs», 28 intents).
- **Últim recurs `refit_trams()`**: si imantar la frontera faria curt un dels
  costats, es conserven les fronteres i es **recalcula el BPM** de cada tram
  amb `N` enter.
- **Tolerància del pre-roll en TEMPS** (1e-4 s) en lloc de 1e-5 compassos
  (20 µs a 120 BPM): l'offset es desa amb 3 decimals (`0,273`) i la frontera
  0,273090 bloquejava qualsevol reparació.
- **`canvia_bpm_local()`**: canviar **només el compàs** conserva la **durada**
  i recompta `N` (abans conservava `N` i el tram es feia 4× més llarg): un clip
  de mig tema en `1/4` (551 compassos) ja es pot tornar a `4/4` (138 compassos,
  BPM 114,19 → 114,40).
- **Tests**: +4 → **1.342 OK** (1 skip), pyflakes net.

### Corregit (2026-10-21, 11i) — la fi del primer clip pot tornar al compàs 1
- **`tempo_map.mou_frontera_retempo()`**: amb pre-música, la frontera es
  limitava a `offset + 0,5 s`, així que era **impossible** tornar la fi del
  primer clip al compàs 1 (l'intro d'«Otis», offset 1,978 s, no podia baixar de
  2,478 s). Ara el límit és el **compàs 1** (`offset`): la frontera no pot
  passar-hi abans, però sí caure-hi exactament → **pre-roll pur** (0 compassos,
  excepció §5): el primer tram conserva el BPM i només canvia la fi, i el tram
  de la dreta conserva N i recalcula el BPM.
- L'avís és específic («La frontera no pot quedar abans del compàs 1») en lloc
  de l'enganyós «a menys de 0,5 s de l'inici del tram».
- **Tests**: +2 (fi exacta al compàs 1 i rebuig abans del compàs 1) → **1.338 OK**
  (1 skip), pyflakes net.

### Canviat (2026-10-21, 11h) — l'avís de «no hi cap» diu el BPM límit
- **`tempo_map.canvia_bpm_local()`** ja no es limita a «el tram següent quedaria
  massa curt»: calcula i mostra el **BPM més baix que encara hi cap** (baixar el
  BPM allarga el tram i el veí té el final fix). Exemple real (Otis): el clip
  central de 78 compassos no pot baixar de **114,6 BPM** perquè l'últim clip
  (8,5 s) es quedaria a 0,5 s. El comportament seguix refusant el canvi.
- **Tests**: +1 (missatge amb el llindar) → **1.336 OK** (1 skip), pyflakes net.

### Corregit (2026-10-21, 11g) — BPM manual amb el primer i l'últim tram
- **`tempo_map.canvia_bpm_local()`** validava amb el contracte estricte de
  compassos enters: qualsevol **frontera vella fora de graella** (p. ex. un
  marcador a 1,99 s amb compàs de 2 s) bloquejava el canvi de BPM de **qualsevol**
  tram, i el **primer tram** d'un pre-roll podia no tindre cap compàs sencer
  («El tram ha de tindre almenys un compàs»). Ara:
  - usa `_mapa_valida_sense_moure` (la mateixa validació **permissiva** que el
    drag): una frontera heretada no impedix editar el tram;
  - el primer tram que acaba a **mig compàs** conserva eixa fracció i canvia de
    mida; si tot ell és pre-música, només canvia el BPM.
- Reproduït amb el projecte real d'«Otis Redding» (2 trams, frontera a
  1,990315 s): els intents de BPM manual a l'11g donaven «almenys un compàs» i
  «la frontera no cau en una línia de compàs».
- **Tests**: +4 (3 de `tempo_map` i 1 de GUI amb eixe mapa) → **1.335 OK**
  (1 skip), pyflakes net.

### Corregit (2026-10-21, 11f) — el clip d'estructura seguix el marcador
- **`Visor._mou_seccio_amb_marcador()`**: en arrossegar una frontera de
  BPM/compàs, el marcador que hi havia viatja amb ella (ja passava) i ara
  també ho fa el **clip d'estructura** que el `+` va crear en eixe punt: la
  secció de l'esquerra estira la fi i la de la dreta mou l'inici, dins del
  **mateix desfer** i respectant `MIN_SECCIO_S`. El vincle es resol per
  **coincidència de temps** (±5 ms), sense cap identificador nou al projecte:
  si la secció s'edita a mà i deixa de coincidir amb el marcador, deixa de
  seguir-lo.
- Si la secció no hi cap (quedaria buida o fora del seu final), **no es toca**:
  el marcador es mou i el registre n'informa (mai una secció nul·la).
- **Esborrar/fusionar el tram** que s'emporta el marcador **no** fusiona les
  seccions: l'estructura és model d'usuari i es queda com està.
- **Tests**: +3 a `test_gui.TestAncoratgesFinestra` (el gest complet frontera →
  marcador → clip de secció, el seguiment amb etiquetes intactes i el rebuig
  sense espai) → **1.331 OK** (1 skip), pyflakes net.

### Canviat (2026-10-21, 11e) — diàleg, barra i TAP fan **re-tempo local** (deute tancat)
- **`tempo_map.canvia_bpm_local()`** (pur): canvia el BPM/compàs d'un tram
  conservant-li els compassos (`Δt = N · bq · 60 / BPM`) i fent que el **veí
  interior** conserve els seus compassos i el seu final recalculant el BPM.
  **Cap altra frontera es mou** (sense *ripple*). Respecta la pre-música del
  primer tram i, si el veí és **l'últim**, este conserva BPM i fi i absorbeix
  el desplaçament en compassos (excepció §5). Rebutja si no hi cap o si un BPM
  interior ix de `BPM_EDIT_MIN/MAX`.
- **`Visor.edita_tempo_objectiu()`** hi delega: cobrix el **diàleg del tram**
  (`_on_tempo_edit`), els **camps de la barra/transport** i el **TAP**
  (`desa=False`). S'ha acabat el «deute declarat» de l'11c: ja **no queda cap
  camí d'usuari que arrossegue** les fronteres següents.
- **Retirat `tempo_map.canvia_bpm_compassos()`** (l'opció A amb
  `_ripple_des_de`). `snap_frontera_compas`/`_ripple_des_de` es conserven
  només per a `repara_fronteres` (mapes heretats) i l'anàlisi guiat, que creen
  el mapa des de zero.
- **Documentació**: §7 i §13 de `REGLES_TEMPS_GRID.md` ja no parlen de deute
  (diuen què fa `canvia_bpm_local`); `docs/EDICIO_OPERACIONS.md` (paràgraf de
  compassos enters i fila 36) alineats. Les **12 regles d'or** i la regla de
  compassos enters queden intactes.
- **Tests**: +7 → **1.328 OK** (1 skip), pyflakes net. 6 de nous a
  `test_tempo_trams` (veí interior amb BPM recalculat i la resta quieta, veí
  últim que absorbeix, pre-música, rebuig per espai i per BPM, canvi de compàs
  conservant N, últim tram) + 1 a `test_gui` (barra/diàleg = re-tempo local).
  Reescrits els 2 de `test_tempo_map` que fixaven l'opció A amb *ripple*.

### Afegit/Corregit (2026-10-21, 11d) — marcadors i «Detecta» sense bloquejos
- **`+` (marcador) ja no es pot perdre** per una validació de compassos. El
  tram que es tanca naix amb un **nombre enter de compassos** i el BPM derivat
  (`tempo_map.parteix_tram_marcador`); la resta fins al pròxim inici, que **no
  es mou**, ajusta el seu BPM al nombre enter més pròxim. Si el marcador cau
  massa a prop de l'inici per a cap compàs dins de 30–350 BPM (el cas real del
  `+` a 0,4 s durant el play), es conserva el BPM vigent i el tram queda
  pendent d'ajust: **el gest no es bloqueja**.
- **«Detecta» sobre un tram ja no fa *ripple***: `tempo_map.retempo_tram_detectat`
  fixa Δt (les fronteres i els veïns no es mouen), el BPM detectat només tria
  `N` i s'aplica el BPM exacte (`main._detecta_bpm` → `Visor.retempo_tram_detectat`).
- **Acció nova** «Ajusta BPMs a partir dels marcadors per trams»
  (`Visor.ajusta_bpms_marcadors` → `tempo_map.ajusta_trams_a_marcadors`): un
  tram per interval entre marcadors, compassos enters, offset = primer
  marcador, **un sol desfer**.
- **Cap frontera heretada bloqueja ni es mou sola**: `_mapa_valida_sense_moure`
  valida i, si un altre tram arrossega una desviació vella, retorna el mapa
  normalitzat (permissiu). S'elimina el pas per `repara_fronteres` en els
  gestos en viu (marcador, re-tempo, «Detecta», ajust per lot) i a
  `Visor._normalitza_mapa_viu`.
- **Nansa de la frontera de BPM/compàs visible i agarrable**: zona de 8 px a
  cada costat (`TEMPO_GRAB_PX`), nansa dibuixada al `paint` i guia vertical a
  tot el timeline mentre s'arrossega.
- **El diàleg de guiat passa a ser la finestra activa** en obrir-se
  (`showEvent`): els atalls `+`/`−` no es perdien si el visor conservava
  l'activació.
- **Tests**: `tests/test_tempo_trams.py` (marcador amb N enter, offset,
  0,4 s sense bloqueig, «Detecta» sense moure fronteres, ajust per intervals,
  frontera heretada), `tests/test_despatx_edicio.py` (5 proves de visor, un sol
  desfer) i `tests/test_gui.py` (zona de 8 px). Actualitzat el test de
  «Detecta» de `test_pipeline.py` al contracte nou (90 BPM en 2 s de 3/4).

### Canviat (2026-10-21, 11c) — **contracte de temps/graella** alineat amb el re-tempo
- **Canvi de regla amb vistiplau explícit de l'operador** (com exigeix el
  preàmbul de `docs/REGLES_TEMPS_GRID.md`): el document encara descrivia el
  model antic —snap a la graella vella i *ripple*— mentre el codi ja aplicava el
  re-tempo des de l'11b. Es reescriuen **§7, §8 i §9**:
  - **§7 «Canviar el BPM o el compàs d'un tram»**: el re-tempo és **local**.
    El tram conserva els compassos, la seua durada en surt
    (`Δt = N · bq · 60 / BPM`), el **veí recalcula el BPM conservant els
    seus compassos** i **els trams posteriors no es desplacen**. L'últim
    tram segueix acotat per la fi de la WAV; es rebutja si un interior baixa
    d'un compàs, si falta espai (`FRONTERA_MIN_S`) o si el BPM surt de
    `BPM_EDIT_MIN/MAX`.
  - **§8 «Moure o crear fronteres a mà»**: la frontera la col·loca el músic
    (snap normal opcional) i **és la graella que s'ajusta**, recalculant els
    BPMs dels dos costats; la línia de compàs es complix per construcció, no
    per imantació. Els marcadors lligats a la frontera viatgen amb ella.
  - **§9 «Detecció de BPM dins d'un tram»**: en un tram delimitat per marcadors
    **Δt és fix**; el BPM detectat només tria **N**
    (`N = round(Δt · BPM_ref / (bq · 60))`) i s'aplica el BPM derivat exacte.
    **La fi del tram no es mou.**
- **Coherència total del document**: també s'actualitzen el **resum (§12)**,
  que encara deia «arrossega les fronteres», i **§13**, que deia que totes les
  edicions «imanten a la línia de compàs»; ara distingix el re-tempo local, el
  deute declarat del diàleg/transport i l'anàlisi guiat, i afegix
  `tests/test_tempo_trams.py` a la llista de tests del contracte.
- **Deute declarat al document** (no és una excepció del contracte): el
  **diàleg del tram** (`Visor._on_tempo_edit`) i el **transport**
  (`Visor.edita_tempo_objectiu` → `tempo_map.canvia_bpm_compassos`) encara
  apliquen el model vell (fi moguda + `_ripple_des_de`, l'últim absorbeix).
  Queda escrit a §7 i §13 com a únic camí que arrossega, pendent de migrar a
  `mou_frontera_retempo`/`retempo_tram_detectat`. Així el document no menteix
  ni deixa zona grisa: diu què és contracte i què és bug pendent.
- **Intactes**: les **12 regles d'or** (`docs/REGLES_DE_LA_APP.md`) i la **regla
  de compassos enters** (§4). **Cap canvi de codi ni de tests**: només
  documentació (`docs/REGLES_TEMPS_GRID.md` + les referències creuades de
  `docs/README.md` i `docs/EDICIO_OPERACIONS.md` + este `CHANGELOG`).

### Canviat (2026-10-21, 11b) — **re-tempo**: el ratolí mana sobre el temps
- **Arrossegar una frontera de BPM/compàs ja no s'imanta a la línia de compàs
  ni arrossega els trams següents**: la jerarquia del mapa s'inverteix
  (`docs/FLUX DE TEMPO VARIABLE.md` §2) — el punter fixa **Δt**, els
  **compassos N** dels dos costats es conserven i el **BPM** es recalcula
  (`BPM = N · bq · 60 / Δt`). Sempre en línia de compàs per construcció, així
  que `valida_i_normalitza_compassos` no pot bloquejar el gest (era el
  *bloqueig circular* de la §1). Amb l'exemple del document: dos trams de 8
  compassos a 120 BPM (32 s) amb la frontera central a 16 s → arrossegada a
  18 s deixa `106,67` i `137,14` BPM, 8 compassos a cada costat i 32 s de
  cobertura exacta. **Cap altre tram no es mou.**
- **`tempo_map.mou_frontera_retempo()`** (pur): límits de seguretat
  `FRONTERA_MIN_S` (0,5 s) a cada veí, banda `BPM_EDIT_MIN/MAX`
  (30–350 BPM, s'avisa en comptes d'aplicar un absurd), **pre-música** del
  primer tram respectada (compta des de l'`offset`) i últim tram fins a la fi
  de la WAV. `snap_frontera_compas`/`_ripple_des_de` es conserven per al diàleg
  i l'anàlisi guiat.
- **La guia del drag segueix el punter** (§4.B): `_snap_tempo_guia` ja no busca
  la línia de compàs del tram anterior; aplica el **snap normal del timeline**
  (que l'operador pot apagar per a anar-hi lliurement damunt del pic de l'ona).
  El que es veu durant el gest és el que s'aplica en deixar anar.
- **Correcció mètrica discreta** (§4.C): al menú contextual del tram de tempo,
  4 accions noves — **Afegir 1 compàs (+1)**, **Restar 1 compàs (−1)**,
  **Doblar compassos (×2)**, **Dividir compassos (÷2)** — que canvien **N**
  amb els **segons immòbils** (`tempo_map.canvia_compassos_tram`, p. ex. 8 s
  amb 4 compassos a 120 → `+1` = 5 compassos a 150). Passen pel despatx únic
  (`executa_edicio("compassos")`, claus `compas_*`), un sol desfer i cap veí
  tocat. Són **exclusives del carril ③**; la paritat de menús (regla #11)
  passa a declarar-les com a extres.
- **Els marcadors humans viatgen amb la seua frontera** (decisió de
  l'operador, §4.C): si el marcador coincidia amb la frontera moguda, es mou
  amb ella; si la frontera **desapareix** (eliminar el tram o fusionar), el
  marcador **s'esborra**. Tot dins del **mateix** desfer. Abans el docstring de
  `app/marcadors.py` deia el contrari («el marcador és independent»), que és el
  *desacoblament* de la §1.
- **Tests**: `+17` → **1.307 OK** (1 skip), pyflakes net. 11 de nous a
  `test_tempo_trams` (retempo bidireccional amb les xifres del document,
  cobertura exacta, no-bloqueig del validador, no-moure els veïns, límits i
  BPM absurd, pre-música, +1/−1/×2/÷2 i els seus extrems) + 6 a
  `test_despatx_edicio` (les 4 accions pel despatx, claus del menú, desfer,
  selecció, altres carrils, guia del drag) i 1 de fusió amb marcador.
  Actualitzats els 9 que fixaven el comportament vell (snap + ripple).

### Afegit (2026-10-21, 11a) — anàlisi **per etapes** + **velocitat de reproducció**
- **Les 3 etapes es poden activar/desactivar per separat** al diàleg
  *Opcions d'autodetecció*: una casella **«Què s'analitza»** a cada pestanya —
  **BPM** (`_cb_bpm`) · **Acords** (`_cb_acords`) · **Estructura**
  (`_cb_estructura`) — desades a `analisi.bpm` / `analisi.acords` /
  `analisi.estructura` (defecte: totes tres). Substitueix la casella única
  «Només els acords» del 10a.
- **«Analitza» ara també detecta el BPM**: etapa 1 del pipeline
  (`Feina._detecta_bpm` → `pipeline.detecta_bpm`), amb la numeració dels passos
  dinàmica (`1/3`, `2/3`, `3/3`). El tempo detectat s'escriu al camp BPM i
  s'aplica al mapa (`_aplica_bpm_detectat`), **sense tocar-lo si té més d'un
  tram** (s'avisa al log). Abans el BPM només sortia de `🎯 Detecta`.
- Cada etapa desactivada **no s'executa i conserva el que hi ha**: sense BPM es
  manté el tempo del transport; sense acords, el model i el seu CSV; sense
  estructura, les seccions dels marcadors. Log:
  `1/3 BPM: OMÈS (es conserva el del transport)` · `2/3 acords: OMESOS`
  · `3/3 estructura: OMESA`.
- **Selector de velocitat de reproducció 0,5–3× amb el to mantingut**
  (`ffmpeg atempo`, com el VLC; mai `--rate`): desplegable al **transport de la
  finestra** (`cmb_vel_tb`) i al del **visor** (`cmb_vel`), sincronitzats pel
  senyal `velocitatCanviada`. El PCM estirat es renderitza **una vegada per
  factor** (`ffmpeg.prepara_escolta`, caché per mtime+mida+factor) i es queda a
  `_vel_cache` (màxim 2 factors simultanis a memòria); els WAV temporals van a
  la **paperera** en tancar el visor.
- **Cursor, loop i metrònom es mantenen alineats a qualsevol velocitat**: el
  fil d'alimentació llig el buffer a `pos × factor` (posicions sempre en
  **mostres de cançó**), el rellotge del cursor multiplica pel factor
  (`_tiquet`) i `metronom.mescla_metronom` guanya el paràmetre `factor`
  (al final, per no trencar les crides posicionals) que col·loca els clics a
  `t/factor`. Canviar de velocitat **no mou el cursor**: es reprèn exactament
  al mateix punt de la cançó.
- **Tests**: `+17` des de l'última tongada — 7 de **velocitat** (sincronia dels
  dos selectors, el de la barra → el visor, 1×, rellotge × factor, sense
  `ffmpeg`, paperera), 3 de **recorregut complet del fil d'àudio** a 1× / ½ /
  2× (el buffer estirat es llig amb l'índex `pos/factor`; sense això es
  quedava a mig camí), 3 del **`factor`** del metrònom a `test_tempo_map`, 3
  del **diàleg/`Feina`** (les 3 caselles, «Analitza» detecta el BPM, etapa
  d'acords OFF conserva el CSV) i 1 de la tongada 10a que encara no s'havia
  comptat. Suite **1.290 OK** (1 skip), pyflakes net. Comprovat a més **en
  viu** amb ffmpeg real: 128 BPM detectats (127,75) i el fil d'àudio recorre
  la cançó sencera a 1× / 1,5× / 2× / ½×.

### Afegit (2026-10-21, 4a) — Anàlisi guiat **v3**: ancoratges (F1–F3)
- **Nucli d'encaix** `app/ancoratges.py` (pur, sense Qt): donats els ancoratges
  humans (`t`, `num`, `den`) deriva el BPM de cada interval (`n` compassos
  enters dins d'un rang) i retorna el mapa que passa **exactament** pels punts
  (+ «cap» absorbit per l'`offset` i «cua» allargada amb l'últim BPM). Estats
  `ok/nota/sospitos/no_encaixa/sense_referencia/massa_curt/manual` i llindars
  editables (1 % / 3 % / 10 % per defecte). 42 tests.
- **Velocitat amb to mantingut** (`ffmpeg.estira_a_wav`, `VELOCITATS`,
  `cadena_atempo`, caché per mtime+mida+factor a PCM mono): a ½ el fitxer dura
  el doble i ``t_real = t_estirat × factor``. `atempo` encadenat per a factors
  extrems. Mai `--rate` (canviaria el to).
- **Finestra `DialegAncoratges`** (`app/dialeg_ancoratges.py`): **+** = ancoratge
  (inici de compàs **i** de secció) amb metre i delay aplicats; transport amb
  ▶/⏸ i **½ · ⅔ (÷1,5) · 1 · 1,5 · 2 · 4** (tecles 1…6); llista inversa amb `→`
  (salt) i `×` (esborrar); `↶ Desfés`
  amb pila (afegir → cursor 2 s enrere i pausa); llindars i `N ≤` a la pròpia
  finestra amb validació creixent; tecles `+` (**el de dalt i el del teclat
  numèric**; atall de finestra → funciona amb qualsevol focus), `Espai`,
  `Ctrl+Z`, `1…6` — les **fletxes no fan res** (donaven problemes);
  els temporals van a la paperera en tancar.
- **Aplicació en un sol desfer**: `main._aplica_ancoratges` valida amb
  `tempo_map.valida_i_normalitza_compassos` (si no quadra, no toca res) i
  aplica **offset + trams** junts. El botó «Anàlisi guiat» obri la v3; la v2
  queda al menú **Analitza** com a eina de reparació.
- **Integració amb el visor (R21)**: mentre sona el diàleg, el **cursor del
  visor avança en directe** (línia, regla de temps, barra lliscant i
  desplaçament de la vista) i l'audició **arrenca on hi ha el cursor**. Abans el
  diàleg era un món aïllat: s'hi punxava a cegues.
- **Spec**: `docs/ANALISI_GUIAT_v3.md` (R1–R20, mockup, pla F1–F5) i capçalera
  de llegat a `docs/ANALISI_GUIAT.md`.

### Afegit (2026-10-21, 10a) — analitzar **només els acords** (sense estructura)
- **Casella «Només els acords (no detectar l'estructura)»** dalt de la pestanya
  *Acords* d'*Opcions d'autodetecció*: només passa Chordino i **conserva les
  seccions** que ja tens (les dels marcadors); no passa el qm-segmenter ni
  reescriu l'ABC. Es recorda a `opcions_detecta.json` → `analisi.estructura`.
- **Acció nova** *Analitza ▸ Analitza només els acords…* (**F6**), que força
  eixa opció. La casella i l'acció *Inclou estructura* són **un sol estat**
  (es sincronitzen; abans el toggle del menú no es desava).
- Al log: `2/3 estructura: OMESA (es conserva la que hi ha)`.

### Afegit (2026-10-21, 9a) — **BPM a partir dels marcadors** (clips editables)
- `marcadors.candidats_bpm()`: busca els BPM que fan que **tots** els intervals
  entre marcadors siguen compassos sencers (error en **segons**, amb preferència
  suau pel rang 70–160 per a desfer el doble/meitat) i torna una llista.
- *Analitza ▸ BPM a partir dels marcadors…* (`DialegBpmMarcadors`): tries el
  candidat (es mostra quants compassos té cada tram) i s'escriu el mapa amb
  `k` compassos exactes per interval → **les fronteres cauen en línia de compàs
  i els clips de tempo/compàs tornen a ser editables**. Un sol desfer. L'offset
  passa a ser el primer marcador.
- **Diagnosi del «no puc editar»**: els marcadors creaven fronteres que no eren
  línies de compàs (el BPM de la barra encara no era el bo), i el contracte de
  compassos enters les rebutjava. Amb el BPM deduït, el mapa és consistent.

### Afegit (2026-10-21, 8a) — **MARCADORS en viu** (+ marker) i guiat en stand by
- **Marcadors humans** (`app/marcadors.py` + `Visor.afegeix_marcador`):
  la tecla **`+`** (de dalt o del teclat numèric) o el botó **＋ Marker** marquen
  un **inici de compàs** en el punt del cursor, **també mentre sona**. Un sol
  desfer ho desfà. Es pinten com a **ratlles grogues discontínues** damunt del
  visor (`MarcadorsLayer`).
- En crear-se, un marcador **talla dos carrils**: comença un clip de
  **BPM/compàs** i un d'**estructura** en eixe instant. Després el marcador és
  **independent** dels clips (si els mous o els esborres, es queda on era).
- Es guarden a `marcadors.csv` del projecte; *Analitza ▸ Esborra l'últim
  marcador* i `Ctrl+Z`.
- **`+` no roba la tecla** si estas escrivint en un camp (nom d'acord, BPM…):
  va per un filtre d'esdeveniments, no per un `QShortcut`.
- **«Anàlisi guiat» passa a guia** (`app/dialeg_guia_rapida.py`): 5 pantalles
  d'informació (obrir àudio → escoltar i marcar → què fa un marcador → ajustar
  BPM/compàs → acords i exportar). **No toca el model**.
- **Guiat v2 (per trams) i v3 (ancoratges): EN STAND BY** — el codi queda, però
  no tenen entrada d'UI (el diàleg v3 era modal i impedia moure el cursor del
  visor; eixa era la queixa). Docs: `docs/MARCADORS.md`.

### Afegit (2026-10-21, 7a) — dos marcs (offset + rang de BPM) i voreres que es mouen
- **①② marcs obligatoris** al diàleg: *Marca el compàs 1* (offset + primer
  ancoratge) i *Marca el compàs 2* (o un de posterior, amb «compassos entre»).
  D'allí ix el **BPM aproximat** i el **rang ±10 %** que descarta el doble o la
  meitat; sense els dos marcs, «Genera» està desactivat i el diàleg diu per què.
  El marge i els compassos entre marcs es desen a les opcions.
- **Arrossegar les voreres de tempo**: ara mana el **sentit del gest** (dreta →
  següent línia de compàs; esquerra → anterior). Abans, mig compàs de moviment
  s'imantava a la mateixa línia i pareixia que el clip no es podia moure.

### Afegit (2026-10-21, 6a) — v3 completa: seccions, ×2/÷2 i detecció puntual
- **Seccions automàtiques**: `ancoratges.seccions_de_ancoratges` crea **un clip
  d'estructura per interval** (A, B, C…) i una secció **«Intro»** per al cap.
  `Visor.aplica_ancoratges` aplica **offset + mapa + seccions en un sol
  desfer** (també regenera l'ABC i desa l'offset al `.acproj`; abans, en
  reobrir el projecte la graella tornava a compàs 1 = 0).
- **×2 / ÷2 per interval** al diàleg: força el nombre de compassos (`n_manual`)
  i recalcula; els ancoratges no es toquen.
- **Detecció de BPM per interval, només on fa falta**: si algun interval no
  encaixa, el diàleg demana la detecció **només d'eixos** i l'accepta només si
  l'encaix **millora** (cost acotat).
- **Cursor del visor en directe** mentre sona el diàleg (R21) i l'audició
  arranca **on és el cursor**.

### Arreglat (2026-10-21, 6a) — editar els trams de tempo després del guiat
- **«No puc editar clips de temps/compàs»** (reportat per l'operador): després
  d'aplicar ancoratges, **eliminar/fusionar/duplicar** un tram fallava amb
  «La frontera 30.378667s no cau en una línia de compàs» — la frontera quedava
  a mil·lèsimes de la graella. Nou `tempo_map.repara_fronteres`: imanta la
  frontera més desviada a la línia de compàs i arrossega les següents
  (`snap_frontera_compas`) abans de rebutjar. També s'aplica al `duplica`.

### Arreglat (2026-10-21, 5a) — el «+» del teclat numèric i l'encaix amb BPM global
- **«+» del teclat numèric**: a més del de dalt (Maj+`=`), ara és un **atall de
  finestra** (`QShortcut`) → funciona amb `Qt.Key_Plus` ± `KeypadModifier` i
  **encara que el focus siga a un camp** (un `QLineEdit` s'empassava la tecla).
- **`encaix NO` en un tema a ~100 BPM** (cas real del log): el primer interval
  es rebutjava per allunyar-se del **BPM de la barra (120 = valor per defecte)**.
  Ara la referència global només **informa** (`nota`); el primer interval
  estableix el tempo i la cadena mana a partir del segon. El missatge d'error
  diu **quin** interval falla (temps) i **per què**.

### Pendent (v3)
- Detecció de BPM **per interval** (ara mana `bpm_ref`), **seccions
  automàtiques**, `×2/÷2` + salt al diàleg per tram des de la llista de
  sospitosos i avís no modal amb el resum.

### Afegit (2026-10-21, 3a) — mida del tram, doble comprovació i BPM anterior
- **Mida del tram configurable**: **4 · 8 · 16 · 32 compassos** (abans era una
  constant 4 al codi). Es tria al **pas 1** (val per a tot el guiat i es
  **recorda** a `opcions_detecta.json` → `guiat.compassos`) i es pot canviar a
  cada tram des del combo «Tram:» del diàleg; la tria passa a les finestres
  següents. Deriva la **finestra de mesura** (`m · durada_compas`), el tall i
  el bucle d'audició → trams llargs = mesura més estable; curts = més punts
  per a un rubato.
- **Doble comprovació de la detecció** (`guiat.confirma`, marcada per defecte):
  dues mesures extra del mateix tram — (a) la finestra **acotada al ±8 % del
  BPM del tram anterior** i (b) la detecció sobre el **doble de tros**.
  `tempo_map.avalua_confirmacio` les creua i el diàleg diu **✓ fiable** o
  **⚠ dubtós** amb els tres números i una ✗ al que discrepa; si la detecció
  lliure falla, s'usa el número del reforç. És la resposta als errors de
  meitat/doble tempo (51,70 en compte de 103,40).
- **BPM dels trams anteriors**: pastilles amb els **dos últims** BPM
  confirmats («tram 3 · 103.40») que omplin el camp d'un clic; l'últim entra
  com a prior de la comprovació acotada.
- **Tecla `0` = TAP** al diàleg del guiat (a més de `T`).
- **Fix**: desar des d'*Opcions* ja **no esborra** les seccions que eixe diàleg
  no edita (es perdia `guiat`); `opcions()` les conserva.
- **Fix**: el combo de mida es podia quedar «enganxat» a 32 en llevar-li
  l'element temporal (`removeItem` de l'actual emetia `currentIndexChanged`
  amb el valor del veí).

### Afegit (2026-10-21, 2a) — el guiat com a estació d'audició
- **El tram sona amb metrònom** en rebre el BPM (detecció o TAP): bucle
  `[t_k, t_k + m·compàs]` + **metrònom forçat** (`Visor.set_metro_forcat`)
  que **ignora el mapa** i segueix el BPM proposat. Canviar el BPM al camp
  mou el clic **a l'instant** (el fil de farciment el relliga cada ~0,7 s:
  sense reiniciar l'àudio ni micro-talls).
- **Mètrica i llargada al diàleg del tram**: desplegable **4/4 · 3/4 · 2/4 ·
  6/8 · 12/8** (+ la vigent) i **−/+ de compassos (1…32)**. Abans la finestra
  comptava **16 temps** i en 3/4 eixien **5 compassos** (`round(16/3)`) en
  compte de 4 — **bug arreglat** amb `trams_finestra_guia(n_compassos=…)`
  (el paràmetre `beats` es conserva per compatibilitat).
- **TAP dins el diàleg** (tecla **T** o botó): 2–6 cops, mediana dels
  intervals i reinici si passes > 2,5 s. **Espai** = play/pausa del tram.
  Les tecles no s'activen mentre s'escriu al camp del BPM.
- **El loop de l'usuari no es contamina**: la mesura usa sempre la
  instantània feta en arrencar (`_guia["loop"]`) i el loop del visor passa
  a ser l'interval d'audició; en aplicar/acabar/cancel·lar es **restaura**
  el loop de l'usuari (`_guia["loop_usuari"]`) i el metrònom.
- **Avís final no modal** (caixa d'informació del visor) en consolidar el
  mapa, en compte d'un diàleg que interromp.
- **Bug cosmètic arreglat**: el desplegable de mètrica afegia un «4/4»
  duplicat (`findData` amb una tupla no casa mai a PyQt5 → es compara per
  text).

### Afegit (2026-10-21) — tempo per trams i alternatives de BPM
- **«Detecta el tempo per trams…»** (*Analitza*): mapa de BPM **cada N
  compassos** (4 per defecte) pensat per a **cançons amb tempo variable**.
  Motor nou a `app/tempo.py`: `segueix_beats` (beat tracking per
  **programació dinàmica**, Ellis 2007) + `beats_a_trams` (el BPM de cada
  tram es **deriva** de la seua durada → la frontera cau sempre en una línia
  de compàs i el mapa passa `valida_i_normalitza_compassos`). Amb opcions de
  cada quants compassos, tolerància de fusió i offset automàtic. Tot en un
  **fil** (`FilTempoTrams`) i aplicat amb **un sol desfer**.
- **Alternatives de BPM amb fiabilitat** (`tempo.candidats_bpm`): el diàleg
  del guiat mostra les **3 millors** opcions amb el % de confiança (com
  Logic), la **referència del tema sencer** i un avís quan el BPM detectat
  cau **fora del rang configurat** (cas real: tema de 120 amb rang 50–100 →
  surt 59,9 i s'avisa del 120). Botons de ràtio **×4/3** i **×3/4** (tresets).
- **Guiat més fiable**: la 1a finestra passa de **13,7 s a 8 s** (la llarga
  donava 55,25 en un tema de 103,5), **mínim 7 s** si no hi ha loop, el
  **loop sencer** mana si interseca la finestra, i es **captura en arrancar**
  perquè un desfer no el perda. El prior s'estreny a **±10 %** al voltant de
  la referència global.
- **Opcions → BPM**: botó **«Valors recomanats (60–180 · 85–150)»** i avís
  en viu si el rang és estret (era la causa que la detecció donara la meitat
  del tempo: 99,75 en compte de 103,5).
- **Pistes de tempo** (`tempo.llegeix_pistes_tempo`): chunk **ACID** de la
  WAV i `103bpm` al nom del fitxer (només com a pista, mai com a veritat).
- **Resultat mesurat** (Otis «Dock of the Bay»): sencer **103,4** (abans
  99,75 amb el rang de l'usuari), loop **104,6** (abans 52,25), mapa de **8
  trams** de 100,4 a 106,5 validat. Motor **numpy pur** (el Q9400 no té AVX:
  res de torch/madmom).
- **21 tests nous** (`tests/test_tempo_trams.py` + GUI) i doc
  `docs/TEMPO_PER_TRAMS.md` amb la comparativa de DAW (Ableton, Logic, Pro
  Tools, Cubase, REAPER).

### Afegit (2026-10-20, 4a tongada)
- **«Parteix a la selecció A–B» als TRES carrils** (menú contextual, botó
  dret): és el «parteix aquí» fet **als dos llocs alhora** — cada frontera
  del loop (**A** i **B**) que caiga **dins** del clip seleccionat hi deixa
  un tall nou, de manera que el clip queda en **2 o 3 trossos amb el mateix
  nom** i el tros que va d'A a B queda **seleccionat**. Tot en **una sola
  operació de desfer** i amb els nuclis canònics (`pipeline.parteix_clips`,
  `tempo_map.parteix_a_compas`). Si A i B cauen fora del clip, no es parteix
  res i s'avisa per la franja Editor. A ③ el tall s'imanta a la **línia de
  compàs** i, si A i B cauen al mateix compàs, queda **un sol tall**.
  L'etiqueta mostra el rang (`Parteix a la selecció A–B (2.10–4.10s)`).
  **10 tests** (`TestParteixALoop`) + les llistes blanques de paritat
  actualitzades a 13 accions.

### Afegit (2026-10-20, 3a tongada)
- **Clic a un tram de tempo → cursor al seu inici** (paritat amb els clips
  d'acords/seccions, regla d'or #11): el `TempoLayer` emet
  `tramCursorRequested(inici)` en soltar un clic **sense arrossegada** i el
  timeline hi posa el cursor **sense snap** (les fronteres del mapa poden ser
  lliures: tall del guiat o de «compàs 1 al cursor»). El botó dret i
  l'arrossegada de vores **no** mouen el cursor. **5 tests**
  (`TestTempoLayerCursorAlClic`).
- Docs: `ESQUEMA_UI` i `EDICIO_OPERACIONS` ho documentaven **sense** estar
  implementat — ara codi i docs coincideixen.

### Afegit (2026-10-20, 2a tongada)
- **BPM només de la selecció A–B**: amb el loop marcat (encara que no
  soni), el botó **Detecta** mesura el BPM **només** d'eixe interval
  (`tempo.detecta_bpm(inici=, fi=)`); mana sobre el tram de tempo
  seleccionat. Rang < 1 s s'ignora. El **guiat** també l'aprofita: cada
  finestra mesura només la intersecció del loop amb la finestra (si és
  ≥ 1,5 s) i el diàleg ho indica.
- **Compàs 1 al cursor = offset + tall + inici del clip de tempo** (📍 i
  *Analitza ▸ Marca el compàs 1 aquí*): un sol pas de desfer fa les tres
  coses; el clip de tempo nou (si no hi havia frontera) arrenca al cursor,
  queda seleccionat i la posició es mostra en **segons** i en
  **compàs.beat** de la graella original. El guiat pas 1 reutilitza el
  mateix camí (abans eren dos desfers).
- **8 tests nous** (`TestSeleccioBpmICompas1`): loop com a font del BPM,
  sense loop, loop massa curt, offset+tall+clip amb un sol desfer, cursor
  damunt d'una frontera, cursor al final, i la finestra del guiat amb i
  sense loop.

### Corregit (2026-11-01)
- **Segfault de l'Anàlisi guiat en detectar (2026-10-20)**: el fil
  `FilGuiaBpm` cridava `Finestra.registra` **directament des del fil de
  treball** (que fa `QTextEdit.append`) — UB de Qt, avís
  `Cannot queue arguments of type 'QTextCursor'` al log i **segfault
  natiu** al bucle principal just després d'entregar el resultat (vist
  realment a la prova amb *Sitting on the Dock of the Bay*). Solució:
  mateix patró que `Feina` — el fil **emet el log per `missatge(str)`**
  (queued) i la Finestra el conect a `registra`; mai cap crida a la GUI
  des del fil. Test de regressió amb fil real + esdeveniments reals
  (`TestGuiaFilReal`).

### Afegit (2026-11-01)
- **Anàlisi guiat — implementada (2026-10-20)**: la v1 completa de l'assistent
  per a cançons amb **BPM no constant**. Pas 1: mode lliure + sense snap,
  l'usuari posa el cursor al downbeat i prem Enter → **offset + tall lliure**
  del carril de tempo (`tempo_map.parteix_trams_a`); immediatament torna el
  mode BPM·compàs amb snap a negra. Pas 2: **bucle de finestres de 16 temps** —
  cada finestra es detecta en un fil separat (`FilGuiaBpm`), el diàleg
  `DialegGuiaBpm` (modeless) deixa confirmar el BPM (**Enter · ×2 · ÷2**,
  editable a mà si la detecció falla), i cada tram confirmat s'aplica amb UN
  pas de desfer construint trams de **compassos enters**
  (`tempo_map.trams_finestra_guia`); l'últim tram absorbeix fins a la fi de la
  WAV. Al final: fusió dels trams iguals i obertura del diàleg **Analitza**.
  Cancel·lable en qualsevol moment (els trams aplicats es desfan amb Ctrl+Z).
- **Botó «Anàlisi guiat» (2026-10-20)**: a la barra *Treball*, entre
  **Obre àudio** i el selector de temps; desactivat sense WAV i durant una
  anàlisi. Obre l'assistent amb passos interactius (usuari al mig).
- **`docs/ANALISI_GUIAT.md` (2026-10-20)**: disseny de l'assistent
  (fluxe en 8 passos, finestra de 16 temps que viatja amb el BPM anterior,
  què ja existeix al codi i què falta, UI i preguntes obertes).

### Tests (2026-11-01)
- **18 tests nous**: `TestGuia` (nucli pur: tall lliure, finestres en 4/4 i
  3/4, absorció de l'últim tram, simulació completa validant el contracte),
  `TestDialegGuia` (estats detectant/detecció/×2/÷2/vàlids) i `TestGuiaFlux`
  (flux complet a la Finestra amb el fil anul·lat, pas 1, fusió final,
  cancel·lació, no-WAV). Suite: **1087 OK**.

## [0.8.0] — 2026-10-20 (BETA)

### Afegit (2026-11-01)
- **Regles de temps/compàs/graella (2026-10-20)**: nou contracte a
  `docs/REGLES_TEMPS_GRID.md`. Els trams **interiors** de tempo/compàs tenen
  un **nombre enter de compassos** i les fronteres cauen en línies de compàs;
  el primer inici i l'últim final de la WAV són les úniques excepcions.
- **Detecció de BPM per tram (2026-10-20)**: amb un tram de tempo seleccionat,
  el botó **Detecta** analitza **només eixe tram** i aplica el BPM directament
  (una sola operació de desfer). El downbeat és l'inici del tram. Sense
  selecció, es manté la detecció global.
- **Tap tempo amb clip objectiu (2026-10-19)**: amb diversos trams de
  BPM/compàs, el tap (tecla `T` o botó **TAP**) afecta el **tram de tempo
  seleccionat**; si no n'hi ha cap, el primer (transport). Els camps BPM i
  compàs de la barra segueixen eixa selecció i l'edició manual també hi va.
  Una sessió de taps (fins a 2 s sense tocar, canvi de tram o aturada) és
  **una sola operació de desfer**.
- **Loop a la selecció (2026-10-19)**: `L`, menú *Selecciona* i menú
  contextual dels **tres** carrils. Un clip → les seues fronteres; diversos o
  selecció mixta → unió (mínim inici → màxim fi); una sola operació d'undo.
  Si està sonant, alinea el cursor a l'inici.
- **Loop automàtic amb el tap (2026-10-19)**: si el tap es fa **mentre sona**,
  es crea i s'activa el loop A/B del clip de tempo objectiu (o del primer) i
  el cursor s'hi alinea. El loop es manté en aturar.

### Canviat (2026-11-01)
- **Canviar BPM/compàs d'un tram (opció A, 2026-10-20)**: el tram conserva el
  seu nombre enter de compassos; la seua fi es mou a la nova línia de compàs i
  les fronteres següents s'arrosseguen (l'últim absorbeix a la fi de la WAV).
  Si el resultat no compleix els compassos enters, el canvi es rebutja i
  s'avisa.
- **Fronteres de tempo a mà (2026-10-20)**: crear, moure, partir o fer nudge
  d'una frontera de tempo/compàs s'imanta a la línia de compàs més pròxima. Si
  deixaria un tram interior sense cap compàs sencer, es rebutja.
- **Posicions musicals en canviar el BPM (2026-10-19)**: els segons continuen
  sent la font de veritat (els acords i les seccions **no es mouen**), però les
  etiquetes de compàs i les columnes `compas_ini`/`compas_fi` de
  `estructura_ABC.csv` es recalculen amb la graella nova. Per alinear clips a
  la graella es fa servir **Quantitza**.
- **Icones de Windows (2026-10-19)**: `auto-chords.ico` passa a tenir 9 mides
  (16, 20, 24, 32, 40, 48, 64, 128 i 256): **16–128 en BMP/DIB 32-bit** i
  **256 en PNG**, segons la recomanació de Microsoft. S'hi afegeixen 20 i 40 px
  perquè Windows 10/11 els fa servir a 125 % i 150 % de DPI.
  `icones.icona_app()` prefereix l'ICO a Windows perquè Qt triï la mida exacta
  a la finestra/taskbar (amb fallback als PNG). Guards:
  `TestIcones.test_ico_windows_te_bmp_a_les_mides_petites_i_png_a_256` i
  `TestIcones.test_icona_app_a_windows_prefereix_l_ico_multimida`.
- **Despatx únic d'edició (2026-10-19)**: el menú contextual, les llistes, el
  menú principal, el teclat del timeline i el menú del loop ja no decideixen
  per carril: tots envien la intenció a **`Visor.executa_edicio()`**. La
  selecció també té un punt únic (`TimelineView.selecciona` amb
  `set`/`toggle`/`extend`) i `Visor.seleccio_activa()` inclou els **tres**
  carrils. Efectes visibles: `Ctrl+clic` i `Shift+clic` funcionen al carril de
  BPM/compàs, i `Del`, `F2` i `Ctrl+D` hi arriben (abans el QAction de la
  finestra es menjava la tecla i `main._clip_seleccionat()` només mirava
  acords/seccions). «Reanomena» amb diversos trams de tempo ja no renombra les
  seccions per error d'índex; el renom en bloc queda desactivat a ③. Contracte:
  `tests/test_despatx_edicio.py`.
- **Afegir secció** des del menú principal passa pel mateix camí que el menú
  contextual: demana **lletra i família** i, si el model no és saturat, crea el
  tros de 2 s pel mateix punt únic (abans `main.py` tenia una còpia pròpia).

### Corregit (2026-11-01)
- **Editor després de quantitzar (2026-10-20)**: en reconstruir el model es
  notifica la pèrdua de selecció i l'editor es buida/refresca; després de
  quantitzar es recupera el clip editat (si encara existeix) perquè mostre el
  **temps nou**, no el vell. Abans es podia prémer «Aplica» i tornar a escriure
  el temps anterior.
- **Trams de tempo duplicats (2026-10-20)**: en carregar es fusionen els trams
  adjacents amb el mateix BPM i compàs; no són cap canvi musical i omplien la
  pista de blocs repetits. Una partició manual de dos trams iguals es respecta
  mentre s'edita.
- **Graella i compassos amb tempo variable (2026-10-20)**: un canvi de
  **tempo** a mig compàs ja no reinicia el compàs (només els canvis de
  **compàs**/signatura obrin un compàs nou). El grid conserva el tipus de
  nivell (compàs/temps/subdivisió) i les llistes, l'editor i les columnes
  `compas_ini`/`compas_fi` de l'ABC calculen la posició amb el mapa, no amb el
  BPM del primer tram. Això arregla els acords/seccions que quedaven amb un
  compàs incorrecte després d'un canvi de BPM.
- **Partir des del menú contextual (2026-10-19)**: el tall es fa al **punt del
  clic** (amb **snap** si està actiu), no al cursor. Si el punt del clic no
  deixa marge suficient, es fa servir el cursor (també amb snap). El menú
  principal continua tallant al cursor perquè el text ho diu explícitament.
- **Duplicar sense lloc (2026-10-19)**: `Ctrl+D` / «Duplica» només actua si la
  còpia **sencera** cap després del clip o del bloc seleccionat. Si no hi cap,
  no es toca res i s'avisa a la barra d'informació (la cançó no pot créixer).
  Abans el destí s'acotava i la còpia podia caure damunt de l'original o del
  veí; a l'últim clip podia no fer res sense explicar-ho.
- **Icona de macOS al DMG/Finder (2026-10-19)**: l'`.icns` portava el 16 i el
  32 px com a PNG dins `icp4`/`icp5`/`icp6`. macOS els dibuixa **corruptes** a
  1× al Finder (finestra del DMG, còpia a Aplicacions), tot i que el Dock i
  l'app instal·lada es veien bé. Ara `ic04`/`ic05` es generen en **ARGB+RLE**,
  com `iconutil`, i s'han tret els blocs PNG petits. El staging del DMG fa
  servir `ditto` (no `cp -R`) per copiar el bundle 1:1. Guard:
  `TestIcones.test_icns_macos_usa_argb_a_16_i_32_px`.
- **Cobertura total als tres carrils (2026-10-19)**: si un projecte arriba amb
  una pista buida (sense acords o sense estructura), el visor la completa amb
  «N» / «-» de 0 a durada, com el model inicial. Tota **alta** torna a
  normalitzar la cobertura: afegir una secció en una estructura buida ja no
  deixa un illot de 2 s (queda «-» al davant i la secció fins al final), i
  afegir un acord tampoc no deixa forats. Els tres carrils queden sempre
  coberts després de l'edició.
- **Gestos i undo (2026-10-19)**: un clic o un micro-arrossegament (< 5 px)
  sobre un clip ja no deixa la marca d'undo oberta ni deixa el preview
  desplaçat respecte del model. El llindar de gest s'aplica abans d'emetre cap
  canvi; en deixar anar sense moviment s'emet `dragCancelled` i es tanca
  l'operació sense apilar res.
- **Drag del carril de BPM/compàs (2026-10-19)**: les fronteres fan el mateix
  **snap** que els clips (graella BPM/offset/mapa variable) i la guia visual ja
  ensenya el punt imantat. A més, el release del layer es processa **abans** de
  `editFinished`: abans el canvi de tempo s'aplicava després de tancar
  l'operació i quedava **fora de l'undo**. Un simple clic al tram tampoc no
  desa ni regenera res.
- **Drag de seccions (2026-10-19)**: ja no reescriu `estructura_ABC.csv` a cada
  `mouseMove`; desa al release com els acords (`_on_edit_finished`), i s'ha
  tret el segon desat d'ABC que es feia tot seguit.
- **Editor i selecció (2026-10-19)**: seleccionar un tram de BPM/compàs buida
  la franja editor (no queda un acord antic actiu). En enganxar, els trams
  enganxats queden seleccionats; el zoom a la selecció i el ressaltat visual
  inclouen tots els trams seleccionats.

### Afegit (2026-11-01)
- **Proteccions del `.acproj` (2026-10-19)**: el cru viatja dins el document i es
  tracta com una *cache*: (1) **lectura tolerant** (`saneja_analisi`: si el cru
  és invàlid es descarta i el projecte s'obre igual); (2) **límit de 512 KB**
  (`MAX_ANALISI_BYTES`): si el cru és més gran no es desa (s'avisa al log; el
  model als CSV ja hi és); (3) **`<nom>.acproj.bak`** abans de cada desat (com el
  `.rpp-bak` de REAPER).

### Canviat (2026-11-01)
- **Opcions de snap ampliades (2026-10-19)**: a més de les divisions binàries,
  el selector de graella inclou **treset de negra (2/3)**, **treset de corxera
  (1/3)** i **treset de semicorxera (1/6)**, i blocs de **2, 6, 12, 24, 32, 48
  i 64 compassos** (a més d'1, 4, 8 i 16). El snap manual també es respecta amb
  un **mapa de tempo variable** (abans queia al snap automàtic). El selector
  **força el grid visual** encara que el snap estigui apagat; amb «Auto» mana
  el zoom. Les línies de treset porten etiquetes al temps (no es poden
  representar amb la graella binària de 1/32).

### Canviat (2026-11-01)
- **Dreceres de ratolí i teclat (2026-10-19)**: `Ctrl+Shift` mantingut passa
  temporalment a l'eina **marc** (en deixar anar, torna a l'eina anterior) i
  s'elimina el gest `Ctrl+Shift`+arrossegar per duplicar (queda `Ctrl+D`).
  També s'eliminen les dreceres `Ctrl+Shift` de *Obre projecte*, *Desa com*,
  *Refer alternatiu*, *Afegeix acord* i *Afegeix secció* per evitar
  ambigüitats; l'enganxat sense snap passa a **`Ctrl+Alt+V`**. `Alt+clic` no
  fa cap acció pròpia (Alt+←/→ mou la vora dreta).

### Canviat (2026-11-01)
- **El «Mode fàcil» passa a ser «Quantitza» (2026-10-19)**: s'elimina tota la
  lògica de re-derivació del cru, la inferència compàs/mig/temps, els presets
  d'estil i el canvi automàtic de compàs. El botó i l'acció de menú es
  reciclen: **Quantitza** mou només els **inicis** dels clips del model
  (acords i/o estructura) a la graella. Abast: **tot · selecció · tot però
  només acords · tot però només estructura**. Graelles: acords de **1/8 a 1
  compàs**; estructura d'**1 a 64 compassos**. No toca BPM, compàs, offset ni
  el cru; una sola operació de desfer/refer. Selecció mixta = una sola
  operació (cada tipus amb la seua graella).

### Canviat (2026-11-01)
- **Resolució temporal unificada (2026-10-19)**: els quatre CSV del MODEL
  (`acords.csv`, `estructura_ABC.csv`, `tempo.csv`, `compas.csv`) es desen amb
  **6 decimals (1 µs)**, no 2 (10 ms). El BPM també es desa amb 6 decimals (no
  amb `:g`). La UI mostra **hh:mm:ss.mmm** i els camps d'edició accepten
  mil·lisegons. La separació mínima entre inicis passa de **10 ms a 1 ms**; els
  marges de partir, moure, redimensionar i duplicar també. MusicXML passa de
  `divisions=4` a **480**. Els fitxers editables ja no tenen resolucions
  diferents entre si.
- **Posicions musicals a 1/32 (2026-10-19)**: `pos_compas`, `TempoMap.pos`, el
  regle, el camp `C.B.S` i els noms d'export passen de **corxera (1/8)** a
  **fusa (1/32)**; el tercer camp de `compàs.temps.fusa` és **1..8**. Afecta el
  regle, la guia, `estructura_ABC.csv` i els noms d'export (que continuen sent
  `1-1-1_C.wav`). MusicXML pot escriure la **32nd** (`divisions` 480 → 60
  unitats) i el snap d'anàlisi admet fins a 8 subdivisions per temps.
- **Export amb temps exactes (2026-10-19)**: les durades dels WAV surten dels
  **segons exactes** del model (no de la graella 1/32) i l'exportació escriu
  **`manifest.csv`** amb `tipus, fitxer, inici_s, fi_s, durada_s, contingut,
  posicio` a 6 decimals. Els noms musicals es mantenen. En mode Lliure, els noms
  dels WAV passen a mil·lisegons (`0000.000s_...`).

### Arreglat (2026-11-01)
- **Graella a zoom extrem (2026-10-19)**: el pla únic de grid inclou
  **múltiples de compàs** (2, 4, 8 i 16) perquè el min zoom no siga una taca;
  si cap divisió hi cap, cau a la **més gruixuda** (abans queia a la més fina,
  `0,02 s`, i omplia el grid de milers de línies). Les etiquetes del regle no
  ixen per les vores, tenen una separació mínima de 8 px i, al min zoom, la
  línia de l'etiqueta es pinta més forta. Al max zoom, el primer compàs ja no
  es veu tallat.

### Tret (2026-11-01)
- **Els intermedis de l'anàlisi ja no són fitxers (2026-10-19)**: la carpeta
  `analisi/` (`chords_raw.csv`, `segments_raw.csv`, `meta.json`) i
  `segments.csv` desapareixen. El **cru** (sortida del motor abans de netejar)
  viu ara **dins el `.acproj`** (`dades["analisi"]`: data, durada, BPM/compàs/
  offset, opcions i els acords/talls crus). Format del document **2**; **sense
  migració** (l'app encara s'està construint).
  - L'«Analitza» escriu **directament** els 4 CSV del MODEL; el cru es queda en
    memòria i es desa al document en acabar.
  - El «Mode fàcil» llegeix el cru **del projecte** (no d'un CSV).
  - `fer_abc()` accepta els talls **en memòria**; les còpies de seguretat ja no
    han de copiar `analisi/` (viatja dins el `.acproj`).
  - Resultat: la carpeta del tema queda amb **6 fitxers** (`.acproj` + `audio/` +
    4 CSV) i els exports.

### Tret (2026-11-01)
- **MCP retirat (2026-10-19)**: fora el pont dins l'app (`app/mcp_bridge.py`), el
  servidor (`eines/mcp_auto_chords_server.py`), el llançador
  (`eines/mcp_auto_chords_launcher.py`, `AUTO_CHORDS_MCP.sh`), la prova
  (`eines/prova_mcp_completa.py`), la documentació (`docs/MCP_AUTO_CHORDS.md`) i
  la seva suite (123 tests). Decisió de l'operador: ens feia perdre temps; es
  reprendrà, si cal, quan el codi estigui estable. Còpia íntegra a `OLD/`
  (gitignored) + historial de git. La GUI és ara l'única via d'edició (cap avís
  s'ha de protegir de cap pont).
- **Tonalitat automàtica retirada (2026-10-19)**: fora l'acció «Tonalitat
  automàtica (qm-keydetector)», `partitura.detecta_fifths`/`fifths_de_to`, el
  paràmetre `key_fifths`, i el `qm-keydetector` de `pipeline.QM`/`STEPS`. La
  partitura surt sempre amb armadura de **do major**.
- **Format intern més simple**: fora el fitxer intermedi `acords_locators.txt`;
  els segments (posició · acord · durada en temps) i els events de la partitura
  es calculen **en memòria** des del model (`pipeline.segments_locators` /
  `events_partitura`). Fora el paràmetre `key_fifths` i `docs/MCP_AUTO_CHORDS.md`
  també de l'índex de docs.
- **Projecte complet des del naixement** i **diàleg d'àudio amb projecte ja
  associat** (carregar / sobreescriure amb paperera): vegeu l'entrada anterior.

### Canviat (2026-11-01)
- **«Obre àudio» amb projecte ja associat (2026-10-19)**: si l'àudio triat ja té
  projecte (la carpeta `AUTOCHORDS_<nom>/` del costat o un projecte dels
  **recents** amb el mateix àudio), l'app **pregunta**: **Carrega el projecte**
  (per defecte; mana el projecte: el seu `audio/`, CSVs i tempo) · **Sobreescriu**
  (la carpeta vella va a la **paperera** del sistema i es recrea de zero, sense
  restes de derivats ni d'`analisi/`) · **Cancel·la**. Abans donava un error
  («ja hi ha un projecte a …»).
- **Projecte complet des del naixement**: `Projecte.crea()` escriu també el
  **model inicial** (`acords.csv` 0→durada amb «N», `estructura_ABC.csv` 0→durada
  amb «A», i `tempo.csv`/`compas.csv`), no només `.acproj` + `audio/`. Així es
  pot treballar i **exportar WAVs i partitura sense analitzar mai**.
- **Exportar sense cap acord**: el missatge ja no és tècnic («tot N… Chordino»)
  sinó «No hi ha cap acord per exportar: el model només té «N»…».
- **Consolidació d'arquitectura i neteja de codi (4 fases, 2026-10-19)**: sense
  funcionalitats noves; **1.138 tests (1 skip)** i `pyflakes` net abans i
  després.
  - **Fase 1 — fora els subprocessos**: `acords_a_live.py` absorbit a
    `app/pipeline.py` (`genera_locators` / `genera_guia_html`), de manera que
    l'export ja no invoca cap intèrpret extern. `eines/launcher_pyinstaller.py`
    perd la intercepció amb `runpy` i els empaquetats (Win/macOS/portable) ja no
    inclouen l'script.
  - **Fase 2 — `Clip` com a única veritat**: `Tram` exposa `payload`; fora
    `clips_de_model`, `nom_d_acord` i `_acords_a_clips`; `normalitza_clips`
    absorbeix les regles #1/#2/#4/#8 i `normalitza_cobertura` hi delega;
    `desa_acords_csv` només accepta clips.
  - **Fase 3 — GUI prima**: la validació i les transformacions de blocs surten
    de `app/visor.py` cap a `app/pipeline.py` / `app/tempo_map.py`
    (`valida_canvis_*`, `contiguitat_seccions`, `bloc_sobre_*`,
    `renomena_*_model`, `substitueix_en_model`); el visor delega i refresca amb
    `_sincronitza_vista()`.
  - **Fase 4 — suite consolidada**: 95 fitxers de test → **5 suites**
    (`test_pipeline`, `test_tempo_map`, `test_edicio`, `test_mcp`, `test_gui`)
    amb la mateixa cobertura (cap test eliminat).
- **Refactor «inici+fi» del model de dades (S1–S5; tags `refactor-inici-fi` →
  `refactor-s1-s3-fets` → `refactor-s4-fet` → `refactor-s5-fet`)**: acords i
  estructura passen a compartir **un sol model de clips** `Clip(ini, fi, payload)`
  (abans: acords com a *marques* i estructura com a *intervals*), cosa que fa la
  paritat **#11** (*mateixes eines i comportament*) **estructural** en comptes de
  vigilada amb tests.
  - **S2** — una sola implementació per acció: `redimensiona_clips`,
    `mou_bloc_clips`, `parteix_clips`, `fusiona_clips`, `elimina_clips` (§6.4:
    l'anterior s'estira; sense veí, forat), `duplica_clips` i
    `graella.regularitza_clips` (+ wrappers dels dos tipus); el gest de vores del
    visor i el nudge hi passen; `filtra_seccions` reabsorbit (equivalència
    verificada sobre 20.000 casos).
  - **S3** — el CSV del model passa a **`inici,fi,acord`** (escriptors + tots els
    lectors alhora; sense retrocompatibilitat). Els crus d'anàlisi
    (`chords_raw.csv`/Chordino) queden en 2 columnes.
  - **S4** — el model **en memòria** del visor (i del timeline) també són clips;
    fora el despatx per tipus (`Visor._aplica_carril`).
  - **S5** — exports i derivats (WAVs, ABC, partitura/MusicXML, guia DAW, eines
    MCP) amb el nou model. Suite verda: 942 → **944 tests**.
- **Edició: duplicar i vores lliures (§2/§6.3/§6.6)**
  - **Duplicar** (`Ctrl+D` i `ac_duplica_seleccio`): la còpia va **després** del
    clip i **sobreescriu** el tram que ocupa (§2) — abans es partia pel mig. Nucli
    nou `duplica_bloc_clips` (+ `duplica_bloc_seccions`).
  - **Duplicar arrossegant per MCP**: eina nova **`ac_duplica_a`** (`t_s`), el gest
    `Ctrl+Shift`+arrossegar (l'original es queda; la còpia va al destí).
  - **Vores LLIURES** (§6.6): el gest de vores ja no s'atura al veí; estirar
    **talla/elimina** el material de sota (§6.3) i, on cap veí no tanca el buit,
    hi va el `N`/`-`.
  - Neteja: fora els «ponts» de l'MCP pel visor de proves amb **marques** (ja és de
    clips).

### Documentació (2026-11-01)
- **Auditoria de coherència (16-10-2026, `docs/INFORME_INCOHERENCIES_2026-10-16.md`)**:
  corregides **12 referències** a documents arxivats (ara `docs/archive/…`), xifres
  desfasades (**871 tests**, **80 tipus** d'acord, línies de `main.py`/`visor.py`),
  i contradiccions (`CI_WORKFLOWS` vs el contingut real dels paquets, `PROJECTES`
  vs l'MCP de projectes, botó **▶ Escoltar**, `Am/G`→`Am_G`, «Obre àudio», aubio
  retirat, paràmetres del Chordino via host propi `--param`). Vistes `ESQUEMA_UI`
  regenerades. *(Detall: l'informe; commits `bcd253d` + correccions següents.)*

### Afegit (2026-11-01)
- **MCP: paritat d'ACCIONS amb la GUI — 16 eines noves (51 → 67)**
  (`app/mcp_bridge.py` + `eines/mcp_auto_chords_server.py`). L'MCP ja pot fer
  tot el que fa l'usuari: **porta-retalls** (`ac_copia_seleccio`,
  `ac_retalla_seleccio`, `ac_enganxa_seleccio` amb `t_s` opcional),
  **selecció/edició en bloc** (`ac_esborra_seleccio`, `ac_duplica_seleccio`,
  `ac_renomena_seleccio`, `ac_selecciona_rang`, `ac_selecciona_loop`),
  **edició fina** (`ac_nudge`, `ac_mou_bloc` — el DESTÍ del moviment §6.3,
  `ac_troba_i_reemplaca`) i **estat/vista/opcions** (`ac_reverteix` sense
  confirmació modal, `ac_neteja_loop`, `ac_set_eina`,
  `ac_set_inclou_estructura`, `ac_set_inclou_partitura`). Cap eina obre
  diàlegs; totes passen per les mateixes transaccions d'undo/desat que la GUI.
  Exclusions a propòsit: Sortir, docks de vista i «Paràmetres…». Tests:
  `tests/test_mcp_paritat.py` (22) + registre ampliat a `test_mcp_bridge`.
- **`Esc` polivalent** (com als DAWs, per **ordre de prioritat**): anul·la (1) el
  **rang** en curs (`Ctrl`+arrossegar o l'eina «marc»), (2) un **loop a mig
  marcar** (el descarta i el **restaura** tal com era), (3) el **loop actiu** (el
  desactiva i **treu la caixa groga** del timeline) i (4) la **selecció**; si no
  hi ha res d'això, **no fa res**. Manté el que ja feia (cancel·la el
  **reanomenament inline** i **tanca diàlegs** — que tenen **prioritat**). El
  **timeline** emet `escapePressed` i el **visor** el resol (`_on_escape_pressed`)
  → cap estat duplicat. L'`Esc` surt ara també a les **combinacions de l'ajuda** i
  a la **caixa d'informació**. Tests: `test_eina_marc` (+5). Commits: `9533b9c`,
  `c08ebb8`.
- **Generador de les vistes de l'esquema de la UI** (`eines/genera_esquema_ui.py`):
  amb **una font única** (`docs/ESQUEMA_UI.md`) ara s'**auto-generen**
  `docs/ESQUEMA_UI.html` i `docs/ESQUEMA_UI.svg` → **mai més desfasades**.
  Ús: `python3 eines/genera_esquema_ui.py` (o `--check`, que només comprova).
  Un **test** (`tests/test_esquema_ui_gen.py`) peta si algú deixa les vistes
  velles → **sempre al dia**. *(L'SVG generat és un esquema **regenerable**; l'**art
  manual** original es conserva a **`docs/ESQUEMA_UI_manual.svg`/`.html`** — no s'ha
  perdut gens.)*
- **`Ctrl+Shift`+arrossegar un clip = duplicar-lo** (l'**única** manera): el clip
  viatja i **a l'origen hi torna una marca amb el mateix nom** → mous una còpia.
  Una sola operació de desfer; com que el model són marques, la **cobertura (#4)**
  es manté sola. Sense modificador, el gest segueix movent el clip. *(L'`Alt`+arrossegar
  es va **retirar**: dues maneres de fer el mateix només generen dubtes, i a Linux
  l'`Alt` no hi funciona. L'`Alt` només queda per a `Alt+←/→`, que és el nudge de
  la vora dreta — una altra cosa.)*
- **Tecla `E` = commuta l'eina del timeline** (intel·ligent ⇄ **marc**): és un
  *toggle* (comparteix estat amb el botó de la barra i l'acció del menú) i
  **sempre s'arrenca en «intel·ligent»**.
- **Totes les combinacions de ratolí/teclat, a la caixa d'informació i a l'ajuda**:
  reescrit el grup «Ratolí i tecles del visor» de `_dreceres()` (font **única** →
  alimenta el rotatori de la caixa **i** el diàleg *Ajuda ▸ Dreceres*): clic ·
  `Ctrl`+clic · `Shift`+clic (rang, **sempre del carril del clip**) · cos del clip ·
  **`Ctrl+Shift`+arrossegar = duplicar** · vores · **marquee** (`Ctrl`+arrossegar) ·
  **`E`** · fons · doble-clic loop · regle · botó dret · roda · Espai · `T` ·
  `Ctrl+C`/`X`/`V` · `Ctrl+Shift+V` · `←`/`→` · `Ctrl+Z`/`Y` · `F2` · `Del`.
  Test: `tests/test_eina_marc.py` (12 → 16).
- **Eina del timeline** (commutador a la barra **i** al menú *Selecciona*):
  - **«intel·ligent»** (per defecte): la d'ara — cos del clip = **moure**, vora =
    **redimensionar**, regla = **loop**, `Shift+clic` = **rang** (del carril del
    clip), `Ctrl+clic` = afegir/treure.
  - **«marc»** (rubber-band): arrossegar **no mou cap clip**; dibuixa un
    **rectangle** (que desapareix en deixar anar) → queda seleccionat tot el que
    **hi sona a dins**, i **només de les pistes que cobreixi** (marc damunt dels
    acords = només acords). `Ctrl`+arrossegar també fa un marquee temporal.
- *(Retirada la «**selecció creuada**»: el `Shift+clic` és **sempre** del carril del
  clip clicat; per agafar clips de **les dues pistes**, el **marquee**. Dues maneres
  de fer el mateix s'han eliminat.)*
- **8 timbres de piano al «▶» del panell «Tipus d'acord»**: el botó d'escolta és
  ara **només la icona ▶** i al costat hi ha un **desplegable de timbre** amb **8
  presets de família piano** (referència **General MIDI 1-8**): *Piano de cua ·
  Piano brillant · Piano elèctric de cua · Honky-tonk · **E-piano Rhodes** (defecte)
  · E-piano FM (DX7) · Wurlitzer · Piano de joguina*. Síntesi `numpy` (additiva
  inharmònica per als pianos + FM amb les regles clàssiques per als e-pianos). Al
  **Q9400** la síntesi (sobretot els pianos acústics, ~24 ones/nota) va en un
  **fil** amb `float32` → **la UI no es congela** (el so arriba ~0,2 s als e-pianos
  i ~1 s als acústics).
- **▶ Escoltar al panell «Tipus d'acord» (audició amb piano elèctric)**: el botó
  ja és **actiu** — sent l'acord triat (arrel + tipus) amb un **e-piano FM estil
  Rhodes** sintetitzat (`app/acord_audio.py`, **NOU**: `numpy` pur, **cap
  dependència nova**). Cada pulsació toca **primer els graus per separat (arpegi)
  i després tots alhora**, amb un **motor efímer** (no toca la reproducció de la
  cançó) i tot dins `try/except` (si l'àudio falla, avís clar; mai un crash). Els
  intervals surten de la mateixa `xifrat.TAULA_TIPUS`. Tests: `tests/test_acord_audio.py`
  + `test_panell_xifrat`.
- **Treballar SENSE analitzar (roadmap §14.1)**: en carregar un àudio, si el model
  és buit es crea el **punt de partida editable** (`pipeline.model_inicial()`):
  **1 clip d'acords** (`N`, «sense acord») + **1 clip d'estructura** (`A`) que
  cobreixen **tota la cançó**, i es **desen els CSV** (perquè l'export es pugui fer
  de seguida). Conseqüència: l'**anàlisi (Chordino/qm) passa a ser OPCIONAL**, mai
  un requisit previ; sense anàlisi **no es crea** la capa crua (`analisi/`).
  Test: `tests/test_sense_analisi.py` (8).
- **Xifrat — parèntesis i més tipus**: `7(9,13)` → `7add9add13`, `7(b9)` → `7b9`
  (abans els graus s'«engrunaven»); s'accepten les paraules senceres
  `major`/`minor`; i s'afegeixen tipus (`7sus2`, `9sus4`, `13sus4`, `add2`,
  `-add2`, `-add4`, `-(b6)`, `7#9b5`, `7#9#5`, `7(9,13)`, `7b13`, `7#9b13`,
  `maj7#5#11`, `maj7(9/11/13)`, `-9+7`…).
- **Panell «Tipus d'acord»** (dock desacoplable a l'esquerra; *Visualitza ▸
  Mostra els tipus d'acord*): construeix un xifrat **clicant** — **Arrel** i
  **Baix** (text lliure) + una **llista de 80 tipus** (de menys a més complex;
  cada fila duu els **alternatius** i els **graus**). **Clicar un tipus només
  omple** la casella «Nom» de l'editor (no aplica res: ho fa l'usuari amb
  «Aplica»). Font única: `xifrat.TAULA_TIPUS` + `xifrat.composa()`. El botó
  **▶ Escoltar** va sortir **desactivat** en aquest punt; es va **activar** al
  bloc següent (audició amb **e-piano**; vegeu l'entrada de dalt). Test: `tests/test_panell_xifrat.py`. Doc:
  `docs/TIPUS_XIFRAT_ACORDS.md` + mockup aprovat (`PANELL_TIPUS_ACORD_mockup.*`).
- **Xifrat canònic ampliat a (gairebé) tots els tipus d'acord** (`app/xifrat.py`):
  **taula de tipus → `<kind>` MusicXML + graus** (`TIPUS`) i **extensions/alteracions
  via `<degree>`** (`#5`, `b9`, `#9`, `#11`, `13`, `add9`, `no5`, `#5b9`…).
  Entén i canonitza: **dobles alteracions** (`C##`/`Cbb`/`Cx` → `±2`), `6/9` → `6add9`,
  `m(maj7)` → `-Maj7`, `#11`/`add9` sense arrel base → **tríada major**, i conserva el
  que no és estàndard (`7alt`). `partitura.harmony_xml` ara **escriu els `<degree>`** →
  MuseScore ho **mostra i ho reprodueix** bé. **2 bugs reals arreglats**: les **dobles
  alteracions** donaven `±1`, i **`C7alt` perdia l'`alt`**. Tests: `test_xifrat` i
  `test_partitura`.
- **Notació canònica del xifrat (`app/xifrat.py`, font ÚNICA)**: l'app desa
  **sempre** els acords en una **forma canònica** (decisió de l'operador,
  «opció 3», 2026-10-15). Entén el que escrigui l'usuari i ho deixa bé: menor
  `-` (`Am`/`Amin`/`ami` → `A-`), major sense marca (`Cmaj`/`CM`/`CΔ` → `C`),
  `Maj7`/`-7`/`-Maj7`, `dim`/`dim7`/`aug`, `-7b5` (`Bø` → `B-7b5`),
  `sus2`/`sus4`, `6`/`-6`, `9`/`11`/`13`, i baix amb `/` (`Am/G` → `A-/G`;
  `C6/9` **no** és un baix). `pipeline.saneja_nom_acord` hi **delega** → tots
  els camins d'entrada (editor, renombrar, renom en bloc, alta, **MCP**,
  troba-i-reemplaça) queden en canònic. Doc: `docs/NOTACIO_XIFRAT.md`.
  Test: `tests/test_xifrat.py` (5).
- **Caixa d'informació amb rotatori de dreceres i consells**: quan el ratolí
  **no** és sobre cap botó, camp o zona amb informació, la caixa (a baix a la
  dreta) ja no queda morta — hi gira un **panell de consells + les dreceres REALS**
  (llegides dels menús, agrupades com al diàleg d'ajuda), canviant cada ~8 s. Si
  el ratolí és sobre la mateixa caixa, **no rota** (no canvia mentre es llegeix).
  Test: `tests/test_info_box_consells.py`.
- **Selecció per rang (`Shift+clic`) a les DUES pistes, per TEMPS**: el rang ja no
  compta índexs d'un sol carril — s'inclouen **tots els acords i totes les seccions**
  l'inici dels quals cau dins el rang. Així es pot agafar «2 estructures + 20 acords»
  de cop per copiar/retallar/enganxar/esborrar/renombrar en bloc. Test:
  `tests/test_seleccio_creuada.py`.
- **Banda del loop — doble-clic i botó dret**: **doble-clic** dins la banda del loop
  selecciona **tot el que hi ha a dins** (acords I seccions) i deixa el **cursor al
  final** del loop (a punt per enganxar-hi just després); **botó dret** obre un menú
  amb *Copia/Retalla tot el que hi ha dins el loop* i *Enganxa al cursor*. Test:
  `tests/test_loop_copia.py`.
- **Botó «Mode fàcil» a la barra principal** (al costat de BPM/compàs): obre el mateix
  diàleg que *Analitza ▸ Mode fàcil…* en un clic.
- **Renom en bloc amb selecció MIXTA (tipus actiu, opció A)**: amb acords + seccions
  seleccionats, `F2`/«Aplica» renombra **només els del tipus del clip actiu** (abans no
  feia res). Els menús de les llistes mostren **«Reanomena N acords/seccions…»** i el
  botó **«Aplica»** de l'editor aplica el camp **Nom** a **tots els seleccionats del
  tipus actiu** (estil fulla de càlcul); l'inici NO s'aplica en bloc. Tests:
  `test_rename_seleccio.py`.
- **La vista segueix el cursor (mantenint el zoom)**: en seleccionar una fila de les
  **llistes** (acords o estructura), el timeline fa **pan** perquè el cursor quedi
  visible — només si surt de la zona còmoda i **sense canviar el zoom**.
- **Cursor amb snap (com un DAW)**: amb el snap actiu, el **cursor segueix la
  graella** en clicar-lo/moure'l al timeline; els **moviments programàtics** (barra
  lliscant, llistes, reproducció, alineació del loop i **MCP**) mantenen la posició
  **exacta**.
- **Backups més complets i lleugers**: `fes_backup()` ara guarda el **document**
  (`.acproj` amb l'**estat viu**) + els **fitxers importants** (CSVs d'acords/
  estructura/segments i locators) + la carpeta **`analisi/`** (l'anàlisi crua);
  **NO** copia l'àudio ni els exports (derivats i grossos) i **no duplica** si el
  contingut no ha canviat des de l'última còpia. L'autosave ho registra al log.
- **Menú «Retalla / Copia / Enganxa»** (`Ctrl+X` / `Ctrl+C` / `Ctrl+V`) a **Edita** (i
  al **menú contextual del clip**): les mateixes operacions que la barra/teclat, ara
  també **descobertes al menú**. En copiar, el **cursor va al final del bloc** perquè
  «Enganxa» hi pegui just a continuació.
- **Tancament intel·ligent**: en tancar, l'app detecta els **canvis** (els ajustos
  del projecte **i** les edicions de la cançó) i **només** avisa si n'hi ha, oferint
  **Desa / Descarta / Cancel·la**; **mai tanca** si el desat falla. Test:
  `tests/test_tancament.py` (7).
- **Graella en compassos**: el desplegable de snap (barra Transport) afegeix
  **1 compàs · 4 · 8 · 16 compassos** (a més d'Auto (zoom) i les subdivisions Negra/
  Corxera/Semicorxera/Fusa/Treset); depèn del **compàs** (a 120 BPM 4/4, 1 compàs =
  2 s; en 3/4, 1,5 s). El **snap i el nudge** segueixen la divisió triada.
- **Graella configurable + interruptor de snap** (barra d'eines): un botó **Snap**
  (activat/desactivat) i un selector de **divisió** (Auto (zoom) · Negra 1/4 ·
  Corxera 1/8 · Semicorxera 1/16 · Fusa 1/32 · Treset 1/12) que fixa on encaixen
  els clips **i el pas del nudge** (`←`/`→`). En mode **Lliure** el snap va lligat
  al zoom. Test: `tests/test_snap.py` (6).
- **Nudge amb teclat** (`←`/`→`): mou la **vora esquerra** (l'inici) del clip seleccionat
  **un pas de graella** (la mateixa divisió que el snap); **`Alt+←/→`** mou la **vora
  dreta** (estirar/encongir). Per a les **seccions**, mou la **frontera** amb la veïna.
  Una sola operació de desfer; sense selecció no fa res; les regles d'or es mantenen
  (només es mou una frontera → ordre i contigüitat intactes). Test: `tests/test_nudge.py` (6).
- **Graella musical («mode fàcil») + capa d'anàlisi crua** (`app/graella.py`, **NOU**):
  - **`analisi/` (capa crua, evidència)**: l'anàlisi de Chordino i de l'estructura es desa
    **sense netejar** (`chords_raw.csv`, `segments_raw.csv`, `meta.json`) i **no es toca
    mai** (ni l'edició, ni el mode fàcil, ni els canvis de BPM/compàs/mode) → es pot
    **reintrepretar**.
  - **Mode fàcil** (`Analitza ▸ Mode fàcil: re-regularitza a la graella…`): encaixa els
    canvis d'acord a la **graella** (ritme harmònic: `auto`/`compàs`/`mig`/`temps`) i, si
    cal, els talls de **secció** a **blocs** (mòdul de compassos). Una sola operació de
    desfer; la **cobertura (#4)** es manté. També s'aplica en **analitzar**.
  - **Presets d'estil** (14: Pop/Blues/Bulería/Swing…) al diàleg de mode fàcil.
  - **Inferència automàtica** del nivell de ritme harmònic i del cicle de blocs.
  - Eina MCP **`ac_regularitza`** (mode fàcil) → **51 eines** (vegeu `docs/MCP_AUTO_CHORDS.md`).
- **Fix — els CSV/export van al PROJECTE**: `visor._carpeta_acords()` ara usa la carpeta de
  sortida del projecte (abans la derivava del WAV, que viu a `<projecte>/audio/`).
  Test: `tests/test_projectes_gui.py`.
- **Troba i reemplaça global** (`c806b3f`): `Edita ▸ Troba i reemplaça…` (**`Ctrl+H`**)
  substitueix **totes** les aparicions exactes d'un **xifrat** (acords) o d'una **etiqueta**
  (estructura) a tot el tema, en **una sola operació de desfer** i **sense canviar cap temps**
  (regles d'or intactes). Diàleg amb camp, «troba» i «reemplaça per»; si no en troba cap, no fa
  res. Test: `tests/test_troba_reemplaca.py` (5).
- **Renom en bloc + selecció persistent** (`b7a6cb5`): `F2` sobre una selecció del
  **mateix tipus** reanomena **tots** els clips de cop (N acords → un nom · M seccions →
  una lletra); una selecció **mixta** no es renombra. Després d'editar/reanomenar, el clip
  queda **seleccionat** (timeline + llista + franja Editor) i les llistes es refresquen a
  l'instant (regla d'or #11). Test: `tests/test_rename_seleccio.py` (6).
- **Projectes autocontinguts («com un DAW»)** (`app/projecte.py` + GUI): en obrir un
  WAV, l'app pot crear una **carpeta que ho conté tot** — el document **`.acproj`**
  (JSON), una **còpia de l'àudio** a `audio/`, els CSVs a l'arrel i `backup/`. GUI:
  **Obre projecte** (`Ctrl+Shift+O`), **Obre recent**, **Desa** (`Ctrl+S`),
  **Desa com** (`Ctrl+Shift+S`), **Desa una còpia**, **Reverteix**; títol amb `*` si hi
  ha canvis. **Autosave** a `backup/` cada 60 s (rotació de 10) i **marcador de sessió**
  amb **recuperació** a l'arrencada si l'app va caure. Migració d'`AUTOCHORDS_<nom>/`
  velles. Detall: `docs/PROJECTES.md`.
- **Regla d'or #11 — paritat d'edició acords ↔ estructura** (els clips d'acord
  tenen ara **exactament les mateixes eines** que els de secció). Backend nou
  **`pipeline.parteix_acord()`** i **`pipeline.fusiona_acords()`** (mirall de
  `parteix_seccio()`/`fusiona_seccions()`); al visor **`parteix_acord()`**,
  **`fusiona_acord()`** i **`fusiona_seccio()`** (amb desfer/refer). Nous punts
  d'usuari: **Edita ▸ Parteix l'acord al cursor…**, entrada **«Parteix l'acord…»**
  al menú contextual del clip (la de secció ja hi era) i el **menú de la llista
  d'acords** alineat amb el de seccions (*Afegeix · Partir · Fusionar amb
  anterior · Fusionar amb següent · Elimina*). El tall deixa l'esquerra amb el nom
  i el clip nou (dreta) amb el nom triat (per defecte, el mateix). Regla
  documentada a `docs/REGLES_DE_LA_APP.md` (§11) i blindada amb el test
  **`tests/test_regla11_paritat.py`**. `AGENTS.md` passa a 11 regles.

### Canviat (2026-11-01)
- **Moviment de bloc: CORREGIT + paritat d'estructura (regla d'or #11)**. El bloc
  només **tapa el seu tram nou** `[a',b')`: abans s'esborraven TOTS els clips que
  quedaven entre l'origen i el destí (es perdien clips que no hi tocaven). Ara el
  que hi ha entremig es queda quiet i la cobertura la manté el model de marques.
  I l'**estructura** es comporta **exactament igual** que els acords:
  `pipeline.mou_bloc_seccions` (nov), arrossegar el **cos** d'una secció al visor
  (`_on_section_body_drag` + `_tanca_bloc`) i `ac_mou_bloc` amb **`kind`**
  (`chord`|`section`). Tests: els 2 casos de salt llarg (acords i estructura) i el
  cas de la secció A al compàs 29.1.
- **El símbol dels forats d'estructura és ara `-` a TOT ARREU** (§6.1): també a
  `normalitza_cobertura` (capçalera i forats interns), que encara hi posava `N`
  (el símbol dels acords). Amb això no conviuen dos símbols per al mateix concepte
  i el que genera un moviment i el que genera la normalització són idèntics.
  Tests: `test_seccions_capcalera_sense_seccio`,
  `test_moure_el_primer_obre_capcalera_sense_seccio` i 2 més actualitzats.
- **Neteja de codi mort**: fora `TimelineView._move_section_group` (el moviment de
  blocs de seccions ja el fa `_on_section_body_drag` + `_tanca_bloc`, §6.3).
- **Moviment d'un BLOC d'acords: destí amb tall/eliminació** (`PLA_EDICIO_LLIURE` §6.3):
  en arrossegar el **cos** d'un clip (sol o dins d'una multi-selecció contigua) el
  bloc es mou **preservant la seva durada** i, al **destí**, el que queda **a sota**
  es **talla** (se'n conserva el tros de fora) o **s'elimina** (si no en queda cap
  tros) — «**mana l'últim editat**». L'**origen** el tanca el veí: endavant, el clip
  anterior s'estira fins a l'inici nou; endarrere, el posterior fins al final nou. El
  gest ja **no va limitat** pels veïns. Nova funció pura `pipeline.mou_bloc_acords`
  (el gest la resol **al release**, perquè pot eliminar marques i cal re-renderitzar);
  el model de MARQUES fa que l'origen es tapi tot sol. Tests: `tests/test_moviment_desti.py`
  (16) + `test_mou_grup_*` actualitzats.
- **Caixa d'informació millorada (llegir-la al teu ritme)**: el **rotatori** ara
  gira cada **14 s** (abans 8, massa ràpid), el **1r panell s'adapta a l'eina
  vigent** del timeline («marc» vs «intel·ligent») i hi ha **més consells**
  (copiar/enganxar sobreescriu, `Ctrl+Shift+V`, nudge…). Un **clic a la caixa**
  la **PARA** (`_INFO_PAUSA_S` = 30 s) i el clic **següent avança** de «pantalla»;
  si no cliques, es torna a moure sol. El **missatge transitori** (desfer/refer…)
  té **format propi** (banner) per no confondre's amb el rotatori.
  Test: `tests/test_info_box_consells.py` (8).
- **S'ha acabat la divergència de noms CSV ↔ fitxer exportat**: com que el
  MODEL ja ve en notació **canònica** (`app/xifrat.py`), `acords_a_live.py`
  **deixa de reescriure** els noms (tret l'antic `style()`) i viatgen
  **verbatim** → el nom del WAV exportat i el del CSV **coincideixen**
  (`A-`, `A7_G.wav`).
- **`/` (acord amb baix) als noms de FITXER → `_`, mai `-`**: `safe_filename`
  (pipeline i partitura) passa `/` i els separadors de path a `_`, perquè al
  xifrat el `-` vol dir «menor» (`A7/G` → `A7_G.wav`; abans hauria xocat amb
  `A7-G`).
- **«Obre…» → «Obre àudio»**: el botó de la barra i l'acció de menú (*Fitxer ▸
  Obre àudio…*, `Ctrl+O`) ara diuen el que fan de debò — obren
  **wav/mp3/aiff/flac/m4a/ogg/opus/wma**, no només WAV.
- **Copiar/enganxar amb model SOBREESCRIURE** (regla d'or #4): `Ctrl+C`/`Ctrl+X`/`Ctrl+V`
  ja **no insereixen** clips (la cançó no pot créixer) — l'enganxat **substitueix** el tram
  de la mateixa durada que el bloc copiat. L'àncora és el **cursor**; si no l'has mogut,
  enganxa just **després** del bloc copiat. Retalla si sobrepassa el final, actua només
  sobre els carrils presents (acords / estructura / tots dos) i deixa **seleccionat** el
  bloc enganxat (una sola operació de desfer). Test: `tests/test_copiar_enganxar.py` (7).
- **`SectionItem` amb el mateix tracte que `ChordItem`**: ara emet `dragStarted`
  i fixa el cursor de gest (redimensionar/moure) igual que els acords.
- **«Partir» uniforme**: el «Partir secció aquí» del menú de la llista parteix
  ara pel **cursor** (com la resta de punts de partir), en lloc de demanar el
  temps per número — mateix tracte que els acords.

### Corregit (2026-11-01)
- **El clic a la caixa d'informació no responia**: un `QTextEdit` és una
  `QAbstractScrollArea` → rep els clics al seu **viewport**, no al widget; el
  filtre d'esdeveniments només era al widget. Ara es filtra **també el viewport**
  → el **clic per pausar/avançar** el rotatori funciona. *(Bug de la «caixa
  d'informació» de la tongada.)*
- **L'ajuda no inventa tecles**: deia **`Ctrl+Shift+clic`** per al «rang a les 2
  pistes», i **aquesta combinació NO existia al codi** (la «selecció creuada» era
  una **opció del menú** — que després **s'ha retirat del tot**, vegeu «Afegit»).
  Ara l'ajuda ho diu bé, tant a la **caixa d'informació** com al **diàleg d'Ajuda**
  (font única `_dreceres()`).
- **Copiar/enganxar ja no falla «en silenci» (bug real de l'operador)**: quan el
  bloc acabat **exactament** en una marca del model i el *snap* el movia ~2 ms, la
  validació (≥ 10 ms) **rebutjava l'enganxat SENCER** i només ho deia al log →
  a pantalla «no passava res». Ara, amb les convencions dels DAWs professionals
  (Cubase/Reaper/Pro Tools/Logic/Final Cut):
  (1) l'**àncora fa snap primer als EVENTS** (marques = vores de clip; el seu
  instant **exacte**) i la **graella musical** només si no hi ha cap marca a prop;
  (2) el bloc viatja **RÍGID** (no s'arrodoneix cada element — evita deformar
  l'espaiat intern; `Grid Relative` del Cubase);
  (3) un rebuig (o un «res a canviar») surt **a pantalla** (`avis_editor`), no
  només al log; i (4) **`Ctrl+Shift+V` se salta el snap** (`hold N` del Final Cut).
  Nous: `Timeline.snap_a_marca()` / `marques_temps()` i `SNAP_MARCA_PX = 10`
  (tolerància **en píxels** → depèn del zoom, com el «snap distance» del Reaper).
  Doc: `ROADMAP` **§15** (convencions de DAW). Test: `tests/test_copiar_enganxar.py`
  (+4; **verificat que fallen amb el codi anterior**).
- **Export amb el pont MCP actiu**: ja **no obre el gestor de fitxers** a
  l'escriptori (l'agent que ha demanat l'export no necessita finestres; abans,
  5 exports amb l'MCP = 5 finestres obertes).
- **Xifrat — `Cmajor`/`Cminor` (paraules senceres)**: abans es tallaven malament
  (`Cmajor` → …`Majdimr`); ara s'entenen com a major/menor.
- **Partitura amb acords VELLS**: `_exporta_partitura` ara **regenera**
  `acords_locators.txt` si és més vell que `acords.csv` (els locators són un
  **derivat** del model; si s'editava el model després de l'últim export de
  WAVs, la partitura llegia locators antics). Nou `_assegura_locators()`.
- **Partitura (MusicXML) — MuseScore no duplica l'arrel**: el `<kind text="…">`
  de fallback porta **només el sufix** de la qualitat (el root ja s'escriu a
  part) → s'ha acabat el «AA-maj7».
- **«Exporta WAV's»/«Exporta partitura» s'activen en OBRIR un projecte**: abans
  només s'activaven al final d'una **anàlisi** → obrir un projecte (amb els CSV
  ja fets) les deixava apagades i no feien res. Nou `_habilita_export()`.
- **El visor desa els CSV a la carpeta del PROJECTE des del primer moment**:
  `Visor.__init__` accepta `sortida` i `main` l'hi passa → no es crea cap còpia
  estranya `AUTOCHORDS_…/` dins `audio/`.
- **Exportar «sense estructura» ja NO esborra el MODEL**: `_neteja_estructura_vella`
  ja **no toca `estructura_ABC.csv`** (el model del projecte) — la marca «Inclou
  estructura» decideix què s'**exporta**, no què es **conserva**. Només s'ofereix
  treure els **derivats de l'export anterior** (`wavs_estructura/`) i **sempre amb
  confirmació** (nou `_ho_confirma`, amb «Cancel·la» per defecte); amb el **pont MCP
  actiu** no s'esborra mai res ni es mostra cap diàleg modal. Test:
  `tests/test_export_neteja_estructura.py` (3).
- **Loop — la frontera B ja no s'endú el clip següent**: el loop fa servir un
  interval **semi-obert `[A, B)`** (`keys_dins_rang(..., inclou_fi=False)`); abans un
  clip que comença **exactament** a `loop_b` hi entrava de més. El `Shift+clic` es
  manté **inclusiu** (el clip on cliques sí que hi ha d'entrar). Test:
  `tests/test_loop_copia.py`.
- **Reconstruir el timeline ja no perd el ZOOM**: en reconstruir els items (desfer,
  editar, reanomenar, enganxar…), ara s'hi aplica la **vista actual** (`view_left`)
  — abans es pintaven com si no hi hagués zoom i el clip **«saltava» fora de vista**.
  Tests: `tests/test_zoom_rebuild.py` (2).
- **Backups — noms únics i ordre correcte**: el segell dels backups ara porta
  **microsegons** (`YYYYMMDD-HHMMSS-ffffff`). Abans, quan se'n feien molts dins el
  mateix segon, el sufix `-2/-3…` trencava l'ordre **lexicogràfic** a partir de
  `-10` → la rotació podia quedar-se les còpies equivocades. Test:
  `test_projecte_backups` (molts backups dins el mateix segon).
- **Projectes — no sobreescriure un projecte existent**: `Projecte.crea()` ara
  **peta** si la carpeta de destí ja té un `.acproj` (abans el podia sobreescriure
  i perdre el document —tempo/vista—, sobretot en la migració *in situ*). Tests
  de casos límit a `test_projecte` i `test_projecte_backups` (inclòs
  `max_backups=0` = no rotar). I **`tests/test_graella_bpm.py`** (NOU): la
  regularització a **BPM extrems**, els guards de BPM 0 i el mode fàcil a BPM
  baix/alt amb offset (comprovant la cobertura #4).
- **Nudge — marca d'undo penjada**: quan el nudge no pot fer res (l'últim acord
  cap a la dreta, la 1a secció cap a l'esquerra, índex fora de rang…), ara **no
  s'emet `editStarted`** → no queda una marca d'undo de més. Tests de casos límit
  afegits (`test_nudge` +3, `test_copiar_enganxar` +1, `test_graella` +casos límit).
- **Regla d'or #1 blindada al backend**: `pipeline.normalitza_cobertura` ara
  **reordena** els acords i les seccions per temps d'inici (abans l'ordre només el
  garantia el visor → un CSV editat a mà podia exportar-se desordenat).
- **MCP — `ac_parteix_acord`/`ac_parteix_seccio`**: `t_s` es llegia com a **enter**
  i **truncava** el temps (`0.5 → 0`); ara és float. Trobat pel harness en viu
  (`eines/prova_mcp_completa.py`).

## [0.7.0] — 2026-10-14 (BETA)

### Seguretat (2026-11-01)
- **Import d'àudio (ffmpeg/ffprobe) endurit**: les comandes d'`info()` i
  `converteix_a_wav()` porten ara **`-nostdin`** i **`-protocol_whitelist
  file,pipe`** abans de l'entrada, perquè un fitxer disfressat (playlist
  HLS/concat, subtítol…) no pugui fer que ffmpeg llegeixi altres fitxers ni faci
  peticions de xarxa. Les rutes es passen sempre **absolutes** (i amb `./` si
  comencessin amb `-`), sense filtrar-ne cap caràcter. Si un ffmpeg molt vell no
  entén `-protocol_whitelist`, es reintenta sense l'opció i es registra al log
  (mai es trenca l'obertura d'àudio).
- **Bloqueig d'instància única per usuari i segur**: el fitxer de bloqueig ja
  no viu a un `/tmp` compartit amb un nom global (on un usuari podia bloquejar
  un altre) sinó a **`XDG_RUNTIME_DIR`** (o el directori d'estat de
  `config.py`), amb l'**uid/nom d'usuari al nom**. S'obre amb
  `os.open(O_RDWR|O_CREAT|O_NOFOLLOW, 0o600)` → **no segueix enllaços
  simbòlics** i només el propietari hi accedeix. En sortir **només s'allibera
  el bloqueig**, no s'esborra el fitxer (evita una carrera entre instàncies).
  Windows manté `msvcrt.locking`.
- **Pont MCP endurit**: el fitxer d'acord `temp/mcp_bridge.json` (que porta el
  **testimoni**) es crea amb **permisos `0600`** (`os.open` amb mode +
  `os.replace`). El socket té **límit de longitud de línia (1 MiB)** — es
  respon error i es tanca la connexió **abans de processar-la** — i **límit de
  connexions simultànies (8)**; el **testimoni es valida abans de qualsevol
  altra feina**. `ac_open_wav` segueix acceptant **qualsevol ruta** (invariant 1).
- **Noms de fitxer segurs a Windows (`pipeline.safe_filename`)**: a més dels
  separadors de camí i els caràcters de control, ara substitueix els
  **caràcters reservats a Windows** (`: * ? " < > |`), treu el **punt o espai
  final** i evita els **noms reservats** (`CON`, `PRN`, `AUX`, `NUL`,
  `COM0-9`, `LPT0-9`). Si dos noms queden iguals després de netejar/truncar es
  **desambigüen amb un sufix** (`_2`, `_3`…) — els noms únics **no canvien
  mai**. Els noms d'acord habituals (`C`, `C#m7`, `N`, `Am/G`→`Am_G`…) queden
  **idèntics** (hi ha un test «daurat»).
- **Directoris temporals de l'app: es netegen sempre**: els `ac_ttl_`/`ac_qm_`/
  `ac_key_` que crea l'anàlisi (transform `.ttl`, valors del qm, tonalitat) ja
  no s'acumulen a `/tmp`: s'esborren en un `finally` (també si peta) amb
  `pipeline.esborra_tmp()`, que **només** esborra directoris amb aquests
  prefixos propis.
- **Baixada verificada de dependències**: eina nova
  **`eines/baixa_verificat.py`** (només biblioteca estàndard, Python ≥ 3.8 del
  sistema): baixa per **HTTPS**, amb reintents i timeout, i **comprova el
  SHA256**; si no quadra → error, codi de sortida ≠ 0 i **no deixa cap fitxer a
  mitges**. Fitxer nou **`eines/deps_fixades.env`** amb URL + versió + SHA256 de
  tot el que es baixa (CPython portable, ffmpeg de Linux/macOS/Windows,
  appimagetool, icones Lucide) i el **commit** dels repositoris que es
  compilen.
- **Scripts de build amb baixades VERIFICADES**: `crea_portable.sh`,
  `crea_appimage.sh`, `baixa_icones.sh` i `compila_vamp_plugins.sh` ja no baixen
  res directament — fan servir **`eines/baixa_verificat.py`** amb les variables
  de **`eines/deps_fixades.env`**. Cap URL «mòbil» (`continuous`, `getrelease`,
  `master`, `-release-`) i tot `curl` amb `-f` i `--proto '=https'`. Els
  repositoris que es compilen es fixen per **commit** i es verifiquen amb
  `git rev-parse` (`clona_commit`).
- **GitHub Actions endurit** (un commit per workflow): totes les accions es
  fixen per **SHA de commit**, amb la versió en comentari
  (`checkout@fbc6f399… # v5`, `setup-python@ece7cb06… # v6`,
  `upload-artifact@b7c566a7… # v6`, `msys2/setup-msys2@ec48f7c5… # v2`);
  **`permissions: contents: read`** a tots els workflows i **`contents: write`
  només al job que crea el Release**; **`persist-credentials: false`** a tots
  els `checkout`. El ffmpeg de **macOS** (evermeet) i el de **Windows** (gyan)
  passen a URL amb **versió explícita + SHA256** verificat amb
  `baixa_verificat.py`, i els repositoris que es compilen (libsndfile,
  vamp-plugin-sdk) es fixen per **commit**.
- **Dependències Python fixades i vigilades**: `requirements.txt` passa a pins
  **exactes** — `PyQt5==5.15.11` (i `==5.15.10` a macOS 10.13, amb marcador de
  plataforma), `PyQt5-Qt5==5.15.19`, `PyQt5_sip==12.19.0`, `numpy==1.26.4`,
  `sounddevice==0.5.6`, `cffi==2.0.0`. Nou test **`tests/test_requirements.py`**
  que **peta** si algú introdueix `numpy>=2` o `PyQt6` (ho mira a
  `requirements.txt`, `pyproject.toml` i els workflows). `--require-hashes`
  queda **pendent** (calen els hashos de totes les rodes de les 3 plataformes);
  les instruccions són dins del mateix `requirements.txt`.
- **Memòria cau de les baixades (no baixar dues vegades)**: `baixa_verificat.py`
  desa cada fitxer verificat a **`.baixades/<sha256>`** (gitignorada) i el
  reutilitza; al CI, **`actions/cache`** conserva aquesta carpeta entre
  execucions (clau: SO + hash de `deps_fixades.env`). `--sense-cache` ho
  desactiva. Els fitxers **no** es guarden al repositori (GitHub rebutja
  > 100 MB; el ffmpeg de Windows en fa 114) — vegeu `docs/SEGURETAT.md`.
- **`SHA256SUMS.txt` als Releases**: en publicar una versió, el workflow
  `release.yml` genera la «petjada» (SHA256) de **tots** els paquets i l'adjunta
  al Release → qui baixa un paquet pot comprovar que és exactament el publicat
  (`sha256sum -c SHA256SUMS.txt`).

### Canviat (2026-11-01)
- **Les carpetes que genera l'app porten ara un PREFIX**: `AUTOCHORDS_<nom>`
  (abans `<nom>_ACORDS`). P. ex. `Tema.wav` → **`AUTOCHORDS_Tema/`**. Així totes
  les carpetes de l'app queden juntes i al davant quan s'ordena el directori de
  la cançó. El nom surt d'una **font única** (`pipeline.carpeta_sortida`), que
  fan servir l'anàlisi, el visor i `wav_a_wavs.py`; el títol per defecte de la
  partitura surt del prefix. **Sense retrocompatibilitat** amb carpetes
  `_ACORDS` existents (decisió de l'operador): les velles no es detectaran.

- **Export de WAVs asíncron**: `ac_export_wav` amb `async:true` torna de seguida i el
  progrés es consulta a `ac_status` (`exportant`/`exporta_iniciat`).
- **«Dreceres de teclat» i «Quant a»** són **no-modals** amb el pont MCP actiu.
- **Manteniment — A MÀ: Dependabot RETIRAT** (decisió de l'operador). Els pins són
  **deliberats** (Q9400 sense AVX, macOS 10.13, roda Windows) i Dependabot obria PRs
  perjudicials; les actualitzacions es fan a mà amb validació al CI.

### Afegit (2026-11-01)
- **`docs/REGLES_DE_LA_APP.md`**: totes les **regles d'or (invariants)** de l'app
  en un sol lloc, **numerades** (1–10) amb la seva validació al codi i tests.
  Enllaçat des del `ROADMAP` i el `DEVELOPING`.
- **`docs/SEGURETAT.md`**: resum per a mantenidors de tot l'**enduriment de
  seguretat** (app + cadena de subministrament) i de **com es manté**
  (actualitzar una versió amb `baixa_verificat.py`, què no s'ha de fer).
  Enllaçat des del `DEVELOPING.md`.
- **`SECURITY.md`** (arrel): com informar d'un problema de seguretat (contacte
  del `README`), què es considera un problema i la política d'actualitzar les
  llibreries natives a cada versió.
- **`eines/genera_inventari.py`** (només lectura) → **`docs/COMPONENTS_I_VERSIONS.md`**:
  què porta l'app a dins i **quina versió** de cada component (Python, PyQt5,
  numpy, sounddevice, ffmpeg + les seves llibreries internes i de tercers,
  appimagetool, plugins Vamp i els seus commits), per poder vigilar avisos de
  seguretat. Es regenera amb `python3 eines/genera_inventari.py`.

- **Edició — desfer/refer complet**: `undo`/`redo` ara també cobreix **BPM, compàs,
  offset i loop A-B** (abans només acords i seccions).
- **Edita ▸ «Parteix la secció al cursor…»**: **partir** una secció en dues — l'única
  manera d'afegir-ne en un model **saturat** per la cobertura (regla #4). També al
  menú contextual de la secció.
- **Diàleg de dreceres COMPLET**: **Ajuda ▸ Dreceres de teclat** ara **dedueix totes**
  les dreceres dels menús reals (abans només en llistava 6).
- **Pont MCP — de 29 a 40 eines**: `ac_export_partitura` (+ paràmetre `partitura` a
  `ac_export_wav`), `ac_get_options`, `ac_set_key_detect` (tonalitat), `ac_set_metro`
  (metrònom), `ac_detect_downbeat`/`ac_mark_downbeat` (compàs 1),
  `ac_open_output_folder` i **multi-selecció** (`ac_select_clip`,
  `ac_toggle_selection`, `ac_clear_selection`, `ac_select_at_cursor`);
  **export asíncron** (`async:true` amb progrés a `ac_status`) i **autocomprovació
  amb `ffmpeg`**.
- **Robustesa**: **desat atòmic** dels CSV (`pipeline.escriu_atomic`: temporal +
  `fsync` + `os.replace` → mai queda un CSV truncat); **`faulthandler`** (traca dels
  crashes nadius → `crash_nadiu.log`, amb detecció del crash anterior);
  **avís de fitxer llarg** (>45 min, no bloquejant); **Ajuda ▸ Obre la carpeta del
  registre**.

### Corregit (2026-11-01)
- **Invariant de COBERTURA dels clips** (regla d'or): la **suma dels clips
  d'acords = la durada de la WAV** i la **suma dels clips d'estructura = la
  durada** — el 1r clip arrenca a **0** (s'hi afegeix una **capçalera «N»** si el
  detectat comença més enllà) i l'últim arriba a la **durada**. Abans, el 1r
  acord podia quedar desplaçat (p. ex. 0.17 s amb el snap) i l'última secció no
  arribava al final de la WAV. Ho garanteix `pipeline.normalitza_cobertura()`,
  aplicat en **carregar el visor** i en l'**export** (CSV/ABC + wavs), per als 2
  modes i amb o sense snap. També l'**export dels acords**: l'últim clip arriba a
  la durada (`acords_a_live.py` rep la durada).

- **Reanomenament de seccions d'estructura**: no es podia canviar el nom de cap
  secció que no fos la primera — l'editor reaplicava l'inici arrodonit a 2 decimals i
  la 2a «solapava» la 1a. Si l'inici no s'ha tocat, es conserva la **precisió interna**.
- **L'exportació perdia les edicions de seccions**: ara surt del **MODEL**
  (`exporta_total(acords=, seccions=)`), no del `segments.csv` cru.
- **Cobertura (regla d'or #4) en edició en viu**: s'aplica **després de cada mutació**
  (GUI **i** MCP) i es desen els CSV **normalitzats**.
- **Forat intern en moure una secció** i **topall superior de temps** (rebutjat amb
  error clar; reparat en carregar).
- **Xocs d'inici dins la resolució del CSV**: distància mínima + detecció; l'export mai
  escriu clips de durada 0. **Reanomenament sanejat** canònic
  (`pipeline.saneja_nom_acord`) als 4 camins.
- **Cursor vermell desalineat amb el LOOP A/B**: en fer **play** i en **activar el
  loop sonant** (cursor i timeline sincronitzats amb el so).
- **El BPM s'heretava en canviar de WAV**: `tria_wav()` ara torna el camp de BPM al
  valor per defecte (120.0) i ho registra; abans el tema nou sortia analitzat amb el
  tempo del tema anterior.
- **Avís «persistent» pel pont MCP**: `ac_status` i l'export retornen el darrer avís
  **UN SOL COP** i el netegen (`mcp_bridge._pren_avis`); abans un agent podia veure
  un avís vell com si fos nou.
## [0.6.2] — 2026-10-13 (BETA)

### Afegit (2026-11-01)
- **Botons nous a la barra principal**: **«Exporta WAV's»** (abans «Exporta»),
  **«Exporta partitura»** (genera el MusicXML i, si hi ha MuseScore, el PDF/MSCZ)
  i **«Zoom selecció»** (ajusta la vista del timeline a tota la selecció).
- **UI: queda clar que el PDF de la partitura depèn de MuseScore**: `statusTip`
  al menú i als botons, i el missatge de resultat diu què s'ha generat i, si no
  hi ha PDF, que cal **MuseScore** instal·lat.

### Corregit (2026-11-01)
- **AVÍS confús en arrencar l'app congelada** (`AVÍS: no trobo …/OLD/
  sonic-annotator`): l'autocomprovació d'inici buscava la **reserva llegat**
  `OLD/sonic-annotator`, que **no s'empaqueta mai** (l'app fa servir
  `vamp_host_local`). Ja no s'avisa d'aquell fitxer (es manté com a *fallback*
  intern a `pipeline.py`).

### Canviat (2026-11-01)
- **Barra d'eines en 2 files**: la fila **Treball** (Obre…, opcions de temps) i
  una fila nova **Accions** amb **Analitza · Exporta WAV's · Exporta partitura**.
- **Zoom a la selecció**: ara és un **botó d'icona** (`focus`, sense text) al
  visor, just al costat de **Zoom tot** (`maximize`).

## [0.6.1] — 2026-10-11 (BETA)

### Corregit (2026-11-01)
- **macOS: l'app petava en aturar/canviar** (`EXC_BAD_ACCESS` a
  `AudioToolbox`/`Pa_CloseStream`). El motor natiu podia tancar el **mateix
  stream** de PortAudio **dues vegades o des de dos fils alhora** (el fil
  d'alimentació en acabar crida `stdin.close()` i el d'UI crida `atura()` en
  aturar/seek) → disposar un component CoreAudio ja disposat. `MotorStream` ara
  té el teardown **idempotent i serialitzat** (flag `_tancat` + `threading.Lock`)
  i escriu en **trossos curts** perquè `atura` respongui de pressa.
- **MuseScore no es trobava a macOS ni a Windows** (`musescore_bin`): només
  mirava el `PATH` i AppImages de Linux, i usava `os.popen("command -v …")` (que
  a Windows **no existeix**) → el PDF/MSCZ no es generaven mai fora de Linux. Ara
  fa servir `shutil.which` + rutes de **macOS** (`/Applications/MuseScore*.app`)
  i **Windows** (`Program Files\MuseScore *`).

### Canviat (2026-11-01)
- **Tests per caçar bugs ABANS de compilar**: nova bateria
  `tests/test_audio_out.py` que cobreix els camins que **només s'executen a
  macOS/Windows** fent servir un **`sounddevice` FALS** + simulant el SO —
  obertura amb **fallback de host API**, escriptura per trossos, **teardown
  idempotent**, **concurrència** `close`/`atura` (el bug del crash) i la capa
  `plataforma`. I els **3 CI** ara corren **TOTA** la suite
  (`python -m unittest discover -s tests`), no només 2 mòduls.

## [0.6.0] — 2026-10-10 (BETA)

### Corregit (2026-11-01)
- **macOS: l'`.app` no arrencava** (`ModuleNotFoundError: No module named
  'PyQt5'`). El build de macOS no passava `--paths` a PyInstaller; com que el
  launcher fa `from app.main import …` **dins d'una funció** i l'entry és a
  `eines/`, PyInstaller **no resolia `app.main`** ni veia els seus imports, i
  **no empaquetava PyQt5** (ni el directori `platforms` de Qt). Ara s'hi afegeix
  **`--paths . --paths app`** i els **`--hidden-import`** (igual que el `.spec` de
  Windows, que ja ho tenia). Verificat: amb `--paths` PyInstaller recull
  `PyQt5/Qt5/plugins/platforms`.

### Afegit (2026-11-01)
- **Àudio a macOS i Windows: motor natiu** (`app/audio_out.py` + `sounddevice`).
  L'app reprodueix **dins el procés** amb **PortAudio**: **CoreAudio** a macOS i
  **WASAPI** a Windows (amb fallback DirectSound → MME → WDM-KS; ASIO només si
  l'usuari el té). Abans es buscava un reproductor extern (`ffplay`) que **mai
  no s'empaquetava** → a macOS sortia un missatge d'error **de Linux** i no
  sonava. **Linux no es toca** (segueix amb `paplay`/`aplay`). El missatge
  d'error ara és **segons el SO** (`plataforma.missatge_sense_audio()`).
- **Empaquetat de macOS: `.dmg` a més del `.zip`** (`build-macos.yml`): el
  workflow ara genera un **DMG** (`hdiutil`, HFS+ comprimit) amb l'`.app` + un
  enllaç a `/Applications`, el **munta i en verifica el contingut**, i el puja
  com a artefacte (i al Release). Ja no cal fabricar l'instal·lador a mà.
- **Smoke test de l'`.app` al CI** (`build-macos.yml` pas 6c): després de
  construir, el CI **executa l'app empaquetada** en mode headless
  (`QT_QPA_PLATFORM=offscreen`, `AUTO_CHORDS_SMOKE=1`) i comprova que **arrenca
  de debò** (dyld, plugins de Qt, dades) i que la finestra principal es crea.
- **Verificació exhaustiva del `minos` del bundle** (`build-macos.yml` pas 6b +
  eina nova `eines/verifica_minos_macos.py`): comprova el `minos` de **TOTS**
  els Mach-O de l'`.app` (Python, frameworks de Qt, `*.so` de numpy/sip,
  l'executable, els natius, ffmpeg…) — **només la fatia x86_64** — i **falla**
  si algun supera **10.13**. Funciona sense `otool` (parser propi).

### Canviat (2026-11-01)
- **Release `release.yml`**: ara **publica directament** (abans deixava un
  esborrany per aprovar a mà), **aprofita l'agregador `build-all`** (els builds
  *reusable* no queden registrats com a execucions pròpies) i **crea el tag**
  `v<versió>`. Idempotent: si el Release ja existeix, l'actualitza i el publica.
- `app/main.py`: nou mode **`AUTO_CHORDS_SMOKE=1`** (per al CI) que confirma al
  log la creació de la finestra principal i surt sol (codi 0).
- **Release**: els fitxers adjunts porten ara **versió + número de build** de
  l'execució verda d'origen — `AutoChords_<tag>_build<NN>_<so>.<ext>`
  (p. ex. `AutoChords_v0.5.2_build14_macos.dmg`) — igual que els artefactes
  (abans es renombraven a `<tag>-<so>` i es perdia el número de build).

## [0.5.2] — 2026-10-09 (BETA)

### Afegit (2026-11-01)
- **Fase D.2 — edició DAW-like al timeline**:
  - **Multi-selecció**: **Ctrl+clic** afegeix/treu un clip de la selecció;
    **Shift+clic** selecciona el rang entre l'àncora i el clip clicat (dins del
    mateix carril). Clic al fons = neteja la selecció.
  - **Eliminació de grup**: `Delete` esborra tota la selecció en **una sola
    operació d'undo**.
  - **Porta-retalls intern**: **`Ctrl+C`** (copiar), **`Ctrl+X`** (retallar) i
    **`Ctrl+V`** (enganxar al cursor). Els acords es guarden **relatius al clip
    més antic**, així l'enganxat preserva l'espaiat intern; l'operació **valida
    abans d'aplicar** (si xoca, no toca res) i és un **únic undo**.
  - **`Ctrl+D` de grup**: duplica tots els clips seleccionats d'una vegada.
  - **Moure el grup**: arrossegar un clip seleccionat mou **tota la selecció**.
  - **Indicador de MODE** al regle: badge fix a la dreta amb `120 BPM · 4/4`
    (mode tempo) o `Lliure` (mode sense BPM). `RulerLayer.mode_label()`.
  - **Loop A/B amb SNAP**: la selecció de loop al regle (arrossegar) i els
    botons A/B (`Ctrl+[`/`Ctrl+]`) ara **arrodoneixen a la graella**, com els
    clips. El cursor/playhead continua sent **lliure**.
- **GUI — «Quant a»**: el diàleg **Quant a Auto Chords** ara mostra la
  **versió** de l'app (`app.__version__`), sincronitzada amb `pyproject.toml`
  per un test.
- **Refactor intern**: `timeline.py` **partit** en 4 mòduls (`timeline.py` 1774 →
  **898** línies + `timeline_items.py` + `timeline_layers.py` + `timeline_base.py`),
  preparant la Fase D.2. Els símbols públics es re-exporten via `__all__`.
- **CI — workflow agregador** `build-all.yml`: executa els 3 builds (Linux +
  Windows + macOS) **en paral·lel** amb un sol clic. Els 3 workflows de build
  són ara *reusable* (`workflow_call`), sense perdre el disparador manual.
- **CI — Release (drecera manual) amb els 3 SO**: `release.yml` ara és
  **manual** i **no compila**: agafa els **últims artefactes verds** de
  Linux/Windows/macOS de GitHub Actions i crea l'esborrany amb **els 3 paquets**
  adjunts (abans només l'AppImage de Linux, i s'activava amb el tag).
- **Grid, regle i snap UNIFICATS i adaptatius al zoom** (estil DAW): una sola
  font (`grid_plan`) amb **llindars en píxels** (`MIN_LINE_PX`/`MIN_LABEL_PX`)
  decideix les línies del grid, les del regle i el **snap** (que ara **segueix
  el grid**). El regle mostra **`m:ss`** en mode lliure (abans `X.Xs`) i
  `compàs.temps` en mode tempo, amb el format i la densitat segons el zoom.
- **Regle — etiquetes més denses**: el nivell de les etiquetes ara és el **més
  fi que hi cap** (abans era el més gruixut visible) → surten **cada 2-4 línies
  de graella** segons el zoom (abans 4-60), sense solapar-se.

### Arreglat (2026-11-01)
- **Línies del grid pintades de negre**: `grid_levels()` retornava els *strings*
  literals `"theme.TL_GRID_*"` i els consumidors feien `QColor(string)` → color
  **invàlid**. Ara retorna els colors **reals** de `theme`.
- **Zoom de la roda centrat al cursor vermell**: quan no hi ha selecció, el
  zoom ja se centra al **playhead** (cursor vermell) en lloc del punter del
  ratolí. El comportament amb clips seleccionats es manté coherent.
- **Compàs manual `x/x`**: el camp de compàs accepta `4`, `4/4`, `3/4`, `6/8`,
  etc., i el denominador es propaga al regle i a la graella sense trencar la
  lògica de snap/offset.
- **Labels d’inici de compàs destacades**: `1.1`, `2.1`, `3.1`... apareixen
  ressaltats en negreta i amb color de mesura per emular millor l’estil DAW.

### Proves (2026-11-01)
- **231 tests** · OK (1 skip) — +21 respecte de la v0.5.1 (multi-selecció,
  `Ctrl+C/V/X`, `Ctrl+D` i **moure** el grup, indicador de mode, **loop A/B amb
  snap** i colors del grid).
- **CI multi-SO re-verificat** amb tot el codi de D.2: **Linux AppImage #8**,
  **Windows #14** i **macOS #8** (amb pas de tests) — tots **VERDS**.

## [0.5.1] — 2026-10-08 (BETA)

### Afegit (2026-11-01)
- **Multi-SO (Linux + Windows + macOS): els 3 builds del CI VERDS** —
  abstracció de plataforma (`app/plataforma.py`), host i plugins **multi-SO**
  (`eines/compila_vamp_{host,plugins}.sh`, dispatch per SO), entry de
  PyInstaller compartida (`eines/launcher_pyinstaller.py`) i **3 workflows de
  CI** (`build-appimage.yml`, `build-windows.yml`, `build-macos.yml`). El host
  i els plugins es compilen **al runner** de cada SO; **`qm-vamp-plugins` es
  compila des de font** a Windows i macOS (els binaris oficials no carregaven
  o no es podien baixar). Artefactes: **Linux AppImage**, **Windows ZIP x64** i
  **macOS ZIP (10.13)**. Estat complet: **`docs/ESTAT_MULTI_SO.md`**.
- **Autoportabilitat real**: l'AppImage ara **empaqueta les llibreries natives**
  que necessita l'host Vamp — `libvamp-hostsdk`, `libsndfile` i els còdecs
  (`libFLAC`, `libogg`, `libvorbis`, `libvorbisenc`, `libopus`, `libmpg123`,
  `libmp3lame`) — a **`portable/lib/`**, i el llançador les prioritza via
  `LD_LIBRARY_PATH`. Nou **`eines/libreries_natives.sh`**, que les resol del
  mateix sistema que compila → **0 descàrregues extra** i glibc coherent.
  Al SO host només hi queden **`glibc` + `libstdc++/libgcc`** (universals).
  **Verificat** amb les 9 llibreries del sistema amagades dins un *namespace*
  de muntatge: acords + estructura OK.

### Canviat (2026-11-01)
- **Llançadors unificats**: `AUTO_CHORDS.desktop` ara executa **`AUTO_CHORDS.sh`**
  (que tria l'intèrpret: `portable/` → `.venv` → `python3`); retirat `launcher.sh`.
- **Arxiu local `OLD/`** (gitignorat): s'hi mou el que **no és necessari** però
  es vol conservar — `sonic-annotator` (reserva; `pipeline.SONIC` hi apunta) i
  l'estat local `opcions_detecta.json`. `concatena.py` i `empaqueta_portable.sh`
  l'exclouen.
- **Texts obsolets** trets («Segmentino» → `qm-segmenter`) a `app/main.py`,
  `app/dialegs.py`, `app/pipeline.py` i `wav_a_wavs.py`; `dev_reload.py` amb
  import lazy de `watchdog`; retirat `instal·la_vm_debian.sh` (la VM ja no cal).

### Arreglat (2026-11-01)
- **CI macOS**: `build-macos.yml` ara **corre la suite de tests**
  (`tests.test_pipeline_export` + `tests.test_partitura`, amb anotació `::error::`);
  era l'únic dels 3 workflows que no validava els tests.
- **Deute tècnic (Pas 3 — excepcions)**: revisats els `except Exception` de
  **tot el projecte** (`app/visor.py` ×24, `app/main.py` ×12, i
  `app/partitura.py`, `app/plataforma.py`, `app/pipeline.py`, `app/tempo.py`,
  `dev_reload.py`, `wav_a_wavs.py`) **sense canvi de comportament**;
  documentada la política a cada classe; anotats els fallbacks silenciosos de
  codi calent (timer de hover, fil d'àudio); la lectura de WAV fallida (fallback
  esperat) ara va al **log de fitxer** a nivell debug.
- **Deute tècnic (Pas 2 — imports/variables)**: `pyflakes` net a `app/` i `eines/`;
  trets els imports/variables morts (`os`, `postproc`, `atexit`, `signal`,
  `QCloseEvent`, `QFormLayout`, `QGroupBox`, `QCursor`, `QPainterPath`, `QFont`,
  `QPixmap`, `wave`) i f-strings sense placeholders; `QCloseEvent` ja no s'exporta
  des d'`app.visor` (el test l'importa directament de `PyQt5.QtGui`).
- **CI (`.github/workflows/`)**: el job d'AppImage fallava amb
  `E: Unable to locate package libvamp-hostsdk-dev` — aquest paquet **no
  existeix** a Ubuntu; el correcte és **`vamp-plugin-sdk`**. Corregit a
  `build-appimage.yml` **i** a `release.yml` (aquest s'activa amb els tags i
  hauria fallat igual).
- **CI**: `actions/checkout@v4` → **`@v5`** i `actions/upload-artifact@v4` →
  **`@v6`**, que són les que corren en **Node 24** (la v4 donava l'avís de
  deprecació de Node 20).
- `.gitignore`: s'ignoren `LOGS GITHUB ACTIONS/` i `logs_*/`.

### Documentació (2026-11-01)
- **Deute tècnic (Pas 4 — concatenat)**: `concatena.py` inclou **`tests/`**
  (47 fitxers · ~594 KB) perquè la revisió externa vegi el comportament esperat.
- **Deute tècnic (Pas 1 — docs)**: comandament del visor corregit a
  **`python -m app.visor`** (el `python app/visor.py` directe fallava amb
  imports relatius); recompte de tests actualitzat a **210 · OK (1 skip)**;
  `ROADMAP` **Fase D → D.1 marcada com a feta**; neteja d'espais al README.
- **Revisió 1 a 1 de tota la documentació a l'estat v0.5.1 (BETA)**: README,
  ROADMAP, CHANGELOG, DEVELOPING, `docs/ESQUEMA_UI.{md,html,svg}`,
  `docs/ESTAT_MULTI_SO`, `docs/PORTABILITAT*`, `docs/PLANIFICACIO_MACOS`,
  `docs/QM_VAMP`… (Windows/macOS verds; trets aubio/segmentino; `v0.5.0`→`v0.5.1`).
- `README.md`: **URL del repositori**, com descarregar l'AppImage i taula de
  requisits mínims actualitzada (llibreries natives incloses); recompte de
  tests corregit (173).
- `docs/PORTABILITAT.md`: nova **secció 0 «Estat actual: autoportable»** amb la
  llista exacta de llibreries empaquetades i el mínim del SO; l'anàlisi inicial
  queda marcada com a històrica.
- `LLICENCIES_TERCERS.md`: afegides les llicències de les **7 llibreries noves**
  (BSD-3 dels còdecs Xiph; LGPL-2.1/2.0 de mpg123 i mp3lame) + nota de
  relinkatge.

## [0.5.0] — 2026-10-07

### Arreglat (2026-11-01)
- **Revisió 1 a 1 de tota la documentació**: tretes/actualitzades les restes
  de l'etapa anterior (Segmentino, aubio, pyqtgraph, «Processa»/«Finalitza i
  publica», `v0.4.0`). Actualitzats: `ROADMAP` (estat v0.5.0 + novetats),
  `DEVELOPING` (matriu + mòduls + menús), `docs/ESQUEMA_UI.md` (v0.5.0,
  amplada mínima 1240, diagrama de 2 files amb **icones**, `amb_est`=QAction),
  `docs/ESQUEMA_UI.html`/`.svg` (v0.5.0, ◎ Detecta, fora «Inclou estructura»
  i l'aubio), `AUTODETECCIO_OPCIONS` (exemple amb el **host propi**, ja no els
  directors retirats), `PLAY`, `REFERENCIA_PILES`. Les mencions a CHANGELOG i
  `AUBIO_TEMPO` es conserven (història).

### Afegit (2026-11-01)
- **Secció «Autoria» al README** (i cua de les notes del Release): autor
  **Pëp** + **reconeixement explícit als agents d'IA** que hi han treballat
  (opencode amb models com **DeepSeek**, Gemini, Devin, Chatbox, Spark), amb
  una nota legal (la titularitat és de l'autor humà).

### Afegit (anterior)
- **CI a prova d'errors + logs de debug**:
  - **Diagnòstic** al inici de cada workflow (OS, glibc, g++, Python, disc, RAM).
  - Si **alguna cosa falla**: un pas **`if: failure()`** imprimeix pistes (disc,
    fitxers, logs) i un altre **puja els logs** com a artefacte `debug-logs-<N>`.
  - Nota al capdamunt dels workflows sobre el mode **`ACTIONS_STEP_DEBUG`**.
  - **Robustesa dels scripts**: `curl` del CPython i de l'ffmpeg ara amb **`-f`**
    (fallen si hi ha error HTTP, abans un 404 passava com a èxit); el
    `empaqueta_portable.sh` ja **no s'empassa** els errors de còpia.

### Arreglat (2026-11-01)
- **CI robust**: els 3 tests de `EscriuTtlTests` depenien de `sonic-annotator`
  (que vol Qt6/ICU/glib). Ara es fan **SKIP** (`skipUnless`) si no es pot
  executar, i els workflows **intenten** instal·lar-ne les llibreries
  (`libqt6core6 libqt6xml6 libqt6network6 libglib2.0-0`, best-effort). Així la
  ci no falla mai per aquest motiu. (El pipeline real usa l'host propi;
  el sonic-annotator és només la reserva.)
- **El nostre AppImage NO necessita `libfuse2`**: el runtime incrustat és el
  **modern estàtic** (`type2-runtime`, enllaçat amb musl + libfuse +
  squashfuse a dins; verificat amb `ldd`: «no és un executable dinàmic»).
  Només cal el suport **FUSE del nucli** (estàndard). L'avís clàssic
  d'instal·lar `libfuse2` és per a AppImages amb el runtime **antic**.
  Docs corregits (README, `eines/notes_release.py`); i afegides al
  `LLICENCIES_TERCERS.md` les llicències del runtime (libfuse LGPL-2.1,
  squashfuse BSD-2, musl MIT).

### Afegit (2026-11-01)
- **Release automàtic de GitHub** en crear un tag `v*`
  (`.github/workflows/release.yml`): construeix l'AppImage i crea un
  **Release esborrany** amb títol `AUTO CHORDS v<versió>` i el cos **en
  català** (generat de la secció del CHANGELOG amb `eines/notes_release.py`),
  amb l'AppImage adjunta. El publiques tu. (El build manual
  `build-appimage.yml` segueix igual: només `workflow_dispatch`.)

### Canviat (2026-11-01)
- **`.gitignore` blindat** (sense esborrar res del disc): afegides regles
  preventives per a `temp/`, `.pytest_cache/`, `.ruff_cache/`,
  `.mypy_cache/`, `.venv*/`, `*.orig`, `*.rej` i `*.AppImage.zsync`.
  Cobertura verificada: **0 fitxers al disc que no estiguin ni seguits ni
  ignorats** (el git puja 4,9 MB; el `portable/`, `.venv/` i `.deps/`
  es queden al PC).

### Afegit (2026-11-01)
- **Preparat per compilar un AppImage (i a GitHub Actions)**:
  - **Icona d'aplicació** (no en teníem): `eines/crea_icona.py` la dibuixa amb
    Qt (quadrat fosc + forma d'ona de Lucide en blau, coherent amb el tema) a
    `icona/` en 8 mides.
  - **`eines/crea_appimage.sh`**: munta l'AppDir (AppRun + `.desktop` +
    `auto-chords.png` + el paquet portable) i construeix l'AppImage amb
    `appimagetool`. **Provat: funciona** (l'app arrenca des de l'AppImage i el
    codi és idèntic al del projecte) i fa **160 MB** (squashfs, comprimit
    dels 532).
  - **`.github/workflows/build-appimage.yml`** (manual, com al GEP): deps →
    icones → **compila l'host Vamp** → portable → verificació → tests →
    AppImage → `upload-artifact`. `runs-on: ubuntu-22.04` (marca la glibc
    mínima: aquí es compila `vamp_host_local`; la resta de binaris són antics:
    Python 2.17, PyQt5 2.17, numpy 2.14, ffmpeg estàtic).

### Canviat (2026-11-01)

### Afegit (2026-11-01)
- **Desfer/refer surten a la caixa d'informació**: en fer `Ctrl+Z`/`Ctrl+Y` es
  mostra **què** s'ha desfet/refer, descrit automàticament comparant els dos
  estats (p. ex. «⟲ DESFER: moure l'acord «Am» (5.00s → 4.00s)»,
  «reanomenar l'acord…», «afegir/eliminar un acord/secció»). Nou
  `Visor._descriu_canvi()` + senyal `infoMissatge`; el missatge es veu **4 s**
  i no el trepitja el ratolí. **4 tests nous** (`UndoInfoTests`).

### Arreglat (2026-11-01)
- **Senyal `playStateChanged` no connectat en carregar el visor**: la icona
  ▶/⏸ **no s'actualitzava** en donar a play (la connexió havia anat a parar
  per error a `_tap_tempo`). Ara `_carrega_visor` connecta `playStateChanged`
  **i** `infoMissatge` (i `_tap_tempo` queda net).✨

### Afegit (2026-11-01)
- **La caixa d'informació explica el «ratolí intel·ligent» del visor**: abans
  només mostrava el tooltip del *giny* (i el timeline és un sol giny), així
  que sobre el visor no deia res. Ara `TimelineView.info_zona()` retorna
  l'acció segons on és el ratolí: **regle** (loop/saltar), **ona** (cursor/
  pan/zoom), **cos d'un clip** (moure/editar/menú), **vores** (moure inici/
  final) — amb el nom de l'acord o secció. La info box ho mostra en passar-hi
  el ratolí. **3 tests nous** (`InfoBoxTests`, 169 en total).

### Canviat (2026-11-01)
- **ICONES PROFESSIONALS (Lucide, ISC) en comptes d'emoji**: l'app ja no
  sembla de joguina. Nou `app/icones.py` (carrega els SVG de `icones/`,
  els **recoloreix** via QtSvg) i `eines/baixa_icones.sh` (21 icones, 88 KB).
  Substituïts: 🎯→`target`, 📍→`map-pin`, 🧭→`compass`, 🥁→`metronome`,
  🔁→`repeat-2`, 🔇→`volume-x`, 🔍±→`zoom-in/out`, ▶→`play`, ⏸→`pause`,
  ⏹→`square`, −10s/+10s→`rewind`/`fast-forward`, A⟨/⟩B→`arrow-*-to-line`,
  Tot→`maximize`, 🎵/🎼→`music`/`piano`. `×2`/`÷2` eixamplats perquè no es
  talli el text. Amplada mínima 1240. **166 tests.**

### Arreglat (2026-11-01)
- **El paquet portable ja no porta cap `.gitignore`** (era una còpia per
  accident: `rsync` no l'excloïa i, a més, `--exclude` *protegeix* els
  fitxers ja existents al destí i no els esborrava). `empaqueta_portable.sh`
  ara exclou `.gitignore`/`.git*` i, per si queden d'una build anterior, els
  treu explícitament. El paquet **no és un repo** i no necessita res de git.

### Canviat (2026-11-01)
- **Barres d'eines: 2 files amb `Analitza`/`Exporta` a la fila 1** (com a
  l'origen): **fila 1** = `Obre…` + temps/BPM/offset + **Analitza** +
  **Exporta** (1197 px); **fila 2** = **transport** (play/loop/zoom/mute/
  metrònom, 703 px). Amplada mínima de finestra **1210** perquè res no es
  talli (`Inclou estructura` és a `Analitza ▸ Inclou estructura`).

### Canviat (2026-11-01)
- **`Inclou estructura` surt de la barra d'eines** (era un `QCheckBox`) i passa
  a ser una **acció commutable al menú Analitza** (per defecte marcada). La
  **funció és la mateixa**; només canvia d'ubicació. La barra «Accions» queda
  amb `Analitza` + `Exporta` i comparteix fila amb el transport
  (**2 files**: opcions / accions+transport).

### Canviat (2026-11-01)
- **Barres d'eines: 3 files → 2**. La barra «Accions» (`Inclou estructura` +
  `Analitza` + `Exporta`) i la de **Transport** ara **comparteixen fila**
  (314 + 703 = 1029 px, caben junts). Així: fila 1 = opcions, fila 2 =
  accions + transport, i **tot visible a ≥1040 px**.

### Arreglat (2026-11-01)
- **Barres d'eines en finestres estretes** (<1400 px): la barra 1 demanava
  **1462 px** i, com que `QToolBar` **no crea cap botó d'extensió** aquí, els
  botons de la dreta (**Analitza/Exporta**) quedaven **inaccessibles**.
  Solució: **barra «Accions» pròpia** (fila nova) per a `Inclou estructura` +
  `Analitza` + `Exporta` (sempre visibles), barra 1 compactada (sense
  «Temps:», «Lliure» en comptes de «Lliure (hh:mm:ss)») → **1021 px**, i
  **amplada mínima de finestra 1040**. Verificat: a 1040-1400 px tot hi cap.
- **La suite de tests ja no deixa tempdirs a `/tmp`**: intercepta
  `tempfile.mkdtemp` i els esborra tots a `tearDownModule` (abans s'acumulaven
  centenars per execució).

Tongada de **portabilitat** (5 fases) + retirada de Segmentino/aubio +
`Analitza`/`Exporta` ben separats. **166 tests.**

### Arreglat (2026-11-01)
- **`Analitza` ja NO genera les carpetes de wavs** (es feien DUES vegades:
  també a l'`Exporta`). Restaura el disseny acordat: les `wavs_acords/` i
  `wavs_estructura/` són **l'últim pas**, i es generen **només amb
  `Exporta`** (`pipeline.exporta_total`, que també fa els locators i la
  guia). `Analitza` (la classe `Feina`) ara només crea **`acords.csv`**,
  **`segments.csv`** i **`estructura_ABC.csv`**. Verificat: després
  d'analitzar només hi ha els 3 CSVs; després d'exportar hi ha els locators,
  la guia i les dues carpetes de wavs. **166 tests.**

### Afegit (2026-11-01)
- **Fase 5 de portabilitat — empaquetat**: `eines/empaqueta_portable.sh`
  munta `AUTO_CHORDS_PORTABLE/` (codi + plugins + host + Python portable +
  ffmpeg; exclou `.deps/`, `.venv/`, `.git/`, `temp/`, brossa).
  **Verificat en brut**: copiat a `/tmp` i executat des d'allà → els 166
  tests passen, l'app carrega, el pipeline complet funciona (acords,
  estructura, compàs 1 = 9,49 s, BPM) i l'import d'mp3 amb el ffmpeg del
  paquet. **Mida final ~526 MB.**

### Canviat (2026-11-01)

### Canviat (2026-11-01)
- **Fase 4 de portabilitat — àudio/requisits**: si no hi ha cap reproductor
  (`paplay`/`aplay`/`ffplay`), l'app **avisa clarament** (cal PipeWire o
  PulseAudio per escoltar) i **la resta funciona igual**; abans petava en
  engegar el play. Documentat a `DEVELOPING.md`.

### Afegit (2026-11-01)
- **Fase 3 de portabilitat — `ffmpeg` estàtic embegut**: `portable/bin/ffmpeg`
  (build estàtic de johnvansickle, 80 MB, corre al Q9400). `app/ffmpeg.py`
  **prefereix el local** i cau al del sistema. Només s'embega `ffmpeg`:
  **`ffprobe` no s'usa enlloc** (`ffmpeg.info()` no té cap crida) → estalvi de
  80 MB. Verificat: conversió d'mp3 → WAV PCM16 amb el ffmpeg portable.
  `eines/crea_portable.sh` actualitzat.

### Afegit (2026-11-01)
- **Fase 2 de portabilitat — CPython portable**: `python-build-standalone`
  3.12.15 (build **genèric x86_64**, sense AVX; el `_v2` demanaria SSE4.2)
  a `portable/python/` amb PyQt5 + numpy<2. `AUTO_CHORDS.sh` **prefereix el
  Python portable** (i cau al `.venv` o al sistema). Verificat: **els 166
  tests passen amb el Python portable** i l'app carrega. `portable/` és al
  `.gitignore` (es regenera). Trets `pyqtgraph` (no s'usava) i `pip`.

### Afegit (2026-11-01)
- **Fase 1 de portabilitat — host Vamp propi** (`eines/vamp_host.cpp` →
  `vamp_host_local`, 48 KB): substitueix `sonic-annotator` (que arrossegava
  ~70 llibreries: Qt6/ICU/glib/gnutls). Només depèn de libc/libstdc++ +
  libvamp-hostsdk + libsndfile. Compilat amb `-msse -msse2` (sense AVX).
  `eines/compila_vamp_host.sh`. Resultats idèntics al sonic-annotator per al
  Chordino/qm-tempotracker/qm-onsetdetector. `pipeline.usa_host()` +
  `executa_transform` (el sonic-annotator queda de reserva). Vegeu
  `docs/QM_VAMP.md` i `docs/PORTABILITAT.md`.

### Canviat (2026-11-01)
- **Retirats el Segmentino i l'aubio**: l'**estructura** la fa només el
  **`qm-segmenter`** (l'única cosa que hi havia al diàleg) i el **BPM** el
  fan el `tempo.py` / `qm-tempotracker` / **consens**. Motius: el Segmentino
  fallava amb el nostre host Vamp i l'aubio donava BPM erronis (139,7 pel
  101). El projecte passa a dependre de **2 conjunts de plugins**:
  `nnls-chroma` (Chordino) i `qm-vamp-plugins`. Combo de motor d'estructura
  tret del diàleg; opcions `aubio`/`segmentino` eliminades. **166 tests.**

## [0.4.0] — 2026-10-07

Segona tongada del dia: **coherència del play** (cache de mono, volum/mute en
viu, latència, no tallar la cua), **BPM** (prior de plateau per l'ambigüitat
d'octava + motors triables), **plugins Queen Mary compilats** (qm-tempotracker,
qm-barbeattracker, qm-segmenter, qm-keydetector), **compàs 1 automàtic** i
**qm-segmenter com a motor d'estructura per defecte**. 165 tests.

### Canviat (2026-11-01)
- **L'estructura ara la fa el `qm-segmenter` per defecte** (abans Segmentino).
  Es va triar perquè **detecta les repeticions** (`A … A … A`) de manera
  explícita; dona una estructura més fina (~13 trossos al tema de 101 vs 7
  del Segmentino). Es pot ajustar amb la **durada mínima** (amb 15 s dona 7)
  o tornar al Segmentino des del diàleg. `extract_segments` i el diàleg
  passen a tenir `qm` com a defecte; el combo el llista primer.

### Afegit (2026-11-01)
- **Motor de BPM triable i motor d'estructura** (parts 2 i 4/3 amb el
  Queen Mary), al diàleg d'opcions:
  - **BPM**: `nostre` (tempo.py, per defecte) · `qm` (qm-tempotracker) ·
    `aubio` (l'antic) · **`consens`** (nostre + qm; si coincideixen — mateix
    tempo o doble/meitat dins d'un 4 % — ho diu com a confiança alta; si no,
    guanya el nostre i avisa).
    `pipeline.detecta_bpm(..., motor=)` i `detecta_bpm_qm()`.
  - **Estructura**: `segmentino` (per defecte) o `qm` (**qm-segmenter**, que
    a més troba les repeticions A…A). Mateix format de sortida, així que
    `fer_abc` funciona igual. `extract_segments(..., motor=)`.
  Res de la barra 1 s'ha tret. **3 tests nous**.

### Afegit (anterior)
- **Compàs 1 automàtic** (part 1/3 de les millores amb el Queen Mary): botó
  **`🧭`** a la barra de temps (al costat del 📍) + acció **Analitza ▸
  «Detecta el compàs 1 automàticament»**. Usa `qm-onsetdetector` (l'inici
  real de la música) + `qm-barbeattracker` (downbeats) per posar l'offset
  sol. **Verificat**: el tema de 101 (9,5 s de silenci) → **9,49 s** exacte.
  El botó 📍 manual es manté. `pipeline.detecta_compas1()`. **3 tests nous**
  (`Compas1Tests`).

### Afegit (anterior)
- **`qm-vamp-plugins` (Queen Mary) compilats i integrats** (`qm-vamp-plugins-linux64-local/`):
  els plugins Vamp que fan servir **Audacity, Mixxx i Sonic Visualiser**
  (`qm-tempotracker`, `qm-barbeattracker`, `qm-keydetector`, `qm-segmenter`…).
  No són als repos d'Ubuntu, així que s'han **compilat del codi font** (GitHub
  `c4dm/qm-vamp-plugins` + `qm-dsp` + `vamp-plugin-sdk`) amb
  **`-msse -msse2`** (⚠️ **sense AVX**, verificat pel Q9400). Afegits a
  `pipeline.VAMP_DIRS`. Comparativa amb 11 temes reals a `docs/QM_VAMP.md`:
  pel **tempo** el `tempo.py` propi fa **5/5** i el qm **4/5** → es manté el
  nostre de principal; el qm queda com a motor alternatiu + **beats/bars**
  (els downbeats permetrien posar el **compàs 1 sol**).

### Afegit (anterior)
- **`eines/explica_bpm.py`**: genera un gràfic (PNG) que explica com es
  detecta el BPM (envolupant → autocorrelació → puntuació comb → prior), amb
  el cas real. Útil per documentar i per depurar casos difícils.

### Arreglat (2026-11-01)
- **BPM: ambigüitat d'octava/subdivisió** (casos reals). El biaix pla antic
  («+15 % a 90–180») **no** la resolia: amb corxera/8ens forts guanyava el
  doble/subdivisió (Otis Redding → 179,8 en comptes de **103,5**; Chemical
  Brothers → 66 en comptes de **132**). Nou **prior de plateau**
  (`tempo._prior`): pes **1,0 dins 85–150 BPM** i caiguda gaussiana en log₂
  (**σ=0,5**) fora. Paràmetres triats amb **11 temes reals**; verificat:
  101 · 138 · **70** · 117,8 · 107 · **103,5** (Otis) · **132** (Chemical) ·
  **87** (Jamiroquai) — tots correctes. El «rang preferit» del diàleg és
  aquest plateau. **4 tests nous** (`TempoOctavaTests`) amb clic-tracks
  sintètics que reprodueixen els casos.

### Arreglat (anterior)
- **Coherència del play (2/2)**:
  - **Latència baixa** del reproductor (`paplay --latency-msec=100`): el so
    arrenca abans i el **cursor quadra millor amb el que se sent**.
  - **No es talla la cua**: al final ja no s'atura pel rellotge de paret
    (`t >= durada`); s'espera l'**EOF del reproductor** (que va per darrere
    per la latència). Només es para si el rellotge se'n va >15 s (encallat).
  - **Avisa si el reproductor mor per error** (abans s'aturava en silenci).
  - **Volum/mute EN VIU**: el guany l'aplica el **fil d'alimentació** tros a
    tros (llegint `self.vol`/`self.mut`), així **canviar-los no reinicia** el
    reproductor ni fa cap punxada. `_mono_bytes()` ara és el mono pur (cacat
    un sol cop per fitxer). **5 tests nous**.
- **Coherència del play (1/2)**:
  - **`_mono_bytes()` cachejat**: convertir l'estereo a mono + copiar trigava
    **~450 ms** en temes llargs i es cridava a cada play/seek/reinici
    (congelava la GUI). Ara es guarda i només es recalcula si canvien
    mute/volum → de **468 ms a 0,03 ms**.
  - **S'atura el reproductor** abans d'operacions pesades: **aplicar els
    plugins** (`Analitza`, 🎯 `Detecta`) i **recarregar/redibuixar el visor**
    (`_carrega_visor`). Nou helper `_atura_si_sona(motiu)`. **4 tests nous**
    (`PlayCoherenciaTests`).

## [0.3.0] — 2026-10-07

Sessió gran: tap tempo, botó 📍, franja Editor, menús, paleta de botons,
**diàleg d'opcions d'autodetecció** (BPM/acords/estructura amb els paràmetres
reals dels plugins Vamp + post-processat), **import d'altres formats amb
ffmpeg** i botons **×2/÷2** del BPM. 148 tests.

### Afegit (2026-11-01)
- **Botons `×2` / `÷2` del BPM** a la barra de temps (al costat del camp):
  doblen o fan la meitat del BPM d'un clic, útil quan la detecció agafa el
  doble o la meitat. Rangs ampliats a **30–400** (abans 40–240) perquè hi
  càpiguen els dobles de temes ràpids; es propaga al regle + metrònom.
  **4 tests nous** (`BpmDoblaTests`).

### Afegit (2026-11-01)
- **Import d'altres formats d'àudio via ffmpeg** (`app/ffmpeg.py`): `Obre…`
  ara accepta **wav, mp3, aif/aiff, flac, m4a, ogg, opus, wma…** i, si el
  fitxer no és **WAV PCM 16 bits**, el **converteix automàticament** amb
  `ffmpeg -vn -c:a pcm_s16le` (manté mostreig i canals). El WAV de treball es
  deixa al costat de l'original com **`<nom>_convertit.wav`** i es reutilitza
  si ja és més nou. El títol indica «convertit de <original>». Sense
  dependències noves (ffmpeg ja és al sistema). **6 tests nous**
  (`FfmpegTests`), amb conversió real d'mp3/aiff/flac.

### Arreglat (2026-11-01)
- Les etiquetes del diàleg mostren el nom català + l'`id` petit
  (abans el `<small>` sortia literal).

### Afegit (2026-11-01)
- **Neteja posterior dels acords** (post-processat, `app/postproc.py`), amb
  controls nous a la pestanya **Acords** del dialeg:
  - **Treure el baix** (`A/E` → `A`), **Reduir a l'acord bàsic**
    (`Cmaj7` → `C`, `Em6` → `Em`, `Edim7` → `Edim`), **Fusionar iguals**,
    **Durada mínima** (treu acords massa curts) i **Encaixar a la graella**
    (snap al beat/compàs, amb les subdivisions triables).
  Funcions pures i testeables; s'apliquen al CSV després del Chordino.
  **7 tests nous** (`PostprocTests`).

### Canviat (2026-11-01)
- **Opcions del Chordino traduïdes al català** al diàleg d'autodetecció, amb
  una **ajuda** per a cada paràmetre (tooltip) i els valors traduïts
  («afinació global/local»). Completesa **verificada**: el Chordino té
  exactament aquests **6** paràmetres (cap més) i el Segmentino **cap**; els
  paràmetres d'aubio només són dels seus plugins (que no fem servir per BPM).

### Afegit (2026-11-01)
- **Diàleg d'opcions d'autodetecció** (fases 3+4 de `AUTODETECCIO_OPCIONS.md`):
  en clicar **`🎯 Detecta`** (obre a la pestanya **BPM**) o **`Analitza`**
  (obre a **Acords**) surt un diàleg amb 3 pestanyes:
  - **BPM**: rang de cerca (min/max) i rang preferit.
  - **Acords**: els **6 paràmetres del Chordino**, construïts
    **dinàmicament** des del descriptor `.n3` (checkbox pels 0/1, combo pels
    que tenen noms, spinbox pels numèrics).
  - **Estructura**: durada mínima de secció + fusionar trossos iguals
    (`pipeline.filtra_seccions`, post-processat del Segmentino).
  Botó **«Restaura per defecte»**; les opcions es **recorden**
  (`opcions_detecta.json`, gitignored). Nous `app/dialegs.py`,
  `pipeline.filtra_seccions`, `fer_abc(durada_min=, fusiona_iguals=)` i
  `detecta_bpm(bpm_min=, bpm_max=, preferit=)`. **10 tests nous**.

### Afegit (anterior)
- **Base d'opcions de l'autodetecció** (fases 1+2 de `docs/AUTODETECCIO_OPCIONS.md`):
  - `app/vamp_params.py`: llegeix els **paràmetres ajustables** dels plugins
    Vamp des dels seus descriptors **`.n3`** (id, títol, rang, pas, defecte i
    noms de valor). Chordino: 6 paràmetres; Segmentino: cap.
  - `app/pipeline.py`: `extract_chords(..., params=)` i `extract_segments(..., params=)`
    i `escriu_ttl()` → **reconstrueix el transform `.ttl`** amb tots els
    paràmetres i el passa amb **`sonic-annotator -t`** (en comptes de `-d`).
    ⚠️ Clau: `sonic-annotator -s` **no llista tots els paràmetres** (no hi surt
    `useHMM`), per això el TTL es reconstrueix i no es pedaça.
  - Verificat amb execució real: `useHMM=0, rollon=3` → **57 acords** vs
    **54** del defecte. **8 tests nous** (`VampParamsTests`, `EscriuTtlTests`).

### Canviat (2026-11-01)
- **Botó de reproducció**: `▶ Escolta` → **botó d'icona** que canvia sol
  (**`▶`** aturat / **`⏸`** sonant), com als DAWs, sense text. El visor emet
  `playStateChanged(bool)` i la barra de transport s'hi sincronitza.
- **Botons commutables amb estat visible**: la base de **tots** els botons
  passa a l'estil **«Obre…» (gris)**; els botons amb estat (**🔁 loop**, els
  de **mode**) s'encenen en **BLAU**, i el **🔇 mute** i el **🥁 metrònom**
  en **GROC** (`#ffd166`). L'estil de la finestra principal **no tenia cap
  regla `:checked`**, per això mai no es veien actius. `Analitza` es manté
  destacat en blanc (`#principal`).
  **5 tests nous** (`BotoOnOffTests`), inclòs un que comprova el color real
  del píxel entre apagat i encès.

### Arreglat (2026-11-01)
- **Selecció de les llistes**: clicar una fila d'acords o de seccions ara la
  deixa **ressaltada** (abans el carril sí que quedava seleccionat però la
  llista no). Causa: `ves_a()` → `_actualitza_temps()` repoblava les llistes
  amb `clear()` i en perdia la selecció. Ara `_omple_llista_ac` i
  `_actualitza_llista_abc` **preserven la fila actual** en repoblar, així que
  la selecció també sobreviu als canvis de BPM/offset/compàs. **3 tests nous**
  (`LlistaSeleccioTests`).

### Afegit (2026-11-01)
- **Botó `📍` a l'Offset**: llegeix la posició del **cursor vermell** i hi posa
  el **compàs 1** (offset) a l'instant, actualitzant els dos camps
  (segons i ≈ C.B) i la graella. És la versió *botó* de
  `Analitza ▸ Marca el compàs 1 aquí`. **1 test nou**
  (`OffsetBotoCursorTests`).

### Afegit (anterior)
- **TAP TEMPO** (botó `TAP` a la barra de temps + tecla **`T`**): per fixar
  el BPM marcant el pols mentre sona la cançó. Segueix el **patró estàndard
  dels DAWs** (investigat): guarda els instants dels últims taps, **mitjana
  dels intervals** → `60/∅`; **reset als 2 s** sense tocar (LMMS); i
  **descarta intervals fora de 30-300 BPM** (Max/Dobrian) per ignorar
  dobles-taps i gaps llargs. Propaga el BPM al **regle i al metrònom**
  **sense reengegar l'àudio** en curs. El botó mostra `TAP (n) BPM`.
  **5 tests nous** (`TapTempoTests`).

### Arreglat (2026-11-01)
- **Seleccionar des de les LLISTES no actualitzava la franja Editor**:
  `TimelineView.select_clip()` no emetia `clipSelected` (només ho feia
  `_seek_to`, el clic al propi clip). Ara `select_clip()` **sí que l'emet**
  (i `_seek_to` no el duplica) → **tots els camins** (llista, carril, menú)
  actualitzen l'Editor i les llistes. **1 test nou** (regressió).

### Afegit (2026-11-01)
- **Franja «EDITOR»** entre els carrils i les llistes (app/visor.py): mostra
  **en gran** l'element seleccionat (🎵 acord / 🎼 secció) i s'edita
  **directament allà**, **sense cap finestra emergent**. Camps: **Nom**
  (i **Família** per a secció), **Inici (s)** i **≈ C.B** (compàs.beat,
  sincronitzats) + botó **Aplica** (o Enter). S'actualitza en canviar la
  selecció (timeline o llistes) i reutilitza la normalització, l'undo i els
  invariants. **Els dobles-clics ja NO obren diàleg**: carril i llista
  **seleccionen i enfoquen l'Editor**. **7 tests nous**
  (`EditorFranjaTests`). Fix: `import QLineEdit` al visor.

### Afegit (anterior)
- **Menús `Edita` i `Selecciona` completats** (reusant la lògica existent):
  - **Edita**: Afegeix acord… · Afegeix secció… · Elimina element (`Del`) ·
    Duplica element (`Ctrl+D`) · Reanomena element (`F2`), a més de
    Desfer/Refer i Paràmetres.
  - **Selecciona**: Selecciona l'acord/secció del cursor · Marca loop A/B
    (`Ctrl+[` / `Ctrl+]`) · Neteja el loop · Activa/desactiva loop.
  - `timeline.set_loop(None, None)` ara **neteja** el loop (abans petava).
  - **5 tests nous** (`MenuEdicioTests`).
- **Verificat el doble-clic** d'edició als 4 llocs: **carrils** (acord i
  estructura) obren l'editor inline ✅; a les **llistes** el senyal
  `itemDoubleClicked` hi és connectat (`_edita_acord`/`_edita_seccio`) però
  no s'ha pogut comprovar en entorn headless (limitació de QTest sense
  ratolí). Les accions del menú cobreixen el cas.

### Canviat (2026-11-01)
- **Barra 1 reordenada segons el FLUX de treball**: ara és
  `Obre…` → opcions de temps (selector BPM·compàs/Lliure, BPM, 🎯 Detecta,
  Compàs, Offset, ≈ C.B, Inclou estructura) → `Analitza` → `Exporta`.
  Abans `Analitza` i `Exporta` eren en una barra a part que quedava ABANS
  de la de temps i trencava l'ordre natural. Tot en **una sola barra**.
  Docs (`ESQUEMA_UI.md/.html/.svg`) actualitzats.

### Documentat (2026-11-01)
- **`docs/ESQUEMA_UI.md` · `.html` · `.svg` actualitzats a la vista actual
  (v0.2.2)**: finestra única amb el **visor al centre**, **dues barres
  d'eines** (temps + transport), **dos camps d'offset** sincronitzats
  (segons · compàs.beat), **metrònom**, **count-in**, llistes sota l'ona i
  el dock **«Log · Informació»** (log 3/4 + ajuda «live» 1/4). Taules de
  noms, interaccions, mides i colors al dia.

### Afegit (2026-11-01)
- **Offset amb DOS camps sincronitzats**: `Offset` (segons) i `≈ C.B`
  (compàs.beat). El camp compàs.beat és **relatiu a la graella original
  (offset = 0)** -> el número que hi escrius és el que llegiries al regle
  amb offset 0. Exemple: a 101 BPM 4/4, `5.1` = 9,50 s. Escriure en un camp
  actualitza l'altre i la graella. En mode Lliure s'amaga amb la resta de
  paràmetres. **3 tests nous** (`OffsetDosCampsTests`).

### Arreglat (2026-11-01)
- **Les llistes d'acords/estructura no seguien l'offset**: mostraven
  l'etiqueta de compas calculada amb offset 0 (p. ex. `5.1 Am` per un acord
  a 9,5 s), mentre el regle ja el tenia en compte. Dues causes: `_fmt_compas`
  no hi aplicava l'offset, i `_actualitza_temps` no repoblava les llistes en
  canviar la graella. Ara les dues coses van be (i amb compassos negatius
  abans del compas 1). **1 test nou** (`OffsetLlistesTests`). Tambe s'ha
  tornat a importar `math` a `app/visor.py` (calia per `math.floor`).

## [0.2.2] — 2026-10-06 (tag `v0.2.2-checkpoint`)

### Afegit (2026-11-01)
- **Compte enrere (count-in) al silenci inicial**: abans de l'offset (el
  compàs 1) la graella ara és **negativa** en comptes de quedar-se clavada a
  `1.1`. Així, si el compàs 1 cau a 9,5 s, el silenci es llegeix
  `-3.1 … -2.2 … -1.3` (com un compte enrere). Passa a `fmt_pos` (regle) i
  `pos_compas` (export). I el **clic del metrònom també sona al count-in**
  (des de t=0 de la cançó, no només des de l'offset). **3 tests nous** (+1
  adaptat).

### Canviat (2026-11-01)
- **Detecció de BPM reescrita (`app/tempo.py`, numpy pur)**: l'antic mètode
  (beat tracker d'**aubio** + mediana dels intervals) fallava amb temes reals:
  amb prou feines encertava `01 101bpm pep live RE-ESTRUCTURA.wav` (9,5 s de
  silenci inicial; aubio hi veia **139,7** BPM quan és **101**). El nou mètode
  calcula l'**envolupant d'onsets** (flux espectral, 10 ms), en treu el
  silenci inicial, en fa l'**autocorrelació** i puntua cada BPM candidat amb
  una **«comb»** (suma als múltiples 1-4, lleu biaix a 90-180 BPM).
  **Validat**: `101 → 101,0` i `118 → 117,8`. `pipeline.detecta_bpm` ara
  delega a `tempo.detecta_bpm`; l'antic queda com a `detecta_bpm_aubio`.
  **3 tests nous** (`TempoTests`, amb WAV sintètica i silenci inicial).

## [0.2.1] — 2026-10-06 (tag `v0.2.1-checkpoint`)

### Canviat (2026-11-01)
- **Llistes i log tornen a l'espai buit sota l'ona**: al PAS 6 les llistes
  havien passat a un dock lateral i havien deixat el visor buit. Ara tornen
  **al visor, sota l'ona** (acords | estructura) i el **log de l'anàlisi** és
  **visible per defecte** a baix. Retirat el dock «Inspector» i la seva acció
  del menú. Es mantenen clic-per-saltar, doble-clic-per-editar i menú
  contextual de les llistes.

### Afegit (2026-11-01)
- **Offset real (compàs 1)**: el camp «Offset (s)» ara s'aplica **a tot
  arreu** amb la MATEIXA graella: el **regle/graella** del timeline
  (`fmt_pos`, `grid_levels`, `snap_time` i el pintat de `GridLayer`/
  `RulerLayer`), el **clic del metrònom** i l'**export** (`pos_compas` +
  `desa_abc_csv`/`fer_abc`, coherent amb `acords_a_live.py` que ja
  l'usava). Abans només l'usava l'export.
- **Analitza ▸ «Marca el compàs 1 aquí»**: posa l'offset a la **posició del
  cursor** i ho propaga (regle + clic + export). És el que fa que el
  metrònom quadri amb cançons reals.
- **Límit de BPM al metrònom**: sense clics per sobre de **400 BPM**
  (`metronom.BPM_MAX`) → evita bucles de milions de voltes amb un BPM
  exagerat.
- **5 tests nous** (`OffsetTests`): fmt_pos, snap_time, pos_compas,
  metrònom amb offset i límit de BPM.

### Arreglat (2026-11-01)
- **Els botons 🔇 (mute) i 🔁 (loop) de la barra de transport no feien res**:
  `commuta_mut()` i `commuta_loop()` llegien l'estat dels botons **propis del
  visor** (`b_mut`/`b_loop`), que la barra no toca -> el botó es marcava però
  el visor veia el seu desmarcat. Ara hi ha `set_mut(on)`/`set_loop(on)`
  (setters explícits) i els botons de la barra els criden amb el seu estat,
  sincronitzant els botons interns. `commuta_*` passen a ser un toggle.
  **3 tests nous** (`TransportBarTests`) que proven la barra.

## [0.2.0] — 2026-10-06 (tag `v0.2.0-checkpoint`)

### Afegit (2026-11-01)
- **Metrònom (PAS 3: interfície i estat gris)**:
  - Botó marcable **🥁** i un **QSlider 0-100** (per defecte **60**) a la barra
    de transport, al costat del mute, amb tooltips. Acció marcable
    **Visualitza ▸ Metrònom**, sincronitzada amb el botó.
  - **Només disponible en mode BPM · compàs**: en mode **Lliure** es
    desmarca i es desactiven (gris) botó, acció i slider, amb tooltip
    «Només disponible en mode BPM · compàs». En tornar a BPM es reactiven.
  - Si el mode passa a Lliure mentre sona amb el clic activat, **reengega
    sense clic** des de la posició (a `_actualitza_temps`).
  - El color de l'estat activat viu a `app/theme.py` (`METRO_ACTIU`), no al
    codi del visor.
  - 2 tests nous a la finestra.

### Canviat (2026-11-01)
- **Metrònom (PAS 2: integració a la reproducció)** — `app/visor.py`:
  - Estat `metro_on = False` i `metro_vol = 0.6`.
  - A `_engega_des_de()`, **després** d'aplicar volum/mute de la cançó, els
    clics es **mesclen al mateix buffer** que s'envia al reproductor (només
    des del punt de reproducció endavant → funciona des de qualsevol posició
    i amb el loop A/B). **El mute/volum de la cançó no afecta el clic.**
  - `commuta_metro()` i `_canvia_vol_metro(v)`, amb el **mateix patró** que
    `commuta_mut`/`_canvia_volum`: si sona, atura i reengega des de la
    posició actual. Volum amb clamp 0-1.
  - 5 tests nous (`MetroVisorTests`). Encara **sense widgets**.

### Canviat (2026-11-01)
- **Metrònom (PAS 1: generador)** — `app/metronom.py`, numpy pur sense Qt:
  - `genera_clic(sr, accent)`: clic de 25 ms (sinusoide, envolupant
    exponencial). Accent → 1500 Hz (temps 1 de cada compàs); normal → 1000 Hz.
  - `mescla_metronom(...)`: mescla els clics a la rodanxa int16 mono,
    **només** els que cauen dins (funciona des de qualsevol posició i amb
    loop A/B). Suma en **float32** i fa **clip a int16**. BPM ≤ 0 / no finit
    → no fa res; `bpb < 1` → es tracta com 1; `volum=0` → retorna l'àudio.
  - **Graella**: la MATEIXA que el regle (`beat = 60/bpm`, compàs cada `bpb`).
    El visor **no aplica cap offset** a la visualització → no se n'ha afegit
    (queda com a paràmetre opcional `offset=0.0`).
  - 6 tests nous (`MetronomTests`): posicions a 120 BPM 4/4, començar a mig
    compàs, BPM invàlid, clip, volum 0, `bpb<1`.

### Canviat (2026-11-01)
- **Reorganització de la GUI — PAS 6: llistes al tauler «Inspector».**
  - Les llistes d'acords i estructura viuen en un **tauler lateral dret
    plegable** (`QDockWidget` «Inspector»), **amagat per defecte**;
    s'obre amb **Visualitza ▸ Mostra l'inspector**. Mantenen clic-per-salta,
    doble-clic-per-editar i menú contextual.
  - El visor les exposa en un contenidor (`self.inspector`) que la finestra
    re-parenta al dock; si el visor s'executa sol, queden al lloc de sempre.
  - **Edició des del timeline**: amb el panell amagat, desfer/refer, Delete,
    Ctrl+D (duplica), menú contextual i renombrat inline **ja funcionen**
    (passos P2-T2/T3/T5). Únic pendent: *afegir* un clip nou només és al
    menú contextual de la llista (es pot afegir al timeline més endavant).
  - El **log propi del visor** s'amaga quan va incrustat (ja hi ha el tauler
    «Log» de la finestra).

### Canviat (anteriors)
- **Reorganització de la GUI — PAS 5: barra de transport única.**
  - Els botons de transport (play/stop, −10s/+10s, loop A/B, zoom 🔍−/🔍+/Tot
    i mute) viuen ara en una **QToolBar pròpia** de la finestra (2a fila),
    **fora del visor**.
  - **Reutilització**: els botons criden els **mètodes existents del visor**
    (`play_stop`, `stop_inici`, `ves_a`, `marca_A/B`, `commuta_loop`,
    `zoom`, `zoom_tot`, `commuta_mut`) — no s'ha reescrit cap lògica.
  - Quan el visor va **incrustat**, la seva fila de transport **s'amaga**
    (el visor segueix funcionant sol si s'executa standalone).
  - **Tooltips amb la drecera** (Espai = play/stop). Es mantenen les
    dreceres existents.
  - Nota: el botó 🔇 del visor (a la fila del lliscador) es manté; el de la
    barra de transport és el mateix estat.

### Canviat (anteriors)
- **Reorganització de la GUI — PAS 4: exportar a Fitxer.**
  - «Finalitza i publica» passa a **Fitxer ▸ Exporta… (Ctrl+E)** i un botó
    **«Exporta»** a la barra d'eines. Mateixa lògica de `exporta()`; **no
    canvia què exporta ni els noms de carpetes/fitxers**.
  - **Desactivat** fins que hi ha un resultat d'anàlisi (`b_export` només
    s'activa a `acabada(True, …)`).

### Canviat (anteriors)
- **Reorganització de la GUI — PAS 3: «Analitza» com a acció + log plegable.**
  - **Fora el QGroupBox «3 · Analitza i exporta»**.
  - El botó «Processa» passa a **«Analitza»** a la barra d'eines (i a
    **Analitza ▸ Analitza**, `F5`). Crida el mateix `executa()`.
  - El **progrés** va a un `QProgressBar` permanent a la **barra d'estat**.
  - El **log** passa a un **QDockWidget inferior plegable**, **tancat per
    defecte**, que s'obre sol si hi ha error. **Visualitza ▸ Mostra el log**.
  - **Estats dinàmics**: «Analitza» desactivat sense WAV i mentre hi ha una
    feina en curs (centralitzat a `_carrega_visor`).
  - 3 tests nous + 2 adaptats (els noms dels botons canvien a propòsit).

### Canviat (anteriors)
- **Reorganització de la GUI — PAS 2: el timeline és la finestra.**
  - **Fora el `QDockWidget`**: el visor passa a ser el **widget central**
    (via `QStackedWidget`: pàgina 0 = placeholder, pàgina 1 = visor).
  - **Obrir una WAV mostra l'ona i el timeline immediatament**, ABANS
    d'analitzar, amb les pistes Acords i Estructura **buides**. No cal
    reescriure el visor: el seu constructor ja acceptava `acords=None` /
    `abc=None` (pistes buides) i, si la carpeta té CSV, els carrega sols.
  - **Fora el QGroupBox «1 · Tria la wav»**: obrir WAV passa per
    **Fitxer ▸ Obre WAV… (Ctrl+O)** i un botó **«Obre…»** a la barra
    d'eines. El **nom del fitxer va al títol** de la finestra i la info
    (durada, canals, Hz) a la **barra d'estat**.
  - Sense WAV es manté el **placeholder** al centre.
  - Fora l'etiqueta «Flux: …» (ja no és un assistent) i l'acció
    «Mostra el visor» del menú Visualitza.
  - **Test adaptat** (`test_obre_wav_mostra_timeline_buit_abans_d_analitzar`):
    abans s'esperava placeholder sense CSV; ara s'espera visor amb pistes
    buides. Comportament canviat a propòsit pel pas 2.

### Canviat (anteriors)
- **Reorganització de la GUI (estil Audacity/DAW) — PAS 1**: el QGroupBox
  «2 · Temps i paràmetres» passa a ser una **barra d'eines fina d'una sola
  línia** (`QToolBar`, no movable) sota el menú: selector
  **BPM · compàs / Lliure**, camps de text **BPM**, **Compàs**, **Offset (s)**,
  botó **🎯 Detecta** i la casella **Inclou estructura**. Mateixos widgets i
  mateixa lògica (entrada de text amb coma decimal; els paràmetres
  s'amaguen en bloc en mode Lliure). La resta de la finestra no canvia.

### Pendent de polir (visor)
- Confusió visual entre clip **seleccionat** (vora groga) i **actiu**
  (fons més clar, segons el cursor).
- Usabilitat: multi-selecció, duplicar/eliminar clips, menú contextual,
  afegir clips amb click al buit (Fase D.1 del ROADMAP).

## [0.1.8] — 2026-10-06 (tag `v0.1.8-checkpoint`)

### Afegit (2026-11-01)
- **Menú contextual** (botó dret) sobre un clip del timeline amb
  **Duplica**, **Elimina** i **Reanomena**, reutilitzant les accions dels
  punts anteriors i el rename inline existent. Les tres accions surten
  **desactivades** si no hi ha cap clip seleccionat. El botó dret al buit
  segueix fent **pan** (no s'ha perdut).

### Canviat (2026-11-01)
- **Seleccionat vs actiu, clarament diferents**: abans el `SELECTION_COLOR`
  era el mateix groc que la guia de snap i el fons «actiu» era quasi blanc
  (es confonien). Ara:
  - **ACTIU** (el clip que sona) → **fons verd suau** (`#1f5c3d`) + vora verda;
  - **SELECCIONAT** (el clip clicat) → **vora cian brillant i gruixuda**
    (`#38bdf8`, 3 px).
  Són estats **independents** (un clip pot ser tots dos alhora).
- **Tots els colors del visor centralitzats a `app/theme.py`** (abans hi
  havia ~18 hex escampats per `app/timeline.py`). Aquest ja no en conté cap.

### Afegit (2026-11-01)
- **Ctrl+D duplica el clip seleccionat** (acord o secció), amb **undo** i
  respectant les invariants. On s'insereix: **just després de l'original,
  repartint la seva durada** (no es desplaça res):
  - **acord** → el duplicat va a mig camí entre l'original i el següent;
  - **secció** → l'original es parteix en dues meitats (ini–mig, mig–fi).
  Si no hi ha espai suficient, no fa res i ho diu al log. 2 tests nous.
- **Tecla Delete/Backspace** esborra el **clip seleccionat** (acord o
  secció) al visor. Passa pel sistema d'**undo** (`_undo_marca`/
  `_undo_commit`) i respecta la contigüitat (en treure una secció, el
  veí ocupa l'espai buit). Els items de QGraphicsView no reben tecles (no
  són focusables), per tant es gestiona al `TimelineView`. 2 tests nous.

### Verificat (2026-11-01)
- **Clic a un clip → cursor al seu inici** (acords i seccions): JA funcionava
  (es va arreglar en una versió anterior: el lambda del click capturava el
  valor vell d'`ini`/`t`). Afegit un **test de regressió**
  (`test_click_a_un_clip_mou_el_cursor`).

### Documentat (2026-11-01)
- **README**: «Estat actual» posat al dia (v0.1.8) i el bloc de configuració
  de `AUTO_CHORDS_TEMP` tret de dins de «Filosofia i lògica del flux»
  (trencava la secció «Semàntica del flux») → nova secció «Configuració».
- **DEVELOPING.md**: «Python 3.8+» → **3.10+** (coincideix amb
  `requires-python` del `pyproject.toml`).
- **requirements.txt**: treta la menció a `als2rpp.py` (ja no hi és).

### Netejat (2026-11-01)
- **Imports sense ús** trets (`pyflakes` no és al venv i instal·lar-lo seria
  una dependència nova → anàlisi amb l'AST de la stdlib): `visor.py`
  (`atexit`, `math`, `QObject`, `QThread`, `pyqtSignal`), `timeline.py`
  (`QObject`, `Tuple`), `main.py` (`QObject`, `QSpinBox`). Variables
  leftovers: `tsrc` i `idx`.
- **`AUTO_CHORDS.desktop`**: tenia un **byte NUL** al final (podia trencar
  alguns parsers) i una **ruta absoluta fixa** (`/home/peplx/...`). Ara usa
  `%k` (la ubicació del mateix `.desktop`) → **funciona des de qualsevol
  carpeta o usuari**. `launcher.sh` fa el seu propi `cd`.

### Canviat (2026-11-01)
- **Missatges d'error al log**: els handlers `except Exception` que només
  mostraven un `QMessageBox` (o que s'empassaven l'error en silenci) ara
  **també escriuen a `auto_chords.log`** amb el context. 14 punts a
  `app/visor.py` (12 de `QMessageBox` + la lectura de CSV malmès + el
  directori temporal). Els handlers benignes (procés ja mort, senyal ja
  desconnectat, fallback d'API Qt) es deixen silenciosos a propòsit.
  Comportament visible **sense canvis**.

### Arreglat (2026-11-01)
- **Els tests ja no es pengen en entorns sense pantalla (CI)**: els
  `QMessageBox` de `Visor.exporta()` i `Finestra.exporta()` són **modals** i
  bloquejaven per sempre (ningú no pot clicar «OK» sense pantalla). Als
  tests es neutralitzen. També `QT_QPA_PLATFORM=offscreen` a nivell de
  mòdul i `pipeline.run()` amb `timeout` (un subprocés encallat ja no
  penja). 2 tests nous (`PipelineRunTests`).

## [0.1.7] — 2026-10-05 (tag `v0.1.7-checkpoint`)

### Afegit (2026-11-01)
- **Plugin Vamp d'aubio** (`vamp-aubio-linux64-local/`): detecció de
  **tempo/BPM** i **pulsacions** (`vamp:vamp-aubio:aubiotempo:beats`),
  més onsets, pitch, notes, silencis i descriptors. Compilat localment
  **sense sudo** (`libaubio-dev` via `apt-get download`), flags
  `-msse -msse2` (sense AVX). Afegit a `VAMP_DIRS`.
  Guia de reproducció i precisió: `docs/AUBIO_TEMPO.md`.
- **Nou flux de temps** (`app/main.py`): en lloc del checkbox «tempo fix»,
  un **selector de 2 estats** — **BPM · compàs** / **Lliure (hh:mm:ss)**.
  En mode BPM hi ha un botó **🎯 Detecta** que crida `pipeline.detecta_bpm()`
  (aubio) i omple el camp (editable). En mode Lliure s'amaguen els camps
  de BPM.
- **Entrada de text manual**: fora les fletxes ▲▼ (`QDoubleSpinBox`/
  `QSpinBox` → `QLineEdit`). Accepta coma decimal (`101,5`).
- **`concatena.py`**: genera `CODI_concatenat.txt` (tot el codi font en un
  sol fitxer, amb índex; exclou `.venv/.git/.deps`, binaris, plugins i el
  C++ de tercers). L'artefacte generat queda a `.gitignore`.

### Canviat (2026-11-01)
- `pipeline.detecta_bpm(wav, log)`: BPM a partir de la **mediana** dels
  intervals entre pulsacions (aubio).

### Arreglat (2026-11-01)
- **Compàs de qualsevol mètrica**: `pos_compas` tenia `SB = 8` fix (només
  4/4) i contradeia `acords_a_live.py`. Ara usa `bpb` (`SB = bpb*2`) i
  funciona amb 3/4, 6/8, 5/4… El `bpb` es propaga a `desa_abc_csv`,
  `fer_abc` i tots els camins de crida.
- **Resolució temporal unificada dels CSV**: `acords.csv` guardava 9
  decimals i `estructura_ABC.csv` 2 (7 ordres de magnitud de diferència).
  Ara tots dos a **2 decimals = 10 ms** (constant `TEMPS_DEC`).
  Tests nous a `FormatCsvTests`.

### Netejat (2026-11-01)
- Fora el material innecessari per l'app actual (a la paperera; tot
  recuperable de git): **`tauri-ui/`** (experiment Tauri aparcat, 8,8 GB
  amb build + node_modules), `AUTO_CHORDS_TAURI.sh`,
  `nnls-chroma-osx-v1.1/` (plugin macOS), `als2rpp.py` (v1 obsoleta),
  `XXAUTO_CHORDS_dev.sh` (duplicat), `exemple_*`, `auto_chords.log`,
  `__pycache__/`.
- **Projecte: 9,3 GB → 508 MB (−95 %).**
- ⚠️ `codi_font_chordino/` es va restaurar: `instal·la_local.sh` el necessita.

## [0.1.6] — 2026-10-05 (tag `v0.1.6-checkpoint`)

### Afegit (2026-11-01)
- **Barra de menús** (`app/main.py`): Fitxer · Edita · Selecciona ·
  Visualitza · Analitza · Ajuda, amb les accions bàsiques cablejades
  (obre WAV, exporta, desfer/refer, zoom, loop A/B, ajuda).
- Captura d'**excepcions no gestionades** al log (`sys.excepthook`) i els
  logs del visor ara també van a `auto_chords.log`.

### Arreglat (2026-11-01)
- **CRÍTIC — el visor incrustat quedava sord**: `_carrega_visor` fa
  `_embedded = True` + `close()`, i el `closeEvent` **desconnectava tots
  els senyals del timeline** sense comprovar `_embedded`. Ara només
  desconnecta si el visor és una finestra autònoma. Això arreglava alhora
  l'undo/redo i la propagació de canvis.
- **Undo/Redo**: la captura de l'estat passava pel senyal de canvi i no
  arribava mai. Ara es fa **a l'inici del gest** (`editStarted` al mouse
  press dels clips) — model Audacity (`PushState` explícit). La base
  s'autoactualitza (`_undo_touch_base`); el reanomenament pel diàleg
  (`_edita_acord`/`_edita_seccio`) ara apila operació; i l'accés a la llista
  va protegit (un `.index()` sobre una tupla normalitzada podia **fer
  petar l'app**).
- **Imatges fantasma** en redimensionar: `prepareGeometryChange()` ha
  d'anar **abans** de canviar la geometria (8 llocs: setters de
  `ChordItem`/`SectionItem` i les capes). Afegit `FullViewportUpdate`.
- **Mètodes duplicats** `_elimina_acord_index` / `_elimina_seccio_index`
  eliminats (la 2a definició guanyava).

### Nota (2026-11-01)
- Undo/Redo treballa **només** sobre el model (les dades que van al CSV);
  mai regenera wavs.

## [0.1.5] — 2026-10-05 (tag `v0.1.5-checkpoint`)

### Afegit (2026-11-01)
- **Desfer/refer (undo/redo)** d'edició: moviment, redimensionat i canvi
  de nom, tant d'acords com d'estructures. Pila de **snapshots** del model
  (`acords`/`seccions`). Dreceres **Ctrl+Z** (desfer) i
  **Ctrl+Shift+Z** / **Ctrl+Y** (refer). Només en memòria de la sessió.
- `docs/ESQUEMA_UI.md` — document de referència de la UI (noms de zones,
  mides, interaccions).
- `docs/ESQUEMA_UI.html` — réplica visual fidel de la GUI (HTML+CSS).
- `docs/ESQUEMA_UI.svg` — versió vectorial de l'esquema.

### Canviat (2026-11-01)
- **Les wavs ja no es regeneren a cada edició.** `_desa_i_regenera()` i
  `_regenera_abc_des_de_totes_les_seccions()` ara escriuen **NOMÉS el CSV**.
  Les `wavs_acords/` i `wavs_estructura/` es generen **exclusivament** amb
  `exporta()` («Finalitza i publica»), quan tot està revisat i editat.
  Efecte: editar és **instantani** i l'undo/redo no toca mai les wavs.

### Nota de disseny (2026-11-01)
- Les wavs generades **no tenen cap paper** en la visualització ni l'edició:
  l'ona i la reproducció fan servir el **WAV original**; l'edició treballa
  sobre el **CSV**. Les wavs són el producte final d'exportació.

## [0.1.4] — 2026-10-05 (tag `v0.1.4-checkpoint`)

### Afegit (2026-11-01)
- **Follow del cursor**: durant la reproducció, si el cursor surt de la
  zona còmoda (0–85 % de la vista), la vista es desplaça per deixar-lo
  a ~15 % de l'esquerra (estil DAW). S'activa amb ▶ i s'atura amb ⏸.
- **Cursor hover** als clips d'acord i de secció: la «mà» sobre el cos,
  fletxes ↔ a les vores (paritat acords/estructura).

### Arreglat (2026-11-01)
- **Click sobre un clip desplaçat**: les connexions capturaven l'inici
  en crear el lambda (`lambda t0=float(ini)`) → després d'un resize, el
  click anava al **vell** inici. Ara es llegeix el valor **actual**
  de l'item (`it.ini` / `it.t`).
- **Cos de secció**: ara mou inici **i** fi (desplaça) com els acords;
  abans només movia l'inici (bug «només enrere»).
- **Propagació de contigüitat**: el fi d'un clip = inici del següent,
  recalculat sempre (2 bugs que col·lapsaven/separen clips).

## [0.1.3] — 2026-10-05 (tag `v0.1.3-wip`)

### Afegit / Canviat (2026-11-01)
- **Paritat acords/estructura**: les estructures passen a model «només
  inici» (el fi es deriva del veí); cos de secció desplaça inici+fi.
- **Snap més fi**: mai el compàs sencer — setzena (span ≤ 8 beats),
  corxera (≤ 32) o temps; mode lliure 0.02–1.0 s.
- Llindar de click 3 → 5 px; la guia de snap s'amaga al deixar anar.
- Regeneració només al release (no a cada frame).

## [0.1.2] — 2026-10-05 (tag `v0.1.2`)

### Afegit / Canviat (2026-11-01)
- **Coordenades unificades** al visor: clips, cursor, grid, regle, ona,
  guia i loop tots relatius a la vista (`_x_to_time` únic); escena =
  mida de la viewport. Abans clips/cursor eren absoluts i la resta
  relatius → es desalineaven amb zoom/scroll.
- **Pan** amb botó dret arrossegant; **roda = zoom** centrat al clip
  seleccionat (o al cursor).
- **Loop A/B** arrossegant sobre el regle (banda groga).
- Sincronització bidireccional llista ↔ timeline; Space = play/pausa.

## [0.1.1] — 2026-10-05 (tag `v0.1.1`)

### Afegit (2026-11-01)
- Visor DAW-like: **ona plena** (estil Audacity, envolupant min/max per
  tram visible) + **GridLayer** (compàs/beat/subdivisió) + regle a dalt.
- **2 carrils sobreposats** semitransparents (estructura + acords).

## [0.1] — 2026-10-01 (tag `v0.1-punt-control`)

### Afegit (2026-11-01)
- Script únic `wav_a_wavs.py` (mateix motor que l'app, sense duplicar lògica).
- Entorn aïllat Ubuntu sense sudo: `requirements.txt` (`PyQt5`,
  `pyqtgraph`, `numpy<2` obligat pel Q9400) + `instal·la_local.sh`
  (venv + `.deps/` amb headers via `apt-get download`, sense instal·lar).
- `chordextract` compila en local (`.deps/`); via `sonic-annotator` intacta.
- `fer_abc` per famílies (`N1/N4→N`), fusió d'adjacents i resum de
  repeticions (ex. `ABCBACDACA, A×4 B×2 C×3 D×1`).

### Arreglat (2026-11-01)
- `acords_a_live.py`: csv amb tot `N` donava `IndexError`; ara error
  llegible (`cap acord detectat...`, sortida 1).

## [No publicat — visor fase A/B.1]

### Afegit (2026-11-01)
- Visor fase A (`app/visor.py`): ona + acords + estructura + escolta amb
  transports (play/pausa/stop, ±10 s, volum/mute, loop A-B, zoom, temps),
  botó «Analitza» (Chordino+Segmentino en fil) i ressalt del que sona.
  Reproducció amb `paplay` extern (QtMultimedia aparcat: segfault).
- Visor fase B.1: doble-clic a un acord → desa `acords.csv` i regenera
  `wavs_acords/` (i locators/guia) sense tornar a Chordino.
- `CHANGELOG.md`, `ROADMAP.md`, `pyproject.toml`.
