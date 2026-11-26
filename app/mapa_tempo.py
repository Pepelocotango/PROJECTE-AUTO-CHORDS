"""Model unificat del mapa de tempo/compàs (`mapa_tempo.csv`).

Este mòdul és la **capa de dades** del model:

    inici,fi,bpm,tipus,compassos,agrupacio,n

- `tipus`: `normal` o `rubato`. El rubato és **només un flag de notació**: el
  tram té els mateixos camps i la mateixa graella que un normal.
- `compassos`: un sol compàs ASCII (`4/4`, `6/8`); mai una seqüència.
- `agrupacio`: `3+3` (opcional) o buit per a l’agrupació automàtica.
- `n`: nombre de compassos (opcional; buit = encara no fixat).

El mòdul és pur respecte de Qt. La integració amb el projecte, el visor i
l'exportació es fa a `pipeline`/`visor`; ací es defineix el model i el fitxer.
"""

from dataclasses import dataclass, replace
import csv
import math
import os
import re
from decimal import Decimal, ROUND_HALF_UP

from app import bpm_unit, limits, tempo_recalc
from app import tempo_map


NOM_MAPA_TEMPO = "mapa_tempo.csv"
NOM_CSV_TEMPO_ANTIC = "tempo.csv"
NOM_CSV_COMPAS_ANTIC = "compas.csv"

#: Capçalera del fitxer (lector per noms; `beat_unit` és obligatòria).
CAPCALERA = ("inici", "fi", "bpm", "tipus", "compassos",
             "agrupacio", "n", "beat_unit")

#: Decimals de temps i BPM (els mateixos que el model anterior).
TEMPS_DEC = 6
BPM_DEC = 6


_RE_COMPAS = re.compile(r"^(\d{1,2})/(\d{1,2})$")


def _segments_compas(text):
    """Valida un **sol** compàs ASCII i en retorna els segments.

    El model nou no admet seqüències (`+`), repeticions (`*`) ni `0/0`: un
    rubato és idèntic a un normal i només canvia el flag `tipus`.
    """
    s = str(text or "").strip()
    m = _RE_COMPAS.match(s)
    if not m:
        raise ValueError(
            f"El compàs «{text}» no és vàlid: cal un sol compàs num/den "
            "(sense «+», «*» ni 0/0)")
    num, den = int(m.group(1)), int(m.group(2))
    if not limits.NUM_MIN <= num <= limits.NUM_MAX:
        raise ValueError(
            f"El numerador ha d'estar entre {limits.NUM_MIN} i "
            f"{limits.NUM_MAX}")
    if den not in limits.DENOMINADORS_ADMESOS:
        valors = ", ".join(str(x) for x in limits.DENOMINADORS_ADMESOS)
        raise ValueError(f"El denominador ha de ser {valors}")
    return ((num, den, 1),)


