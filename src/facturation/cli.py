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
from .journal import lire_evenements
from .horloge import date_traitement
from .relances import executer_relances


def creer_parser():
    parser = argparse.ArgumentParser(prog="python -m facturation", description="Facturation de démonstration.")
    commandes = parser.add_subparsers(dest="commande", required=True)
    aides = (("verifier", "Contrôler un tableur."), ("generer", "Générer un PDF."),
             ("envoyer", "Simuler ou envoyer une facture à une boîte de test."),
             ("relancer", "Traiter les relances de la journée."))
    journal = commandes.add_parser("journal", help="Afficher les actions conservées dans SQLite.")
    journal.add_argument("--config", type=Path, help="Fichier .env (défaut : celui du projet).")
    journal.add_argument("--id", dest="identifiant", help="Filtrer par identifiant de facture.")
    journal.add_argument("--limite", type=int, default=50, help="Nombre d'événements, entre 1 et 500.")
    for nom, aide in aides:
        commande = commandes.add_parser(nom, help=aide)
        commande.add_argument("fichier", type=Path, help="Fichier .csv ou .xlsx.")
        commande.add_argument("--feuille", default="Factures", help="Onglet Excel (défaut : Factures).")
        if nom != "verifier":
            commande.add_argument("--id", dest="identifiant", required=(nom != "relancer"), help="Identifiant source ; facultatif pour relancer.")
            commande.add_argument("--config", type=Path, help="Fichier .env (défaut : celui du projet).")
        if nom == "relancer":
            commande.add_argument("--date", type=date_argument, help="Date de démonstration AAAA-MM-JJ ; sinon date courante en France.")
        if nom in {"envoyer", "relancer"}:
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


def date_argument(valeur):
    from datetime import date
    import re
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", valeur):
            raise ValueError
        return date.fromisoformat(valeur)
    except ValueError:
        raise argparse.ArgumentTypeError("Date attendue au format AAAA-MM-JJ.") from None


def commande_relances(options, configuration) -> int:
    mail = charger_configuration_envoi(options.config, options.simulation)
    jour = date_traitement(options.config, options.date)
    resultats = executer_relances(
        options.fichier, jour, configuration, mail, options.feuille, options.identifiant,
    )
    print(f"Date de traitement : {jour.isoformat()}")
    for resultat in resultats:
        niveau = f" | niveau {resultat.niveau}" if resultat.niveau else ""
        print(f"{resultat.identifiant}{niveau} : {resultat.action} - {resultat.raison}")
        if resultat.apercu:
            print(f"Aperçu email : {resultat.apercu}")
        if resultat.avertissement:
            print(resultat.avertissement, file=sys.stderr)
    print(f"Relances simulées : {sum(r.action == 'simulée' for r in resultats)}")
    print(f"Relances envoyées : {sum(r.action == 'envoyée' for r in resultats)}")
    print(f"Factures ignorées : {sum(r.action == 'ignorée' for r in resultats)}")
    if any(r.action == "à vérifier" or r.avertissement for r in resultats):
        return 3
    return 2 if any(r.action == "erreur" for r in resultats) else 0


def main(arguments: Sequence[str] | None = None) -> int:
    options = creer_parser().parse_args(arguments)
    try:
        if options.commande == "journal":
            configuration = charger_configuration(options.config)
            evenements = lire_evenements(configuration.database, options.identifiant, options.limite)
            if not evenements:
                print("Le journal est vide.")
                return 0
            for evenement in evenements:
                facture = evenement["id_facture"] or "-"
                details = f" | {evenement['details']}" if evenement["details"] else ""
                print(f"{evenement['date_utc']} | {evenement['type_action']} | {facture} | "
                      f"{evenement['resultat']}{details}")
            return 0
        resultat = afficher_bilan(options)
        if resultat.erreurs:
            print("Corrige les lignes signalées puis relance la vérification.")
            return 1
        if options.commande == "verifier":
            print("Validation réussie. Aucun fichier modifié, aucun email envoyé.")
            return 0
        if options.commande == "relancer":
            return commande_relances(options, charger_configuration(options.config))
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
