"""Prépare le projet avec une seule commande : python installer.py."""

import os
from pathlib import Path
import subprocess
import sys
import venv

RACINE = Path(__file__).resolve().parent
ENVIRONNEMENT = RACINE / ".venv"


def executer(python: Path, *arguments: str) -> None:
    """Arrête l'installation dès qu'une commande échoue."""
    subprocess.run([str(python), *arguments], cwd=RACINE, check=True)


def preparer_environnement() -> Path:
    """Crée un environnement isolé, ou réutilise celui du projet."""
    python = ENVIRONNEMENT / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not ENVIRONNEMENT.exists():
        venv.EnvBuilder(with_pip=True).create(ENVIRONNEMENT)
    if not python.is_file():
        raise OSError(
            "Le dossier .venv est incomplet. Renomme-le puis relance l'installation."
        )
    return python


def preparer_configuration() -> None:
    """Copie le modèle sans jamais remplacer une configuration existante."""
    try:
        with (RACINE / ".env").open("xb") as destination:
            destination.write((RACINE / "config.example.env").read_bytes())
        print("Configuration .env créée avec les valeurs fictives.", flush=True)
    except FileExistsError:
        print("Configuration .env existante conservée.", flush=True)


def main() -> int:
    """Installe les dépendances et vérifie que le classeur est lisible."""
    if sys.version_info < (3, 11):
        print("Python 3.11 ou supérieur est nécessaire.", file=sys.stderr)
        return 1
    try:
        print("[1/4] Préparation de l'environnement .venv...", flush=True)
        python = preparer_environnement()
        print("[2/4] Installation des dépendances et du projet...", flush=True)
        executer(
            python, "-m", "pip", "install", "--disable-pip-version-check",
            "--progress-bar", "off", "--requirement", str(RACINE / "requirements-dev.txt"),
            "--editable", str(RACINE),
        )
        print("[3/4] Préparation des données et de la configuration...", flush=True)
        if not (RACINE / "data/factures_demo.xlsx").is_file():
            executer(python, str(RACINE / "scripts/generer_demo.py"))
        preparer_configuration()
        print("[4/4] Vérification de l'installation et du classeur...", flush=True)
        executer(python, "-m", "pip", "check")
        executer(
            python, "-c",
            "import facturation, pandas, openpyxl, reportlab, streamlit, pytest, dotenv; "
            "df = pandas.read_excel('data/factures_demo.xlsx', sheet_name='Factures'); "
            "assert not df.empty, 'Le classeur de démonstration est vide.'; "
            "print(f'Classeur lisible : {len(df)} factures, {len(df.columns)} colonnes.')",
        )
    except (OSError, subprocess.CalledProcessError) as erreur:
        print(
            f"Installation interrompue : {erreur}\n"
            "Corrige l'erreur indiquée puis relance : python installer.py",
            file=sys.stderr,
        )
        return 1
    print("Installation terminée. Ouvre data/factures_demo.xlsx pour valider l'étape 1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
