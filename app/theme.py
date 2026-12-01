# Paleta simple centralitzada, amb 4 colors bàsics:
# 1) gris quasi negre
# 2) gris fosc
# 3) gris clar
# 4) blanc

BG = "#0f0f10"
BG_2 = "#17181a"
PANEL = "#1d1f22"
SURFACE = "#2a2c30"
SURFACE_2 = "#3a3d42"
BORDER = "#4d5056"
BORDER_SOFT = "#676b71"
TEXT = "#f3f4f6"
TEXT_SOFT = "#dfe3ea"
MUTED = "#a7acb5"
PRIMARY = "#dfe3ea"
PRIMARY_DARK = "#b8bec8"
PRIMARY_LIGHT = "#ffffff"
ACCENT = "#dfe3ea"
WARNING = "#dfe3ea"
DANGER = "#dfe3ea"
DISABLED = "#1e2024"

# --- Timeline i clips -------------------------------------------------------
# ACTIU  = el clip que SONA (segueix el cursor)  -> fons tenyit suau.
# SELECCIONAT = el clip que has CLICAT            -> vora gruixuda i brillant.
# Son estats independents: un clip pot estar actiu i seleccionat alhora.
TL_BG = "#0f1218"
TL_LANE_BG_A = "#1a1d23"
TL_LANE_BG_B = "#15181d"
TL_LANE_DIVIDER = "#2a2f37"
TL_RULER_TEXT = "#c4d0e2"
TL_WAVEFORM = "#8ab4f8"
TL_CURSOR = "#ff6b6b"
TL_RULER_BG = "#10131a"
TL_SCENE_BG = "#0f0f10"
TL_GUIDE = "#ffb26b"           # guia de snap / loop A-B (taronja suau)
TL_GRID_MEASURE = "#55677f"    # linia de compas
TL_GRID_PULSE = "#6f839e"      # pols musical (negra amb punt en 6/8)
TL_GRID_BEAT = "#3d4c60"       # linia de temps
TL_GRID_SUB = "#303a48"        # subdivisio
TL_BEAT_ONSET = "#c084fc"      # onsets detectats (lila; no confondre amb beats)
TL_WAVE_MID = "#2f3640"        # linia central de l'ona
CLIP_SECTION_BORDER = "#dfe7f5"
# Metrònom: color de l'estat activat (botó/acció)
METRO_ACTIU = "#ffb26b"
BLAU_INFO = "#38bdf8"          # missatges a la caixa d informacio
# Estat ENCES/APAGAT dels botons commutables.
# Base (apagat) = estil "Obre..." (gris). Actiu = BLAU; el mute i el
# metronom, pero, s'encenen en GROC per distingir-se de la resta.
ACTIU = "#2563eb"            # blau: boto actiu (loop, modes...)
ACTIU_HOVER = "#3b82f6"
ACTIU_DARK = "#1e40af"
ACTIU_TEXT = "#ffffff"
# (Els noms diuen «GROC» per història: el color ara és un TARONJA SUAU.)
ACTIU_GROC = "#ffb26b"       # taronja suau: mute i metronom actius
ACTIU_GROC_DARK = "#b36a2a"  # vora del mateix to
ACTIU_GROC_TEXT = "#1a1a1a"
CLIP_FILL = "#2e3844"          # clip normal
CLIP_BORDER = "#b8c7dc"
CLIP_TEXT = "#edf3ff"
CLIP_ACTIVE_FILL = "#1f5c3d"   # ACTIU: verd suau (sona)
CLIP_ACTIVE_TEXT = "#eafff3"
CLIP_SELECTED_BORDER = "#38bdf8"   # SELECCIONAT: cian brillant
CLIP_SELECTED_WIDTH = 3
CLIP_HANDLE = "#5b8dd6"
CLIP_HANDLE_SELECTED = "#38bdf8"
SECTION_FILLS = ("#3a4655", "#475a70", "#5d6f82", "#70849a", "#8996aa")
SECTION_TEXT = "#edf3ff"


