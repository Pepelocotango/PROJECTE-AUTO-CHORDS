"""Mapa de tempo i marcadors del projecte (F1).

Extret de `app/pipeline.py`: lectura/escriptura de `mapa_tempo.csv` i
`marcadors.csv`. Depén de `pipeline_io` per a l'escriptura atòmica.
"""
import csv
import os

from . import mapa_tempo, tempo_map
from .pipeline_io import escriu_atomic

def _mapa_tempo_carpeta(carpeta):
    """Llig `mapa_tempo.csv` de `carpeta` (o `mapa_tempo/`) i retorna un
    `TempoMap` si té més d'un tram i no és constant, o `None`.
    """
    try:
        from app.tempo_map import TempoMap

        for d in (carpeta, os.path.join(carpeta, "mapa_tempo")):
            trams_map = mapa_tempo.llegeix_mapa_tempo(
                os.path.join(d, NOM_MAPA_TEMPO))
            if len(trams_map) > 1:
                tm = TempoMap(list(trams_map))
                if not tm.es_constant():
                    return tm
    except Exception:
        pass
    return None
NOM_MAPA_TEMPO = mapa_tempo.NOM_MAPA_TEMPO


# --- Marcadors (inici de compàs marcats a mà, en viu) -----------------------
NOM_MARCADORS = "marcadors.csv"


def desa_marcadors(carpeta, marques):
    """Desa els marcadors (una columna `t_s`) al projecte. Silenciós si falla."""
    if not carpeta:
        return None
    ruta = os.path.join(str(carpeta), NOM_MARCADORS)
    try:
        escriu_atomic(ruta, lambda f: _escriu_marcadors(f, marques))
    except OSError:
        return None
    return ruta


def _escriu_marcadors(f, marques):
    # `t_s,tipus,text`; `text` és opcional (l'exportació el conserva).
    w = csv.writer(f, lineterminator="\n")
    w.writerow(("t_s", "tipus", "text"))
    for item in marques or ():
        if isinstance(item, (tuple, list)):
            t = item[0]
            tipus = item[1] if len(item) > 1 else "seccio"
            text = item[2] if len(item) > 2 else ""
        else:
            t, tipus, text = item, "seccio", ""
        w.writerow((f"{float(t):.6f}", str(tipus or "seccio"),
                    str(text or "")))


TIPUS_MARCADOR = ("compas", "seccio", "marcador",
                  "inici_analisi", "final_analisi")
# Els projectes antics podien desar `inici`/`final` des de la quadratura.
# Es migren en llegir: només hi ha un tipus d'inici i un de final.
TIPUS_MARCADOR_ALIAS = {"inici": "inici_analisi", "final": "final_analisi"}


def _files_marcadors(carpeta):
    """Files vàlides de `marcadors.csv` (llistes de camps, sense capçalera)."""
    if not carpeta:
        return []
    ruta = os.path.join(str(carpeta), NOM_MARCADORS)
    out = []
    try:
        with open(ruta, encoding="utf-8", newline="") as f:
            for parts in csv.reader(f):
                if not parts or not parts[0].strip():
                    continue
                if parts[0].strip().lower().startswith("t_"):
                    continue
                try:
                    float(parts[0])
                except ValueError:
                    continue
                out.append(parts)
    except OSError:
        return []
    return out


def llegeix_marcadors(carpeta, durada=0.0):
    """Llig els marcadors com a llista de temps única (API antiga)."""
    from app import marcadors as _m
    regs = llegeix_registres_marcadors(carpeta, durada)
    return _m.normalitza_marcadors([m.t for m in regs],
                                   float(durada or 1e9))


def llegeix_marcadors_tipus(carpeta):
    """Llig el mapa temps→tipus (API antiga; el primer de cada temps)."""
    from app import marcadors as _m
    regs = llegeix_registres_marcadors(carpeta, 0.0)
    vius = set(_m.normalitza_marcadors([m.t for m in regs], 1e9))
    out = {}
    for m in regs:
        if m.t in vius:
            out.setdefault(m.t, m.tipus)
    return out


def llegeix_marcadors_text(carpeta):
    """Llig el mapa temps→text (API antiga; el primer de cada temps)."""
    from app import marcadors as _m
    regs = llegeix_registres_marcadors(carpeta, 0.0)
    vius = set(_m.normalitza_marcadors([m.t for m in regs], 1e9))
    out = {}
    for m in regs:
        if m.t in vius and m.text:
            out.setdefault(m.t, m.text)
    return out


def desa_tempo_map(carpeta, trams):
    """Desa el mapa unificat (`mapa_tempo.csv`) d'una carpeta de projecte."""
    os.makedirs(carpeta, exist_ok=True)
    mapa_tempo.desa_mapa_tempo(os.path.join(carpeta, NOM_MAPA_TEMPO), trams)


