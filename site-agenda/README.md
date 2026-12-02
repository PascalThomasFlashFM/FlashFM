# Projet « Site agenda.flashfm.fr »

Site WordPress (thème Kadence, Gutenberg + Kadence Blocks, Fluent Forms Pro + Stripe, Fluent PDF,
FluentCRM, FluentSMTP) qui vend les Bons Plans Sorties, les partenariats et le guide de la
communication pour les associations.

> Ce projet est distinct des fichiers de contacts et des e-mailings (voir `../contacts-associations/`).

## Pages

| ID | Page | Adresse | Formulaire |
|---|---|---|---|
| 11 | Annoncez votre manifestation sur Flash FM (Bons Plans Sorties, page d'accueil) | `/` | 3 (demande) |
| 40 | Formulaire de règlement (paiement Bons Plans, exclue de Google et du menu) | `/formulaire-de-reglement/` | 4 (paiement) |
| 45 | Devenez partenaire de Flash FM | `/formulaire-partenariat-flash-fm/` | 5 (demande) |
| 47 | Règlement partenariat (exclue de Google et du menu) | `/formulaire-de-reglement-partenariat/` | 6 (paiement) |
| 86 | Règlement communication digitale (inutilisée, exclue) | | 7 |
| 137 | Le guide de la communication pour les associations | `/guide-communication-associations/` | 8 (achat) |

Menu « Menu principal » (ordinateur et mobile) : Bons Plans Sorties · Partenariats · Guide associations.

## Modules de code (dossier `modules-wordpress/`)

Installés sur le site dans `wp-content/novamira-sandbox/` (chargés par Novamira : **ne pas désinstaller
Novamira**, sinon ces fonctions s'arrêtent). Copie de référence dans ce dépôt.

| Fichier | Rôle |
|---|---|
| `flashfm-agenda.php` | Pages de règlement hors menu, hors Google et hors sitemap ; lecteurs audio sans téléchargement ; intitulé « FACTURE N° » des PDF Fluent PDF |
| `flashfm-payment-link.php` | Liens de paiement signés `?ref=<id>-<signature>` (agenda 3→4, partenariat 5→6) : préremplissage, verrouillage, contrôle serveur du montant et de la TVA, anti-double paiement ; code e-mail `{flashfm_payment_link}` |
| `flashfm-tarifs-2027.php` | Bascule automatique des tarifs Bons Plans le 01/01/2027 0 h (Paris) ; tarif selon la **date de la demande** ; compte rendu envoyé à agenda@ |
| `flashfm-guide.php` | Vente du guide : PDF hors dossier public (`/home/flashfm/flashfm-private/`), lien de téléchargement signé `{flashfm_guide_link}`, envoyé seulement si la commande est payée |
| `flashfm-pennylane.php` | Réglages > Flash FM Pennylane : clé d'accès (stockée sur le serveur, jamais affichée) et test de connexion |
| `flashfm-pennylane-factures.php` | Factures Pennylane automatiques à partir du 01/01/2027 : client retrouvé (rapprochement tolérant aux fautes) ou créé, facture définitive, PDF joint à l'e-mail client, e-mails internes sans PDF, alertes à agenda@ |

## Règles de travail (à respecter dans toute nouvelle session)

1. **Ne jamais régénérer une page entière** : Pascal modifie les pages dans WordPress. Toujours partir
   du contenu **en ligne** :
   - changement de texte : remplacement ciblé de la phrase, après vérification qu'elle n'apparaît
     qu'une fois ;
   - ajout de bloc : générer le bloc sur une page brouillon temporaire (file Gutenberg de Novamira),
     puis l'insérer dans la page en ligne et vérifier que le reste est identique caractère pour
     caractère ; supprimer la page temporaire.
2. Avant toute modification d'une page : vérifier qu'aucune sauvegarde automatique plus récente
   (modification en cours dans l'éditeur) n'existe. Sinon, demander à Pascal.
3. Ne pas créer de témoignages, de chiffres ou de valeurs de référence non fournis par Flash FM.
4. Données de test : client « TEST - Association exemple », toujours supprimées après usage.
   Une facture Pennylane définitive ne se supprime pas : tests uniquement en brouillon.
5. Les espaces insécables peuvent être écrits `&nbsp;` ou en caractère : toute recherche de texte doit
   accepter les deux.
6. Chaque action Novamira demande un niveau d'attention (0 à 10) et un résumé (voir `outils/php.sh`).

## Se connecter au site (nouvelle session cloud)

```bash
curl -fsSL https://raw.githubusercontent.com/use-novamira/novamira-cli/main/install.sh | env NOVAMIRA_AGENT='claude-code' sh
```

```bash
NODE_USE_ENV_PROXY=1 novamira auth login 'https://agenda.flashfm.fr/' --device
```

Pascal valide le code affiché sur https://agenda.flashfm.fr/wp-admin/admin.php?page=novamira-oauth-device.
Toutes les commandes Novamira s'exécutent avec `NODE_USE_ENV_PROXY=1` (proxy de l'environnement).
Pour les blocs Gutenberg, `outils/finalizer.js` ouvre la page « Block Editor Queue » dans un navigateur
sans tête à partir d'un lien d'accès administrateur temporaire (`novamira/create-admin-access-link`).

Hôtes autorisés dans l'environnement cloud « Pascal » : agenda.flashfm.fr, flashfm.fr,
www.flashfm.fr, lepetitparadis.eu, pennylane.readme.io (documentation API Pennylane).

## Charte graphique

Design Novamira actif « Flash FM Studio » : fond #EDF2F7, texte #1A202C, action #9A2BB0, violet profond
#3D2152, violet logo #643D81, jaune Flash #EBB512 (grands chiffres sur fond sombre), police système,
rayon 8 px. Photos réelles du studio uniquement.

## Tarifs et règles commerciales

- Bons Plans 2026 : 40 / 150 / 290 € TTC par département ; 2027 : 50 / 180 / 340 €. Option réseaux
  sociaux : 59 € TTC (une fois, 1re manifestation pour les abonnements).
- Bons Plans : associations, comités des fêtes et mairies. Partenariats : associations uniquement
  (Partenaire 250 € TTC, Premium 500 € TTC).
- Audience : 65 000 auditeurs/semaine (Médiamétrie EAR Local, septembre 2024-juin 2026, habitudes
  d'écoute, 13 ans et plus, lundi-vendredi). Formule validée : « 1ère radio régionale indépendante en
  Limousin ». DAB+ : Haute-Vienne et Corrèze.
- Guide : 39 € TTC (32,50 € HT + TVA 20 %).

## Pennylane

- Société PROXIMEDIA (22199228). Produits utilisés : Bons plans 1 semaine 7487919, 6 mois 103048925184,
  1 an 121228128256 ; tarifs 2027 : 122232000512 / 122232004608 / 122232012800 ; Visibilité digitale
  79102656512 ; Partenariat 9751746 ; Partenariat Premium 85081649152 ; Guide 122231996416.
  Modèle de facture 158871, compte de vente commun.
- Mise en service des factures automatiques : 01/01/2027. Jusqu'au 31/12, Pascal importe à la main les
  factures AG/PA/GU ; **à partir du 01/01, plus aucun import manuel**.

## En attente (au 2 décembre 2026)

- Supprimer à la main dans Pennylane le client « TEST - Association exemple ».
- Accord des comptables (e-mail prêt dans `modeles-emails.md`).
- En janvier : premier achat réel (guide 39 €) puis remboursement, pour valider une vraie facture.
- Page de téléchargement gratuit du guide pour le mail Mailjet (à créer).
- Politique de confidentialité du site : en brouillon, à publier et relier aux formulaires.
- Témoignages d'associations : à publier une fois validés par elles.

## Sauvegardes sur le site

Avant chaque changement important, l'ancienne valeur est conservée dans une option WordPress
(`flashfm_backup_*`) ou dans l'historique des révisions des pages. Sauvegarde complète :
UpdraftPlus.
