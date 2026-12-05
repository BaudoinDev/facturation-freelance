# Facturation Freelance

Projet de portfolio : transformer un tableur en factures PDF, simuler puis tester
leur envoi, suivre les impayés et afficher un dashboard Streamlit.

**Avancement : étape 1 sur 8 — structure et données de démonstration.**
Les traitements métier ne sont pas encore implémentés. Le scénario complet en
30 secondes et les captures seront documentés à l'étape 8.

Ce projet Python est autonome dans `C:\Mes Projets\Dev_web\facturation-freelance`.

## Choix techniques

| Outil | Rôle et raison du choix |
| --- | --- |
| Python 3.11+ | Langage commun aux traitements, tests et dashboard. |
| pandas + openpyxl | Lecture CSV et Excel avec une validation commune. |
| ReportLab | Création directe des PDF en Python ; contrôle précis de la mise en page, sans moteur HTML/CSS. |
| smtplib + email | Envoi SMTP et pièces jointes avec la bibliothèque standard. |
| SQLite | Historique local dans un fichier, sans serveur à administrer. |
| Streamlit | Dashboard Python pour la démonstration. |
| pytest | Vérification des validations, calculs, relances et protections contre les doublons. |
| python-dotenv | Chargement de la configuration locale depuis `.env`. |

[Documentation ReportLab](https://docs.reportlab.com/install/open_source_installation/)
et [installation Streamlit](https://docs.streamlit.io/get-started/installation/command-line).

## Organisation

```text
facturation-freelance/
├── data/
│   ├── factures_demo.csv       # Dix factures entièrement fictives
│   └── README.md               # Colonnes et scénarios attendus
├── templates/
│   ├── facture/               # Modèle PDF, à l'étape 3
│   └── emails/                # Messages, aux étapes 4 et 5
├── src/
│   └── facturation/           # Logique métier, à partir de l'étape 2
├── app/                       # Dashboard, à l'étape 7
├── tests/                     # Tests ajoutés avec les traitements
├── .gitignore
├── config.example.env         # Configuration fictive à copier en .env
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Les dossiers actuellement vides contiennent un `.gitkeep` pour être conservés
par Git. Les futurs PDF et la base seront dans `runtime/`, ignoré par Git.

## Préparer l'environnement sous Windows

Commandes PowerShell :

```powershell
Set-Location 'C:\Mes Projets\Dev_web\facturation-freelance'
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
Copy-Item config.example.env .env
```

Python doit être en version 3.11 ou supérieure. Les commandes utilisent
directement l'interpréteur de `.venv` : aucune activation PowerShell nécessaire.
L'installation des dépendances sera vérifiée à l'étape 2 ; les plages de versions
seront alors figées pour rendre l'environnement reproductible.

Ne copier le modèle vers `.env` qu'à la première installation pour conserver les
réglages locaux. `DRY_RUN=true` prépare le futur mode simulation ; aucun envoi
ni connexion SMTP n'est implémenté à cette étape. Aucun identifiant réel n'est
présent dans le modèle. Le SIREN `000000000` est un marqueur fictif invalide.

## Examiner la démonstration

Ouvrir `data/factures_demo.csv` dans un éditeur ou l'importer dans Excel en UTF-8
avec `;` comme séparateur. Les conventions et les dix scénarios sont détaillés
dans [data/README.md](data/README.md).

Le jeu couvre les quatre statuts, J+3/J+15/J+30, une relance déjà envoyée le jour
même et une facture réglée après relance. Sa date de référence est le
**5 décembre 2026**. Les montants et entreprises sont fictifs.

Un identifiant stable `id_facture` permettra de reconnaître chaque facture lors
des imports répétés. Il est distinct du numéro chronologique qui sera attribué
lors de la génération. SQLite deviendra la référence pour les envois et les
relances ; réimporter un ancien tableur ne devra pas effacer cet historique.
Les montants seront calculés avec `Decimal` pour maîtriser les arrondis monétaires.

## Parcours de réalisation

Une validation de ta part sépare chaque étape.

1. **Structure et jeu de données : réalisés.**
2. Lecture et validation du CSV/Excel, messages d'erreur et premiers tests.
3. PDF de démonstration, numérotation et modèle de facture.
4. Envoi simulé, puis test SMTP vers une boîte contrôlée.
5. Relances et tests des seuils, paiements et doublons journaliers.
6. SQLite et journal ; consolidation de la numérotation et de l'idempotence.
7. Dashboard : montants, délai de paiement, impayés et graphique mensuel.
8. README final, captures et démonstration pas à pas en 30 secondes.

Les mentions françaises applicables seront vérifiées sur des sources officielles
à l'étape 3 avant de finaliser le modèle. Aucun modèle de facture n'est encore
fourni. Les tests métier commenceront à l'étape 2 ; aucune suite pytest n'existe
encore à cette étape de structure.
