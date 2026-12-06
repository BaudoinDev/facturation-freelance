"""Erreurs de mail affichables sans exposer les réponses du serveur ni les secrets."""


class ErreurEnvoi(ValueError):
    pass


class RefusSMTP(ErreurEnvoi):
    """Le serveur n'a pas accepté le message ; un nouvel essai est possible."""


class EnvoiIncertain(ErreurEnvoi):
    """Ne jamais réessayer automatiquement : le serveur a pu accepter le message."""
