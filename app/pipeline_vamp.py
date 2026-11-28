"""Motor Vamp d'AUTO CHORDS (F1): host, subprocess i detectors.

Extret de `app/pipeline.py`. No depén de Qt ni del model de clips. La façana
`app.pipeline` re-exporta els símbols públics.
"""
import csv
import math
import os
import subprocess
import tempfile
import wave

from app import bpm_unit, plataforma, tempo, tempo_map
from .pipeline_io import esborra_tmp

APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR = os.path.dirname(APP_DIR)
# Directoris dels plugins Vamp SEGONS EL SO (vegeu `app/plataforma.py`):
#   Linux   -> nnls-chroma-linux64-local + qm-vamp-plugins-linux64-local
#   Windows -> nnls-chroma-win64-local   + qm-vamp-plugins-win64-local
#   macOS   -> nnls-chroma-macos-local   + qm-vamp-plugins-macos-local
VAMP_DIRS = plataforma.dirs_plugins(PROJ_DIR)








def _vamp_env():
    env = dict(os.environ)
    env["VAMP_PATH"] = plataforma.path_env_vamp(VAMP_DIRS)
    return env


def run(cmd, log, cwd=None, timeout=600, silenci=False):
    """Executa una comanda externa. `timeout` evita penjaments indefinits.

    Sense timeout, si un subprocés es queda encallat (esperant stdin, un
    dispositiu d'àudio inexistent...) l'app i els tests es penjarien.
    """
    if not silenci:
        log("$ " + " ".join(cmd))
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=_vamp_env(),
                           cwd=cwd, timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f"  ⏱️ TIMEOUT ({timeout}s): {cmd[0]} no ha respost")
        raise
    if not silenci:
        for line in (p.stdout + p.stderr).splitlines():
            line = line.strip()
            if line and "Extracting features..." not in line:
                log("  " + line)
    if p.returncode != 0:
        # Inclou la cua de stderr: si el log és un no-op (p. ex. dins els tests)
        # la causa es perdia i només es veia "codi 1", sense cap pista.
        cua = [l.strip() for l in (p.stderr or "").splitlines() if l.strip()]
        raise RuntimeError(f"ha fallat: {cmd[0]} (codi {p.returncode})"
                           + (": " + " | ".join(cua[-3:]) if cua else ""))
    return p


def wav_info(path):
    with wave.open(path, "rb") as w:
        return {
            "canals": w.getnchannels(),
            "mostreig": w.getframerate(),
            "durada": w.getnframes() / w.getframerate(),
        }


def retalla_wav(origen, desti, inici, fi):
    """Copia el tram PCM16 `[inici, fi)` d'un WAV a `desti`.

    No re-mostreja ni converteix: conserva canals, mostreig i amplada. Els
    límits s'arredoneixen a fotograma i es retallen a la durada real.
    """
    with wave.open(origen, "rb") as w:
        sw, ch, sr, n = (w.getsampwidth(), w.getnchannels(),
                         w.getframerate(), w.getnframes())
        if sw != 2:
            raise ValueError("només wav PCM 16 bits")
        f0 = max(0, int(round(float(inici) * sr)))
        f1 = min(n, int(round(float(fi) * sr)))
        if f1 <= f0:
            raise ValueError("el tram és buit")
        w.setpos(f0)
        dades = w.readframes(f1 - f0)
    with wave.open(desti, "wb") as o:
        o.setnchannels(ch)
        o.setsampwidth(sw)
        o.setframerate(sr)
        o.writeframes(dades)
    return desti


# --- Host Vamp propi (vamp_host_local) ------------------------------------
# L'ÚNIC motor d'anàlisi: no arrossega Qt6/ICU/glib, només libc/libstdc++/
# sndfile. Vegeu eines/vamp_host.cpp.
HOST = os.path.join(PROJ_DIR, plataforma.NOM_HOST)   # .exe a Windows