@dataclass(frozen=True)
class TramMapa:
    """Un tram del mapa de tempo/compàs.

    És compatible amb el model antic de 5 tuples: `iter()` i `[]` retornen
    `(ini, fi, bpm, num, den)`. `segments` també retorna una tupla de segments
    (sempre un de sol) per compatibilitat amb el codi antic.
    """

    ini: float
    fi: float
    bpm: float
    tipus: str = "normal"
    compassos: str = "4/4"
    agrupacio: str = ""
    n: float | None = None
    beat_unit: str | None = None

    def __post_init__(self):
        tipus = str(self.tipus or "").strip().lower()
        if tipus not in ("normal", "rubato"):
            raise ValueError(f"Tipus de tram no vàlid: {self.tipus!r}")
        object.__setattr__(self, "tipus", tipus)
        try:
            bpm = float(self.bpm)
        except (TypeError, ValueError) as e:
            raise ValueError(f"BPM de tram no vàlid: {self.bpm!r}") from e
        if not (limits.BPM_MIN <= bpm <= limits.BPM_MAX):
            raise ValueError(
                f"BPM de tram fora de la banda {limits.BPM_MIN:g}–"
                f"{limits.BPM_MAX:g}: {bpm:g}")
        object.__setattr__(self, "bpm", bpm)
        text = str(self.compassos or "").strip()
        segs = _segments_compas(text)
        object.__setattr__(self, "compassos", text)
        agr = tempo_map.valida_agrupacio(
            self.agrupacio, segs[0][0], segs[0][1])
        object.__setattr__(self, "agrupacio", agr)
        n = self.n
        if n is not None:
            try:
                n = float(n)
            except (TypeError, ValueError):
                n = None
            if n is not None and (not math.isfinite(n) or n <= 0):
                n = None
        object.__setattr__(self, "n", n)
        unitat = str(self.beat_unit or "").strip()
        if not unitat:
            unitat = bpm_unit.unitat_per_defecte(
                segs[0][0], segs[0][1], agr)
        elif unitat not in bpm_unit.UNITATS:
            raise ValueError(
                f"Unitat de beat no vàlida: {self.beat_unit!r}")
        object.__setattr__(self, "beat_unit", unitat)

    @property
    def segments(self):
        return _segments_compas(self.compassos)

    @property
    def den(self):
        return int(self.segments[0][1])

    @property
    def num(self):
        return int(self.segments[0][0])

    def __iter__(self):
        yield float(self.ini)
        yield float(self.fi)
        yield float(self.bpm)
        yield self.num
        yield self.den

    def __getitem__(self, idx):
        return tuple(self)[idx]

    def __len__(self):
        return 5

    def __eq__(self, other):
        """Compatible amb tuples antigues de 5/6/7/8 elements."""
        if isinstance(other, TramMapa):
            return (self.ini, self.fi, self.bpm, self.tipus, self.compassos,
                    self.agrupacio, self.n, self.beat_unit) == (
                other.ini, other.fi, other.bpm, other.tipus, other.compassos,
                other.agrupacio, other.n, other.beat_unit)
        if isinstance(other, (tuple, list)):
            vals = tuple(self)
            if len(other) <= 5:
                return vals == tuple(other)
            if len(other) == 6:
                return vals + (self.agrupacio,) == tuple(other)
            if len(other) == 7:
                if str(other[6]) in bpm_unit.UNITATS:
                    return (vals + (self.agrupacio, self.beat_unit)
                            == tuple(other))
                return (vals + (self.agrupacio, self.n)) == tuple(other)
            if len(other) >= 8:
                return (self.ini, self.fi, self.bpm, self.tipus,
                        self.compassos, self.agrupacio, self.n,
                        self.beat_unit) == tuple(other)
        return NotImplemented

    def __hash__(self):
        return hash((self.ini, self.fi, self.bpm, self.tipus,
                      self.compassos, self.agrupacio, self.n, self.beat_unit))

    @property
    def payload(self):
        return (self.bpm, self.num, self.den)

    @property
    def lliure(self):
        """Un rubato ja no va en segons: sempre és una graella mètrica."""
        return False

    @property
    def num_ef(self):
        return self.num

    @property
    def den_ef(self):
        return self.den

    @property
    def bpm_ef(self):
        return float(self.bpm)


def des_de_tupla(tram):
    """Converteix una tupla de **5 camps** o un objecte en `TramMapa`.

    El format acceptat és l'únic que usa el motor:
    `(ini, fi, bpm, num, den)`. Els tuples més llargs es rebutgen: les
    metadades del model (`tipus`, `agrupacio`, `n`, `beat_unit`) viatgen en
    `TramMapa` o en columnes de CSV, no en tuples.
    """
    if isinstance(tram, TramMapa):
        return tram
    if (not isinstance(tram, (tuple, list))
            and hasattr(tram, "ini") and hasattr(tram, "beat_unit")):
        return TramMapa(
            float(tram.ini), float(tram.fi), float(tram.bpm),
            getattr(tram, "tipus", "normal"),
            f"{int(tram.num)}/{int(tram.den)}",
            getattr(tram, "agrupacio", ""),
            getattr(tram, "n", None),
            getattr(tram, "beat_unit", None))
    if len(tram) != 5:
        raise ValueError(
            f"El tram ha de ser una tupla de 5 camps, no {len(tram)}")
    ini, fi, bpm, num, den = tram
    return TramMapa(float(ini), float(fi), float(bpm), "normal",
                    f"{int(num)}/{int(den)}", "", None, None)


