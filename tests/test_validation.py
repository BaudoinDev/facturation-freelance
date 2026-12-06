"""Règles métier de saisie : montants, coordonnées et cohérence des états."""

from datetime import date
from decimal import Decimal

import pytest

from facturation.validation import valider_ligne


@pytest.mark.parametrize(("modifications", "colonne"), [
    ({"email": "sans-arobase.test"}, "email"),
    ({"email": "abc@@demo.test"}, "email"),
    ({"email": "a b@demo.test"}, "email"),
    ({"email": "a\nb@demo.test"}, "email"),
    ({"email": ".abc@demo.test"}, "email"),
    ({"email": "a..b@demo.test"}, "email"),
    ({"email": "abc@-demo.test"}, "email"),
    ({"email": "abc@demo"}, "email"),
    ({"email": ""}, "email"),
    ({"montant_ht": "0"}, "montant_ht"),
    ({"montant_ht": "-0.01"}, "montant_ht"),
    ({"montant_ht": "NaN"}, "montant_ht"),
    ({"montant_ht": "Infinity"}, "montant_ht"),
    ({"montant_ht": "1.234"}, "montant_ht"),
    ({"montant_ht": "1 250,00"}, "montant_ht"),
    ({"montant_ht": "deux cents"}, "montant_ht"),
    ({"taux_tva": "-1"}, "taux_tva"),
    ({"taux_tva": "101"}, "taux_tva"),
    ({"date_emission": "2026-02-30"}, "date_emission"),
    ({"date_emission": "02-03-2026"}, "date_emission"),
    ({"date_echeance": "2026-01-01"}, "date_echeance"),
    ({"date_echeance": ""}, "date_echeance"),
    ({"statut": "annulée"}, "statut"),
    ({"niveau_relance": "4"}, "niveau_relance"),
    ({"niveau_relance": "1.5"}, "niveau_relance"),
    ({"client": "  "}, "client"),
    ({"id_facture": ""}, "id_facture"),
    ({"adresse": ""}, "adresse"),
    ({"designation": ""}, "designation"),
    ({"statut": "payée"}, "date_paiement"),
    ({"date_paiement": "2026-12-06"}, "date_paiement"),
    ({"statut": "payée", "date_paiement": "2026-12-01"}, "date_paiement"),
    ({"statut": "en_retard", "niveau_relance": "1"}, "date_derniere_relance"),
    ({"date_derniere_relance": "2027-01-07"}, "date_derniere_relance"),
    ({"niveau_relance": "1", "date_derniere_relance": "2027-01-07"}, "niveau_relance"),
    ({"statut": "en_retard", "niveau_relance": "1",
      "date_derniere_relance": "2027-01-04"}, "date_derniere_relance"),
    ({"statut": "payée", "niveau_relance": "1", "date_paiement": "2027-01-08",
      "date_derniere_relance": "2027-01-09"}, "date_derniere_relance"),
])
def test_une_saisie_incorrecte_exclut_la_facture(ligne_base, modifications, colonne):
    facture, erreurs = valider_ligne(ligne_base | modifications, 7)
    assert facture is None
    assert colonne in {erreur.colonne for erreur in erreurs}
    assert all(erreur.ligne == 7 and erreur.message for erreur in erreurs)


def test_signale_toutes_les_erreurs_de_la_meme_ligne(ligne_base):
    facture, erreurs = valider_ligne(
        ligne_base | {"email": "invalide", "montant_ht": "-20", "statut": "inconnu"}, 3,
    )
    assert facture is None
    assert {erreur.colonne for erreur in erreurs} == {"email", "montant_ht", "statut"}


def test_convertit_les_formats_francais_sans_perdre_les_centimes(ligne_base):
    facture, erreurs = valider_ligne(ligne_base | {
        "client": "  Atelier Démo  ", "montant_ht": "800,50",
        "date_emission": "05/12/2026", "email": "compta+factures@atelier-demo.test",
    }, 2)
    assert not erreurs
    assert facture.client == "Atelier Démo"
    assert facture.montant_ht == Decimal("800.50")
    assert facture.date_emission == date(2026, 12, 5)


def test_accepte_une_facture_payee_apres_relance(ligne_base):
    facture, erreurs = valider_ligne(ligne_base | {
        "statut": "payée", "niveau_relance": "2", "date_paiement": "2027-01-25",
        "date_derniere_relance": "2027-01-19", "taux_tva": "0",
    }, 2)
    assert not erreurs
    assert facture.niveau_relance == 2
    assert facture.taux_tva == Decimal("0")

@pytest.mark.parametrize(("modifications", "colonne"), [
    ({"date_prestation": "2026-12-06"}, "date_prestation"),
    ({"date_prestation": "31/02/2026"}, "date_prestation"),
    ({"client_siren": "12345"}, "client_siren"),
    ({"client_tva": "TVA-invalide"}, "client_tva"),
])
def test_champs_facultatifs_du_pdf_sont_valides_si_renseignes(ligne_base, modifications, colonne):
    facture, erreurs = valider_ligne(ligne_base | modifications, 2)
    assert facture is None
    assert colonne in {erreur.colonne for erreur in erreurs}
