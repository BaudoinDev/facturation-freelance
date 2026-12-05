# Jeu de données fictives

`factures_demo.csv` contient dix factures fictives. Aucune identité, adresse ou
coordonnée ne désigne une entreprise réelle. Les domaines `.test` sont réservés
aux essais : ils ne serviront pas au futur test d'envoi réel.

## Format retenu

- Une ligne par facture et une prestation par facture pour cette première version.
- Encodage UTF-8 ; séparateur `;` ; décimales avec un point, sans séparateur de milliers.
- Dates au format `AAAA-MM-JJ`. Une cellule vide représente une valeur absente.
- Montants en euros. `taux_tva=20` signifie 20 %, et non `0.20`.
- Paiement intégral uniquement ; paiements partiels et avoirs hors de cette version.

Dans Excel, utiliser **Données > À partir d'un fichier texte/CSV**, sélectionner
UTF-8 et le séparateur point-virgule. L'import applicatif CSV et Excel sera réalisé
à l'étape 2 ; aucun fichier `.xlsx` n'est encore fourni.

## Colonnes

| Colonne | Sens et convention |
| --- | --- |
| `id_facture` | Identifiant source unique et stable, à conserver même si la ligne change de place. Distinct du futur numéro légal `FAC-2026-0001`. |
| `client` | Nom du client fictif. |
| `email` | Adresse fictive en `.test`. |
| `adresse` | Adresse de facturation fictive. |
| `designation` | Description de la prestation facturée. |
| `montant_ht` | Montant hors taxes positif, avec deux décimales au maximum. |
| `taux_tva` | Pourcentage de TVA exprimé en points. |
| `date_emission` | Date d'émission de la facture. |
| `date_echeance` | Date limite de règlement. |
| `statut` | `à_envoyer`, `envoyée`, `payée` ou `en_retard`. |
| `date_derniere_relance` | Vide si aucune relance n'a été envoyée. |
| `niveau_relance` | `0` sans relance, puis `1`, `2` ou `3`. |
| `date_paiement` | Obligatoire pour une facture payée, vide sinon. |

Les trois colonnes ajoutées au besoin initial sont `id_facture`, `designation`
et `date_paiement`. Elles permettent respectivement le suivi sans doublon, la
description de la prestation et le calcul du délai de paiement.

## Scénarios au 5 décembre 2026

Cette date fixe rendra la démonstration reproductible. Le futur mode normal
utilisera la date courante en France ; le jeu ci-dessous reste un instantané.
Les résultats attendus seront testés à l'étape 5.

| Identifiant | Situation | Action attendue pour les relances |
| --- | --- | --- |
| DEMO-001 | À envoyer | Aucune : pas encore envoyée. |
| DEMO-002 | Envoyée, pas encore échue | Aucune. |
| DEMO-003 | Payée à temps | Aucune. |
| DEMO-004 | Retard de 3 jours, niveau 0 | Relance de niveau 1. |
| DEMO-005 | Retard de 15 jours, niveau 1 | Relance de niveau 2. |
| DEMO-006 | Retard de 30 jours, niveau 2 | Relance de niveau 3. |
| DEMO-007 | Déjà relancée aujourd'hui | Aucune nouvelle relance ce jour. |
| DEMO-008 | Payée après deux relances | Aucune : paiement prioritaire. |
| DEMO-009 | Niveau 3 déjà envoyé | Aucune quatrième relance. |
| DEMO-010 | Retard de 2 jours | Aucune avant J+3. |

Conserver les futurs fichiers privés dans `data/local/`, ignoré par Git.
Ne pas remplacer ce jeu versionné par des données réelles.
