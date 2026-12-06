"""Règles de validation communes aux imports CSV et Excel."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from .modeles import COLONNES, STATUTS, ErreurLigne, Facture

LOCAL_EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+")
LABEL_DOMAINE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
NOMBRE = re.compile(r"[+-]?[0-9]+(?:[.,][0-9]+)?")
FORMAT_DATE = "Date invalide : utilise AAAA-MM-JJ, JJ/MM/AAAA ou une cellule de date Excel."


def nettoyer(valeur: object) -> str:
    """Retire les espaces autour des saisies sans modifier leur contenu."""
    return "" if valeur is None else str(valeur).strip()


def texte_obligatoire(valeur: object) -> str:
    texte = nettoyer(valeur)
    if not texte:
        raise ValueError("Champ obligatoire.")
    return texte


def email_valide(valeur: object) -> str:
    """Contrôle les adresses ASCII usuelles, sans contacter de serveur mail."""
    email = texte_obligatoire(valeur)
    morceaux = email.split("@")
    if len(morceaux) != 2:
        raise ValueError("Email invalide : format attendu nom@domaine.test.")
    local, domaine = morceaux
    labels = domaine.split(".")
    local_correct = (
        len(local) <= 64 and LOCAL_EMAIL.fullmatch(local)
        and not local.startswith(".") and not local.endswith(".") and ".." not in local
    )
    domaine_correct = (
        len(labels) >= 2 and all(LABEL_DOMAINE.fullmatch(label) for label in labels)
        and not labels[-1].isdigit()
    )
    if len(email) > 254 or not local_correct or not domaine_correct:
        raise ValueError("Email invalide : format attendu nom@domaine.test.")
    return email


def nombre_decimal(valeur: object) -> Decimal:
    """Accepte le point ou la virgule décimale, sans séparateur de milliers."""
    texte = texte_obligatoire(valeur)
    if not NOMBRE.fullmatch(texte):
        raise ValueError("Nombre attendu, par exemple 1250.50 ou 1250,50.")
    try:
        nombre = Decimal(texte.replace(",", "."))
    except InvalidOperation:
        raise ValueError("Nombre décimal invalide.") from None
    if not nombre.is_finite():
        raise ValueError("Nombre fini attendu.")
    return nombre


def montant_positif(valeur: object) -> Decimal:
    montant = nombre_decimal(valeur)
    if montant <= 0:
        raise ValueError("Le montant HT doit être strictement positif.")
    decimales = nettoyer(valeur).replace(",", ".").partition(".")[2].rstrip("0")
    if len(decimales) > 2:
        raise ValueError("Le montant HT ne peut pas dépasser deux décimales.")
    return montant


def taux_tva(valeur: object) -> Decimal:
    taux = nombre_decimal(valeur)
    if not 0 <= taux <= 100:
        raise ValueError("Le taux de TVA doit être compris entre 0 et 100 (20 = 20 %).")
    return taux


def lire_date(valeur: object) -> date:
    """Évite les interprétations automatiques ambiguës des dates françaises."""
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    texte = texte_obligatoire(valeur)
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", texte):
            return date.fromisoformat(texte)
        if re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", texte):
            return datetime.strptime(texte, "%d/%m/%Y").date()
    except ValueError:
        pass
    raise ValueError(FORMAT_DATE)


def date_optionnelle(valeur: object) -> date | None:
    return lire_date(valeur) if nettoyer(valeur) else None


def statut_reconnu(valeur: object) -> str:
    statut = texte_obligatoire(valeur)
    if statut not in STATUTS:
        raise ValueError("Statut inconnu. Valeurs acceptées : " + ", ".join(STATUTS) + ".")
    return statut


def niveau_relance(valeur: object) -> int:
    niveau = nombre_decimal(valeur)
    if niveau not in (0, 1, 2, 3):
        raise ValueError("Niveau de relance entier attendu : 0, 1, 2 ou 3.")
    return int(niveau)


CONVERTISSEURS = {
    "id_facture": texte_obligatoire, "client": texte_obligatoire,
    "email": email_valide, "adresse": texte_obligatoire,
    "designation": texte_obligatoire, "montant_ht": montant_positif,
    "taux_tva": taux_tva, "date_emission": lire_date,
    "date_echeance": lire_date, "statut": statut_reconnu,
    "date_derniere_relance": date_optionnelle,
    "niveau_relance": niveau_relance, "date_paiement": date_optionnelle,
}


def texte_optionnel(valeur: object) -> str | None:
    return nettoyer(valeur) or None


def siren_optionnel(valeur: object) -> str | None:
    siren = texte_optionnel(valeur)
    if siren is not None and not re.fullmatch(r"[0-9]{9}", siren):
        raise ValueError("Le SIREN client doit contenir neuf chiffres (sans espaces).")
    return siren


def tva_optionnelle(valeur: object) -> str | None:
    tva = texte_optionnel(valeur)
    if tva is not None and not re.fullmatch(r"FR[A-Z0-9]{2}[0-9]{9}", tva):
        raise ValueError("Identifiant de TVA français attendu : FR suivi de 11 caractères.")
    return tva


CONVERTISSEURS_OPTIONNELS = {
    "date_prestation": date_optionnelle, "client_siren": siren_optionnel,
    "client_tva": tva_optionnelle, "motif_tva_zero": texte_optionnel,
}


def verifier_dates(valeurs: dict, signaler) -> None:
    """Compare uniquement les champs dont la conversion a réussi."""
    prestation = valeurs.get("date_prestation")
    emission = valeurs.get("date_emission")
    echeance = valeurs.get("date_echeance")
    paiement = valeurs.get("date_paiement")
    relance = valeurs.get("date_derniere_relance")
    if prestation and emission and prestation > emission:
        signaler("date_prestation", "La prestation ne peut pas suivre l'émission dans ce modèle sans acompte.")
    if emission and echeance and echeance < emission:
        signaler("date_echeance", "L'échéance ne peut pas précéder l'émission.")
    if emission and paiement and paiement < emission:
        signaler("date_paiement", "Le paiement ne peut pas précéder l'émission.")
    if echeance and relance and relance <= echeance:
        signaler("date_derniere_relance", "Une relance doit être postérieure à l'échéance.")
    if paiement and relance and relance > paiement:
        signaler("date_derniere_relance", "Une relance ne peut pas suivre le paiement.")


def verifier_paiement(valeurs: dict, signaler) -> None:
    if "statut" not in valeurs or "date_paiement" not in valeurs:
        return
    if valeurs["statut"] == "payée" and valeurs["date_paiement"] is None:
        signaler("date_paiement", "La date de paiement est obligatoire pour une facture payée.")
    if valeurs["statut"] != "payée" and valeurs["date_paiement"] is not None:
        signaler("date_paiement", "Une date de paiement nécessite le statut payée.")


def verifier_relance(valeurs: dict, signaler) -> None:
    if "niveau_relance" not in valeurs or "date_derniere_relance" not in valeurs:
        return
    niveau = valeurs["niveau_relance"]
    derniere = valeurs["date_derniere_relance"]
    if niveau == 0 and derniere is not None:
        signaler("date_derniere_relance", "Sans relance (niveau 0), cette date doit être vide.")
    if niveau > 0 and derniere is None:
        signaler("date_derniere_relance", "Une date est obligatoire après une relance.")
    if niveau > 0 and valeurs.get("statut") == "à_envoyer":
        signaler("niveau_relance", "Une facture à envoyer ne peut pas avoir déjà été relancée.")


def valider_ligne(donnees: dict, numero: int) -> tuple[Facture | None, tuple[ErreurLigne, ...]]:
    """Collecte toutes les erreurs d'une ligne au lieu de s'arrêter à la première."""
    valeurs = {}
    erreurs = []

    def signaler(colonne: str, message: str) -> None:
        erreurs.append(ErreurLigne(numero, colonne, message))

    for colonne in COLONNES:
        try:
            valeurs[colonne] = CONVERTISSEURS[colonne](donnees.get(colonne))
        except ValueError as erreur:
            signaler(colonne, str(erreur))
    for colonne, convertir in CONVERTISSEURS_OPTIONNELS.items():
        if colonne in donnees:
            try:
                valeurs[colonne] = convertir(donnees[colonne])
            except ValueError as erreur:
                signaler(colonne, str(erreur))
    verifier_dates(valeurs, signaler)
    verifier_paiement(valeurs, signaler)
    verifier_relance(valeurs, signaler)
    facture = None if erreurs else Facture(**valeurs)
    return facture, tuple(erreurs)
