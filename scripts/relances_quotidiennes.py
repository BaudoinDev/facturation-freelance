"""Point d'entrée pour une exécution quotidienne par le planificateur du système."""

import argparse
from pathlib import Path

from facturation.cli import main as commande
from facturation.configuration import RACINE
from facturation.horloge import parametres_locaux


def main() -> int:
    parser = argparse.ArgumentParser(description="Lancer une fois les relances de la journée.")
    parser.add_argument("--config", type=Path, default=RACINE / ".env")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--reel", action="store_true")
    options = parser.parse_args()
    valeurs, base = parametres_locaux(options.config)
    source = (base / (valeurs.get("INPUT_FILE") or "data/factures_demo.xlsx")).resolve()
    arguments = ["relancer", str(source), "--config", str(options.config)]
    if options.dry_run:
        arguments.append("--dry-run")
    elif options.reel:
        arguments.append("--reel")
    return commande(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
