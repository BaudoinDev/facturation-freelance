"""Compose un email MIME avec une pièce jointe PDF vérifiée."""

from datetime import datetime, timezone
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import format_datetime
import hashlib
from string import Template

from .calculs import calculer_montants, euros
from .configuration import RACINE
from .erreurs_envoi import ErreurEnvoi


def composer_message(facture, pdf, configuration, emetteur) -> EmailMessage:
    donnees_pdf = pdf.fichier.read_bytes()
    if hashlib.sha256(donnees_pdf).hexdigest() != pdf.empreinte_pdf:
        raise ErreurEnvoi("La pièce jointe a changé depuis sa vérification : aucun envoi.")
    montants = calculer_montants(facture.montant_ht, facture.taux_tva)
    valeurs = {
        "numero": pdf.numero, "client": facture.client, "designation": facture.designation,
        "montant_ht": euros(montants.ht), "montant_tva": euros(montants.tva),
        "montant_ttc": euros(montants.ttc), "date_echeance": facture.date_echeance.strftime("%d/%m/%Y"),
        "emetteur": emetteur.nom, "email_emetteur": emetteur.email,
    }
    dossier = RACINE / "templates/emails"
    try:
        sujet = Template((dossier / "facture_sujet.txt").read_text(encoding="utf-8")).substitute(valeurs).strip()
        corps = Template((dossier / "facture_message.txt").read_text(encoding="utf-8")).substitute(valeurs)
    except (KeyError, ValueError):
        raise ErreurEnvoi("Modèle d'email invalide : vérifie ses variables.") from None
    if not sujet or "\n" in sujet or "\r" in sujet:
        raise ErreurEnvoi("Objet email invalide : une seule ligne non vide est attendue.")
    destinataire = configuration.destinataire_test or facture.email
    message = EmailMessage(policy=SMTP)
    message["From"] = configuration.expediteur
    message["To"] = destinataire
    message["Subject"] = sujet
    message["Date"] = format_datetime(datetime.now(timezone.utc))
    identifiant = hashlib.sha256(
        f"{facture.id_facture}|{pdf.numero}|{pdf.empreinte_pdf}|{destinataire}".encode("utf-8"),
    ).hexdigest()[:32]
    message["Message-ID"] = f"<facture.{identifiant}@facturation-demo.local>"
    message["X-Demo-Original-To"] = facture.email
    message.set_content(corps, charset="utf-8", cte="quoted-printable")
    message.add_attachment(
        donnees_pdf, maintype="application", subtype="pdf", filename=pdf.fichier.name,
    )
    return message
