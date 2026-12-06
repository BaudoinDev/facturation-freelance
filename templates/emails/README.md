# Modèles de l'email de facture

`facture_sujet.txt` contient une seule ligne. `facture_message.txt` est le texte
personnalisé en UTF-8. La substitution utilise `string.Template` :

- `$numero`, `$client`, `$designation`
- `$montant_ht`, `$montant_tva`, `$montant_ttc`
- `$date_echeance`, `$emetteur`, `$email_emetteur`

Le sujet porte le préfixe TEST et le message précise qu'aucun paiement n'est demandé.
Les modèles ne contiennent aucun identifiant SMTP. Les adresses de transport
viennent uniquement de la configuration locale.

Le PDF est ajouté comme pièce jointe MIME `application/pdf`, avec un nom lié au
numéro de facture. Son empreinte est contrôlée avant la composition.
Le Message-ID est stable pour une même facture, un même PDF et une même boîte
de test. Le registre SQLite assure le blocage des doublons.