def llegeix_tempo_map(carpeta, bpm, num, den, durada, log=None):
    """Llig `mapa_tempo.csv`; si no hi ha model, un sol tros constant.

    Els projectes amb el model antic (`tempo.csv` + `compas.csv`) es rebutgen:
    no hi ha migració. El resultat són `TramMapa`, de manera que el visor pot
    distingir els clips normals dels rubatos.
    """
    def _constant():
        net, avisos = tempo_map.neteja_trams(
            [(0.0, float(durada or 0.0), bpm, num, den)], durada)
        if log:
            for avís in avisos:
                log(f"Mapa de tempo: {avís}")
        return [mapa_tempo.des_de_tupla(t) for t in net]

    if not carpeta:
        return _constant()
    ruta = os.path.join(carpeta, NOM_MAPA_TEMPO)
    if mapa_tempo.te_format_antic(carpeta) and not os.path.isfile(ruta):
        raise ValueError(
            f"El projecte té el model antic ({mapa_tempo.NOM_CSV_TEMPO_ANTIC}"
            f" + {mapa_tempo.NOM_CSV_COMPAS_ANTIC}); no suportat. Cal recrear "
            "el mapa amb el model actual.")
    trams_map = mapa_tempo.llegeix_mapa_tempo(ruta, log=log)
    if not trams_map:
        return _constant()
    net, avisos = mapa_tempo.normalitza_trams_map(
        trams_map, durada, log=log, fusiona=True,
        permet_ultim_fraccionari=True)
    if log:
        for avís in avisos:
            log(f"Mapa de tempo: {avís}")
    return net


# --- Model de marcadors amb ID (fase 2) -------------------------------------
CAPCALERA_MARCADORS_ID = ("id", "t_s", "tipus", "text")


def desa_registres_marcadors(carpeta, registres):
    """Desa el model de marcadors amb ID (`id,t_s,tipus,text`)."""
    if not carpeta:
        return None
    from app import marcadors as _m
    registres = _m.normalitza_registres(registres)
    ruta = os.path.join(str(carpeta), NOM_MARCADORS)

    def _escriu(f):
        w = csv.writer(f, lineterminator="\n")
        w.writerow(CAPCALERA_MARCADORS_ID)
        for m in registres:
            w.writerow((int(m.id), f"{float(m.t):.6f}", m.tipus, m.text))

    try:
        escriu_atomic(ruta, _escriu)
    except OSError:
        return None
    return ruta


def llegeix_registres_marcadors(carpeta, durada=0.0):
    """Llig marcadors amb ID; accepta també el CSV antic de 2/3 columnes.

    Els fitxers antics reben IDs deterministes en ordre de fitxer. Els tipus
    desconeguts cauen a `marcador`; les files fora de la durada es descarten.
    """
    if not carpeta:
        return []
    from app import marcadors as _m
    ruta = os.path.join(str(carpeta), NOM_MARCADORS)
    try:
        with open(ruta, encoding="utf-8", newline="") as f:
            files = list(csv.reader(f))
    except OSError:
        return []
    if not files:
        return []
    cap = [str(c).strip().lower() for c in files[0]]
    te_id = "id" in cap and "t_s" in cap
    if te_id:
        idx_id = cap.index("id")
        idx_t = cap.index("t_s")
        idx_tip = cap.index("tipus") if "tipus" in cap else None
        idx_txt = cap.index("text") if "text" in cap else None
        dades = files[1:]
    else:
        idx_id = None
        idx_t = 0
        idx_tip = 1
        idx_txt = 2
        # La capçalera antiga (`t_s,tipus,text`) també es descarta.
        dades = files[1:] if cap and cap[0].startswith("t_") else files
    durada = float(durada or 0.0)
    parcials = []
    usats = set()
    for parts in dades:
        if not parts or not str(parts[idx_t]).strip():
            continue
        try:
            t = float(parts[idx_t])
        except (ValueError, IndexError):
            continue
        if t < 0 or (durada > 0 and t > durada + 1e-6):
            continue
        tipus = (str(parts[idx_tip]).strip()
                 if idx_tip is not None and idx_tip < len(parts) else "seccio")
        tipus = TIPUS_MARCADOR_ALIAS.get(tipus, tipus)
        if tipus not in _m.TIPUS_VALIDS:
            tipus = "marcador"
        text = (str(parts[idx_txt]).strip()
                if idx_txt is not None and idx_txt < len(parts) else "")
        ident = None
        if idx_id is not None and idx_id < len(parts):
            try:
                ident = int(parts[idx_id])
            except (TypeError, ValueError):
                ident = None
        if ident is not None and ident > 0 and ident not in usats:
            usats.add(ident)
        else:
            ident = None
        parcials.append((ident, t, tipus, text))
    seguent = max(usats, default=0) + 1
    out = []
    for ident, t, tipus, text in parcials:
        if ident is None:
            while seguent in usats:
                seguent += 1
            ident = seguent
            usats.add(ident)
            seguent += 1
        try:
            out.append(_m.Marcador(ident, t, tipus, text))
        except ValueError:
            continue
    return _m.normalitza_registres(out)
