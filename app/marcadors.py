#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Marcadors humans de la cançó (inici de compàs, en viu).

Un **marcador** és només un instant marcat per l'operador mentre escolta
(tecla `M` o botó «Afegeix marcador»). No talla cap carril ni forma part del
mapa de tempo.

Els marcadors **normals** són anotacions independents: no viatgen amb les
fronteres de tempo ni amb les seccions, i no s'esborren quan una frontera
desapareix. Els marcadors **actius** `inici_analisi`, `final_analisi` i
`compas` (amb `x/x` i `beat_unit`) sí que participen en la detecció.

Este mòdul és **pur** (sense Qt ni fitxers): llista de temps ordenada, amb
alta, baixa i consulta. La persistència i el model viu són a `pipeline` i
`Visor`.
"""

import math
from dataclasses import dataclass, replace

#: Dos marcadors més a prop que això són el mateix colp (rebot de la tecla).
SEPARACIO_MIN = 0.05

#: Tipus admesos al projecte i al CSV de marcadors.
TIPUS_VALIDS = (
    "marcador", "compas", "seccio",
    "inici_analisi", "final_analisi",
)
TIPUS_ANALISI = ("inici_analisi", "final_analisi")
TIPUS_COMPAS = "compas"

#: Categoria funcional (per a carrils, filtres i exportació).
CATEGORIA_PER_TIPUS = {
    "inici_analisi": "analisi",
    "final_analisi": "analisi",
    "compas": "compas",
    "marcador": "anotacio",
    "seccio": "anotacio",
}
ORDRE_TIPUS = {
    "inici_analisi": 0,
    "final_analisi": 1,
    "compas": 2,
    "marcador": 3,
    "seccio": 4,
}


@dataclass(frozen=True)
class Marcador:
    """Un marcador amb identitat pròpia, com als DAWs.

    `t` és en segons (model audio-first de l'app). `text` és lliure per a
    `marcador`/`seccio` i canònic (`x/x|unitat`) per a `compas`.
    """

    id: int
    t: float
    tipus: str
    text: str = ""

    def __post_init__(self):
        try:
            ident = int(self.id)
        except (TypeError, ValueError):
            raise ValueError(f"id de marcador no vàlid: {self.id!r}") from None
        if ident <= 0:
            raise ValueError("l'id del marcador ha de ser positiu")
        object.__setattr__(self, "id", ident)
        try:
            t = float(self.t)
        except (TypeError, ValueError):
            raise ValueError(f"temps de marcador no vàlid: {self.t!r}") from None
        if not math.isfinite(t) or t < 0:
            raise ValueError(f"temps de marcador no vàlid: {self.t!r}")
        object.__setattr__(self, "t", round(t, 6))
        tipus = str(self.tipus or "").strip()
        if tipus not in TIPUS_VALIDS:
            raise ValueError(f"tipus de marcador no vàlid: {self.tipus!r}")
        object.__setattr__(self, "tipus", tipus)
        object.__setattr__(self, "text", str(self.text or "").strip())

    @property
    def categoria(self):
        return CATEGORIA_PER_TIPUS[self.tipus]


def _prepara_text(tipus, text):
    if tipus == TIPUS_COMPAS:
        comp = llegeix_compas(text)
        if comp is None:
            raise ValueError(f"text de compàs no vàlid: {text!r}")
        return formata_compas(*comp)
    return str(text or "").strip()


def normalitza_registres(registres):
    """Valida, ordena i comprova les unicitats del model amb ID.

    Regles:
    - `id` únic;
    - com a màxim un marcador per `(temps, tipus)`;
    - com a màxim un `inici_analisi` i un `final_analisi` globals.
    """
    out = []
    ids = set()
    claus = set()
    inici = final = None
    for m in registres or ():
        if not isinstance(m, Marcador):
            raise TypeError(f"cal un Marcador, no {type(m).__name__}")
        if m.id in ids:
            raise ValueError(f"id de marcador duplicat: {m.id}")
        ids.add(m.id)
        text = _prepara_text(m.tipus, m.text)
        m = replace(m, text=text)
        clau = (m.t, m.tipus)
        if clau in claus:
            raise ValueError(
                f"ja hi ha un marcador {m.tipus!r} a {m.t:.6f}s")
        claus.add(clau)
        if m.tipus == "inici_analisi":
            if inici is not None:
                raise ValueError("hi ha més d'un inici d'anàlisi")
            inici = m.id
        elif m.tipus == "final_analisi":
            if final is not None:
                raise ValueError("hi ha més d'un final d'anàlisi")
            final = m.id
        out.append(m)
    out.sort(key=lambda m: (m.t, ORDRE_TIPUS.get(m.tipus, 99), m.id))
    return out


def nou_id(registres):
    """Retorna el següent id lliure (max+1)."""
    ids = [int(getattr(m, "id", 0) or 0) for m in (registres or ())]
    return (max(ids) if ids else 0) + 1


def afegeix_registre(registres, t, tipus, text="", marcador_id=None,
                     reemplaca=False):
    """Afig un marcador amb ID; per defecte rebutja duplicats.

    `reemplaca=True` actualitza el marcador del mateix `(temps, tipus)` o,
    per a inici/final, el marcador únic global.
    """
    actuals = normalitza_registres(registres)
    tipus = str(tipus or "").strip()
    if tipus not in TIPUS_VALIDS:
        raise ValueError(f"tipus de marcador no vàlid: {tipus!r}")
    t = round(float(t), 6)
    if not math.isfinite(t) or t < 0:
        raise ValueError(f"temps de marcador no vàlid: {t!r}")
    text = _prepara_text(tipus, text)
    substituir = None
    for m in actuals:
        if m.t == t and m.tipus == tipus:
            substituir = m
            break
        if tipus in TIPUS_ANALISI and m.tipus == tipus:
            substituir = m
            break
    if substituir is not None:
        if not reemplaca:
            if substituir.t == t:
                raise ValueError(
                    f"ja hi ha un marcador {tipus!r} a {t:.6f}s")
            raise ValueError(f"ja hi ha un marcador {tipus!r}")
        actuals = [replace(m, t=t, text=text) if m.id == substituir.id else m
                   for m in actuals]
        return normalitza_registres(actuals)
    ident = nou_id(actuals) if marcador_id is None else int(marcador_id)
    if any(m.id == ident for m in actuals):
        raise ValueError(f"id de marcador duplicat: {ident}")
    actuals.append(Marcador(ident, t, tipus, text))
    return normalitza_registres(actuals)


def elimina_registre(registres, marcador_id):
    """Torna la llista sense el marcador de `marcador_id`."""
    ident = int(marcador_id)
    return [m for m in normalitza_registres(registres) if m.id != ident]


def mou_registre(registres, marcador_id, t):
    """Mou només el marcador indicat, conservant id, tipus i text."""
    actuals = normalitza_registres(registres)
    ident = int(marcador_id)
    trobat = None
    for m in actuals:
        if m.id == ident:
            trobat = m
            break
    if trobat is None:
        raise ValueError(f"no existeix el marcador {ident}")
    t = round(float(t), 6)
    if not math.isfinite(t) or t < 0:
        raise ValueError(f"temps de marcador no vàlid: {t!r}")
    if any(m.id != ident and m.t == t and m.tipus == trobat.tipus
           for m in actuals):
        raise ValueError(
            f"ja hi ha un marcador {trobat.tipus!r} a {t:.6f}s")
    nous = [replace(m, t=t) if m.id == ident else m for m in actuals]
    return normalitza_registres(nous)


def registres_a_tuples(registres):
    """Adapter per a exportadors que esperen `(t, tipus, text)`."""
    return [(m.t, m.tipus, m.text)
            for m in normalitza_registres(registres)]


def rang_analisi_registres(registres, durada=0.0):
    """`(inici, final)` a partir del model amb ID, o `None`."""
    registres = normalitza_registres(registres)
    inici = [m.t for m in registres if m.tipus == "inici_analisi"]
    final = [m.t for m in registres if m.tipus == "final_analisi"]
    if len(inici) != 1 or len(final) != 1:
        return None
    a, b = float(inici[0]), float(final[0])
    d = float(durada or 0.0)
    if d > 0:
        a = max(0.0, min(a, d))
        b = max(0.0, min(b, d))
    if b <= a:
        return None
    return (a, b)


def regions_compas_registres(registres, durada, t0=0.0, t1=None):
    """Regions de compàs a partir del model amb ID."""
    registres = normalitza_registres(registres)
    t0 = float(t0 or 0.0)
    t1 = float(durada if t1 is None else t1)
    punts = []
    for m in registres:
        if m.tipus != TIPUS_COMPAS:
            continue
        comp = llegeix_compas(m.text)
        if comp is None or m.t > t1 + 1e-6:
            continue
        punts.append((m.t, comp[0], comp[1], comp[2]))
    punts.sort(key=lambda x: x[0])
    out = []
    for i, (ini, num, den, unit) in enumerate(punts):
        fi = punts[i + 1][0] if i + 1 < len(punts) else t1
        ini = max(t0, float(ini))
        fi = min(t1, float(fi))
        if fi - ini > 1e-6:
            out.append((ini, fi, int(num), int(den), unit, ""))
    return out



def formata_compas(num, den, beat_unit):
    """Text canònic d'un marcador de compàs: ``4/4|negra``."""
    from . import bpm_unit
    return f"{int(num)}/{int(den)}|{bpm_unit.normalitza(beat_unit)}"


def llegeix_compas(text):
    """Retorna ``(num, den, beat_unit)`` o ``None`` si el text no és vàlid."""
    from . import bpm_unit
    txt = str(text or "").strip()
    if not txt:
        return None
    for sep in ("|", ";", "·", ","):
        if sep in txt:
            parts = [p.strip() for p in txt.split(sep, 1)]
            break
    else:
        return None
    if len(parts) != 2:
        return None
    try:
        num_s, den_s = parts[0].split("/", 1)
        num, den = int(num_s), int(den_s)
    except (TypeError, ValueError):
        return None
    unit = bpm_unit.normalitza(parts[1])
    if num <= 0 or den not in (2, 4, 8, 16):
        return None
    if not bpm_unit.encaixa_en_compas(unit, num, den):
        return None
    return num, den, unit


def regions_compas(marques, tipus, textos, durada, t0=0.0, t1=None):
    """Regions de compàs definides pels marcadors actius.

    Només els marcadors ``compas`` amb text vàlid participen. La regió dura
    des del marcador fins al següent marcador de compàs (o el final del rang).
    """
    t0 = float(t0 or 0.0)
    t1 = float(durada if t1 is None else t1)
    if t1 <= t0:
        return []
    punts = []
    for m in marques or ():
        k = round(float(m), 6)
        if tipus.get(k) != TIPUS_COMPAS:
            continue
        comp = llegeix_compas((textos or {}).get(k, ""))
        if comp is None:
            continue
        if float(m) <= t1 + 1e-6:
            punts.append((float(m), comp[0], comp[1], comp[2]))
    punts.sort(key=lambda x: x[0])
    out = []
    for i, (ini, num, den, unit) in enumerate(punts):
        fi = punts[i + 1][0] if i + 1 < len(punts) else t1
        ini = max(t0, float(ini))
        fi = min(t1, float(fi))
        if fi - ini > 1e-6:
            out.append((ini, fi, int(num), int(den), unit, ""))
    return out


def combina_regions_compas(marques_regions, clip_regions, t0, t1):
    """Combina regions de marcador (prioria) amb les regions dels clips.

    On hi ha marcador, mana el marcador. On no n'hi ha, s'usa el clip. Les
    fronteres dels marcadors sempre es conserven.
    """
    t0 = float(t0)
    t1 = float(t1)
    marks = sorted((r for r in (marques_regions or ()) if r[1] > r[0]),
                   key=lambda r: (r[0], r[1]))
    clips = list(clip_regions or ())
    if not marks:
        return clips

    def _clip_tros(a, b):
        out = []
        for cr in clips:
            ca = max(float(a), float(cr[0]))
            cb = min(float(b), float(cr[1]))
            if cb - ca > 1e-6:
                out.append((ca, cb, int(cr[2]), int(cr[3]),
                            cr[4], cr[5] if len(cr) > 5 else ""))
        return out

    out = []
    cursor = t0
    for i, mr in enumerate(marks):
        start = max(t0, float(mr[0]))
        end = min(t1, float(marks[i + 1][0]) if i + 1 < len(marks) else t1)
        if end <= start:
            continue
        if start > cursor + 1e-6:
            out.extend(_clip_tros(cursor, start))
        out.append((start, end, int(mr[2]), int(mr[3]), mr[4], ""))
        cursor = end
    if cursor < t1 - 1e-6:
        out.extend(_clip_tros(cursor, t1))
    out.sort(key=lambda r: (r[0], r[1]))
    net = []
    for r in out:
        if r[1] - r[0] <= 1e-6:
            continue
        if net and abs(net[-1][1] - r[0]) <= 1e-6 and (
                net[-1][2], net[-1][3], net[-1][4], net[-1][5]
        ) == (r[2], r[3], r[4], r[5]):
            net[-1] = (net[-1][0], r[1], r[2], r[3], r[4], r[5])
        else:
            net.append(r)
    return net


def normalitza_marcadors(marques, durada):
    """Llista ordenada, sense duplicats i dins de `[0, durada]`."""
    durada = float(durada or 0.0)
    out = []
    for m in marques or ():
        try:
            t = float(m)
        except (TypeError, ValueError):
            continue
        if 0.0 <= t <= durada:
            out.append(round(t, 6))
    out.sort()
    net = []
    for t in out:
        if not net or t - net[-1] >= SEPARACIO_MIN:
            net.append(t)
    return net


def afegeix(marques, t, durada, separacio_min=SEPARACIO_MIN):
    """Torna la llista amb `t` afegit (o la MATEIXA si no és vàlid o és rebot)."""
    durada = float(durada or 0.0)
    t = float(t)
    if not (0.0 <= t <= durada):
        return list(marques or ())
    actuals = normalitza_marcadors(marques, durada)
    if any(abs(t - m) < float(separacio_min) for m in actuals):
        return actuals
    return normalitza_marcadors(actuals + [t], durada)


def elimina(marques, idx):
    """Torna la llista sense el marcador `idx` (o la mateixa si no hi és)."""
    actuals = list(marques or ())
    if not (0 <= int(idx) < len(actuals)):
        return actuals
    return actuals[:int(idx)] + actuals[int(idx) + 1:]


def index_a(marques, t, tol=0.15):
    """Índex del marcador més pròxim a `t` (dins de `tol`), o `None`."""
    millor, dist = None, float(tol)
    for i, m in enumerate(marques or ()):
        d = abs(float(m) - float(t))
        if d <= dist:
            millor, dist = i, d
    return millor


def seguent(marques, t):
    """Primer marcador després de `t` (o `None`)."""
    for m in marques or ():
        if float(m) > float(t) + 1e-9:
            return float(m)
    return None


def anterior(marques, t):
    """Últim marcador abans de `t` (o `None`)."""
    out = None
    for m in marques or ():
        if float(m) < float(t) - 1e-9:
            out = float(m)
    return out


def rang_analisi(marques, tipus, durada=0.0):
    """Retorna `(inici_analisi, final_analisi)` o `None`.

    Els marcadors d'anàlisi són anotacions independents; esta funció només
    en calcula el rang. Si falten, estan duplicats o no són coherents, retorna
    `None` i el cridador ha de demanar a l'usuari que els defense. Només
    compten les metadades que corresponen a un marcador viu de `marques`.
    """
    if not isinstance(tipus, dict):
        return None
    vius = set()
    for m in (marques or ()):
        try:
            vius.add(round(float(m), 6))
        except (TypeError, ValueError):
            continue
    inici = []
    final = []
    for t, tp in tipus.items():
        if tp not in TIPUS_ANALISI:
            continue
        try:
            v = round(float(t), 6)
        except (TypeError, ValueError):
            continue
        if v not in vius:
            continue
        if tp == "inici_analisi":
            inici.append(v)
        else:
            final.append(v)
    if len(inici) != 1 or len(final) != 1:
        return None
    a, b = float(inici[0]), float(final[0])
    d = float(durada or 0.0)
    if d > 0:
        a = max(0.0, min(a, d))
        b = max(0.0, min(b, d))
    elif a < 0.0:
        return None
    if b <= a:
        return None
    return (a, b)


def es_tipus_valid(tipus):
    """Cert si el tipus de marcador és dels que entén el projecte."""
    return str(tipus or "").strip() in TIPUS_VALIDS
