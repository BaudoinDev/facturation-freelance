"""Options mail et codes de sortie, sans contact avec un serveur externe."""

from pathlib import Path
import shutil

import pytest

from facturation.cli import main
from facturation.erreurs_envoi import RefusSMTP
from facturation.lecture import lire_factures

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def commande(tmp_path):
    fichier = tmp_path / "factures.xlsx"
    shutil.copyfile(RACINE / "data/factures_demo.xlsx", fichier)
    config = tmp_path / ".env"
    config.write_text(
        "APP_ENV=demo\nDRY_RUN=true\nDATABASE_PATH=registre.sqlite3\nPDF_OUTPUT_DIR=pdf\n"
        "SMTP_HOST=127.0.0.1\nSMTP_PORT=1025\nSMTP_SECURITY=none\n"
        "SMTP_TEST_RECIPIENT=reception@boite-locale.test\n", encoding="utf-8",
    )
    return ["envoyer", str(fichier), "--id", "DEMO-001", "--config", str(config)], fichier


def test_dry_run_par_defaut_presente_le_message_sans_smtp(commande, monkeypatch, capsys):
    arguments, fichier = commande
    monkeypatch.setattr("facturation.envoi.transmettre", lambda *args: pytest.fail("Pas de SMTP en simulation."))
    avant = fichier.read_bytes()
    assert main(arguments) == 0
    sortie = capsys.readouterr().out
    assert "simulé" in sortie and "960,00" in sortie and "Pièce jointe" in sortie
    assert fichier.read_bytes() == avant


def test_reel_explicite_puis_second_appel_sans_doublon(commande, monkeypatch, capsys):
    arguments, fichier = commande
    messages = []
    monkeypatch.setattr("facturation.envoi.transmettre", lambda message, config: messages.append(message))
    assert main([*arguments, "--reel"]) == 0
    assert lire_factures(fichier).factures[0].statut == "envoyée"
    assert main([*arguments, "--reel"]) == 0
    assert len(messages) == 1
    assert "déjà envoyée" in capsys.readouterr().out


def test_refus_smtp_code_2_sans_trace_technique(commande, monkeypatch, capsys):
    arguments, fichier = commande
    def refuser(*args):
        raise RefusSMTP("Authentification SMTP refusée.")
    monkeypatch.setattr("facturation.envoi.transmettre", refuser)
    assert main([*arguments, "--reel"]) == 2
    capture = capsys.readouterr()
    assert "Authentification" in capture.err
    assert "Traceback" not in capture.err
    assert lire_factures(fichier).factures[0].statut == "à_envoyer"


def test_statut_non_synchronise_code_3_apres_acceptation(commande, monkeypatch, capsys):
    arguments, _ = commande
    monkeypatch.setattr("facturation.envoi.transmettre", lambda *args: None)
    def verrouiller(*args):
        raise PermissionError("Excel ouvert")
    monkeypatch.setattr("facturation.envoi.synchroniser_statut", verrouiller)
    assert main([*arguments, "--reel"]) == 3
    capture = capsys.readouterr()
    assert "Email accepté" in capture.err and "aucun nouvel email" in capture.err


def test_tableur_casse_bloque_avant_smtp(commande, monkeypatch):
    arguments, fichier = commande
    shutil.copyfile(RACINE / "data/factures_invalides.xlsx", fichier)
    monkeypatch.setattr("facturation.envoi.transmettre", lambda *args: pytest.fail("Aucun SMTP attendu."))
    assert main([*arguments, "--reel"]) == 1
    assert not (fichier.parent / "registre.sqlite3").exists()