# mida de finestra (step, block) per transform (els valors «de fàbrica» dels
# plugins a 44.1 kHz; s'escalen al mostreig real).
STEPS = {
    "vamp:nnls-chroma:chordino:simplechord": (2048, 16384),
    "vamp:nnls-chroma:chordino:loglikelihood": (2048, 16384),
    "vamp:nnls-chroma:chordino:chordnotes": (2048, 16384),
    "vamp:qm-vamp-plugins:qm-segmenter:segmentation": (8820, 26460),
    "vamp:qm-vamp-plugins:qm-tempotracker:tempo": (512, 1024),
    "vamp:qm-vamp-plugins:qm-tempotracker:beats": (512, 1024),
    "vamp:qm-vamp-plugins:qm-onsetdetector:onsets": (512, 1024),
    "vamp:qm-vamp-plugins:qm-barbeattracker:bars": (512, 1024),
    "vamp:qm-vamp-plugins:qm-barbeattracker:beats": (512, 1024),
}
def _cmd_host(transform, out_csv, wav, params=None):
    """Comanda per executar un transform amb el nostre host Vamp."""
    cmd = [HOST, "--plugin", transform.replace("vamp:", ""), "--csv", out_csv]
    st = STEPS.get(transform)
    if st:
        # Les mides de la taula son per 44100 Hz; els plugins les volen
        # escalades al mostreig real (p. ex. el barbeattracker vol 256 a
        # 22050 i 512 a 44100).
        try:
            sr = wav_info(wav)["mostreig"]
        except Exception:  # noqa: BLE001
            # fallback: si no puc llegir el mostreig, assumeixo 44100
            sr = 44100
        esc = (sr / 44100.0) if sr else 1.0
        stp = max(1, int(round(st[0] * esc)))
        blk = max(1, int(round(st[1] * esc)))
        cmd += ["--step", str(stp), "--block", str(blk)]
    for k, v in (params or {}).items():
        cmd += ["--param", f"{k}={v}"]
    cmd.append(wav)
    return cmd


def executa_transform(transform, out_csv, wav, log, params=None):
    """Executa un transform Vamp (host propi) i desa el CSV.

    Primer amb el step/block de la taula; si el plugin els refusa (depenen del
    mostreig), reintenta amb els seus valors preferits (sempre funcionen).
    """
    cmd = _cmd_host(transform, out_csv, wav, params)
    try:
        return run(cmd, log)
    except RuntimeError:
        if "--step" not in cmd:
            raise
        cmd2 = _cmd_host(transform, out_csv, wav, params)
        i = cmd2.index("--step")
        del cmd2[i:i + 4]                     # treu --step N --block M
        if log:
            log("  (step/block de la taula refusats; uso els del plugin)")
        return run(cmd2, log)


CHORDS_TRANSFORM = "vamp:nnls-chroma:chordino:simplechord"


def extract_chords(wav_path, out_csv, log, params=None):
    """Acords via Chordino (host propi; `params` son els parametres .n3)."""
    return executa_transform(CHORDS_TRANSFORM, out_csv, wav_path, log, params)


MOTORS_BPM = ("nostre", "qm", "consens")
MOTORS_ESTRUCTURA = ("qm",)


def _qm_valors(transform, wav_path, col=1, timeout=1800):
    """Valors numerics d'una columna d'un transform del qm."""
    d = tempfile.mkdtemp(prefix="ac_qm_")
    try:
        out = os.path.join(d, "x.csv")
        executa_transform(transform, out, wav_path, lambda *a: None)
        vals = []
        if os.path.exists(out):
            with open(out, newline="", encoding="utf-8") as f:
                for r in csv.reader(f):
                    try:
                        vals.append(float(r[col]))
                    except (ValueError, IndexError):
                        continue
        return vals
    finally:
        esborra_tmp([d])


def detecta_bpm_qm(wav_path, log=None):
    """BPM amb el qm-tempotracker (mediana dels valors per fotograma)."""
    import statistics
    vals = _qm_valors("vamp:qm-vamp-plugins:qm-tempotracker:tempo",
                      wav_path)
    if not vals:
        return None
    bpm = statistics.median(vals)
    if log:
        log(f"BPM (qm-tempotracker): {bpm:.1f}")
    return bpm


