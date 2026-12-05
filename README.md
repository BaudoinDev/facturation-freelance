# Facturation Freelance

Projet de portfolio : transformer un tableur en factures PDF, simuler puis tester
leur envoi, suivre les impayés et afficher un dashboard Streamlit.

**Phase 1 — Étape 2 : lecture et validation prêtes pour validation.**
Les PDF et emails seront réalisés après validation de cette étape.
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
2. Vérifier le message « Classeur lisible : 18 factures, 13 colonnes ».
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
  Les colonnes supplémentaires, par exemple `notes`, sont ignorées.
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
│   ├── facture/              # Modèle PDF à l'étape 3
│   └── emails/               # Messages aux étapes 4 et 5
├── src/facturation/           # Modèles, lecture, validation et commande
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
`.venv/`, `.env`, `runtime/` (futurs PDF et base SQLite) et `data/local/`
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
| pytest | Tests des validations, calculs, relances et protections contre les doublons. |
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
Les montants seront calculés avec `Decimal` pour maîtriser les arrondis.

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
| 3 — Automatisation | 5. Relances et tests | J+3/J+15/J+30, aucun doublon, aucune relance sur une facture payée ; pytest au vert. |
| 3 — Automatisation | 6. SQLite et journal | Historique daté et aucun email supplémentaire après deux exécutions. |
| 4 — Vitrine | 7. Dashboard | Indicateurs, impayés et graphique mensuel actualisés après modification du tableur. |
| 4 — Vitrine | 8. README et démo | Lancement en cinq minutes, captures et GIF/vidéo ; gain de temps chiffré avec méthode de mesure. |

Les mentions françaises seront vérifiées sur des sources officielles à l'étape 3.
Les validations sont couvertes par les tests. Les modèles PDF et email ainsi que
le dashboard ne sont pas encore implémentés. Aucun gain de temps n'est chiffré avant d'avoir mesuré un scénario.
