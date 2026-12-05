"""Petits tableurs temporaires pour tester les erreurs sans données privées."""

import csv
from pathlib import Path

import pytest

from facturation.modeles import COLONNES

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def ligne_base() -> dict:
    with (RACINE / "data/factures_demo.csv").open(encoding="utf-8-sig", newline="") as source:
        return next(csv.DictReader(source, delimiter=";"))


@pytest.fixture
def ecrire_csv(tmp_path):
    def ecrire(lignes, colonnes=COLONNES, nom="factures.csv"):
        chemin = tmp_path / nom
        with chemin.open("w", encoding="utf-8-sig", newline="") as destination:
            writer = csv.DictWriter(
                destination, fieldnames=colonnes, delimiter=";",
                extrasaction="ignore", lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(lignes)
        return chemin
    return ecrire