def a_tuples(trams):
    """Vista de 5 tuples (per al codi que encara no coneix `TramMapa`)."""
    return [tuple(t) for t in trams]


def _unitat_en_nou_compas(tr, num, den, agrupacio=""):
    """Adapta/valida la unitat d'un tram que canvia de compàs.

    Una unitat derivada passa a la derivada del compàs nou; una unitat
    explícita només es conserva si encaixa. Si no encaixa, l'operació s'ha de
    rebutjar: no es pot deixar un compàs amb una unitat incompatible.
    """
    unit = getattr(tr, "beat_unit", None)
    if not unit:
        unit = bpm_unit.unitat_per_defecte(
            int(tr.num), int(tr.den), getattr(tr, "agrupacio", "") or "")
    derivada = bpm_unit.unitat_per_defecte(
        int(tr.num), int(tr.den), getattr(tr, "agrupacio", "") or "")
    if unit == derivada:
        return bpm_unit.unitat_per_defecte(int(num), int(den), agrupacio or "")
    if not bpm_unit.encaixa_en_compas(unit, int(num), int(den)):
        sugg = bpm_unit.unitat_per_defecte(int(num), int(den), agrupacio or "")
        raise ValueError(
            f"la unitat {unit} no encaixa amb {int(num)}/{int(den)}; "
            f"suggerida {sugg}")
    return unit


