"""Transport SMTP configurable, TLS vérifié et erreurs sans données sensibles."""

import smtplib
import ssl

from .configuration_email import est_local
from .erreurs_envoi import EnvoiIncertain, RefusSMTP


def transmettre(message, configuration) -> None:
    connexion = configuration.connexion
    if configuration.simulation or connexion is None:
        raise RefusSMTP("Le mode simulation ne doit jamais utiliser le transport SMTP.")
    if connexion.securite == "none" and (not est_local(connexion.hote) or connexion.utilisateur):
        raise RefusSMTP("Le SMTP sans TLS est réservé au test local sans identifiants.")
    serveur = None
    transmission_commencee = False
    try:
        options = dict(
            host=connexion.hote, port=connexion.port, timeout=connexion.timeout,
            local_hostname="facturation-demo.local",
        )
        if connexion.securite == "ssl":
            serveur = smtplib.SMTP_SSL(**options, context=ssl.create_default_context())
        else:
            serveur = smtplib.SMTP(**options)
        serveur.ehlo()
        if connexion.securite == "starttls":
            serveur.starttls(context=ssl.create_default_context())
            serveur.ehlo()
        if connexion.utilisateur:
            serveur.login(connexion.utilisateur, connexion.mot_de_passe)
        transmission_commencee = True
        refus = serveur.send_message(
            message, from_addr=configuration.expediteur,
            to_addrs=[configuration.destinataire_test],
        )
        if refus:
            raise RefusSMTP("Le serveur a refusé le destinataire de test.")
    except smtplib.SMTPAuthenticationError:
        raise RefusSMTP("Authentification SMTP refusée : vérifie les identifiants dans .env.") from None
    except smtplib.SMTPRecipientsRefused:
        raise RefusSMTP("Le serveur SMTP a refusé le destinataire de test.") from None
    except smtplib.SMTPSenderRefused:
        raise RefusSMTP("Le serveur SMTP a refusé l'adresse d'expédition.") from None
    except smtplib.SMTPDataError:
        raise RefusSMTP("Le serveur SMTP a refusé le contenu du message.") from None
    except smtplib.SMTPResponseException:
        raise RefusSMTP("Le serveur SMTP a refusé la commande ; aucun message accepté.") from None
    except (OSError, smtplib.SMTPException):
        if transmission_commencee:
            raise EnvoiIncertain(
                "Connexion interrompue pendant l'envoi : vérifie la boîte de test avant toute reprise. "
                "Aucun renvoi automatique."
            ) from None
        raise RefusSMTP("Connexion SMTP impossible : vérifie le serveur, le port et le mode TLS.") from None
    finally:
        if serveur is not None:
            try:
                serveur.quit()
            except (OSError, smtplib.SMTPException):
                pass
            finally:
                try:
                    serveur.close()
                except OSError:
                    pass
