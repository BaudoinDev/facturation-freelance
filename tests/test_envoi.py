"""Simulation, statuts et reprises : aucun doublon après une relance du programme."""

from dataclasses import replace
from email import policy
from email.parser import BytesParser
from pathlib import Path
import shutil
import sqlite3
from types import SimpleNamespace

import pytest

from facturation.configuration import charger_configuration
from facturation.configuration_email import ConfigurationEnvoi, ConnexionSMTP
from facturation.envoi import envoyer_facture
from facturation.erreurs_envoi import EnvoiIncertain, ErreurEnvoi, RefusSMTP
from facturation.lecture import lire_factures
from facturation.journal import lire_evenements
from facturation.suivi_envois import lire_etat

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture(params=["csv", "xlsx"])
def campagne(tmp_path, request):
    source = RACINE / f"data/factures_demo.{request.param}"
    fichier = tmp_path / source.name
    shutil.copyfile(source, fichier)
    config = replace(charger_configuration(RACINE / "config.example.env"),
                     database=tmp_path / "registre.sqlite3", sortie=tmp_path / "pdf")
    mail = ConfigurationEnvoi(
        False, "facturation@atelier-demo.test", "reception@boite-locale.test",
        ConnexionSMTP("127.0.0.1", 1025, "none", "", ""),
    )
    return SimpleNamespace(fichier=fichier, facture=lire_factures(fichier).factures[0],
                           config=config, mail=mail)


def test_simulation_sans_smtp_sans_statut_et_piece_jointe_exacte(campagne, monkeypatch):
    def interdit(*args):
        pytest.fail("La simulation ne doit pas appeler SMTP.")
    monkeypatch.setattr("facturation.envoi.transmettre", interdit)
    avant = campagne.fichier.read_bytes()
    resultat = envoyer_facture(campagne.facture, campagne.config,
                              replace(campagne.mail, simulation=True, connexion=None), campagne.fichier)
    assert resultat.action == "simulé"
    assert campagne.fichier.read_bytes() == avant
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) is None
    evenements = lire_evenements(campagne.config.database, campagne.facture.id_facture)
    assert any(e["type_action"] == "envoi" and e["resultat"] == "simule" for e in evenements)
    message = BytesParser(policy=policy.default).parsebytes(resultat.apercu.read_bytes())
    assert str(message["To"]) == "reception@boite-locale.test"
    assert "Studio Nuage Démo" in message.get_body(preferencelist=("plain",)).get_content()
    assert "960,00" in message.get_body(preferencelist=("plain",)).get_content()
    pieces = list(message.iter_attachments())
    assert len(pieces) == 1 and pieces[0].get_content_type() == "application/pdf"
    assert pieces[0].get_payload(decode=True) == (campagne.config.sortie / "FAC-2026-0001.pdf").read_bytes()


def test_acceptation_puis_relance_sans_renvoi_et_donnees_preservees(campagne, monkeypatch):
    messages = []
    monkeypatch.setattr("facturation.envoi.transmettre", lambda message, config: messages.append(message))
    avant = lire_factures(campagne.fichier).factures
    resultat = envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    apres = lire_factures(campagne.fichier).factures
    assert resultat.action == "envoyé"
    assert apres[0] == replace(avant[0], statut="envoyée")
    assert apres[1:] == avant[1:]
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) == "envoyee"
    evenements = lire_evenements(campagne.config.database, campagne.facture.id_facture)
    assert [(e["type_action"], e["resultat"]) for e in evenements if e["type_action"] == "envoi"] == [
        ("envoi", "envoyee"), ("envoi", "en_cours"),
    ]
    envoyer_facture(apres[0], campagne.config, campagne.mail, campagne.fichier)
    assert len(messages) == 1


def test_reimporter_un_ancien_tableur_ne_renvoie_rien(campagne, monkeypatch):
    messages = []
    monkeypatch.setattr("facturation.envoi.transmettre", lambda message, config: messages.append(message))
    ancien = campagne.fichier.read_bytes()
    envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    campagne.fichier.write_bytes(ancien)
    resultat = envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert resultat.action == "déjà envoyée"
    assert len(messages) == 1
    assert lire_factures(campagne.fichier).factures[0].statut == "envoyée"


@pytest.mark.parametrize("indice", [1, 2, 3])
def test_ignore_envoyees_payees_et_retards(campagne, monkeypatch, indice):
    def interdit(*args):
        pytest.fail("Cette facture ne doit pas être envoyée.")
    monkeypatch.setattr("facturation.envoi.transmettre", interdit)
    facture = lire_factures(campagne.fichier).factures[indice]
    resultat = envoyer_facture(facture, campagne.config, campagne.mail, campagne.fichier)
    assert resultat.action.startswith("ignorée")
    assert not campagne.config.database.exists()


