"""Licenza, benvenuto e donazione di tk-tv.

tk-tv è software libero (AGPL-3.0) con tutte le funzioni per tutti: niente chiavi, niente Pro.
Qui restano la libreria comune (statistiche solo col consenso), la finestra di benvenuto,
le licenze dei componenti e l'invito discreto a offrire un caffè.
"""
from PySide6.QtWidgets import QApplication

from tktv import APP_TITLE, URL_SORGENTE, VERSION
from tktv.lingua import T
from tktv.ms_store import da_store
from tktv.util import resource_path

DONAZIONE = "https://pietrodefilippis.it/donazione/"

# responsabilità di liste e contenuti (Pietro, 25/10): nel benvenuto e sotto il campo del link
AVVISO_TITOLO = T("tk-tv è solo un lettore")
AVVISO_TESTO = T("Non contiene e non fornisce canali né liste. Sei l'unico responsabile delle liste e dei contenuti "
                 "che usi: usa solo canali che hai il diritto di vedere.")
AVVISO_FINE = T("Siamo contro la pirateria.")
AVVISO_LISTE = T("{0}: {1} {2}", AVVISO_TITOLO, AVVISO_TESTO[0].lower() + AVVISO_TESTO[1:], AVVISO_FINE)


def crea_licenza(versione):
    """La licenza sta nella cartella dati dell'utente (i test usano un profilo a parte)."""
    try:
        import os
        from tktv.tk_licenza import Licenza
        from tktv.util import app_data_dir
        return Licenza("tk-tv", versione, os.path.join(app_data_dir(), "licenza"))
    except Exception:
        return None


def licenza():
    return getattr(QApplication.instance(), "licenza", None)


def donazione():
    lic = licenza()
    try:
        return lic.info()["donazione"] if lic is not None else DONAZIONE
    except Exception:
        return DONAZIONE


def _logo():
    from tktv.icon import badge_pixmap
    return badge_pixmap(64, 18)


def cartella_licenze():
    """Cartella «licenze» del pacchetto (accanto a run.py su Windows, nelle risorse dell'app su Mac,
    in _internal dentro l'AppImage su Linux)."""
    return resource_path("licenze")


def benvenuto(parent=None):
    """Prima apertura: software libero, nessuna garanzia, privacy e consenso alle statistiche (una volta sola)."""
    try:
        from tktv.tk_licenza_qt import benvenuto as mostra
        if da_store():  # niente scorciatoie a servizi di terzi né aggiornamenti propri: li fa lo Store
            rete = T("Il link della tua lista resta solo su questo computer. In rete tk-tv contatta gli indirizzi "
                     "della tua lista (canali e loghi) e, solo se accetti le statistiche, pietrodefilippis.it.")
        else:
            rete = T("Il link della tua lista resta solo su questo computer. In rete tk-tv contatta gli indirizzi "
                     "della tua lista (canali e loghi), Google, DuckDuckGo e Twitch per le icone di «App e pay TV» "
                     "e pietrodefilippis.it per controllare gli aggiornamenti.")
        mostra(licenza(), APP_TITLE, URL_SORGENTE, parent=parent, logo=_logo(), righe_extra=(
            f"<b>{AVVISO_LISTE}</b>", rete))
    except Exception:
        pass


def mostra_licenze(parent=None):
    from tktv.tk_licenza_qt import LicenzeDialog
    LicenzeDialog(APP_TITLE, VERSION, URL_SORGENTE, cartella_licenze(), parent).exec()


def casella_statistiche():
    from tktv.tk_licenza_qt import casella_statistiche as crea
    return crea(licenza())


def invito(parent=None, puo_mostrare=None):
    """Invito al caffè all'avvio: la prima volta e poi al massimo una volta al mese (vedi tk_licenza_qt)."""
    try:
        from tktv.tk_licenza_qt import invito_caffe
        invito_caffe(licenza(), APP_TITLE, parent, _logo(), puo_mostrare)
    except Exception:
        pass
