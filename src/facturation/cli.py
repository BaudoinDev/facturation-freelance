"""Commandes de contrôle et de génération, sans aucun envoi de mail."""

import argparse
from collections.abc import Sequence
from pathlib import Path
import sys

from .configuration import ErreurConfiguration, charger_configuration
from .generation import ErreurGeneration, generer_facture
from .lecture import ErreurTableur, lire_factures


def creer_parser():
    parser = argparse.ArgumentParser(prog="python -m facturation", description="Facturation de démonstration.")
    commandes = parser.add_subparsers(dest="commande", required=True)
    for nom, aide in (("verifier", "Contrôler un tableur."), ("generer", "Générer un PDF de démonstration.")):
        commande = commandes.add_parser(nom, help=aide)
        commande.add_argument("fichier", type=Path, help="Fichier .csv ou .xlsx.")
        commande.add_argument("--feuille", default="Factures", help="Onglet Excel (défaut : Factures).")
        if nom == "generer":
            commande.add_argument("--id", dest="identifiant", required=True, help="Identifiant source de la facture.")
            commande.add_argument("--config", type=Path, help="Fichier .env (défaut : celui du projet).")
    return parser


def afficher_bilan(options):
    resultat = lire_factures(options.fichier, feuille=options.feuille)
    print(f"Fichier : {options.fichier.name}")
    print(f"Factures valides : {len(resultat.factures)}")
    print(f"Lignes invalides : {resultat.lignes_invalides}")
    print(f"Lignes vides ignorées : {resultat.lignes_vides}")
    for erreur in resultat.erreurs:
        print(erreur)
    return resultat


def main(arguments: Sequence[str] | None = None) -> int:
    options = creer_parser().parse_args(arguments)
    try:
        resultat = afficher_bilan(options)
        if resultat.erreurs:
            print("Corrige les lignes signalées puis relance la vérification.")
            return 1
        if options.commande == "verifier":
            print("Validation réussie. Aucun fichier modifié, aucun email envoyé.")
            return 0
        selection = [f for f in resultat.factures if f.id_facture == options.identifiant]
        if not selection:
            print(f"Identifiant introuvable : {options.identifiant}.", file=sys.stderr)
            return 2
        sortie = generer_facture(selection[0], charger_configuration(options.config))
        print(f"PDF {sortie.action} : {sortie.numero}")
        print(f"Fichier PDF : {sortie.fichier}")
        print("Aucun email envoyé ; le statut du tableur reste inchangé.")
        return 0
    except ErreurTableur as erreur:
        print(f"Lecture impossible : {erreur}", file=sys.stderr)
    except (ErreurConfiguration, ErreurGeneration, OSError) as erreur:
        print(f"PDF impossible : {erreur}", file=sys.stderr)
    return 2
