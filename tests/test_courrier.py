"""MIME et intégrité du PDF, y compris les modèles d'email incorrects."""

from dataclasses import replace
from pathlib import Path

import pytest

from facturation.configuration import charger_configuration
from facturation.configuration_email import ConfigurationEnvoi
from facturation.courrier import composer_message
from facturation.erreurs_envoi import ErreurEnvoi
from facturation.generation import generer_facture
from facturation.lecture import lire_factures

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def elements(tmp_path):
    facture = lire_factures(RACINE / "data/factures_demo.csv").factures[0]
    config = replace(charger_configuration(RACINE / "config.example.env"),
                     database=tmp_path / "registre.sqlite3", sortie=tmp_path / "pdf")
    pdf = generer_facture(facture, config)
    mail = ConfigurationEnvoi(True, "facturation@atelier-demo.test", None)
    return facture, config, pdf, mail


def test_pdf_modifie_avant_composition_est_refuse(elements):
    facture, config, pdf, mail = elements
    pdf.fichier.write_bytes(b"piece jointe modifiee")
    with pytest.raises(ErreurEnvoi, match="changé"):
        composer_message(facture, pdf, mail, config.emetteur)


@pytest.mark.parametrize("sujet", ["Objet\nBcc: autre@demo.test", ""])
def test_objet_invalide_najoute_pas_den_tete(elements, tmp_path, monkeypatch, sujet):
    facture, config, pdf, mail = elements
    dossier = tmp_path / "templates/emails"
    dossier.mkdir(parents=True)
    (dossier / "facture_sujet.txt").write_text(sujet, encoding="utf-8")
    (dossier / "facture_message.txt").write_text("Bonjour $client", encoding="utf-8")
    monkeypatch.setattr("facturation.courrier.RACINE", tmp_path)
    with pytest.raises(ErreurEnvoi, match="Objet"):
        composer_message(facture, pdf, mail, config.emetteur)


def test_variable_inconnue_du_modele_est_signalee(elements, tmp_path, monkeypatch):
    facture, config, pdf, mail = elements
    dossier = tmp_path / "templates/emails"
    dossier.mkdir(parents=True)
    (dossier / "facture_sujet.txt").write_text("Facture $inconnue", encoding="utf-8")
    (dossier / "facture_message.txt").write_text("Bonjour $client", encoding="utf-8")
    monkeypatch.setattr("facturation.courrier.RACINE", tmp_path)
    with pytest.raises(ErreurEnvoi, match="Modèle"):
        composer_message(facture, pdf, mail, config.emetteur)
