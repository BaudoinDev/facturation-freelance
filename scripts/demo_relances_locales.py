"""Prépare un historique fictif et teste les trois niveaux en SMTP local."""

import argparse
from collections import Counter
from datetime import date
from email import policy
from email.parser import BytesParser
from pathlib import Path
import sys

from aiosmtpd.controller import Controller

from facturation.configuration import RACINE, charger_configuration
from facturation.configuration_email import charger_configuration_envoi
from facturation.erreurs_envoi import ErreurEnvoi
from facturation.generation import generer_facture
from facturation.horloge import parametres_locaux
from facturation.lecture import lire_factures
from facturation.relances import executer_relances
from facturation.smtp_local import BoiteLocale, preparer_demo_locale


def preparer_historique(fichier, configuration):
    bilan = lire_factures(fichier)
    if bilan.erreurs:
        raise ErreurEnvoi("Le jeu privé contient des erreurs : corrige-le avant la démonstration.")
    for facture in sorted(bilan.factures, key=lambda f: (f.date_emission, f.id_facture)):
        generer_facture(facture, configuration)


def verifier_messages(dossier, pdf_config):
    niveaux = Counter()
    par_facture = Counter()
    resumes = []
    for chemin in sorted((dossier / "messages").glob("*.eml")):
        message = BytesParser(policy=policy.default).parsebytes(chemin.read_bytes())
        if message["X-Demo-Reminder-Level"] is None:
            continue
        niveau = int(message["X-Demo-Reminder-Level"])
        niveaux[niveau] += 1
        par_facture[str(message["X-Demo-Invoice-ID"])] += 1
        piece, = list(message.iter_attachments())
        pdf = pdf_config.sortie / piece.get_filename()
        if piece.get_payload(decode=True) != pdf.read_bytes():
            raise ErreurEnvoi("Un PDF reçu diffère de l'original.")
        corps = message.get_body(preferencelist=("plain",)).get_content().replace("\r\n", "\n")
        resumes.append(f"Niveau {niveau} | {message['X-Demo-Invoice-ID']}\nObjet : {message['Subject']}\n\n{corps}")
    if niveaux != {1: 2, 2: 2, 3: 2} or any(total != 1 for total in par_facture.values()):
        raise ErreurEnvoi("Six relances distinctes sont attendues : deux par niveau.")
    texte = "Démonstration locale : 6 relances reçues, aucun doublon.\n\n" + "\n---\n\n".join(resumes)
    (dossier / "reception_relances.txt").write_text(texte, encoding="utf-8", newline="\n")
    return niveaux


def main() -> int:
    parser = argparse.ArgumentParser(description="Démonstration locale des trois niveaux de relance.")
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--dossier", type=Path, default=RACINE / "runtime/relances_test")
    options = parser.parse_args()
    if not 1 <= options.port <= 65535:
        parser.error("Port invalide.")
    dossier = options.dossier.resolve()
    fichier, config_path = preparer_demo_locale(dossier, options.port)
    pdf_config = charger_configuration(config_path)
    mail = charger_configuration_envoi(config_path, simulation=False)
    if mail.connexion.hote != "127.0.0.1" or mail.connexion.port != options.port or mail.connexion.securite != "none":
        raise ErreurEnvoi("La démonstration exige le serveur SMTP local prévu.")
    valeurs, _ = parametres_locaux(config_path)
    jour = date.fromisoformat(valeurs["DEMO_REFERENCE_DATE"])
    print("[1/4] Préparation des PDF d'origine par ordre chronologique.", flush=True)
    preparer_historique(fichier, pdf_config)
    print(f"[2/4] Simulation du traitement du {jour.isoformat()}.", flush=True)
    simulation = charger_configuration_envoi(config_path, simulation=True)
    apercus = executer_relances(fichier, jour, pdf_config, simulation)
    if any(r.action in {"erreur", "à vérifier"} for r in apercus):
        raise ErreurEnvoi("La simulation contient des erreurs.")
    boite = BoiteLocale(dossier / "messages")
    serveur = Controller(boite, hostname="127.0.0.1", port=options.port, ready_timeout=5)
    serveur.start()
    try:
        print("[3/4] Réception des relances en SMTP local.", flush=True)
        resultats = executer_relances(fichier, jour, pdf_config, mail)
        if any(r.action in {"erreur", "à vérifier"} or r.avertissement for r in resultats):
            raise ErreurEnvoi("Le traitement local n'est pas entièrement confirmé.")
        print("[4/4] Seconde exécution pour la même date.", flush=True)
        avant = len(boite.messages)
        second = executer_relances(fichier, jour, pdf_config, mail)
        assert len(boite.messages) == avant
        assert not any(r.action == "envoyée" for r in second)
        niveaux = verifier_messages(dossier, pdf_config)
        print(f"Réceptions conservées : {dict(sorted(niveaux.items()))}", flush=True)
        print(f"Nouveaux emails pendant ce lancement : {len(boite.messages)}", flush=True)
        print("Deuxième traitement de la journée : aucun email supplémentaire.", flush=True)
        print(f"Résumé : {dossier / 'reception_relances.txt'}", flush=True)
    finally:
        serveur.stop()
    print("Serveur arrêté. Aucun message envoyé à un service externe.", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as erreur:
        print(f"Démonstration interrompue : {erreur}", file=sys.stderr)
        raise SystemExit(2)
