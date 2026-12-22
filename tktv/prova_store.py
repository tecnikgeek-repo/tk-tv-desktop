"""Collaudo della versione Store dentro il suo pacchetto: run.py --prova-store <prima|dopo> <cartella>.

Scrive <fase>.json nella cartella. Lo usa .github/workflows/store-prova.yml."""
import json
import os
import time
import traceback


def run(fase, cartella):
    from tktv import VERSION, engine, lingua, ms_store, playlist
    from tktv.channels import APP_ESTERNE
    from tktv.store import Store
    from tktv.util import app_data_dir
    esito = {"fase": fase, "versione": VERSION}

    def prova(nome, f):
        try:
            esito[nome] = f()
        except Exception:
            esito[nome] = "ERRORE " + traceback.format_exc()[-700:]

    prova("da_store", ms_store.da_store)
    prova("id_app", ms_store.id_app)
    prova("eseguibile", ms_store.eseguibile)

    def icona():
        from tktv import tk_icona_store
        if not tk_icona_store.id_app():
            return False
        f = tk_icona_store.crea("tk-tv-prova", "prova")
        ok = os.path.isfile(f)
        if ok:
            os.remove(f)
        return ok
    prova("icona_desktop", icona)
    prova("niente_servizi_di_terzi", lambda: not APP_ESTERNE)
    prova("certificati", lambda: len(playlist._ssl_context().get_ca_certs()) > 50)
    s = Store()
    # dati di chi usava già la versione scaricata dal sito: li scrive il workflow prima di installare
    prova("lista_della_versione_zip", lambda: s.playlist_url == "http://127.0.0.1:9/prova.m3u")
    prova("canali_della_versione_zip", lambda: [c.name for c in playlist.load_cache()][:1] == ["Canale ZIP"])
    prova("resta_in_italiano", lambda: lingua.scelta() == "it")
    segno = os.path.join(app_data_dir(), "prova-store.txt")
    if fase == "prima":
        def scrivi():
            with open(segno, "w", encoding="utf-8") as fh:
                fh.write("àèìòù")
            s.toggle_favorite("Preferito Store")
            s.settings.sync()
            return os.path.isfile(segno)
        prova("scrive_dati", scrivi)
    else:
        prova("dati_conservati", lambda: open(segno, encoding="utf-8").read() == "àèìòù" and "Preferito Store" in s.favorites)

    def scalda():
        """I processi che preparano i plugin partono anche dentro il pacchetto."""
        engine.warm_up_async()
        return len(engine._warm_procs) == engine.WIN_WARM_PROCS and all(p.wait(90) == 0 for p in engine._warm_procs)
    prova("prepara_plugin", scalda)

    def motore():
        t = time.time()
        engine.instance().media_player_new().release()
        esito["motore_ms"] = round((time.time() - t) * 1000)
        return True
    prova("motore_video", motore)
    with open(os.path.join(cartella, fase + ".json"), "w", encoding="utf-8") as fh:
        json.dump(esito, fh, ensure_ascii=False, indent=1)
    return 0
