"""Exécute un traitement de relances, une fois pour la date demandée."""

from dataclasses import dataclass, field
from datetime import date
from email.message import EmailMessage
from pathlib import Path
import sqlite3

from .calendrier_relances import decider_relance
from .courrier_relance import composer_relance
from .envoi import lire_source_actuelle
from .erreurs_envoi import EnvoiIncertain, ErreurEnvoi, RefusSMTP
from .generation import ErreurGeneration, generer_facture
from .lecture import lire_factures
from .journal import journaliser, journaliser_erreur
from .mise_a_jour import empreinte_fichier, synchroniser_relance
from .smtp import transmettre
from .suivi_relances import (
    confirmer_paiement, enregistrer_resultat_relance, lire_historique, reserver_relance,
)


@dataclass(frozen=True)
class ResultatRelance:
    identifiant: str
    action: str
    raison: str
    niveau: int | None = None
    numero: str | None = None
    apercu: Path | None = None
    message: EmailMessage | None = field(default=None, repr=False)
    avertissement: str | None = None


def actualiser_suivi(fichier, identifiant, niveau, jour, avant, feuille, database) -> str | None:
    try:
        synchroniser_relance(fichier, identifiant, niveau, jour, avant, feuille)
        actuelle, _ = lire_source_actuelle(fichier, identifiant, feuille)
        if actuelle.statut == "payée":
            confirmer_paiement(database, actuelle)
    except (OSError, ValueError, sqlite3.Error):
        return (
            "Relance acceptée, mais suivi du tableur à synchroniser. "
            "Ferme le fichier et relance le traitement : aucun email supplémentaire pour cette journée."
        )
    return None


def synchronisation_necessaire(facture, historique, jour) -> bool:
    if not historique.niveau or not historique.derniere_date or historique.derniere_date > jour:
        return False
    return facture.niveau_relance < historique.niveau or (
        facture.niveau_relance == historique.niveau
        and (facture.date_derniere_relance is None
             or facture.date_derniere_relance < historique.derniere_date)
    )


def transmettre_relance(facture, decision, jour, message, pdf_config, mail_config):
    reserve = reserver_relance(
        pdf_config.database, facture, jour, decision.niveau,
        str(message["Message-ID"]), str(message["To"]),
    )
    if reserve.niveau is None:
        return reserve
    try:
        transmettre(message, mail_config)
    except RefusSMTP:
        enregistrer_resultat_relance(pdf_config.database, facture.id_facture, decision.niveau, "echec")
        raise
    except EnvoiIncertain:
        enregistrer_resultat_relance(pdf_config.database, facture.id_facture, decision.niveau, "incertain")
        raise
    try:
        enregistrer_resultat_relance(pdf_config.database, facture.id_facture, decision.niveau, "envoyee")
    except sqlite3.Error:
        raise EnvoiIncertain(
            "Relance acceptée, mais confirmation SQLite impossible : vérifier la boîte avant toute reprise."
        ) from None
    return reserve


def traiter_relance(facture, fichier, jour, pdf_config, mail_config, feuille):
    facture, avant = lire_source_actuelle(fichier, facture.id_facture, feuille)
    if facture.statut == "payée":
        if not mail_config.simulation:
            confirmer_paiement(pdf_config.database, facture)
        return ResultatRelance(facture.id_facture, "ignorée", "facture payée")
    historique = lire_historique(pdf_config.database, facture.id_facture)
    if historique.payee:
        return ResultatRelance(facture.id_facture, "ignorée", "paiement déjà connu dans SQLite")
    avertissement = None
    if not mail_config.simulation and synchronisation_necessaire(facture, historique, jour):
        avertissement = actualiser_suivi(
            fichier, facture.id_facture, historique.niveau, historique.derniere_date,
            avant, feuille, pdf_config.database,
        )
        facture, avant = lire_source_actuelle(fichier, facture.id_facture, feuille)
    decision = decider_relance(facture, jour, historique)
    if decision.niveau is None:
        return ResultatRelance(
            facture.id_facture, "à vérifier" if decision.bloquee else "ignorée",
            decision.raison, avertissement=avertissement,
        )
    pdf = generer_facture(facture, pdf_config, exiger_existante=True)
    message = composer_relance(facture, pdf, mail_config, pdf_config.emetteur, decision, jour)
    if mail_config.simulation:
        dossier = pdf_config.sortie.parent / "relances_simulees" / jour.isoformat()
        dossier.mkdir(parents=True, exist_ok=True)
        apercu = dossier / f"{pdf.numero}-relance-{decision.niveau}.eml"
        apercu.write_bytes(message.as_bytes())
        journaliser(pdf_config.database, "relance", facture.id_facture, "simulee",
                    f"niveau={decision.niveau}; pdf={pdf.numero}")
        return ResultatRelance(facture.id_facture, "simulée", decision.raison,
                               decision.niveau, pdf.numero, apercu, message)
    if empreinte_fichier(fichier) != avant:
        raise ErreurEnvoi("Le tableur a changé pendant la préparation : aucune relance envoyée.")
    reserve = transmettre_relance(facture, decision, jour, message, pdf_config, mail_config)
    if reserve.niveau is None:
        return ResultatRelance(
            facture.id_facture, "à vérifier" if reserve.bloquee else "ignorée", reserve.raison,
        )
    avertissement = actualiser_suivi(
        fichier, facture.id_facture, decision.niveau, jour, avant, feuille, pdf_config.database,
    )
    return ResultatRelance(facture.id_facture, "envoyée", decision.raison,
                           decision.niveau, pdf.numero, avertissement=avertissement)


def executer_relances(fichier: Path, jour: date, pdf_config, mail_config,
                      feuille: str = "Factures", identifiant: str | None = None):
    bilan = lire_factures(fichier, feuille)
    if bilan.erreurs:
        raise ErreurEnvoi("Le tableur contient des lignes invalides : corrige-les avant les relances.")
    factures = [f for f in bilan.factures if identifiant is None or f.id_facture == identifiant]
    if identifiant and not factures:
        raise ErreurEnvoi(f"Identifiant introuvable : {identifiant}.")
    resultats = []
    for facture in factures:
        try:
            resultats.append(traiter_relance(facture, fichier, jour, pdf_config, mail_config, feuille))
        except EnvoiIncertain as erreur:
            journaliser_erreur(pdf_config.database, facture.id_facture, erreur)
            resultats.append(ResultatRelance(facture.id_facture, "à vérifier", str(erreur)))
        except sqlite3.Error as erreur:
            journaliser_erreur(pdf_config.database, facture.id_facture, erreur)
            resultats.append(ResultatRelance(facture.id_facture, "à vérifier", "registre SQLite indisponible"))
        except (ErreurEnvoi, ErreurGeneration, OSError) as erreur:
            journaliser_erreur(pdf_config.database, facture.id_facture, erreur)
            resultats.append(ResultatRelance(facture.id_facture, "erreur", str(erreur)))
    return tuple(resultats)
