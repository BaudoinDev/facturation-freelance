"""Reconstruit le classeur Excel fictif à partir du CSV versionné."""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

RACINE = Path(__file__).resolve().parents[1]
REFERENCE = date(2026, 12, 5)
BLEU = "18354A"
BLANC = "FFFFFF"
DATES = {"date_emission", "date_echeance", "date_derniere_relance", "date_paiement", "date_prestation"}
SCENARIOS = [
    ("DEMO-001", "À envoyer", "Pas de relance avant l'envoi initial."),
    ("DEMO-002", "Envoyée, échéance future", "Ne pas renvoyer la facture."),
    ("DEMO-003", "Payée à temps", "Ne jamais relancer."),
    ("DEMO-004", "Retard de 3 jours, niveau 0", "Seuil exact de la relance 1."),
    ("DEMO-005", "Retard de 15 jours, niveau 1", "Seuil exact de la relance 2."),
    ("DEMO-006", "Retard de 30 jours, niveau 2", "Seuil exact de la relance 3."),
    ("DEMO-007", "Relancée aujourd'hui", "Aucune seconde relance ce jour."),
    ("DEMO-008", "Payée après deux relances", "Ne jamais relancer."),
    ("DEMO-009", "Niveau 3 déjà envoyé", "Aucune quatrième relance."),
    ("DEMO-010", "Retard de 2 jours", "Attendre J+3."),
    ("DEMO-011", "Retard de 5 jours, niveau 0", "Cas demandé : relance 1 attendue."),
    ("DEMO-012", "Retard de 20 jours, niveau 1", "Cas demandé : relance 2 attendue."),
    ("DEMO-013", "Retard de 40 jours, niveau 2", "Cas demandé : relance 3 attendue."),
    ("DEMO-014", "À envoyer, taux de TVA nul", "Cas de calcul sans TVA."),
    ("DEMO-015", "Payée, mois antérieur", "Historique mensuel et délai de paiement."),
    ("DEMO-016", "Échéance aujourd'hui", "Pas encore en retard."),
    ("DEMO-017", "Retard de 1 jour", "Attendre J+3."),
    ("DEMO-018", "Envoyée, montant avec centimes", "Cas de calcul avec centimes."),
]


def convertir_valeur(colonne: str, valeur: str):
    """Convertit seulement les valeurs du CSV fictif pour leur affichage Excel."""
    if valeur == "":
        return None
    if colonne in DATES:
        return date.fromisoformat(valeur)
    if colonne in {"montant_ht", "taux_tva"}:
        return Decimal(valeur)
    if colonne == "niveau_relance":
        return int(valeur)
    return valeur


def ajouter_table(feuille, nom: str, reference: str) -> None:
    """Ajoute les filtres et des bandes alternées pour faciliter la lecture."""
    table = Table(displayName=nom, ref=reference)
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False,
    )
    feuille.add_table(table)


def styliser_entete(feuille, numero: int) -> None:
    """Distingue les intitulés sans ajouter une bordure à chaque cellule."""
    feuille.row_dimensions[numero].height = 34
    for cellule in feuille[numero]:
        cellule.fill = PatternFill("solid", fgColor=BLEU)
        cellule.font = Font(name="Calibri", size=11, bold=True, color=BLANC)
        cellule.alignment = Alignment(vertical="center", wrap_text=True)


def preparer_factures(classeur: Workbook) -> None:
    """Conserve une première ligne de colonnes directement importable par pandas."""
    feuille = classeur.active
    feuille.title = "Factures"
    with (RACINE / "data/factures_demo.csv").open(
        encoding="utf-8-sig", newline="",
    ) as source:
        lecteur = csv.DictReader(source, delimiter=";")
        colonnes = lecteur.fieldnames
        feuille.append(colonnes)
        for ligne in lecteur:
            feuille.append([convertir_valeur(nom, ligne[nom]) for nom in colonnes])
    feuille.freeze_panes = "B2"
    feuille.sheet_view.showGridLines = False
    feuille.sheet_view.zoomScale = 85
    largeurs = [16, 28, 36, 41, 42, 18, 15, 20, 20, 18, 26, 20, 20, 22, 22, 25, 65]
    for index, largeur in enumerate(largeurs, start=1):
        feuille.column_dimensions[get_column_letter(index)].width = largeur
    for ligne in feuille.iter_rows(min_row=2):
        feuille.row_dimensions[ligne[0].row].height = 34
        for cellule in ligne:
            cellule.font = Font(name="Calibri", size=11, color="243746")
            cellule.alignment = Alignment(vertical="center", wrap_text=True)
            nom = colonnes[cellule.column - 1]
            if nom in DATES:
                cellule.number_format = "dd/mm/yyyy"
            elif nom == "montant_ht":
                cellule.number_format = '#,##0.00" €"'
                cellule.alignment = Alignment(horizontal="right", vertical="center")
            elif nom == "taux_tva":
                cellule.number_format = '0" %"'
    styliser_entete(feuille, 1)
    ajouter_table(feuille, "FacturesDemo", feuille.dimensions)
    ajouter_statuts(feuille)
    feuille.print_title_rows = "1:1"
    feuille.print_options.horizontalCentered = True
    feuille.page_setup.orientation = "landscape"
    feuille.page_setup.paperSize = feuille.PAPERSIZE_A3
    feuille.sheet_properties.pageSetUpPr.fitToPage = True
    feuille.page_setup.fitToWidth = 1
    feuille.page_setup.fitToHeight = 0
    feuille.print_area = feuille.dimensions