def recalcula_tram_c(trams, idx, durada, *, n=None, bpm=None,
                     num=None, den=None, camp="bpm",
                     permet_ultim_fraccionari=False, ref_base=None):
    """Edita un clip mantenint **sempre `N` enter** (§13.4).

    - Trams interiors: `n` exacte (enter) → `fi` derivada; el veí conserva el
      seu `N` enter i **recalcula el BPM** (regla A). Si el canvi és de BPM o
      `x/x`, el clip conserva les fronteres i `N` s'arrodoneix si cal.
    - Últim/únic: el final no es mou. Amb `camp="n"`, `n` és exacte i es
      recalcula el BPM. En la resta, `N` s'arrodoneix a l'enter més pròxim i el
      BPM es deriva per encaixar-hi, excepte si `permet_ultim_fraccionari=True`.
    - Si `ref_base=(bpm,num,den)` arriba, el veí dret s'ancora a eixa
      referència (el clip anterior al seleccionat), no al seu propi compàs.
    """
    net = [des_de_tupla(t) for t in (trams or ())]
    if not net:
        raise ValueError("El mapa de tempo és buit")
    i = int(idx)
    if not (0 <= i < len(net)):
        raise ValueError("El tram de tempo no existeix")
    tr = net[i]
    if tr.tipus == "rubato":
        # El rubato és un flag, però no ha de impedir l'edició.
        pass
    if n is not None:
        n = float(n)
        if n <= 0:
            raise ValueError("N ha de ser positiu")
    bpm = float(tr.bpm if bpm is None else bpm)
    num = int(tr.num if num is None else num)
    den = int(tr.den if den is None else den)
    bpm, num, den = tempo_map.valida_tempo(bpm, num, den)
    # El N es compta sobre la duració completa (fi − ini) a tots els clips.
    base = float(tr.ini)
    ultim = (i == len(net) - 1)

    if ultim:
        # El final de la WAV no es mou. N sempre és enter.
        dur_fix = float(tr.fi) - float(tr.ini)
        if dur_fix <= tempo_map.TOL:
            raise ValueError("El tram no té durada suficient")
        if camp == "n":
            n_final = float(n if n is not None else (
                tr.n if tr.n is not None else
                tempo_recalc.n_de_durada(dur_fix, bpm, num, den)))
            if n_final <= 0:
                raise ValueError("N ha de ser positiu")
            bpm_final = tempo_recalc.bpm_de_n(n_final, num, den, dur_fix)
        elif permet_ultim_fraccionari:
            # L'últim pot quedar amb N fraccionari (TAP / edicions GUI).
            n_final = max(1e-9, tempo_recalc.n_de_durada(
                dur_fix, bpm, num, den))
            bpm_final = bpm
        else:
            n_final = max(1, tempo_map._enter_mes_proper(
                tempo_recalc.n_de_durada(dur_fix, bpm, num, den)))
            bpm_final = tempo_recalc.bpm_de_n(n_final, num, den, dur_fix)
        if not (limits.BPM_MIN <= bpm_final <= limits.BPM_MAX):
            raise ValueError("El BPM resultant ix de la banda permesa")
        fi_final = float(tr.fi)
    else:
        if n is not None:
            n_final = float(n)
        elif tr.n is not None:
            n_final = max(1.0, float(tr.n))
        else:
            # N actual es deriva de la referència ANTIGA, no del BPM nou.
            n_final = max(1.0, float(tempo_map._enter_mes_proper(
                tempo_recalc.n_de_durada(
                    float(tr.fi) - base, tr.bpm, tr.num, tr.den))))
        n_final = float(max(1, tempo_map._enter_mes_proper(n_final)))
        try:
            dur_nou = tempo_recalc.durada_de_n(n_final, bpm, num, den)
        except ValueError as e:
            raise ValueError(str(e)) from e
        if dur_nou <= limits.TEMPS_MIN_CLIP:
            raise ValueError("El tram quedaria massa curt")
        fi_final = base + dur_nou
        if fi_final >= float(net[i + 1].fi) - tempo_map.TOL:
            raise ValueError("El tram no cap abans del següent")
        bpm_final = bpm
        n_final = float(n_final)

    nou_tr = TramMapa(
        float(tr.ini), float(fi_final), float(bpm_final), tr.tipus,
        f"{int(num)}/{int(den)}", tr.agrupacio, n_final, tr.beat_unit)
    out = list(net)
    out[i] = nou_tr

    if not ultim:
        seg = net[i + 1]
        n_seg = (float(seg.n) if seg.n is not None else
                 tempo_recalc.n_de_durada(
                     float(seg.fi) - float(seg.ini), seg.bpm,
                     seg.num, seg.den))
        if n_seg <= 0:
            raise ValueError("El tram següent no té cap compàs")
        n_seg = float(max(1, tempo_map._enter_mes_proper(n_seg)))
        dur_seg = float(seg.fi) - fi_final
        if dur_seg <= tempo_map.TOL:
            raise ValueError("El veí de la dreta quedaria sense durada")
        # L'últim veí conserva BPM/compàs i pot quedar amb N fraccionari
        # (§13.4), tant si ja era fraccionari com si abans era enter.
        if permet_ultim_fraccionari and i + 1 == len(net) - 1:
            bq_seg = float(seg.num) * 4.0 / float(seg.den)
            n_seg = float(dur_seg) * float(seg.bpm) / (bq_seg * 60.0)
            out[i + 1] = TramMapa(
                fi_final, float(seg.fi), float(seg.bpm), seg.tipus,
                seg.compassos, seg.agrupacio, n_seg, seg.beat_unit)
        else:
            if ref_base is not None:
                recalc = tempo_recalc.recalculca_vei_ref(
                    dur_seg, float(ref_base[0]), int(ref_base[1]),
                    int(ref_base[2]))
                if recalc is None:
                    raise ValueError(
                        "El veí de la dreta no cap amb cap combinació "
                        "vàlida a partir de la referència esquerra")
                num_seg = int(recalc["num"])
                den_seg = int(recalc["den"])
                n_seg = float(recalc["n"])
                bpm_seg = float(recalc["bpm"])
                agr_seg = (seg.agrupacio
                           if (num_seg, den_seg) ==
                           (int(seg.num), int(seg.den)) else "")
                compas_seg = f"{num_seg}/{den_seg}"
                unit_seg = _unitat_en_nou_compas(
                    seg, num_seg, den_seg, agr_seg)
            else:
                bq_seg = float(seg.num) * 4.0 / float(seg.den)
                bpm_seg = float(n_seg) * bq_seg * 60.0 / dur_seg
                num_seg, den_seg = int(seg.num), int(seg.den)
                agr_seg, compas_seg = seg.agrupacio, seg.compassos
                unit_seg = seg.beat_unit
            if not (limits.BPM_MIN <= bpm_seg <= limits.BPM_MAX):
                raise ValueError(
                    "El veí de la dreta quedaria fora de la banda de BPM")
            out[i + 1] = TramMapa(
                fi_final, float(seg.fi), bpm_seg, seg.tipus, compas_seg,
                agr_seg, n_seg, unit_seg)
    return out


