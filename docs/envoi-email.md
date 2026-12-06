# Envoi des factures et boîte SMTP locale

## Parcours validé sans compte externe

Après `python installer.py` :

```powershell
.\.venv\Scripts\python.exe scripts/demo_envoi_local.py
```

La démonstration prépare `runtime/boite_test/factures_test.xlsx` et
`runtime/boite_test/.env`, puis :

1. Compose le message et sa pièce jointe sans serveur SMTP.
2. Lance un serveur limité à `127.0.0.1:1025`, qui n'effectue aucun relais Internet.
3. Envoie le message par une vraie connexion SMTP.
4. Vérifie que le PDF reçu correspond exactement au PDF généré.
5. Constate le statut `envoyée` dans la copie du tableur.
6. Relance l'envoi et vérifie qu'aucun deuxième email n'est reçu.
7. Arrête le serveur.

Les emails reçus sont dans `runtime/boite_test/messages/`. Les fichiers `.eml`
s'ouvrent dans un lecteur d'emails ; `runtime/boite_test/reception.txt` présente
le message décodé dans un simple éditeur. La configuration et les données
existantes sont conservées quand on relance la démonstration.

Si le port 1025 est occupé, choisir une session de test distincte :

```powershell
.\.venv\Scripts\python.exe scripts/demo_envoi_local.py --port 1026 --dossier runtime/boite_test_1026
```

Le dossier distinct isole cette session de test. Ne pas supprimer un registre
contenant des envois pour forcer une réémission.

Pour garder un serveur de test ouvert entre plusieurs commandes :

```powershell
.\.venv\Scripts\python.exe scripts/serveur_smtp_test.py --preparer-demo
```

L'arrêter avec Ctrl+C. Il ne modifie pas les factures : il conserve seulement
les messages reçus. Il faut utiliser le même port que celui du `.env` de test.

## Commande envoyer

```powershell
.\.venv\Scripts\python.exe -m facturation envoyer runtime/boite_test/factures_test.xlsx --id DEMO-001 --config runtime/boite_test/.env --dry-run
```

La simulation affiche le message et enregistre un aperçu MIME avec son PDF.
Elle peut créer le PDF et son numéro, mais n'ouvre aucune connexion SMTP,
ne réserve aucun envoi et ne change aucun statut.

Pour l'envoi effectif, avec le serveur local démarré :

```powershell
.\.venv\Scripts\python.exe -m facturation envoyer runtime/boite_test/factures_test.xlsx --id DEMO-001 --config runtime/boite_test/.env --reel
```

Une facture déjà envoyée est ignorée. Une facture payée ou en retard n'est pas
renvoyée par la commande d'envoi initial. Les relances des impayés viennent à
l'étape 5.

## Utiliser un autre serveur SMTP

Renseigner les paramètres du fournisseur dans un fichier local nommé `.env`,
ignoré par Git. Aucun mot de passe ne doit être ajouté au code ou aux modèles.
Utiliser une copie privée du tableur, par exemple dans `data/local/`.

| Paramètre | Sens |
| --- | --- |
| `DRY_RUN` | `true` par défaut. Les options CLI s'appliquent uniquement à la commande courante. |
| `SMTP_HOST` | Hôte du serveur fourni par le service SMTP. |
| `SMTP_PORT` | Port du fournisseur ; souvent 587 avec STARTTLS ou 465 avec TLS implicite. |
| `SMTP_SECURITY` | `starttls`, `ssl` ou `none` pour le test local sans identifiants. |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | Identifiants à renseigner ensemble, uniquement dans `.env`. |
| `SMTP_FROM` | Adresse d'expédition autorisée par le fournisseur. |
| `SMTP_TEST_RECIPIENT` | Boîte de test contrôlée par l'utilisateur ; obligatoire pour tout envoi réel. |
| `SMTP_TIMEOUT_SECONDS` | Délai de connexion et d'attente, strictement positif. |

Le destinataire SMTP et le champ `To` sont toujours remplacés par la boîte de test.
Le client fictif reste visible dans le message pour montrer la personnalisation.
L'email original apparaît seulement dans l'en-tête de traçabilité
`X-Demo-Original-To`.

Les certificats TLS sont vérifiés avec les réglages standards de Python.
Les identifiants sont transmis après établissement du TLS. Les erreurs affichées
ne reprennent pas les réponses brutes du serveur, qui peuvent contenir des
informations sensibles. Aucun mode de débogage SMTP ne journalise les échanges.

Un succès SMTP signifie que le serveur a accepté le message. La réception dans
une boîte distante doit ensuite être vérifiée dans cette boîte. La démonstration
locale vérifie en plus le fichier reçu et les octets de sa pièce jointe.

## Statut, doublons et erreurs

L'attribution du numéro est dans `factures_pdf`. La table `envois_factures`
conserve l'état de l'envoi, son Message-ID, le destinataire et les dates UTC.
Le journal general `journal_actions` complete cette trace avec les dates UTC,
les resultats d'envoi et les erreurs par categorie, sans corps de message ni secret.
Consulte-le avec `python -m facturation journal`, ou ajoute `--id DEMO-001` pour filtrer.

| État SQLite | Comportement |
| --- | --- |
| `en_cours` | Un envoi a été réservé ; aucune autre exécution ne l'envoie. |
| `envoyee` | Message accepté ; aucune réémission, même si un ancien tableur indique encore à envoyer. |
| `echec` | Échec certain avant acceptation ; nouvel essai possible après correction. |
| `incertain` | Coupure pendant la transmission ; vérifier la boîte, sans renvoi automatique. |

Après acceptation, le registre est confirmé avant la mise à jour du tableur.
La modification du statut CSV/Excel est atomique et conserve les autres valeurs.
Si le fichier est verrouillé ou change pendant l'opération, l'envoi reste
enregistré ; un lancement suivant peut resynchroniser le statut sans renvoyer
l'email. Une facture passée à payée n'est pas déclassée.

| Code de sortie | Sens pour envoyer |
| --- | --- |
| `0` | Simulation, envoi accepté ou facture déjà traitée. |
| `1` | Lignes invalides : aucun envoi. |
| `2` | Configuration, préparation ou refus SMTP certain. |
| `3` | Résultat d'envoi à vérifier, registre indisponible ou statut à resynchroniser. |

Pour une coupure SMTP ou un état `en_cours`, conserver le registre et vérifier
la boîte avant toute décision de reprise. Pour un simple verrou Excel après
acceptation confirmée, fermer le fichier puis relancer la commande suffit :
la confirmation SQLite empêche tout deuxième email.

## Tests et exemples

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Les tests incluent un serveur SMTP local réel, la simulation sans réseau, les
pièces jointes exactes, les erreurs TLS et d'authentification, les interruptions,
les lancements simultanés, les anciens tableurs et les fichiers verrouillés.
Aucun test ne contacte un service SMTP externe.

- [Email réellement reçu par la boîte locale](exemples/email-demo.eml)
- [Version lisible du message](exemples/email-demo.txt)
- [PDF de démonstration](exemples/facture-demo.pdf)

Références : [smtplib](https://docs.python.org/3.11/library/smtplib.html),
[composition MIME](https://docs.python.org/3.11/library/email.examples.html),
[TLS](https://docs.python.org/3.11/library/ssl.html#ssl.create_default_context)
et [serveur de test aiosmtpd](https://aiosmtpd.aio-libs.org/en/latest/controller.html).
