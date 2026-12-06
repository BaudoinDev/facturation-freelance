"""Registre minimal SQLite : une attribution durable par identifiant source."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3


def ouvrir_registre(chemin: Path) -> sqlite3.Connection:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin, timeout=15, isolation_level=None)
    connexion.row_factory = sqlite3.Row
    connexion.execute("""
        CREATE TABLE IF NOT EXISTS factures_pdf (
            id_facture TEXT PRIMARY KEY,
            numero TEXT NOT NULL UNIQUE,
            annee INTEGER NOT NULL,
            sequence INTEGER NOT NULL,
            date_emission TEXT NOT NULL,
            empreinte TEXT NOT NULL,
            chemin_pdf TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            UNIQUE (annee, sequence)
        )
    """)
    return connexion


@contextmanager
def transaction(chemin: Path):
    """Le verrou empêche deux lancements d'attribuer le même numéro."""
    connexion = ouvrir_registre(chemin)
    try:
        connexion.execute("BEGIN IMMEDIATE")
        yield connexion
        connexion.commit()
    except Exception:
        connexion.rollback()
        raise
    finally:
        connexion.close()


def prochain_numero(connexion, jour) -> tuple[str, int]:
    derniere = connexion.execute("SELECT MAX(date_emission) FROM factures_pdf").fetchone()[0]
    if derniere and jour.isoformat() < derniere:
        raise ValueError(
            "La date d'émission précède une facture déjà numérotée. "
            "La numérotation doit rester chronologique."
        )
    maximum = connexion.execute(
        "SELECT COALESCE(MAX(sequence), 0) FROM factures_pdf WHERE annee = ?", (jour.year,),
    ).fetchone()[0]
    sequence = maximum + 1
    return f"FAC-{jour.year}-{sequence:04d}", sequence
