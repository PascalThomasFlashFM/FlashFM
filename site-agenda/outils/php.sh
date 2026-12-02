#!/bin/sh
# Usage : ATT=<0-10> SUM="résumé en une phrase" ./php.sh fichier.php
# Exécute le code PHP sur agenda.flashfm.fr via Novamira et affiche le résultat JSON.
export NODE_USE_ENV_PROXY=1
python3 -c "
import json,sys,os
print(json.dumps({'code':open(sys.argv[1]).read(),'novamira_review':{'attention':int(os.environ.get('ATT','0')),'summary':os.environ.get('SUM','Lecture seule')}}))
" "$1" > "$1.json"
novamira --site agenda.flashfm.fr run novamira/execute-php --input "@$1.json" --yes --json 2>/dev/null
