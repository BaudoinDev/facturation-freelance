"""Date civile du traitement, indépendante du fuseau configuré sur le PC."""

from pathlib import Path

from dotenv import dotenv_values

from .calendrier_relances import jour_local
from .configuration import RACINE, ErreurConfiguration


def parametres_locaux(fichier: str | Path | None = None) -> tuple[dict, Path]:
    chemin = Path(fichier) if fichier else RACINE / ".env"
    valeurs = dict(dotenv_values(RACINE / "config.example.env", interpolate=False))
    if chemin.is_file():
        valeurs.update(dotenv_values(chemin, interpolate=False))
    return valeurs, chemin.resolve().parent


def date_traitement(fichier=None, date_forcee=None):
    valeurs, _ = parametres_locaux(fichier)
    try:
        return date_forcee or jour_local(valeurs.get("APP_TIMEZONE") or "Europe/Paris")
    except ValueError as erreur:
        raise ErreurConfiguration(str(erreur)) from None
