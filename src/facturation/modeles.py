"""Données validées et bilan d'import, indépendants des fichiers et du dashboard."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

STATUTS = ("à_envoyer", "envoyée", "payée", "en_retard")
COLONNES = (
    "id_facture", "client", "email", "adresse", "designation", "montant_ht",
    "taux_tva", "date_emission", "date_echeance", "statut",
    "date_derniere_relance", "niveau_relance", "date_paiement",
)


@dataclass(frozen=True)
class Facture:
    """Une facture dont les champs ont déjà été contrôlés et convertis."""

    id_facture: str
    client: str
    email: str
    adresse: str
    designation: str
    montant_ht: Decimal
    taux_tva: Decimal
    date_emission: date
    date_echeance: date
    statut: str
    date_derniere_relance: date | None
    niveau_relance: int
    date_paiement: date | None
    date_prestation: date | None = None
    client_siren: str | None = None
    client_tva: str | None = None
    motif_tva_zero: str | None = None


@dataclass(frozen=True)
class ErreurLigne:
    """Numéro de ligne du tableau, en comptant les en-têtes comme ligne 1."""

    ligne: int
    colonne: str
    message: str

    def __str__(self) -> str:
        return f"Ligne {self.ligne} | {self.colonne} : {self.message}"


@dataclass(frozen=True)
class ResultatLecture:
    """Les lignes incorrectes ne sont jamais mélangées aux factures utilisables."""

    factures: tuple[Facture, ...]
    erreurs: tuple[ErreurLigne, ...]
    lignes_vides: int = 0

    @property
    def lignes_invalides(self) -> int:
        return len({erreur.ligne for erreur in self.erreurs})

    @property
    def est_valide(self) -> bool:
        return not self.erreurs
