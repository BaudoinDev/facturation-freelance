"""Met à jour seulement le statut du fichier d'entrée, avec remplacement atomique."""

import csv
import hashlib
from io import BytesIO, StringIO
from datetime import date
import os
from pathlib import Path
import tempfile

from openpyxl import load_workbook

from .erreurs_envoi import ErreurEnvoi
from .lecture import lire_factures
from .validation import nettoyer


def empreinte_fichier(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def modifier_csv(contenu: bytes, destination: Path, identifiant: str, modifications=None) -> None:
    encodage = "utf-8-sig" if contenu.startswith(b"\xef\xbb\xbf") else "utf-8"
    lignes = list(csv.reader(StringIO(contenu.decode(encodage)), delimiter=";"))
    colonnes = [nom.strip() for nom in lignes[0]]
    index_id, index_statut = colonnes.index("id_facture"), colonnes.index("statut")
    cibles = [ligne for ligne in lignes[1:] if len(ligne) > index_id
              and nettoyer(ligne[index_id]) == identifiant]
    if len(cibles) != 1:
        raise ErreurEnvoi("Identifiant source absent ou en double : statut non modifié.")
    for champ, valeur in (modifications or {"statut": "envoyée"}).items():
        cibles[0][colonnes.index(champ)] = str(valeur)
    fin_ligne = "\r\n" if b"\r\n" in contenu else "\n"
    with destination.open("w", encoding=encodage, newline="") as sortie:
        writer = csv.writer(sortie, delimiter=";", lineterminator=fin_ligne)
        writer.writerows(lignes)


def modifier_excel(contenu: bytes, destination: Path, identifiant: str, feuille: str, modifications=None) -> None:
    classeur = load_workbook(BytesIO(contenu))
    try:
        onglet = classeur[feuille]
        colonnes = {nettoyer(cellule.value): cellule.column for cellule in onglet[1]}
        cibles = [
            numero for numero in range(2, onglet.max_row + 1)
            if nettoyer(onglet.cell(numero, colonnes["id_facture"]).value) == identifiant
        ]
        if len(cibles) != 1:
            raise ErreurEnvoi("Identifiant source absent ou en double : statut non modifié.")
        for champ, valeur in (modifications or {"statut": "envoyée"}).items():
            cellule = onglet.cell(cibles[0], colonnes[champ])
            cellule.value = date.fromisoformat(valeur) if champ == "date_derniere_relance" else valeur
            if champ == "date_derniere_relance":
                cellule.number_format = "dd/mm/yyyy"
        classeur.save(destination)
    finally:
        classeur.close()


def synchroniser_statut(fichier: Path, identifiant: str, avant: str, feuille: str = "Factures") -> bool:
    contenu = fichier.read_bytes()
    if hashlib.sha256(contenu).hexdigest() != avant:
        bilan = lire_factures(fichier, feuille)
        cibles = [f for f in bilan.factures if f.id_facture == identifiant]
        if len(cibles) == 1 and cibles[0].statut in {"envoyée", "payée", "en_retard"}:
            return False
        raise ErreurEnvoi("Le tableur a changé pendant l'envoi : statut non modifié.")
    descriptor, nom = tempfile.mkstemp(prefix=".statut-", suffix=fichier.suffix, dir=fichier.parent)
    os.close(descriptor)
    temporaire = Path(nom)
    try:
        if fichier.suffix.lower() == ".csv":
            modifier_csv(contenu, temporaire, identifiant)
        else:
            modifier_excel(contenu, temporaire, identifiant, feuille)
        if empreinte_fichier(fichier) != avant:
            raise ErreurEnvoi("Le tableur a changé pendant la mise à jour : aucune réécriture.")
        os.replace(temporaire, fichier)
        return True
    finally:
        temporaire.unlink(missing_ok=True)

def synchroniser_relance(fichier: Path, identifiant: str, niveau: int, jour,
                         avant: str, feuille: str = "Factures") -> bool:
    """Ne dégrade jamais un paiement ou un niveau plus avancé du tableur."""
    contenu = fichier.read_bytes()
    bilan = lire_factures(fichier, feuille)
    cibles = [f for f in bilan.factures if f.id_facture == identifiant]
    if len(cibles) != 1:
        raise ErreurEnvoi("Facture introuvable ou invalide : suivi de relance non modifié.")
    actuelle = cibles[0]
    if actuelle.statut == "payée" or actuelle.niveau_relance > niveau:
        return False
    if (actuelle.niveau_relance == niveau and actuelle.date_derniere_relance
            and actuelle.date_derniere_relance >= jour):
        return False
    if hashlib.sha256(contenu).hexdigest() != avant:
        raise ErreurEnvoi("Le tableur a changé pendant la relance : suivi non modifié.")
    descriptor, nom = tempfile.mkstemp(prefix=".relance-", suffix=fichier.suffix, dir=fichier.parent)
    os.close(descriptor)
    temporaire = Path(nom)
    champs = {"statut": "en_retard", "date_derniere_relance": jour.isoformat(), "niveau_relance": niveau}
    try:
        if fichier.suffix.lower() == ".csv":
            modifier_csv(contenu, temporaire, identifiant, champs)
        else:
            modifier_excel(contenu, temporaire, identifiant, feuille, champs)
        if empreinte_fichier(fichier) != avant:
            raise ErreurEnvoi("Le tableur a changé pendant la synchronisation : aucune réécriture.")
        os.replace(temporaire, fichier)
        return True
    finally:
        temporaire.unlink(missing_ok=True)