def hereta_agrupacio(antics, nous):
    """Passa l'agrupació i el camp `n` dels trams antics als nous.

    Fa servir el solapament temporal. Tots els tipus es tracten igual: un
    rubato conserva la seua agrupació i `n` com qualsevol tram normal.
    """
    antics = [des_de_tupla(t) for t in (antics or ())]
    out = []
    for n in (nous or ()):
        if n.agrupacio:
            out.append(n)
            continue
        millor = None
        millor_solap = 0.0
        millor_n = None
        millor_n_solap = 0.0
        for a in antics:
            solap = max(0.0, min(n.fi, a.fi) - max(n.ini, a.ini))
            if a.agrupacio and solap > millor_solap + tempo_map.TOL:
                millor, millor_solap = a, solap
            if a.n is not None and solap > millor_n_solap + tempo_map.TOL:
                millor_n, millor_n_solap = a, solap
        if millor is not None:
            try:
                agr = tempo_map.valida_agrupacio(
                    millor.agrupacio, n.num, n.den)
            except ValueError:
                agr = ""
            if agr:
                n = replace(n, agrupacio=agr)
        if (n.n is None and millor_n is not None
                and abs(n.ini - millor_n.ini) <= tempo_map.TOL
                and abs(n.fi - millor_n.fi) <= tempo_map.TOL):
            n = replace(n, n=millor_n.n)
        out.append(n)
    return out


def reenganxa_metadades(antics, nous):
    """Reconstrueix `TramMapa` amb les metadades dels trams antics.

    Les funcions pures de `tempo_map` treballen amb 5 tuples i perden
    `tipus`/`agrupacio`/`n`. Este ajudant els torna a enganxar **sense derivar
    res**: només copia els camps de metadades del tram antic que corresponga
    (mateix inici, després contenidor o, finalment, el de més solapament).
    """
    antics = [des_de_tupla(t) for t in (antics or ())]
    out = []
    for nou in (nous or ()):
        ini, fi = float(nou[0]), float(nou[1])
        triat = next((a for a in antics
                      if abs(ini - float(a.ini)) <= tempo_map.TOL), None)
        if triat is None:
            contenidors = [a for a in antics
                           if float(a.ini) - tempo_map.TOL <= ini
                           and fi <= float(a.fi) + tempo_map.TOL]
            if contenidors:
                triat = min(contenidors,
                            key=lambda a: float(a.fi) - float(a.ini))
        if triat is None:
            millor = 0.0
            for a in antics:
                solap = max(0.0, min(fi, float(a.fi))
                            - max(ini, float(a.ini)))
                if solap > millor:
                    millor, triat = solap, a
        if triat is None and antics:
            triat = antics[0]
        tipus = getattr(triat, "tipus", "normal") if triat else "normal"
        agr = getattr(triat, "agrupacio", "") if triat else ""
        n = getattr(triat, "n", None) if triat else None
        beat_unit = getattr(triat, "beat_unit", None) if triat else None
        try:
            agr = tempo_map.valida_agrupacio(agr, int(nou[3]), int(nou[4]))
        except (ValueError, TypeError):
            agr = ""
        out.append(TramMapa(float(nou[0]), float(nou[1]), float(nou[2]),
                            tipus, f"{int(nou[3])}/{int(nou[4])}", agr, n,
                            beat_unit))
    return out


