"""Imports complets : erreurs lisibles et aucune perte silencieuse de lignes."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
import pytest

from facturation.lecture import ErreurTableur, lire_factures
from facturation.modeles import COLONNES

RACINE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_les_18_factures_de_demo_sont_valides(extension):
    resultat = lire_factures(RACINE / f"data/factures_demo.{extension}")
    assert resultat.est_valide
    assert len(resultat.factures) == 18
    assert resultat.factures[0].montant_ht == Decimal("800.00")
    assert resultat.factures[0].date_emission == date(2026, 12, 5)
    assert resultat.factures[2].date_paiement == date(2026, 10, 20)


def test_csv_et_excel_donnent_exactement_les_memes_objets():
    assert (
        lire_factures(RACINE / "data/factures_demo.csv")
        == lire_factures(RACINE / "data/factures_demo.xlsx")
    )


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_les_fichiers_casses_conservent_la_ligne_valide(extension):
    resultat = lire_factures(RACINE / f"data/factures_invalides.{extension}")
    assert not resultat.est_valide
    assert len(resultat.factures) == 1
    assert resultat.lignes_invalides == 11
    assert len(resultat.erreurs) == 13
    assert resultat.factures[0].id_facture == "DEMO-001"
    assert any(e.ligne == 3 and e.colonne == "email" for e in resultat.erreurs)
    assert {e.ligne for e in resultat.erreurs if e.colonne == "id_facture"} == {12, 13}


def test_continuer_apres_une_erreur_sans_modifier_le_fichier(ligne_base, ecrire_csv):
    chemin = ecrire_csv([
        ligne_base,
        ligne_base | {"id_facture": "DEMO-B", "email": "invalide"},
        ligne_base | {"id_facture": "DEMO-C"},
    ])
    avant = chemin.read_bytes()
    resultat = lire_factures(chemin)
    assert [f.id_facture for f in resultat.factures] == ["DEMO-001", "DEMO-C"]
    assert resultat.lignes_invalides == 1
    assert resultat.erreurs[0].ligne == 3
    assert chemin.read_bytes() == avant


def test_tous_les_identifiants_en_double_sont_exclus(ligne_base, ecrire_csv):
    resultat = lire_factures(ecrire_csv([
        ligne_base, ligne_base | {"id_facture": "UNIQUE"},
        ligne_base | {"id_facture": "  DEMO-001  "},
    ]))
    assert [f.id_facture for f in resultat.factures] == ["UNIQUE"]
    assert {e.ligne for e in resultat.erreurs} == {2, 4}
    assert resultat.lignes_invalides == 2


def test_les_lignes_vides_ne_decalent_pas_les_numeros(ligne_base, ecrire_csv):
    resultat = lire_factures(ecrire_csv([
        ligne_base, {}, ligne_base | {"id_facture": "DEMO-B", "email": "invalide"},
    ]))
    assert len(resultat.factures) == 1
    assert resultat.lignes_vides == 1
    assert resultat.erreurs[0].ligne == 4


def test_preserve_le_nom_client_na_et_ignore_les_colonnes_de_notes(ligne_base, ecrire_csv):
    chemin = ecrire_csv(
        [ligne_base | {"client": "NA", "notes": "information facultative"}],
        colonnes=(*COLONNES, "notes"),
    )
    resultat = lire_factures(chemin)
    assert resultat.est_valide
    assert resultat.factures[0].client == "NA"


@pytest.mark.parametrize("colonnes", [
    tuple(colonne for colonne in COLONNES if colonne != "email"),
    ("id_facture", "email", "email"),
])
def test_les_entetes_incorrects_produisent_une_erreur_de_fichier(colonnes, ligne_base, ecrire_csv):
    with pytest.raises(ErreurTableur, match="Colonnes"):
        lire_factures(ecrire_csv([ligne_base], colonnes=colonnes))


@pytest.mark.parametrize("contenu", [
    "", ";".join(COLONNES) + "\n", ",".join(COLONNES) + "\n",
    ";".join(COLONNES) + "\n" + ";".join(["valeur"] * 14) + "\n",
])
def test_csv_vides_ou_malformes_ne_sont_pas_acceptes(contenu, tmp_path):
    chemin = tmp_path / "casse.csv"
    chemin.write_text(contenu, encoding="utf-8")
    with pytest.raises(ErreurTableur):
        lire_factures(chemin)


def test_signale_un_csv_non_utf8(tmp_path):
    chemin = tmp_path / "encodage.csv"
    chemin.write_bytes(b"client;email\n\xff;compta@demo.test")
    with pytest.raises(ErreurTableur, match="UTF-8"):
        lire_factures(chemin)


def test_signale_un_fichier_introuvable(tmp_path):
    with pytest.raises(ErreurTableur, match="introuvable"):
        lire_factures(tmp_path / "absent.xlsx")


def test_refuse_un_format_non_pris_en_charge(tmp_path):
    with pytest.raises(ErreurTableur, match="Format"):
        lire_factures(tmp_path / "factures.pdf")


def test_signale_un_classeur_endommage(tmp_path):
    chemin = tmp_path / "casse.xlsx"
    chemin.write_bytes(b"ceci n est pas un fichier Excel")
    with pytest.raises(ErreurTableur, match="endommag"):
        lire_factures(chemin)


def test_une_autre_feuille_peut_etre_choisie(ligne_base, tmp_path):
    chemin = tmp_path / "autre.xlsx"
    livre = Workbook()
    livre.active.title = "Mes factures"
    livre.active.append(COLONNES)
    livre.active.append([ligne_base[colonne] for colonne in COLONNES])
    livre.save(chemin)
    livre.close()
    with pytest.raises(ErreurTableur, match="Feuille 'Factures'"):
        lire_factures(chemin)
    assert len(lire_factures(chemin, feuille="Mes factures").factures) == 1
