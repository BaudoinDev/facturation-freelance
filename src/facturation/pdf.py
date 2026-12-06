"""Modèle ReportLab : texte sélectionnable, accents, logo et mise en page A4."""

from functools import partial
import json
from pathlib import Path
from threading import Lock
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .calculs import Montants, euros
from .configuration import Emetteur, RACINE
from .modeles import Facture

LARGEUR = A4[0] - 84
VERROU_POLICES = Lock()


def charger_modele() -> dict:
    return json.loads((RACINE / "templates/facture/modele.json").read_text(encoding="utf-8"))


def preparer_polices() -> None:
    """Les polices Vera sont fournies par ReportLab, sans téléchargement de fontes."""
    with VERROU_POLICES:
        if "Facturation" in pdfmetrics.getRegisteredFontNames():
            return
        dossier = Path(reportlab.__file__).resolve().parent / "fonts"
        pdfmetrics.registerFont(TTFont("Facturation", str(dossier / "Vera.ttf")))
        pdfmetrics.registerFont(TTFont("Facturation-Bold", str(dossier / "VeraBd.ttf")))
        pdfmetrics.registerFontFamily(
            "Facturation", normal="Facturation", bold="Facturation-Bold",
        )


def texte(valeur: object) -> str:
    chaine = str(valeur).replace("—", "-").replace("–", "-").replace("‑", "-")
    return escape(chaine).replace("\n", "<br/>")


def paragraphe(valeur: object, taille: float = 9, gras: bool = False, droite: bool = False):
    style = ParagraphStyle(
        "facture", fontName="Facturation-Bold" if gras else "Facturation",
        fontSize=taille, leading=taille * 1.45, textColor=colors.HexColor("#243746"),
        alignment=TA_RIGHT if droite else 0, spaceAfter=3,
    )
    return Paragraph(texte(valeur), style)


def entete_pied(canvas, document, numero: str, emetteur: Emetteur, modele: dict) -> None:
    canvas.saveState()
    bleu = colors.HexColor(modele["couleur_principale"])
    vert = colors.HexColor(modele["couleur_accent"])
    canvas.setFillColor(bleu)
    canvas.rect(0, A4[1] - 7, A4[0], 7, fill=1, stroke=0)
    if emetteur.logo:
        canvas.drawImage(str(emetteur.logo), 42, A4[1] - 79, 35, 35, preserveAspectRatio=True, mask="auto")
    else:
        canvas.setFillColor(vert)
        canvas.roundRect(42, A4[1] - 79, 35, 35, 7, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Facturation-Bold", 13)
        canvas.drawCentredString(59.5, A4[1] - 66, "FF")
    canvas.setFillColor(bleu)
    canvas.setFont("Facturation-Bold", 9)
    canvas.drawString(88, A4[1] - 55, modele["marque"])
    canvas.setFont("Facturation", 8)
    canvas.drawString(88, A4[1] - 70, "Automatisation de facturation")
    canvas.setFont("Facturation-Bold", 24)
    canvas.drawRightString(A4[0] - 42, A4[1] - 55, "FACTURE")
    canvas.setFont("Facturation", 9)
    canvas.drawRightString(A4[0] - 42, A4[1] - 73, numero)
    canvas.setStrokeColor(colors.HexColor("#D9E2E8"))
    canvas.line(42, 46, A4[0] - 42, 46)
    canvas.setFont("Facturation", 7)
    canvas.drawString(42, 32, "Démonstration - identités et identifiants fictifs - aucun paiement réel")
    canvas.drawRightString(A4[0] - 42, 32, f"Page {document.page}")
    canvas.restoreState()


def bloc_dates(facture: Facture):
    titres = ["DATE D'ÉMISSION", "DATE DE PRESTATION", "ÉCHÉANCE"]
    dates = [facture.date_emission, facture.date_prestation, facture.date_echeance]
    lignes = [
        [paragraphe(titre, 7, True) for titre in titres],
        [paragraphe(jour.strftime("%d/%m/%Y"), 10, True) for jour in dates],
    ]
    table = Table(lignes, colWidths=[LARGEUR / 3] * 3)
    table.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def bloc_identites(facture: Facture, emetteur: Emetteur):
    gauche = [
        paragraphe("ÉMETTEUR", 7, True), paragraphe(emetteur.nom, 11, True),
        paragraphe(emetteur.identite_legale), paragraphe(emetteur.adresse),
        paragraphe(f"SIREN : {emetteur.siren} (fictif)"),
        paragraphe(f"TVA : {emetteur.tva} (fictive)"), paragraphe(emetteur.email, 8),
    ]
    droite = [
        paragraphe("FACTURÉ À", 7, True), paragraphe(facture.client, 11, True),
        paragraphe(facture.adresse), paragraphe(f"SIREN : {facture.client_siren} (fictif)"),
    ]
    if facture.client_tva:
        droite.append(paragraphe(f"TVA : {facture.client_tva} (fictive)"))
    droite.append(paragraphe(facture.email, 8))
    table = Table([[gauche, droite]], colWidths=[LARGEUR / 2] * 2)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 0), ("LEFTPADDING", (1, 0), (1, 0), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#D9E2E8")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 13),
    ]))
    return table


