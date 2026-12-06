"""Un vrai échange SMTP local valide le MIME, le PDF et le statut."""

from dataclasses import replace
from email import policy
from email.parser import BytesParser
from pathlib import Path
import shutil
import socket

from aiosmtpd.controller import Controller
import pytest

from facturation.configuration import charger_configuration
from facturation.configuration_email import ConfigurationEnvoi, ConnexionSMTP
from facturation.envoi import envoyer_facture
from facturation.lecture import lire_factures
from facturation.smtp_local import BoiteLocale, preparer_demo_locale

RACINE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_reception_smtp_locale_sans_doublon_avec_pdf(extension, tmp_path):
    with socket.socket() as disponible:
        disponible.bind(("127.0.0.1", 0))
        port = disponible.getsockname()[1]
    boite = BoiteLocale(tmp_path / "reception")
    serveur = Controller(boite, hostname="127.0.0.1", port=port, ready_timeout=5)
    serveur.start()
    try:
        fichier = tmp_path / f"factures.{extension}"
        shutil.copyfile(RACINE / f"data/factures_demo.{extension}", fichier)
        facture = lire_factures(fichier).factures[0]
        config = replace(charger_configuration(RACINE / "config.example.env"),
                         database=tmp_path / "registre.sqlite3", sortie=tmp_path / "pdf")
        mail = ConfigurationEnvoi(False, "facturation@atelier-demo.test",
                                 "reception@boite-locale.test", ConnexionSMTP("127.0.0.1", port, "none", "", ""))
        resultat = envoyer_facture(facture, config, mail, fichier)
        assert resultat.action == "envoyé"
        assert len(boite.messages) == 1
        message = BytesParser(policy=policy.default).parsebytes(boite.messages[0].read_bytes())
        assert str(message["To"]) == "reception@boite-locale.test"
        assert str(message["X-Demo-Original-To"]) == "compta@studio-nuage.test"
        assert "Studio Nuage" in message.get_body(preferencelist=("plain",)).get_content()
        piece, = list(message.iter_attachments())
        assert piece.get_filename() == "FAC-2026-0001.pdf"
        assert piece.get_payload(decode=True) == (config.sortie / piece.get_filename()).read_bytes()
        facture_apres = lire_factures(fichier).factures[0]
        assert facture_apres.statut == "envoyée"
        envoyer_facture(facture_apres, config, mail, fichier)
        assert len(boite.messages) == 1
    finally:
        serveur.stop()


def test_preparer_la_boite_locale_preserve_les_fichiers_existants(tmp_path):
    tableur, config = preparer_demo_locale(tmp_path, 1025)
    assert tableur.is_file()
    assert "SMTP_TEST_RECIPIENT=reception@boite-locale.test" in config.read_text(encoding="utf-8")
    config.write_text("# reglage personnel a conserver\n", encoding="utf-8")
    avant = tableur.read_bytes()
    preparer_demo_locale(tmp_path, 1025)
    assert config.read_text(encoding="utf-8") == "# reglage personnel a conserver\n"
    assert tableur.read_bytes() == avant
