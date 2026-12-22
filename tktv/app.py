"""Avvio dell'applicazione."""
import os
import sys
import time
import traceback

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from tktv import APP_NAME, APP_TITLE, VERSION
from tktv.lingua import LINGUA, T
from tktv.ms_store import da_store
from tktv.util import IS_LINUX, LINUX_DESKTOP_ID, app_data_dir


def _install_excepthook():
    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(os.path.join(app_data_dir(), "errori.log"), "a", encoding="utf-8") as fh:
                fh.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] v{VERSION}\n{text}")
        except OSError:
            pass
        if QApplication.instance() is not None:
            QMessageBox.warning(None, APP_TITLE, T("Si è verificato un errore imprevisto.\n\n"
                                                   "Il dettaglio è stato salvato in errori.log."))
        else:
            sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


def _refresh_install():
    """Collegamenti e «App installate» allineati alla versione appena arrivata con l'aggiornamento."""
    import threading

    def work():
        try:
            from tktv.zipsetup import refresh_after_update
            refresh_after_update()
        except Exception:
            pass  # non deve mai impedire l'uso dell'app

    threading.Thread(target=work, daemon=True).start()


def _linux_menu():
    """Linux: voce nel menu delle applicazioni con l'icona (solo dall'AppImage; si corregge se il file si sposta)."""
    import threading

    def work():
        try:
            from tktv.util import install_linux_menu
            install_linux_menu()
        except Exception:
            pass  # non deve mai impedire l'uso dell'app

    threading.Thread(target=work, daemon=True).start()


def main():
    if "--warm-vlc" in sys.argv:
        from tktv.engine import warm_cli
        sys.exit(warm_cli())
    if da_store() and any(a in sys.argv for a in ("--install-zip", "--uninstall", "--update-test")):
        sys.exit(0)  # versione dello Store: installazione, disinstallazione e aggiornamenti li fa Windows
    if "--install-zip" in sys.argv:
        from tktv.zipsetup import run as install_from_zip
        sys.exit(install_from_zip(sys.argv))
    if "--uninstall" in sys.argv:
        from tktv.uninstall import run as uninstall
        sys.exit(uninstall())
    if "--update-test" in sys.argv:
        from tktv.updater import cli_update_test
        sys.exit(cli_update_test(sys.argv))
    if "--selftest-video" in sys.argv:
        from tktv.selftest_video import run as selftest_video
        sys.exit(selftest_video(sys.argv))
    if "--prova-store" in sys.argv:
        from tktv.prova_store import run as prova_store
        i = sys.argv.index("--prova-store")
        sys.exit(prova_store(sys.argv[i + 1], sys.argv[i + 2]))

    _install_excepthook()
    app, win = build(sys.argv)

    if "--selftest" in sys.argv:
        # verifica del pacchetto: avvia libVLC, salva uno screenshot della finestra ed esce
        out = sys.argv[sys.argv.index("--selftest") + 1]
        win.move(-4000, -4000)
        win.resize(1280, 800)
        win.show()

        def finish():
            from tktv import engine
            ok = True
            try:
                engine.instance().media_player_new().release()
            except Exception as exc:
                ok = False
                with open(out + ".err", "w", encoding="utf-8") as fh:
                    fh.write(str(exc))
            if ok:
                win.grab().save(out)
            app.quit()

        QTimer.singleShot(3000, finish)
        sys.exit(app.exec())

    win.show()
    from tktv import engine
    engine.warm_up_async()
    if sys.platform == "win32" and not da_store():  # nello Store collegamenti e «App installate» li fa Windows
        QTimer.singleShot(2000, _refresh_install)
    if da_store():  # nello Store Windows non mette l'icona sul desktop: la crea il programma, una volta sola
        def icona_desktop():
            from tktv import tk_icona_store
            tk_icona_store.primo_avvio("tk-tv", "tk-tv - Lettore di liste M3U")
        QTimer.singleShot(3000, icona_desktop)
    if IS_LINUX:
        QTimer.singleShot(1500, _linux_menu)
    from tktv import pro

    def dopo_il_benvenuto():
        # benvenuto (una volta sola) con la finestra già visibile: aggiornamenti e statistiche solo dopo la risposta
        pro.benvenuto(win)
        # controllo aggiornamenti in background (al massimo ogni 12 ore)
        QTimer.singleShot(5000, win.updates.check)
        # segnale giornaliero in sottofondo: parte solo se l'utente ha detto sì alle statistiche
        if getattr(app, "licenza", None) is not None:
            QTimer.singleShot(6000, app.licenza.avvia)
        # invito al caffè: mai sopra un canale che si sta guardando
        pro.invito(win, lambda: not win.is_playing())

    QTimer.singleShot(0, dopo_il_benvenuto)
    sys.exit(app.exec())


def build(argv):
    """Crea QApplication e finestra principale (usato anche dai test)."""
    if sys.platform == "win32" and not da_store():  # nel pacchetto dello Store l'identità la dà Windows
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TecnikGeek.tk-tv-player")
        except Exception:
            pass

    if IS_LINUX:
        from tktv import tk_linux
        tk_linux.scegli_xwayland()  # XWayland: il video di VLC e i comandi sopra hanno bisogno di finestre X11

    app = QApplication(argv)
    if IS_LINUX:
        from tktv.tk_linux_qt import instrada_link
        app.setDesktopFileName(LINUX_DESKTOP_ID)  # la barra delle applicazioni trova icona e nome dal .desktop
        # i link (contatti, caffè, app e pay TV) si aprono con l'ambiente del sistema, non con quello del pacchetto
        instrada_link(app)
    # licenza prima della finestra: consenso alle statistiche, benvenuto e invito al caffè la leggono
    from tktv import pro
    app.licenza = pro.crea_licenza(VERSION)
    # Linux: il nome diventa la classe WM_CLASS della finestra X11, che deve essere quella del file .desktop (tk-tv)
    # per avere l'icona giusta nella barra; le impostazioni su Linux hanno un percorso loro (store.py)
    app.setApplicationName(LINUX_DESKTOP_ID if IS_LINUX else APP_NAME)
    app.setOrganizationName("TecnikGeek")
    app.setApplicationDisplayName(APP_TITLE)
    app.setStyle("Fusion")
    # dialoghi standard di Qt (pulsanti OK/Annulla, scelta del file…) nella lingua del programma
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    from tktv.util import resource_path
    translator = QTranslator(app)
    qt = "qtbase_" + {"zh": "zh_CN"}.get(LINGUA, LINGUA)
    QLocale.setDefault(QLocale(qt[7:]))
    if translator.load(qt, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) \
            or translator.load(qt, resource_path("assets")):  # programma compilato per lo Store
        app.installTranslator(translator)
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    except Exception:
        pass

    from tktv.icon import app_icon
    from tktv.mainwindow import MainWindow
    from tktv import style as S
    from tktv.style import QSS

    S.load_fonts()
    font = S.ui_font()
    font.setPixelSize(15)
    app.setFont(font)
    from tktv.tk_licenza_qt import stile_caselle_globale
    app.setStyleSheet(QSS + stile_caselle_globale())
    app.setWindowIcon(app_icon())
    return app, MainWindow()