def test_echec_certain_conserve_le_statut_et_autorise_un_nouvel_essai(campagne, monkeypatch):
    def refus(*args):
        raise RefusSMTP("Authentification refusée.")
    monkeypatch.setattr("facturation.envoi.transmettre", refus)
    avant = campagne.fichier.read_bytes()
    with pytest.raises(RefusSMTP):
        envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert campagne.fichier.read_bytes() == avant
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) == "echec"
    evenements = lire_evenements(campagne.config.database, campagne.facture.id_facture)
    assert any(e["type_action"] == "envoi" and e["resultat"] == "echec" for e in evenements)
    assert any(e["type_action"] == "erreur" and e["details"] == "RefusSMTP" for e in evenements)
    monkeypatch.setattr("facturation.envoi.transmettre", lambda *args: None)
    assert envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier).action == "envoyé"


def test_resultat_incertain_bloque_toute_reemission(campagne, monkeypatch):
    tentatives = []
    def couper(*args):
        tentatives.append(1)
        raise EnvoiIncertain("Connexion coupée pendant DATA.")
    monkeypatch.setattr("facturation.envoi.transmettre", couper)
    avant = campagne.fichier.read_bytes()
    for _ in range(2):
        with pytest.raises(EnvoiIncertain):
            envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert tentatives == [1]
    assert campagne.fichier.read_bytes() == avant
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) == "incertain"
    evenements = lire_evenements(campagne.config.database, campagne.facture.id_facture)
    assert any(e["type_action"] == "envoi" and e["resultat"] == "incertain" for e in evenements)
    assert any(e["type_action"] == "erreur" and e["details"] == "EnvoiIncertain" for e in evenements)


def test_excel_verrouille_ne_provoque_pas_de_second_email(campagne, monkeypatch):
    import facturation.envoi as envoi
    original = envoi.synchroniser_statut
    messages = []
    monkeypatch.setattr(envoi, "transmettre", lambda message, config: messages.append(message))
    def verrou(*args):
        raise PermissionError("Fichier ouvert dans Excel")
    monkeypatch.setattr(envoi, "synchroniser_statut", verrou)
    resultat = envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert resultat.avertissement
    assert lire_factures(campagne.fichier).factures[0].statut == "à_envoyer"
    monkeypatch.setattr(envoi, "synchroniser_statut", original)
    envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert len(messages) == 1
    assert lire_factures(campagne.fichier).factures[0].statut == "envoyée"


def test_confirmation_sqlite_impossible_apres_acceptation_bloque_la_reprise(campagne, monkeypatch):
    import facturation.envoi as envoi
    original = envoi.enregistrer_resultat
    messages = []
    monkeypatch.setattr(envoi, "transmettre", lambda message, config: messages.append(message))
    def panne(*args):
        raise sqlite3.OperationalError("disque indisponible")
    monkeypatch.setattr(envoi, "enregistrer_resultat", panne)
    with pytest.raises(EnvoiIncertain):
        envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    monkeypatch.setattr(envoi, "enregistrer_resultat", original)
    with pytest.raises(EnvoiIncertain):
        envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert len(messages) == 1
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) == "en_cours"


def test_un_changement_pendant_la_preparation_empeche_le_smtp(campagne, monkeypatch):
    import facturation.envoi as envoi
    original = envoi.composer_message
    def changer(*args):
        message = original(*args)
        campagne.fichier.write_bytes(campagne.fichier.read_bytes() + b"\n")
        return message
    monkeypatch.setattr(envoi, "composer_message", changer)
    monkeypatch.setattr(envoi, "transmettre", lambda *args: pytest.fail("Aucun SMTP attendu."))
    with pytest.raises(ErreurEnvoi, match="changé"):
        envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
    assert lire_etat(campagne.config.database, campagne.facture.id_facture) is None


def test_lancements_simultanes_un_seul_envoi(campagne, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    entre, terminer = Event(), Event()
    messages = []
    def attendre(message, config):
        messages.append(message)
        entre.set()
        assert terminer.wait(5)
    monkeypatch.setattr("facturation.envoi.transmettre", attendre)
    with ThreadPoolExecutor(max_workers=2) as pool:
        premier = pool.submit(envoyer_facture, campagne.facture, campagne.config, campagne.mail, campagne.fichier)
        try:
            assert entre.wait(5)
            with pytest.raises(EnvoiIncertain):
                envoyer_facture(campagne.facture, campagne.config, campagne.mail, campagne.fichier)
        finally:
            terminer.set()
        assert premier.result().action == "envoyé"
    assert len(messages) == 1