def detecta_bpm(wav_path, log, bpm_min=None, bpm_max=None, preferit=None,
                motor="nostre", beat_unit=None):
    """Estima el BPM d'una WAV (numpy pur, vegeu app/tempo.py).

    Substitueix l'antic metode basat en el beat tracker d'aubio, que
    s'enganxava a un pols erroni en trossos del tema (p. ex. amb silenci
    inicial o directes). El nou mesura la periodicitat real de la musica.
    `bpm_min`/`bpm_max`/`preferit` son opcionals (dialeg d'opcions).
    `beat_unit` convertix el pols detectat a negres/minut (De res 55→82,5
    amb negra amb punt); el nucli `tempo` no coneix el compàs.
    """
    if motor == "qm":
        bpm = detecta_bpm_qm(wav_path, log)
    elif motor == "consens":
        bpm = _bpm_consens(wav_path, log, bpm_min, bpm_max, preferit)
    else:
        kw = {}
        if bpm_min is not None:
            kw["bpm_min"] = bpm_min
        if bpm_max is not None:
            kw["bpm_max"] = bpm_max
        if preferit is not None:
            kw["preferit"] = preferit
        bpm = tempo.detecta_bpm(wav_path, log, **kw)
    if bpm is not None and beat_unit:
        bpm = bpm_unit.a_quarter(bpm, beat_unit)
    return bpm


def detecta_bpm_tram(wav_path, inici, fi, log, bpm_min=None, bpm_max=None,
                     preferit=None, context_s=None, beat_unit=None,
                     context_bpm=None):
    """BPM **dins d'un tram** (interval de segons), amb el motor intern.

    És la detecció local que usa el botó quan hi ha un tram de tempo
    seleccionat. El downbeat és l'inici del tram, per això no es busca un
    downbeat a part. `context_s`/`context_bpm` eviten el doble en trams curts;
    `beat_unit` convertix el pols detectat a negres/minut; `context_bpm` es
    rep en negres/minut i es convertix a la unitat de pols abans del gate.
    El motor qm/consens és global i no s'aplica ací.
    """
    kw = {}
    if bpm_min is not None:
        kw["bpm_min"] = bpm_min
    if bpm_max is not None:
        kw["bpm_max"] = bpm_max
    if preferit is not None:
        kw["preferit"] = preferit
    if context_s is not None:
        kw["context_s"] = float(context_s)
    if context_bpm is not None:
        cb = float(context_bpm)
        if beat_unit:
            cb /= bpm_unit.factor(beat_unit)
        kw["context_bpm"] = cb
    bpm = tempo.detecta_bpm(wav_path, log, inici=float(inici), fi=float(fi),
                            **kw)
    if bpm is not None and beat_unit:
        bpm = bpm_unit.a_quarter(bpm, beat_unit)
    return bpm


def detecta_bpm_tram_detallat(wav_path, inici, fi, log, bpm_min=None,
                              bpm_max=None, preferit=None, n=3,
                              context_s=None, beat_unit=None, context_bpm=None):
    """Com `detecta_bpm_tram`, però amb **alternatives i fiabilitat**.

    Retorna el diccionari de `tempo.detecta_bpm_candidats` (bpm, candidats,
    alternatives). El diàleg del guiat l'usa per a ensenyar les 3 millors
    opcions, com fa Logic amb les seues propostes.
    """
    kw = {}
    if bpm_min is not None:
        kw["bpm_min"] = bpm_min
    if bpm_max is not None:
        kw["bpm_max"] = bpm_max
    if preferit is not None:
        kw["preferit"] = preferit
    if context_s is not None:
        kw["context_s"] = float(context_s)
    if context_bpm is not None:
        cb = float(context_bpm)
        if beat_unit:
            cb /= bpm_unit.factor(beat_unit)
        kw["context_bpm"] = cb
    res = tempo.detecta_bpm_candidats(wav_path, log, inici=float(inici),
                                      fi=float(fi), n=n, **kw)
    if beat_unit and res.get("bpm") is not None:
        f = bpm_unit.factor(beat_unit)
        res["bpm"] = round(float(res["bpm"]) * f, 1)
        res["candidats"] = [(b * f, c) for b, c in res.get("candidats", [])]
        res["alternatives"] = [(b * f, c)
                               for b, c in res.get("alternatives", [])]
    return res


