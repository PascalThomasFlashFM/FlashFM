# Projet « Contacts associations et e-mailings »

Fichiers de contacts des associations (agenda Bons Plans Sorties et partenariats) pour les envois
Mailjet, et textes des campagnes.

> Ce projet est distinct de la refonte du site (voir `../site-agenda/`). Il ne modifie jamais le site :
> il lit seulement ses données.

## Les deux fichiers

| Fichier | Contenu | Usage |
|---|---|---|
| `flashfm-agenda-mailjet-<date>.csv` | Contacts Bons Plans : agenda seul + agenda et partenariat | Mail hausse des tarifs 2027, communications Bons Plans |
| `flashfm-partenaires-mailjet-<date>.csv` | Contacts partenariat : partenariat seul + agenda et partenariat | Communications partenaires (aucun envoi prévu pour l'instant) |

Les contacts « agenda et partenariat » figurent dans les deux fichiers (colonnes `aussi_partenaire` /
`aussi_agenda`).

Colonnes : `email`, `prenom`, `nom`, `association`, `premiere_demande`, `derniere_demande`, puis la
colonne croisée. Encodage UTF-8, séparateur virgule.

Situation au 2 décembre 2026 : 359 contacts agenda, 18 contacts partenaires.

## Sources et règles

- **FluentCRM** (liste « Agenda ») : alimenté par le formulaire de demande Bons Plans.
- **Formulaires du site** : 3 (demande Bons Plans), 4 (paiement Bons Plans), 5 (demande de partenariat),
  6 (paiement partenariat). Les demandeurs de partenariat ne sont presque jamais dans FluentCRM :
  c'est pourquoi l'export lit aussi les formulaires.
- Une ligne par adresse e-mail. Le nom d'association retenu est celui de la demande la plus récente.
- Exclus automatiquement : contacts désabonnés ou en erreur dans FluentCRM, commandes de test
  (« TEST - … »), entrées à la corbeille.
- Le téléphone n'est pas exporté (inutile pour un e-mailing, minimisation des données).

## Mettre à jour les fichiers

Demander à Claude : « mets à jour les fichiers CSV des contacts associations ». Il lance :

```bash
./outils/mettre-a-jour.sh <dossier_de_sortie> [AAAA-MM-JJ]
```

- Sans date : les deux fichiers complets.
- Avec une date : en plus, deux fichiers « nouveaux depuis » cette date (première demande à partir de
  la date), pratiques pour un import complémentaire dans Mailjet.
- Le dossier de sortie ne doit **jamais** être dans ce dépôt Git (données personnelles). Le fichier
  `.gitignore` bloque de toute façon les `*.csv`.

Prérequis : Novamira CLI installé et connecté à agenda.flashfm.fr (voir `../site-agenda/README.md`,
section « Se connecter au site »).

## Import dans Mailjet

1. Contacts → Listes de contacts → la liste concernée → Importer un fichier CSV.
2. Vérifier que la colonne `email` est reconnue ; accepter la création des autres colonnes comme
   propriétés de contact.
3. Réimporter le fichier complet met à jour les contacts existants (l'e-mail sert de clé).
   Mailjet conserve en principe le statut « désabonné » d'un contact déjà désabonné (à vérifier dans
   l'écran d'import).
4. Contrôle : le nombre de contacts importés doit correspondre au total affiché par l'outil.

Les désabonnements faits dans Mailjet ne remontent pas dans FluentCRM. Avant un envoi depuis un autre
outil, exporter la liste des désabonnés Mailjet.

## Campagne en cours : hausse des tarifs au 1er janvier 2027

Texte validé dans `mail-hausse-tarifs-2027.md`. Fichier à utiliser : agenda (pas le fichier
partenaires : les tarifs partenaires ne changent pas pour l'instant).

## Confidentialité

- Les fichiers CSV contiennent des données personnelles : ne pas les partager, ne pas les déposer
  dans ce dépôt, les supprimer une fois l'import Mailjet fait.
- La politique de confidentialité du site agenda.flashfm.fr est encore en brouillon (à publier).
