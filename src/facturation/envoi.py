"""Simulation ou envoi réel, avec statut durable et blocage des doublons."""

from dataclasses import dataclass, field
from email.message import EmailMessage
from pathlib import Path
import sqlite3

from .courrier import composer_message
from .erreurs_envoi import EnvoiIncertain, ErreurEnvoi, RefusSMTP
from .generation import generer_facture
from .lecture import lire_factures
from .journal import journaliser, journaliser_erreur
from .mise_a_jour import empreinte_fichier, synchroniser_statut
from .smtp import transmettre
from .suivi_relances import lire_historique
from .suivi_envois import enregistrer_resultat, lire_etat, reserver_envoi


@dataclass(frozen=True)
class ResultatEnvoi:
    action: str
    numero: str | None = None
    destinataire: str | None = None
    apercu: Path | None = None
    message: EmailMessage | None = field(default=None, repr=False)
    avertissement: str | None = None


def synchroniser_apres_envoi(fichier, identifiant, avant, feuille) -> str | None:
    try:
        synchroniser_statut(fichier, identifiant, avant, feuille)
    except (OSError, ValueError):
        return (
            "Email accepté, mais statut du tableur non synchronisé. "
            "Ferme le fichier puis relance la commande : aucun nouvel email ne sera envoyé."
        )
    return None


def refus_si_incertain(etat: str | None) -> None:
    if etat in {"en_cours", "incertain"}:
        raise EnvoiIncertain(
            "Un envoi est en cours ou son résultat reste à vérifier. "
            "Consulte la boîte de test ; aucun renvoi automatique."
        )


def lire_source_actuelle(fichier, identifiant, feuille):
    """Vérifie une nouvelle fois le tableur avant de préparer un envoi."""
    avant = empreinte_fichier(fichier)
    bilan = lire_factures(fichier, feuille)
    factures = [f for f in bilan.factures if f.id_facture == identifiant]
    if bilan.erreurs or len(factures) != 1 or empreinte_fichier(fichier) != avant:
        raise ErreurEnvoi("Le tableur a changé : relance sa validation avant tout envoi.")
    return factures[0], avant


def simuler_message(pdf_config, pdf, destinataire, message) -> ResultatEnvoi:
    dossier = pdf_config.sortie.parent / "emails_simules"
    dossier.mkdir(parents=True, exist_ok=True)
    apercu = dossier / f"{pdf.numero}.eml"
    apercu.write_bytes(message.as_bytes())
    return ResultatEnvoi("simulé", pdf.numero, destinataire, apercu, message)


def transmettre_et_confirmer(database, identifiant, message, configuration) -> bool:
    """Réserve durablement l'envoi avant toute connexion au serveur."""
    reserve = reserver_envoi(database, identifiant, str(message["Message-ID"]), str(message["To"]))
    refus_si_incertain(reserve)
    if reserve == "envoyee":
        return False
    try:
        transmettre(message, configuration)
    except RefusSMTP:
        enregistrer_resultat(database, identifiant, "echec")
        raise
    except EnvoiIncertain:
        enregistrer_resultat(database, identifiant, "incertain")
        raise
    try:
        enregistrer_resultat(database, identifiant, "envoyee")
    except sqlite3.Error:
        raise EnvoiIncertain(
            "Email accepté, mais confirmation SQLite impossible. Vérifie la boîte de test ; aucun renvoi automatique."
        ) from None
    return True


def _envoyer_facture(facture, pdf_config, mail_config, fichier: Path,
                   feuille: str = "Factures") -> ResultatEnvoi:
    if facture.statut == "payée" or lire_historique(pdf_config.database, facture.id_facture).payee:
        return ResultatEnvoi("ignorée : facture payée")
    actuelle, avant = lire_source_actuelle(fichier, facture.id_facture, feuille)
    if actuelle.statut == "payée":
        return ResultatEnvoi("ignorée : facture payée")
    if actuelle != facture:
        if actuelle.statut in {"envoyée", "en_retard"}:
            return ResultatEnvoi("ignorée : facture déjà envoyée")
        raise ErreurEnvoi("Les données ont changé depuis la validation : aucun envoi.")
    etat = lire_etat(pdf_config.database, facture.id_facture)
    refus_si_incertain(etat)
    if etat != "envoyee" and facture.statut != "à_envoyer":
        return ResultatEnvoi("ignorée : facture déjà envoyée")
    pdf = generer_facture(facture, pdf_config)
    if etat == "envoyee":
        avertissement = None
        if not mail_config.simulation and facture.statut == "à_envoyer":
            avertissement = synchroniser_apres_envoi(fichier, facture.id_facture, avant, feuille)
        return ResultatEnvoi("déjà envoyée", pdf.numero, avertissement=avertissement)
    message = composer_message(facture, pdf, mail_config, pdf_config.emetteur)
    if mail_config.simulation:
        resultat = simuler_message(pdf_config, pdf, str(message["To"]), message)
        journaliser(pdf_config.database, "envoi", facture.id_facture, "simule", pdf.numero)
        return resultat
    if empreinte_fichier(fichier) != avant:
        raise ErreurEnvoi("Le tableur a changé pendant la préparation : aucun envoi.")
    envoye = transmettre_et_confirmer(pdf_config.database, facture.id_facture, message, mail_config)
    avertissement = synchroniser_apres_envoi(fichier, facture.id_facture, avant, feuille)
    return ResultatEnvoi("envoyé" if envoye else "déjà envoyée", pdf.numero,
                         str(message["To"]) if envoye else None, avertissement=avertissement)


def envoyer_facture(facture, pdf_config, mail_config, fichier: Path,
                   feuille: str = "Factures") -> ResultatEnvoi:
    """Journalise aussi les erreurs sans inclure les donnees client."""
    try:
        return _envoyer_facture(facture, pdf_config, mail_config, fichier, feuille)
    except Exception as erreur:
        journaliser_erreur(pdf_config.database, facture.id_facture, erreur)
        raise
