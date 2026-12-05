"""Commande de contrôle : lecture seule, sans génération PDF ni envoi."""

import argparse
from collections.abc import Sequence
from pathlib import Path
import sys

from .lecture import ErreurTableur, lire_factures


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m facturation", description="Contrôler un tableur de factures.",
    )
    commandes = parser.add_subparsers(dest="commande", required=True)
    verifier = commandes.add_parser("verifier", help="Signaler les lignes incorrectes.")
    verifier.add_argument("fichier", type=Path, help="Fichier .csv ou .xlsx à contrôler.")
    verifier.add_argument("--feuille", default="Factures", help="Onglet Excel (défaut : Factures).")
    options = parser.parse_args(arguments)
    try:
        resultat = lire_factures(options.fichier, feuille=options.feuille)
    except ErreurTableur as erreur:
        print(f"Lecture impossible : {erreur}", file=sys.stderr)
        return 2
    print(f"Fichier : {options.fichier.name}")
    print(f"Factures valides : {len(resultat.factures)}")
    print(f"Lignes invalides : {resultat.lignes_invalides}")
    print(f"Lignes vides ignorées : {resultat.lignes_vides}")
    for erreur in resultat.erreurs:
        print(erreur)
    if resultat.erreurs:
        print("Corrige les lignes signalées puis relance la vérification.")
        return 1
    print("Validation réussie. Aucun fichier modifié, aucun email envoyé.")
    return 0
