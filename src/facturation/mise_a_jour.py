"""Met à jour seulement le statut du fichier d'entrée, avec remplacement atomique."""

import csv
import hashlib
from io import BytesIO, StringIO
import os
from pathlib import Path
import tempfile

from openpyxl import load_workbook

from .erreurs_envoi import ErreurEnvoi
from .lecture import lire_factures
from .validation import nettoyer


def empreinte_fichier(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def modifier_csv(contenu: bytes, destination: Path, identifiant: str) -> None:
    encodage = "utf-8-sig" if contenu.startswith(b"\xef\xbb\xbf") else "utf-8"
    lignes = list(csv.reader(StringIO(contenu.decode(encodage)), delimiter=";"))
    colonnes = [nom.strip() for nom in lignes[0]]
    index_id, index_statut = colonnes.index("id_facture"), colonnes.index("statut")
    cibles = [ligne for ligne in lignes[1:] if len(ligne) > index_id
              and nettoyer(ligne[index_id]) == identifiant]
    if len(cibles) != 1:
        raise ErreurEnvoi("Identifiant source absent ou en double : statut non modifié.")
    cibles[0][index_statut] = "envoyée"
    fin_ligne = "\r\n" if b"\r\n" in contenu else "\n"
    with destination.open("w", encoding=encodage, newline="") as sortie:
        writer = csv.writer(sortie, delimiter=";", lineterminator=fin_ligne)
        writer.writerows(lignes)


def modifier_excel(contenu: bytes, destination: Path, identifiant: str, feuille: str) -> None:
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
        onglet.cell(cibles[0], colonnes["statut"]).value = "envoyée"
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