def detecta_bpm_detallat(wav_path, log, bpm_min=None, bpm_max=None,
                         preferit=None, n=3, beat_unit=None):
    """BPM del fitxer **sencer** amb alternatives (sense tros concret)."""
    kw = {}
    if bpm_min is not None:
        kw["bpm_min"] = bpm_min
    if bpm_max is not None:
        kw["bpm_max"] = bpm_max
    if preferit is not None:
        kw["preferit"] = preferit
    res = tempo.detecta_bpm_candidats(wav_path, log, n=n, **kw)
    if beat_unit and res.get("bpm") is not None:
        f = bpm_unit.factor(beat_unit)
        res["bpm"] = round(float(res["bpm"]) * f, 1)
        res["candidats"] = [(b * f, c) for b, c in res.get("candidats", [])]
        res["alternatives"] = [(b * f, c)
                               for b, c in res.get("alternatives", [])]
    return res


def detecta_tempo_per_trams(wav_path, log, durada, num=4, den=4,
                            cada_compassos=4, tolerancia=0.02,
                            bpm_min=None, bpm_max=None, preferit=None,
                            tightness=30.0, bpm=None, beat_unit=None):
    """Mapa de tempo complet: beats seguits + un BPM cada N compassos.

    Motor intern (numpy), pensat per a cançons amb **tempo variable**: cada
    bloc de `cada_compassos` compassos mesura el seu propi BPM i la frontera
    cau sempre en una línia de compàs. Retorna `(trams, bpm_base)`; el mapa
    ja compleix el contracte de compassos enters. L'alineació del primer beat
    és interna i no forma part del model.
    """
    kw = {}
    if bpm_min is not None:
        kw["bpm_min"] = bpm_min
    if bpm_max is not None:
        kw["bpm_max"] = bpm_max
    if preferit is not None:
        kw["preferit"] = preferit
    trams, _origen, base = tempo.mapa_tempo_automatic(
        wav_path, log, durada=durada, num=num, den=den,
        cada_compassos=cada_compassos, tolerancia=tolerancia,
        tightness=tightness, bpm=bpm, beat_unit=beat_unit, **kw)
    if trams:
        # Contracte §13.4: el detector pot deixar la cua amb N fraccionari
        # (l'últim tram s'allarga fins a la durada); s'arrodoneix N i es
        # recalcula el BPM abans de validar.
        trams, _ns, avisos_n = tempo_map.ajusta_compassos_sencers(
            trams, estricte=False)
        for aviso in avisos_n:
            log(f"mapa: {aviso}")
        try:
            trams = tempo_map.valida_i_normalitza_compassos(trams, durada)
        except ValueError as e:  # noqa: BLE001
            log(f"mapa: el resultat no complix el contracte ({e})")
            return [], base
    return trams, base


def mapa_tempo_de_beats(beats, durada, num=4, den=4, cada_compassos=4,
                        tolerancia=0.01, beat_unit=None,
                        permet_ultim_fraccionari=False, adaptatiu=False,
                        tolerancia_ms=25.0, min_compassos=2,
                        max_compassos=24, downbeats=None, encaix=False):
    """Construeix un mapa de trams a partir de **beats ja detectats**.

    És la meitat pura de «Detecta el tempo per trams». En mode fix agrupa els
    beats en blocs de `cada_compassos` compassos; en mode **adaptatiu**
    (`adaptatiu=True`) tria trams de durada variable amb una deriva màxima de
    `tolerancia_ms` (`tempo.beats_a_trams_adaptatiu`). En tots dos casos força
    un **N enter** per tram (excepte l'últim si `permet_ultim_fraccionari`).
    No toca la GUI ni desa res. Retorna `(trams, avisos)`; `([], avisos)` si
    no hi ha prou beats.
    """
    durada = float(durada or 0.0)
    beats = [float(t) for t in (beats or ())]
    if encaix:
        # Mateixa segmentació que la graella fixa, però el BPM de cada tram
        # s'ajusta per minimax als beats (no es deriva dels extrems).
        trams, _offset = tempo.beats_a_trams(
            beats, durada, num=int(num), den=int(den),
            cada_compassos=int(cada_compassos),
            tolerancia=float(tolerancia), offset=None, beat_unit=beat_unit,
            downbeats=downbeats)
        if trams:
            trams = tempo.refit_trams_minimax(trams, beats)
    elif adaptatiu:
        trams, _offset = tempo.beats_a_trams_adaptatiu(
            beats, durada, num=int(num), den=int(den),
            tolerancia_ms=float(tolerancia_ms),
            min_compassos=int(min_compassos),
            max_compassos=int(max_compassos), offset=None,
            beat_unit=beat_unit, downbeats=downbeats)
    else:
        trams, _offset = tempo.beats_a_trams(
            beats, durada, num=int(num), den=int(den),
            cada_compassos=int(cada_compassos),
            tolerancia=float(tolerancia), offset=None, beat_unit=beat_unit,
            downbeats=downbeats)
    if not trams:
        return [], []
    trams, _ns, avisos = tempo_map.ajusta_compassos_sencers(
        trams, estricte=False,
        permet_ultim_fraccionari=bool(permet_ultim_fraccionari))
    return trams, list(avisos)


