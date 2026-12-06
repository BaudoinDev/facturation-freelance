"""Boîte SMTP locale sans relais vers Internet, réservée à la démonstration."""

from datetime import datetime, timezone
from pathlib import Path
import shutil
from uuid import uuid4

from .configuration import RACINE


class BoiteLocale:
    def __init__(self, dossier: Path):
        self.dossier = dossier
        self.messages = []

    async def handle_DATA(self, serveur, session, enveloppe):
        nom = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8] + ".eml"
        try:
            self.dossier.mkdir(parents=True, exist_ok=True)
            fichier = self.dossier / nom
            with fichier.open("xb") as sortie:
                sortie.write(enveloppe.original_content)
            self.messages.append(fichier)
        except OSError:
            return "451 Boite de test inaccessible"
        print(f"Email reçu dans la boîte locale : {fichier}", flush=True)
        return "250 Message accepte dans la boite locale"


def preparer_demo_locale(dossier: Path, port: int) -> tuple[Path, Path]:
    """Crée uniquement des fichiers de test privés, sans remplacer ceux existants."""
    dossier.mkdir(parents=True, exist_ok=True)
    tableur = dossier / "factures_test.xlsx"
    if not tableur.exists():
        shutil.copyfile(RACINE / "data/factures_demo.xlsx", tableur)
    configuration = dossier / ".env"
    if not configuration.exists():
        configuration.write_text(
            "APP_ENV=demo\nDRY_RUN=true\n"
            f'INPUT_FILE="{tableur.as_posix()}"\n'
            f'DATABASE_PATH="{(dossier / "facturation.sqlite3").as_posix()}"\n'
            f'PDF_OUTPUT_DIR="{(dossier / "factures").as_posix()}"\n'
            "SMTP_HOST=127.0.0.1\n"
            f"SMTP_PORT={port}\nSMTP_SECURITY=none\n"
            "SMTP_USERNAME=\nSMTP_PASSWORD=\n"
            "SMTP_FROM=facturation@atelier-demo.test\n"
            "SMTP_TEST_RECIPIENT=reception@boite-locale.test\n"
            "SMTP_TIMEOUT_SECONDS=15\n", encoding="utf-8",
        )
    return tableur, configuration