def ajouter_statuts(feuille) -> None:
    """Propose les quatre statuts ; la vraie validation arrivera à l'étape 2."""
    plage = f"J2:J{feuille.max_row}"
    choix = DataValidation(
        type="list", formula1='"à_envoyer,envoyée,payée,en_retard"',
        allow_blank=False,
    )
    choix.errorTitle = "Statut inconnu"
    choix.error = "Choisir un des quatre statuts proposés."
    choix.showErrorMessage = True
    feuille.add_data_validation(choix)
    choix.add(plage)
    couleurs = {
        "à_envoyer": "E6EFF8", "envoyée": "EDF1F4",
        "payée": "DFF2E7", "en_retard": "FCE6DD",
    }
    for statut, couleur in couleurs.items():
        feuille.conditional_formatting.add(
            plage,
            FormulaRule(
                formula=[f'$J2="{statut}"'],
                fill=PatternFill("solid", fgColor=couleur),
            ),
        )


def preparer_guide(classeur: Workbook) -> None:
    """Explique le jeu de démonstration sans mélanger ses notes aux factures."""
    feuille = classeur.create_sheet("Guide")
    feuille.sheet_view.showGridLines = False
    feuille.column_dimensions["A"].width = 19
    feuille.column_dimensions["B"].width = 48
    feuille.column_dimensions["C"].width = 60
    feuille.merge_cells("A1:C1")
    feuille["A1"] = "FACTURATION FREELANCE — JEU DE DÉMONSTRATION"
    feuille["A1"].font = Font(name="Calibri", size=18, bold=True, color=BLEU)
    feuille.row_dimensions[1].height = 38
    feuille.append(["Date de référence", REFERENCE])
    feuille["B2"].number_format = "dd/mm/yyyy"
    feuille.merge_cells("A4:C4")
    feuille["A4"] = "18 factures fictives. Aucune adresse email réelle. Aucun envoi."
    feuille.merge_cells("A5:C5")
    feuille["A5"] = "Onglet Factures : filtres en ligne 1 ; montants en EUR ; TVA en points (20 = 20 %)."
    feuille.merge_cells("A6:C6")
    feuille["A6"] = "Les résultats attendus ci-dessous seront implémentés et testés aux étapes suivantes."
    feuille.append([])
    feuille.append(["Identifiant", "Situation au 05/12/2026", "Point à démontrer"])
    for scenario in SCENARIOS:
        feuille.append(scenario)
    for ligne in feuille.iter_rows(min_row=2):
        feuille.row_dimensions[ligne[0].row].height = 30
        for cellule in ligne:
            cellule.font = Font(name="Calibri", size=11, color="243746")
            cellule.alignment = Alignment(vertical="center", wrap_text=True)
    styliser_entete(feuille, 8)
    ajouter_table(feuille, "ScenariosDemo", f"A8:C{feuille.max_row}")
    feuille.freeze_panes = "B9"
    feuille.print_area = feuille.dimensions
    feuille.page_setup.orientation = "landscape"
    feuille.sheet_properties.pageSetUpPr.fitToPage = True
    feuille.page_setup.fitToWidth = 1
    feuille.page_setup.fitToHeight = 1


def main() -> None:
    """Remplace uniquement le classeur de démo ; ne lit aucun fichier privé."""
    classeur = Workbook()
    preparer_factures(classeur)
    preparer_guide(classeur)
    destination = RACINE / "data/factures_demo.xlsx"
    classeur.save(destination)
    print(f"Classeur créé : {destination.name} (18 factures fictives).")


if __name__ == "__main__":
    main()