def _fusiona_amb_agrupacio(trams):
    """Fusiona veïns idèntics només si també coincidixen tipus i agrupació."""
    out = []
    for t in trams or ():
        if out:
            p = out[-1]
            if (p.tipus == t.tipus
                    and abs(p.bpm - t.bpm) <= tempo_map.TOL
                    and (p.num, p.den) == (t.num, t.den)
                    and p.agrupacio == t.agrupacio
                    and p.beat_unit == t.beat_unit):
                n = (p.n + t.n) if (p.n is not None and t.n is not None) else None
                out[-1] = replace(p, fi=t.fi, n=n)
                continue
        out.append(t)
    return out


def normalitza_trams_map(trams, durada, log=None, fusiona=False,
                         permet_ultim_fraccionari=False):
    """Normalitza el mapa preservant `tipus`, `agrupacio` i `n`.

    Tots els trams (normals i rubatos) passen pel **mateix camí**: ordre,
    cobertura i contigüitat de `tempo_map.neteja_trams`. Les metadades es
    reenganxen després per interval; el rubato no deriva BPM ni compassos.
    """
    trams_in = [des_de_tupla(t) for t in (trams or ())]
    if not trams_in:
        return [], []
    base, avisos = tempo_map.neteja_trams(
        [tuple(t) for t in trams_in], durada)
    net = reenganxa_metadades(trams_in, base)
    # Contracte §13.4: N enter a tots els clips. Si una duració deixa N
    # fraccionari, s'arrodoneix i es recalcula el BPM (amb avís).
    base5, ns, avisos_aj = tempo_map.ajusta_compassos_sencers(
        [tuple(t) for t in net], estricte=True,
        permet_ultim_fraccionari=permet_ultim_fraccionari)
    net = [replace(t, bpm=float(t5[2]),
                   compassos=f"{int(t5[3])}/{int(t5[4])}", n=float(n))
           for t, t5, n in zip(net, base5, ns)]
    avisos.extend(avisos_aj)
    if fusiona:
        net = _fusiona_amb_agrupacio(net)
    return net, avisos


def proposa_mapa_rang(trams, inici, fi, bpm, num, den, durada, *,
                     beat_unit=None, agrupacio="", tipus="normal",
                     tolerancia_frontera=1e-3):
    """Proposa un mapa d'un sol BPM per al rang d'anàlisi.

    Si el mapa és buit, proposa un sol clip de `0` a la WAV. Si ja hi ha mapa,
    només substituïx els clips que cauen dins del rang i **preserva els de
    fora**, però exigix que `inici` i `fi` coincidisquen amb fronteres
    existents (fail closed: no parteix clips en silenci).

    Retorna `(trams, avisos)` amb `TramMapa` normalitzats. No aplica res.
    """
    from app import tempo

    durada = float(durada or 0.0)
    inici = max(0.0, min(float(inici), durada))
    fi = max(0.0, min(float(fi), durada))
    if durada <= 0 or fi <= inici:
        raise ValueError("El rang d'anàlisi no és vàlid")
    if not (limits.BPM_MIN <= float(bpm) <= limits.BPM_MAX):
        raise ValueError("El BPM proposat no és vàlid")
    resum = tempo.proposa_mapa_bpm(fi - inici, bpm, num, den)
    if not resum:
        raise ValueError("No s'ha pogut calcular el mapa del rang")

    actuals = [des_de_tupla(t) for t in (trams or ())]
    if not actuals:
        proposta = [TramMapa(0.0, durada, float(bpm), tipus,
                             f"{int(num)}/{int(den)}", agrupacio, None,
                             beat_unit)]
        return normalitza_trams_map(
            proposta, durada, permet_ultim_fraccionari=True)

    tol = max(0.0, float(tolerancia_frontera))
    fronteres = [0.0, durada]
    for t in actuals:
        fronteres.extend((float(t.ini), float(t.fi)))

    def _encaixa(x):
        return min(fronteres, key=lambda b: abs(float(x) - float(b)))

    a = _encaixa(inici)
    b = _encaixa(fi)
    if abs(a - inici) > tol or abs(b - fi) > tol:
        raise ValueError(
            "Els marcadors d'anàlisi han de coincidir amb una frontera del "
            "mapa; mou-los a un canvi de tempo o aplica-ho a tot el mapa")
    if b - a < limits.TEMPS_MIN_CLIP:
        raise ValueError("El rang és massa curt per a un clip de tempo")

    conservats = [
        t for t in actuals
        if float(t.fi) <= a + tol or float(t.ini) >= b - tol]
    cos = TramMapa(a, b, float(bpm), tipus, f"{int(num)}/{int(den)}",
                   agrupacio, None, beat_unit)
    proposta = sorted(conservats + [cos], key=lambda t: (t.ini, t.fi))
    return normalitza_trams_map(
        proposta, durada, permet_ultim_fraccionari=True)


