# Modèle de facture PDF

`modele.json` définit la marque, les trois couleurs et les mentions de règlement.
La composition ReportLab est dans `src/facturation/pdf.py` : bandeau de démonstration,
dates, émetteur et client, prestation, totaux et conditions de paiement.

Le modèle utilise une prestation par facture, une quantité de 1, les prix en EUR,
une activité B2B de démonstration et aucune remise ni acompte.
Les conditions juridiques doivent être adaptées au contexte avant tout usage réel.

Le monogramme FF est dessiné en vectoriel. Un logo PNG/JPEG peut être configuré
dans `.env` avec `ISSUER_LOGO_PATH`. Les polices Vera embarquées viennent de ReportLab.

Le numéro et les dates affichés proviennent de la facture et du registre.
Les PDF sont reproductibles à données identiques, ce qui permet la reprise
après une interruption entre publication et enregistrement du numéro.

Sources vérifiées le 6 décembre 2026 :

- [Mentions sur les factures](https://www.service-public.gouv.fr/entreprendre/vosdroits/F31808)
- [Délais, pénalités et recouvrement](https://entreprendre.service-public.gouv.fr/vosdroits/F23211)
- [Facturation électronique](https://www.impots.gouv.fr/professionnel/je-decouvre-la-facturation-electronique)
