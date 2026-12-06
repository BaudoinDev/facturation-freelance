"""Démonstration SMTP locale complète : aucun compte, aucun email vers Internet."""

import argparse
from email import policy
from email.parser import BytesParser
from pathlib import Path
import sys

from aiosmtpd.controller import Controller

from facturation.configuration import RACINE, charger_configuration
from facturation.configuration_email import charger_configuration_envoi
from facturation.envoi import envoyer_facture
from facturation.erreurs_envoi import ErreurEnvoi
from facturation.lecture import lire_factures
from facturation.smtp_local import BoiteLocale, preparer_demo_locale


def verifier_reception(dossier, numero, pdf_config) -> tuple[Path, str]:
    correspondants = []
    for chemin in sorted((dossier / "messages").glob("*.eml")):
        message = BytesParser(policy=policy.default).parsebytes(chemin.read_bytes())
        pieces = list(message.iter_attachments())
        if len(pieces) == 1 and pieces[0].get_filename() == f"{numero}.pdf":
            correspondants.append((chemin, message, pieces[0]))
    if len(correspondants) != 1:
        raise ErreurEnvoi("Une seule réception est attendue pour cette facture ; consulte la boîte locale.")
    chemin, message, piece = correspondants[0]
    if piece.get_payload(decode=True) != (pdf_config.sortie / f"{numero}.pdf").read_bytes():
        raise ErreurEnvoi("La pièce jointe reçue diffère du PDF généré.")
    corps = message.get_body(preferencelist=("plain",)).get_content().replace("\r\n", "\n").replace("\r", "\n")
    resume = (
        f"Email reçu par le serveur SMTP local\n"
        f"De : {message['From']}\nÀ : {message['To']}\nObjet : {message['Subject']}\n"
        f"Pièce jointe : {piece.get_filename()} (contenu vérifié)\n\n"
        + corps
    )
    (dossier / "reception.txt").write_text(resume, encoding="utf-8", newline="\n")
    return chemin, resume


def main() -> int:
    parser = argparse.ArgumentParser(description="Simuler puis envoyer une facture à une boîte SMTP locale.")
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--dossier", type=Path, default=RACINE / "runtime/boite_test")
    options = parser.parse_args()
    if not 1 <= options.port <= 65535:
        parser.error("Port invalide.")
    dossier = options.dossier.resolve()
    fichier, fichier_config = preparer_demo_locale(dossier, options.port)
    pdf_config = charger_configuration(fichier_config)
    mail_config = charger_configuration_envoi(fichier_config, simulation=False)
    connexion = mail_config.connexion
    if connexion.hote != "127.0.0.1" or connexion.port != options.port or connexion.securite != "none":
        raise ErreurEnvoi("Cette démonstration utilise uniquement le serveur local prévu ; vérifie sa configuration.")
    facture = lire_factures(fichier).factures[0]
    print("[1/3] Simulation, avant le démarrage du serveur SMTP.", flush=True)
    simulation = charger_configuration_envoi(fichier_config, simulation=True)
    resultat = envoyer_facture(facture, pdf_config, simulation, fichier)
    print(f"Simulation : {resultat.action}", flush=True)
    boite = BoiteLocale(dossier / "messages")
    serveur = Controller(boite, hostname="127.0.0.1", port=options.port, ready_timeout=5)
    serveur.start()
    try:
        print("[2/3] Envoi réel au serveur SMTP local.", flush=True)
        resultat = envoyer_facture(lire_factures(fichier).factures[0], pdf_config, mail_config, fichier)
        print(f"Résultat : {resultat.action}", flush=True)
        print("[3/3] Seconde exécution : vérification de l'absence de doublon.", flush=True)
        second = envoyer_facture(lire_factures(fichier).factures[0], pdf_config, mail_config, fichier)
        assert len(boite.messages) <= 1
        assert lire_factures(fichier).factures[0].statut == "envoyée"
        chemin, resume = verifier_reception(dossier, resultat.numero, pdf_config)
        print(f"Seconde exécution : {second.action}", flush=True)
        print(f"Nouveaux emails reçus pendant cette démonstration : {len(boite.messages)}", flush=True)
        print(f"Email reçu : {chemin}", flush=True)
        print(f"Résumé lisible : {dossier / 'reception.txt'}", flush=True)
        print("Statut de la copie privée : envoyée.", flush=True)
        print(resume, flush=True)
    finally:
        serveur.stop()
    print("Serveur SMTP local arrêté. Aucun email transmis à un service externe.", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as erreur:
        print(f"Démonstration interrompue : {erreur}", file=sys.stderr)
        raise SystemExit(2)
