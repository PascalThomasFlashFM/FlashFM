#!/bin/sh
# Régénère les fichiers CSV Mailjet (agenda et partenaires) depuis agenda.flashfm.fr.
# Usage : ./mettre-a-jour.sh <dossier_sortie> [AAAA-MM-JJ]
#   dossier_sortie : où écrire les CSV (jamais dans le dépôt Git : données personnelles)
#   date facultative : produit aussi les fichiers des nouveaux contacts depuis cette date
# Prérequis : Novamira CLI installé et connecté au site (voir ../README.md).
set -eu
ICI=$(cd "$(dirname "$0")" && pwd)
SORTIE=${1:?Indiquer le dossier de sortie}
mkdir -p "$SORTIE"
export NODE_USE_ENV_PROXY=1
python3 -c "
import json,sys
print(json.dumps({'code':open(sys.argv[1]).read(),'novamira_review':{'attention':0,'summary':'Lecture des contacts associations pour les fichiers Mailjet'}}))
" "$ICI/export_contacts.php" > "$SORTIE/.requete.json"
novamira --site agenda.flashfm.fr run novamira/execute-php --input "@$SORTIE/.requete.json" --yes --json 2>/dev/null > "$SORTIE/.export.json"
rm -f "$SORTIE/.requete.json"
if [ -n "${2:-}" ]; then
  python3 -I "$ICI/build_csv.py" "$SORTIE/.export.json" "$SORTIE" --depuis "$2"
else
  python3 -I "$ICI/build_csv.py" "$SORTIE/.export.json" "$SORTIE"
fi
rm -f "$SORTIE/.export.json"