def _normalitza_lead_in(lead_in, t0):
    """Retorna `(fi, bpm, num, den)` d'un lead-in ja calculat, o None."""
    if not lead_in:
        return None
    if isinstance(lead_in, dict):
        ini = lead_in.get("ini")
        fi = lead_in.get("fi")
        bpm = lead_in.get("bpm")
        num = lead_in.get("num")
        den = lead_in.get("den")
    else:
        ini = getattr(lead_in, "ini", None)
        fi = getattr(lead_in, "fi", None)
        bpm = getattr(lead_in, "bpm", None)
        num = getattr(lead_in, "num", None)
        den = getattr(lead_in, "den", None)
        if ini is None and isinstance(lead_in, (tuple, list)):
            try:
                ini, fi, bpm, num, den = lead_in[:5]
            except (ValueError, TypeError):
                return None
    try:
        ini, fi = float(ini), float(fi)
        bpm, num, den = float(bpm), int(num), int(den)
    except (TypeError, ValueError):
        return None
    if (abs(ini) > 1e-6 or fi <= 1e-9 or bpm <= 0 or num <= 0 or den <= 0
            or abs(fi - float(t0)) > 1e-3):
        return None
    return fi, bpm, num, den


def mapa_tempo_v2(beats, durada, num=4, den=4, beat_unit=None,
                  downbeats=None, t0=None, t1=None, tolerancia_ms=40.0,
                  tolerancia_bpm=1.0, min_compassos=2, max_compassos=None,
                  min_cobertura=0.95, permet_ultim_fraccionari=False,
                  pickup_meter=None, tail_meter=None,
                  meter_regions=None, lead_in=None):
    """Mapa de tempo amb el classificador **v2** (`tempo.classifica_i_segmenta`).

    És la versió per a l'app de la funció pura: retorna tuples
    `(ini, fi, bpm, num, den)` que cobreixen `[0, durada]`. El rang
    `t0`–`t1` és el dels marcadors d'anàlisi; el que hi ha abans és un pickup
    amb el primer BPM i el que hi ha després és una cua amb l'últim BPM.
    Els límits de compàs es validen amb `tempo_map` com la resta de mapes.

    Si es passa `meter_regions`, el compàs de l'usuari és la font de veritat:
    les fronteres de regió són talls obligatoris i les línies de compàs
    s'hi generen a partir dels beats. No s'infereix cap compàs; en canvi, un
    canvi de compàs no incrementa el nombre de trams de TEMPO, només dividix
    el clip final amb el compàs que l'usuari ha marcat.

    No toca la GUI ni desa res. Retorna `(trams, avisos)`.
    """
    durada = float(durada or 0.0)
    beats = [float(t) for t in (beats or ())]
    dbs = [float(t) for t in (downbeats or ())]
    if t0 is None:
        t0 = 0.0
    if t1 is None:
        t1 = durada
    try:
        t0 = max(0.0, min(float(t0), durada))
        t1 = max(0.0, min(float(t1), durada))
    except (TypeError, ValueError):
        t0, t1 = 0.0, durada
    if t1 <= t0:
        return [], ["v2: el rang dels marcadors és buit"]
    regs = (tempo.normalitza_regions_compas(
        meter_regions, durada, num=int(num), den=int(den),
        beat_unit=beat_unit) if meter_regions else [])
    avisos = []
    cuts = dbs
    if regs:
        cuts, avisos_c = tempo.talls_de_compas_usuari(
            beats, regs, t0, t1, beat_unit, durada)
        avisos.extend(avisos_c)
        if cuts is None:
            return [], avisos
    r = tempo.classifica_i_segmenta(
        beats, downbeats=cuts, num=int(num), den=int(den),
        beat_unit=beat_unit, t0=t0, t1=t1,
        tolerancia_ms=float(tolerancia_ms),
        tolerancia_bpm=float(tolerancia_bpm),
        min_compassos=int(min_compassos),
        max_compassos=(None if max_compassos is None
                       else int(max_compassos)),
        min_cobertura=float(min_cobertura))
    if r.get("estat") not in ("ESTABLE", "VARIABLE") or not r.get("trams"):
        mot = r.get("motiu") or r.get("estat") or "sense mapa"
        return [], [f"v2: {mot}"] + avisos
    if regs:
        raw = []
        for a, b, bpm in r["trams"]:
            for reg in regs:
                ini, fi, rnum, rden = reg[0], reg[1], reg[2], reg[3]
                lo = max(float(a), float(ini))
                hi = min(float(b), float(fi))
                if hi - lo > 1e-9:
                    raw.append((lo, hi, float(bpm), int(rnum), int(rden)))
        raw.sort(key=lambda t: (t[0], t[1]))
    else:
        raw = [(float(a), float(b), float(bpm), int(num), int(den))
               for (a, b, bpm) in r["trams"]]
    lead = _normalitza_lead_in(lead_in, t0)
    if lead is not None and raw and raw[0][0] > 1e-6:
        lfi, lbpm, lnum, lden = lead
        avisos.append(
            f"v2: lead-in 0–{lfi:.3f}s amb el BPM i compàs de l'usuari")
        raw.insert(0, (0.0, lfi, lbpm, lnum, lden))
    elif raw and raw[0][0] > 1e-6:
        avisos.append(
            f"v2: pickup 0–{raw[0][0]:.3f}s amb el primer BPM")
        if pickup_meter:
            pn, pd = int(pickup_meter[0]), int(pickup_meter[1])
        elif regs:
            pn, pd = int(regs[0][2]), int(regs[0][3])
        else:
            pn, pd = int(num), int(den)
        raw.insert(0, (0.0, raw[0][0], raw[0][2], pn, pd))
    if raw and durada - raw[-1][1] > 1e-6:
        avisos.append(
            f"v2: cua {raw[-1][1]:.3f}–{durada:.3f}s amb l'últim BPM")
        if tail_meter:
            tn, td = int(tail_meter[0]), int(tail_meter[1])
        elif regs:
            tn, td = int(regs[-1][2]), int(regs[-1][3])
        else:
            tn, td = int(num), int(den)
        raw.append((raw[-1][1], durada, raw[-1][2], tn, td))
    try:
        trams, _ns, avisos_n = tempo_map.ajusta_compassos_sencers(
            raw, estricte=False,
            permet_ultim_fraccionari=bool(permet_ultim_fraccionari))
        avisos.extend(f"mapa: {a}" for a in avisos_n)
        trams = tempo_map.valida_i_normalitza_compassos(
            trams, durada,
            permet_ultim_fraccionari=bool(permet_ultim_fraccionari))
    except (ValueError, TypeError) as e:  # noqa: BLE001
        return [], [f"v2: el mapa no complix el contracte ({e})"]
    return trams, avisos


