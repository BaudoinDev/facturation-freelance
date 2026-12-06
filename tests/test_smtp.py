"""Dialogue SMTP et TLS, avec réponses contrôlées et aucun serveur externe."""

from email.message import EmailMessage
import smtplib
import ssl

import pytest

from facturation.configuration_email import ConfigurationEnvoi, ConnexionSMTP
from facturation.erreurs_envoi import EnvoiIncertain, RefusSMTP
from facturation.smtp import transmettre


class FauxSMTP:
    def __init__(self, erreur=None, quit_erreur=False):
        self.appels = []
        self.erreur = erreur
        self.quit_erreur = quit_erreur
    def ehlo(self):
        self.appels.append("ehlo")
    def starttls(self, context):
        assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
        self.appels.append("tls")
    def login(self, utilisateur, mot_de_passe):
        self.appels.append("login")
        if isinstance(self.erreur, smtplib.SMTPAuthenticationError):
            raise self.erreur
    def send_message(self, message, from_addr, to_addrs):
        self.appels.append("send")
        assert to_addrs == ["reception@boite-locale.test"]
        assert from_addr == "facturation@atelier-demo.test"
        if self.erreur:
            raise self.erreur
        return {}
    def quit(self):
        self.appels.append("quit")
        if self.quit_erreur:
            raise smtplib.SMTPServerDisconnected("QUIT coupe")
    def close(self):
        self.appels.append("close")


def configuration(securite="starttls"):
    return ConfigurationEnvoi(
        False, "facturation@atelier-demo.test", "reception@boite-locale.test",
        ConnexionSMTP("127.0.0.1" if securite == "none" else "smtp.example.test",
                      587, securite, "" if securite == "none" else "testeur",
                      "" if securite == "none" else "SECRET-FICTIF"),
    )


@pytest.mark.parametrize("securite", ["none", "starttls", "ssl"])
def test_transport_choisi_et_tls_avant_authentification(securite, monkeypatch):
    faux = FauxSMTP()
    def construire(**options):
        if securite == "ssl":
            assert options["context"].check_hostname
        assert options["timeout"] == 15
        return faux
    monkeypatch.setattr("facturation.smtp.smtplib.SMTP", construire)
    monkeypatch.setattr("facturation.smtp.smtplib.SMTP_SSL", construire)
    transmettre(EmailMessage(), configuration(securite))
    if securite == "starttls":
        assert faux.appels.index("tls") < faux.appels.index("login")
    if securite == "none":
        assert "login" not in faux.appels
    else:
        assert faux.appels.index("login") < faux.appels.index("send")


@pytest.mark.parametrize(("erreur", "classe"), [
    (smtplib.SMTPAuthenticationError(535, b"SECRET-FICTIF"), RefusSMTP),
    (smtplib.SMTPRecipientsRefused({"test": (550, b"SECRET-FICTIF")}), RefusSMTP),
    (smtplib.SMTPSenderRefused(550, b"SECRET-FICTIF", "test"), RefusSMTP),
    (smtplib.SMTPDataError(451, b"SECRET-FICTIF"), RefusSMTP),
    (TimeoutError("SECRET-FICTIF"), EnvoiIncertain),
    (smtplib.SMTPServerDisconnected("SECRET-FICTIF"), EnvoiIncertain),
])
def test_erreurs_sans_secret_et_incertain_apres_data(erreur, classe, monkeypatch):
    faux = FauxSMTP(erreur=erreur)
    monkeypatch.setattr("facturation.smtp.smtplib.SMTP", lambda **options: faux)
    with pytest.raises(classe) as capture:
        transmettre(EmailMessage(), configuration())
    assert "SECRET-FICTIF" not in str(capture.value)
    assert faux.appels[-1] == "close"


def test_connexion_refusee_est_un_echec_certain(monkeypatch):
    def refuser(**options):
        raise ConnectionRefusedError("SECRET-FICTIF")
    monkeypatch.setattr("facturation.smtp.smtplib.SMTP", refuser)
    with pytest.raises(RefusSMTP) as capture:
        transmettre(EmailMessage(), configuration())
    assert "SECRET-FICTIF" not in str(capture.value)


def test_quit_en_echec_apres_acceptation_reste_un_succes(monkeypatch):
    faux = FauxSMTP(quit_erreur=True)
    monkeypatch.setattr("facturation.smtp.smtplib.SMTP", lambda **options: faux)
    transmettre(EmailMessage(), configuration())
    assert "send" in faux.appels and faux.appels[-1] == "close"


def test_mot_de_passe_absent_des_representations():
    assert "SECRET-FICTIF" not in repr(configuration())
