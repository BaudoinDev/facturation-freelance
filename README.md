# Facturation Freelance

Projet de portfolio : transformer un tableur en factures PDF, simuler puis tester
leur envoi, suivre les impayés et afficher un dashboard Streamlit.

**Phase 3 — Étape 6 : journal SQLite commun aux actions.**
La lecture, les PDF, les envois, les relances et leur journal sont implémentés.
Le projet est autonome dans `C:\Mes Projets\Dev_web\facturation-freelance`.

## Installer avec une seule commande

Prérequis : Python 3.11 ou supérieur et une connexion Internet pour télécharger
les dépendances. Depuis le dossier du projet :

```powershell
python installer.py
```

Le script crée `.venv/`, installe le projet et ses dépendances de développement,
copie les valeurs fictives de `config.example.env` vers `.env` si ce dernier
n'existe pas, puis vérifie les dépendances et l'ouverture du classeur.
Aucune activation PowerShell ni installation globale des bibliothèques nécessaire.

Pour rejoindre le dossier sous Windows :

```powershell
Set-Location 'C:\Mes Projets\Dev_web\facturation-freelance'
```

L'installation peut être relancée : elle réutilise `.venv/` et conserve `.env`
ainsi que le classeur existant. En cas d'erreur, elle s'arrête avec un message et
un code de sortie non nul. Sous macOS/Linux, utiliser `python3 installer.py`.

## Valider l'étape 1

1. Exécuter `python installer.py` depuis le dossier du projet.
2. Vérifier le message « Classeur lisible : 18 factures, 17 colonnes ».
3. Ouvrir `data/factures_demo.xlsx` dans Excel ou LibreOffice.
4. Consulter les onglets **Factures** et **Guide** ; filtrer la colonne `statut`.

Le classeur contient 18 factures entièrement fictives : à envoyer, envoyées,
payées et en retard de **5, 20 et 40 jours**, ainsi que les seuils J+3/J+15/J+30.
Le guide décrit chaque cas, notamment la facture déjà relancée aujourd'hui et
celle payée après relance. La date de référence est le **5 décembre 2026** ;
cet instantané restera reproductible même si on ouvre le fichier plus tard.

Les emails utilisent uniquement des domaines `.test`. Aucun email n'est envoyé
pendant l'installation. `DRY_RUN=true` prépare le futur mode simulation.
Le SIREN `000000000` est un marqueur fictif invalide.

La version CSV équivalente est dans `data/factures_demo.csv` :
UTF-8, séparateur `;`, décimales avec un point. Les colonnes et scénarios sont
décrits dans [data/README.md](data/README.md).

## Vérifier un tableur — étape 2

Depuis le dossier du projet, contrôler le jeu valide :

```powershell
.\.venv\Scripts\python.exe -m facturation verifier data/factures_demo.xlsx
```

Résultat attendu : **18 factures valides, aucune ligne invalide**.
Remplacer le chemin par `data/factures_demo.csv` pour contrôler le CSV.

Pour voir les erreurs sur un exemple volontairement cassé :

```powershell
.\.venv\Scripts\python.exe -m facturation verifier data/factures_invalides.xlsx
```

Cet exemple contient **1 facture valide, 11 lignes invalides et 13 anomalies**.
Le CSV équivalent est également fourni. Extrait du bilan :

```text
Factures valides : 1
Lignes invalides : 11
Ligne 3 | email : Email invalide : format attendu nom@domaine.test.
Ligne 4 | montant_ht : Le montant HT doit être strictement positif.
Ligne 5 | date_echeance : L'échéance ne peut pas précéder l'émission.
```

Chaque anomalie indique la ligne du tableau et la colonne à corriger.
L'en-tête est la ligne 1 ; la première facture est la ligne 2. Le programme
continue après une erreur et conserve séparément les factures utilisables.
Il ne modifie aucun fichier et n'envoie aucun email.

| Code de sortie | Signification |
| --- | --- |
| `0` | Toutes les factures sont valides. |
| `1` | Des lignes sont à corriger ; ce résultat est attendu pour le fichier cassé. |
| `2` | Fichier, en-têtes ou arguments inutilisables. |

Pour un onglet portant un autre nom :

```powershell
.\.venv\Scripts\python.exe -m facturation verifier mon_fichier.xlsx --feuille "Mes factures"
```

La commande utilise le chemin fourni explicitement. Elle ne lit pas encore
`INPUT_FILE` dans `.env` ; ce réglage est réservé au futur traitement complet.

### Règles appliquées

