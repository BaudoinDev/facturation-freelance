"""Calculs monétaires en décimal : aucun calcul de TVA avec des flottants."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext


@dataclass(frozen=True)
class Montants:
    ht: Decimal
    tva: Decimal
    ttc: Decimal


def calculer_montants(ht: Decimal, taux: Decimal) -> Montants:
    if not ht.is_finite() or ht <= 0 or not taux.is_finite() or not 0 <= taux <= 100:
        raise ValueError("Montant HT ou taux de TVA invalide.")
    with localcontext() as contexte:
        contexte.prec = max(28, len(ht.as_tuple().digits) + len(taux.as_tuple().digits) + 6)
        arrondi_ht = ht.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if ht != arrondi_ht:
            raise ValueError("Le montant HT ne peut pas dépasser deux décimales.")
        ht = arrondi_ht
        tva = (ht * taux / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return Montants(ht, tva, ht + tva)


def euros(valeur: Decimal) -> str:
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",") + " €"
