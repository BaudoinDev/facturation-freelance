"""Commandes de vérification, génération et envoi de démonstration."""

import argparse
from collections.abc import Sequence
from pathlib import Path
import sqlite3
import sys

from .configuration import ErreurConfiguration, charger_configuration
from .configuration_email import charger_configuration_envoi
from .envoi import envoyer_facture
from .erreurs_envoi import EnvoiIncertain, ErreurEnvoi
from .generation import ErreurGeneration, generer_facture
from .lecture import ErreurTableur, lire_factures


def creer_parser():
    parser = argparse.ArgumentParser(prog="python -m facturation", description="Facturation de démonstration.")
    commandes = parser.add_subparsers(dest="commande", required=True)
    aides = (("verifier", "Contrôler un tableur."), ("generer", "Générer un PDF."),
             ("envoyer", "Simuler ou envoyer une facture à une boîte de test."))
    for nom, aide in aides:
        commande = commandes.add_parser(nom, help=aide)
        commande.add_argument("fichier", type=Path, help="Fichier .csv ou .xlsx.")
        commande.add_argument("--feuille", default="Factures", help="Onglet Excel (défaut : Factures).")
        if nom != "verifier":
            commande.add_argument("--id", dest="identifiant", required=True, help="Identifiant source.")
            commande.add_argument("--config", type=Path, help="Fichier .env (défaut : celui du projet).")
        if nom == "envoyer":
            modes = commande.add_mutually_exclusive_group()
            modes.add_argument("--dry-run", dest="simulation", action="store_const", const=True, help="Simuler sans connexion SMTP.")
            modes.add_argument("--reel", dest="simulation", action="store_const", const=False, help="Envoyer uniquement vers SMTP_TEST_RECIPIENT.")
            commande.set_defaults(simulation=None)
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


def commande_envoi(options, facture, configuration) -> int:
    mail = charger_configuration_envoi(options.config, options.simulation)
    resultat = envoyer_facture(facture, configuration, mail, options.fichier, options.feuille)
    print(f"Envoi : {resultat.action}")
    if resultat.numero:
        print(f"Facture : {resultat.numero}")
    if resultat.destinataire:
        print(f"Destinataire de test : {resultat.destinataire}")
    if resultat.message is not None:
        print("Simulation : aucune connexion SMTP et aucun statut modifié.")
        print(f"Objet : {resultat.message['Subject']}")
        print(f"Pièce jointe : {resultat.numero}.pdf")
        print(resultat.message.get_body(preferencelist=("plain",)).get_content())
        print(f"Aperçu email : {resultat.apercu}")
    if resultat.action == "envoyé":
        print("Message accepté par le serveur SMTP. Consulte la boîte de test pour confirmer sa réception.")
    if resultat.avertissement:
        print(resultat.avertissement, file=sys.stderr)
        return 3
    return 0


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
        configuration = charger_configuration(options.config)
        if options.commande == "envoyer":
            return commande_envoi(options, selection[0], configuration)
        sortie = generer_facture(selection[0], configuration)
        print(f"PDF {sortie.action} : {sortie.numero}")
        print(f"Fichier PDF : {sortie.fichier}")
        print("Aucun email envoyé ; le statut du tableur reste inchangé.")
        return 0
    except EnvoiIncertain as erreur:
        print(f"Envoi à vérifier : {erreur}", file=sys.stderr)
        return 3
    except ErreurTableur as erreur:
        print(f"Lecture impossible : {erreur}", file=sys.stderr)
    except (ErreurConfiguration, ErreurGeneration, ErreurEnvoi, OSError) as erreur:
        print(f"Action impossible : {erreur}", file=sys.stderr)
    except sqlite3.Error:
        print("Registre SQLite indisponible : aucun renvoi automatique, vérifie le suivi.", file=sys.stderr)
        return 3
    return 2
