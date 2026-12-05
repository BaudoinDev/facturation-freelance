"""La commande doit fournir un bilan utilisable et un code de sortie fiable."""

import os
from pathlib import Path
import subprocess
import sys

import pytest

from facturation.cli import main

RACINE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(("nom", "code", "message"), [
    ("factures_demo.xlsx", 0, "Factures valides : 18"),
    ("factures_invalides.xlsx", 1, "Ligne 3 | email"),
    ("absent.xlsx", 2, "Lecture impossible"),
])
def test_codes_de_sortie_et_messages_lisibles(nom, code, message, capsys):
    assert main(["verifier", str(RACINE / "data" / nom)]) == code
    capture = capsys.readouterr()
    sortie = capture.out + capture.err
    assert message in sortie
    assert "Traceback" not in sortie


def test_la_commande_module_fonctionne_hors_du_dossier_projet(tmp_path):
    resultat = subprocess.run(
        [sys.executable, "-m", "facturation", "verifier",
         str(RACINE / "data/factures_invalides.csv")],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8",
        env=dict(os.environ, PYTHONIOENCODING="utf-8"), check=False,
    )
    assert resultat.returncode == 1
    assert "Lignes invalides : 11" in resultat.stdout
    assert "Ligne 3 | email" in resultat.stdout
    assert "Traceback" not in resultat.stderr
