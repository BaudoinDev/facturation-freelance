"""Les simulations fonctionnent sans serveur ; un envoi exige une boîte de test."""

import pytest
from facturation.configuration import ErreurConfiguration
from facturation.configuration_email import charger_configuration_envoi


def ecrire(tmp_path, contenu):
    chemin = tmp_path / ".env"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


def test_simulation_sans_configuration_smtp_complete(tmp_path):
    chemin = ecrire(tmp_path, "DRY_RUN=true\nSMTP_HOST=\nSMTP_PORT=invalide\n")
    config = charger_configuration_envoi(chemin)
    assert config.simulation and config.connexion is None


def test_mode_reel_necessite_un_destinataire_explicite(tmp_path):
    chemin = ecrire(tmp_path, "DRY_RUN=false\nSMTP_TEST_RECIPIENT=\n")
    with pytest.raises(ErreurConfiguration, match="SMTP_TEST_RECIPIENT"):
        charger_configuration_envoi(chemin)


@pytest.mark.parametrize("parametre", [
    "SMTP_PORT=abc", "SMTP_PORT=0", "SMTP_PORT=70000",
    "SMTP_TIMEOUT_SECONDS=0", "SMTP_TIMEOUT_SECONDS=nan", "SMTP_TIMEOUT_SECONDS=inf",
    "SMTP_SECURITY=inconnu", "SMTP_HOST=",
    "SMTP_SECURITY=none\nSMTP_HOST=smtp.example.test",
    "SMTP_USERNAME=testeur\nSMTP_PASSWORD=",
    "SMTP_SECURITY=none\nSMTP_USERNAME=testeur\nSMTP_PASSWORD=SECRET-FICTIF",
    "SMTP_FROM=adresse-invalide", "SMTP_TEST_RECIPIENT=adresse-invalide",
])
def test_configuration_invalide_expliquee_sans_secret(tmp_path, parametre):
    chemin = ecrire(tmp_path,
        "DRY_RUN=false\nSMTP_TEST_RECIPIENT=reception@boite-locale.test\n" + parametre + "\n")
    with pytest.raises(ErreurConfiguration) as capture:
        charger_configuration_envoi(chemin)
    assert "SECRET-FICTIF" not in str(capture.value)


def test_une_option_dry_run_ne_modifie_pas_env(tmp_path):
    chemin = ecrire(tmp_path, "DRY_RUN=false\n")
    avant = chemin.read_bytes()
    assert charger_configuration_envoi(chemin, simulation=True).simulation
    assert chemin.read_bytes() == avant