- Les 13 colonnes attendues doivent être présentes et leurs noms uniques.
  Les quatre champs PDF ci-dessous sont reconnus ; les autres colonnes supplémentaires sont ignorées.
- Les coordonnées, la désignation et l'identifiant sont obligatoires.
  Le format des emails ASCII usuels est contrôlé, sans vérifier l'existence
  d'une boîte ou contacter de serveur.
- Le montant HT est strictement positif avec deux décimales au maximum.
  Le point ou la virgule décimale sont acceptés, sans séparateur de milliers.
  Les montants deviennent des `Decimal`, sans arrondi silencieux.
- Le taux de TVA est compris entre 0 et 100 ; `20` représente 20 %.
- Les dates acceptées sont `AAAA-MM-JJ`, `JJ/MM/AAAA` ou des cellules de date Excel.
  L'échéance et le paiement ne peuvent pas précéder l'émission.
- Le statut doit être `à_envoyer`, `envoyée`, `payée` ou `en_retard`.
  Une facture payée doit avoir une date de paiement ; les autres ne doivent pas
  en avoir.
- Le niveau de relance est un entier de 0 à 3, cohérent avec la présence d'une
  date de relance. Une relance doit suivre l'échéance et ne pas suivre le paiement.
  Une facture à envoyer ne peut pas avoir déjà été relancée.
- Tous les exemplaires d'un identifiant en double sont exclus.
  Les lignes entièrement vides sont ignorées sans décaler les numéros signalés.

Les statuts ne sont pas recalculés selon la date du jour : le jeu de démonstration
reste un instantané au 5 décembre 2026. Le calendrier J+3/J+15/J+30 sera implémenté
à l'étape 5.

### Organisation du code et tests

`lecture.py` charge les données avec pandas ; `validation.py` applique les règles ;
`modeles.py` définit les factures validées et le bilan ; `cli.py` affiche le résultat.
Cette séparation permettra de réutiliser le même contrôle dans le futur dashboard.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Les tests couvrent les formats CSV/Excel, les erreurs de saisie, les doublons,
les lignes vides, les fichiers cassés et les codes de sortie de la commande.
Pour reconstruire volontairement les exemples invalides :

```powershell
.\.venv\Scripts\python.exe scripts/generer_demo_invalide.py
```

## Générer une facture PDF - étape 3

Un exemple déjà généré est disponible : [ouvrir la facture de démonstration](docs/exemples/facture-demo.pdf).

Depuis le dossier du projet :

```powershell
.\.venv\Scripts\python.exe -m facturation generer data/factures_demo.xlsx --id DEMO-001
```

Le premier lancement crée `runtime/factures/FAC-2026-0001.pdf` et son attribution
dans `runtime/facturation.sqlite3`. Pour cet exemple : **800,00 € HT + 160,00 € TVA
= 960,00 € TTC**. Le CSV équivalent peut être utilisé avec la même commande.

Relancer la commande réutilise le PDF, son numéro et ses octets. Si le fichier
a disparu, il est recréé sous le même numéro. S'il a été modifié, ou si les données
de facturation ont changé, le programme refuse de remplacer l'original.
Un changement de statut ou de suivi du paiement ne réécrit pas le document.

### Numérotation et calculs

- La séquence est annuelle : `FAC-2026-0001`, `FAC-2026-0002`, puis
  `FAC-2027-0001`. L'attribution est persistante et protégée contre les lancements simultanés.
- Une nouvelle facture ne peut pas être antidatée avant la dernière facture
  enregistrée. Pour importer un historique, commencer par les plus anciennes.
- Un échec de rendu ne consomme pas de numéro. Le PDF est préparé temporairement
  avant sa publication exclusive, sans écraser un fichier existant.
- Le HT est conservé au centime ; la TVA est arrondie au centime avec `ROUND_HALF_UP`.
  Le TTC correspond exactement au HT plus la TVA arrondie.
- Le registre SQLite contient seulement les attributions et empreintes des PDF.
  Les creations, reutilisations et erreurs de generation sont maintenant conservees dans SQLite.

Ne pas supprimer le registre pour recommencer une numérotation. Les PDF et le
registre générés restent locaux et ignorés par Git. Seul l'exemple fictif dans
`docs/exemples/` est volontairement versionné pour la présentation du projet.

### Données et configuration du PDF

Les 13 colonnes initiales restent suffisantes pour la commande `verifier`.
Quatre champs supplémentaires sont désormais reconnus :