def _bpm_consens(wav_path, log, bpm_min, bpm_max, preferit):
    """Consens: si el nostre motor i el qm coincideixen, confiança alta.

    Si difereixen mes d'un 4 %, guanya el nostre (afinat) i s'avisa.
    """
    kw = {}
    if bpm_min is not None:
        kw["bpm_min"] = bpm_min
    if bpm_max is not None:
        kw["bpm_max"] = bpm_max
    if preferit is not None:
        kw["preferit"] = preferit
    nostre = tempo.detecta_bpm(wav_path, log, **kw)
    qm = detecta_bpm_qm(wav_path, log)
    if not nostre:
        return qm
    if not qm:
        return nostre
    # coincideixen (mateix tempo o doble/meitat exactes)?
    ratio = max(nostre, qm) / min(nostre, qm)
    for r in (1.0, 2.0):
        if abs(ratio - r) < 0.045 * r:
            log(f"consens: els dos motors coincideixen ({nostre:.1f} / "
                f"{qm:.1f}) → {nostre:.1f}")
            return nostre
    log(f"⚠️ consens: els motors NO coincideixen (nostre {nostre:.1f} vs "
        f"qm {qm:.1f}) → em quedo el nostre")
    return nostre


# --- Queen Mary: onsets, bars, beats, key -----------------------------------
QM = {
    "onsets": "vamp:qm-vamp-plugins:qm-onsetdetector:onsets",
    "bars": "vamp:qm-vamp-plugins:qm-barbeattracker:bars",
    "beats": "vamp:qm-vamp-plugins:qm-barbeattracker:beats",
    "segments": "vamp:qm-vamp-plugins:qm-segmenter:segmentation",
}


