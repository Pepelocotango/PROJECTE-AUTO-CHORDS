# Mapa de temps: conceptes i regla de decisió

*Projecte Auto Chords · 27 de novembre de 2026 · Document de treball*

Objectiu: que l’app, a partir de l’ancla que marca l’usuari (el temps fort del compàs 1), sàpiga si una cançó és de BPM constant o variable i, en el segon cas, la divideixi en el mínim de trams possible sense que el BPM es desplace en excés. Aquest document defineix els conceptes i la regla de decisió, i els contrasta amb el codi actual (llegit, no executat).

## 1. Vocabulari

- **Ancla (t₀)**: el punt que marca l’usuari, el temps fort del compàs 1. És la veritat de la fase. Tot el que hi ha abans (anacrusi, silenci, intro lliure) és un clip a part que no entra en cap ajust. Amb l’ancla ja no cal detectar el downbeat, que és la part més fràgil de qualsevol detector, i només queda el BPM.
- **Línies de compàs**: els instants t₀, t₀ + 1 compàs, t₀ + 2 compassos… segons els beats observats. Són les úniques posicions on pot caure una frontera, perquè el contracte exigeix `N` enter.
- **Residu**: la distància entre una línia de compàs observada i la graella ideal del tram.
- **Jitter contra deriva**: el jitter és soroll del detector (residus que oscil·len al voltant de zero). La deriva és tempo real que canvia (residus que creixen o es corben). El sistema ha d’ignorar el primer i reaccionar a la segona.
- **Tolerància ε**: l’únic paràmetre que mana. És el residu màxim acceptat a qualsevol línia de compàs, per exemple 25 ms (el valor per defecte del diàleg actual).
- **Tram**: un interval amb BPM constant, fronteres en línies de compàs i `N` enter.

## 2. La idea central: «constant» és un cas particular

No cal decidir entre dos mons. El problema és:

> Trobar el **mínim nombre de trams K** tal que, dins de cada tram, cap línia de compàs s’allunye més de ε de la graella constant del tram.

- Si **K = 1**, la cançó és de BPM constant: un sol tram de t₀ al final.
- Si **K > 1**, és variable, i les fronteres ja surten col·locades.

La decisió és simplement el valor de K. No cal cap regla addicional del tipus «si això, constant; si allò, variable».

## 3. Tres tipus de «variable»

- **Canvis bruscos** (canvi de secció, entrada de bateria): K és petit i estable.
- **Rampes** (accelerando, ritardando, bateria en directe): no hi ha cap tram realment constant. Els trams aproximen una corba a trossos, i K depén directament d’ε.
- **Rubato real**: K explota. Si surten més d’un tram cada 3 o 4 compassos, convé avisar «aquest tema no es pot modelar amb pocs trams, marca’l com a rubato» en comptes de generar micro-trams.

El «mínim de trams sense que el BPM es desplace en excés» és, doncs, un compromís, i ε és el control. Seria útil veure K per a ε = 10, 15, 25, 40 i 60 ms sobre una cançó real, per calibrar-lo.

## 4. Regla de decisió (resum)

1. L’usuari marca t₀. El que hi ha abans és un clip a part.
2. Es deriven les línies de compàs a partir de t₀ comptant beats (cada `bpb` beats), no dels downbeats que proposa el detector.
3. Es prova K = 1: un sol tram de t₀ al final amb el BPM ajustat sobre tot el tros. Si l’error màxim i l’error a l’últim compàs són ≤ ε, la cançó és constant i s’acaba.
4. Si no, es busca el mínim K amb programació dinàmica, amb fronteres només a línies de compàs.
5. Si K és gran en relació amb els compassos (més d’un tram cada 3 o 4 compassos), es proposa rubato o revisió manual en lloc de micro-trams.

## 5. Estat actual al codi

- `beats_a_trams_adaptatiu` (a `tempo.py`) ja calcula K: programació dinàmica que minimitza el nombre de trams amb deriva ≤ ε mesurada a nivell de compàs.
- **El topall de longitud trenca el cas constant.** El tram màxim és de 24 compassos a la funció i 32 al diàleg. Una cançó perfectament constant de 100 compassos mai donaria K = 1. Per al cas constant, el màxim hauria de ser il·limitat.
- **Les línies de compàs surten dels downbeats de QM, no de l’ancla.** Si QM es confon (3/4 contra 4/4, o desfasat), la deriva mesurada no té sentit. Amb l’ancla es poden derivar de t₀ comptant beats.
- **El seguidor de beats pot amagar la deriva.** El paràmetre de rigidesa (`tightness`) de `_dp_beats` empeny cap a beats regulars i fa que tot semble més constant del que és. Per validar «constant» és més honest mirar els onsets, com ja fa `diagnostica_estabilitat`, que encara és provisional.
- **L’usuari tria el mode** (fixa, encaix, adaptatiu) al diàleg, en lloc de deixar que K ho decidisca.

## 6. Dos detalls que fan la diferència

1. **L’error s’acumula.** A 120 BPM, un error de 0,05 BPM són uns 0,2 ms per beat, uns 62 ms després de 300 beats (2 min 30 s). Per això el criteri de «constant» ha de mirar l’error a l’últim compàs (`e_final`), no només el màxim global, i s’ha d’avaluar amb el BPM ja quantitzat al que s’exportarà.
2. **ε ha d’estar per damunt del soroll del detector.** Si el tracker té ±20 ms de jitter i es posa ε = 10 ms, partirà el mapa a tot arreu. Es pot mesurar el sòl de soroll en un tram conegut com a constant i fixar ε a partir d’ell.

## 7. Propers passos possibles

- Escriure una funció pura que reba beats, ancla i ε i retorne els K trams, amb tests i sense tocar la GUI.
- Eliminar el topall de longitud en el cas K = 1.
- Provar la corba K(ε) amb cançons reals i calibrar ε segons el soroll del detector.
