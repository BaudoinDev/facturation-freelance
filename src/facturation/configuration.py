"""Configuration locale du démonstrateur, sans affichage des secrets SMTP."""

from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

RACINE = Path(__file__).resolve().parents[2]


class ErreurConfiguration(ValueError):
    pass


@dataclass(frozen=True)
class Emetteur:
    nom: str
    identite_legale: str
    adresse: str
    siren: str
    tva: str
    email: str
    logo: Path | None = None


@dataclass(frozen=True)
class ConfigurationPDF:
    emetteur: Emetteur
    database: Path
    sortie: Path


def charger_configuration(fichier: str | Path | None = None) -> ConfigurationPDF:
    """Les nouvelles valeurs d'exemple complètent un ancien .env sans l'écraser."""
    chemin = Path(fichier) if fichier else RACINE / ".env"
    if fichier and not chemin.is_file():
        raise ErreurConfiguration(f"Configuration introuvable : {chemin}.")
    valeurs = dict(dotenv_values(RACINE / "config.example.env", interpolate=False))
    if chemin.is_file():
        valeurs.update(dotenv_values(chemin, interpolate=False))
    if valeurs.get("APP_ENV") != "demo":
        raise ErreurConfiguration("Ce démonstrateur PDF utilise APP_ENV=demo et des données fictives.")
    base = chemin.resolve().parent

    def obligatoire(nom: str) -> str:
        valeur = (valeurs.get(nom) or "").strip()
        if not valeur:
            raise ErreurConfiguration(f"Configuration manquante : {nom}.")
        return valeur

    logo = (valeurs.get("ISSUER_LOGO_PATH") or "").strip()
    emetteur = Emetteur(
        obligatoire("ISSUER_NAME"), obligatoire("ISSUER_LEGAL_NAME"),
        obligatoire("ISSUER_ADDRESS"), obligatoire("ISSUER_SIREN"),
        obligatoire("ISSUER_VAT_NUMBER"), obligatoire("ISSUER_EMAIL"),
        (base / logo).resolve() if logo else None,
    )
    if emetteur.logo and not emetteur.logo.is_file():
        raise ErreurConfiguration("Logo introuvable : vérifie ISSUER_LOGO_PATH.")
    return ConfigurationPDF(
        emetteur, (base / obligatoire("DATABASE_PATH")).resolve(),
        (base / obligatoire("PDF_OUTPUT_DIR")).resolve(),
    )