def app_stylesheet():
    return f"""
QWidget {{
    background: {BG};
    color: {TEXT};
    font-size: 13px;
}}
QMainWindow, QDockWidget {{
    background: {BG};
    color: {TEXT};
}}
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    margin-top: 14px;
    padding-top: 10px;
    font-weight: 600;
    color: {TEXT};
    background: {BG_2};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    color: {TEXT_SOFT};
}}
QLabel#titol_guia {{
    color: {TEXT};
    font-size: 15px;
    font-weight: 700;
}}
QScrollArea#scroll_guia {{
    border: 0;
    background: transparent;
}}
QWidget#contingut_guia {{
    background: transparent;
}}
QFrame#targeta_guia {{
    background: {BG_2};
    border: 1px solid {BORDER};
    border-radius: 7px;
}}
QFrame#targeta_guia[recomanat="true"] {{
    background: {SURFACE};
    border: 2px solid {TL_GUIDE};
}}
QLabel#titol_targeta_guia {{
    color: {TEXT_SOFT};
    font-weight: 700;
}}
QLabel#badge_guia {{
    color: {TL_GUIDE};
    font-weight: 700;
}}
QLabel {{
    color: {TEXT};
}}
QLineEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QListWidget, QSlider {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
}}
QTextEdit#log {{
    font-family: monospace;
    font-size: 12px;
}}
/* Base de TOTS els botons = estil "Obre..." (gris) */
QPushButton {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {SURFACE_2};
}}
QPushButton:pressed {{
    background: {BORDER_SOFT};
}}
/* Accio principal (Analitza): es queda destacada en blanc */
QPushButton#principal {{
    background: {PRIMARY_LIGHT};
    color: {BG};
    border: 1px solid {PRIMARY_DARK};
    font-weight: 700;
}}
QPushButton#principal:hover {{
    background: {PRIMARY};
}}
QPushButton:disabled {{
    background: {DISABLED};
    color: {MUTED};
    border: 1px solid {BORDER};
}}
QPushButton#secundari {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    font-weight: 500;
}}
QPushButton#secundari:hover {{
    background: {SURFACE_2};
}}
/* --- Botons commutables: APAGAT (gris) vs ENCES (blau/groc) --- */
QPushButton:checked {{
    background: {ACTIU};
    color: {ACTIU_TEXT};
    border: 2px solid {ACTIU_DARK};
    font-weight: 700;
}}
QPushButton:checked:hover {{ background: {ACTIU_HOVER}; }}
QPushButton:checked:pressed {{ background: {ACTIU_DARK}; }}
QPushButton#metro:checked, QPushButton#mute:checked {{
    background: {ACTIU_GROC};
    color: {ACTIU_GROC_TEXT};
    border: 2px solid {ACTIU_GROC_DARK};
}}
QProgressBar {{
    border: 1px solid {BORDER};
    border-radius: 5px;
    background: {SURFACE};
    color: {TEXT};
    height: 14px;
}}
QProgressBar::chunk {{
    background: {PRIMARY_LIGHT};
}}
QSlider::groove:horizontal {{
    background: {SURFACE_2};
    height: 6px;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {PRIMARY_LIGHT};
    border: 1px solid {PRIMARY_DARK};
    width: 14px;
    margin: -4px 0;
    border-radius: 7px;
}}
QToolTip {{
    background: {BG_2};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 6px 8px;
    border-radius: 5px;
}}
"""


def visor_stylesheet():
    return f"""
QWidget {{
    background: {BG};
    color: {TEXT};
}}
QMainWindow {{ background: {BG}; }}
QPushButton {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 10px;
    font-weight: 600;
}}
QPushButton:hover {{ background: {SURFACE_2}; }}
QPushButton:pressed {{ background: {BORDER_SOFT}; }}
QPushButton:hover {{ background: {SURFACE_2}; }}
QPushButton:checked {{
    background: {ACTIU}; color: {ACTIU_TEXT};
    border: 2px solid {ACTIU_DARK}; font-weight: 700;
}}
QPushButton#metro:checked, QPushButton#mute:checked {{
    background: {ACTIU_GROC}; color: {ACTIU_GROC_TEXT};
    border: 2px solid {ACTIU_GROC_DARK};
}}
QPushButton:disabled {{ background: {DISABLED}; color: {MUTED}; }}
QListWidget, QTextEdit, QSlider, QLabel {{
    background: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 4px;
}}
QSlider::handle:horizontal {{ background: {PRIMARY_LIGHT}; border: 1px solid {PRIMARY_DARK}; }}
QSlider::groove:horizontal {{ background: {SURFACE_2}; height: 6px; }}
QToolTip {{
    background: {BG_2};
    color: {TEXT};
    border: 1px solid {PRIMARY};
    padding: 6px;
}}
"""