def _arrodoneix_bpm(bpm, decimals):
    """Arredonix un BPM positiu amb ROUND_HALF_UP (0,5 sempre cap amunt)."""
    decimals = max(0, int(decimals))
    quant = Decimal(1).scaleb(-decimals) if decimals else Decimal(1)
    return float(Decimal(str(float(bpm))).quantize(
        quant, rounding=ROUND_HALF_UP))


def quantitza_bpm(trams, durada, decimals=1):
    """Quantitza el BPM de **tots** els trams a `decimals` decimals.

    Conserva el nombre enter de compassos de cada clip i recalcula el seu fi;
    els inicis dels clips següents es desplacen en conseqüència. Els rubatos es
    quantitzen igual que els normals: només es conserva el flag `tipus` i la
    resta de metadades. L'últim tram acaba a `durada` i conserva el BPM
    quantitzat; pot quedar amb `N` fraccionari.
    """
    durada = float(durada or 0.0)
    decimals = max(0, int(decimals))
    net = [des_de_tupla(t) for t in (trams or ())]
    if not net:
        raise ValueError("El mapa de tempo/compàs és buit")
    out = []
    cursor = 0.0
    inici_loop = 0
    for tr in net[inici_loop:]:
        dur = max(0.0, float(tr.fi) - float(tr.ini))
        bq = float(tr.num) * 4.0 / float(tr.den)
        if bq <= 0:
            raise ValueError("Hi ha un compàs sense durada vàlida")
        n = max(1, tempo_map._enter_mes_proper(
            dur * float(tr.bpm) / (bq * 60.0)))
        bpm = _arrodoneix_bpm(float(tr.bpm), decimals)
        if bpm <= 0:
            raise ValueError("Hi ha un BPM no vàlid")
        fi = cursor + n * bq * 60.0 / bpm
        out.append(TramMapa(cursor, fi, bpm, tr.tipus,
                            f"{int(tr.num)}/{int(tr.den)}",
                            tr.agrupacio, tr.n, tr.beat_unit))
        cursor = fi
    if durada > 0:
        last = out[-1]
        if last.ini >= durada - 1e-6:
            raise ValueError(
                "La quantització deixa l'últim clip fora de la WAV; "
                "reduïx el nombre de compassos o el BPM.")
        # L'últim final és la WAV; conserva el BPM quantitzat i pot quedar
        # amb N fraccionari (només «Ajusta final WAV» força N enter).
        if abs(last.fi - durada) > 1e-9:
            out[-1] = TramMapa(last.ini, durada, last.bpm, last.tipus,
                               last.compassos, last.agrupacio, last.n,
                               last.beat_unit)
    base5, ns, _avisos = tempo_map.ajusta_compassos_sencers(
        [tuple(t) for t in out], permet_ultim_fraccionari=True)
    return [replace(t, bpm=float(t5[2]),
                    compassos=f"{int(t5[3])}/{int(t5[4])}", n=float(n))
            for t, t5, n in zip(out, base5, ns)]