| Champ | Usage |
| --- | --- |
| `date_prestation` | Date effective de réalisation ; nécessaire au PDF et au plus tard à l'émission dans ce modèle sans acompte. |
| `client_siren` | Identifiant client à neuf chiffres, conservé comme texte ; nécessaire au PDF. |
| `client_tva` | Identifiant de TVA français du client lorsqu'il s'applique. |
| `motif_tva_zero` | Motif explicite obligatoire pour produire un PDF avec TVA nulle. |

Ces champs sont remplis avec des valeurs fictives dans les exemples, qui comptent
maintenant 17 colonnes. Le taux zéro du jeu de démo est un cas pédagogique avec
un motif fictif ; le programme ne déduit jamais une franchise de TVA d'un taux nul.

Le PDF utilise `.env`, complété par les valeurs de `config.example.env` :
identité, adresse, SIREN, TVA et email de l'émetteur, chemins du registre et des PDF.
Les nouveaux réglages n'écrasent pas un `.env` existant.
`ISSUER_LEGAL_NAME` distingue l'identité juridique du nom affiché ;
`ISSUER_LOGO_PATH` accepte un logo PNG/JPEG. Sans fichier, le modèle dessine le
monogramme de démonstration « FF ». Les chemins sont relatifs au fichier de configuration.

`templates/facture/modele.json` contient les couleurs et les conditions de paiement.
ReportLab fournit les polices embarquées, y compris les caractères français.
Un autre fichier de configuration peut être donné avec `--config chemin/.env`.

### Mentions et périmètre de la démonstration

Le modèle représente une prestation de services B2B en France, avec une quantité
de 1, sans acompte, remise ni bon de commande. Il affiche les identités, identifiants,
dates, numéro, désignation, prix, TVA, totaux, échéance, escompte, pénalités de retard
et indemnité forfaitaire de recouvrement.

