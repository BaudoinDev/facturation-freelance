"""Journal chronologique des actions, sans contenu de courriel ni secret."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from .numerotation import transaction


def creer_table(connexion: sqlite3.Connection) -> None:
    """Cree la table du journal sans toucher aux registres metier existants."""
    connexion.execute("""
        CREATE TABLE IF NOT EXISTS journal_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_utc TEXT NOT NULL,
            type_action TEXT NOT NULL CHECK(type_action IN ('generation','envoi','relance','erreur')),
            id_facture TEXT,
            resultat TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT ''
        )
    """)
    connexion.execute(
        "CREATE INDEX IF NOT EXISTS journal_actions_date ON journal_actions(date_utc DESC, id DESC)"
    )
    connexion.execute(
        "CREATE INDEX IF NOT EXISTS journal_actions_facture ON journal_actions(id_facture, id DESC)"
    )


def ajouter_evenement(connexion: sqlite3.Connection, type_action: str,
                      identifiant: str | None, resultat: str, details: str = "") -> None:
    """Ajoute un evenement dans la transaction appelante."""
    creer_table(connexion)
    connexion.execute(
        "INSERT INTO journal_actions(date_utc,type_action,id_facture,resultat,details) "
        "VALUES (?,?,?,?,?)",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"),
         type_action, identifiant, resultat, details[:240]),
    )


def journaliser(database: Path, type_action: str, identifiant: str | None,
                resultat: str, details: str = "") -> None:
    """Ecrit un evenement autonome, notamment pour les simulations et erreurs."""
    with transaction(database) as connexion:
        ajouter_evenement(connexion, type_action, identifiant, resultat, details)


def journaliser_erreur(database: Path, identifiant: str | None, erreur: Exception) -> None:
    """Conserve une categorie d'erreur sans enregistrer le message ou les donnees client."""
    try:
        journaliser(database, "erreur", identifiant, "echec", type(erreur).__name__)
    except (sqlite3.Error, OSError):
        # Une erreur de journalisation ne masque jamais l'erreur initiale.
        pass


def lire_evenements(database: Path, identifiant: str | None = None,
                    limite: int = 50) -> tuple[sqlite3.Row, ...]:
    """Lit les evenements recents en lecture seule."""
    limite = max(1, min(int(limite), 500))
    if not database.is_file():
        return ()
    connexion = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    connexion.row_factory = sqlite3.Row
    try:
        table = connexion.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='journal_actions'"
        ).fetchone()
        if not table:
            return ()
        if identifiant:
            lignes = connexion.execute(
                "SELECT id,date_utc,type_action,id_facture,resultat,details FROM journal_actions "
                "WHERE id_facture=? ORDER BY id DESC LIMIT ?", (identifiant, limite),
            )
        else:
            lignes = connexion.execute(
                "SELECT id,date_utc,type_action,id_facture,resultat,details FROM journal_actions "
                "ORDER BY id DESC LIMIT ?", (limite,),
            )
        return tuple(lignes.fetchall())
    finally:
        connexion.close()
