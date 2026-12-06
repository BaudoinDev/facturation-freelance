# Jeu de données fictives

`factures_demo.xlsx` et `factures_demo.csv` contiennent le même jeu initial de
**18 factures fictives**. Aucune identité, adresse ou coordonnée ne désigne une
entreprise réelle. Les emails utilisent des domaines `.test`.

## Ouvrir les fichiers

- Excel : ouvrir `factures_demo.xlsx`. L'onglet **Factures** contient les données
  et des filtres ; **Guide** explique les scénarios.
- CSV : importer en UTF-8, avec `;` comme séparateur et le point comme séparateur
  décimal. Les dates utilisent `AAAA-MM-JJ`.
- Le classeur utilise de vraies cellules de date et de nombre. Le taux `20`
  signifie 20 %, et non `0.20`. Les cellules vides représentent des valeurs absentes.

Une ligne représente une facture avec une prestation, en euros. Les règlements
sont intégraux ; paiements partiels et avoirs sont hors de cette première version.

## Colonnes

| Colonne | Sens et convention |
| --- | --- |
| `id_facture` | Identifiant source unique et stable, distinct du futur numéro légal. |
| `client` | Nom du client fictif. |
| `email` | Adresse fictive en `.test`. |
| `adresse` | Adresse de facturation fictive. |
| `designation` | Description de la prestation facturée. |
| `montant_ht` | Montant HT positif, avec deux décimales au maximum. |
| `taux_tva` | Pourcentage exprimé en points : `20` signifie 20 %. |
| `date_emission` | Date d'émission. |
| `date_echeance` | Date limite de règlement. |
| `statut` | `à_envoyer`, `envoyée`, `payée` ou `en_retard`. |
| `date_derniere_relance` | Vide si aucune relance n'a été envoyée. |
| `niveau_relance` | `0` sans relance, puis `1`, `2` ou `3`. |
| `date_paiement` | Obligatoire pour une facture payée, vide sinon. |

Les trois ajouts au besoin initial sont `id_facture`, `designation` et
`date_paiement`, nécessaires au suivi sans doublon, au PDF et au délai de paiement.

## Scénarios au 5 décembre 2026

Cette date fixe rendra la démonstration reproductible. Le futur mode normal
utilisera la date courante en France. Les actions ci-dessous sont des résultats
attendus ; les relances seront implémentées et testées à l'étape 5.

| Identifiant | Situation | Action attendue pour les relances |
| --- | --- | --- |
| DEMO-001 | À envoyer | Aucune avant l'envoi initial. |
| DEMO-002 | Envoyée, échéance future | Aucune. |
| DEMO-003 | Payée à temps | Aucune. |
| DEMO-004 | Retard de 3 jours, niveau 0 | Niveau 1. |
| DEMO-005 | Retard de 15 jours, niveau 1 | Niveau 2. |
| DEMO-006 | Retard de 30 jours, niveau 2 | Niveau 3. |
| DEMO-007 | Déjà relancée aujourd'hui | Aucune seconde relance ce jour. |
| DEMO-008 | Payée après deux relances | Aucune : paiement prioritaire. |
| DEMO-009 | Niveau 3 déjà envoyé | Aucune quatrième relance. |
| DEMO-010 | Retard de 2 jours | Aucune avant J+3. |
| DEMO-011 | Retard de 5 jours, niveau 0 | Niveau 1. |
| DEMO-012 | Retard de 20 jours, niveau 1 | Niveau 2. |
| DEMO-013 | Retard de 40 jours, niveau 2 | Niveau 3. |
| DEMO-014 | À envoyer, taux de TVA nul | Aucune avant l'envoi initial. |
| DEMO-015 | Payée, mois antérieur | Aucune. |
| DEMO-016 | Échéance aujourd'hui | Aucune. |
| DEMO-017 | Retard de 1 jour | Aucune avant J+3. |
| DEMO-018 | Envoyée, montant avec centimes | Aucune. |

Les 18 lignes de ce jeu sont volontairement valides. Les fichiers invalides
ci-dessous servent à montrer les messages de correction.

Les versions CSV et Excel ne se synchronisent pas après modification.
`scripts/generer_demo.py` reconstruit volontairement le classeur depuis le CSV.
Conserver les futurs fichiers privés dans `data/local/`, ignoré par Git, et ne
pas remplacer ce jeu versionné par des données réelles.

## Exemple volontairement cassé — étape 2

`factures_invalides.xlsx` et `factures_invalides.csv` sont réservés à la
démonstration des erreurs. Les cellules concernées sont mises en évidence
dans Excel. Le fichier contient 12 lignes de factures : **1 valide, 11 invalides**,
pour **13 anomalies**.

| Ligne du tableau | Anomalie attendue |
| --- | --- |
| 2 | Valide ; doit rester utilisable malgré les autres lignes incorrectes. |
| 3 | Email sans arobase. |
| 4 | Montant HT négatif. |
| 5 | Échéance avant l'émission. |
| 6 | Statut inconnu. |
| 7 | Date impossible : 31 février. |
| 8 | Client manquant. |
| 9 | Facture payée sans date de paiement. |
| 10 | Niveau de relance hors de l'intervalle 0–3. |
| 11 | Trois anomalies : email, montant non numérique et TVA supérieure à 100. |
| 12 et 13 | Même identifiant : les deux lignes doivent être exclues. |

Commande : `.venv/Scripts/python.exe -m facturation verifier data/factures_invalides.xlsx`.
Le code de sortie attendu est `1`, accompagné d'un bilan lisible sans trace technique.
Aucun fichier source n'est modifié.

La lecture accepte aussi les montants à virgule et les dates françaises
`JJ/MM/AAAA`. Les exemples valides restent écrits avec le point décimal et
les dates ISO pour faciliter leur lecture dans Git.

## Champs PDF ajoutés à l'étape 3

Les 13 colonnes initiales restent requises pour la validation. Les exemples
incluent aussi les quatre colonnes ci-dessous ; les autres colonnes supplémentaires
restent ignorées par le programme.

| Colonne | Convention |
| --- | --- |
| `date_prestation` | Date réelle de réalisation. Dans le jeu fictif, elle a été choisie égale à la date d'émission. |
| `client_siren` | Neuf chiffres stockés comme texte pour conserver les zéros initiaux. `000000000` est un marqueur fictif invalide. |
| `client_tva` | Identifiant français lorsque nécessaire. `FR00000000000` est fictif. |
| `motif_tva_zero` | Motif à afficher si la TVA est nulle ; le motif de DEMO-014 est explicitement pédagogique et fictif. |

La lecture accepte les anciens fichiers sans ces colonnes. La commande de
génération demande la date de prestation et le SIREN client, ainsi qu'un motif
explicite pour une TVA nulle. Un champ facultatif renseigné est validé :
date cohérente, SIREN à neuf chiffres et format français de TVA.
