# Modèles d'e-mails (envoyés à la main)

## 1. Réponse à une association qui nous écrit avant toute demande

Pas de prix dans ce mail (volontaire) ; rien ne doit laisser croire que c'est gratuit.

**Objet :** Votre manifestation sur Flash FM

Bonjour [Prénom],

Merci de nous avoir contactés pour faire connaître votre manifestation : nous serons ravis de vous aider
à lui donner de la voix !

Flash FM est la 1ère radio régionale indépendante en Limousin, avec 65 000 auditeurs chaque semaine*.
Associations, comités des fêtes, clubs sportifs et mairies nous font confiance pour annoncer leurs
événements dans notre rubrique **Les Bons Plans Sorties** : chaque manifestation y est présentée à
l'antenne par Lorina, au moins 2 fois par jour pendant 7 jours.

Pour nous présenter la vôtre, rendez-vous sur notre page : vous pourrez y écouter quelques exemples,
puis remplir le formulaire en quelques minutes.
👉 https://agenda.flashfm.fr/

Nous vous répondons sous 24 h.

Un conseil : envoyez votre demande au moins 15 jours avant la date de votre manifestation, car les places
à l'antenne sont limitées chaque semaine.

Au plaisir d'entendre bientôt votre événement sur Flash FM !

[Signature]

P.-S. Vous organisez un concert, un festival ou un gala, et souhaitez une véritable campagne radio ?
Découvrez plutôt nos formules Partenaires, réservées aux associations :
https://agenda.flashfm.fr/formulaire-partenariat-flash-fm/

*Médiamétrie EAR Local, septembre 2024-juin 2026, habitudes d'écoute, 13 ans et plus, du lundi au vendredi.

## 2. Validation d'une demande (envoi du lien de paiement)

Toujours coller le **lien de paiement personnalisé** de l'encadré « Lien de paiement à envoyer » de
l'e-mail interne de la demande (jamais le lien général de la page de règlement).

**Objet :** Votre manifestation est retenue : il ne reste plus qu'à régler

Bonjour [Prénom],

Bonne nouvelle : nous avons une place disponible pour diffuser **[nom de la manifestation]** dans
Les Bons Plans Sorties !

Pour confirmer votre réservation, il vous suffit de régler en ligne sur votre page personnelle. Le
récapitulatif de votre demande y est déjà rempli :
👉 [lien de paiement personnalisé]

Le règlement se fait par carte bancaire, sur une page sécurisée. Vous recevez immédiatement par e-mail
la facture au nom de votre association.

**Votre association n'a pas de carte bancaire ?** Vous pouvez régler avec votre carte personnelle : la
facture, établie au nom de l'association, permettra à votre trésorier de vous rembourser.

La diffusion est confirmée dès réception du règlement. [Merci de régler sous 48 h : passé ce délai, nous
ne pourrons plus vous garantir cette place.]

Merci de votre confiance, et à bientôt sur Flash FM !

[Signature]

## 3. Demande d'accord aux comptables (facturation Pennylane au 1er janvier 2027)

**Objet :** Flash FM – Facturation automatique des paiements en ligne via Pennylane au 1er janvier 2027 :
votre accord

Bonjour [Madame / Monsieur Nom 1], bonjour [Madame / Monsieur Nom 2],

Nous allons automatiser la facturation des paiements en ligne du site agenda.flashfm.fr (Bons Plans
Sorties, partenariats, et désormais vente d'un guide PDF). Avant la mise en service, prévue le
**1er janvier 2027**, je souhaiterais obtenir votre accord.

**Fonctionnement actuel**
À chaque paiement par carte (Stripe), le site génère une facture PDF numérotée AG-xxx (PA-xxx pour les
partenariats, GU-xxx pour le guide). Elle est envoyée sur agenda@flashfm.fr, puis importée manuellement
dans Pennylane, où elle apparaît sous « Facture Clients - Stripe - AG-xxx ».

**À partir du 1er janvier 2027**
À chaque paiement confirmé, le site créera automatiquement la facture dans Pennylane, par
l'intermédiaire de l'API officielle :
- Numérotation : facture définitive dans notre série officielle FA, avec notre modèle de facture habituel.
- Date : la date de facture est celle du paiement, l'échéance est identique. La facture porte la mention
  « Facture réglée par carte bancaire le … ».
- Produits : ceux de notre catalogue Pennylane, tous rattachés au même compte de vente que nos produits
  actuels. J'ai ajouté le produit « Guide » et les tarifs 2027.
- TVA : 20 %, type de vente « Prestations de services ».
- Client : l'association est retrouvée dans Pennylane (y compris en cas de faute de frappe) ou créée
  comme client « société ».
- Envoi : la facture est transmise au client en pièce jointe de l'e-mail de confirmation.
- Contrôles : si le total facturé diffère du montant encaissé, la facture reste en brouillon et nous
  sommes alertés. Un même paiement ne peut pas être facturé deux fois.

Nous cesserons tout import manuel dans Pennylane à compter du 1er janvier, afin d'éviter les doublons.
Des tests en brouillon ont été réalisés avec succès (montants exacts au centime, brouillons supprimés).

**Tarifs 2027**
Les Bons Plans passent à 50 / 180 / 340 € TTC (au lieu de 40 / 150 / 290 €). Le tarif dépend de la date
de la demande : une demande effectuée en décembre 2026 et réglée en janvier 2027 sera facturée à
l'ancien tarif, avec une date de facture en janvier.

**Anomalie sur les factures AG déjà importées**
Les factures AG importées dans Pennylane ont été datées de la date de la manifestation et non de la date
de paiement (l'import a lu la ligne « Date : » du document). Exemples : AG-495 payé le 21/10/2026, daté
du 13/12/2026 ; AG-500 payé le 23/10/2026, daté du 29/11/2026 ; AG-498 payé le 21/10/2026, daté du
28/11/2026 ; AG-489 payé le 15/10/2026, daté du 15/11/2026. Ces recettes sont donc enregistrées avec un
à deux mois de retard, ce qui peut décaler la période de TVA.

**Mes questions**
1. Êtes-vous d'accord avec ce fonctionnement et avec une mise en service au 1er janvier 2027 ?
2. Comment souhaitez-vous corriger les dates des factures AG déjà importées ?
3. Le guide est un livre numérique (PDF de 50 pages), facturé avec une TVA à 20 %. Pourrait-il relever du
   taux de 5,5 % applicable aux livres numériques ?
4. Pour les remboursements, qui restent rares, je prévois d'établir l'avoir manuellement dans Pennylane.
   Cela vous convient-il ?
5. Le produit « Partenariat Premium » a un prix HT de 416,67 €, soit 500,004 € TTC (la facture affiche
   bien 500,00 €). Faut-il le corriger à 416,666667 € ?
6. Voyez-vous une incidence avec la facturation électronique obligatoire, sachant que nos clients sont
   essentiellement des associations ?

Je reste à votre disposition pour en échanger si vous le souhaitez.

Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.

Pascal [Nom]
Gérant – SARL Proximedia (Flash FM)
05 55 31 00 00

## Signature validée (fréquences)

*FLASH FM 1ʳᵉ radio régionale indépendante en Limousin*
Limoges : 89.9 - Saint-Junien : 98.4 – Brive : 99.9 - Uzerche : 99.9 - Guéret : 97.7 – Montmorillon : 95
DAB + : Haute-Vienne – Corrèze
Et sur notre application Flash FM France
