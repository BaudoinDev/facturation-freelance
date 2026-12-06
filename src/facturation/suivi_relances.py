"""Historique minimal des relances et paiements observés, sans journal général."""

from datetime import date
from pathlib import Path
import sqlite3

from .calendrier_relances import DecisionRelance, HistoriqueRelances, decider_relance
from .numerotation import transaction
from .journal import ajouter_evenement
from .suivi_envois import maintenant


def table_existe(connexion, nom: str) -> bool:
    return connexion.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nom,),
    ).fetchone() is not None


def historique_connexion(connexion, identifiant: str) -> HistoriqueRelances:
    niveau, derniere, bloquee, initial, payee = 0, None, False, None, False
    if table_existe(connexion, "paiements_confirmes"):
        payee = connexion.execute(
            "SELECT 1 FROM paiements_confirmes WHERE id_facture=?", (identifiant,),
        ).fetchone() is not None
    if table_existe(connexion, "envois_factures"):
        ligne = connexion.execute(
            "SELECT etat FROM envois_factures WHERE id_facture=?", (identifiant,),
        ).fetchone()
        initial = ligne[0] if ligne else None
    if table_existe(connexion, "relances_factures"):
        niveau, derniere = connexion.execute(
            "SELECT COALESCE(MAX(niveau),0), MAX(jour) FROM relances_factures "
            "WHERE id_facture=? AND etat='envoyee'", (identifiant,),
        ).fetchone()
        bloquee = connexion.execute(
            "SELECT 1 FROM relances_factures WHERE id_facture=? AND etat IN ('en_cours','incertain')",
            (identifiant,),
        ).fetchone() is not None
    return HistoriqueRelances(niveau, date.fromisoformat(derniere) if derniere else None,
                             bloquee, initial, payee)


def lire_historique(database: Path, identifiant: str) -> HistoriqueRelances:
    if not database.is_file():
        return HistoriqueRelances()
    connexion = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return historique_connexion(connexion, identifiant)
    finally:
        connexion.close()


def confirmer_paiement(database: Path, facture) -> None:
    """Un ancien tableur ne doit pas effacer un paiement déjà observé."""
    with transaction(database) as connexion:
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS paiements_confirmes (
                id_facture TEXT PRIMARY KEY, date_paiement TEXT NOT NULL,
                date_observation TEXT NOT NULL
            )
        """)
        connexion.execute(
            "INSERT OR IGNORE INTO paiements_confirmes VALUES (?, ?, ?)",
            (facture.id_facture, facture.date_paiement.isoformat(), maintenant()),
        )


def creer_table_relances(connexion) -> None:
    connexion.execute("""
        CREATE TABLE IF NOT EXISTS relances_factures (
            id_facture TEXT NOT NULL, niveau INTEGER NOT NULL CHECK(niveau BETWEEN 1 AND 3),
            jour TEXT NOT NULL, etat TEXT NOT NULL
                CHECK(etat IN ('en_cours','envoyee','echec','incertain')),
            message_id TEXT NOT NULL, destinataire TEXT NOT NULL,
            date_tentative TEXT NOT NULL, date_acceptation TEXT, erreur_code TEXT,
            PRIMARY KEY(id_facture, niveau)
        )
    """)
    connexion.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS une_relance_par_jour
        ON relances_factures(id_facture, jour)
        WHERE etat IN ('en_cours','envoyee','incertain')
    """)


def reserver_relance(database, facture, jour, niveau, message_id, destinataire) -> DecisionRelance:
    """Réévalue la décision sous verrou avant de réserver l'envoi."""
    with transaction(database) as connexion:
        creer_table_relances(connexion)
        decision = decider_relance(facture, jour, historique_connexion(connexion, facture.id_facture))
        if decision.niveau is None:
            return decision
        if decision.niveau != niveau:
            return DecisionRelance(None, decision.retard, "historique modifié : nouvelle vérification nécessaire", True)
        connexion.execute("""
            INSERT INTO relances_factures VALUES (?, ?, ?, 'en_cours', ?, ?, ?, NULL, NULL)
            ON CONFLICT(id_facture,niveau) DO UPDATE SET
                jour=excluded.jour, etat='en_cours', message_id=excluded.message_id,
                destinataire=excluded.destinataire, date_tentative=excluded.date_tentative,
                date_acceptation=NULL, erreur_code=NULL
        """, (facture.id_facture, niveau, jour.isoformat(), message_id, destinataire, maintenant()))
        ajouter_evenement(connexion, "relance", facture.id_facture, "en_cours", f"niveau={niveau}")
        return decision


def enregistrer_resultat_relance(database, identifiant, niveau, etat) -> None:
    with transaction(database) as connexion:
        connexion.execute(
            "UPDATE relances_factures SET etat=?, date_acceptation=?, erreur_code=? "
            "WHERE id_facture=? AND niveau=? AND etat='en_cours'",
            (etat, maintenant() if etat == "envoyee" else None,
             None if etat == "envoyee" else etat, identifiant, niveau),
        )
        ajouter_evenement(connexion, "relance", identifiant, etat, f"niveau={niveau}")
