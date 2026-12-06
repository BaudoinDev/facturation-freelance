# Exemple PDF de démonstration

[Ouvrir facture-demo.pdf](facture-demo.pdf)

Document généré à partir de DEMO-001 dans `data/factures_demo.xlsx`,
avec la configuration fictive du projet. Toutes les identités, adresses,
SIREN et identifiants de TVA sont fictifs. Aucun paiement ni email réel.

- Numéro : FAC-2026-0001.
- Émission et prestation : 5 décembre 2026.
- Échéance : 4 janvier 2027.
- HT : 800,00 EUR ; TVA : 160,00 EUR ; TTC : 960,00 EUR.
- Rendu : une page A4, contrôlée visuellement après conversion en PNG.

Cet exemple statique est volontairement versionné pour permettre sa consultation
sur GitHub. Les PDF de travail et leur registre restent dans `runtime/`, ignoré par Git.

## Email SMTP local

[Lire le message](email-demo.txt) ou [ouvrir l'email avec son PDF](email-demo.eml).

Message reçu le 6 décembre 2026 par la boîte SMTP locale. Le PDF joint
est identique à facture-demo.pdf. Un second lancement n'a créé aucun email
supplémentaire. Les adresses et identités sont fictives. Aucun envoi distant
n'a été effectué.
