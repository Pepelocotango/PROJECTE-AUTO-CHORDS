"""Façana dels diàlegs d'AUTO CHORDS.

Re-exporta els diàlegs i les opcions perquè `app.dialegs.X` continue
funcionant igual que abans.
"""
from .opcions import (  # noqa: F401
    AJUDA_CA, BEATS_DEFECTES, DEFECTES, FITXER_OPCIONS, NOMS_CA, VALORS_CA,
    carrega_opcions, desa_opcions,
)
from .dialeg_opcions import DialegOpcions  # noqa: F401
from .dialeg_troba import DialegTrobaReemplaca  # noqa: F401
from .dialeg_quantitza import DialegQuantitza  # noqa: F401
from .dialeg_tram_tempo import DialegTramTempo  # noqa: F401
from .dialeg_tempo_per_trams import (  # noqa: F401
    DialegTempoPerTrams, DialegProgresTempo,
)
from .dialeg_analitza_bpm import DialegAnalitzaBPM  # noqa: F401
from .dialeg_tall_qm import DialegTallQM  # noqa: F401
from .dialeg_quadratura import DialegQuadratura  # noqa: F401
from .dialeg_canvi_unitat import DialegCanviUnitat  # noqa: F401
from .dialeg_marcador_compas import DialegMarcadorCompas  # noqa: F401
from .dialeg_marcador import DialegMarcador  # noqa: F401

__all__ = [
    "DialegOpcions", "DialegTrobaReemplaca", "DialegQuantitza",
    "DialegTramTempo", "DialegTempoPerTrams", "DialegProgresTempo",
    "DialegAnalitzaBPM", "DialegTallQM", "DialegQuadratura",
    "DialegCanviUnitat", "DialegMarcadorCompas", "DialegMarcador",
    "DEFECTES", "BEATS_DEFECTES", "FITXER_OPCIONS", "NOMS_CA", "AJUDA_CA",
    "VALORS_CA", "carrega_opcions", "desa_opcions",
]
