"""Trace minimale des envois, nécessaire avant le journal complet de l'étape 6."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from .numerotation import transaction
from .journal import ajouter_evenement


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lire_etat(database: Path, identifiant: str) -> str | None:
    if not database.is_file():
        return None
    connexion = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        existe = connexion.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='envois_factures'",
        ).fetchone()
        if not existe:
            return None
        ligne = connexion.execute(
            "SELECT etat FROM envois_factures WHERE id_facture = ?", (identifiant,),
        ).fetchone()
        return ligne[0] if ligne else None
    finally:
        connexion.close()


def reserver_envoi(database: Path, identifiant: str, message_id: str, destinataire: str) -> str:
    with transaction(database) as connexion:
        connexion.execute("""
            CREATE TABLE IF NOT EXISTS envois_factures (
                id_facture TEXT PRIMARY KEY,
                etat TEXT NOT NULL CHECK(etat IN ('en_cours','envoyee','echec','incertain')),
                message_id TEXT NOT NULL,
                destinataire TEXT NOT NULL,
                date_tentative TEXT NOT NULL,
                date_acceptation TEXT,
                erreur_code TEXT
            )
        """)
        ligne = connexion.execute(
            "SELECT etat FROM envois_factures WHERE id_facture = ?", (identifiant,),
        ).fetchone()
        if ligne and ligne[0] != "echec":
            return ligne[0]
        connexion.execute("""
            INSERT INTO envois_factures VALUES (?, 'en_cours', ?, ?, ?, NULL, NULL)
            ON CONFLICT(id_facture) DO UPDATE SET
                etat='en_cours', message_id=excluded.message_id,
                destinataire=excluded.destinataire, date_tentative=excluded.date_tentative,
                date_acceptation=NULL, erreur_code=NULL
        """, (identifiant, message_id, destinataire, maintenant()))
        ajouter_evenement(connexion, "envoi", identifiant, "en_cours", message_id)
        return "reserve"


def enregistrer_resultat(database: Path, identifiant: str, etat: str) -> None:
    with transaction(database) as connexion:
        connexion.execute(
            "UPDATE envois_factures SET etat=?, date_acceptation=?, erreur_code=? WHERE id_facture=?",
            (etat, maintenant() if etat == "envoyee" else None,
             None if etat == "envoyee" else etat, identifiant),
        )
        ajouter_evenement(connexion, "envoi", identifiant, etat)
