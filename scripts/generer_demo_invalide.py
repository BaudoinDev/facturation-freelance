"""Crée un exemple volontairement cassé, sans toucher aux factures valides."""

import csv
from decimal import InvalidOperation
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill

from generer_demo import convertir_valeur

RACINE = Path(__file__).resolve().parents[1]
CHAMPS_INCORRECTS = {
    3: ["email"], 4: ["montant_ht"], 5: ["date_echeance"], 6: ["statut"],
    7: ["date_emission"], 8: ["client"], 9: ["date_paiement"], 10: ["niveau_relance"],
    11: ["email", "montant_ht", "taux_tva"], 12: ["id_facture"], 13: ["id_facture"],
}


def creer_lignes_invalides() -> tuple[list[str], list[dict]]:
    with (RACINE / "data/factures_demo.csv").open(encoding="utf-8-sig", newline="") as source:
        lecteur = csv.DictReader(source, delimiter=";")
        colonnes = lecteur.fieldnames
        lignes = list(lecteur)[:12]
    lignes[1]["email"] = "adresse-sans-arobase.test"
    lignes[2]["montant_ht"] = "-50.00"
    lignes[3]["date_echeance"] = "2026-10-01"
    lignes[4]["statut"] = "annulée"
    lignes[5]["date_emission"] = "31/02/2026"
    lignes[6]["client"] = ""
    lignes[7]["date_paiement"] = ""
    lignes[8]["niveau_relance"] = "4"
    lignes[9].update(email="abc@@atelier.test", montant_ht="nan", taux_tva="120")
    lignes[10]["id_facture"] = lignes[11]["id_facture"]
    return colonnes, lignes


def valeur_excel(colonne: str, valeur: str):
    """Garde les valeurs incorrectes visibles telles qu'elles ont été saisies."""
    try:
        resultat = convertir_valeur(colonne, valeur)
        if hasattr(resultat, "is_finite") and not resultat.is_finite():
            return valeur
        return resultat
    except (ValueError, InvalidOperation):
        return valeur


def main() -> None:
    colonnes, lignes = creer_lignes_invalides()
    with (RACINE / "data/factures_invalides.csv").open(
        "w", encoding="utf-8-sig", newline="",
    ) as destination:
        writer = csv.DictWriter(destination, fieldnames=colonnes, delimiter=";", lineterminator="\n")
        writer.writeheader()
        writer.writerows(lignes)
    classeur = load_workbook(RACINE / "data/factures_demo.xlsx")
    feuille = classeur["Factures"]
    for numero, ligne in enumerate(lignes, start=2):
        for index, colonne in enumerate(colonnes, start=1):
            cellule = feuille.cell(numero, index)
            cellule.value = valeur_excel(colonne, ligne[colonne])
            if colonne in CHAMPS_INCORRECTS.get(numero, []):
                cellule.fill = PatternFill("solid", fgColor="FCE6DD")
                cellule.font = Font(name="Calibri", size=11, color="9C2525", bold=True)
    feuille.delete_rows(len(lignes) + 2, feuille.max_row - len(lignes) - 1)
    reference = f"A1:{get_column_letter(len(colonnes))}{len(lignes) + 1}"
    feuille.tables["FacturesDemo"].ref = reference
    feuille.tables["FacturesDemo"].autoFilter.ref = reference
    feuille.print_area = reference
    for choix in feuille.data_validations.dataValidation:
        choix.sqref = f"J2:J{len(lignes) + 1}"
    del classeur["Guide"]
    guide = classeur.create_sheet("Guide")
    guide.sheet_view.showGridLines = False
    guide.append(["EXEMPLE VOLONTAIREMENT INVALIDE"])
    guide.append(["12 factures : 1 valide, 11 invalides, 13 anomalies attendues."])
    guide.append(["Les cellules incorrectes sont mises en évidence dans l'onglet Factures."])
    guide.append(["Utilise la commande verifier pour obtenir les numéros de ligne et les explications."])
    guide.column_dimensions["A"].width = 105
    guide.freeze_panes = None
    for ligne in guide:
        guide.row_dimensions[ligne[0].row].height = 30
    classeur.save(RACINE / "data/factures_invalides.xlsx")
    classeur.close()
    print("Exemples invalides créés : factures_invalides.csv et factures_invalides.xlsx.")


if __name__ == "__main__":
    main()