def detecta_beats(wav_path, log=None):
    """Temps dels TEMPS (beats) detectats pel qm-barbeattracker (segons).

    El fa servir la inferència del mapa de tempo.
    """
    return qm_temps(QM["beats"], wav_path, log=log)


def qm_temps(transform, wav_path, params=None, log=None, timeout=1800):
    """Temps (primera columna) d'un transform QM, ordenats i sense duplicats.

    És l'**única** extracció QM de temps de l'app: la comparteixen la detecció
    de beats, els downbeats, el compàs 1 i els mapes de tempo. `params` són
    els paràmetres `.n3` opcionals (alpha, bpb…). Els temps es normalitzen a
    6 decimals perquè totes les rutes vegen exactament els mateixos instants.
    """
    d = tempfile.mkdtemp(prefix="ac_qm_")
    try:
        out = os.path.join(d, "x.csv")
        executa_transform(transform, out, wav_path, log or (lambda *a: None),
                          params)
        temps = []
        if os.path.exists(out):
            with open(out, newline="", encoding="utf-8") as f:
                for r in csv.reader(f):
                    try:
                        t = float(r[0])
                    except (ValueError, IndexError):
                        continue
                    if math.isfinite(t):
                        temps.append(round(t, 6))
        return sorted(set(temps))
    finally:
        esborra_tmp([d])


def detecta_compas1(wav_path, log=None):
    """Segon on cau el COMPÀS 1 (primer downbeat real de la cançó).

    Usa el qm: el **primer onset** marca l'inici de la música i el **primer
    bar** (downbeat) a partir d'aquí és el compàs 1. Al tema de 101 (9,5 s de
    silenci) dona 9,49 s — exacte. Retorna el segon (float) o None.
    """
    def _log(t):
        if log:
            log(t)
    ons = qm_temps(QM["onsets"], wav_path, log=_log)
    bars = qm_temps(QM["bars"], wav_path, log=_log)
    if not bars:
        _log("compàs 1: no he pogut detectar els compassos")
        return None
    inici = ons[0] if ons else 0.0
    marge = 0.35                       # tolerància (el bar pot caure just abans)
    cand = [b for b in bars if b >= inici - marge]
    compas = cand[0] if cand else bars[0]
    _log(f"compàs 1: {compas:.2f}s (inici de música {inici:.2f}s, "
         f"{len(bars)} compassos)")
    return compas


def extract_segments(wav_path, out_csv, log, params=None, motor="qm"):
    """Estructura via qm-segmenter (unic motor des de v0.5).

    El Segmentino s'ha retirat: el qm-segmenter el substitueix i, a mes, troba
    les repeticions (A...A). Format (inici, durada, index, etiqueta) -> fer_abc.
    """
    return executa_transform(QM["segments"], out_csv, wav_path, log)
