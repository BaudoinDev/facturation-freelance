"""Vérifie le parcours utilisateur et l'absence d'effets sur un tableur cassé."""

from pathlib import Path
import pytest

from facturation.cli import main

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def fichier_config(tmp_path):
    chemin = tmp_path / ".env"
    chemin.write_text(
        "APP_ENV=demo\nDATABASE_PATH=registre.sqlite3\nPDF_OUTPUT_DIR=pdf\n", encoding="utf-8",
    )
    return chemin


def test_generer_puis_relancer_reutilise_le_pdf(fichier_config, capsys):
    arguments = [
        "generer", str(RACINE / "data/factures_demo.xlsx"), "--id", "DEMO-001",
        "--config", str(fichier_config),
    ]
    assert main(arguments) == 0
    assert "PDF créé" in capsys.readouterr().out
    assert main(arguments) == 0
    assert "PDF réutilisé" in capsys.readouterr().out


def test_un_tableur_casse_ne_genere_aucun_pdf(fichier_config, capsys):
    assert main([
        "generer", str(RACINE / "data/factures_invalides.xlsx"),
        "--id", "DEMO-001", "--config", str(fichier_config),
    ]) == 1
    assert not (fichier_config.parent / "registre.sqlite3").exists()
    assert not (fichier_config.parent / "pdf").exists()
    assert "Ligne 3 | email" in capsys.readouterr().out


def test_identifiant_absent_ne_cree_pas_de_registre(fichier_config, capsys):
    assert main([
        "generer", str(RACINE / "data/factures_demo.xlsx"),
        "--id", "ABSENT", "--config", str(fichier_config),
    ]) == 2
    assert not (fichier_config.parent / "registre.sqlite3").exists()
    assert "introuvable" in capsys.readouterr().err
