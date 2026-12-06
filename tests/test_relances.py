"""Calendrier et registre des relances : seuils, paiements et absence de doublon."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from facturation.calendrier_relances import HistoriqueRelances, decider_relance
from facturation.lecture import lire_factures
from facturation.journal import lire_evenements
from facturation.suivi_relances import (
    confirmer_paiement,
    enregistrer_resultat_relance,
    lire_historique,
    reserver_relance,
)


@pytest.fixture
def facture_relance():
    fichier = __import__("pathlib").Path(__file__).resolve().parents[1] / "data/factures_demo.csv"
    source = lire_factures(fichier)
    facture = next(f for f in source.factures if f.statut in {"envoyée", "en_retard"})
    return replace(
        facture,
        statut="envoyée",
        date_echeance=date(2026, 12, 5),
        date_derniere_relance=None,
        niveau_relance=0,
        date_paiement=None,
    )


@pytest.mark.parametrize(("retard", "niveau"), [(2, None), (3, 1), (14, 1), (15, 2), (29, 2), (30, 3), (40, 3)])
def test_seuils_exactes_et_un_seul_niveau_par_traitement(facture_relance, retard, niveau):
    jour = date(2026, 12, 5) + timedelta(days=retard)
    historique = HistoriqueRelances(niveau=1, derniere_date=date(2026, 12, 6)) if retard >= 15 else None
    if retard >= 30:
        historique = HistoriqueRelances(niveau=2, derniere_date=date(2026, 12, 20))
    decision = decider_relance(facture_relance, jour, historique)
    assert decision.niveau == niveau
    assert decision.retard == retard


def test_facture_payee_et_paiement_historique_ne_sont_pas_relances(facture_relance):
    jour = date(2026, 12, 8)
    payee = replace(facture_relance, statut="payée", date_paiement=date(2026, 12, 7))
    assert decider_relance(payee, jour).raison == "facture payée"
    assert decider_relance(facture_relance, jour, HistoriqueRelances(payee=True)).raison == "facture payée"


def test_une_relance_par_jour_et_niveau_suivant_le_jour_apres(facture_relance, tmp_path):
    base = tmp_path / "historique.sqlite3"
    jour = date(2026, 12, 8)
    decision = decider_relance(facture_relance, jour)
    assert decision.niveau == 1
    reserve = reserver_relance(base, facture_relance, jour, 1, "<r1@test.local>", facture_relance.email)
    assert reserve.niveau == 1
    enregistrer_resultat_relance(base, facture_relance.id_facture, 1, "envoyee")
    evenements = lire_evenements(base, facture_relance.id_facture)
    assert [(e["type_action"], e["resultat"]) for e in evenements] == [
        ("relance", "envoyee"), ("relance", "en_cours"),
    ]
    bloque = reserver_relance(base, facture_relance, jour, 1, "<r1bis@test.local>", facture_relance.email)
    assert bloque.niveau is None
    lendemain = reserver_relance(base, facture_relance, date(2026, 12, 9), 2, "<r2@test.local>", facture_relance.email)
    assert lendemain.niveau is None  # Le seuil J+15 n'est pas atteint.


def test_paiement_confirme_est_conserve_dans_sqlite(facture_relance, tmp_path):
    base = tmp_path / "historique.sqlite3"
    payee = replace(facture_relance, date_paiement=date(2026, 12, 7))
    confirmer_paiement(base, payee)
    assert lire_historique(base, facture_relance.id_facture).payee
