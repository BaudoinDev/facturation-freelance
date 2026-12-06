"""Génération idempotente d'un PDF, sans modifier le statut ni envoyer de mail."""

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from reportlab.platypus.doctemplate import LayoutError

from .calculs import calculer_montants
from .configuration import ConfigurationPDF
from .modeles import Facture
from .journal import ajouter_evenement, journaliser_erreur
from .numerotation import prochain_numero, transaction
from .pdf import charger_modele, construire_pdf


class ErreurGeneration(ValueError):
    pass


@dataclass(frozen=True)
class ResultatGeneration:
    numero: str
    fichier: Path
    action: str
    empreinte_pdf: str = ""


def verifier_mentions(facture: Facture) -> None:
    if facture.date_prestation is None:
        raise ErreurGeneration("Date de prestation manquante : ajoute la colonne date_prestation.")
    if not facture.client_siren:
        raise ErreurGeneration("SIREN client manquant : ajoute la colonne client_siren.")
    if facture.taux_tva == 0 and not facture.motif_tva_zero:
        raise ErreurGeneration(
            "Un taux nul nécessite un motif explicite dans motif_tva_zero ; "
            "il ne permet pas de déduire un régime fiscal."
        )


def canonique(valeur):
    if isinstance(valeur, Decimal):
        if valeur == 0:
            return "0"
        chaine = format(valeur, "f")
        return chaine.rstrip("0").rstrip(".") if "." in chaine else chaine
    if isinstance(valeur, date):
        return valeur.isoformat()
    raise TypeError("Type non pris en charge dans l'empreinte.")


def empreinte(facture: Facture, configuration: ConfigurationPDF, modele: dict) -> str:
    emetteur = asdict(configuration.emetteur)
    logo = emetteur.pop("logo")
    emetteur["logo_sha256"] = hashlib.sha256(logo.read_bytes()).hexdigest() if logo else None
    donnees_facture = asdict(facture)
    for champ in ("statut", "date_paiement", "niveau_relance", "date_derniere_relance"):
        donnees_facture.pop(champ)
    contenu = {
        "facture": donnees_facture, "emetteur": emetteur,
        "mentions": {cle: modele[cle] for cle in ("escompte", "penalites", "recouvrement")},
    }
    donnees = json.dumps(contenu, ensure_ascii=False, sort_keys=True, default=canonique)
    return hashlib.sha256(donnees.encode("utf-8")).hexdigest()


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def publier_pdf(chemin: Path, facture: Facture, numero: str, config, montants, modele) -> str:
    """Publication exclusive : ne remplace jamais un fichier portant déjà ce numéro."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporaire = tempfile.mkstemp(prefix=".facture-", suffix=".tmp", dir=chemin.parent)
    os.close(descriptor)
    temporaire = Path(temporaire)
    try:
        construire_pdf(temporaire, facture, numero, config.emetteur, montants, modele)
        digest = sha256(temporaire)
        try:
            os.link(temporaire, chemin)
        except FileExistsError:
            # Permet de reprendre une interruption entre publication et commit SQLite.
            if sha256(chemin) != digest:
                raise ErreurGeneration("Un PDF différent porte déjà ce numéro ; aucun écrasement effectué.")
        return digest
    finally:
        temporaire.unlink(missing_ok=True)


def traiter_generation(facture, config, modele, montants, signature, exiger_existante=False) -> ResultatGeneration:
    with transaction(config.database) as connexion:
        existante = connexion.execute(
            "SELECT * FROM factures_pdf WHERE id_facture = ?", (facture.id_facture,),
        ).fetchone()
        if existante:
            if existante["empreinte"] != signature:
                raise ErreurGeneration(
                    "Cette facture a déjà un numéro et ses données ont changé. "
                    "Le PDF existant est conservé ; une facture émise ne doit pas être réécrite."
                )
            chemin = Path(existante["chemin_pdf"])
            if chemin.is_file():
                if sha256(chemin) != existante["sha256"]:
                    raise ErreurGeneration("Le PDF enregistré a été modifié ; restaure l'original.")
                resultat = ResultatGeneration(existante["numero"], chemin, "réutilisé", existante["sha256"])
                ajouter_evenement(connexion, "generation", facture.id_facture, "réutilisé", resultat.numero)
                return resultat
            digest = publier_pdf(chemin, facture, existante["numero"], config, montants, modele)
            connexion.execute("UPDATE factures_pdf SET sha256 = ? WHERE id_facture = ?",
                             (digest, facture.id_facture))
            resultat = ResultatGeneration(existante["numero"], chemin, "recréé", digest)
            ajouter_evenement(connexion, "generation", facture.id_facture, "recréé", resultat.numero)
            return resultat
        if exiger_existante:
            raise ErreurGeneration("PDF d'origine non enregistré : aucune nouvelle facture n'est créée pour une relance.")
        numero, sequence = prochain_numero(connexion, facture.date_emission)
        chemin = config.sortie / f"{numero}.pdf"
        digest = publier_pdf(chemin, facture, numero, config, montants, modele)
        connexion.execute(
            "INSERT INTO factures_pdf VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (facture.id_facture, numero, facture.date_emission.year, sequence,
             facture.date_emission.isoformat(), signature, str(chemin), digest),
        )
        resultat = ResultatGeneration(numero, chemin, "créé", digest)
        ajouter_evenement(connexion, "generation", facture.id_facture, "créé", numero)
        return resultat


def generer_facture(facture: Facture, config: ConfigurationPDF, exiger_existante: bool = False) -> ResultatGeneration:
    try:
        verifier_mentions(facture)
        if exiger_existante and not config.database.is_file():
            raise ErreurGeneration("Registre absent : le PDF d'origine doit d'abord être enregistré.")
        modele = charger_modele()
        montants = calculer_montants(facture.montant_ht, facture.taux_tva)
        signature = empreinte(facture, config, modele)
        return traiter_generation(facture, config, modele, montants, signature, exiger_existante)
    except ErreurGeneration as erreur:
        journaliser_erreur(config.database, facture.id_facture, erreur)
        raise
    except (OSError, sqlite3.Error, LayoutError, ValueError, KeyError) as erreur:
        erreur_generation = ErreurGeneration(f"Génération impossible : {erreur}")
        journaliser_erreur(config.database, facture.id_facture, erreur_generation)
        raise erreur_generation from None
