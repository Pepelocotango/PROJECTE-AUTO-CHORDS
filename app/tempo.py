"""tempo.py — detecció de BPM i mapa de tempo (numpy pur, sense Qt).

Per què no aubio? El seu *beat tracker* s'enganxa de vegades a un pols erroni
(p. ex. una subdivisió) en trossos del tema. Aquí mesurem la **periodicitat
real** de la música a partir de l'**envolupant d'onsets** i una puntuació
«comb»: si un BPM explica bé el senyal, l'autocorrelació tindrà pics forts al
seu període I als seus múltiples (temps, compàs...).

Des del 2026-10-21 hi ha dos nivells:
  1. **BPM puntual** (`detecta_bpm`, `detecta_bpm_candidats`): autocorrelació
     normalitzada + prior + alternatives amb fiabilitat (com Logic).
  2. **Mapa de tempo** (`segueix_beats` + `beats_a_trams`): beat tracking per
     programació dinàmica (Ellis 2007) i un tram de BPM cada N compassos.
     És el que fa servir l'acció «Detecta el tempo per trams» i el que permet
     quadrar cançons amb BPM variable (cada bloc es mesura sol).

Provat amb:
  - "01 101bpm pep live RE-ESTRUCTURA.wav" (9,5 s de silenci inicial) → 101,0
  - "04 PEP LOGIC 118BMP.wav"                                        → 117,8
  - Otis "Dock of the Bay": 103,5 (sencer) / 104,5 (loop 1,98–11,25 s)
"""
import struct
import wave

from app import bpm_unit

import numpy as np

# Rang plausible de BPM i «zona còmoda» (plateau del prior).
BPM_MIN = 40.0
BPM_MAX = 200.0
# Zona on el prior val 1,0; fora cau suaument. Abans era un biaix pla del
# +15 % a 90-180, que NO resolia l'ambigüitat d'octava/subdivisió: en un tema
# de soul amb corxera forta (Otis Redding) guanyava 179,8 en comptes de 103,5.
BPM_PREFERIT = (85.0, 150.0)
PRIOR_SIGMA = 0.5     # amplada de la caiguda fora del plateau, en octaves
HOP_S = 0.01          # resolució temporal de l'envolupant (10 ms)
CONTEXT_ONSETS_S = 0.05  # context previ per tindre terra i refinar l'atac


def _comprova_pcm16(w):
    """Els detectors directes només accepten PCM16."""
    if int(w.getsampwidth()) != 2:
        raise ValueError(
            "El detector d'onsets només accepta WAV PCM16; convertix el "
            "fitxer abans d'analitzar-lo.")


def _valida_wav_pcm16(wav_path):
    """Comprova el contenidor abans que `wave` puga amagar l'error."""
    try:
        with wave.open(str(wav_path), "rb") as w:
            _comprova_pcm16(w)
    except ValueError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ValueError(
            "El detector d'onsets només accepta WAV PCM16; convertix el "
            "fitxer abans d'analitzar-lo.") from e


def _prior(bpm, preferit=BPM_PREFERIT):
    """Pes suau cap a la zona «còmoda» de tempo (plateau + caiguda log2).

    Dins `preferit` val 1,0; fora cau com una gaussiana en escala logarítmica
    (octaves). Això descarta el doble/subdivisió extrems sense imposar un pic
    (que trencaria temes lents genuïns, com el de 70 BPM).

    Valors triats amb 11 temes reals (rang 70-138 BPM + casos difícils):
    85-150 amb sigma 0,5 encerta tots els coneguts (101/138/70/117,8/107/
    103,5-Otis/132-Chemical) i només mou els genuïnament ambigus.
    """
    if not preferit:
        return 1.0
    lo, hi = preferit
    if lo <= bpm <= hi:
        return 1.0
    x = np.log2(lo / bpm) if bpm < lo else np.log2(bpm / hi)
    return float(np.exp(-0.5 * (x / PRIOR_SIGMA) ** 2))


def _llegeix_mono_abs(wav_path):
    """Senyal absolut a mono (màxim dels canals), per a gates de transitori."""
    with wave.open(str(wav_path), "rb") as w:
        _comprova_pcm16(w)
        sr = w.getframerate()
        ch = w.getnchannels()
        d = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    d = d.astype(np.float32)
    if ch > 1:
        d = np.max(np.abs(d.reshape(-1, ch)), axis=1)
    else:
        d = np.abs(d)
    return d, sr


def _envolupant_onsets(wav_path, inici=0.0, fi=None, retorna_offset=False):
    """Envolupant d'onsets (flux espectral simplificat) a passos de HOP_S.

    `inici`/`fi` (segons) permeten analitzar **només un tros** de la WAV: és
    el que fa servir la detecció de BPM dins d'un tram de tempo. Sense eixos
    arguments, analitza tota la WAV (comportament de sempre).

    Treu el silenci inicial (perquè no diluïsca la periodicitat). Retorna un
    array 1-D (centrat a 0) i el sample rate. Amb `retorna_offset=True`
    retorna també **on comença** l'envolupant (segons des de l'inici del
    fitxer): el beat tracking ho necessita per donar temps absoluts.
    """
    with wave.open(wav_path, "rb") as w:
        _comprova_pcm16(w)
        sr = w.getframerate()
        ch = w.getnchannels()
        nframes = w.getnframes()
        i0 = max(0, min(nframes, int(round(float(inici or 0.0) * sr))))
        i1 = nframes if fi is None else max(
            i0, min(nframes, int(round(float(fi) * sr))))
        w.setpos(i0)
        d = np.frombuffer(w.readframes(i1 - i0), dtype=np.int16)
    d = d.astype(np.float32)
    if ch > 1:
        d = np.max(np.abs(d.reshape(-1, ch)), axis=1)
    else:
        d = np.abs(d)
    if d.size == 0:
        if retorna_offset:
            return np.zeros(0, dtype=np.float32), sr, float(inici or 0.0)
        return np.zeros(0, dtype=np.float32), sr
    hop = max(1, int(sr * HOP_S))
    n = d.size // hop
    if n < 4:
        if retorna_offset:
            return np.zeros(0, dtype=np.float32), sr, float(inici or 0.0)
        return np.zeros(0, dtype=np.float32), sr
    fr = np.abs(d[:n * hop].reshape(n, hop))
    # flux positiu: quant creix l'energia entre fotogrames consecutius
    env = np.diff(fr, axis=1).clip(min=0).sum(axis=1)
    env = env - env.mean()
    # fora el silenci inicial (per sota del 15 % del màxim)
    t0 = float(inici or 0.0)
    if env.size:
        llindar = env.max() * 0.15
        idx = np.where(env > llindar)[0]
        if idx.size:
            env = env[idx[0]:]
            t0 += float(idx[0]) * HOP_S
    if retorna_offset:
        return env, sr, t0
    return env, sr


def _envolupant_onsets_energia(wav_path, inici=0.0, fi=None,
                                retorna_offset=False):
    """Envolupant de flux d'energia entre fotogrames (per a onsets).

    Complementa `_envolupant_onsets`: calcula l'energia de cada fotograma i
    en fa el flux positiu, de manera que detecta atacs que cauen just a
    l'inici d'un fotograma (els clics curts hi poden caure).
    """
    with wave.open(wav_path, "rb") as w:
        _comprova_pcm16(w)
        sr = w.getframerate()
        ch = w.getnchannels()
        nframes = w.getnframes()
        i0 = max(0, min(nframes, int(round(float(inici or 0.0) * sr))))
        i1 = nframes if fi is None else max(
            i0, min(nframes, int(round(float(fi) * sr))))
        w.setpos(i0)
        d = np.frombuffer(w.readframes(i1 - i0), dtype=np.int16)
    d = d.astype(np.float32)
    if ch > 1:
        d = np.max(np.abs(d.reshape(-1, ch)), axis=1)
    else:
        d = np.abs(d)
    if d.size == 0:
        if retorna_offset:
            return np.zeros(0, dtype=np.float32), sr, float(inici or 0.0)
        return np.zeros(0, dtype=np.float32), sr
    hop = max(1, int(sr * HOP_S))
    n = d.size // hop
    if n < 4:
        if retorna_offset:
            return np.zeros(0, dtype=np.float32), sr, float(inici or 0.0)
        return np.zeros(0, dtype=np.float32), sr
    energia = np.abs(d[:n * hop].reshape(n, hop)).sum(axis=1)
    env = np.diff(energia).clip(min=0)
    env = env - env.mean()
    t0 = float(inici or 0.0)
    if env.size:
        llindar = env.max() * 0.15
        idx = np.where(env > llindar)[0]
        if idx.size:
            env = env[idx[0]:]
            t0 += float(idx[0]) * HOP_S
    if retorna_offset:
        return env, sr, t0
    return env, sr


# --- refinament de l'inici d'un atac (domini temporal) ----------------------
# `detecta_onsets` troba el pic de l'ODF a passos de 10 ms: serveix per saber
# QUIN esdeveniment és, però no per situar-lo. Aquest pas el refina a la
# resolució de la mostra.
ATAC_FINESTRA_MS = 12.0  # envolupant de pic (causal); ≥ semiperíode d'un ~40 Hz
ATAC_REL = 0.10          # llindar d'inici: 10 % del pic (−20 dB)


