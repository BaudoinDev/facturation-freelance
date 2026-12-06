"""Arrondis monétaires aux limites du centime."""

from decimal import Decimal
import pytest

from facturation.calculs import calculer_montants


@pytest.mark.parametrize(("ht", "taux", "tva", "ttc"), [
    ("800", "20", "160.00", "960.00"),
    ("99.90", "0", "0.00", "99.90"),
    ("0.03", "20", "0.01", "0.04"),
    ("0.05", "10", "0.01", "0.06"),
    ("19.99", "5.5", "1.10", "21.09"),
])
def test_calculs_exacts_et_arrondi_commercial(ht, taux, tva, ttc):
    resultat = calculer_montants(Decimal(ht), Decimal(taux))
    assert resultat.tva == Decimal(tva)
    assert resultat.ttc == Decimal(ttc)
    assert resultat.ht + resultat.tva == resultat.ttc


@pytest.mark.parametrize(("ht", "taux"), [
    ("0", "20"), ("-1", "20"), ("NaN", "20"), ("Infinity", "20"),
    ("10", "101"), ("10", "-1"), ("10", "NaN"), ("1.235", "20"),
])
def test_ne_produit_pas_de_montants_incoherents(ht, taux):
    with pytest.raises(ValueError):
        calculer_montants(Decimal(ht), Decimal(taux))