Le modèle est vérifié à partir des
[mentions décrites par Service Public](https://www.service-public.gouv.fr/entreprendre/vosdroits/F31808)
et des [règles sur les délais et pénalités](https://entreprendre.service-public.gouv.fr/vosdroits/F23211),
consultées le 6 décembre 2026. Les identifiants sont volontairement invalides et
les documents portent la mention **démonstration**. Cette version utilise uniquement
`APP_ENV=demo` et ne certifie pas une conformité fiscale pour une entreprise réelle.

La facturation électronique réglementaire nécessite davantage qu'un PDF ordinaire
ou un email ; le dispositif et son périmètre sont décrits par
[l'administration fiscale](https://www.impots.gouv.fr/professionnel/je-decouvre-la-facturation-electronique).
La connexion à une plateforme agréée ne fait pas partie de ce démonstrateur.

La génération ne modifie pas le statut du tableur et ne fait aucune connexion SMTP.
La commande d'envoi est décrite ci-dessous ; le test local fonctionne sans compte externe.

## Envoyer une facture - étape 4

### Démonstration complète sans compte SMTP

```powershell
.\.venv\Scripts\python.exe scripts/demo_envoi_local.py
```

Cette commande prépare une copie privée du tableur dans `runtime/boite_test/`,
simule l'envoi, lance un serveur SMTP sur `127.0.0.1`, lui envoie réellement
le message et vérifie le PDF reçu. Le statut de la copie passe à **envoyée**.
Une seconde exécution ne crée aucun email supplémentaire. Le serveur est arrêté
automatiquement à la fin.

La boîte, ses emails `.eml`, le résumé `reception.txt`, la configuration et
le registre de test restent dans `runtime/`, ignoré par Git.
Les tableurs d'exemple versionnés sont conservés.

Exemple reçu pendant la vérification :
[lire le message](docs/exemples/email-demo.txt) ou
[ouvrir l'email avec sa pièce jointe](docs/exemples/email-demo.eml).

La réception est validée sur le serveur local. L'envoi vers une boîte personnelle
ou un fournisseur externe reste à configurer lorsqu'un compte SMTP sera disponible.

### Simulation manuelle

```powershell
.\.venv\Scripts\python.exe -m facturation envoyer data/factures_demo.xlsx --id DEMO-001 --dry-run
```

Le programme affiche le destinataire, l'objet, le message personnalisé et le PDF
qui serait joint. Un aperçu `.eml` est enregistré dans `runtime/emails_simules/`.
Aucune connexion SMTP n'est ouverte et aucun statut d'envoi n'est modifié.
Le PDF peut être préparé et numéroté s'il n'existe pas encore.

Sans option, `DRY_RUN` dans `.env` décide du mode. `--dry-run` force la simulation ;
`--reel` active l'envoi pour cette commande, sans modifier `.env`.
Tous les envois réels de démonstration utilisent obligatoirement
`SMTP_TEST_RECIPIENT`, indépendamment de l'email du client dans le tableur.

Les paramètres SMTP, les codes de sortie et les reprises après panne sont détaillés
dans [docs/envoi-email.md](docs/envoi-email.md). L'historique minimal des envois
est conservé dans SQLite pour empêcher les doublons ; le journal complet vient
à l'étape 6.

## Relancer les factures impayées - étape 5

Les seuils du scénario sont J+3 (rappel courtois), J+15 (relance ferme) et J+30
(modèle pédagogique de mise en demeure). Les jours se comptent depuis la date
d'échéance. Un traitement en retard n'envoie que le prochain niveau ; il ne saute
pas directement au dernier. Les jours J+3/J+15/J+30 sont les seuils demandés pour
cette démonstration, pas des délais légaux.

Pour prévisualiser les messages sans connexion ni changement du tableur :

```powershell
.\.venv\Scripts\python.exe -m facturation relancer data/factures_demo.xlsx --dry-run --date 2026-12-05
```

Chaque aperçu `.eml` va dans `runtime/relances_simulees/`. Pour démontrer le parcours
complet avec les seules adresses `.test` et une boîte SMTP liée à `127.0.0.1` :

```powershell
.\.venv\Scripts\python.exe scripts/demo_relances_locales.py
```

Le script travaille dans `runtime/relances_test/` et vérifie les six messages,
leurs pièces jointes et la seconde exécution sans doublon. Il n’envoie rien vers
Internet. Pour traiter le fichier configuré dans `.env`, le script quotidien
s’exécute une fois par appel (à planifier une fois par jour dans le planificateur
Windows) :

```powershell
.\.venv\Scripts\python.exe scripts/relances_quotidiennes.py --dry-run
```

Après vérification des aperçus et configuration de `SMTP_TEST_RECIPIENT`, le mode
`--reel` transmet uniquement à cette boîte de test. Le registre SQLite protège
contre un nouvel envoi du même niveau et conserve les paiements confirmés même si
un ancien tableur est réimporté. Après un résultat SMTP incertain, le traitement
s’arrête pour vérification manuelle au lieu de renvoyer automatiquement.

Le niveau 3 est un modèle de démonstration : un email automatisé ne constitue pas
à lui seul une mise en demeure dont la preuve de délivrance est établie. La fiche
[Service Public Entreprendre sur le recouvrement amiable](https://entreprendre.service-public.gouv.fr/vosdroits/F38586)
explique les formes et le caractère formel nécessaires. Le texte de démonstration
n'ajoute automatiquement ni frais ni pénalités.

## Journal des actions - étape 6

Les ?v?nements sont ajout?s dans `journal_actions` au m?me moment que les changements
m?tier SQLite. Le journal trace la g?n?ration (cr?ation, r?utilisation ou erreur),
les envois (simulation, r?servation, succ?s ou ?chec), les relances et les erreurs.
Chaque entr?e indique une date UTC, un identifiant de facture, un r?sultat et un d?tail
court. Le d?tail d'une erreur contient seulement sa cat?gorie : aucun mot de passe,
corps d'email ni r?ponse brute SMTP n'y est copi?.

Pour afficher les 50 derniers ?v?nements (ou filtrer une facture) :

```powershell
.\.venv\Scripts\python.exe -m facturation journal
.\.venv\Scripts\python.exe -m facturation journal --id DEMO-001 --limite 20
```

Le nombre affich? peut ?tre r?gl? entre 1 et 500. Le journal est local dans le m?me
fichier SQLite que la num?rotation et les registres de d?doublonnage.

## Organisation

```text
facturation-freelance/
├── data/
│   ├── factures_demo.xlsx     # 18 factures valides
│   ├── factures_demo.csv      # Même jeu, lisible dans Git
│   ├── factures_invalides.xlsx # Tableur volontairement cassé
│   ├── factures_invalides.csv  # Même exemple en CSV
│   └── README.md              # Colonnes et scénarios
├── templates/
│   ├── facture/              # Couleurs et mentions du PDF
│   └── emails/               # Facture et trois modèles de relance
├── src/facturation/           # Lecture, PDF, SMTP, relances et registres SQLite
├── docs/exemples/             # PDF et email fictifs consultables sur GitHub
├── app/                       # Dashboard à l'étape 7
├── tests/                     # Validation, import et commande utilisateur
├── scripts/
│   ├── generer_demo.py        # Reconstruction du classeur valide
│   └── generer_demo_invalide.py # Reconstruction des exemples cassés
├── installer.py               # Installation en une commande
├── config.example.env        # Configuration fictive versionnée
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Les dossiers vides contiennent un `.gitkeep` pour être conservés par Git.
`.venv/`, `.env`, `runtime/` (PDF de travail et registre SQLite) et `data/local/`
(futurs fichiers privés) sont ignorés par Git.

## Choix techniques

| Outil | Rôle et raison du choix |
| --- | --- |
| Python 3.11+ | Un langage commun aux traitements, tests et dashboard. |
| pandas + openpyxl | Lecture CSV/Excel ; openpyxl prépare aussi le classeur de démo. |
| ReportLab | Création directe des PDF et contrôle de la mise en page, sans moteur HTML/CSS. |
| smtplib + email | Envoi SMTP et pièces jointes avec la bibliothèque standard. |
| SQLite | Historique local dans un fichier, sans serveur à administrer. |
| Streamlit | Dashboard Python adapté à une courte démonstration. |
| pytest | Tests des validations, calculs, PDF, seuils des relances et protections contre les doublons. |
| pypdf + pypdfium2 | Contrôle du texte et du rendu des PDF dans l'environnement de développement. |
| python-dotenv | Configuration locale depuis `.env`. |

Installation vérifiée sous Windows avec Python 3.14.7. Le premier téléchargement
peut prendre plusieurs minutes selon la connexion.

Les versions directes sont figées après l'installation vérifiée.
Les dépendances transitives restent résolues par pip : il ne s'agit pas encore
d'un verrouillage complet de l'environnement.

Références : [environnements virtuels Python](https://docs.python.org/3/library/venv.html),
[installation locale avec pip](https://pip.pypa.io/en/stable/topics/local-project-installs/),
[documentation ReportLab](https://docs.reportlab.com/install/open_source_installation/).

## Conventions prévues

Une ligne représente une facture avec une prestation et un paiement intégral.
Les paiements partiels et les avoirs sont hors de cette première version.
Les montants sont calculés avec `Decimal` pour maîtriser les arrondis.

`id_facture` est l'identifiant stable de la ligne source. Il est distinct du futur
numéro chronologique `FAC-2026-0001`. SQLite deviendra la référence pour les envois
et relances : réimporter un ancien tableur ne devra pas effacer cet historique.
`designation` décrit la prestation et `date_paiement` permettra de calculer le
délai moyen entre émission et paiement.

Le CSV et le classeur sont deux formats du même jeu initial, pas deux fichiers
synchronisés automatiquement. La commande contrôle un seul fichier choisi par son chemin.
Pour reconstruire volontairement le classeur depuis le CSV après modification :

```powershell
.\.venv\Scripts\python.exe scripts/generer_demo.py
```

Cette commande remplace uniquement le fichier Excel de démonstration.

## Feuille de route et validations

Une validation de ta part sépare chaque étape.

| Phase | Étape | Résultat attendu pour validation |
| --- | --- | --- |
| 1 — Fondations | 1. Structure et données | Installation en une commande et ouverture de 18 factures fictives. |
| 1 — Fondations | 2. Lecture et validation | Lignes invalides signalées clairement avec un tableur volontairement cassé. |
| 2 — Cœur du produit | 3. PDF | Facture professionnelle, numérotation continue, calculs et mentions applicables. |
| 2 — Cœur du produit | 4. Email | Dry-run, puis réception réelle d'un PDF et mise à jour du statut. |
| 3 — Automatisation | 5. Relances et tests | Implémenté : J+3/J+15/J+30, aucune relance après paiement, tests et SMTP local sans doublon. |
| 3 — Automatisation | 6. SQLite et journal | Implémenté : événements horodatés, résultats, erreurs non sensibles et commande de lecture. |
| 4 — Vitrine | 7. Dashboard | Indicateurs, impayés et graphique mensuel actualisés après modification du tableur. |
| 4 — Vitrine | 8. README et démo | Lancement en cinq minutes, captures et GIF/vidéo ; gain de temps chiffré avec méthode de mesure. |

La lecture, les calculs, les PDF, les envois et les relances sont couverts par les tests.
L’étape 6 ajoute le journal général ; le dashboard et les captures restent à réaliser.
La réception externe reste à configurer lorsqu’un compte SMTP sera disponible. Aucun gain de temps n’est chiffré avant d’avoir mesuré un scénario.
