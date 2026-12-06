"""Paramètres mail : les secrets restent dans .env et hors des affichages."""

from dataclasses import dataclass, field
import ipaddress
import math
from pathlib import Path

from dotenv import dotenv_values

from .configuration import ErreurConfiguration, RACINE
from .validation import email_valide


@dataclass(frozen=True)
class ConnexionSMTP:
    hote: str
    port: int
    securite: str
    utilisateur: str
    mot_de_passe: str = field(repr=False)
    timeout: float = 15


@dataclass(frozen=True)
class ConfigurationEnvoi:
    simulation: bool
    expediteur: str
    destinataire_test: str | None
    connexion: ConnexionSMTP | None = None


def est_local(hote: str) -> bool:
    if hote.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(hote).is_loopback
    except ValueError:
        return False


def lire_connexion(valeurs: dict) -> ConnexionSMTP:
    hote = (valeurs.get("SMTP_HOST") or "").strip()
    securite = (valeurs.get("SMTP_SECURITY") or "").strip().lower()
    utilisateur = (valeurs.get("SMTP_USERNAME") or "").strip()
    mot_de_passe = valeurs.get("SMTP_PASSWORD") or ""
    try:
        port = int(valeurs.get("SMTP_PORT") or "")
        timeout = float(valeurs.get("SMTP_TIMEOUT_SECONDS") or "15")
    except ValueError:
        raise ErreurConfiguration("SMTP_PORT doit être un entier et SMTP_TIMEOUT_SECONDS un nombre.") from None
    if not hote or not 1 <= port <= 65535 or not math.isfinite(timeout) or timeout <= 0:
        raise ErreurConfiguration("Hôte, port ou délai SMTP invalide.")
    if securite not in {"none", "starttls", "ssl"}:
        raise ErreurConfiguration("SMTP_SECURITY doit être none, starttls ou ssl.")
    if bool(utilisateur) != bool(mot_de_passe):
        raise ErreurConfiguration("Renseigne ensemble SMTP_USERNAME et SMTP_PASSWORD dans .env.")
    if securite == "none" and (not est_local(hote) or utilisateur):
        raise ErreurConfiguration("Le SMTP sans TLS est réservé au test local sans identifiants.")
    return ConnexionSMTP(hote, port, securite, utilisateur, mot_de_passe, timeout)


def charger_configuration_envoi(fichier: str | Path | None = None,
                                simulation: bool | None = None) -> ConfigurationEnvoi:
    chemin = Path(fichier) if fichier else RACINE / ".env"
    if fichier and not chemin.is_file():
        raise ErreurConfiguration(f"Configuration introuvable : {chemin}.")
    valeurs = dict(dotenv_values(RACINE / "config.example.env", interpolate=False))
    if chemin.is_file():
        valeurs.update(dotenv_values(chemin, interpolate=False))
    if simulation is None:
        mode = (valeurs.get("DRY_RUN") or "").strip().lower()
        if mode not in {"true", "false"}:
            raise ErreurConfiguration("DRY_RUN doit être true ou false.")
        simulation = mode == "true"
    try:
        expediteur = email_valide(valeurs.get("SMTP_FROM"))
        destinataire = (valeurs.get("SMTP_TEST_RECIPIENT") or "").strip() or None
        if destinataire:
            destinataire = email_valide(destinataire)
    except ValueError:
        raise ErreurConfiguration("Adresse SMTP_FROM ou SMTP_TEST_RECIPIENT invalide.") from None
    if not simulation and not destinataire:
        raise ErreurConfiguration("Renseigne SMTP_TEST_RECIPIENT : les envois de démo vont uniquement à cette boîte.")
    connexion = None if simulation else lire_connexion(valeurs)
    return ConfigurationEnvoi(simulation, expediteur, destinataire, connexion)
