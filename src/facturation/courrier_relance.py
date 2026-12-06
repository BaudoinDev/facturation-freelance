"""Messages de relance : même PDF d'origine, niveau et Message-ID distincts."""

from datetime import datetime, timezone
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import format_datetime
import hashlib
from string import Template

from .calculs import calculer_montants, euros
from .configuration import RACINE
from .erreurs_envoi import ErreurEnvoi


def composer_relance(facture, pdf, mail, emetteur, decision, jour) -> EmailMessage:
    donnees = pdf.fichier.read_bytes()
    if hashlib.sha256(donnees).hexdigest() != pdf.empreinte_pdf:
        raise ErreurEnvoi("Le PDF d'origine a changé : aucune relance envoyée.")
    valeurs = {
        "client": facture.client, "numero": pdf.numero, "designation": facture.designation,
        "montant_ttc": euros(calculer_montants(facture.montant_ht, facture.taux_tva).ttc),
        "date_echeance": facture.date_echeance.strftime("%d/%m/%Y"),
        "retard": str(decision.retard), "emetteur": emetteur.nom, "email_emetteur": emetteur.email,
    }
    dossier = RACINE / "templates/emails"
    try:
        sujet = Template((dossier / f"relance_{decision.niveau}_sujet.txt").read_text(encoding="utf-8")).substitute(valeurs).strip()
        corps = Template((dossier / f"relance_{decision.niveau}_message.txt").read_text(encoding="utf-8")).substitute(valeurs)
    except (KeyError, ValueError):
        raise ErreurEnvoi("Modèle de relance invalide : vérifie ses variables.") from None
    if not sujet or "\n" in sujet or "\r" in sujet:
        raise ErreurEnvoi("Le sujet de relance doit tenir sur une seule ligne.")
    destinataire = mail.destinataire_test or facture.email
    message = EmailMessage(policy=SMTP)
    message["From"], message["To"], message["Subject"] = mail.expediteur, destinataire, sujet
    message["Date"] = format_datetime(datetime.now(timezone.utc))
    cle = f"{facture.id_facture}|{pdf.numero}|{pdf.empreinte_pdf}|{decision.niveau}|{jour}|{destinataire}"
    message["Message-ID"] = f"<relance.{hashlib.sha256(cle.encode('utf-8')).hexdigest()[:32]}@facturation-demo.local>"
    message["X-Demo-Original-To"] = facture.email
    message["X-Demo-Invoice-ID"] = facture.id_facture
    message["X-Demo-Reminder-Level"] = str(decision.niveau)
    message["X-Demo-Processing-Date"] = jour.isoformat()
    message.set_content(corps, charset="utf-8", cte="quoted-printable")
    message.add_attachment(donnees, maintype="application", subtype="pdf", filename=pdf.fichier.name)
    return message
