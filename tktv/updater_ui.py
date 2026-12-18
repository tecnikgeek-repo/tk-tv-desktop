"""Interfaccia degli aggiornamenti: controllo in background e finestra di aggiornamento."""
import html
import os
import sys
import time

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout

from tktv import APP_TITLE, VERSION
from tktv import style as S
from tktv.lingua import T, data
from tktv.ms_store import da_store
from tktv.updater import (
    CHECK_INTERVAL, MANIFEST_URL, apply_update, asset_for, download, download_dir, fetch_manifest, install_kind,
    is_newer,
)
from tktv.util import human_size


def _data(testo):
    """Data del manifest (AAAA-MM-GG) come si scrive nella lingua del programma."""
    try:
        return data(time.strptime(str(testo)[:10], "%Y-%m-%d"))
    except ValueError:
        return str(testo)


class CheckThread(QThread):
    checked = Signal(object, str)

    def __init__(self, url=MANIFEST_URL, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        import urllib.error
        try:
            self.checked.emit(fetch_manifest(self.url), "")
        except urllib.error.HTTPError as exc:
            # il server risponde: la connessione c'è, è il file degli aggiornamenti che manca o non va
            self.checked.emit(None, T("Il server degli aggiornamenti non risponde correttamente (errore {0}).\n"
                                      "Riprova più tardi.", exc.code))
        except Exception:
            self.checked.emit(None, T("Verifica la connessione a internet."))


class DownloadThread(QThread):
    progress = Signal(float, float)
    ok = Signal(str)
    failed = Signal(str)

    def __init__(self, url, dest, sha256, parent=None):
        super().__init__(parent)
        self.url, self.dest, self.sha256 = url, dest, sha256
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            download(self.url, self.dest, self.sha256, lambda d, t: self.progress.emit(float(d), float(t)),
                     lambda: self._cancel)
            self.ok.emit(self.dest)
        except InterruptedError:
            self.failed.emit("")
        except Exception:
            self.failed.emit(T("Download non riuscito: controlla la connessione e riprova."))


class UpdateDialog(QDialog):
    def __init__(self, window, manifest):
        super().__init__(window)
        self.window = window
        self.manifest = manifest
        self.asset = asset_for(manifest)
        self.thread = None
        new = manifest["version"]
        self.setWindowTitle(T("Aggiornamento disponibile"))
        self.setMinimumWidth(480)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(12)
        title = QLabel(f"<div style='font-size:17px;font-weight:800'>{T('È disponibile {0} {1}', APP_TITLE, html.escape(new))}"
                       f"</div><div style='color:{S.GRAY300}'>{T('Stai usando la versione {0}', VERSION)}"
                       + (" · " + T("pubblicata il {0}", html.escape(_data(manifest["date"]))) if manifest.get("date") else "")
                       + "</div>")
        lay.addWidget(title)

        notes = manifest.get("notes") or []
        if notes:
            items = "".join(f"<li>{html.escape(str(n))}</li>" for n in notes)
            box = QLabel(f"<b>{T('Novità')}</b><ul style='margin-left:-18px'>{items}</ul>")
            box.setWordWrap(True)
            box.setStyleSheet(f"background:{S.NAVY2}; border-radius:10px; padding:10px;")
            lay.addWidget(box)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.hide()
        lay.addWidget(self.bar)
        self.status = QLabel("")
        self.status.setObjectName("soft")
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.skip_btn = QPushButton(T("Salta questa versione"))
        self.skip_btn.setObjectName("flat")
        self.later_btn = QPushButton(T("Più tardi"))
        self.update_btn = QPushButton(T("Aggiorna ora"))
        self.update_btn.setObjectName("accent")
        self.update_btn.setDefault(True)
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        row.addWidget(self.later_btn)
        row.addWidget(self.update_btn)
        lay.addLayout(row)

        self.skip_btn.clicked.connect(self._skip)
        self.later_btn.clicked.connect(self._later)
        self.update_btn.clicked.connect(self._start)
        if self.asset is None:
            self.update_btn.setEnabled(False)
            self.status.setText(T("Questa versione non è ancora disponibile per {0}.", "Mac" if sys.platform == "darwin"
                                  else "Linux" if sys.platform.startswith("linux") else "Windows"))

    def _skip(self):
        self.window.store.settings.setValue("update/skip_version", self.manifest["version"])
        self.reject()

    def _later(self):
        if self.thread is not None:
            self.thread.cancel()
            self.thread.wait(3000)
        self.reject()

    def _start(self):
        if install_kind() is None:
            QMessageBox.information(self, APP_TITLE, T("Stai usando la versione di sviluppo di tk-tv: l'aggiornamento "
                                                       "automatico funziona solo con la versione installata."))
            return
        self.update_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.later_btn.setText(T("Annulla"))
        self.bar.show()
        self.bar.setRange(0, 0)
        self.status.setText(T("Download in corso…"))
        name = os.path.basename(self.asset["url"].split("?")[0])
        self.thread = DownloadThread(self.asset["url"], os.path.join(download_dir(), name), self.asset.get("sha256"), self)
        self.thread.progress.connect(self._progress)
        self.thread.ok.connect(self._downloaded)
        self.thread.failed.connect(self._failed)
        self.thread.start()

    def _progress(self, done, total):
        if total > 0:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.status.setText(T("Download in corso… {0} di {1}", human_size(done), human_size(total)))
        else:
            self.status.setText(T("Download in corso…") + " " + human_size(done))

    def _downloaded(self, path):
        self.status.setText(T("Installazione dell'aggiornamento…"))
        self.later_btn.setEnabled(False)
        try:
            apply_update(path, new_version=self.manifest["version"])
        except Exception:
            self._failed(T("Non riesco a installare l'aggiornamento: riprova più tardi."))
            return
        QTimer.singleShot(300, QApplication.instance().quit)

    def _failed(self, message):
        self.bar.hide()
        self.update_btn.setEnabled(True)
        self.skip_btn.setEnabled(True)
        self.later_btn.setEnabled(True)
        self.later_btn.setText(T("Più tardi"))
        self.thread = None
        if message:
            self.status.setText("")
            QMessageBox.warning(self, APP_TITLE, T("Aggiornamento non riuscito:\n{0}", message))
        else:
            self.status.setText(T("Download annullato."))


class UpdateManager:
    """Collega il controllo aggiornamenti alla finestra principale."""

    def __init__(self, window):
        self.window = window
        self.thread = None
        self.manifest = None

    def check(self, manual=False):
        if da_store():
            return  # la versione dello Store la aggiorna Windows
        settings = self.window.store.settings
        if not manual:
            last = settings.value("update/last_check", 0, type=float)
            if time.time() - last < CHECK_INTERVAL:
                cached = settings.value("update/available", "", type=str)
                if cached and is_newer(cached):
                    self.window.show_update_button(cached)
                return
        if self.thread is not None and self.thread.isRunning():
            return
        self.thread = CheckThread(parent=self.window)
        self.thread.checked.connect(lambda m, err: self._checked(m, err, manual))
        self.thread.start()

    def _checked(self, manifest, error, manual):
        settings = self.window.store.settings
        if manifest is None:
            if manual:
                QMessageBox.warning(self.window, APP_TITLE, T("Impossibile controllare gli aggiornamenti.\n{0}", error))
            return
        settings.setValue("update/last_check", time.time())
        version = str(manifest["version"])
        if not is_newer(version):
            settings.setValue("update/available", "")
            self.window.show_update_button(None)
            if manual:
                QMessageBox.information(self.window, APP_TITLE, T("Hai già l'ultima versione di tk-tv ({0}).", VERSION))
            return
        self.manifest = manifest
        settings.setValue("update/available", version)
        self.window.show_update_button(version)
        skipped = settings.value("update/skip_version", "", type=str) == version
        # mai interrompere la visione con una finestra: resta il tasto verde in alto
        if manual or (not skipped and not self.window.is_playing() and QApplication.activeModalWidget() is None):
            self.show_dialog()

    def show_dialog(self):
        if self.manifest is None:
            self.check(manual=True)
            return
        UpdateDialog(self.window, self.manifest).exec()
