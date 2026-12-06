"""Lance une boîte SMTP locale : python scripts/serveur_smtp_test.py --preparer-demo."""

import argparse
from pathlib import Path
import sys
from threading import Event

from aiosmtpd.controller import Controller

from facturation.configuration import RACINE
from facturation.smtp_local import BoiteLocale, preparer_demo_locale


def main() -> int:
    parser = argparse.ArgumentParser(description="Recevoir localement les emails de test, sans relais Internet.")
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--dossier", type=Path, default=RACINE / "runtime/boite_test")
    parser.add_argument("--preparer-demo", action="store_true")
    options = parser.parse_args()
    if not 1 <= options.port <= 65535:
        parser.error("Le port doit être compris entre 1 et 65535.")
    dossier = options.dossier.resolve()
    if options.preparer_demo:
        tableur, configuration = preparer_demo_locale(dossier, options.port)
        print(f"Tableur privé : {tableur}", flush=True)
        print(f"Configuration de test : {configuration}", flush=True)
    boite = BoiteLocale(dossier / "messages")
    controleur = Controller(boite, hostname="127.0.0.1", port=options.port, ready_timeout=5)
    try:
        controleur.start()
    except OSError:
        print("Port SMTP local indisponible : choisis un autre port avec --port.", file=sys.stderr)
        return 2
    print(f"Serveur SMTP local prêt : 127.0.0.1:{options.port}. Arrêt : Ctrl+C.", flush=True)
    try:
        Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        controleur.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