def bloc_prestation(facture: Facture, montants: Montants, modele: dict):
    entetes = ["Désignation", "Qté", "P.U. HT", "TVA", "Total HT"]
    valeurs = [
        paragraphe(facture.designation), paragraphe("1", droite=True),
        paragraphe(euros(montants.ht), droite=True),
        paragraphe(f"{facture.taux_tva:f} %", droite=True),
        paragraphe(euros(montants.ht), droite=True),
    ]
    table = Table([entetes, valeurs], colWidths=[LARGEUR - 252, 32, 80, 60, 80], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(modele["couleur_principale"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Facturation-Bold"), ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (1, 0), (-1, 0), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, 1), (-1, 1), 0.5, colors.HexColor("#D9E2E8")),
    ]))
    return table


def bloc_totaux(montants: Montants, modele: dict):
    lignes = [
        ["", "Total HT", euros(montants.ht)],
        ["", "Montant TVA", euros(montants.tva)],
        ["", "TOTAL TTC", euros(montants.ttc)],
    ]
    table = Table(lignes, colWidths=[LARGEUR - 230, 120, 110])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Facturation"),
        ("FONTNAME", (1, 2), (-1, 2), "Facturation-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9), ("FONTSIZE", (1, 2), (-1, 2), 12),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("TOPPADDING", (1, 0), (-1, -1), 8), ("BOTTOMPADDING", (1, 0), (-1, -1), 8),
        ("BACKGROUND", (1, 2), (-1, 2), colors.HexColor(modele["couleur_accent"])),
        ("TEXTCOLOR", (1, 2), (-1, 2), colors.white),
    ]))
    return table


def bloc_conditions(facture: Facture, modele: dict):
    lignes = [
        paragraphe("CONDITIONS DE RÈGLEMENT", 8, True),
        paragraphe(f"Règlement par virement au plus tard le {facture.date_echeance:%d/%m/%Y}.", 8),
        paragraphe(modele["escompte"], 8), paragraphe(modele["penalites"], 8),
        paragraphe(modele["recouvrement"], 8),
    ]
    if facture.taux_tva == 0:
        lignes.append(paragraphe(facture.motif_tva_zero, 8))
    table = Table([[lignes]], colWidths=[LARGEUR])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(modele["couleur_fond"])),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
    ]))
    return table


def construire_pdf(destination: Path, facture: Facture, numero: str,
                    emetteur: Emetteur, montants: Montants, modele: dict) -> None:
    preparer_polices()
    document = SimpleDocTemplate(
        str(destination), pagesize=A4, leftMargin=42, rightMargin=42,
        topMargin=103, bottomMargin=64, title=f"Facture {numero} - démonstration",
        author=emetteur.nom, subject=f"Reference source : {facture.id_facture}", pageCompression=1, invariant=1,
    )
    bandeau = Table([["DOCUMENT DE DÉMONSTRATION - DONNÉES FICTIVES"]], colWidths=[LARGEUR])
    bandeau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(modele["couleur_fond"])),
        ("FONTNAME", (0, 0), (-1, -1), "Facturation-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    contenu = [
        bandeau, Spacer(1, 15), bloc_dates(facture), Spacer(1, 13),
        bloc_identites(facture, emetteur), Spacer(1, 16),
        paragraphe("PRESTATION DE SERVICES", 8, True), Spacer(1, 5),
        bloc_prestation(facture, montants, modele), Spacer(1, 14),
        bloc_totaux(montants, modele), Spacer(1, 18), bloc_conditions(facture, modele),
    ]
    rappel = partial(entete_pied, numero=numero, emetteur=emetteur, modele=modele)
    document.build(
        contenu, onFirstPage=rappel, onLaterPages=rappel,
        canvasmaker=Canvas,
    )