def desa_mapa_tempo(ruta, trams):
    """Escriu `mapa_tempo.csv` de manera atòmica.

    Accepta `TramMapa` o tuples antigues `(ini, fi, bpm, num, den)`; en este
    segon cas s'escriuen com a `normal` amb el compàs `num/den`.
    """
    from app import pipeline       # import diferit: evita el cicle

    def _escriu(f):
        w = csv.writer(f)
        w.writerow(CAPCALERA)
        for t in trams or ():
            tm = des_de_tupla(t)
            w.writerow([
                f"{float(tm.ini):.{TEMPS_DEC}f}",
                f"{float(tm.fi):.{TEMPS_DEC}f}",
                f"{float(tm.bpm):.{BPM_DEC}f}",
                tm.tipus,
                tm.compassos,
                tm.agrupacio,
                "" if tm.n is None else f"{float(tm.n):.{BPM_DEC}f}",
                tm.beat_unit,
            ])

    pipeline.escriu_atomic(ruta, _escriu)
    return ruta


def llegeix_mapa_tempo(ruta, log=None):
    """Llig `mapa_tempo.csv` per **noms de columna** i retorna `TramMapa`.

    El format és el de `CAPCALERA`: `beat_unit` és obligatòria. Si falta la
    capçalera o una columna requerida, o un valor de `beat_unit` no és vàlid,
    es rebutja amb `ValueError` sense reparar en silenci. Un `beat_unit` buit
    sí que es deriva de l'agrupació/compàs i s'avisa pel `log`.
    """
    out = []
    if not ruta or not os.path.isfile(ruta):
        return out
    with open(ruta, encoding="utf-8") as f:
        files = list(csv.reader(f))
    if not files:
        return out
    cap = [str(c).strip().lower() for c in files[0]]
    for col in CAPCALERA:
        if col not in cap:
            raise ValueError(
                f"{NOM_MAPA_TEMPO}: falta la columna «{col}». El format "
                f"actual exigix: {', '.join(CAPCALERA)}")
    idx = {col: cap.index(col) for col in CAPCALERA}
    for n, fila in enumerate(files[1:], 2):
        if not fila or not any(str(c).strip() for c in fila):
            continue
        if len(fila) < len(cap):
            raise ValueError(
                f"{NOM_MAPA_TEMPO} fila {n}: falten columnes "
                f"({len(fila)} de {len(cap)})")
        def _camp(col):
            return str(fila[idx[col]]).strip()
        comp = _camp("compassos")
        if ("+" in comp or "*" in comp
                or comp.replace(" ", "") in ("0/0", "0")):
            raise ValueError(
                f"{NOM_MAPA_TEMPO} fila {n}: rubato antic amb seqüència "
                f"«{comp}»; este projecte no és compatible. Cal recrear "
                "el mapa amb rubato com a flag.")
        bu = _camp("beat_unit").lower()
        if bu and bu not in bpm_unit.UNITATS:
            raise ValueError(
                f"{NOM_MAPA_TEMPO} fila {n}: beat_unit «{bu}» desconegut; "
                f"vàlids: {', '.join(bpm_unit.UNITATS)}")
        try:
            tm = TramMapa(
                float(_camp("inici")), float(_camp("fi")),
                float(_camp("bpm")), _camp("tipus"), comp,
                _camp("agrupacio"),
                _camp("n") if _camp("n") else None,
                bu or None)
        except ValueError as e:
            raise ValueError(
                f"{NOM_MAPA_TEMPO} fila {n}: {e}") from e
        if not bu and log:
            log(f"{NOM_MAPA_TEMPO} fila {n}: beat_unit buit; "
                f"derivat a {tm.beat_unit}")
        out.append(tm)
    return out


def te_format_antic(carpeta):
    """Hi ha el model antic (`tempo.csv` + `compas.csv`) en una carpeta?"""
    if not carpeta:
        return False
    return (os.path.isfile(os.path.join(carpeta, NOM_CSV_TEMPO_ANTIC))
            or os.path.isfile(os.path.join(carpeta, NOM_CSV_COMPAS_ANTIC)))
