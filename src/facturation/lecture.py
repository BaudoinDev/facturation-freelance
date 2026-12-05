"""Lecture pandas : aucun fichier source n'est modifié pendant la validation."""

from collections import Counter
from pathlib import Path
import warnings
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException
import pandas as pd

from .modeles import COLONNES, ErreurLigne, ResultatLecture
from .validation import nettoyer, valider_ligne


class ErreurTableur(ValueError):
    """Erreur de fichier ou d'en-têtes, affichable sans trace technique."""


def lire_brut(chemin: Path, feuille: str) -> pd.DataFrame:
    """Lit aussi les en-têtes comme des données pour détecter leurs doublons."""
    if chemin.suffix.lower() not in {".csv", ".xlsx"}:
        raise ErreurTableur("Format non pris en charge : utilise un fichier .csv ou .xlsx.")
    try:
        if chemin.suffix.lower() == ".csv":
            with warnings.catch_warnings():
                warnings.simplefilter("error", pd.errors.ParserWarning)
                return pd.read_csv(
                    chemin, sep=";", encoding="utf-8-sig", header=None,
                    dtype=object, keep_default_na=False, skip_blank_lines=False,
                    index_col=False,
                )
        with pd.ExcelFile(chemin, engine="openpyxl") as classeur:
            if feuille not in classeur.sheet_names:
                raise ErreurTableur(f"Feuille '{feuille}' introuvable dans le classeur.")
            return pd.read_excel(
                classeur, sheet_name=feuille, header=None, dtype=object,
                keep_default_na=False,
            )
    except FileNotFoundError:
        raise ErreurTableur(f"Fichier introuvable : {chemin}.") from None
    except PermissionError:
        raise ErreurTableur("Accès refusé au fichier : vérifie ses droits d'accès.") from None
    except pd.errors.EmptyDataError:
        raise ErreurTableur("Fichier vide : ajoute les en-têtes et au moins une facture.") from None
    except (pd.errors.ParserError, pd.errors.ParserWarning):
        raise ErreurTableur("CSV mal formé : vérifie les colonnes, les guillemets et le séparateur ';'.") from None
    except UnicodeError:
        raise ErreurTableur("Encodage invalide : enregistre le CSV en UTF-8.") from None
    except (BadZipFile, InvalidFileException, ParseError, KeyError):
        raise ErreurTableur("Classeur Excel illisible ou endommagé : réenregistre-le en .xlsx.") from None
    except OSError:
        raise ErreurTableur("Impossible de lire ce fichier : vérifie le chemin et son format.") from None


def preparer_colonnes(brut: pd.DataFrame) -> pd.DataFrame:
    if brut.empty:
        raise ErreurTableur("Le tableur est vide.")
    colonnes = [nettoyer(valeur) for valeur in brut.iloc[0]]
    doublons = sorted(nom for nom, total in Counter(colonnes).items() if total > 1 and nom)
    if doublons:
        raise ErreurTableur("Colonnes en double : " + ", ".join(doublons) + ".")
    manquantes = [nom for nom in COLONNES if nom not in colonnes]
    if manquantes:
        raise ErreurTableur(
            "Colonnes manquantes : " + ", ".join(manquantes)
            + ". Pour un CSV, utilise le séparateur ';'."
        )
    if "" in colonnes:
        raise ErreurTableur("Une colonne n'a pas de nom : renseigne tous les en-têtes.")
    tableau = brut.iloc[1:].copy().reset_index(drop=True)
    tableau.columns = colonnes
    return tableau


def lire_factures(fichier: str | Path, feuille: str = "Factures") -> ResultatLecture:
    """Continue après chaque ligne incorrecte ; exclut tous les identifiants en double."""
    tableau = preparer_colonnes(lire_brut(Path(fichier), feuille))
    lignes = tableau.to_dict(orient="records")
    identifiants = Counter(nettoyer(ligne["id_facture"]) for ligne in lignes)
    factures, erreurs, lignes_vides = [], [], 0
    for numero, ligne in enumerate(lignes, start=2):
        if all(not nettoyer(ligne[colonne]) for colonne in COLONNES):
            lignes_vides += 1
            continue
        facture, erreurs_ligne = valider_ligne(ligne, numero)
        erreurs.extend(erreurs_ligne)
        identifiant = nettoyer(ligne["id_facture"])
        if identifiant and identifiants[identifiant] > 1:
            erreurs.append(ErreurLigne(
                numero, "id_facture", "Identifiant en double : chaque facture doit avoir un identifiant unique.",
            ))
            facture = None
        if facture is not None:
            factures.append(facture)
    if not factures and not erreurs:
        raise ErreurTableur("Le tableur ne contient aucune facture, seulement des en-têtes ou des lignes vides.")
    return ResultatLecture(tuple(factures), tuple(erreurs), lignes_vides)
