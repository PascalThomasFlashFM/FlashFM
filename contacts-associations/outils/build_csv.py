"""Construit les fichiers CSV Mailjet à partir de l'export JSON de export_contacts.php.

Usage :
    python3 -I build_csv.py export.json dossier_sortie [--depuis AAAA-MM-JJ]

Produit dans dossier_sortie :
    flashfm-agenda-mailjet-<date>.csv        contacts Bons Plans (agenda seul + agenda et partenariat)
    flashfm-partenaires-mailjet-<date>.csv   contacts partenariat (partenariat seul + agenda et partenariat)
    et, avec --depuis, les mêmes fichiers limités aux contacts apparus depuis cette date
    (première demande à partir de la date indiquée), pour un import complémentaire.

Les contacts désabonnés ou en erreur dans FluentCRM (crm_statut unsubscribed, bounced,
complained, spammed) sont exclus et comptés à part.
"""
import csv
import datetime
import json
import os
import sys

EXCLUS = {"unsubscribed", "bounced", "complained", "spammed"}
COLONNES = ["email", "prenom", "nom", "association", "premiere_demande", "derniere_demande"]


def charger(chemin):
    data = json.load(open(chemin, encoding="utf-8"))
    # Accepte la réponse brute de Novamira ou la liste seule.
    if isinstance(data, dict):
        data = data.get("data", data)
        data = data.get("return_value", data)
    return data


def ecrire(chemin, lignes, colonne_croisee):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLONNES + [colonne_croisee])
        for r in lignes:
            w.writerow([r["email"], r["prenom"], r["nom"], r["association"], r["premiere"], r["derniere"],
                        "oui" if r["types"] == "agenda+partenariat" else "non"])


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    rows = charger(sys.argv[1])
    sortie = sys.argv[2]
    depuis = sys.argv[sys.argv.index("--depuis") + 1] if "--depuis" in sys.argv else None
    os.makedirs(sortie, exist_ok=True)
    jour = datetime.date.today().isoformat()

    exclus = [r for r in rows if r.get("crm_statut") in EXCLUS]
    actifs = [r for r in rows if r.get("crm_statut") not in EXCLUS]
    actifs.sort(key=lambda r: r["derniere"] or "0000", reverse=True)

    listes = {
        "agenda": ([r for r in actifs if "agenda" in r["types"]], "aussi_partenaire"),
        "partenaires": ([r for r in actifs if "partenariat" in r["types"]], "aussi_agenda"),
    }
    for nom, (lignes, croise) in listes.items():
        chemin = os.path.join(sortie, f"flashfm-{nom}-mailjet-{jour}.csv")
        ecrire(chemin, lignes, croise)
        print(f"{chemin} : {len(lignes)} contacts")
        if depuis:
            nouveaux = [r for r in lignes if (r["premiere"] or "") >= depuis]
            chemin_n = os.path.join(sortie, f"flashfm-{nom}-nouveaux-depuis-{depuis}.csv")
            ecrire(chemin_n, nouveaux, croise)
            print(f"{chemin_n} : {len(nouveaux)} nouveaux contacts")
    print(f"Exclus (désabonnés ou en erreur dans FluentCRM) : {len(exclus)}")


if __name__ == "__main__":
    main()
