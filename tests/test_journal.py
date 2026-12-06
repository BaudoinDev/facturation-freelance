"""Journal SQLite : actions atomiques, erreurs sans details sensibles et consultation."""

from dataclasses import replace
from pathlib import Path
import sqlite3

from facturation.configuration import charger_configuration
from facturation.generation import ErreurGeneration, generer_facture
from facturation.journal import journaliser_erreur, lire_evenements
from facturation.lecture import lire_factures
import pytest
from facturation.cli import main

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def config_pdf(tmp_path):
    return replace(
        charger_configuration(RACINE / "config.example.env"),
        database=tmp_path / "registre.sqlite3", sortie=tmp_path / "pdf",
    )


@pytest.fixture
def facture_pdf():
    return lire_factures(RACINE / "data/factures_demo.csv").factures[0]


def test_creation_et_reutilisation_sont_journalisees(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    second = generer_facture(facture_pdf, config_pdf)
    evenements = lire_evenements(config_pdf.database, facture_pdf.id_facture)
    assert [e["type_action"] for e in evenements] == ["generation", "generation"]
    assert [e["resultat"] for e in evenements] == ["réutilisé", "créé"]
    assert all(e["date_utc"].endswith("+00:00") for e in evenements)
    assert premier.numero == second.numero


def test_erreur_generation_est_journalisee_sans_creer_de_pdf(facture_pdf, config_pdf):
    invalide = replace(facture_pdf, date_prestation=None)
    try:
        generer_facture(invalide, config_pdf)
    except ErreurGeneration:
        pass
    else:
        raise AssertionError("Une mention requise doit faire echouer la generation.")
    evenements = lire_evenements(config_pdf.database, facture_pdf.id_facture)
    assert len(evenements) == 1
    assert evenements[0]["type_action"] == "erreur"
    assert evenements[0]["details"] == "ErreurGeneration"
    assert not config_pdf.sortie.exists()


def test_journal_ne_stocke_pas_le_message_pouvant_contenir_un_secret(tmp_path):
    base = tmp_path / "registre.sqlite3"
    journaliser_erreur(base, "DEMO-001", ValueError("SMTP_PASSWORD=secret"))
    evenement, = lire_evenements(base)
    assert evenement["details"] == "ValueError"
    assert "secret" not in evenement["details"]


def test_lire_journal_filtre_et_borne_les_evenements(tmp_path):
    from facturation.journal import journaliser
    base = tmp_path / "registre.sqlite3"
    for index in range(4):
        journaliser(base, "envoi", f"DEMO-{index % 2}", "simule")
    assert len(lire_evenements(base, "DEMO-1")) == 2
    assert len(lire_evenements(base, limite=2)) == 2
    assert lire_evenements(base, limite=0) == lire_evenements(base, limite=1)


def test_commande_cli_affiche_le_journal(tmp_path, capsys):
    config = tmp_path / ".env"
    database = tmp_path / "journal.sqlite3"
    sortie = tmp_path / "pdf"
    config.write_text(
        f"APP_ENV=demo\nDATABASE_PATH={database.as_posix()}\nPDF_OUTPUT_DIR={sortie.as_posix()}\n",
        encoding="utf-8",
    )
    from facturation.journal import journaliser
    journaliser(database, "relance", "DEMO-001", "envoyee", "niveau=2")
    code = main(["journal", "--config", str(config), "--id", "DEMO-001"])
    assert code == 0
    assert "relance" in capsys.readouterr().out


def test_journal_absent_est_une_lecture_vide(tmp_path):
    config = charger_configuration(RACINE / "config.example.env")
    assert lire_evenements(tmp_path / "absent.sqlite3") == ()
