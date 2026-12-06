"""Règles pures du calendrier : aucune lecture de fichier ni connexion SMTP."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SEUILS = {1: 3, 2: 15, 3: 30}


@dataclass(frozen=True)
class HistoriqueRelances:
    niveau: int = 0
    derniere_date: date | None = None
    bloquee: bool = False
    envoi_initial: str | None = None
    payee: bool = False


@dataclass(frozen=True)
class DecisionRelance:
    niveau: int | None
    retard: int
    raison: str
    bloquee: bool = False


def jour_local(fuseau: str = "Europe/Paris", instant: datetime | None = None) -> date:
    try:
        zone = ZoneInfo(fuseau)
    except ZoneInfoNotFoundError:
        raise ValueError("Fuseau horaire inconnu : vérifie APP_TIMEZONE.") from None
    instant = instant or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        raise ValueError("L'instant doit préciser son fuseau horaire.")
    return instant.astimezone(zone).date()


def decider_relance(facture, jour: date, historique: HistoriqueRelances | None = None) -> DecisionRelance:
    historique = historique or HistoriqueRelances()
    retard = (jour - facture.date_echeance).days

    def ignorer(raison, bloquee=False):
        return DecisionRelance(None, retard, raison, bloquee)

    if facture.statut == "payée" or facture.date_paiement is not None or historique.payee:
        return ignorer("facture payée")
    if historique.bloquee or historique.envoi_initial in {"en_cours", "incertain"}:
        return ignorer("envoi précédent à vérifier", True)
    if historique.envoi_initial == "echec":
        return ignorer("envoi initial non accepté")
    if facture.statut == "à_envoyer" and historique.envoi_initial != "envoyee":
        return ignorer("facture pas encore envoyée")
    niveau = max(facture.niveau_relance, historique.niveau)
    if niveau >= 3:
        return ignorer("niveau 3 déjà envoyé")
    dates = [d for d in (facture.date_derniere_relance, historique.derniere_date) if d]
    derniere = max(dates) if dates else None
    if derniere and derniere >= jour:
        return ignorer("déjà relancée aujourd'hui" if derniere == jour else "historique postérieur au traitement")
    suivant = niveau + 1
    if retard < SEUILS[suivant]:
        return ignorer(f"seuil J+{SEUILS[suivant]} non atteint")
    return DecisionRelance(suivant, retard, f"relance de niveau {suivant} attendue")
