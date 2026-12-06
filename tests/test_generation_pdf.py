"""PDF, numérotation persistante, interruptions et modifications interdites."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
import hashlib
from pathlib import Path
import sqlite3

from PIL import Image
from pypdf import PdfReader
import pytest

from facturation.configuration import charger_configuration, ErreurConfiguration
from facturation.generation import ErreurGeneration, generer_facture
from facturation.journal import lire_evenements
from facturation.lecture import lire_factures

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


def test_pdf_professionnel_contient_les_mentions_et_montants(facture_pdf, config_pdf):
    resultat = generer_facture(facture_pdf, config_pdf)
    reader = PdfReader(resultat.fichier)
    assert len(reader.pages) == 1
    assert "DEMO-001" in reader.metadata.subject
    texte = reader.pages[0].extract_text()
    for mention in (
        "FAC-2026-0001", "Studio Nuage", "800,00", "160,00", "960,00", "SIREN",
        "FR00000000000", "05/12/2026", "04/01/2027", "néant", "intérêt légal", "40",
        "DONNÉES FICTIVES", "PRESTATION DE SERVICES",
    ):
        assert mention in texte
    assert resultat.action == "créé"


def test_relancer_ne_change_ni_numero_ni_octets(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    avant = premier.fichier.read_bytes()
    second = generer_facture(facture_pdf, config_pdf)
    assert premier.numero == second.numero
    assert premier.fichier == second.fichier
    assert second.action == "réutilisé"
    assert second.fichier.read_bytes() == avant


def test_csv_et_excel_utilisent_la_meme_attribution(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    excel = lire_factures(RACINE / "data/factures_demo.xlsx").factures[0]
    assert generer_facture(excel, config_pdf).numero == premier.numero


def test_sequence_persistante_et_changement_annee(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    second = generer_facture(replace(facture_pdf, id_facture="DEMO-B"), config_pdf)
    suivant = generer_facture(replace(
        facture_pdf, id_facture="DEMO-2027", date_emission=date(2027, 1, 1),
        date_prestation=date(2027, 1, 1),
    ), config_pdf)
    assert [premier.numero, second.numero, suivant.numero] == [
        "FAC-2026-0001", "FAC-2026-0002", "FAC-2027-0001",
    ]


def test_refuse_une_date_anterieure_au_dernier_numero(facture_pdf, config_pdf):
    generer_facture(facture_pdf, config_pdf)
    ancienne = replace(facture_pdf, id_facture="ANCIENNE", date_emission=date(2026, 12, 4))
    with pytest.raises(ErreurGeneration, match="chronologique"):
        generer_facture(ancienne, config_pdf)
    suivante = generer_facture(replace(facture_pdf, id_facture="SUIVANTE"), config_pdf)
    assert suivante.numero == "FAC-2026-0002"


def test_un_echec_de_rendu_ne_consomme_pas_de_numero(facture_pdf, config_pdf, monkeypatch):
    import facturation.generation as generation
    original = generation.construire_pdf

    def echouer(*args):
        raise OSError("disque temporairement indisponible")

    monkeypatch.setattr(generation, "construire_pdf", echouer)
    with pytest.raises(ErreurGeneration, match="disque"):
        generer_facture(facture_pdf, config_pdf)
    assert not list(config_pdf.sortie.glob("*.pdf"))
    assert not list(config_pdf.sortie.glob("*.tmp"))
    monkeypatch.setattr(generation, "construire_pdf", original)
    assert generer_facture(facture_pdf, config_pdf).numero == "FAC-2026-0001"


def test_un_pdf_manquant_est_recree_avec_le_meme_numero(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    empreinte = hashlib.sha256(premier.fichier.read_bytes()).hexdigest()
    premier.fichier.unlink()
    second = generer_facture(facture_pdf, config_pdf)
    assert second.numero == premier.numero
    assert second.action == "recréé"
    assert hashlib.sha256(second.fichier.read_bytes()).hexdigest() == empreinte


def test_reprise_entre_publication_et_commit_sqlite(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    with sqlite3.connect(config_pdf.database) as connexion:
        connexion.execute("DELETE FROM factures_pdf")
    second = generer_facture(facture_pdf, config_pdf)
    assert second.numero == premier.numero
    assert second.fichier == premier.fichier


def test_ne_reaffecte_pas_un_pdf_orphelin_a_un_autre_identifiant(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    with sqlite3.connect(config_pdf.database) as connexion:
        connexion.execute("DELETE FROM factures_pdf")
    with pytest.raises(ErreurGeneration, match="différent"):
        generer_facture(replace(facture_pdf, id_facture="AUTRE-IDENTIFIANT"), config_pdf)
    assert premier.fichier.is_file()


def test_un_changement_de_suivi_ne_recree_pas_la_facture(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    payee = replace(facture_pdf, statut="payée", date_paiement=date(2026, 12, 6))
    assert generer_facture(payee, config_pdf).action == "réutilisé"
    assert premier.fichier.is_file()


def test_un_changement_de_montant_ne_reecrit_pas_la_facture(facture_pdf, config_pdf):
    from decimal import Decimal
    premier = generer_facture(facture_pdf, config_pdf)
    avant = premier.fichier.read_bytes()
    with pytest.raises(ErreurGeneration, match="données ont changé"):
        generer_facture(replace(facture_pdf, montant_ht=Decimal("900")), config_pdf)
    assert premier.fichier.read_bytes() == avant


def test_detecte_un_pdf_modifie(facture_pdf, config_pdf):
    premier = generer_facture(facture_pdf, config_pdf)
    premier.fichier.write_bytes(b"contenu modifie")
    with pytest.raises(ErreurGeneration, match="modifié"):
        generer_facture(facture_pdf, config_pdf)
    assert premier.fichier.read_bytes() == b"contenu modifie"


def test_necrase_pas_un_autre_fichier(facture_pdf, config_pdf):
    config_pdf.sortie.mkdir()
    existant = config_pdf.sortie / "FAC-2026-0001.pdf"
    existant.write_bytes(b"autre fichier a conserver")
    with pytest.raises(ErreurGeneration, match="écrasement"):
        generer_facture(facture_pdf, config_pdf)
    assert existant.read_bytes() == b"autre fichier a conserver"


@pytest.mark.parametrize("champ", ["date_prestation", "client_siren"])
def test_mentions_manquantes_sont_journalisees_sans_creer_de_pdf(champ, facture_pdf, config_pdf):
    with pytest.raises(ErreurGeneration, match="manquant"):
        generer_facture(replace(facture_pdf, **{champ: None}), config_pdf)
    evenement, = lire_evenements(config_pdf.database, facture_pdf.id_facture)
    assert evenement["type_action"] == "erreur"
    assert evenement["resultat"] == "echec"
    assert not config_pdf.sortie.exists()


def test_tva_zero_necessite_un_motif_et_laffiche(config_pdf):
    facture = lire_factures(RACINE / "data/factures_demo.csv").factures[13]
    with pytest.raises(ErreurGeneration, match="motif"):
        generer_facture(replace(facture, motif_tva_zero=None), config_pdf)
    resultat = generer_facture(facture, config_pdf)
    texte = "".join(page.extract_text() for page in PdfReader(resultat.fichier).pages)
    assert "99,90" in texte
    assert "pédagogique" in texte


def test_protege_le_balisage_et_les_accents(facture_pdf, config_pdf):
    facture = replace(facture_pdf, client="Société <Démo> & Cie",
                      designation="Étude <b>non balisée</b> & création d'œuvres")
    resultat = generer_facture(facture, config_pdf)
    texte = "".join(page.extract_text() for page in PdfReader(resultat.fichier).pages)
    assert "<Démo> & Cie" in texte
    assert "<b>non balisée</b>" in texte
    assert "œuvres" in texte


def test_logo_personnalise_et_description_sur_plusieurs_pages(facture_pdf, config_pdf, tmp_path):
    logo = tmp_path / "logo.png"
    Image.new("RGB", (80, 80), "#237F75").save(logo)
    configuration = replace(config_pdf, emetteur=replace(config_pdf.emetteur, logo=logo))
    longue = replace(facture_pdf, designation="Audit et accompagnement des équipes. " * 35)
    resultat = generer_facture(longue, configuration)
    pages = PdfReader(resultat.fichier).pages
    assert len(pages) >= 2
    for numero, page in enumerate(pages, 1):
        assert f"Page {numero}" in page.extract_text()
        assert "FAC-2026-0001" in page.extract_text()


def test_lancements_concurrents_sans_double_attribution(facture_pdf, config_pdf):
    with ThreadPoolExecutor(max_workers=4) as pool:
        sorties = list(pool.map(lambda _: generer_facture(facture_pdf, config_pdf), range(6)))
    assert {sortie.numero for sortie in sorties} == {"FAC-2026-0001"}
    assert len(list(config_pdf.sortie.glob("*.pdf"))) == 1
    with sqlite3.connect(config_pdf.database) as connexion:
        assert connexion.execute("SELECT COUNT(*) FROM factures_pdf").fetchone()[0] == 1


def test_config_absente_et_mode_non_demo_sont_expliques(tmp_path):
    with pytest.raises(ErreurConfiguration, match="introuvable"):
        charger_configuration(tmp_path / "absente.env")
    config = tmp_path / ".env"
    config.write_text("APP_ENV=production\n", encoding="utf-8")
    with pytest.raises(ErreurConfiguration, match="APP_ENV=demo"):
        charger_configuration(config)
