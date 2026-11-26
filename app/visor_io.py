"""Lectura de WAV i CSV del visor (F4).

Extret de `app/visor.py`: càrrega del PCM, clips d'acords i estructura ABC.
"""
import csv
import os
import wave

import numpy as np

from . import pipeline

N_BUCKETS = 2000  # pics precalculats: obrir 250 s és instantani

def llegeix_wav(ruta):
    with wave.open(ruta, "rb") as w:
        n, ch, sr, nframes = (w.getsampwidth(), w.getnchannels(),
                              w.getframerate(), w.getnframes())
        if n != 2:
            raise ValueError("només wav PCM 16 bits")
        raw = w.readframes(nframes)
    mono = np.frombuffer(raw, dtype=np.int16)
    if ch > 1:
        mono = mono.reshape(-1, ch).mean(axis=1).astype(np.int16)
    durada = len(mono) / sr
    # pics per bucket (ràpid amb numpy 1.26, sense AVX)
    idx = np.linspace(0, len(mono), N_BUCKETS + 1).astype(int)
    pics = np.empty(N_BUCKETS, dtype=np.float32)
    for i in range(N_BUCKETS):
        tram = mono[idx[i]:idx[i + 1]]
        pics[i] = np.abs(tram).max() / 32768.0 if len(tram) else 0.0
    temps = np.linspace(0, durada, N_BUCKETS)
    return {"sr": sr, "canals": ch, "durada": durada, "raw": raw,
            "mono": mono, "temps": temps, "pics": pics}


def nom_acord(it):
    """Nom d'un clip d'acord (`Clip(ini, fi, payload)`)."""
    if isinstance(it, pipeline.Clip):
        return it.nom
    if len(it) >= 3 and isinstance(it[1], (int, float)):
        p = it[2]
        return p[0] if isinstance(p, tuple) else p
    return it[1]


def _error_csv(ruta, linia, motiu):
    """Error clar i sense mutacions per a un CSV del model malmès."""
    return ValueError(
        f"{os.path.basename(ruta)}: línia {linia} malmesa ({motiu}). "
        "El projecte no es carrega i el fitxer no s'ha modificat.")


def llegeix_acords(ruta):
    # Model d'acords com a CLIPS `inici,fi,acord` (S3+S4). El `fi` de la columna
    # 2 és el de la cadena de fronteres (es re-deriva a la normalització); el
    # `payload` duu (nom, tsrc).
    #
    # Política ESTRICTA: cap línia malmesa no es descarta. Si n'hi ha una,
    # es rebutja el fitxer/projecte sencer amb un error clar.
    items = []
    with open(ruta, encoding="utf-8") as f:
        for n, fila in enumerate(csv.reader(f), 1):
            if not fila:
                raise _error_csv(ruta, n, "línia buida")
            if fila[0].startswith(("posici", "inici")):
                continue
            if len(fila) < 3:
                raise _error_csv(
                    ruta, n, "falten columnes (cal inici, fi i acord)")
            try:
                ini, fi = float(fila[0]), float(fila[1])
            except ValueError:
                raise _error_csv(
                    ruta, n, "inici/fi no numèrics") from None
            items.append(pipeline.Clip(
                ini, fi, (fila[2].strip(), fila[0])))
    return items


def llegeix_abc(ruta):
    """Llig `estructura_ABC.csv` com a tuples `(ini, fi, lletra, família)`.

    Política ESTRICTA: una línia **malmesa** (columna que falta o valor no
    numèric) rebutja el fitxer/projecte sencer; no se'n descarta cap. Una
    lletra o família buida sí que és vàlida i cau al valor per defecte del
    model («-» i, la família, la lletra) en comptes de quedar `None` — que
    després s'hauria escrit al CSV com «None».
    """
    items = []
    with open(ruta, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        camps = set(reader.fieldnames or ())
        if not {"inici_s", "fi_s"}.issubset(camps):
            raise _error_csv(
                ruta, 1, "falten les columnes inici_s/fi_s")
        for r in reader:
            try:
                ini = float(r["inici_s"])
                fi = float(r["fi_s"])
            except (TypeError, ValueError, KeyError):
                raise _error_csv(
                    ruta, reader.line_num,
                    "inici_s/fi_s absents o no numèrics") from None
            lletra = str(r.get("lletra") or "").strip() or pipeline.SENSE_SECCIO
            fam = str(r.get("família") or "").strip() or lletra
            items.append((ini, fi, lletra, fam))
    return items