def _llegeix_abs(wav_path, inici, fi):
    """Valor absolut del senyal (màxim entre canals, sense cancel·lacions).

    Retorna `(abs, sample_rate, t_inici_real)`. Només PCM de 16 bits, igual
    que la resta del mòdul.
    """
    with wave.open(wav_path, "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("només PCM de 16 bits")
        sr = w.getframerate()
        ch = w.getnchannels()
        n = w.getnframes()
        i0 = max(0, min(n, int(round(float(inici) * sr))))
        i1 = max(i0, min(n, int(round(float(fi) * sr))))
        w.setpos(i0)
        d = np.frombuffer(w.readframes(i1 - i0), dtype=np.int16)
    d = np.abs(d.astype(np.float32) / 32768.0)
    if ch > 1:
        d = d[:d.size // ch * ch].reshape(-1, ch).max(axis=1)
    return d, sr, i0 / float(sr)


def refina_inici_atac(wav_path, t_odf, enrere=0.05, avant=0.08,
                      finestra_ms=ATAC_FINESTRA_MS, rel=ATAC_REL):
    """Inici de l'atac (s) a partir del pic aproximat de l'ODF `t_odf`.

    1. Envolupant de pic causal (màxim de les últimes `finestra_ms` ms).
    2. Pic de l'envolupant dins de `[t_odf, t_odf + avant]`.
    3. Llindar = `rel` × pic (mínim 3× el terra de soroll previ).
    4. Retrocedeix des del pic fins que l'envolupant baixa del llindar o
       arriba a la vall d'un so anterior. Resolució: una mostra.

    Si no pot (format no suportat, senyal buit…) torna `t_odf` intacte.
    """
    try:
        a, sr, t_ini = _llegeix_abs(wav_path, max(0.0, t_odf - enrere),
                                    t_odf + avant + 0.01)
    except Exception:  # noqa: BLE001
        return float(t_odf)
    w = max(2, int(sr * float(finestra_ms) / 1000.0))
    if a.size < 2 * w:
        return float(t_odf)
    pad = np.concatenate([np.zeros(w - 1, dtype=a.dtype), a])
    env = np.lib.stride_tricks.sliding_window_view(pad, w).max(axis=1)
    lo = max(0, int(round((t_odf - t_ini - 0.005) * sr)))
    hi = min(env.size, int(round((t_odf - t_ini + avant) * sr)) + 1)
    if hi - lo < 2:
        return float(t_odf)
    ip = lo + int(np.argmax(env[lo:hi]))
    pic = float(env[ip])
    if pic <= 1e-4:
        return float(t_odf)
    terra = float(np.percentile(env[:ip + 1], 10))
    llindar = min(max(float(rel) * pic, 3.0 * terra), 0.5 * pic)
    # Retrocés: s'atura quan l'envolupant baixa del llindar (silenci previ) o,
    # si hi ha un so anterior més fort que el llindar, a la vall que el separa
    # de l'atac (l'envolupant torna a pujar >25 % per sobre del mínim).
    i, imin, vmin = ip, ip, float(env[ip])
    while i > 0:
        v = float(env[i - 1])
        if v <= llindar:
            break
        if v < vmin:
            vmin, imin = v, i - 1
        elif v > 1.25 * vmin:
            i = imin
            break
        i -= 1
    return round(t_ini + i / float(sr), 6)


def detecta_onsets(wav_path, log=None, sensibilitat=50.0, inici=0.0,
                   fi=None, min_sep=0.05, refina=False,
                   prominencia_db=None, transiente_db=None):
    """Detecta onsets (no beats) en una WAV o un rang.

    És una capa independent del BPM: només mira els pics de l'envolupant
    d'onsets. `sensibilitat` 0 = llindar alt (menys onsets), 100 = llindar
    baix (més onsets). `min_sep` és la separació mínima entre onsets en
    segons. Retorna temps absoluts en segons.
    """
    log = log or (lambda *a: None)
    _valida_wav_pcm16(wav_path)
    inici = float(inici)
    ctx = max(0.0, inici - CONTEXT_ONSETS_S)
    try:
        env, _sr, t0 = _envolupant_onsets_energia(
            wav_path, inici=ctx, fi=fi, retorna_offset=True)
    except ValueError:
        raise
    except Exception as e:  # noqa: BLE001
        log(f"onsets: no s'ha pogut llegir el senyal ({e})")
        return []
    x = np.maximum(np.asarray(env, dtype=float), 0.0)
    if x.size < 4 or float(x.max()) <= 0.0:
        return []
    try:
        sens = max(0.0, min(100.0, float(sensibilitat)))
    except (TypeError, ValueError):
        sens = 50.0
    # A més sensibilitat, més baix el llindar. El màxim és una referència
    # robusta per a loops curts amb pocs cops.
    frac = 0.70 - 0.50 * (sens / 100.0)
    llindar = max(float(np.percentile(x, 50)), frac * float(x.max()))
    candidats = []
    for i in range(x.size):
        if x[i] < llindar:
            continue
        esq = x[i - 1] if i > 0 else -1.0
        dre = x[i + 1] if i + 1 < x.size else -1.0
        if x[i] >= esq and x[i] > dre:
            candidats.append(i)
    if not candidats:
        return []
    if prominencia_db is not None:
        try:
            umbral_db = float(prominencia_db)
        except (TypeError, ValueError):
            umbral_db = None
        if umbral_db is not None:
            # Referència robusta: el flux alt (p90) no arriba al pic d'un
            # clic net; en soroll, el pic queda a pocs dB del p90.
            terra = max(float(np.percentile(x, 90)), 1e-9)
            candidats = [i for i in candidats
                         if 20.0 * np.log10(max(float(x[i]), 1e-9) / terra)
                         >= umbral_db]
    if not candidats:
        return []
    if transiente_db is not None:
        try:
            umbral_tr = float(transiente_db)
        except (TypeError, ValueError):
            umbral_tr = None
        if umbral_tr is not None:
            audio, sr = _llegeix_mono_abs(wav_path)
            b = max(1, int(round(0.020 * sr)))
            a = max(1, int(round(0.020 * sr)))
            filtrats = []
            for i in candidats:
                t = float(t0) + float(i) * HOP_S
                j = int(round(t * sr))
                pre = audio[max(0, j - b):j]
                post = audio[j:min(audio.size, j + a)]
                if pre.size == 0 or post.size == 0:
                    continue
                rp = float(np.sqrt(np.mean(pre * pre) + 1e-12))
                ra = float(np.sqrt(np.mean(post * post) + 1e-12))
                if 20.0 * np.log10(ra / rp) >= umbral_tr:
                    filtrats.append(i)
            candidats = filtrats
    if not candidats:
        return []
    # Fusiona pics massa pròxims conservant el més fort.
    radi = max(1, int(round(float(min_sep) / HOP_S)))
    triats = []
    for i in candidats:
        if triats and i - triats[-1] <= radi:
            if x[i] > x[triats[-1]]:
                triats[-1] = i
            continue
        triats.append(i)
    onsets = []
    for i in triats:
        t = round(float(t0) + float(i) * HOP_S, 6)
        if refina:
            t = refina_inici_atac(wav_path, t)
        # El refinament no pot traure un onset fora del rang: si l'atac
        # comença abans d'A, el loop no el conté.
        if inici - 1e-9 <= t and (fi is None or t < fi - 1e-9):
            onsets.append(t)
    log(f"onsets: {len(onsets)} pic(s), sensibilitat {sens:.0f}/100"
        f"{', atac refinat' if refina else ''}")
    return onsets


def proposa_onsets(wav_path, t, *, finestra=0.35, n=3,
                   sensibilitat=50.0, refina=True, log=None,
                   prominencia_db=None, transiente_db=None):
    """Proposa fins a ``n`` onsets ordenats per proximitat a ``t``.

    És la base de l'ancoratge guiat: l'usuari fa un clic aproximat i la app
    proposa els atacs més pròxims dins d'una finestra curta. No aplica res.
    """
    t = float(t)
    finestra = max(0.01, float(finestra))
    a = max(0.0, t - finestra)
    b = t + finestra
    onsets = detecta_onsets(
        wav_path, log=log, sensibilitat=sensibilitat,
        inici=a, fi=b, min_sep=0.05, refina=refina,
        prominencia_db=prominencia_db, transiente_db=transiente_db)
    return sorted(onsets, key=lambda x: abs(float(x) - t))[:max(1, int(n))]


def proposa_mapa_bpm(durada, bpm, num, den):
    """Resum d'un mapa d'un sol BPM per a un tram, sense aplicar-lo.

    Retorna el nombre de compassos, el més pròxim enter i el BPM que faria
    encaixar eixe enter. No modifica cap model.
    """
    durada = float(durada)
    bpm = float(bpm)
    num = int(num)
    den = int(den)
    if durada <= 0 or bpm <= 0 or num <= 0 or den <= 0:
        return None
    bq = num * 4.0 / den
    n = durada * bpm / (bq * 60.0)
    n_enter = max(1, int(round(n)))
    bpm_ajust = n_enter * bq * 60.0 / durada
    return {
        "durada": durada,
        "n": n,
        "n_enter": n_enter,
        "bpm": bpm,
        "bpm_ajust": bpm_ajust,
        "delta_bpm": bpm_ajust - bpm,
        "n_enter_valid": abs(n - n_enter) <= 0.01,
    }


def diagnostica_estabilitat(wav_path, a, b, *, bpm=None, log=None,
                            tolerancia_s=0.020, tol_inlier_s=0.050,
                            t_ancla=None):
    """Diagnòstic provisional d'un sol BPM sobre un rang.

    No aplica cap mapa: ajusta una graella constant als onsets detectats i
    retorna mètriques. Els llindars encara s'han de calibrar a la Fase 0.
    """
    a = float(a)
    b = float(b)
    if not (b > a):
        return {"estat": "NO_ESTABLE", "motiu": "rang buit",
                "bpm": None, "e_max": None, "e_final": None, "n": 0}
    onsets = detecta_onsets(
        wav_path, log=log, sensibilitat=50.0, inici=a, fi=b,
        min_sep=0.05, refina=False)
    if len(onsets) < 4:
        return {"estat": "NO_ESTABLE", "motiu": "pocs onsets",
                "bpm": None, "e_max": None, "e_final": None,
                "n": len(onsets)}
    if bpm is None:
        cand = detecta_bpm_candidats(
            wav_path, log=log, inici=a, fi=b, context_s=b - a)
        bpm = cand.get("bpm")
    try:
        bpm = float(bpm)
    except (TypeError, ValueError):
        bpm = None
    if not bpm or bpm <= 0:
        return {"estat": "NO_ESTABLE", "motiu": "sense BPM",
                "bpm": None, "e_max": None, "e_final": None,
                "n": len(onsets)}
    y = np.asarray(onsets, dtype=float)
    t0 = float(y[0])
    P = 60.0 / bpm
    good = np.ones(y.size, dtype=bool)
    for _ in range(12):
        k = np.rint((y - t0) / P)
        r = y - (t0 + k * P)
        nk = np.abs(r) <= float(tol_inlier_s)
        if nk.sum() < 4:
            break
        if np.array_equal(nk, good):
            good = nk
            break
        good = nk
        A = np.vstack([np.ones(int(good.sum())), k[good]]).T
        try:
            t0, P = np.linalg.lstsq(A, y[good], rcond=None)[0]
        except np.linalg.LinAlgError:
            break
        if P <= 0:
            break
    if P <= 0:
        return {"estat": "NO_ESTABLE", "motiu": "ajust invàlid",
                "bpm": None, "e_max": None, "e_final": None,
                "n": len(onsets)}
    k = np.rint((y - t0) / P)
    r = y - (t0 + k * P)
    dins = np.abs(r) <= float(tol_inlier_s)
    if not dins.any():
        e_max = e_final = None
    else:
        e_max = float(np.max(np.abs(r[dins])))
        e_final = float(abs(r[dins][-1]))
    bpm_fit = 60.0 / P
    ratio = float(dins.sum()) / float(y.size)
    estable = bool(e_max is not None and e_max <= float(tolerancia_s)
                   and ratio >= 0.5)
    gap = t_grid = None
    if t_ancla is not None:
        t_ancla = float(t_ancla)
        k = round((t_ancla - t0) / P)
        t_grid = float(t0 + k * P)
        gap = t_ancla - t_grid
    return {
        "estat": "ESTABLE" if estable else "ESTABLE AMB RESERVA",
        "motiu": "" if estable else "residus o cobertura insuficients",
        "bpm": bpm_fit,
        "e_max": e_max,
        "e_final": e_final,
        "n": len(onsets),
        "n_inliers": int(dins.sum()),
        "ratio": ratio,
        "t0": float(t0),
        "period": float(P),
        "gap": gap,
        "t_grid": t_grid,
    }


def proposa_bpm(wav_path, a, b, *, log=None, bpm_min=None, bpm_max=None,
                preferit=None, n=3):
    """Proposa candidats de BPM per al rang d'anàlisi (no aplica res)."""
    a = float(a)
    b = float(b)
    if not (b > a):
        return {"bpm": None, "candidats": [], "alternatives": []}
    return detecta_bpm_candidats(
        wav_path, log=log, bpm_min=bpm_min, bpm_max=bpm_max,
        preferit=preferit, inici=a, fi=b, n=max(1, int(n)),
        context_s=b - a)


def onsets_ab(wav_path, a, b, *, marge=0.03, sensibilitat=50.0,
              refina=False, min_sep=0.05, log=None, prominencia_db=None,
              transiente_db=None):
    """Onsets d'una finestra A–B amb marge explícit a l'inici.

    El detector base treballa estrictament dins ``[inici, fi)``. Esta funció
    inclou, a més, els onsets del marge anterior a ``a`` (per defecte 30 ms)
    que el refinament pot deixar just abans d'A. No és una propietat del
    detector base.
    """
    a = float(a)
    b = float(b)
    marge = max(0.0, float(marge))
    if not (b > a):
        return []
    return detecta_onsets(
        wav_path, log=log, sensibilitat=sensibilitat,
        inici=max(0.0, a - marge), fi=b, min_sep=min_sep, refina=refina,
        prominencia_db=prominencia_db, transiente_db=transiente_db)


def _autocorrelacio(env):
    """Autocorrelació **normalitzada per la superposició** (N−lag).

    `np.correlate` suma menys mostres a mesura que creix el lag: sense
    normalitzar, els tempos ràpids queden afavorits i les finestres curtes
    ballen molt (en l'intro d'Otis, 4 s donaven 69 BPM i 8 s donaven 52).
    Normalitzar-ho fa que la mateixa música done el mateix valor amb
    finestres de 4 a 9 s (verificat amb clics sintètics de 52–120 BPM).
    """
    n = int(env.size)
    if n < 8:
        return None
    ac = np.correlate(env, env, "full")[n - 1:]
    if ac[0] <= 0:
        return None
    return ac / np.maximum(1.0, n - np.arange(n, dtype=float))


def _punt_comb(ac, bpm, harmonics=(1, 2, 3, 4), hop_s=HOP_S):
    """Puntuació «comb» d'un BPM: pics de l'autocorrelació a 1..4× període.

    Els múltiples són els que fan que un tempo explique el compàs sencer i no
    només la subdivisió (una corxera forta no ha de guanyar el temps).
    """
    lag = (60.0 / float(bpm)) / hop_s
    if lag < 1.0 or lag >= ac.size:
        return 0.0
    sc = 0.0
    for m in harmonics:
        L = lag * m
        if L >= ac.size:
            break
        i = int(L)
        f = L - i
        v = ac[i] * (1.0 - f) + (ac[i + 1] if i + 1 < ac.size else ac[i]) * f
        sc += v / m
    return float(sc)


def _candidats_tempograma(env, bpm_min, bpm_max, hop_s=HOP_S, n=5):
    """Candidats de periodicitat per tempograma d'harmònics (DFT).

    Puntua l'energia de la DFT de l'envolupant a la freqüència del BPM i als
    harmònics 1–4, normalitzada pel fons local. Evita el biaix de la suma
    d'onsets (més punts de graella = més punts) i el biaix de lag 0 de la
    coautocorrelació.
    """
    x = np.asarray(env, dtype=float)
    n = int(x.size) if n is None else int(n)
    if x.size < 8:
        return []
    nfft = 8 * (1 << int(np.ceil(np.log2(max(8, x.size)))))
    X = np.abs(np.fft.rfft(x * np.hanning(x.size), nfft))
    fr = np.fft.rfftfreq(nfft, d=float(hop_s))
    if fr.size < 2:
        return []
    df = float(fr[1])
    ample = max(3, int(0.5 / df))
    ample += (ample + 1) % 2
    fons = np.convolve(X, np.ones(ample) / ample, mode="same") + 1e-12
    lo = max(30.0, float(bpm_min or BPM_MIN))
    hi = min(300.0, float(bpm_max or BPM_MAX))
    if hi <= lo:
        return []
    grid = np.arange(lo, hi + 1e-9, 0.05)
    puntuacio = np.zeros(grid.size, dtype=float)
    for i, b in enumerate(grid):
        f = float(b) / 60.0
        s = 0.0
        for m, pes in ((1, 1.0), (2, 0.5), (3, 1.0 / 3.0), (4, 0.25)):
            idx = int(round(f * m / df))
            if 1 <= idx < X.size:
                s += pes * X[idx] / fons[idx]
        puntuacio[i] = s
    ordre = np.argsort(puntuacio)[::-1]
    pics = []
    for i in ordre:
        b = float(grid[int(i)])
        if all(abs(b - u) / u > 0.02 for u in pics):
            pics.append(b)
        if len(pics) >= int(n):
            break
    return [(float(b), float(puntuacio[int(np.argmin(np.abs(grid - b)))]))
            for b in pics]


def _punt_fase_x(x, bpm, phase, hop_s=HOP_S):
    """Suma d'onsets en una graella de beats amb fase `phase` (frames)."""
    n = int(x.size)
    if n < 8:
        return 0.0
    P = (60.0 / float(bpm)) / float(hop_s)
    if P < 2.0:
        return 0.0
    phase = float(phase)
    if phase < 0.0 or phase >= P:
        phase = phase % P
    k = np.arange(0, max(0, int((n - 1 - phase) / P) + 1), dtype=float)
    idx = phase + k * P
    if idx.size == 0:
        return 0.0
    return float(np.interp(idx, np.arange(n, dtype=float), x,
                           left=0.0, right=0.0).sum())


def _millor_fase_x(x, bpm, pas_fase_s=0.01, hop_s=HOP_S):
    """Millor fase (en frames) per a un BPM, amb pas temporal configurable."""
    P = (60.0 / float(bpm)) / float(hop_s)
    if P < 2.0:
        return 0.0, 0.0
    pas = max(0.2, float(pas_fase_s) / float(hop_s))
    millor = -1.0
    fase_bona = 0.0
    for phase in np.arange(0.0, P, pas):
        sc = _punt_fase_x(x, bpm, phase, hop_s=hop_s)
        if sc > millor:
            millor = sc
            fase_bona = float(phase)
    return millor, fase_bona


def _refina_bpm_fase(env, bpm, hop_s=HOP_S, radi=0.75):
    """Refina un candidat amb cerca fina de BPM i fase.

    La cerca grossera de candidats treballa amb una graella de 0,1–0,25 BPM.
    Ací es corregix eixe biaix provant BPM i fase contra els onsets reals del
    cos. Retorna `(bpm, puntuacio)`.
    """
    x = np.maximum(np.asarray(env, dtype=float), 0.0)
    bpm = float(bpm)
    if bpm <= 0 or x.size < 8:
        return bpm, 0.0
    lo = max(1.0, bpm - float(radi))
    hi = bpm + float(radi)
    millor = (-1.0, bpm, 0.0)
    for b in np.arange(lo, hi + 1e-9, 0.1):
        sc, ph = _millor_fase_x(x, b, pas_fase_s=0.01, hop_s=hop_s)
        if sc > millor[0]:
            millor = (sc, float(b), ph)
    # Segona passada fina al voltant del millor BPM.
    b0 = millor[1]
    for b in np.arange(max(1.0, b0 - 0.1), b0 + 0.1 + 1e-9, 0.005):
        sc, ph = _millor_fase_x(x, b, pas_fase_s=0.005, hop_s=hop_s)
        if sc > millor[0]:
            millor = (sc, float(b), ph)
    return millor[1], millor[0]


def _hipotesis_bpm(env, bpm_min, bpm_max, preferit, n=5, extra=()):
    """Candidats amplis, amb família meitat/doble, sense decidir encara."""
    bpm_min = float(bpm_min or BPM_MIN)
    bpm_max = float(bpm_max or BPM_MAX)
    if bpm_max <= bpm_min:
        bpm_max = bpm_min + 1.0
    base = [float(b) for b in extra]
    for pref in (preferit, None):
        for b, _c in candidats_bpm(env, bpm_min, bpm_max, pref,
                                   n=max(3, int(n)), pas=0.1):
            base.append(float(b))
    hip = []
    for b in base:
        for factor in (1.0, 0.5, 2.0, 1/3, 3.0, 2/3, 1.5):
            v = b * factor
            if bpm_min - 1e-9 <= v <= bpm_max + 1e-9:
                if not any(abs(v - u) / u <= 0.02 for u in hip):
                    hip.append(v)
    return hip[:max(4, int(n) * 2)]


def _candidats_fase(env, bpm_min, bpm_max, preferit, n=3, hop_s=HOP_S,
                    context_s=None, context_bpm=None):
    """Candidats refinats per fase, amb confiança relativa."""
    tg = _candidats_tempograma(env, bpm_min, bpm_max, n=12)
    hip = _hipotesis_bpm(env, bpm_min, bpm_max, preferit,
                         n=max(3, n * 2), extra=[b for b, _s in tg])
    # Per a la decisió escalar només calen els dos millors; per a les
    # alternatives es refinen uns quants més.
    hip = hip[:max(6, int(n) + 1)]
    ac = _autocorrelacio(env)
    vals = []
    for b in hip:
        b2, sc = _refina_bpm_fase(env, b, hop_s=hop_s)
        if b2 <= 0 or sc <= 0:
            continue
        coarse = _punt_comb(ac, b2, hop_s=hop_s) if ac is not None else 0.0
        tscore = 0.0
        nom = b2
        for tb, ts in tg:
            if abs(b2 - tb) / tb <= 0.02 and ts > tscore:
                tscore = ts
                nom = tb
        vals.append((b2, sc, coarse, tscore, nom))
    if not vals:
        return []
    # El tempograma decidix l'octava; la fase nomes refina alternatives. La
    # suma de fase creix amb la densitat d'onsets i, si decidira l'octava,
    # afavoriria el doble (train7) o la meitat (train19).
    vals.sort(key=lambda x: (-x[3], -x[2], -x[1]))
    # En musica llarga, un pic >180 que tinga la meitat dins la zona comoda
    # pot ser el doble d'un temps real (p. ex. 196 -> 98 en soul/pop). No
    # s'aplica a clips curts de validacio (train7/19), on el BPM pot ser
    # legitimament rapid.
    durada_gate = env.size * hop_s
    if context_s is not None:
        durada_gate = max(durada_gate, float(context_s))
    meitat = None
    if durada_gate > 120.0 and tg:
        top_b, top_s = tg[0]
        # Amb context de canco, busca qualsevol ratio musical proper al pols
        # global (2, 3, 1/2, 1/3...), no nomes el doble de >180. Aixi un
        # tram 6/8 a 110 amb pols global 55 es plega a 55.
        if context_bpm is not None:
            try:
                cb = float(context_bpm)
            except (TypeError, ValueError):
                cb = 0.0
            if cb > 0:
                ratios = (1.0, 0.5, 2.0, 1.0 / 3.0, 3.0, 2.0 / 3.0, 1.5)
                candidats = [(top_b * f, f) for f in ratios
                             if bpm_min - 1e-9 <= top_b * f <= bpm_max + 1e-9]
                if candidats:
                    target, factor = min(
                        candidats, key=lambda x: abs(np.log2(x[0] / cb)))
                    if (factor != 1.0
                            and abs(np.log2(target / cb)) <= np.log2(1.05)):
                        meitat = target
        if meitat is None and top_b > 180.0:
            for tb, ts in tg:
                if (85.0 <= tb <= 150.0
                        and abs(tb * 2.0 - top_b) / top_b <= 0.02
                        and ts >= 0.55 * top_s):
                    meitat = tb
                    break
        if (meitat is None and context_bpm is not None
                and top_b > 180.0):
            try:
                cb = float(context_bpm)
            except (TypeError, ValueError):
                cb = 0.0
            if 85.0 <= cb <= 150.0 and abs(top_b / 2.0 - cb) / cb <= 0.05:
                meitat = top_b / 2.0
    if meitat is not None:
        idx = None
        for i, v in enumerate(vals):
            if abs(v[4] - meitat) / meitat <= 0.02:
                idx = i
                break
        if idx is None:
            b2, sc = _refina_bpm_fase(env, meitat, hop_s=hop_s)
            if b2 > 0 and sc > 0:
                coarse = (_punt_comb(ac, b2, hop_s=hop_s)
                          if ac is not None else 0.0)
                vals.append((b2, sc, coarse, tg[0][1], b2))
                idx = len(vals) - 1
        if idx is not None:
            vals.insert(0, vals.pop(idx))
    top = vals[0][1]
    out = []
    for _b, sc, _coarse, _tscore, nom in vals:
        if any(abs(nom - u) / u <= 0.02 for u, _s in out):
            continue
        out.append((nom, sc / top))
        if len(out) >= int(n):
            break
    return out


def _millor_bpm_fase(env, bpm_min=BPM_MIN, bpm_max=BPM_MAX,
                     preferit=BPM_PREFERIT, hop_s=HOP_S, context_s=None,
                     context_bpm=None):
    """Millor BPM després de refinar per fase (API interna)."""
    cands = _candidats_fase(env, bpm_min, bpm_max, preferit, n=1,
                            hop_s=hop_s, context_s=context_s,
                            context_bpm=context_bpm)
    return cands[0][0] if cands else None


def candidats_bpm(env, bpm_min=BPM_MIN, bpm_max=BPM_MAX,
                  preferit=BPM_PREFERIT, n=3, hop_s=HOP_S, pas=0.1):
    """Els `n` millors BPM d'una envolupant, amb **fiabilitat** 0..1.

    Retorna `[(bpm, fiabilitat), …]` de millor a pitjor. La fiabilitat és la
    puntuació relativa a la guanyadora (1.0 = la millor) i serveix per a
    ensenyar alternatives a l'usuari (com fa Logic amb les seues 5
    propostes). Es descarten candidats a menys d'un 2 % (seria el mateix
    tempo, no una alternativa).
    """
    ac = _autocorrelacio(env)
    if ac is None:
        return []
    bpm_min = float(bpm_min or BPM_MIN)
    bpm_max = float(bpm_max or BPM_MAX)
    if bpm_max <= bpm_min:
        bpm_max = bpm_min + 1.0
    vals = []
    for bpm in np.arange(bpm_min, bpm_max + 1e-9, float(pas)):
        sc = _punt_comb(ac, bpm, hop_s=hop_s) * _prior(bpm, preferit)
        if sc > 0:
            vals.append((float(bpm), float(sc)))
    if not vals:
        return []
    vals.sort(key=lambda x: -x[1])
    top = vals[0][1]
    out = []
    for bpm, sc in vals:
        if any(abs(bpm - b) / b <= 0.02 for b, _c in out):
            continue
        out.append((bpm, sc / top))
        if len(out) >= int(n):
            break
    return out


def detecta_bpm_candidats(wav_path, log=None, bpm_min=BPM_MIN,
                          bpm_max=BPM_MAX, preferit=BPM_PREFERIT,
                          inici=0.0, fi=None, n=3, amplia=True,
                          context_s=None, context_bpm=None):
    """Detecció amb **alternatives**: guanyadora, candidates i fora de rang.

    Retorna un diccionari::

        {"bpm": 103.5 | None,
         "candidats": [(bpm, fiabilitat), …],       # dins del rang demanat
         "alternatives": [(bpm, fiabilitat), …]}    # rang ampli 40–240

    `alternatives` serveix per a avisar quan el rang configurat (p. ex.
    50–100) està forçant la meitat o el doble del tempo real: es torna a
    puntuar amb el **mateix prior** i un rang ampli, i es mostren els valors
    que queden fora del rang demanat.
    """
    log = log or (lambda *a: None)
    res = {"bpm": None, "candidats": [], "alternatives": []}
    try:
        env, _sr = _envolupant_onsets(wav_path, inici=inici, fi=fi)
    except Exception as e:  # noqa: BLE001
        log(f"BPM: no s'ha pogut llegir el senyal ({e})")
        return res
    if env.size < 8:
        log("BPM: senyal massa curt o silenciós")
        return res
    cands = _candidats_fase(env, bpm_min, bpm_max, preferit, n=n,
                            context_s=context_s, context_bpm=context_bpm)
    if not cands:
        log("BPM: no s'ha trobat cap periodicitat clara")
        return res
    res["candidats"] = cands
    res["bpm"] = round(float(cands[0][0]), 1)
    if amplia:
        ample = candidats_bpm(env, min(40.0, float(bpm_min or 40.0)),
                              max(240.0, float(bpm_max or 240.0)),
                              preferit, n=max(3, int(n) + 2))
        lo = float(bpm_min or BPM_MIN)
        hi = float(bpm_max or BPM_MAX)
        res["alternatives"] = [(b, c) for b, c in ample
                               if not (lo - 1e-9 <= b <= hi + 1e-9)
                               and c >= 0.5 * cands[0][1]]
    log(f"BPM detectat: {res['bpm']:.2f} "
        f"(fiabilitat {cands[0][1]:.2f}; "
        f"altres dins del rang: "
        f"{', '.join(f'{b:.1f}' for b, _c in cands[1:]) or 'cap'}; "
        f"fora del rang: "
        f"{', '.join(f'{b:.1f}' for b, _c in res['alternatives']) or 'cap'})")
    return res


def _comb_bpm(env, hop_s=HOP_S, bpm_min=BPM_MIN, bpm_max=BPM_MAX,
              preferit=BPM_PREFERIT, pas=0.25):
    """Millor BPM (API de sempre): delega en `candidats_bpm`."""
    c = candidats_bpm(env, bpm_min, bpm_max, preferit, n=1, hop_s=hop_s,
                      pas=pas)
    return c[0][0] if c else None


def detecta_bpm(wav_path, log, bpm_min=BPM_MIN, bpm_max=BPM_MAX,
                preferit=BPM_PREFERIT, inici=0.0, fi=None, context_s=None,
                context_bpm=None):
    """Estima el BPM d'una WAV (o d'un tros) amb numpy pur.

    `inici`/`fi` limiten l'anàlisi a un interval en segons (detecció dins d'un
    tram de tempo). Sense ells, analitza tota la WAV.
    `bpm_min`/`bpm_max` limiten la cerca; `preferit` premia el rang musical
    habitual (per evitar el doble/meitat). `context_s`/`context_bpm` son el
    context de canco per al gate d'octava quan s'analitza un tram; `context_bpm`
    va en la unitat de pols (el pipeline el convertix des de negres). Vegeu el
    dialeg d'opcions.
    """
    try:
        env, sr = _envolupant_onsets(wav_path, inici=inici, fi=fi)
        bpm = _millor_bpm_fase(env, bpm_min=bpm_min, bpm_max=bpm_max,
                               preferit=preferit, context_s=context_s,
                               context_bpm=context_bpm)
        if bpm is None:
            log("BPM: senyal massa curt o silenciós")
            return None
        # El refinament pot donar 144,725; el valor nominal que es mostra i
        # s'aplica és 144,7. Els detalls queden a `detecta_bpm_candidats`.
        bpm = round(float(bpm), 1)
        log(f"BPM detectat: {bpm:.1f} (envolupant d'onsets, {sr} Hz, "
            f"{float(inici):.3f}–{float(fi) if fi is not None else 'fi'} s)")
        return bpm
    except Exception as e:  # noqa: BLE001
        log(f"BPM: no s'ha pogut detectar ({e})")
        return None


# --- mapa de tempo per trams (beat tracking + blocs de compassos) ----------

def _suavitza(env, period_s, hop_s=HOP_S):
    """Suavitza l'envolupant amb una gaussiana d'ample `period_s/32` (Ellis)."""
    sigma = max(1.0, (float(period_s) / 32.0) / float(hop_s))
    radi = max(1, int(round(3.0 * sigma)))
    x = np.arange(-radi, radi + 1) / sigma
    k = np.exp(-0.5 * x * x)
    s = k.sum()
    if s <= 0:
        return np.asarray(env, dtype=float)
    return np.convolve(np.asarray(env, dtype=float), k / s, mode="same")


def _dp_beats(localscore, period_s, tightness=100.0, hop_s=HOP_S):
    """Índexs dels beats segons la programació dinàmica d'Ellis (2007).

    Es maximitza la suma de la corba d'onsets als beats amb una penalització
    per desviar-se del període: `tightness * log(lag/P)^2`. Amb
    `tightness` baix (30) el tempo pot **derivar** (cançons amb BPM variable);
    amb 100 s'hi enganxa fort (com fa librosa per defecte).
    """
    ls = np.asarray(localscore, dtype=float)
    n = int(ls.size)
    P = float(period_s) / float(hop_s)
    if n < 8 or P < 2.0:
        return np.zeros(0, dtype=int)
    # escala la corba perquè la penalització (tightness) compte igual en
    # qualsevol cançó: si no, l'envolupant crua ofega el prior i el DP pot
    # saltar a la meitat o al doble del tempo (vist a Otis: 304 beats a 154).
    sd = float(ls.std())
    if sd > 0:
        ls = (ls - ls.mean()) / sd
    lo = max(1, int(round(0.5 * P)))
    hi = max(lo + 1, int(round(2.0 * P)))
    hi = min(hi, n - 1)
    if hi <= lo:
        return np.zeros(0, dtype=int)
    lags = np.arange(lo, hi + 1, dtype=float)
    pen = float(tightness) * np.log(lags / P) ** 2
    cum = np.full(n, -np.inf)
    back = np.full(n, -1, dtype=int)
    for t in range(n):
        if t >= lo:
            u = t - lags.astype(int)
            ok = u >= 0
            if ok.any():
                vals = cum[u[ok]] - pen[ok]
                k = int(np.argmax(vals))
                if np.isfinite(vals[k]):
                    cum[t] = ls[t] + vals[k]
                    back[t] = t - int(lags[ok][k])
                    continue
        cum[t] = ls[t]
    cua = max(1, int(round(2.0 * P)))
    fi = int(np.argmax(cum[-cua:]) + (n - cua)) if n > cua else int(np.argmax(cum))
    idx = []
    t = fi
    while t >= 0:
        idx.append(int(t))
        t = int(back[t])
    idx.reverse()
    return np.asarray(idx, dtype=int)


def segueix_beats(wav_path, log=None, bpm=None, inici=0.0, fi=None,
                  bpm_min=BPM_MIN, bpm_max=BPM_MAX, preferit=BPM_PREFERIT,
                  tightness=30.0):
    """Segueix els beats d'una WAV o d'un tros. Retorna `(beats_s, bpm_base)`.

    `bpm` (opcional) fixa el període inicial; si no es dona, es detecta amb
    `candidats_bpm`. Els temps tornen **en segons absoluts** del fitxer.
    """
    log = log or (lambda *a: None)
    try:
        env, _sr, t0 = _envolupant_onsets(wav_path, inici=inici, fi=fi,
                                         retorna_offset=True)
    except Exception as e:  # noqa: BLE001
        log(f"beats: no s'ha pogut llegir el senyal ({e})")
        return [], None
    if env.size < 16:
        log("beats: senyal massa curt o silenciós")
        return [], None
    base = float(bpm) if bpm else None
    if not base:
        c = _candidats_fase(env, bpm_min, bpm_max, preferit, n=1)
        base = round(float(c[0][0]), 1) if c else None
    if not base:
        log("beats: no s'ha trobat cap periodicitat clara")
        return [], None
    period = 60.0 / base
    ls = _suavitza(env, period)
    idx = _dp_beats(ls, period, tightness=tightness)
    if idx.size < 2:
        log(f"beats: seguiment fallit (bpm base {base:.1f})")
        return [], base
    beats = [round(float(t0) + float(i) * HOP_S, 6) for i in idx]
    log(f"beats: {len(beats)} temps seguits (bpm base {base:.2f}, "
        f"tightness {tightness:g}, inici {t0:.3f} s)")
    return beats, base


def _ibi_mediana(beats):
    """Interval entre beats típic (mediana; ignora forats d'un beat perdut)."""
    d = np.diff(np.asarray(beats, dtype=float))
    if d.size == 0:
        return 0.0
    med = float(np.median(d))
    if med <= 0:
        return 0.0
    bona = d[(d > 0.6 * med) & (d < 1.6 * med)]
    return float(np.median(bona)) if bona.size else med


def _neteja_downbeats(downbeats, durada):
    """Downbeats vàlids, ordenats i dins de la WAV."""
    if not downbeats:
        return []
    d = float(durada or 0.0)
    return sorted({round(float(x), 6) for x in downbeats
                   if 0.0 - 1e-6 <= float(x) <= d + 1e-6})


def _trams_downbeats(bl, durada, num, den, cada_compassos, tolerancia, bq):
    """Mapa fix ancorat als **downbeats** reals (línies de compàs de QM).

    Cada frontera cau en un downbeat, no en un beat comptat. Així una inserció
    o un forat del tracker no desplaça la graella de compassos (era el motiu
    dels trams espuris, p. ex. 101 BPM). El pickup inicial [0, bl[0]) va com a
    tram propi amb el BPM del primer tram musical.
    """
    cada = max(1, int(cada_compassos))
    n = len(bl)
    edges = list(range(0, n, cada))
    if edges[-1] != n - 1:
        edges.append(n - 1)
    bloc = []
    for a, b in zip(edges, edges[1:]):
        dt = bl[b] - bl[a]
        if dt <= 1e-6:
            continue
        m = b - a
        bloc.append((bl[a], bl[b], m * bq * 60.0 / dt, m))
    if not bloc:
        return [], bl[0] if bl else 0.0
    out = []
    for ini, fi, bpm, m in bloc:
        if (out and out[-1][2] > 0
                and abs(bpm - out[-1][2]) / out[-1][2] <= float(tolerancia)):
            p_ini, _p_fi, _p_bpm, p_m = out[-1]
            m_tot = p_m + m
            out[-1] = (p_ini, fi, m_tot * bq * 60.0 / (fi - p_ini), m_tot)
            continue
        out.append((ini, fi, bpm, m))
    trams = [(float(i), float(f), float(bp), int(num), int(den))
             for i, f, bp, _m in out]
    if bl[0] > 0.25 and trams:
        trams.insert(0, (0.0, float(bl[0]), trams[0][2], int(num), int(den)))
    if trams:
        ini, _fi, bpm, nu, de = trams[-1]
        if durada - ini > 1e-6:
            trams[-1] = (ini, durada, bpm, nu, de)
    return trams, bl[0]


def beats_a_trams(beats, durada, num=4, den=4, cada_compassos=4,
                  tolerancia=0.01, offset=None, beat_unit=None,
                  downbeats=None):
    """Mapa de tempo per blocs de compassos a partir dels beats seguits.

    Contracte de la graella: **cada tram ha de contindre un nombre enter de
    compassos** i les fronteres han de caure en una línia de compàs
    (`tempo_map.valida_i_normalitza_compassos`). Per això el BPM de cada tram
    es **deriva** de la seua pròpia durada (`bq * 60 * m / (fi - base)`): la
    frontera queda exactament damunt d'una línia de compàs encara que la
    cançó derive. El tram inicial pot ser parcial des de 0 fins a `offset`
    (compte enrere), que és l'única excepció permesa al començament.

    `beat_unit` és la figura que segueix el detector (negra, negra amb punt,
    corxera…). Si no es passa, s'usa la unitat per defecte del compàs. Això
    evita assumir que tot beat detectat és una negra.
    Retorna `(trams, offset)`, amb `offset` = primer beat seguit. Els veïns
    amb BPM a menys de `tolerancia` (fracció) es fusionen.
    """
    durada = float(durada or 0.0)
    bq = float(num) * 4.0 / float(den or 4)
    unit = bpm_unit.normalitza(
        beat_unit or bpm_unit.unitat_per_defecte(num, den, ""))
    q_per_beat = bpm_unit.factor(unit)
    beats_per_bar = (bq / q_per_beat) if q_per_beat > 0 else bq
    db = _neteja_downbeats(downbeats, durada)
    if len(db) >= 2 and bq > 0:
        return _trams_downbeats(
            db, durada, num, den, cada_compassos, tolerancia, bq)
    ts = sorted({round(float(t), 6) for t in (beats or ())
                 if 0.0 <= float(t) < durada - 1e-6})
    if len(ts) < 4 or durada <= 0 or bq <= 0:
        return [], 0.0
    # `offset=None` = el compàs 1 cau al primer beat seguit (recomanat);
    # `offset=0` = la graella arrenca a 0 i la pickup s'absorbix al 1r tram.
    offset = float(ts[0]) if offset is None else float(offset)
    # Els beats detectats no sempre són negres: poden ser blanques, negres
    # amb punt o corxeres. Triem el primer nombre de compassos >= `cada` que
    # done un nombre enter de beats, perquè `pas` siga un índex vàlid.
    cada = max(1, int(cada_compassos))
    bars = cada
    for _ in range(32):
        if abs(bars * beats_per_bar - round(bars * beats_per_bar)) <= 1e-9:
            break
        bars += 1
    pas = max(1, int(round(bars * beats_per_bar)))
    blocs = []                                   # (ini, fi, compassos, base)
    i = 0
    # Només blocs **sencers** de `pas` beats: la resta final no es mesura a
    # banda (no sabem si és un canvi de tempo o només la cua) i s'annexa a
    # l'últim tram conservant el seu BPM.
    while i + pas <= len(ts) - 1:
        ini = ts[i] if i > 0 else 0.0
        base = ts[i] if i > 0 else offset        # rellotge de les línies
        fi = ts[i + pas]
        ibi = _ibi_mediana(ts[i:i + pas + 1])
        if ibi <= 0 or fi - base <= 0:
            i += pas
            continue
        m = max(1, int(round((fi - base) / (beats_per_bar * ibi))))
        blocs.append((ini, fi, m, base))
        i += pas
    if not blocs:
        ibi = _ibi_mediana(ts)
        if ibi <= 0:
            return [], offset
        return [(0.0, durada, (60.0 / ibi) * q_per_beat,
                 int(num), int(den))], offset
    # fusió de veïns amb BPM quasi igual (recalculant el total de compassos)
    out = []
    for ini, fi, m, base in blocs:
        if out:
            p_ini, p_fi, p_m, p_base = out[-1]
            bpm_p = bq * 60.0 * p_m / (p_fi - p_base)
            bpm_n = bq * 60.0 * m / (fi - base)
            if bpm_p > 0 and abs(bpm_n - bpm_p) / bpm_p <= float(tolerancia):
                out[-1] = (p_ini, fi, p_m + m, p_base)
                continue
        out.append((ini, fi, m, base))
    trams = [(ini, fi, bq * 60.0 * m / (fi - base), int(num), int(den))
             for ini, fi, m, base in out]
    # L'últim tram és l'únic que pot quedar parcial: s'allarga fins al final
    # conservant el SEU tempo (no s'inventa un BPM per a la cua).
    if trams:
        ini, _fi, bpm, n_, d_ = trams[-1]
        if durada - ini > 1e-6:
            trams[-1] = (ini, durada, bpm, n_, d_)
    return trams, offset


def bpm_minimax(beats, t0=None, bpm_min=BPM_MIN, bpm_max=BPM_MAX):
    """BPM que **minimitza el pitjor desajust** dels beats a una graella.

    La fase s'ancora a `t0` (per defecte el primer beat). El màxim de
    desviacions respecte d'una recta de període `p` és convex en `p`, així que
    es resol per cerca ternària. És el criteri que fa servir l'ull humà quan
    compara beats amb graella: cap beat no queda més enllà de X ms.

    Retorna `None` si no hi ha prou beats (calen ≥ 3) o si el tram té un forat
    del tracker (només s'usa el tram contigu des de `t0`).
    """
    ts = sorted(float(t) for t in (beats or ()))
    if len(ts) < 3:
        return None
    if t0 is None:
        t0 = ts[0]
    t0 = float(t0)
    ts = [t for t in ts if t >= t0 - 1e-6]
    if len(ts) < 3:
        return None
    # Un forat del tracker invalidaria els índexs i el BPM.
    med = _ibi_mediana(ts)
    if med > 0:
        for i in range(len(ts) - 1):
            if ts[i + 1] - ts[i] > 1.8 * med:
                ts = ts[:i + 1]
                break
    if len(ts) < 3:
        return None
    lo = 60.0 / float(bpm_max)
    hi = 60.0 / float(bpm_min)

    def _err(period):
        return max(abs(t - (t0 + i * period))
                   for i, t in enumerate(ts))

    for _ in range(80):
        m1 = lo + (hi - lo) / 3.0
        m2 = hi - (hi - lo) / 3.0
        if _err(m1) <= _err(m2):
            hi = m2
        else:
            lo = m1
    bpm = 60.0 / ((lo + hi) / 2.0)
    if not (bpm_min - 1e-9 <= bpm <= bpm_max + 1e-9):
        return None
    return bpm


def refit_trams_minimax(trams, beats):
    """Refà el BPM de cada tram amb l'ajust **minimax** als seus beats."""
    ts = sorted(float(t) for t in (beats or ()))
    out = []
    for t in (trams or ()):
        ini, fi, bpm, num, den = (float(t[0]), float(t[1]), float(t[2]),
                                  int(t[3]), int(t[4]))
        bts = [x for x in ts if ini - 1e-6 <= x <= fi + 1e-6]
        bpm2 = bpm_minimax(bts, t0=bts[0] if bts else None)
        out.append((ini, fi, float(bpm2) if bpm2 else bpm, num, den))
    return out


def _ajusta_periode_beats(temps):
    """Ajusta un període constant de beat; retorna `(P, t0, residus)` o None.

    És una funció pura: no llig àudio, no escriu res i no depén de la GUI.
    El període s'ajusta amb mínims quadrats sobre els temps i es refina amb
    una passada robusta perquè un beat aïllat no arrossegue el resultat. Els
    residus es calculen per a **tots** els temps, incloent-hi els extrems: el
    residu final no és zero per construcció.
    """
    try:
        ts = np.asarray(
            sorted({round(float(t), 9) for t in (temps or ())}), dtype=float)
    except (TypeError, ValueError):
        return None
    if ts.size < 3:
        return None
    diffs = np.diff(ts)
    diffs = diffs[diffs > 1e-9]
    if diffs.size == 0:
        return None
    med = float(np.median(diffs))
    if med <= 0:
        return None
    bons = diffs[(diffs > 0.6 * med) & (diffs < 1.6 * med)]
    p = float(np.mean(bons)) if bons.size else med
    if p <= 0:
        return None
    t0 = float(ts[0])
    for _ in range(6):
        k = np.rint((ts - t0) / p)
        den = float(np.sum(k * k))
        if den <= 0:
            return None
        p_nou = float(np.sum(k * (ts - t0)) / den)
        if p_nou <= 0:
            return None
        if abs(p_nou - p) <= 1e-9:
            p = p_nou
            break
        p = p_nou
    k = np.rint((ts - t0) / p)
    r = ts - (t0 + k * p)
    mad = float(np.median(np.abs(r - np.median(r)))) * 1.4826
    limit = max(3.0 * mad, 0.005)
    bo = np.abs(r) <= limit
    if int(bo.sum()) >= 3:
        kk = k[bo]
        den = float(np.sum(kk * kk))
        if den > 0:
            p = float(np.sum(kk * (ts[bo] - t0)) / den)
            k = np.rint((ts - t0) / p)
            r = ts - (t0 + k * p)
    if p <= 0:
        return None
    return p, t0, r


def _bpm_deriva(ts, qper):
    """Diferència de BPM entre la primera i la segona meitat dels temps."""
    ts = list(ts or ())
    if len(ts) < 6:
        return None
    meitat = len(ts) // 2
    f1 = _ajusta_periode_beats(ts[:meitat])
    f2 = _ajusta_periode_beats(ts[meitat:])
    if f1 is None or f2 is None:
        return None
    return abs(60.0 * qper / f1[0] - 60.0 * qper / f2[0])


def _talls_de_compas(beats, downbeats, t0, t1, bpb):
    """Línies de compàs candidates dins del rang d'anàlisi."""
    db = _neteja_downbeats(downbeats, t1)
    if db:
        cuts = [x for x in db if t0 - 1e-6 <= x <= t1 + 1e-6]
    else:
        if not bpb or bpb < 1:
            return None
        bs = [float(t) for t in beats if t0 - 1e-6 <= t <= t1 + 1e-6]
        if not bs:
            return []
        cuts = bs[::int(bpb)]
    if not cuts:
        return []
    if cuts[0] > t0 + 1e-6:
        cuts.insert(0, float(t0))
    if cuts[-1] < t1 - 1e-6:
        cuts.append(float(t1))
    out = []
    for x in cuts:
        if not out or abs(x - out[-1]) > 1e-6:
            out.append(float(x))
    return out


def _camps_regio_compas(regio):
    """Llig una regió de compàs heterogènia i en torna els sis camps."""
    if isinstance(regio, dict):
        ini = regio.get("ini")
        fi = regio.get("fi")
        num = regio.get("num")
        den = regio.get("den")
        unit = regio.get("beat_unit")
        agr = regio.get("agrupacio", "")
    else:
        ini = getattr(regio, "ini", None)
        fi = getattr(regio, "fi", None)
        num = getattr(regio, "num", None)
        den = getattr(regio, "den", None)
        unit = getattr(regio, "beat_unit", None)
        agr = getattr(regio, "agrupacio", "")
        if ini is None and isinstance(regio, (tuple, list)):
            try:
                ini, fi, num, den = regio[:4]
                if len(regio) >= 5:
                    unit = regio[4]
                if len(regio) >= 6:
                    agr = regio[5]
            except (IndexError, TypeError, ValueError):
                raise ValueError("Regió de compàs no vàlida") from None
    try:
        ini, fi = float(ini), float(fi)
        num, den = int(num), int(den)
    except (TypeError, ValueError):
        raise ValueError("Regió de compàs no vàlida") from None
    if num <= 0 or den <= 0 or fi <= ini:
        raise ValueError("Regió de compàs no vàlida")
    unit = bpm_unit.normalitza(unit or bpm_unit.unitat_per_defecte(num, den))
    if not bpm_unit.encaixa_en_compas(unit, num, den):
        unit = bpm_unit.unitat_per_defecte(num, den)
    return ini, fi, num, den, unit, str(agr or "")


def normalitza_regions_compas(regions, durada, num=4, den=4,
                              beat_unit=None):
    """Regions de compàs contigües que cobreixen tota la WAV.

    L'entrada pot ser una llista de tuples ``(ini, fi, num, den[, unitat
    [, agrupació]])``, diccionaris o objectes amb eixos camps. Les regions
    veïnes amb el mateix compàs, unitat i agrupació es fusionen: una
    frontera de marcador del mateix metre no crea un tall addicional. Per a
    canviar de regió cal canviar el compàs o la unitat. No s'infereix cap
    compàs: el que arriba és el que mana.
    """
    durada = float(durada or 0.0)
    if durada <= 0:
        return []
    unit_def = bpm_unit.normalitza(
        beat_unit or bpm_unit.unitat_per_defecte(num, den))
    if not bpm_unit.encaixa_en_compas(unit_def, num, den):
        unit_def = bpm_unit.unitat_per_defecte(num, den)
    fallback = (int(num), int(den), unit_def, "")
    entrada = []
    for regio in (regions or ()):
        ini, fi, rnum, rden, runit, ragr = _camps_regio_compas(regio)
        ini = max(0.0, min(durada, ini))
        fi = max(0.0, min(durada, fi))
        if fi - ini <= 1e-9:
            continue
        entrada.append((ini, fi, rnum, rden, runit, ragr))
    if not entrada:
        return [(0.0, durada, *fallback)]
    entrada.sort(key=lambda r: (r[0], r[1]))

    out = []

    def _afegeix(a, b, rnum, rden, runit, ragr):
        if b - a <= 1e-9:
            return
        if out:
            p = out[-1]
            if (abs(p[1] - a) <= 1e-9
                    and (p[2], p[3], p[4], p[5])
                    == (rnum, rden, runit, ragr)):
                out[-1] = (p[0], b, rnum, rden, runit, ragr)
                return
        out.append((a, b, rnum, rden, runit, ragr))

    cur = 0.0
    for ini, fi, rnum, rden, runit, ragr in entrada:
        if ini > cur + 1e-9:
            if out:
                p = out[-1]
                _afegeix(cur, ini, p[2], p[3], p[4], p[5])
            else:
                _afegeix(cur, ini, rnum, rden, runit, ragr)
            cur = ini
        if fi <= cur + 1e-9:
            continue
        ini = max(ini, cur)
        _afegeix(ini, fi, rnum, rden, runit, ragr)
        cur = max(cur, fi)
    if cur < durada - 1e-9:
        if out:
            p = out[-1]
            _afegeix(cur, durada, p[2], p[3], p[4], p[5])
        else:
            _afegeix(cur, durada, *fallback)
    if not out:
        return [(0.0, durada, *fallback)]
    return out


def unitat_compatible_regions(regions, beat_unit):
    """True si la unitat del detector dividix exactament tots els compassos."""
    unit = bpm_unit.normalitza(beat_unit)
    per = bpm_unit.factor(unit)
    if per <= 0:
        return False
    for regio in (regions or ()):
        try:
            _ini, _fi, num, den, _unit, _agr = _camps_regio_compas(regio)
        except ValueError:
            return False
        bpb = (float(num) * 4.0 / float(den)) / per
        if bpb < 1.0 or abs(bpb - round(bpb)) > 1e-6:
            return False
    return True


def talls_de_compas_usuari(beats, regions, t0, t1, beat_unit,
                           durada=None):
    """Línies de compàs a partir del mapa de compàs de l'usuari.

    Les fronteres de les regions són talls obligatoris. Dins de cada regió
    s'afigen les línies esperades a cada ``bpb`` polsos, arrapades al beat
    detectat més pròxim. ``beat_unit`` és la unitat que ha seguit el detector
    (no la unitat de visualització de cada regió). No infereix cap compàs.
    """
    regiones = normalitza_regions_compas(
        regions, durada if durada is not None else (t1 or 0.0))
    if not regiones:
        return None, ["v2: no hi ha regions de compàs"]
    if not unitat_compatible_regions(regiones, beat_unit):
        return None, [
            f"v2: la unitat {bpm_unit.normalitza(beat_unit)} no dividix "
            "tots els compassos del mapa"]
    t0 = float(t0)
    t1 = float(t1)
    bts = sorted({round(float(t), 9) for t in (beats or ())
                  if t0 - 1e-6 <= float(t) <= t1 + 1e-6})
    cuts = [t0, t1]
    avisos = []
    per = bpm_unit.factor(bpm_unit.normalitza(beat_unit))
    for ini, fi, num, den, _unit, _agr in regiones:
        if fi <= t0 + 1e-9 or ini >= t1 - 1e-9:
            continue
        a = max(ini, t0)
        b = min(fi, t1)
        cuts.extend((a, b))
        bs = [x for x in bts if ini - 1e-6 <= x <= fi + 1e-6]
        if len(bs) < 2:
            avisos.append(
                f"v2: la regió {ini:.3f}–{fi:.3f}s no té prou beats per "
                "situar-hi les línies de compàs")
            continue
        p = _ibi_mediana(bs)
        bpb = int(round((float(num) * 4.0 / float(den)) / per))
        if p <= 0 or bpb < 1:
            continue
        bar = p * bpb
        k = 1
        while ini + k * bar < fi - 1e-9:
            esperat = ini + k * bar
            proper = min(bs, key=lambda x: abs(x - esperat))
            if abs(proper - esperat) <= 0.25 * p:
                esperat = proper
            if t0 - 1e-6 <= esperat <= t1 + 1e-6:
                cuts.append(esperat)
            k += 1
    out = []
    for x in sorted(cuts):
        x = max(t0, min(t1, float(x)))
        if not out or abs(x - out[-1]) > 1e-6:
            out.append(x)
    return out, avisos


def classifica_i_segmenta(beats, *, downbeats=None, num=4, den=4,
                          beat_unit=None, t0=None, t1=None,
                          tolerancia_ms=40.0, tolerancia_bpm=1.0,
                          min_compassos=2, max_compassos=None,
                          min_cobertura=0.95, min_beats_deriva=16,
                          tolerancia_fusio_bpm=0.3):
    """Classifica el tempo i proposa els segments de BPM constant **v2**.

    Entrada **pura**: temps de beat (i, opcionalment, les línies de compàs)
    en segons. No detecta cap beat ni toca el model ni la GUI.

    La v2 està pensada per a beats reals (QM o motor intern), no per a una
    graella ideal:

    - La porta de fase usa el **p95** dels residus i la **cobertura**, no el
      màxim absolut: un sol beat dolent no tomba una cançó constant.
    - `e_max` queda com a diagnòstic; `e_final` encara és una guarda suau.
    - `e_bpm` només s'avalua en segments amb prou beats
      (`min_beats_deriva`); en trams curts el soroll de les meitats no decidix.
    - Els trams adjacents amb BPM quasi igual es fusionen
      (`tolerancia_fusio_bpm`), per no convertir jitter en un fals VARIABLE.
    - Les fronteres inicial/final poden ser parcials; `min_compassos` només
      s'exigix als trams interiors. Els canvis de compàs no incrementen
      `k_tempo`.
    - K=1 no té topall de compassos.

    `downbeats` són les línies de compàs candidates. Si no es passen,
    s'assumeix compàs constant i es compten cada `bpb` beats des de `t0`.

    Retorna `estat`, `k_tempo`, `trams`, `diagnostic` i `motiu`. Els BPM són
    negres/minut (BPM intern de l'app).
    """
    try:
        bts = sorted({round(float(t), 9) for t in (beats or ())})
    except (TypeError, ValueError):
        bts = []
    if len(bts) < 3:
        motiu = "pocs beats per decidir"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    try:
        num = int(num)
        den = int(den)
    except (TypeError, ValueError):
        num, den = 4, 4
    if num <= 0 or den <= 0:
        motiu = "compàs no vàlid"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    unit = bpm_unit.normalitza(
        beat_unit or bpm_unit.unitat_per_defecte(num, den))
    qper = bpm_unit.factor(unit)
    if qper <= 0:
        motiu = "unitat de pols no vàlida"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    bq = float(num) * 4.0 / float(den)
    bpb_f = bq / qper
    bpb = int(round(bpb_f))
    if bpb < 1 or abs(bpb_f - bpb) > 1e-6:
        bpb = None
    try:
        t0 = float(t0) if t0 is not None else float(bts[0])
        t1 = float(t1) if t1 is not None else float(bts[-1])
    except (TypeError, ValueError):
        motiu = "rang no vàlid"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    if t1 <= t0:
        motiu = "rang buit"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    bts = [t for t in bts if t0 - 1e-6 <= t <= t1 + 1e-6]
    if len(bts) < 3:
        motiu = "pocs beats dins del rang"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}
    tol = max(0.0, float(tolerancia_ms)) / 1000.0
    tol_bpm = None
    if tolerancia_bpm is not None:
        try:
            tol_bpm = max(0.0, float(tolerancia_bpm))
        except (TypeError, ValueError):
            tol_bpm = None
    min_beats_der = max(2, int(min_beats_deriva or 16))
    try:
        tol_fusio = max(0.0, float(tolerancia_fusio_bpm or 0.0))
    except (TypeError, ValueError):
        tol_fusio = 0.0
    min_c = max(1, int(min_compassos or 1))
    max_c = None
    if max_compassos is not None:
        try:
            max_c = max(min_c, int(max_compassos))
        except (TypeError, ValueError):
            max_c = None
    min_cob = max(0.0, min(1.0, float(min_cobertura)))

    def _stats(temps):
        ts = sorted({round(float(t), 9) for t in (temps or ())})
        if len(ts) < 3:
            return None
        f = _ajusta_periode_beats(ts)
        if f is None:
            return None
        pp, _fase, rr = f
        ab = np.abs(rr)
        em = float(np.max(ab))
        ep95 = float(np.percentile(ab, 95))
        ef = float(abs(rr[-1]))
        cob = float(np.mean(ab <= tol)) if tol > 0 else 1.0
        ep = _bpm_deriva(ts, qper) if len(ts) >= min_beats_der else None
        return {
            "bpm": 60.0 * qper / pp,
            "e_max_s": em,
            "e_p95_s": ep95,
            "e_final_s": ef,
            "e_bpm": ep,
            "cobertura": cob,
            "n_beats": len(ts),
            "n_inliers": int(np.sum(ab <= tol)) if tol > 0 else len(ts),
            "residus": rr,
        }

    st = _stats(bts)
    if st is None:
        motiu = "no s'ha pogut ajustar cap període"
        return {"estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                "diagnostic": {"motiu": motiu}, "motiu": motiu}

    def _valida_fit(c):
        return bool(
            c is not None
            and c["e_p95_s"] <= tol
            and c["e_final_s"] <= tol
            and c["cobertura"] >= min_cob
            and (tol_bpm is None
                 or c["e_bpm"] is None
                 or c["e_bpm"] <= tol_bpm)
        )

    constant = _valida_fit(st)
    cuts = _talls_de_compas(bts, downbeats, t0, t1, bpb)
    n_compassos = (len(cuts) - 1) if cuts and len(cuts) >= 2 else None
    diag = {
        "e_max_s": st["e_max_s"],
        "e_p95_s": st["e_p95_s"],
        "e_final_s": st["e_final_s"],
        "e_bpm": st["e_bpm"],
        "cobertura": st["cobertura"],
        "n_beats": st["n_beats"],
        "n_inliers": st["n_inliers"],
        "n_outliers": st["n_beats"] - st["n_inliers"],
        "n_compassos": n_compassos,
        "t0": t0,
        "t1": t1,
        "tolerancia_ms": float(tolerancia_ms),
        "tolerancia_bpm": tol_bpm,
        "min_beats_deriva": min_beats_der,
        "tolerancia_fusio_bpm": tol_fusio,
        "fusionats": 0,
        "motiu": "",
    }
    if constant:
        return {"estat": "ESTABLE", "k_tempo": 1,
                "trams": [(t0, t1, float(st["bpm"]))],
                "diagnostic": diag, "motiu": ""}

    # Fallback per a un BPM constant amb un tram LOCAL de fase desplaçada.
    # Un beat tracker pot perdre la fase durant uns segons (fill, break,
    # respiració) sense que canvie el tempo. Si els intervals del tram
    # desplaçat continuen sent els mateixos, no és un canvi de tempo: és un
    # error de fase. Reajustem només eixe tram i tornem a validar el model
    # constant amb els beats en fase. No s'accepta si el tram canvia de
    # periodicitat (possible tempo variable real) ni si la cobertura és baixa.
    def _constant_fase_local():
        if tol <= 0 or st is None:
            return None
        n = len(bts)
        if n < 8:
            return None
        _rr = st.get("residus")
        rr = np.asarray(() if _rr is None else _rr, dtype=float)
        if rr.size != n:
            return None
        ab = np.abs(rr)
        bad = ab > tol
        inliers = int(np.sum(~bad))
        cobertura = inliers / float(n)
        if cobertura < 0.70:
            return None
        grupos = []
        i = 0
        while i < n:
            if not bad[i]:
                i += 1
                continue
            j = i + 1
            while j < n and bad[j]:
                j += 1
            grupos.append((i, j))
            i = j
        if not grupos:
            return None
        # Un detector pot tindre diversos micro-forats i un o dos trams de
        # fase desplaçada. No exigim un únic grup: exigim que la majoria de
        # beats casen i que cap tram llarg haja canviat de periodicitat.
        deriva_bpm = st.get("e_bpm")
        if deriva_bpm is not None and float(deriva_bpm) > 1.5:
            return None
        p_global = 60.0 * qper / float(st["bpm"])
        fase = []
        for i, j in grupos:
            if j - i > max(3, int(0.25 * n)):
                return None
            # Només els trams llargs poden amagar un canvi de tempo real.
            # Els micro-grups (1–4 beats) solen ser jitter/forats del tracker.
            if j - i >= max(5, int(0.05 * n)):
                f = _ajusta_periode_beats(bts[i:j])
                if f is None:
                    return None
                p_local = float(f[0])
                if p_global <= 0 or abs(p_local - p_global) / p_global > 0.02:
                    # El tram no té la mateixa periodicitat: no és fase.
                    return None
            fase.append((bts[i], bts[j - 1],
                         float(np.median(rr[i:j]))))
        buenos = [bts[k] for k in range(n) if not bad[k]]
        st_in = _stats(buenos)
        if st_in is None or not _valida_fit(st_in):
            return None
        out = dict(diag)
        out.update({
            "e_max_s": st_in["e_max_s"],
            "e_p95_s": st_in["e_p95_s"],
            "e_final_s": st_in["e_final_s"],
            "e_bpm": st_in["e_bpm"],
            "cobertura": st_in["cobertura"],
            "n_beats": n,
            "n_inliers": inliers,
            "n_outliers": n - inliers,
            "cobertura_original": cobertura,
            "e_p95_original_s": float(st["e_p95_s"]),
            "e_max_original_s": float(st["e_max_s"]),
            "fase_local": fase,
            "motiu": "",
        })
        avis = [
            f"v2: BPM constant amb {n - inliers} beats fora de fase "
            f"({100.0 * (n - inliers) / n:.1f}%); s'ignoren per a la graella"
        ]
        return {
            "estat": "ESTABLE", "k_tempo": 1,
            "trams": [(t0, t1, float(st_in["bpm"]))],
            "diagnostic": out, "motiu": "", "avisos": avis,
        }

    robust = _constant_fase_local()
    if robust is not None:
        return robust

    if not cuts or len(cuts) < 2:
        motiu = "sense prou línies de compàs per segmentar"
        diag["motiu"] = motiu
        return {"estat": "RUBATO", "k_tempo": 0, "trams": [],
                "diagnostic": diag, "motiu": motiu}

    def _cost(i, j):
        a, b = cuts[i], cuts[j]
        if b - a <= 1e-6:
            return None
        ts = [t for t in bts if a - 1e-6 <= t <= b + 1e-6]
        c = _stats(ts)
        if not _valida_fit(c):
            return None
        return c

    m = len(cuts)
    inf = 1e9
    dp = [inf] * m
    prev = [-1] * m
    costs = {}
    dp[0] = 0
    for j in range(1, m):
        lo = max(0, j - (max_c or m))
        for i in range(lo, j):
            if i == 0 and j == m - 1:
                continue
            if not (i == 0 or j == m - 1 or (j - i) >= min_c):
                continue
            if dp[i] >= inf:
                continue
            if (i, j) not in costs:
                costs[(i, j)] = _cost(i, j)
            c = costs[(i, j)]
            if c is None:
                continue
            if dp[i] + 1 < dp[j]:
                dp[j] = dp[i] + 1
                prev[j] = i
    if dp[m - 1] >= inf:
        motiu = "no hi ha cap segmentació amb el mínim de compassos"
        diag["motiu"] = motiu
        return {"estat": "RUBATO", "k_tempo": 0, "trams": [],
                "diagnostic": diag, "motiu": motiu}
    segs = []
    j = m - 1
    while j > 0:
        i = prev[j]
        if i < 0:
            break
        segs.append((i, j))
        j = i
    segs.reverse()
    if not segs:
        motiu = "segmentació invàlida"
        diag["motiu"] = motiu
        return {"estat": "RUBATO", "k_tempo": 0, "trams": [],
                "diagnostic": diag, "motiu": motiu}
    raw = []
    for i, j in segs:
        c = costs.get((i, j))
        if c is None:
            c = _cost(i, j)
        if c is None:
            motiu = "segmentació invàlida"
            diag["motiu"] = motiu
            return {"estat": "RUBATO", "k_tempo": 0, "trams": [],
                    "diagnostic": diag, "motiu": motiu}
        raw.append((float(cuts[i]), float(cuts[j]), c))
    fusionats = 0
    if tol_fusio > 0:
        merged = []
        for a, b, c in raw:
            if merged and abs(c["bpm"] - merged[-1][2]["bpm"]) <= tol_fusio:
                a0, _b0, _c0 = merged[-1]
                ts = [t for t in bts if a0 - 1e-6 <= t <= b + 1e-6]
                cm = _stats(ts)
                if _valida_fit(cm):
                    merged[-1] = (a0, b, cm)
                    fusionats += 1
                    continue
            merged.append((a, b, c))
        raw = merged
    trams = [(a, b, float(c["bpm"])) for a, b, c in raw]
    k = len(trams)
    emaxs = [c["e_max_s"] for _a, _b, c in raw]
    ep95s = [c["e_p95_s"] for _a, _b, c in raw]
    efins = [c["e_final_s"] for _a, _b, c in raw]
    ebpms = [c["e_bpm"] for _a, _b, c in raw if c["e_bpm"] is not None]
    cobs = [c["cobertura"] for _a, _b, c in raw]
    n_inl = sum(c["n_inliers"] for _a, _b, c in raw)
    n_beats = sum(c["n_beats"] for _a, _b, c in raw)
    diag.update({
        "e_max_s": max(emaxs) if emaxs else None,
        "e_p95_s": max(ep95s) if ep95s else None,
        "e_final_s": efins[-1] if efins else None,
        "e_bpm": max(ebpms) if ebpms else None,
        "cobertura": min(cobs) if cobs else None,
        "n_beats": n_beats,
        "n_inliers": n_inl,
        "n_outliers": n_beats - n_inl,
        "n_compassos": n_compassos,
        "fusionats": fusionats,
    })
    if k == 1:
        return {"estat": "ESTABLE", "k_tempo": 1,
                "trams": trams, "diagnostic": diag, "motiu": ""}
    max_k = max(2, (n_compassos or 0) // 3)
    if k > max_k:
        motiu = "massa trams: un cada menys de tres compassos"
        diag["motiu"] = motiu
        return {"estat": "RUBATO", "k_tempo": k, "trams": trams,
                "diagnostic": diag, "motiu": motiu}
    return {"estat": "VARIABLE", "k_tempo": k, "trams": trams,
            "diagnostic": diag, "motiu": ""}



def beats_a_trams_adaptatiu(beats, durada, num=4, den=4,
                            tolerancia_ms=25.0, min_compassos=2,
                            max_compassos=24, offset=None, beat_unit=None,
                            downbeats=None):
    """Mapa de tempo **adaptatiu**: trams on cal, no cada N compassos.

    Segmenta els beats en trams de durada variable amb fronteres a línies de
    compàs, minimitzant el nombre de trams subjecte a que la **deriva màxima**
    dins de cada tram (desviació dels beats respecte de la graella de tempo
    constant del tram) no supere `tolerancia_ms`.

    És el que fa «orgànic» el mapa: els trams s'allarguen on el tempo és
    estable i s'escurcen on doblega. Sempre respecta el contracte (fronteres a
    línia de compàs i `N` enter); el resultat passa després per
    `tempo_map.ajusta_compassos_sencers` com la graella fixa.

    Si no pot complir la tolerància (beats massa irregulars o pocs), cau a la
    graella fixa de `min_compassos` perquè el resultat sempre siga vàlid.
    Retorna `(trams, offset)` amb tuples `(ini, fi, bpm, num, den)`.
    """
    durada = float(durada or 0.0)
    num = int(num)
    den = int(den or 4)
    bq = float(num) * 4.0 / float(den)
    unit = bpm_unit.normalitza(
        beat_unit or bpm_unit.unitat_per_defecte(num, den, ""))
    q_per_beat = bpm_unit.factor(unit)
    min_b = max(1, int(min_compassos))
    max_b = max(min_b, int(max_compassos))

    def _fix(beats_in):
        return beats_a_trams(
            beats_in, durada, num=num, den=den,
            cada_compassos=min_b, tolerancia=0.01, offset=offset,
            beat_unit=beat_unit, downbeats=downbeats)

    if bq <= 0 or q_per_beat <= 0:
        return [], 0.0
    bpb_f = bq / q_per_beat
    bpb = int(round(bpb_f))
    if bpb < 1 or abs(bpb_f - bpb) > 1e-6:
        # No hi ha un nombre enter de beats per compàs: graella fixa.
        return _fix(beats)
    ts = sorted({round(float(t), 6) for t in (beats or ())
                 if 0.0 <= float(t) < durada - 1e-6})
    db = _neteja_downbeats(downbeats, durada)
    if len(db) >= 2:
        # Ancoratge a les línies de compàs reals de QM.
        bl = db
    else:
        if len(ts) < 2 * bpb + 1:
            return _fix(ts)
        ibi_med = _ibi_mediana(ts)
        # Pickup/forat inicial: si el primer forat cau prop de l'inici,
        # arrenquem el grid estable després d'ell (el tros previ queda al
        # primer tram).
        a0 = 0
        if ibi_med > 0:
            for i in range(len(ts) - 1):
                if ts[i + 1] - ts[i] > 1.8 * ibi_med and i < 2 * bpb:
                    a0 = i + 1
        bar_idx = list(range(a0, len(ts) - bpb + 1, bpb))
        if len(bar_idx) < 2:
            return _fix(ts)
        bl = [ts[i] for i in bar_idx]
    eps = max(0.0, float(tolerancia_ms)) / 1000.0
    M = len(bl)

    def _cost(i, j):
        """Deriva màxima (s) del tram [bl[i], bl[j]] a nivell de **compàs**.

        Mesura la desviació de les línies de compàs reals respecte de la
        graella constant del tram. Mesurar només els compassos (no cada beat)
        fa la segmentació robusta al jitter del tracker: un beat solt mogut no
        parteix el mapa si els compassos quadren.
        """
        m = j - i
        dt = bl[j] - bl[i]
        if m <= 0 or dt <= 0:
            return 1e9
        bar_period = dt / float(m)
        err = 0.0
        for r in range(m + 1):
            pred = bl[i] + r * bar_period
            err = max(err, abs(bl[i + r] - pred))
        return err

    INF = 1e9

    def _dp(min_try):
        dp = [INF] * M
        prev = [-1] * M
        dp[0] = 0
        for j in range(1, M):
            for i in range(max(0, j - max_b), j - min_try + 1):
                if dp[i] >= INF:
                    continue
                if _cost(i, j) <= eps and dp[i] + 1 < dp[j]:
                    dp[j] = dp[i] + 1
                    prev[j] = i
        if dp[M - 1] >= INF:
            return None
        out = []
        j = M - 1
        while j > 0:
            i = prev[j]
            if i < 0:
                return None
            out.append((i, j))
            j = i
        out.reverse()
        return out

    # Intentem respectar el mínim demanat; si els beats són irregulars en
    # algun punt, permetem trams d'1 compàs per aïllar eixe punt en lloc de
    # renunciar a l'adaptatiu (un tram d'1 compàs sempre té cost 0).
    segs = _dp(min_b)
    if segs is None and min_b > 1:
        segs = _dp(1)
    if not segs:
        return _fix(ts)
    trams = []
    for n, (i, j) in enumerate(segs):
        fi = bl[j]
        m = j - i
        if fi - bl[i] <= 0:
            return _fix(ts)
        bpm = m * bq * 60.0 / (fi - bl[i])
        if n == 0 and bl[i] > 0.25:
            # Pickup/lead-in: tram propi de 0 fins a la primera línia estable,
            # amb el BPM del primer tram musical (no pas amb el forat inclòs).
            trams.append((0.0, float(bl[i]), float(bpm), num, den))
            ini = bl[i]
        elif n == 0:
            ini = 0.0
        else:
            ini = bl[i]
        trams.append((float(ini), float(fi), float(bpm), num, den))
    if not trams:
        return _fix(ts)
    # L'últim tram s'allarga fins al final (pot quedar amb N fraccionari).
    ini, _fi, bpm, nu, de_ = trams[-1]
    if durada - ini > 1e-6:
        trams[-1] = (ini, durada, bpm, nu, de_)
    return trams, bl[0]


def mapa_tempo_automatic(wav_path, log=None, durada=None, num=4, den=4,
                         cada_compassos=4, tolerancia=0.01,
                         bpm_min=BPM_MIN, bpm_max=BPM_MAX,
                         preferit=BPM_PREFERIT, tightness=30.0, bpm=None,
                         offset=None, beat_unit=None):
    """Motor complet del mapa de tempo: BPM base → beats → trams.

    Retorna `(trams, offset, bpm_base)`; `([], 0.0, None)` si no ha pogut.
    """
    log = log or (lambda *a: None)
    beats, base = segueix_beats(wav_path, log, bpm=bpm, bpm_min=bpm_min,
                                bpm_max=bpm_max, preferit=preferit,
                                tightness=tightness)
    if not beats:
        return [], 0.0, base
    if durada is None:
        durada = beats[-1] + 0.5
    trams, offset = beats_a_trams(beats, durada, num=num, den=den,
                                  cada_compassos=cada_compassos,
                                  tolerancia=tolerancia, offset=offset,
                                  beat_unit=beat_unit)
    log(f"mapa: {len(trams)} tram(s) de tempo, offset {offset:.3f} s")
    return trams, offset, base


# --- pistes de tempo dels metadades (ACID / nom de fitxer) -----------------

def _riff_chunks(f, limit=1 << 22):
    """Recorre els chunks RIFF d'una WAV oberta (`(id, offset, size)`)."""
    f.seek(12)
    while True:
        off = f.tell()
        cap = f.read(8)
        if len(cap) < 8 or off > limit:
            return
        cid, size = cap[:4], struct.unpack("<I", cap[4:])[0]
        yield cid, off + 8, size
        f.seek(off + 8 + size + (size & 1))


def llegeix_pistes_tempo(wav_path):
    """BPM «declarat» pel fitxer: chunk ACID o el nom (`103bpm`).

    Retorna `[(bpm, origen), …]` (origen `"acid"` o `"nom"`). És només una
    **pista**: el detector la fa servir com a referència, no com a veritat.
    """
    out = []
    try:
        with open(wav_path, "rb") as f:
            if f.read(4) == b"RIFF":
                f.seek(0)
                for cid, off, size in _riff_chunks(f):
                    if cid == b"acid" and size >= 24:
                        f.seek(off)
                        d = f.read(size)
                        if len(d) >= 20:
                            bpm = struct.unpack("<f", d[16:20])[0]
                            if 20.0 <= bpm <= 300.0:
                                out.append((round(float(bpm), 4), "acid"))
    except Exception:  # noqa: BLE001
        pass
    import os
    import re
    m = re.search(r"(?i)(\d{2,3}(?:[.,]\d+)?)\s*bpm", os.path.basename(
        str(wav_path)))
    if m:
        try:
            bpm = float(m.group(1).replace(",", "."))
            if 20.0 <= bpm <= 300.0:
                out.append((round(bpm, 4), "nom"))
        except ValueError:
            pass
    return out
