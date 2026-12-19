#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flash FM – Gestionnaire de Jeux Concours
Tirage au sort avec vérification d'éligibilité, export Google Sheets,
envoi d'emails personnalisés.
Nécessite : pip install gspread google-auth
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, simpledialog
import json, os, csv, io, re, random, smtplib, threading, unicodedata, shutil, time, subprocess
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import quote

try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSPREAD_OK = True
except ImportError:
    GSPREAD_OK = False

# ─── Chemins ──────────────────────────────────────────────
BASE_DIR              = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_PATH        = os.path.join(BASE_DIR, "flashfm_templates.json")
CLUBS_PATH            = os.path.join(BASE_DIR, "flashfm_clubs.json")
CLUB_CONTACTS_PATH    = os.path.join(BASE_DIR, "flashfm_club_contacts.json")
SPECTACLE_CONFIG_PATH = os.path.join(BASE_DIR, "flashfm_spectacle.json")
EVENTS_PATH           = os.path.join(BASE_DIR, "flashfm_events.json")

# ─── SMTP OVH ─────────────────────────────────────────────
SMTP_SERVER    = "ssl0.ovh.net"
SMTP_PORT      = 465
FROM_ADDR      = "pascal@flashfm.fr"
FROM_NAME      = "Pascal Thomas Flash FM"
SMTP_LOGIN     = "pascal@flashfm.fr"
SMTP_PASSWORD  = "anton07"
TEST_EMAIL     = "pascal@flashfm.fr"
SPREADSHEET_ID = "1pAoPThNMkDNh7zUMTEAJiltKaLAMioNAMCT1-ELqQnU"

# ─── Couleurs ─────────────────────────────────────────────
C_RED   = "#C0392B"
C_DARK  = "#2C3E50"
C_WHITE = "#FFFFFF"
C_LIGHT = "#F0F2F5"
C_GREEN = "#27AE60"
C_BLUE  = "#2980B9"
C_GRAY  = "#95A5A6"
C_LGRAY = "#BDC3C7"

# ─── Regex CSV ────────────────────────────────────────────
EMAIL_RE = re.compile(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', re.IGNORECASE)
PHONE_RE = re.compile(
    r'(?:(?:\+33|0033)?[\s.-]?[67]\d[\s.-]?\d{2}[\s.-]?\d{2}[\s.-]?\d{2}[\s.-]?\d{2}'
    r'|0[1-9](?:[\s./]?\d{2}){4})'
)


# ══════════════════════════════════════════════════════════
#  Utilitaires
# ══════════════════════════════════════════════════════════

def normalize(s):
    """Minuscules, sans accents, espaces normalisés."""
    s = s.lower().strip()
    return ' '.join(
        ''.join(c for c in unicodedata.normalize('NFD', w)
                if unicodedata.category(c) != 'Mn')
        for w in s.split()
    )


def format_phone(phone):
    """Formate un numéro 10 chiffres en XX XX XX XX XX."""
    digits = re.sub(r'\D', '', phone)
    if len(digits) == 10:
        return ' '.join(digits[i:i+2] for i in range(0, 10, 2))
    return phone


def normalize_phone(phone):
    """Retourne uniquement les chiffres du numéro pour comparaison."""
    if not phone:
        return ""
    return re.sub(r'\D', '', str(phone))


def to_international_phone(phone):
    """Converts French phone number to +33 international format."""
    if not phone:
        return None
    digits = re.sub(r'\D', '', str(phone))
    if len(digits) == 10 and digits.startswith('0'):
        return '+33' + digits[1:]
    if len(digits) == 11 and digits.startswith('33'):
        return '+' + digits
    if len(digits) == 12 and digits.startswith('+33'):
        return digits
    return None


SMS_TEMPLATES_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'sms_templates.json')

DEFAULT_SMS_TEMPLATES = {
    "LH": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu LH / Nantes (match demain à 16h00) et nous vous avons adressé vos places par mail. Nous vous contactons par SMS car vous n'avez toujours pas validé la bonne réception de vos places. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception. Merci et bonne journée.",
    "Concerts": "Bonjour c'est Flash FM. Suite à votre participation à notre jeu cette semaine pour gagner vos places pour le concert de la Star Academy, vous avez été tiré au sort et vous avez gagné 2 places pour ce concert. Nous vous avons contacté par mail pour vous informer de la procédure d'accès au concert. Merci de vérifier votre boite mail et de nous confirmer en retour par mail de la bonne réception de ce mail. Merci d'avoir joué avec nous et bonne journée.",
    "Feytiat Basket 87": "Bonjour c'est Flash FM. Suite à votre participation à notre jeu cette semaine pour gagner vos places pour le match Feytiat Basket 87 / USO Mondeville, vous avez été tiré au sort et vous avez gagné 2 places pour ce match. Nous vous avons adressé à l'instant vos places par mail. Merci de vérifier votre boite mail et de nous confirmer en retour par mail la bonne réception de vos places. Merci d'avoir joué avec nous et bonne journée.",
    "Panazol Feytiat Basket": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu Panazol Feytiat Basket / Basket Ossunois (match de ce soir à 20h00) et nous vous avons adressé vos places par mail. Nous vous contactons par SMS car vous n'avez toujours pas validé la bonne réception de vos places. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception. Merci et bonne journée.",
    "Entente Sportive Guéretoise": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu Entente Sportive Guéretoise / Gouzon (match de ce soir à 19h00) et nous vous avons informé par mail. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception.",
    "ROC ASSJ": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu Panthères de Feu (ROC ASSJ HB 87) / Bordes (match de ce soir à 20h15) et nous vous avons adressé vos places par mail. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception.",
    "AS Panazol": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu concernant le match de foot de l'AS Panazol / Les Sables Vendée Football de demain dimanche et nous vous avons informé par mail. Merci de vérifier votre boite mail et de nous confirmer en retour par mail la bonne réception de ce mail. Merci d'avoir joué avec nous et bonne journée.",
    "CA Brive": "Bonjour c'est Flash FM, vous avez été tiré au sort pour notre jeu concernant le match de rugby du CA Brive / Aurillac (match ce soir à 19h30) et nous vous avons adressé vos places par mail. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception. Félicitations, merci de votre fidélité à Flash FM et bon match !",
    "Futuroscope": "Bonjour c'est Flash FM, vous avez gagné 2 places pour le Futuroscope avec notre radio et nous vous avons adressé un mail avec vos places il y a plusieurs jours maintenant. Nous vous contactons par SMS car vous n'avez toujours pas validé la bonne réception de ce mail et de vos places. Merci de vérifier votre boite mail, éventuellement vos spams, et de nous confirmer par retour de mail la bonne réception.",
    "LABC": "Bonjour c'est Flash FM. Suite à votre participation à notre jeu cette semaine pour gagner vos places pour le match LABC / AS Saint Delphin, vous avez été tiré au sort et vous avez gagné 2 places pour ce match. Nous vous avons adressé à l'instant vos places par mail. Merci de vérifier votre boite mail et de nous confirmer en retour par mail la bonne réception de vos places. Merci d'avoir joué avec nous et bonne journée."
}


def load_sms_templates():
    if os.path.exists(SMS_TEMPLATES_FILE):
        try:
            with open(SMS_TEMPLATES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return dict(DEFAULT_SMS_TEMPLATES)


def save_sms_templates(templates):
    with open(SMS_TEMPLATES_FILE, 'w', encoding='utf-8') as f:
        json.dump(templates, f, ensure_ascii=False, indent=2)


# ─── Cache tirage (permet de recharger les gagnants après redémarrage) ────────

DRAW_CACHE_JEUX      = os.path.join(BASE_DIR, 'last_draw_jeux.json')
DRAW_CACHE_SPORTS    = os.path.join(BASE_DIR, 'last_draw_sports.json')
DRAW_CACHE_SPECTACLE = os.path.join(BASE_DIR, 'last_draw_spectacle.json')


def save_draw_cache(path, winners, winner_urls, nom_jeu):
    try:
        data = {
            "nom_jeu":     nom_jeu,
            "exported_at": datetime.now().isoformat(),
            "winners":     winners,
            "winner_urls": winner_urls or {},
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_draw_cache(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def parse_date(s):
    """Tente de parser une date en plusieurs formats ; retourne None si échec."""
    s = s.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d %m %Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


# ══════════════════════════════════════════════════════════
#  Parsing CSV
# ══════════════════════════════════════════════════════════

def parse_csv(filepath):
    """Parse un export CSV (format structuré ou ancien format MGS).
    Détecte automatiquement le format via les en-têtes et retourne la liste
    de participants uniques."""
    with open(filepath, encoding="utf-8-sig") as f:
        raw = f.read()
    reader = csv.reader(io.StringIO(raw), delimiter=';', quotechar='"')
    rows   = list(reader)
    if not rows:
        return []

    def _strip_excel(val):
        """Supprime le format Excel =\"valeur\" → valeur."""
        v = val.strip()
        if v.startswith('='):
            v = v[1:]
        if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
            v = v[1:-1]
        return v.strip()

    def _clean_phone(raw_phone):
        p = re.sub(r'[\s./\-]', '', _strip_excel(raw_phone))
        p = re.sub(r'^(\+33|0033)', '0', p)
        return p

    # Analyse du header pour détecter le format
    header_raw = rows[0]
    header = [re.sub(r'<[^>]+>', '', h).strip().lower() for h in header_raw]

    def _find_col(*keywords):
        for i, h in enumerate(header):
            if any(kw in h for kw in keywords):
                return i
        return None

    col_nom    = _find_col('nom')
    col_prenom = _find_col('prénom', 'prenom')
    col_email  = _find_col('email', 'e-mail', 'courriel')
    col_phone  = _find_col('téléphone', 'telephone', 'tél', 'tel', 'phone')
    col_ville  = _find_col('ville')
    col_cp     = _find_col('code postal', 'codepostal', 'cp', 'code_postal')
    col_coord  = _find_col('coordonnées', 'coordonnees')

    # Format structuré : colonnes séparées pour nom, email, téléphone
    use_structured = (col_email is not None and col_nom is not None)

    participants, seen = [], {}
    _unique_counter = [0]

    for row in rows[1:]:
        if not row or all(c.strip() == '' for c in row):
            continue

        if use_structured:
            def _get(col):
                if col is None or len(row) <= col:
                    return ""
                return _strip_excel(row[col])

            nom    = _get(col_nom).upper()
            prenom = _get(col_prenom).capitalize() if col_prenom is not None else ""
            email  = _get(col_email).lower()
            ville  = _get(col_ville).title() if col_ville is not None else ""
            phone  = _clean_phone(_get(col_phone)) if col_phone is not None else ""
            cp     = re.sub(r'\D', '', _get(col_cp))[:5] if col_cp is not None else ""

            if not nom:
                continue

        else:
            # Ancien format MGS : données dans la colonne "coordonnées" (col 7)
            ci = col_coord if col_coord is not None else 7
            if len(row) <= ci:
                continue
            coordonnees = row[ci].strip()
            phone_col   = row[6].strip() if len(row) > 6 else ""
            if not coordonnees:
                continue

            email_match = EMAIL_RE.search(coordonnees)
            email = email_match.group(0).lower() if email_match else ""

            phone_match = PHONE_RE.search(coordonnees)
            if phone_match:
                phone = _clean_phone(phone_match.group(0))
            elif phone_col:
                phone = _clean_phone(phone_col)
            else:
                phone = ""

            text = coordonnees
            if email_match:
                text = text.replace(email_match.group(0), '')
            if phone_match:
                text = text.replace(phone_match.group(0), '')
            cp_match = re.search(r'\b(\d{5})\b', text)
            cp = cp_match.group(1) if cp_match else ""
            text = re.sub(r'\b\d{5}\b', '', text)
            text = re.sub(r'\bet\b', '', text)
            text = re.sub(r'[,;]+', ' ', text)
            text = re.sub(r'\s+', ' ', text).strip(' .-')

            parts  = text.split()
            nom    = parts[0].upper()      if len(parts) >= 1 else "?"
            prenom = parts[1].capitalize() if len(parts) >= 2 else ""
            ville  = ' '.join(w.capitalize() for w in parts[2:] if len(w) > 1)

        # Clé de déduplication : même email ET même téléphone → doublon
        if email or phone:
            key = (phone, email)
        else:
            _unique_counter[0] += 1
            key = ('__unique__', _unique_counter[0])

        if key not in seen:
            seen[key] = True
            participants.append({
                'nom': nom, 'prenom': prenom,
                'ville': ville,
                'email': email, 'phone': phone,
                'cp': cp,
            })
    return participants


# ══════════════════════════════════════════════════════════
#  Filtre départements
# ══════════════════════════════════════════════════════════

DEPT_FILTER_DEFAULT = ["87", "19", "23", "86"]

def dept_of(cp):
    """Retourne le numéro de département (str) depuis un code postal à 5 chiffres."""
    cp = re.sub(r'\D', '', cp)
    if len(cp) >= 2:
        return cp[:2]
    return ""

def apply_dept_filter(participants, selected_depts):
    """Filtre les participants selon les départements sélectionnés.
    Si selected_depts est vide ou si aucun participant n'a de CP → retourne tous."""
    if not selected_depts:
        return participants
    has_cp = any(p.get('cp') for p in participants)
    if not has_cp:
        return participants
    return [p for p in participants if dept_of(p.get('cp', '')) in selected_depts]


# ══════════════════════════════════════════════════════════
#  Vérification d'éligibilité (Google Sheets)
# ══════════════════════════════════════════════════════════

def _sheets_client(creds_path):
    creds = Credentials.from_service_account_file(
        creds_path,
        scopes=["https://spreadsheets.google.com/feeds",
                "https://www.googleapis.com/auth/drive"]
    )
    gc = gspread.authorize(creds)
    return gc.open_by_key(SPREADSHEET_ID)


def _find_col(header_row, keywords):
    for i, h in enumerate(header_row):
        if any(kw in normalize(h) for kw in keywords):
            return i
    return None


def validate_and_register_winner(candidate, nom_jeu, sh, banned_rows,
                                  col_inserted, bypass_6months=False,
                                  dry_run=False):
    """
    Vérifie l'éligibilité ET (si dry_run=False) enregistre dans 'liste des gagnants'.
    Retourne (valide: bool, raison: str).

    col_inserted   : liste à un élément [bool] partagée entre les appels.
    bypass_6months : si True, la restriction 6 mois est ignorée.
    dry_run        : si True, vérifie seulement, sans écrire dans Google Sheets.
    Vérifie nom+prénom ET téléphone contre les bannis et l'historique.
    """
    nom        = normalize(candidate['nom'])
    prenom     = normalize(candidate['prenom'])
    phone_norm = normalize_phone(candidate.get('phone', ''))
    today      = datetime.now()

    # ── Vérification 1 : liste des bannis (nom/prénom ou téléphone) ───────
    for brow in banned_rows:
        row_text = normalize(' '.join(brow))
        if nom in row_text and prenom in row_text:
            return False, "Banni des jeux (nom/prénom)"
        if phone_norm:
            for cell in brow:
                if normalize_phone(cell) == phone_norm:
                    return False, "Banni des jeux (téléphone)"

    # ── Vérification 2 : lecture fraîche de l'historique ──────────────────
    ws       = sh.worksheet("liste des gagnants")
    all_vals = ws.get_all_values()

    header_row = all_vals[2] if len(all_vals) > 2 else []
    nom_col    = _find_col(header_row, ['nom'])
    prenom_col = _find_col(header_row, ['prenom', 'prénom'])
    phone_col  = _find_col(header_row, ['telephone', 'téléphone', 'tel'])
    if nom_col    is None: nom_col    = 0
    if prenom_col is None: prenom_col = 1
    if phone_col  is None: phone_col  = 4

    date_cols = [i for i in range(5, len(header_row)) if header_row[i].strip()]

    winner_row_1idx  = None
    phone_match_name = None   # nom/prénom trouvé via correspondance téléphone
    for i, row in enumerate(all_vals):
        if i < 3 or not any(c.strip() for c in row):
            continue
        n_val = row[nom_col].strip()    if nom_col    < len(row) else ""
        p_val = row[prenom_col].strip() if prenom_col < len(row) else ""
        if normalize(n_val) == nom and normalize(p_val) == prenom:
            winner_row_1idx = i + 1
            break
        # Correspondance par téléphone (nom/prénom différents → pseudonyme détecté)
        if phone_norm and phone_col < len(row):
            if normalize_phone(row[phone_col]) == phone_norm:
                winner_row_1idx  = i + 1
                phone_match_name = f"{n_val} {p_val}".strip()
                break

    six_months_ago = today - timedelta(days=183)

    if winner_row_1idx is None:
        # Nouveau gagnant
        first_empty = len(all_vals) + 1
        for i in range(3, len(all_vals)):
            if not any(c.strip() for c in all_vals[i]):
                first_empty = i + 1
                break
        if not dry_run:
            ws.update(
                values=[[candidate['nom'], candidate['prenom'],
                         candidate.get('ville', ''), candidate['email'],
                         format_phone(candidate['phone'])]],
                range_name=f"A{first_empty}:E{first_empty}"
            )
        winner_row_1idx = first_empty
        reason = "OK"
    else:
        # Gagnant connu : vérifier dates récentes
        row = all_vals[winner_row_1idx - 1]
        recent = []
        for i in date_cols:
            if i < len(row) and row[i].strip():
                d = parse_date(row[i])
                if d and d > six_months_ago:
                    recent.append(d)
        if recent and not bypass_6months:
            last = max(recent).strftime('%d/%m/%Y')
            suffix = (f" (connu sous : {phone_match_name})"
                      if phone_match_name else "")
            return False, f"A gagné le {last} (moins de 6 mois){suffix}"
        last_all = []
        for i in date_cols:
            if i < len(row) and row[i].strip():
                d = parse_date(row[i])
                if d:
                    last_all.append(d)
        suffix = (f" (connu sous : {phone_match_name})" if phone_match_name else "")
        reason = (f"OK (dernière victoire le {max(last_all).strftime('%d/%m/%Y')}, "
                  f"plus de 6 mois){suffix}") if last_all else \
                 f"OK (déjà gagnant, sans date récente){suffix}"

    # ── Colonne F : insérée une seule fois pour le tirage ──────────────────
    # (ignoré en mode dry_run — l'écriture est différée à l'export)
    if not dry_run:
        if not col_inserted[0]:
            sh.batch_update({"requests": [{"insertDimension": {
                "range": {"sheetId": ws.id, "dimension": "COLUMNS",
                          "startIndex": 5, "endIndex": 6},
                "inheritFromBefore": False
            }}]})
            MOIS_FR = ["janvier","février","mars","avril","mai","juin",
                       "juillet","août","septembre","octobre","novembre","décembre"]
            mois_an = f"{MOIS_FR[today.month - 1]} {today.year}"
            ws.update(values=[[f"{nom_jeu} {mois_an}"]], range_name="F3")
            col_inserted[0] = True
        ws.update(values=[[today.strftime("%d/%m/%Y")]], range_name=f"F{winner_row_1idx}")

    return True, reason


def register_winner_in_history(sh, candidate, nom_jeu, col_inserted):
    """
    Enregistre un gagnant dans 'liste des gagnants' (sans vérification d'éligibilité).
    Appelé à l'export, après le tirage.
    col_inserted : [bool] partagé entre tous les gagnants du batch.
    """
    ws       = sh.worksheet("liste des gagnants")
    all_vals = ws.get_all_values()

    header_row = all_vals[2] if len(all_vals) > 2 else []
    nom_col    = _find_col(header_row, ['nom'])
    prenom_col = _find_col(header_row, ['prenom', 'prénom'])
    phone_col  = _find_col(header_row, ['telephone', 'téléphone', 'tel'])
    if nom_col    is None: nom_col    = 0
    if prenom_col is None: prenom_col = 1
    if phone_col  is None: phone_col  = 4

    nom        = normalize(candidate['nom'])
    prenom     = normalize(candidate['prenom'])
    phone_norm = normalize_phone(candidate.get('phone', ''))
    today      = datetime.now()

    winner_row_1idx = None
    for i, row in enumerate(all_vals):
        if i < 3 or not any(c.strip() for c in row):
            continue
        n_val = row[nom_col].strip()    if nom_col    < len(row) else ""
        p_val = row[prenom_col].strip() if prenom_col < len(row) else ""
        if normalize(n_val) == nom and normalize(p_val) == prenom:
            winner_row_1idx = i + 1
            break
        if phone_norm and phone_col < len(row):
            if normalize_phone(row[phone_col]) == phone_norm:
                winner_row_1idx = i + 1
                break

    if winner_row_1idx is None:
        first_empty = len(all_vals) + 1
        for i in range(3, len(all_vals)):
            if not any(c.strip() for c in all_vals[i]):
                first_empty = i + 1
                break
        ws.update(
            values=[[candidate['nom'], candidate['prenom'],
                     candidate.get('ville', ''), candidate['email'],
                     format_phone(candidate['phone'])]],
            range_name=f"A{first_empty}:E{first_empty}"
        )
        winner_row_1idx = first_empty

    if not col_inserted[0]:
        sh.batch_update({"requests": [{"insertDimension": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS",
                      "startIndex": 5, "endIndex": 6},
            "inheritFromBefore": False
        }}]})
        MOIS_FR = ["janvier","février","mars","avril","mai","juin",
                   "juillet","août","septembre","octobre","novembre","décembre"]
        mois_an = f"{MOIS_FR[today.month - 1]} {today.year}"
        ws.update(values=[[f"{nom_jeu} {mois_an}"]], range_name="F3")
        col_inserted[0] = True

    ws.update(values=[[today.strftime("%d/%m/%Y")]], range_name=f"F{winner_row_1idx}")


def draw_with_checks(participants, n, creds_path, nom_jeu,
                     log_cb, done_cb, error_cb,
                     bypass_6months=False, dry_run=False):
    """
    Tirage au sort aléatoire avec vérification d'éligibilité.
    dry_run=True : vérifie sans écrire dans Google Sheets (écriture différée à l'export).
    dry_run=False : écrit dans Google Sheets immédiatement (comportement SpectacleApp).
    bypass_6months : si True, la restriction 6 mois est ignorée.
    """
    sh = _sheets_client(creds_path)

    banned_ws  = sh.worksheet("Joueurs à bannir des jeux")
    all_banned = banned_ws.get_all_values()
    banned_rows = [row for row in all_banned[1:] if any(c.strip() for c in row)]
    log_cb(f"Données chargées : {len(banned_rows)} joueur(s) banni(s).")
    if bypass_6months:
        log_cb("ℹ  Vérification 6 mois désactivée (mode bypass).")
    if dry_run:
        log_cb("ℹ  Mode aperçu : les gagnants seront enregistrés à l'export.")

    pool = [p for p in participants if p['email']]
    random.shuffle(pool)

    winners, excluded = [], 0
    col_inserted  = [False]
    drawn_phones  = set()   # téléphones déjà gagnants dans cette session

    for candidate in pool:
        if len(winners) >= n:
            break

        # ── Vérif téléphone doublon dans cette session ─────────────────────
        phone_norm = normalize_phone(candidate.get('phone', ''))
        if phone_norm and phone_norm in drawn_phones:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                   f" — même téléphone qu'un gagnant déjà tiré → remplacé")
            continue

        try:
            valid, reason = validate_and_register_winner(
                candidate, nom_jeu, sh, banned_rows, col_inserted,
                bypass_6months=bypass_6months, dry_run=dry_run)
        except Exception as e:
            log_cb(f"⚠  Erreur {candidate['prenom']} {candidate['nom']} : {e}")
            continue
        if valid:
            winners.append(candidate)
            if phone_norm:
                drawn_phones.add(phone_norm)
            log_cb(f"✓  {candidate['prenom']} {candidate['nom']} — {reason}")
        else:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']} — {reason} → remplacé")

    if len(winners) < n:
        error_cb(f"Attention : seulement {len(winners)}/{n} gagnants éligibles trouvés "
                 f"({excluded} exclus).")

    done_cb(winners)


def draw_complementary(participants, n_needed, existing_winners, excluded_noms,
                        creds_path, nom_jeu, log_cb, done_cb, error_cb):
    """
    Tirage de complément : remplit les places restantes sans vérification des 6 mois.
    Priorité aux candidats dont la dernière victoire est la plus éloignée dans le temps.
    existing_winners : gagnants déjà tirés dans la session (exclus de ce tirage).
    excluded_noms    : set de noms normalisés déjà dans la session (règle anti-famille).
    """
    sh = _sheets_client(creds_path)

    # ── Charger les bannis ────────────────────────────────────────────────────
    banned_rows = []
    try:
        banned_ws  = sh.worksheet("Joueurs à bannir des jeux")
        all_banned = banned_ws.get_all_values()
        banned_rows = [row for row in all_banned[1:] if any(c.strip() for c in row)]
        log_cb(f"Bannis : {len(banned_rows)} joueur(s).")
    except Exception as exc:
        log_cb(f"⚠  « Joueurs à bannir des jeux » introuvable ({exc}).")

    # ── Charger l'historique pour le tri ──────────────────────────────────────
    hist_by_name  = {}   # (nom_norm, prn_norm) → last_win_date | None
    hist_by_phone = {}   # phone_norm → last_win_date | None
    try:
        hist_ws    = sh.worksheet("liste des gagnants")
        hist_vals  = hist_ws.get_all_values()
        header_row = hist_vals[2] if len(hist_vals) > 2 else []
        c_nom   = _find_col(header_row, ['nom'])
        c_prn   = _find_col(header_row, ['prenom', 'prénom'])
        c_phone = _find_col(header_row, ['telephone', 'téléphone', 'tel'])
        nom_col   = c_nom   if c_nom   is not None else 0
        prn_col   = c_prn   if c_prn   is not None else 1
        phone_col = c_phone if c_phone is not None else 4
        date_cols = [i for i in range(5, len(header_row)) if header_row[i].strip()]
        for i, row in enumerate(hist_vals):
            if i < 3 or not any(c.strip() for c in row):
                continue
            n_val  = row[nom_col].strip()   if nom_col   < len(row) else ""
            p_val  = row[prn_col].strip()   if prn_col   < len(row) else ""
            ph_val = row[phone_col].strip() if phone_col < len(row) else ""
            dates  = [parse_date(row[dc]) for dc in date_cols
                      if dc < len(row) and row[dc].strip()]
            dates  = [d for d in dates if d]
            last_d = max(dates) if dates else None
            if n_val and p_val:
                hist_by_name[(normalize(n_val), normalize(p_val))] = last_d
            if ph_val:
                hist_by_phone[normalize_phone(ph_val)] = last_d
        log_cb(f"Historique chargé : {len(hist_by_name)} entrée(s).")
    except Exception as exc:
        log_cb(f"⚠  Historique non chargé ({exc}) — tri sans dates.")

    # ── Construire les exclusions de session ──────────────────────────────────
    exc_phones = {normalize_phone(w.get('phone', '')) for w in existing_winners
                  if normalize_phone(w.get('phone', ''))}
    exc_emails = {w.get('email', '').lower().strip() for w in existing_winners
                  if w.get('email', '')}

    # ── Construire et scorer le pool ──────────────────────────────────────────
    pool_scored = []
    excluded    = 0
    for c in participants:
        if not c.get('email'):
            continue
        # Déjà gagnant dans cette session ?
        if c['email'].lower().strip() in exc_emails:
            continue
        p_norm = normalize_phone(c.get('phone', ''))
        if p_norm and p_norm in exc_phones:
            continue
        nom_norm = normalize(c['nom'])
        prn_norm = normalize(c['prenom'])
        # Banni ?
        is_banned = False
        for brow in banned_rows:
            if nom_norm in normalize(' '.join(brow)) and prn_norm in normalize(' '.join(brow)):
                is_banned = True
                break
            if p_norm:
                for cell in brow:
                    if normalize_phone(cell) == p_norm:
                        is_banned = True
                        break
            if is_banned:
                break
        if is_banned:
            excluded += 1
            log_cb(f"⚠  {c['prenom']} {c['nom']} — banni → exclu")
            continue
        # Même nom de famille que quelqu'un déjà tiré ?
        if nom_norm in excluded_noms:
            log_cb(f"⚠  {c['prenom']} {c['nom']} — même nom de famille → exclu")
            continue
        # Date de dernière victoire
        last_d = hist_by_name.get((nom_norm, prn_norm))
        if last_d is None and p_norm:
            last_d = hist_by_phone.get(p_norm)
        # Clé de tri : None → datetime.min (jamais gagné = priorité absolue)
        pool_scored.append((last_d or datetime.min, id(c), c))

    # ── Trier par date la plus ancienne (priorité aux gains les plus lointains) ─
    pool_scored.sort(key=lambda x: x[0])

    new_winners    = []
    local_phones   = set(exc_phones)
    local_noms     = set(excluded_noms)

    for _, _, c in pool_scored:
        if len(new_winners) >= n_needed:
            break
        p_norm   = normalize_phone(c.get('phone', ''))
        nom_norm = normalize(c['nom'])
        if p_norm and p_norm in local_phones:
            continue
        if nom_norm in local_noms:
            continue
        new_winners.append(c)
        if p_norm:
            local_phones.add(p_norm)
        local_noms.add(nom_norm)
        last_d = hist_by_name.get((nom_norm, normalize(c['prenom'])))
        if last_d is None and p_norm:
            last_d = hist_by_phone.get(p_norm)
        date_str = last_d.strftime('%d/%m/%Y') if last_d else "jamais gagné"
        log_cb(f"✓  {c['prenom']} {c['nom']} (dernier gain : {date_str})")

    if len(new_winners) < n_needed:
        error_cb(f"Seulement {len(new_winners)}/{n_needed} candidat(s) disponibles "
                 f"pour le tirage de complément ({excluded} exclu(s)).")
    done_cb(new_winners)


# ══════════════════════════════════════════════════════════
#  Export Google Sheets
# ══════════════════════════════════════════════════════════

def export_to_sheets(creds_path, tab_name, winners, game_info):
    sh = _sheets_client(creds_path)

    try:
        sh.del_worksheet(sh.worksheet(tab_name))
    except gspread.exceptions.WorksheetNotFound:
        pass

    ws = sh.add_worksheet(title=tab_name, rows=len(winners) + 5, cols=6)

    title  = (f"{game_info['nom_jeu']}  –  "
              f"{game_info['date']}  –  {game_info['lieu']}")
    header = ["Nom", "Prénom", "Ville", "Email", "Téléphone"]
    data   = [
        [w['nom'], w['prenom'], w.get('ville', ''),
         w['email'], format_phone(w['phone'])]
        for w in winners
    ]

    ws.update("A1", [
        [title, "", "", "", ""],
        ["",    "", "", "", ""],
        header
    ] + data)

    sid = ws.id
    sh.batch_update({"requests": [
        # Fusion titre
        {"mergeCells": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "mergeType": "MERGE_ALL"}},
        # Style titre
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "cell": {"userEnteredFormat": {
                "backgroundColor": {"red": 0.75, "green": 0.05, "blue": 0.05},
                "horizontalAlignment": "CENTER",
                "textFormat": {"bold": True, "fontSize": 13,
                               "foregroundColor": {"red": 1, "green": 1, "blue": 1}}}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,textFormat)"}},
        # Style en-têtes
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 2, "endRowIndex": 3,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "cell": {"userEnteredFormat": {
                "backgroundColor": {"red": 0.13, "green": 0.24, "blue": 0.49},
                "textFormat": {"bold": True,
                               "foregroundColor": {"red": 1, "green": 1, "blue": 1}}}},
            "fields": "userEnteredFormat(backgroundColor,textFormat)"}},
        # Hauteur ligne titre
        {"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "ROWS",
                      "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 42}, "fields": "pixelSize"}},
        # Largeur colonnes
        {"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "COLUMNS",
                      "startIndex": 0, "endIndex": 5},
            "properties": {"pixelSize": 160}, "fields": "pixelSize"}},
    ]})

    return (f"https://docs.google.com/spreadsheets/d/"
            f"{SPREADSHEET_ID}/edit#gid={sid}")


def export_to_sheets_match(creds_path, tab_name, winners, game_info):
    """
    Ajoute un tableau de gagnants dans un onglet existant (variante Match).
    - Si l'onglet est vide (1er match de la saison), commence en ligne 3
      (ligne 1 = titre de l'onglet laissé libre, ligne 2 = vide).
    - Sinon, détecte la dernière ligne non-vide et insère une ligne vide
      de séparation avant le nouveau tableau.
    """
    sh = _sheets_client(creds_path)
    ws = sh.worksheet(tab_name)
    sid = ws.id

    all_vals = ws.get_all_values()
    # Trouver la dernière ligne non vide
    last_row = 0
    for i, row in enumerate(all_vals):
        if any(c.strip() for c in row):
            last_row = i + 1  # 1-indexed

    if last_row == 0:
        # Onglet vide : on commence en ligne 3 (A3)
        start_row = 3
    else:
        # On laisse une ligne vide de séparation
        start_row = last_row + 2

    title  = (f"{game_info['nom_jeu']}  –  "
              f"{game_info['date']}  –  {game_info['lieu']}")
    header = ["Nom", "Prénom", "Ville", "Email", "Téléphone"]
    data   = [
        [w['nom'], w['prenom'], w.get('ville', ''),
         w['email'], format_phone(w['phone'])]
        for w in winners
    ]

    # Étendre la feuille si nécessaire
    needed = start_row + 1 + len(data)
    if ws.row_count < needed:
        ws.add_rows(needed - ws.row_count + 5)

    cell_range = f"A{start_row}"
    ws.update(cell_range, [[title, "", "", "", ""], header] + data,
              value_input_option="USER_ENTERED")

    title_row_idx  = start_row - 1   # 0-indexed pour batch_update
    header_row_idx = start_row       # 0-indexed

    sh.batch_update({"requests": [
        # Dé-fusion préventive de la ligne titre
        {"unmergeCells": {
            "range": {"sheetId": sid,
                      "startRowIndex": title_row_idx,
                      "endRowIndex": title_row_idx + 1,
                      "startColumnIndex": 0, "endColumnIndex": 26}}},
        # Fusion titre
        {"mergeCells": {
            "range": {"sheetId": sid,
                      "startRowIndex": title_row_idx,
                      "endRowIndex": title_row_idx + 1,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "mergeType": "MERGE_ALL"}},
        # Style titre (rouge Flash FM)
        {"repeatCell": {
            "range": {"sheetId": sid,
                      "startRowIndex": title_row_idx,
                      "endRowIndex": title_row_idx + 1,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "cell": {"userEnteredFormat": {
                "backgroundColor": {"red": 0.75, "green": 0.05, "blue": 0.05},
                "horizontalAlignment": "CENTER",
                "textFormat": {"bold": True, "fontSize": 12,
                               "foregroundColor": {"red": 1, "green": 1, "blue": 1}}}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,textFormat)"}},
        # Style en-têtes (bleu marine)
        {"repeatCell": {
            "range": {"sheetId": sid,
                      "startRowIndex": header_row_idx,
                      "endRowIndex": header_row_idx + 1,
                      "startColumnIndex": 0, "endColumnIndex": 5},
            "cell": {"userEnteredFormat": {
                "backgroundColor": {"red": 0.13, "green": 0.24, "blue": 0.49},
                "textFormat": {"bold": True,
                               "foregroundColor": {"red": 1, "green": 1, "blue": 1}}}},
            "fields": "userEnteredFormat(backgroundColor,textFormat)"}},
    ]})

    return (f"https://docs.google.com/spreadsheets/d/"
            f"{SPREADSHEET_ID}/edit#gid={sid}")


# ══════════════════════════════════════════════════════════
#  Templates email
# ══════════════════════════════════════════════════════════

DEFAULT_TEMPLATE = {
    "name": "Concert / Spectacle (Zénith)",
    "subject": "Flash FM : {nom_jeu}",
    "plain": (
        "Bonjour {prenom},\n\n"
        "Suite à votre participation à notre jeu Flash FM « {nom_jeu} », "
        "j'ai le plaisir de vous annoncer que vous avez été tiré au sort "
        "pour remporter 2 invitations !\n\n"
        "Date : {date}\nLieu : {lieu}\n\n"
        "Vous êtes inscrit sur une liste d'invités Flash FM. Vos places sont à retirer "
        "le soir du concert au guichet Invité sur la gauche du Zénith – "
        "Vous devrez vous munir d'une pièce d'identité.\n\n"
        "Il n'est pas nécessaire de prendre la file d'attente du guichet principal, "
        "le guichet « invités » est sur la gauche à l'extérieur du Zénith.\n\n"
        "Merci de me confirmer en retour la bonne réception de ce mail.\n\n"
        "Vous retrouvez chaque semaine nos nouveaux jeux en écoutant Flash FM, "
        "sur notre site flashfm.fr, et sur notre application Flash FM France.\n\n"
        "Merci de votre fidélité et bon spectacle !\n\n"
        "PS : Si un jour vous êtes sollicité par téléphone par l'institut de Sondage "
        "Médiamétrie concernant les audiences radio, n'oubliez pas de répondre que "
        "vous écoutez Flash FM 😉\n\n"
        "Laissez-nous un avis Google : https://g.page/r/CbZFpSFwfcq7EBM/review\n\n"
        "Pascal Thomas\nFLASH FM – Gérant SARL PROXIMEDIA\n"
        "30-32 Cours Gay Lussac – 87000 LIMOGES\n05 55 31 00 00\n"
        "pascal@flashfm.fr | http://www.flashfm.fr\n\n"
        "FLASH FM 1ère radio musicale à LIMOGES et en HAUTE-VIENNE\n"
        "Limoges : 89.9 – Saint-Junien : 98.4 – Brive : 99.9 – Uzerche : 99.9 "
        "– Guéret : 97.7 – Montmorillon : 95\n"
        "DAB + : Haute-Vienne – Corrèze – Vienne"
    ),
    "html": (
        "<html><body style='font-family:Calibri,sans-serif;font-size:12pt;'>"
        "<p>Bonjour <strong>{prenom}</strong>,</p>"
        "<p>Suite à votre participation à notre jeu Flash FM «&nbsp;"
        "<strong>{nom_jeu}</strong>&nbsp;», j'ai le plaisir de vous annoncer que vous "
        "avez été tiré au sort pour remporter 2 invitations&nbsp;!</p>"
        "<p><strong>Date&nbsp;: {date}</strong><br>"
        "<strong>Lieu&nbsp;: {lieu}</strong></p>"
        "<p><strong>Vous êtes inscrit sur une liste d'invités Flash FM.</strong> "
        "Vos places sont à retirer <strong>le soir du concert au guichet Invité sur "
        "la gauche du Zénith</strong> – Vous devrez vous munir d'une pièce "
        "d'identité.</p>"
        "<p>Il n'est pas nécessaire de prendre la file d'attente du guichet principal, "
        "le guichet «&nbsp;invités&nbsp;» est sur la gauche à l'extérieur du "
        "Zénith.</p>"
        "<br><p style='text-align:center;font-size:14pt;color:red;'>"
        "<strong>Merci de me confirmer en retour la bonne réception de ce "
        "mail.</strong></p><br>"
        "<p>Vous retrouvez chaque semaine nos nouveaux jeux en écoutant Flash FM, "
        "sur notre site <a href='http://flashfm.fr'>flashfm.fr</a>, et sur notre "
        "application Flash FM France (gratuite sur tous les stores).</p>"
        "<p>Merci de votre fidélité et bon spectacle&nbsp;!</p><br>"
        "<p style='color:#7030A0;'><em><u>PS</u>&nbsp;: Si un jour vous êtes sollicité "
        "par téléphone par l'institut de Sondage Médiamétrie concernant les audiences "
        "radio, n'oubliez pas de répondre que vous écoutez Flash FM&nbsp;"
        "&#128521;</em></p>"
        "<p style='color:#C00000;'><strong><em>Vous souhaitez nous remercier pour ces "
        "places ou vous appréciez tout simplement Flash FM&nbsp;?</em></strong> "
        "<em><a href='https://g.page/r/CbZFpSFwfcq7EBM/review' "
        "style='color:#C00000;'>Laissez-nous un avis sur notre fiche Google "
        "ici&nbsp;!</a></em></p><br>"
        "<p><strong><em><span style='font-size:14pt;color:#1F497D;'>Pascal "
        "Thomas</span></em></strong><br>"
        "<strong><em><span style='font-size:14pt;color:#1F497D;'>FLASH "
        "FM</span></em></strong><br>"
        "<em><span style='font-size:8pt;color:#7030A0;'>Gérant SARL "
        "PROXIMEDIA</span></em><br>"
        "<em><span style='color:#17365D;'>Directeur</span></em><br>"
        "<span style='color:#1F497D;'>30-32 Cours Gay Lussac</span><br>"
        "<span style='color:#1F497D;'>87000 LIMOGES</span><br>"
        "<span style='color:#4A442A;'>05 55 31 00 00</span></p>"
        "<p><a href='mailto:pascal@flashfm.fr' style='color:purple;'>"
        "pascal@flashfm.fr</a>&nbsp;|&nbsp;"
        "<a href='http://www.flashfm.fr' style='color:purple;'>"
        "http://www.flashfm.fr</a></p><br>"
        "<p><em><span style='color:#1F497D;'>FLASH FM 1<sup>ère</sup> radio musicale "
        "à LIMOGES et en HAUTE-VIENNE</span></em><br>"
        "Limoges&nbsp;: 89.9 – Saint-Junien&nbsp;: 98.4 – Brive&nbsp;: 99.9 – "
        "Uzerche&nbsp;: 99.9 – Guéret&nbsp;: 97.7 – Montmorillon&nbsp;: 95<br>"
        "DAB +&nbsp;: Haute-Vienne – Corrèze – Vienne – Et sur notre application "
        "Flash FM France</p>"
        "</body></html>"
    )
}


def load_templates():
    if os.path.exists(TEMPLATES_PATH):
        with open(TEMPLATES_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return [DEFAULT_TEMPLATE]


def save_templates(tpls):
    with open(TEMPLATES_PATH, 'w', encoding='utf-8') as f:
        json.dump(tpls, f, ensure_ascii=False, indent=2)


def apply_vars(text, variables):
    for k, v in variables.items():
        text = text.replace(f'{{{k}}}', v)
    return text


def load_club_contacts():
    if os.path.exists(CLUB_CONTACTS_PATH):
        with open(CLUB_CONTACTS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_club_contacts(contacts):
    with open(CLUB_CONTACTS_PATH, 'w', encoding='utf-8') as f:
        json.dump(contacts, f, ensure_ascii=False, indent=2)


# Signature plain text de Pascal
SIGNATURE_PLAIN = (
    "Pascal Thomas\n"
    "FLASH FM – Gérant SARL PROXIMEDIA\n"
    "30-32 Cours Gay Lussac – 87000 LIMOGES\n"
    "05 55 31 00 00\n"
    "pascal@flashfm.fr | http://www.flashfm.fr\n\n"
    "FLASH FM 1ère radio musicale à LIMOGES et en HAUTE-VIENNE\n"
    "Limoges : 89.9 – Saint-Junien : 98.4 – Brive : 99.9 – Uzerche : 99.9 "
    "– Guéret : 97.7 – Montmorillon : 95\n"
    "DAB + : Haute-Vienne – Corrèze – Vienne"
)

SIGNATURE_HTML = (
    "<p><strong><em><span style='font-size:14pt;color:#1F497D;'>Pascal "
    "Thomas</span></em></strong><br>"
    "<strong><em><span style='font-size:14pt;color:#1F497D;'>FLASH "
    "FM</span></em></strong><br>"
    "<em><span style='font-size:8pt;color:#7030A0;'>Gérant SARL "
    "PROXIMEDIA</span></em><br>"
    "<em><span style='color:#17365D;'>Directeur</span></em><br>"
    "<span style='color:#1F497D;'>30-32 Cours Gay Lussac</span><br>"
    "<span style='color:#1F497D;'>87000 LIMOGES</span><br>"
    "<span style='color:#4A442A;'>05 55 31 00 00</span></p>"
    "<p><a href='mailto:pascal@flashfm.fr' style='color:purple;'>"
    "pascal@flashfm.fr</a>&nbsp;|&nbsp;"
    "<a href='http://www.flashfm.fr' style='color:purple;'>"
    "http://www.flashfm.fr</a></p><br>"
    "<p><em><span style='color:#1F497D;'>FLASH FM 1<sup>ère</sup> radio musicale "
    "à LIMOGES et en HAUTE-VIENNE</span></em><br>"
    "Limoges&nbsp;: 89.9 – Saint-Junien&nbsp;: 98.4 – Brive&nbsp;: 99.9 – "
    "Uzerche&nbsp;: 99.9 – Guéret&nbsp;: 97.7 – Montmorillon&nbsp;: 95<br>"
    "DAB +&nbsp;: Haute-Vienne – Corrèze – Vienne – Et sur notre application "
    "Flash FM France</p>"
)


def build_club_email(contact_prenom, nom_jeu, winners):
    """Construit le mail destiné au responsable de club."""
    # Liste des gagnants en texte brut
    winners_plain = "\n".join(
        f"  • {w['prenom']} {w['nom']}" for w in winners
    ) if winners else "  (aucun gagnant)"

    # Liste des gagnants en HTML (tableau simple)
    rows_html = "".join(
        f"<tr><td style='padding:4px 12px;'>{w['prenom']}</td>"
        f"<td style='padding:4px 12px;'>{w['nom']}</td></tr>"
        for w in winners
    ) if winners else "<tr><td colspan='2'>(aucun gagnant)</td></tr>"
    winners_html = (
        "<table border='1' cellspacing='0' cellpadding='0' "
        "style='border-collapse:collapse;font-family:Calibri,sans-serif;'>"
        "<thead><tr>"
        "<th style='padding:5px 12px;background:#1A4B8C;color:white;'>Prénom</th>"
        "<th style='padding:5px 12px;background:#1A4B8C;color:white;'>Nom</th>"
        "</tr></thead><tbody>"
        + rows_html +
        "</tbody></table>"
    )

    plain = (
        f"Bonjour {contact_prenom},\n\n"
        f"Voici la liste des gagnants pour le match : {nom_jeu}\n"
        f"Chacun remporte 2 places\n\n"
        f"{winners_plain}\n\n"
        f"Merci pour ta confirmation de bonne réception.\n"
        f"Bonne journée et bon match !\n\n"
        f"{SIGNATURE_PLAIN}"
    )

    html = (
        "<html><body style='font-family:Calibri,sans-serif;font-size:12pt;'>"
        f"<p>Bonjour <strong>{contact_prenom}</strong>,</p>"
        f"<p>Voici la liste des gagnants pour le match : "
        f"<strong>{nom_jeu}</strong><br>"
        f"Chacun remporte 2 places</p>"
        f"{winners_html}<br>"
        f"<p>Merci pour ta confirmation de bonne réception.<br>"
        f"Bonne journée et bon match&nbsp;!</p><br>"
        f"{SIGNATURE_HTML}"
        "</body></html>"
    )

    subject = f"Flash FM – Liste des gagnants – {nom_jeu}"
    return subject, html, plain


# ══════════════════════════════════════════════════════════
#  Envoi email
# ══════════════════════════════════════════════════════════

def send_smtp(to_addr, subject, html_body, plain_body, cc_addrs=None):
    """Envoie un email via SMTP SSL. cc_addrs : liste optionnelle d'adresses en copie."""
    all_cc = [FROM_ADDR] + (cc_addrs or [])
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"{FROM_NAME} <{FROM_ADDR}>"
    msg["To"]      = to_addr
    msg["Cc"]      = ", ".join(all_cc)
    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body,  "html",  "utf-8"))
    recipients = [to_addr] + all_cc
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=20) as srv:
        srv.login(SMTP_LOGIN, SMTP_PASSWORD)
        srv.sendmail(FROM_ADDR, recipients, msg.as_string())


# ══════════════════════════════════════════════════════════
#  Bouton coloré cross-platform
# ══════════════════════════════════════════════════════════

class ColorButton(tk.Frame):
    """Bouton avec couleur de fond garantie sur Windows, macOS et Linux."""
    def __init__(self, parent, text="", command=None,
                 bg=C_DARK, fg=C_WHITE, font_size=10, padx=14, pady=7):
        super().__init__(parent, bg=bg)
        self._bg  = bg
        self._fg  = fg
        self._cmd = command
        self._on  = True
        self._lbl = tk.Label(self, text=text, bg=bg, fg=fg,
                             font=("", font_size, "bold"),
                             padx=padx, pady=pady, cursor="hand2")
        self._lbl.pack()
        for w in (self, self._lbl):
            w.bind("<ButtonRelease-1>", self._fire)
            w.bind("<Enter>",  lambda e: self._tint(0.82) if self._on else None)
            w.bind("<Leave>",  lambda e: self._tint(1.0))

    def _fire(self, _):
        if self._on and self._cmd:
            self._cmd()

    def _tint(self, factor):
        bg = self._bg
        if not bg or len(bg) != 7 or bg[0] != '#':
            return
        try:
            r, g, b = (int(bg[i:i+2], 16) for i in (1, 3, 5))
        except ValueError:
            return
        c = "#{:02x}{:02x}{:02x}".format(
            min(255, int(r * factor)),
            min(255, int(g * factor)),
            min(255, int(b * factor)))
        try:
            self._lbl.config(bg=c)
            tk.Frame.config(self, bg=c)
        except tk.TclError:
            pass

    def config(self, **kw):
        state = kw.pop("state", None)
        text  = kw.pop("text",  None)
        if state == tk.DISABLED:
            self._on = False
            self._lbl.config(fg="#999999", cursor="")
            tk.Frame.config(self, cursor="")
        elif state == tk.NORMAL:
            self._on = True
            self._lbl.config(fg=self._fg, cursor="hand2")
            tk.Frame.config(self, cursor="hand2")
        if text is not None:
            self._lbl.config(text=text)
        if kw:
            tk.Frame.config(self, **kw)


# ══════════════════════════════════════════════════════════
#  Dialogue Éditeur de modèle
# ══════════════════════════════════════════════════════════

class TemplateEditor(tk.Toplevel):
    def __init__(self, parent, template=None, on_save=None):
        super().__init__(parent)
        self.title("Nouveau modèle" if template is None else "Modifier le modèle")
        self.geometry("760x640")
        self.resizable(True, True)
        self.configure(bg=C_LIGHT)
        self.on_save = on_save
        self.grab_set()

        frm = tk.Frame(self, bg=C_LIGHT)
        frm.pack(fill=tk.BOTH, expand=True, padx=16, pady=8)

        tk.Label(frm, text="Nom du modèle :", bg=C_LIGHT,
                 font=("", 10, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        self.v_name = tk.StringVar(value=template['name'] if template else "")
        ttk.Entry(frm, textvariable=self.v_name, width=65).grid(
            row=0, column=1, sticky="ew", padx=8)

        tk.Label(frm, text="Sujet :", bg=C_LIGHT,
                 font=("", 10, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        self.v_subject = tk.StringVar(
            value=template['subject'] if template else "Flash FM : {nom_jeu}")
        ttk.Entry(frm, textvariable=self.v_subject, width=65).grid(
            row=1, column=1, sticky="ew", padx=8)

        tk.Label(frm,
                 text="Variables disponibles : {prenom}  {nom}  {nom_jeu}  {date}  {lieu}",
                 bg=C_LIGHT, fg=C_GRAY, font=("", 9)).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(2, 8))

        nb = ttk.Notebook(frm)
        nb.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=4)
        frm.rowconfigure(3, weight=1)
        frm.columnconfigure(1, weight=1)

        html_f = ttk.Frame(nb)
        nb.add(html_f, text="  Corps HTML  ")
        self.w_html = scrolledtext.ScrolledText(
            html_f, wrap=tk.WORD, font=("Courier", 10))
        self.w_html.pack(fill=tk.BOTH, expand=True)
        if template:
            self.w_html.insert("1.0", template.get('html', ''))

        plain_f = ttk.Frame(nb)
        nb.add(plain_f, text="  Corps Texte brut  ")
        self.w_plain = scrolledtext.ScrolledText(
            plain_f, wrap=tk.WORD, font=("Courier", 10))
        self.w_plain.pack(fill=tk.BOTH, expand=True)
        if template:
            self.w_plain.insert("1.0", template.get('plain', ''))

        bf = tk.Frame(frm, bg=C_LIGHT)
        bf.grid(row=4, column=0, columnspan=2, pady=14)
        ColorButton(bf, text="Annuler", command=self.destroy,
                    bg=C_LGRAY, fg=C_DARK, padx=16, pady=6).pack(
            side=tk.RIGHT, padx=6)
        ColorButton(bf, text="✓  Enregistrer", command=self._save,
                    bg=C_GREEN, fg=C_WHITE, font_size=10, padx=16, pady=6).pack(
            side=tk.RIGHT)

    def _save(self):
        name = self.v_name.get().strip()
        if not name:
            messagebox.showwarning("Champ manquant",
                "Saisissez un nom pour le modèle.", parent=self)
            return
        result = {
            "name":    name,
            "subject": self.v_subject.get().strip(),
            "html":    self.w_html.get("1.0",  tk.END).strip(),
            "plain":   self.w_plain.get("1.0", tk.END).strip(),
        }
        if self.on_save:
            self.on_save(result)
        self.destroy()


# ══════════════════════════════════════════════════════════
#  Mixin : envoi SMS via Messages macOS
# ══════════════════════════════════════════════════════════

class SmsMixin:
    """Mixin adding SMS section to any Flash FM app class."""

    def _init_sms(self):
        self._sms_templates = load_sms_templates()

    def _build_step_sms(self, step_num="⑨", color="#2E7D32"):
        f = self._section("Envoi SMS aux gagnants", step_num, color=color)
        tk.Label(f,
                 text="ℹ  Envoie un SMS à chaque gagnant via l'application Messages de votre Mac. "
                      "Sélectionnez un modèle, modifiez-le si besoin, puis cliquez sur Envoyer.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=640, justify=tk.LEFT).pack(anchor="w", pady=(0, 8))

        tpl_row = tk.Frame(f, bg=C_WHITE)
        tpl_row.pack(fill=tk.X, pady=(0, 6))
        tk.Label(tpl_row, text="Modèle :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self._sms_tpl_var   = tk.StringVar()
        self._sms_tpl_combo = ttk.Combobox(tpl_row, textvariable=self._sms_tpl_var,
                                            width=26, state="readonly")
        self._sms_tpl_combo.pack(side=tk.LEFT, padx=8)
        self._sms_tpl_combo.bind("<<ComboboxSelected>>", self._on_sms_tpl_select)
        sms_btn_row = tk.Frame(f, bg=C_WHITE)
        sms_btn_row.pack(fill=tk.X, pady=(4, 6))
        ColorButton(sms_btn_row, text="➕ Ajouter",   command=self._sms_add_template,
                    bg="#4CAF50", font_size=9).pack(side=tk.LEFT, padx=2)
        ColorButton(sms_btn_row, text="✏ Renommer",  command=self._sms_edit_template,
                    bg="#2196F3", font_size=9).pack(side=tk.LEFT, padx=2)
        ColorButton(sms_btn_row, text="🗑 Supprimer", command=self._sms_del_template,
                    bg="#F44336", font_size=9).pack(side=tk.LEFT, padx=2)

        tk.Label(f, text="Message à envoyer (modifiable avant envoi) :",
                 bg=C_WHITE, font=("", 9), fg="#444").pack(anchor="w", pady=(4, 2))
        self._sms_text = tk.Text(f, height=6, font=("", 10), wrap=tk.WORD,
                                  relief=tk.SOLID, bd=1)
        self._sms_text.pack(fill=tk.X, pady=(0, 8))

        send_row = tk.Frame(f, bg=C_WHITE)
        send_row.pack(fill=tk.X)
        ColorButton(send_row, text="📱  ENVOYER LES SMS",
                    command=self._do_send_sms, bg="#2E7D32",
                    font_size=12).pack(side=tk.LEFT)
        tk.Label(send_row, text="  Délai entre envois :",
                 bg=C_WHITE, font=("", 9)).pack(side=tk.LEFT, padx=(16, 4))
        self._sms_delay = tk.IntVar(value=4)
        ttk.Spinbox(send_row, from_=2, to=15, textvariable=self._sms_delay,
                    width=4, font=("", 9)).pack(side=tk.LEFT)
        tk.Label(send_row, text="secondes", bg=C_WHITE,
                 font=("", 9)).pack(side=tk.LEFT, padx=4)

        self.lbl_sms = tk.Label(f, text="", bg=C_WHITE, fg=C_GREEN, font=("", 10))
        self.lbl_sms.pack(anchor="w", pady=(8, 0))

        self._refresh_sms_combo()

    def _refresh_sms_combo(self):
        keys = list(self._sms_templates.keys())
        self._sms_tpl_combo['values'] = keys
        if keys and not self._sms_tpl_var.get():
            self._sms_tpl_var.set(keys[0])
            self._on_sms_tpl_select()

    def _on_sms_tpl_select(self, event=None):
        name = self._sms_tpl_var.get()
        if name in self._sms_templates:
            self._sms_text.delete("1.0", tk.END)
            self._sms_text.insert("1.0", self._sms_templates[name])

    def _sms_add_template(self):
        name = simpledialog.askstring("Nouveau modèle", "Nom du modèle :", parent=self)
        if not name:
            return
        name = name.strip()
        if name in self._sms_templates:
            messagebox.showwarning("Doublon",
                f"Un modèle « {name} » existe déjà.", parent=self)
            return
        self._sms_templates[name] = ""
        save_sms_templates(self._sms_templates)
        self._sms_tpl_var.set(name)
        self._refresh_sms_combo()
        self._sms_text.delete("1.0", tk.END)
        self._sms_text.focus_set()

    def _sms_edit_template(self):
        name = self._sms_tpl_var.get()
        if not name:
            messagebox.showwarning("Modèle",
                "Sélectionnez d'abord un modèle.", parent=self)
            return
        new_name = simpledialog.askstring("Renommer le modèle",
                                           "Nouveau nom :", initialvalue=name, parent=self)
        if not new_name or new_name.strip() == name:
            return
        new_name = new_name.strip()
        txt = self._sms_templates.pop(name)
        self._sms_templates[new_name] = txt
        save_sms_templates(self._sms_templates)
        self._sms_tpl_var.set(new_name)
        self._refresh_sms_combo()

    def _sms_del_template(self):
        name = self._sms_tpl_var.get()
        if not name:
            return
        if not messagebox.askyesno("Supprimer le modèle",
                f"Supprimer le modèle « {name} » ?", parent=self):
            return
        del self._sms_templates[name]
        save_sms_templates(self._sms_templates)
        self._sms_tpl_var.set("")
        self._refresh_sms_combo()
        self._sms_text.delete("1.0", tk.END)

    def _do_send_sms(self):
        if not self.winners:
            messagebox.showwarning("Tirage",
                "Effectuez d'abord le tirage au sort.", parent=self)
            return
        message = self._sms_text.get("1.0", tk.END).strip()
        if not message:
            messagebox.showwarning("Message",
                "Rédigez ou sélectionnez un message.", parent=self)
            return

        phones, missing = [], []
        for w in self.winners:
            intl = to_international_phone(w.get('phone', ''))
            if intl:
                phones.append(intl)
            else:
                missing.append(f"{w['prenom']} {w['nom']}")

        if missing:
            if not messagebox.askyesno("Numéros manquants",
                    f"Numéro invalide ou manquant pour : {', '.join(missing)}.\n"
                    f"Continuer avec les {len(phones)} numéro(s) valide(s) ?",
                    parent=self):
                return
        if not phones:
            messagebox.showerror("Aucun numéro",
                "Aucun numéro de téléphone valide trouvé.", parent=self)
            return

        delay       = self._sms_delay.get()
        phones_str  = ', '.join(f'"{p}"' for p in phones)
        escaped_msg = message.replace('\\', '\\\\').replace('"', '\\"')
        script = (
            f'set messageTexte to "{escaped_msg}"\n'
            f'set listeNumeros to {{{phones_str}}}\n'
            '\ntell application "Messages"\n'
            '\tset serviceSMS to 1st account whose service type = SMS\n'
            '\trepeat with chaqueNumero in listeNumeros\n'
            '\t\tset destinataire to participant chaqueNumero of serviceSMS\n'
            '\t\tsend messageTexte to destinataire\n'
            f'\t\tdelay {delay}\n'
            '\tend repeat\n'
            'end tell\n'
            f'display notification "{len(phones)} SMS envoyé(s) !" '
            'with title "Flash FM - Envoi terminé"\n'
        )

        self.lbl_sms.config(text=f"⏳  Envoi de {len(phones)} SMS…", fg=C_GRAY)
        self.update()

        def run():
            try:
                result = subprocess.run(
                    ['osascript', '-e', script],
                    capture_output=True, text=True, timeout=300)
                if result.returncode == 0:
                    self.after(0, lambda: self.lbl_sms.config(
                        text=f"✓  {len(phones)} SMS envoyé(s) avec succès", fg=C_GREEN))
                    self.after(0, lambda: self._log(
                        f"SMS : {len(phones)} envoi(s) OK"))
                else:
                    err = (result.stderr or result.stdout or "Erreur inconnue").strip()
                    self.after(0, lambda: self.lbl_sms.config(
                        text="✗  Erreur AppleScript", fg=C_RED))
                    self.after(0, lambda err=err: messagebox.showerror(
                        "Erreur SMS", err, parent=self))
            except subprocess.TimeoutExpired:
                self.after(0, lambda: self.lbl_sms.config(
                    text="✗  Timeout (> 5 min)", fg=C_RED))
            except FileNotFoundError:
                self.after(0, lambda: self.lbl_sms.config(
                    text="✗  osascript introuvable (macOS requis)", fg=C_RED))
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self.lbl_sms.config(text=f"✗  {err}", fg=C_RED))

        threading.Thread(target=run, daemon=True).start()


# ══════════════════════════════════════════════════════════
#  Application principale
# ══════════════════════════════════════════════════════════

class FlashFMApp(SmsMixin, tk.Tk):
    DRAW_CACHE = DRAW_CACHE_JEUX

    def __init__(self):
        super().__init__()
        self.title("Flash FM – Gestionnaire de Jeux Concours")
        self.geometry("1200x820")
        self.minsize(900, 700)
        self.configure(bg=C_LIGHT)

        self.templates      = load_templates()
        self.club_contacts  = load_club_contacts()
        self.participants   = []
        self.winners        = []
        self.winner_urls    = {}
        self._drawn_phones  = set()   # téléphones déjà tirés (toute la session)
        self._drawn_noms    = set()   # noms normalisés déjà tirés (toute la session)
        self.creds_path     = tk.StringVar(
            value=find_credentials_file() or '')
        self._bypass_6months = tk.BooleanVar(value=False)
        # Initialisés dans _build_step7 — déclarés ici pour que les méthodes
        # d'envoi puissent y accéder sans risque d'AttributeError
        self._club_cc_prenom = [tk.StringVar(), tk.StringVar()]
        self._club_cc_email  = [tk.StringVar(), tk.StringVar()]
        self._init_sms()

        self._build_header()
        self._build_scroll_area()

    # ── En-tête ───────────────────────────────────────────
    def _build_header(self):
        h = tk.Frame(self, bg=C_DARK)
        h.pack(fill=tk.X)
        tk.Label(h, text="FLASH FM", bg=C_DARK, fg=C_RED,
                 font=("", 22, "bold"), pady=12).pack(side=tk.LEFT, padx=20)
        tk.Label(h, text="Gestionnaire de Jeux Concours",
                 bg=C_DARK, fg=C_WHITE, font=("", 12)).pack(side=tk.LEFT, padx=4)
        ColorButton(h, text="🎭  E-Billets Spectacle",
                    command=lambda: SpectacleApp(self),
                    bg="#7B1FA2", fg=C_WHITE, font_size=9).pack(
            side=tk.RIGHT, padx=4)
        ColorButton(h, text="⚽  E-Billets Sports",
                    command=lambda: SportsApp(self),
                    bg="#1A4B8C", fg=C_WHITE, font_size=9).pack(
            side=tk.RIGHT, padx=4)

    # ── Zone défilante ────────────────────────────────────
    def _build_scroll_area(self):
        container = tk.Frame(self, bg=C_LIGHT)
        container.pack(fill=tk.BOTH, expand=True)

        self._canvas = tk.Canvas(container, bg=C_LIGHT, highlightthickness=0)
        sb = ttk.Scrollbar(container, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._inner  = tk.Frame(self._canvas, bg=C_LIGHT)
        self._win_id = self._canvas.create_window(
            (0, 0), window=self._inner, anchor="nw")

        self._cols_frame = tk.Frame(self._inner, bg=C_LIGHT)
        self._cols_frame.pack(fill=tk.X)
        self._cols_frame.columnconfigure(0, weight=1, uniform="halves")
        self._cols_frame.columnconfigure(1, weight=1, uniform="halves")
        self._left_col  = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._right_col = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._left_col.grid(row=0, column=0, sticky="nsew")
        self._right_col.grid(row=0, column=1, sticky="nsew")

        self._inner.bind("<Configure>", self._on_inner_cfg)
        self._canvas.bind("<Configure>", self._on_canvas_cfg)
        self._canvas.bind_all("<MouseWheel>",
            lambda e: self._canvas.yview_scroll(-1*(e.delta//120), "units"))

        self._build_steps()
        tk.Frame(self._inner, bg=C_LIGHT, height=24).pack()

    def _on_inner_cfg(self, _):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_cfg(self, event):
        self._canvas.itemconfig(self._win_id, width=event.width)

    # ── Helpers UI ────────────────────────────────────────
    def _section(self, title, number, color=C_RED):
        parent = getattr(self, '_current_col', self._inner)
        outer = tk.Frame(parent, bg=C_LIGHT)
        outer.pack(fill=tk.X, padx=18, pady=(12, 2))
        hdr = tk.Frame(outer, bg=color)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=f"   {number}   {title}", bg=color, fg=C_WHITE,
                 font=("", 11, "bold"), anchor="w", pady=7).pack(fill=tk.X)
        body = tk.Frame(outer, bg=C_WHITE, bd=1, relief=tk.GROOVE)
        body.pack(fill=tk.X)
        inner = tk.Frame(body, bg=C_WHITE, padx=16, pady=12)
        inner.pack(fill=tk.X)
        return inner

    @staticmethod
    def _btn(parent, text, cmd, color=C_DARK, fg=C_WHITE, font_size=10):
        return ColorButton(parent, text=text, command=cmd,
                           bg=color, fg=fg, font_size=font_size)

    # ── Construction des étapes ───────────────────────────
    def _build_steps(self):
        self._current_col = self._left_col
        self._build_step1()
        self._build_step2()
        self._build_step3()
        self._build_step4()
        self._current_col = self._right_col
        self._build_step5()
        self._build_step6()
        self._build_step7()
        self._build_step_sms("⑧")
        del self._current_col
        self._build_log()

    # ① Paramètres du jeu
    def _build_step1(self):
        f = self._section("Paramètres du jeu", "①")
        self.gv = {}
        for i, (lbl, key, ph) in enumerate([
            ("Nom du jeu :",    "nom_jeu", "Les Années 80, La Tournée"),
            ("Date et heure :", "date",    "samedi 6 juin 2026 à 20h00"),
            ("Lieu :",          "lieu",    "Zénith Limoges Métropole"),
        ]):
            tk.Label(f, text=lbl, bg=C_WHITE, width=18, anchor="w",
                     font=("", 10)).grid(row=i, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=ph)
            self.gv[key] = var
            ttk.Entry(f, textvariable=var, width=52).grid(
                row=i, column=1, sticky="ew", padx=8)

        tk.Label(f, text="Nombre de gagnants :", bg=C_WHITE, width=18,
                 anchor="w", font=("", 10)).grid(row=3, column=0, sticky="w", pady=4)
        self.nb_winners = tk.IntVar(value=5)
        ttk.Spinbox(f, from_=1, to=100, textvariable=self.nb_winners,
                    width=6, font=("", 11)).grid(row=3, column=1, sticky="w", padx=8)
        f.columnconfigure(1, weight=1)

    # ② Fichier CSV
    def _build_step2(self):
        f = self._section("Fichier CSV des participants", "②")
        row = tk.Frame(f, bg=C_WHITE)
        row.pack(fill=tk.X)
        self._btn(row, "📂  Parcourir…", self._pick_csv,
                  color=C_DARK).pack(side=tk.LEFT)
        self.lbl_csv = tk.Label(row, text="Aucun fichier sélectionné",
                                bg=C_WHITE, fg=C_GRAY, font=("", 10, "italic"))
        self.lbl_csv.pack(side=tk.LEFT, padx=12)
        self.lbl_csv_info = tk.Label(f, text="", bg=C_WHITE,
                                     fg=C_GREEN, font=("", 10))
        self.lbl_csv_info.pack(anchor="w", pady=(4, 0))

        # Filtre départements (masqué jusqu'au chargement d'un CSV avec CP)
        self._dept_frame = tk.Frame(f, bg=C_WHITE)
        tk.Label(self._dept_frame, text="Filtrer par département :",
                 bg=C_WHITE, font=("", 10, "bold")).pack(anchor="w", pady=(8, 2))
        cb_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        cb_row.pack(anchor="w")
        self._dept_vars = {}
        for dept in DEPT_FILTER_DEFAULT:
            var = tk.BooleanVar(value=False)
            self._dept_vars[dept] = var
            tk.Checkbutton(cb_row, text=f"Dép. {dept}", variable=var,
                           bg=C_WHITE, font=("", 10),
                           command=self._update_dept_info).pack(side=tk.LEFT, padx=4)
        # Bouton "Tout cocher / Tout décocher"
        btn_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        btn_row.pack(anchor="w", pady=(4, 0))
        self._btn(btn_row, "Tout cocher",   self._dept_check_all,   color=C_GRAY, font_size=9).pack(side=tk.LEFT, padx=(0, 6))
        self._btn(btn_row, "Tout décocher", self._dept_uncheck_all, color=C_GRAY, font_size=9).pack(side=tk.LEFT)
        self.lbl_dept_info = tk.Label(self._dept_frame, text="", bg=C_WHITE,
                                      fg=C_BLUE, font=("", 10))
        self.lbl_dept_info.pack(anchor="w", pady=(4, 0))

    def _dept_check_all(self):
        for v in self._dept_vars.values():
            v.set(True)
        self._update_dept_info()

    def _dept_uncheck_all(self):
        for v in self._dept_vars.values():
            v.set(False)
        self._update_dept_info()

    def _update_dept_info(self):
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        if not selected:
            self.lbl_dept_info.config(text="Aucun filtre — tous les participants inclus")
            return
        pool = apply_dept_filter(self.participants, selected)
        self.lbl_dept_info.config(
            text=f"Dép. {', '.join(sorted(selected))} → {len(pool)} participant(s) éligible(s)")

    def _get_dept_filtered(self):
        """Retourne les participants filtrés par département (ou tous si aucun CP)."""
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        return apply_dept_filter(self.participants, selected)

    def _pick_csv(self):
        path = filedialog.askopenfilename(
            title="Sélectionner le fichier CSV",
            filetypes=[("CSV", "*.csv"), ("Tous", "*.*")])
        if not path:
            return
        try:
            self.participants = parse_csv(path)
            self.lbl_csv.config(text=os.path.basename(path),
                                fg=C_DARK, font=("", 10))
            self.lbl_csv_info.config(
                text=f"✓  {len(self.participants)} participants uniques chargés")
            self._log(f"CSV : {len(self.participants)} participants "
                      f"({os.path.basename(path)})")
            # Afficher le filtre départements seulement si le CSV contient des CP
            has_cp = any(p.get('cp') for p in self.participants)
            if has_cp:
                self._dept_frame.pack(fill=tk.X, pady=(6, 0))
                self._update_dept_info()
            else:
                self._dept_frame.pack_forget()
        except Exception as e:
            messagebox.showerror("Erreur CSV", str(e))

    # ③ Tirage au sort avec vérification d'éligibilité
    def _build_step3(self):
        f = self._section("Tirage au sort", "③")

        # Credentials (partagé avec étape ④)
        creds_row = tk.Frame(f, bg=C_WHITE)
        creds_row.pack(fill=tk.X, pady=(0, 10))
        tk.Label(creds_row, text="Credentials Google :",
                 bg=C_WHITE, font=("", 10)).pack(side=tk.LEFT)
        self._btn(creds_row, "📄  JSON…", self._pick_creds,
                  color="#555", font_size=9).pack(side=tk.LEFT, padx=8)
        _auto = self.creds_path.get()
        self.lbl_creds = tk.Label(
            creds_row,
            text=os.path.basename(_auto) if _auto else "Aucun fichier",
            bg=C_WHITE,
            fg=C_DARK if _auto else C_GRAY,
            font=("", 10, "italic"))
        self.lbl_creds.pack(side=tk.LEFT)

        # Info vérification
        tk.Label(f,
                 text="ℹ  Le tirage vérifie automatiquement les joueurs bannis "
                      "et les gains récents (< 6 mois) via Google Sheets. "
                      "Les gagnants ne sont enregistrés dans l'historique "
                      "qu'au moment de l'export Google Sheets (étape ④).",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 6))

        # Option bypass 6 mois
        bypass_row = tk.Frame(f, bg=C_WHITE)
        bypass_row.pack(fill=tk.X, pady=(0, 4))
        tk.Checkbutton(
            bypass_row,
            text="Ignorer la vérification 6 mois",
            variable=self._bypass_6months,
            bg=C_WHITE, font=("", 10),
            activebackground=C_WHITE,
        ).pack(side=tk.LEFT)
        tk.Label(bypass_row,
                 text="  ➕ Si des gagnants existent déjà : lance un tirage de complément "
                      "(priorité aux gains les plus anciens)",
                 bg=C_WHITE, fg="#888", font=("", 8)).pack(side=tk.LEFT)

        # Boutons tirage
        draw_btn_row = tk.Frame(f, bg=C_WHITE)
        draw_btn_row.pack(fill=tk.X, pady=(4, 0))
        self.btn_draw = self._btn(draw_btn_row, "🎲   LANCER LE TIRAGE",
                                   self._do_draw, color=C_RED, font_size=13)
        self.btn_draw.pack(side=tk.LEFT, pady=(0, 12))
        self.btn_reset_draw = self._btn(draw_btn_row, "🗑  Réinitialiser",
                                         self._reset_draw, color="#888", font_size=10)
        self.btn_reset_draw.pack(side=tk.LEFT, padx=(12, 0), pady=(0, 12))
        self._btn(draw_btn_row, "📂  Recharger",
                  self._reload_draw, color="#5D4037", font_size=10).pack(
                  side=tk.LEFT, padx=(8, 0), pady=(0, 12))

        # Label statut session
        self.lbl_session = tk.Label(f, text="Session : 0 gagnant(s)",
                                     bg=C_WHITE, fg="#888", font=("", 9, "italic"))
        self.lbl_session.pack(anchor="w", pady=(0, 4))

        # Tableau résultats
        cols = ("nom", "prenom", "ville", "email", "telephone")
        self.tree = ttk.Treeview(f, columns=cols, show="headings",
                                  height=7, selectmode="browse")
        hdrs = {"nom": "Nom", "prenom": "Prénom", "ville": "Ville",
                "email": "Email", "telephone": "Téléphone"}
        wids = {"nom": 120, "prenom": 110, "ville": 130,
                "email": 200, "telephone": 120}
        for c in cols:
            self.tree.heading(c, text=hdrs[c])
            self.tree.column(c, width=wids[c], minwidth=50, anchor="w")

        sb = ttk.Scrollbar(f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.X, expand=True)
        sb.pack(side=tk.LEFT, fill=tk.Y)

        self.lbl_draw = tk.Label(f, text="", bg=C_WHITE,
                                  fg=C_GREEN, font=("", 10))
        self.lbl_draw.pack(anchor="w", pady=(8, 0))

    def _pick_creds(self):
        path = filedialog.askopenfilename(
            title="Fichier credentials Google (.json)",
            filetypes=[("JSON", "*.json"), ("Tous", "*.*")])
        if path:
            self.creds_path.set(path)
            self.lbl_creds.config(text=os.path.basename(path),
                                   fg=C_DARK, font=("", 10))
            # Mise à jour du label dans l'étape ④ aussi
            if hasattr(self, 'lbl_creds4'):
                self.lbl_creds4.config(text=os.path.basename(path), fg=C_DARK)

    def _do_draw(self):
        if not self.participants:
            messagebox.showwarning("CSV manquant",
                "Chargez d'abord un fichier CSV (étape ②).")
            return

        n      = self.nb_winners.get()
        bypass = self._bypass_6months.get()

        # ── Détection du mode complément ──────────────────────────────────────
        complement_mode = len(self.winners) > 0 and bypass
        n_needed        = n - len(self.winners) if complement_mode else n

        if complement_mode and n_needed <= 0:
            messagebox.showinfo("Tirage",
                f"La liste contient déjà {len(self.winners)} gagnant(s) sur {n} demandé(s).\n"
                f"Vous pouvez exporter directement.")
            return

        filtered = self._get_dept_filtered()
        if len(filtered) < len(self.participants):
            self._log(f"Filtre départements : {len(filtered)} participant(s) sur "
                      f"{len(self.participants)} après filtrage.")

        if not self.creds_path.get():
            if complement_mode:
                messagebox.showwarning("Credentials manquants",
                    "Le tirage de complément nécessite le fichier credentials Google.")
                return
            if not messagebox.askyesno("Credentials manquants",
                "Aucun fichier credentials Google sélectionné.\n\n"
                "La vérification des éligibilités ne sera PAS effectuée.\n\n"
                "Continuer quand même sans vérification ?"):
                return
            pool = [p for p in filtered if p['email']]
            if n > len(pool):
                messagebox.showwarning("Pas assez de participants",
                    f"Seulement {len(pool)} participants avec email.")
                return
            self.winners = random.sample(pool, n)
            self._drawn_phones = {normalize_phone(w.get('phone', ''))
                                   for w in self.winners
                                   if normalize_phone(w.get('phone', ''))}
            self._drawn_noms   = {normalize(w['nom']) for w in self.winners}
            self._update_winners_tree(self.winners)
            self._update_session_label()
            self._log(f"Tirage simple (sans vérification) : {n} gagnants.")
            return

        if not GSPREAD_OK:
            messagebox.showerror("Module manquant",
                "Installez gspread :\npip install gspread google-auth")
            return

        nom_jeu = self.gv['nom_jeu'].get()

        if complement_mode:
            # ── Tirage de complément ─────────────────────────────────────────
            self.btn_draw.config(state=tk.DISABLED,
                                  text=f"⏳  Tirage de complément ({n_needed} place(s))…")
            self.lbl_draw.config(text="Chargement des données…", fg=C_GRAY)
            self.update()

            existing  = list(self.winners)
            exc_noms  = set(self._drawn_noms)

            def run_complement():
                try:
                    draw_complementary(
                        filtered, n_needed, existing, exc_noms,
                        self.creds_path.get(), nom_jeu,
                        log_cb   = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb  = lambda w: self.after(0,
                                       lambda wl=w: self._draw_done_complement(wl)),
                        error_cb = lambda m: self.after(0, lambda msg=m:
                                       messagebox.showwarning("Tirage de complément", msg)),
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self._log(f"Erreur tirage complément : {e}"))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE"))

            threading.Thread(target=run_complement, daemon=True).start()

        else:
            # ── Tirage normal (dry_run : écriture différée à l'export) ───────
            self.btn_draw.config(state=tk.DISABLED, text="⏳  Tirage en cours…")
            self.lbl_draw.config(text="Vérification des éligibilités en cours…",
                                  fg=C_GRAY)
            self.update()

            def run():
                try:
                    draw_with_checks(
                        filtered, n,
                        self.creds_path.get(), nom_jeu,
                        log_cb        = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb       = lambda w: self.after(0, lambda wl=w: self._draw_done(wl)),
                        error_cb      = lambda m: self.after(0, lambda msg=m:
                                           messagebox.showwarning("Tirage incomplet", msg)),
                        bypass_6months = bypass,
                        dry_run        = True,
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self._log(f"Erreur tirage : {e}"))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE"))

            threading.Thread(target=run, daemon=True).start()

    def _draw_done(self, winners):
        """Fin du tirage normal : remplace la liste des gagnants."""
        self.winners = winners
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in winners}
        self._update_winners_tree(winners)
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE")
        self.lbl_draw.config(
            text=f"✓  {len(winners)} gagnant(s) — à enregistrer via l'export ④",
            fg=C_GREEN)
        self._log(f"Tirage terminé : {len(winners)} gagnant(s) (en attente d'export).")

    def _draw_done_complement(self, new_winners):
        """Fin du tirage de complément : ajoute à la liste existante."""
        self.winners.extend(new_winners)
        self._drawn_phones.update(normalize_phone(w.get('phone', ''))
                                   for w in new_winners
                                   if normalize_phone(w.get('phone', '')))
        self._drawn_noms.update(normalize(w['nom']) for w in new_winners)
        self._update_winners_tree(self.winners)
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE")
        self.lbl_draw.config(
            text=f"✓  {len(self.winners)} gagnant(s) au total — à enregistrer via l'export ④",
            fg=C_GREEN)
        self._log(f"Complément : +{len(new_winners)} gagnant(s), "
                  f"total {len(self.winners)} (en attente d'export).")

    def _reload_draw(self):
        """Recharge les gagnants du dernier tirage exporté depuis le cache local."""
        data = load_draw_cache(self.DRAW_CACHE)
        if not data or not data.get('winners'):
            messagebox.showinfo("Aucun cache",
                "Aucun tirage précédent trouvé.\n"
                "Le cache est créé automatiquement après chaque export Google Sheets.",
                parent=self)
            return
        nom  = data.get('nom_jeu', '?')
        n    = len(data['winners'])
        dt   = data.get('exported_at', '')[:16].replace('T', ' ')
        if not messagebox.askyesno("Recharger le tirage",
                f"Recharger le tirage de :\n« {nom} »\n"
                f"({n} gagnant(s) exporté(s) le {dt})\n\n"
                f"Les gagnants actuels seront remplacés.", parent=self):
            return
        self.winners     = data['winners']
        self.winner_urls = data.get('winner_urls', {})
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in self.winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in self.winners}
        self._update_winners_tree(self.winners)
        self._update_session_label()
        self.lbl_draw.config(
            text=f"✓  {n} gagnant(s) rechargés (exporté le {dt})", fg=C_GREEN)
        self._log(f"Cache rechargé : {n} gagnant(s) pour « {nom} ».")

    def _reset_draw(self):
        """Réinitialise la session de tirage (efface tous les gagnants)."""
        if self.winners:
            if not messagebox.askyesno("Réinitialiser",
                    f"Effacer les {len(self.winners)} gagnant(s) actuels ?\n"
                    f"(ils ne seront PAS enregistrés dans l'historique)"):
                return
        self.winners       = []
        self.winner_urls   = {}
        self._drawn_phones = set()
        self._drawn_noms   = set()
        self._update_winners_tree([])
        self._update_session_label()
        self.lbl_draw.config(text="", fg=C_GREEN)
        self._log("Session de tirage réinitialisée.")

    def _update_session_label(self):
        """Met à jour le compteur de la session de tirage."""
        n   = len(self.winners)
        tgt = self.nb_winners.get() if hasattr(self, 'nb_winners') else '?'
        self.lbl_session.config(
            text=f"Session : {n} gagnant(s)",
            fg=C_GREEN if n >= tgt else "#888")

    def _update_winners_tree(self, winners):
        self.tree.delete(*self.tree.get_children())
        for w in winners:
            self.tree.insert("", tk.END, values=(
                w['nom'], w['prenom'], w.get('ville', ''),
                w['email'], format_phone(w['phone'])
            ))

    # ④ Export Google Sheets
    def _build_step4(self):
        f = self._section("Export Google Sheets", "④", color="#1A6B35")

        # Affichage du fichier credentials (sélectionné en étape ③)
        row0 = tk.Frame(f, bg=C_WHITE)
        row0.pack(fill=tk.X)
        tk.Label(row0, text="Credentials :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self.lbl_creds4 = tk.Label(row0,
            text="(sélectionner en étape ③)",
            bg=C_WHITE, fg=C_GRAY, font=("", 10, "italic"))
        self.lbl_creds4.pack(side=tk.LEFT, padx=8)

        # Choix Spectacle / Match
        self._export_type = tk.StringVar(value="spectacle")
        row1 = tk.Frame(f, bg=C_WHITE)
        row1.pack(fill=tk.X, pady=(8, 0))
        tk.Label(row1, text="Type :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        tk.Radiobutton(row1, text="Spectacle (nouvel onglet)",
                       variable=self._export_type, value="spectacle",
                       bg=C_WHITE, font=("", 10),
                       command=self._on_export_type_change).pack(side=tk.LEFT, padx=(6, 16))
        tk.Radiobutton(row1, text="Match (onglet existant)",
                       variable=self._export_type, value="match",
                       bg=C_WHITE, font=("", 10),
                       command=self._on_export_type_change).pack(side=tk.LEFT)

        # Frame visible uniquement pour "Match" : sélection de l'onglet
        self._match_frame = tk.Frame(f, bg=C_WHITE)
        tk.Label(self._match_frame, text="Onglet destination :",
                 bg=C_WHITE, font=("", 10)).pack(side=tk.LEFT)
        self._match_tab_var = tk.StringVar()
        self._match_tab_combo = ttk.Combobox(self._match_frame,
                                              textvariable=self._match_tab_var,
                                              state="readonly", width=30, font=("", 10))
        self._match_tab_combo.pack(side=tk.LEFT, padx=6)
        self._match_tab_combo.bind("<<ComboboxSelected>>",
            lambda e: self._on_match_tab_changed(self._match_tab_var.get()))
        self._btn(self._match_frame, "🔄 Actualiser",
                  self._load_sheet_tabs, color="#444",
                  font_size=9).pack(side=tk.LEFT, padx=4)

        self._btn(f, "📊   EXPORTER VERS GOOGLE SHEETS",
                  self._do_sheets, color="#1A6B35",
                  font_size=11).pack(anchor="w", pady=(10, 4))
        self._btn(f, "📥 Charger depuis Sheets",
                  self._import_from_sheet, color="#5D4037",
                  font_size=10).pack(anchor="w", pady=(0, 4))

        self.lbl_sheets = tk.Label(f, text="", bg=C_WHITE,
                                    fg=C_GREEN, font=("", 10))
        self.lbl_sheets.pack(anchor="w")

    def _import_from_sheet(self):
        if not self.creds_path.get():
            messagebox.showwarning("Credentials manquants",
                "Sélectionnez le fichier credentials Google (étape ③).")
            return
        export_type = self._export_type.get()
        if export_type == "match":
            tab_name = self._match_tab_var.get()
            if not tab_name:
                messagebox.showwarning("Onglet manquant",
                    "Sélectionnez d'abord l'onglet dans la liste (Match).")
                return
        else:
            nom_jeu = self.gv['nom_jeu'].get()
            MOIS_FR = ["janvier","février","mars","avril","mai","juin",
                       "juillet","août","septembre","octobre","novembre","décembre"]
            now     = datetime.now()
            tab_name = f"{nom_jeu[:45]} {MOIS_FR[now.month - 1]} {now.year}"
        if not messagebox.askyesno("Charger depuis Sheets",
                f"Recharger les gagnants depuis l'onglet :\n« {tab_name} »\n\n"
                f"Les gagnants actuels seront remplacés."):
            return
        self.lbl_sheets.config(text="⏳  Chargement…", fg=C_GRAY)
        self.update()

        def run():
            try:
                sh   = _sheets_client(self.creds_path.get())
                ws   = sh.worksheet(tab_name)
                rows = ws.get_all_values()
                hdr_idx = None
                for i, row in enumerate(rows):
                    if len(row) >= 3 and row[0].strip() == "Nom" and row[2].strip() in ("Email", "email", "Ville"):
                        hdr_idx = i
                        break
                    if len(row) >= 4 and row[0].strip() == "Nom" and "mail" in (row[3].lower() if len(row) > 3 else ""):
                        hdr_idx = i
                        break
                if hdr_idx is None:
                    self.after(0, lambda: self.lbl_sheets.config(
                        text="✗  Impossible de trouver les en-têtes dans cet onglet.", fg=C_RED))
                    return
                winners = []
                winner_urls = {}
                hdr = [h.strip().lower() for h in rows[hdr_idx]]
                def col(name):
                    for i, h in enumerate(hdr):
                        if name in h:
                            return i
                    return None
                i_nom    = col("nom")    or 0
                i_prenom = col("prénom") or col("prenom") or 1
                i_email  = col("email")  or col("mail")   or 2
                i_phone  = col("tél")    or col("tel")    or col("phone") or 3
                i_ville  = col("ville")  or 4
                i_lien   = col("lien")   or col("billet") or None
                for row in rows[hdr_idx + 1:]:
                    if not row or not (row[i_nom] if i_nom < len(row) else '').strip():
                        continue
                    nom    = row[i_nom].strip()    if i_nom    < len(row) else ''
                    prenom = row[i_prenom].strip() if i_prenom < len(row) else ''
                    email  = row[i_email].strip()  if i_email  < len(row) else ''
                    phone  = row[i_phone].strip()  if i_phone  < len(row) else ''
                    ville  = row[i_ville].strip()  if i_ville  < len(row) else ''
                    lien   = row[i_lien].strip()   if i_lien is not None and i_lien < len(row) else ''
                    if not nom and not email:
                        continue
                    w = {'nom': nom, 'prenom': prenom, 'email': email,
                         'phone': phone, 'ville': ville}
                    winners.append(w)
                    if lien:
                        winner_urls[email] = lien
                n = len(winners)
                self.winners     = winners
                self.winner_urls = winner_urls
                self._drawn_phones = {normalize_phone(w.get('phone',''))
                                       for w in winners
                                       if normalize_phone(w.get('phone',''))}
                self._drawn_noms   = {normalize(w['nom']) for w in winners}
                self.after(0, lambda: self._update_winners_tree(self.winners))
                self.after(0, lambda: self._update_session_label())
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✓  {n} gagnant(s) rechargé(s) depuis « {tab_name} ».", fg=C_GREEN))
                self.after(0, lambda: self._log(
                    f"Import Sheets : {n} gagnant(s) rechargé(s) depuis « {tab_name} »."))
            except Exception as e:
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✗  Erreur : {e}", fg=C_RED))

        threading.Thread(target=run, daemon=True).start()

    def _on_export_type_change(self):
        if self._export_type.get() == "match":
            self._match_frame.pack(fill=tk.X, pady=(4, 0))
            if not self._match_tab_combo['values']:
                self._load_sheet_tabs()
        else:
            self._match_frame.pack_forget()

    def _load_sheet_tabs(self):
        if not self.creds_path.get():
            messagebox.showwarning("Credentials manquants",
                "Sélectionnez le fichier credentials Google (étape ③).")
            return
        if not GSPREAD_OK:
            return
        try:
            sh   = _sheets_client(self.creds_path.get())
            tabs = [ws.title for ws in sh.worksheets()]
            self._match_tab_combo['values'] = tabs
            if tabs and not self._match_tab_var.get():
                self._match_tab_var.set(tabs[0])
                self._on_match_tab_changed(tabs[0])
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible de charger les onglets :\n{e}")

    def _do_sheets(self):
        if not self.winners:
            messagebox.showwarning("Tirage manquant",
                "Effectuez d'abord le tirage (étape ③).")
            return
        if not self.creds_path.get():
            messagebox.showwarning("Credentials manquants",
                "Sélectionnez le fichier credentials Google (étape ③).")
            return
        if not GSPREAD_OK:
            messagebox.showerror("Module manquant",
                "pip install gspread google-auth")
            return

        game_info   = {k: v.get() for k, v in self.gv.items()}
        export_type = self._export_type.get()

        if export_type == "match":
            tab_name = self._match_tab_var.get()
            if not tab_name:
                messagebox.showwarning("Onglet manquant",
                    "Sélectionnez l'onglet de destination pour le match.")
                return
            msg_ok = f"✓  Tableau ajouté dans l'onglet « {tab_name} »"
            msg_log = f"Google Sheets : tableau ajouté dans « {tab_name} »"
        else:
            nom_jeu  = self.gv['nom_jeu'].get()
            MOIS_FR  = ["janvier","février","mars","avril","mai","juin",
                        "juillet","août","septembre","octobre","novembre","décembre"]
            now      = datetime.now()
            mois_an  = f"{MOIS_FR[now.month - 1]} {now.year}"
            tab_name = f"{nom_jeu[:45]} {mois_an}"
            msg_ok   = f"✓  Onglet « {tab_name} » créé"
            msg_log  = f"Google Sheets : onglet « {tab_name} » créé"

        self.lbl_sheets.config(text="⏳  Export en cours…", fg=C_GRAY)
        self.update()

        nom_jeu_export = self.gv['nom_jeu'].get()
        winners_to_reg = list(self.winners)

        def run():
            try:
                sh = _sheets_client(self.creds_path.get())
                if export_type == "match":
                    url = export_to_sheets_match(self.creds_path.get(), tab_name,
                                                 self.winners, game_info)
                else:
                    url = export_to_sheets(self.creds_path.get(), tab_name,
                                           self.winners, game_info)
                self.after(0, lambda: self.lbl_sheets.config(text=msg_ok, fg=C_GREEN))
                self.after(0, lambda: self._log(f"{msg_log} → {url}"))

                # ── Enregistrement des gagnants dans « liste des gagnants » ──
                self.after(0, lambda: self._log(
                    "⏳  Enregistrement dans « liste des gagnants »…"))
                col_inserted = [False]
                for w in winners_to_reg:
                    try:
                        register_winner_in_history(sh, w, nom_jeu_export, col_inserted)
                    except Exception as ex:
                        self.after(0, lambda err=str(ex): self._log(
                            f"⚠  Historique : {err}"))
                self.after(0, lambda: self._log(
                    f"✓  {len(winners_to_reg)} gagnant(s) enregistré(s) dans "
                    f"« liste des gagnants »."))
                save_draw_cache(self.DRAW_CACHE, winners_to_reg,
                                self.winner_urls, nom_jeu_export)

            except Exception as e:
                err = str(e)
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✗  Erreur : {err}", fg=C_RED))
                self.after(0, lambda: self._log(f"Erreur Sheets : {err}"))

        threading.Thread(target=run, daemon=True).start()

    # ⑤ Modèle d'email
    def _build_step5(self):
        f = self._section("Modèle d'email", "⑤", color=C_BLUE)
        row = tk.Frame(f, bg=C_WHITE)
        row.pack(fill=tk.X)
        tk.Label(row, text="Modèle :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self.tpl_var   = tk.StringVar()
        self.tpl_combo = ttk.Combobox(row, textvariable=self.tpl_var,
                                       state="readonly", width=36, font=("", 10))
        self.tpl_combo.pack(side=tk.LEFT, padx=8)
        self._refresh_templates()
        tpl_btns = tk.Frame(f, bg=C_WHITE)
        tpl_btns.pack(fill=tk.X, pady=(4, 0))
        self._btn(tpl_btns, "＋ Nouveau",   self._tpl_new,
                  color="#444", font_size=9).pack(side=tk.LEFT, padx=2)
        self._btn(tpl_btns, "✏  Modifier",  self._tpl_edit,
                  color="#444", font_size=9).pack(side=tk.LEFT, padx=2)
        self._btn(tpl_btns, "🗑  Supprimer", self._tpl_del,
                  color=C_RED,  font_size=9).pack(side=tk.LEFT, padx=2)

    def _refresh_templates(self):
        names = [t['name'] for t in self.templates]
        self.tpl_combo['values'] = names
        if names and not self.tpl_var.get():
            self.tpl_var.set(names[0])

    def _get_tpl(self):
        name = self.tpl_var.get()
        return next((t for t in self.templates if t['name'] == name), None)

    def _tpl_new(self):
        def on_save(tpl):
            self.templates.append(tpl)
            save_templates(self.templates)
            self._refresh_templates()
            self.tpl_var.set(tpl['name'])
            self._log(f"Modèle « {tpl['name']} » créé.")
        TemplateEditor(self, on_save=on_save)

    def _tpl_edit(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Sélection", "Sélectionnez un modèle.")
            return
        def on_save(updated):
            idx = self.templates.index(tpl)
            self.templates[idx] = updated
            save_templates(self.templates)
            self._refresh_templates()
            self.tpl_var.set(updated['name'])
            self._log(f"Modèle « {updated['name']} » mis à jour.")
        TemplateEditor(self, template=tpl, on_save=on_save)

    def _tpl_del(self):
        tpl = self._get_tpl()
        if not tpl:
            return
        if messagebox.askyesno("Supprimer",
                f"Supprimer le modèle « {tpl['name']} » ?"):
            self.templates.remove(tpl)
            save_templates(self.templates)
            self._refresh_templates()
            self._log(f"Modèle « {tpl['name']} » supprimé.")

    # ⑥ Envoi
    def _build_step6(self):
        f = self._section("Envoi des emails", "⑥", color="#6D3B8A")
        row = tk.Frame(f, bg=C_WHITE)
        row.pack(fill=tk.X)
        self._btn(row, f"📧   Test → {TEST_EMAIL}",
                  self._send_test, color=C_BLUE,
                  font_size=11).pack(side=tk.LEFT, padx=(0, 12))
        self._btn(row, "🚀   Envoyer aux gagnants",
                  self._send_all, color=C_GREEN,
                  font_size=11).pack(side=tk.LEFT)
        self.lbl_send = tk.Label(f, text="", bg=C_WHITE,
                                  fg=C_GREEN, font=("", 10))
        self.lbl_send.pack(anchor="w", pady=(8, 0))

    def _variables(self, prenom="Pascal", nom="Thomas"):
        d = {k: v.get() for k, v in self.gv.items()}
        d["prenom"] = prenom
        d["nom"]    = nom
        return d

    def _send_test(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.")
            return

        # Un seul mail de test : utilise le 1er gagnant si disponible,
        # sinon les valeurs par défaut
        if self.winners:
            w = self.winners[0]
            v = self._variables(prenom=w['prenom'], nom=w['nom'])
        else:
            w = None
            v = self._variables()

        self.lbl_send.config(text="⏳  Envoi du mail de test…", fg=C_GRAY)
        self.update()

        def run():
            subject = f"[TEST] {apply_vars(tpl['subject'], v)}"
            html    = apply_vars(tpl['html'],  v)
            plain   = apply_vars(tpl['plain'], v)
            name    = f"{w['prenom']} {w['nom']}" if w else "test"
            try:
                send_smtp(TEST_EMAIL, subject, html, plain)
                self.after(0, lambda: self._log(
                    f"✓  Test ({name}) → {TEST_EMAIL}"))
                def finish_ok():
                    self.lbl_send.config(
                        text=f"✓  Mail de test envoyé à {TEST_EMAIL}", fg=C_GREEN)
                    messagebox.showinfo("Test envoyé",
                        f"Mail de test envoyé à {TEST_EMAIL}\n(sujet préfixé [TEST])")
                self.after(0, finish_ok)
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self._log(f"✗  Erreur SMTP : {err}"))
                def finish_err():
                    self.lbl_send.config(text=f"✗  Erreur SMTP : {err}", fg=C_RED)
                    messagebox.showerror("Erreur SMTP", err)
                self.after(0, finish_err)

        threading.Thread(target=run, daemon=True).start()

    def _send_all(self):
        if not self.winners:
            messagebox.showwarning("Tirage", "Effectuez d'abord le tirage (③).")
            return
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.")
            return
        no_email = [w for w in self.winners if not w['email']]
        if no_email:
            noms = ", ".join(f"{w['prenom']} {w['nom']}" for w in no_email)
            if not messagebox.askyesno("Emails manquants",
                    f"Sans email :\n{noms}\n\nContinuer ?"):
                return
        if not messagebox.askyesno("Confirmation",
                f"Envoyer {len(self.winners)} emails aux gagnants ?"):
            return

        self.lbl_send.config(text="⏳  Envoi en cours…", fg=C_GRAY)
        self.update()

        def run():
            ok, errs = 0, []
            for w in self.winners:
                if not w['email']:
                    continue
                v       = self._variables(prenom=w['prenom'], nom=w['nom'])
                subject = apply_vars(tpl['subject'], v)
                html    = apply_vars(tpl['html'],    v)
                plain   = apply_vars(tpl['plain'],   v)
                try:
                    send_smtp(w['email'], subject, html, plain)
                    ok += 1
                    ww = dict(w)
                    self.after(0, lambda x=ww: self._log(
                        f"✓  {x['prenom']} {x['nom']} → {x['email']}"))
                except Exception as e:
                    errs.append(w['email'])
                    ww, ee = dict(w), str(e)
                    self.after(0, lambda x=ww, err=ee: self._log(
                        f"✗  {x['email']} : {err}"))
            msg   = f"✓  {ok} email(s) envoyé(s)"
            if errs:
                msg += f"  —  {len(errs)} erreur(s)"
            color = C_GREEN if not errs else C_RED
            self.after(0, lambda: self.lbl_send.config(text=msg, fg=color))
            self.after(0, lambda: self._log(
                f"Envoi : {ok} OK, {len(errs)} erreur(s)"))

        threading.Thread(target=run, daemon=True).start()

    # ⑦ Mail au responsable du club (visible uniquement en mode Match)
    def _build_step7(self):
        C_MATCH = "#8B4513"  # brun/marron pour distinguer cette section
        f = self._section("Mail au responsable du club", "⑦", color=C_MATCH)

        tk.Label(f,
                 text="Uniquement pour les matchs. Configurez ici le contact du club "
                      "sélectionné en étape ④ et envoyez-lui la liste des gagnants.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 8))

        # ── Champs contact principal ─────────────────────────────────────────
        grid = tk.Frame(f, bg=C_WHITE)
        grid.pack(fill=tk.X)

        tk.Label(grid, text="Prénom du contact :", bg=C_WHITE,
                 font=("", 10)).grid(row=0, column=0, sticky="w", pady=3)
        self._club_contact_prenom = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_contact_prenom,
                 width=28, font=("", 10)).grid(row=0, column=1, sticky="w", padx=8)

        tk.Label(grid, text="Email du contact :", bg=C_WHITE,
                 font=("", 10)).grid(row=1, column=0, sticky="w", pady=3)
        self._club_contact_email = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_contact_email,
                 width=36, font=("", 10)).grid(row=1, column=1, sticky="w", padx=8)

        # Champs CC (2 personnes supplémentaires en copie)
        tk.Label(grid, text="CC 1 – Prénom :", bg=C_WHITE,
                 font=("", 10)).grid(row=2, column=0, sticky="w", pady=(6, 2))
        self._club_cc_prenom[0] = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_cc_prenom[0],
                 width=36, font=("", 10)).grid(row=2, column=1, sticky="w", padx=8)
        tk.Label(grid, text="CC 1 – Email :", bg=C_WHITE,
                 font=("", 10)).grid(row=3, column=0, sticky="w", pady=(0, 4))
        self._club_cc_email[0] = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_cc_email[0],
                 width=36, font=("", 10)).grid(row=3, column=1, sticky="w", padx=8)

        tk.Label(grid, text="CC 2 – Prénom :", bg=C_WHITE,
                 font=("", 10)).grid(row=4, column=0, sticky="w", pady=(2, 2))
        self._club_cc_prenom[1] = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_cc_prenom[1],
                 width=36, font=("", 10)).grid(row=4, column=1, sticky="w", padx=8)
        tk.Label(grid, text="CC 2 – Email :", bg=C_WHITE,
                 font=("", 10)).grid(row=5, column=0, sticky="w", pady=(0, 4))
        self._club_cc_email[1] = tk.StringVar()
        tk.Entry(grid, textvariable=self._club_cc_email[1],
                 width=36, font=("", 10)).grid(row=5, column=1, sticky="w", padx=8)

        # Bouton mémoriser
        self._btn(grid, "💾  Mémoriser pour ce club",
                  self._save_club_contact, color="#555",
                  font_size=9).grid(row=0, column=2, rowspan=6, padx=(12, 0))

        # ── Boutons envoi ────────────────────────────────────────────────────
        row_btns = tk.Frame(f, bg=C_WHITE)
        row_btns.pack(fill=tk.X, pady=(10, 0))
        self._btn(row_btns, f"📧   Test → {TEST_EMAIL}",
                  self._send_club_test, color=C_BLUE,
                  font_size=11).pack(side=tk.LEFT, padx=(0, 12))
        self._btn(row_btns, "🚀   Envoyer au responsable",
                  self._send_club_real, color=C_MATCH,
                  font_size=11).pack(side=tk.LEFT)

        self.lbl_club_send = tk.Label(f, text="", bg=C_WHITE,
                                       fg=C_GREEN, font=("", 10))
        self.lbl_club_send.pack(anchor="w", pady=(8, 0))

    def _on_match_tab_changed(self, tab_name):
        """Appelé quand l'onglet match change en ④ : charge le contact mémorisé."""
        contact = self.club_contacts.get(tab_name, {})
        self._club_contact_prenom.set(contact.get('prenom', ''))
        self._club_contact_email.set(contact.get('email', ''))
        cc = contact.get('cc', [{}, {}])
        while len(cc) < 2:
            cc.append({})
        self._club_cc_prenom[0].set(cc[0].get('prenom', ''))
        self._club_cc_email[0].set(cc[0].get('email', ''))
        self._club_cc_prenom[1].set(cc[1].get('prenom', ''))
        self._club_cc_email[1].set(cc[1].get('email', ''))

    def _save_club_contact(self):
        tab = self._match_tab_var.get()
        if not tab:
            messagebox.showwarning("Onglet manquant",
                "Sélectionnez d'abord l'onglet match en étape ④.")
            return
        cc_list = []
        for i in range(2):
            p = self._club_cc_prenom[i].get().strip()
            e = self._club_cc_email[i].get().strip()
            if p or e:
                cc_list.append({'prenom': p, 'email': e})
            else:
                cc_list.append({})
        self.club_contacts[tab] = {
            'prenom': self._club_contact_prenom.get().strip(),
            'email':  self._club_contact_email.get().strip(),
            'cc':     cc_list,
        }
        save_club_contacts(self.club_contacts)
        self._log(f"Contact mémorisé pour « {tab} » : "
                  f"{self.club_contacts[tab]['prenom']} "
                  f"<{self.club_contacts[tab]['email']}>")
        messagebox.showinfo("Mémorisé",
            f"Contact enregistré pour l'onglet « {tab} ».")

    def _get_club_email_data(self):
        prenom  = self._club_contact_prenom.get().strip()
        email   = self._club_contact_email.get().strip()
        nom_jeu = self.gv['nom_jeu'].get().strip()
        # Adresses CC non vides
        cc_emails = [
            self._club_cc_email[i].get().strip()
            for i in range(2)
            if self._club_cc_email[i].get().strip()
        ]
        return prenom, email, nom_jeu, cc_emails

    def _send_club_test(self):
        prenom, _email, nom_jeu, cc_emails = self._get_club_email_data()
        if not prenom:
            messagebox.showwarning("Contact incomplet",
                "Saisissez le prénom du contact.")
            return
        subject, html, plain = build_club_email(prenom, nom_jeu, self.winners)
        subject = f"[TEST] {subject}"
        self.lbl_club_send.config(text="⏳  Envoi du mail de test…", fg=C_GRAY)
        self.update()

        def run():
            try:
                send_smtp(TEST_EMAIL, subject, html, plain, cc_addrs=cc_emails)
                self.after(0, lambda: self._log(
                    f"✓  Test mail club → {TEST_EMAIL}"))
                def ok():
                    self.lbl_club_send.config(
                        text=f"✓  Mail de test envoyé à {TEST_EMAIL}", fg=C_GREEN)
                    messagebox.showinfo("Test envoyé",
                        f"Mail de test envoyé à {TEST_EMAIL}\n(sujet préfixé [TEST])")
                self.after(0, ok)
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self._log(f"✗  Erreur SMTP club : {err}"))
                def ko():
                    self.lbl_club_send.config(
                        text=f"✗  Erreur SMTP : {err}", fg=C_RED)
                    messagebox.showerror("Erreur SMTP", err)
                self.after(0, ko)

        threading.Thread(target=run, daemon=True).start()

    def _send_club_real(self):
        prenom, email, nom_jeu, cc_emails = self._get_club_email_data()
        if not prenom or not email:
            messagebox.showwarning("Contact incomplet",
                "Saisissez le prénom et l'email du contact.")
            return
        cc_info = f"\nCC : {', '.join(cc_emails)}" if cc_emails else ""
        if not messagebox.askyesno("Confirmation",
                f"Envoyer la liste des gagnants à :\n{prenom} <{email}>{cc_info} ?"):
            return
        subject, html, plain = build_club_email(prenom, nom_jeu, self.winners)
        self.lbl_club_send.config(text="⏳  Envoi en cours…", fg=C_GRAY)
        self.update()

        def run():
            try:
                send_smtp(email, subject, html, plain, cc_addrs=cc_emails)
                dest = email + (f" + {len(cc_emails)} en CC" if cc_emails else "")
                self.after(0, lambda: self._log(
                    f"✓  Mail club envoyé → {dest}"))
                def ok():
                    self.lbl_club_send.config(
                        text=f"✓  Mail envoyé à {dest}", fg=C_GREEN)
                    messagebox.showinfo("Envoyé",
                        f"Mail envoyé à {prenom} <{email}>")
                self.after(0, ok)
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self._log(f"✗  Erreur SMTP club : {err}"))
                def ko():
                    self.lbl_club_send.config(
                        text=f"✗  Erreur SMTP : {err}", fg=C_RED)
                    messagebox.showerror("Erreur SMTP", err)
                self.after(0, ko)

        threading.Thread(target=run, daemon=True).start()

    # Journal
    def _build_log(self):
        f = self._section("Journal", "📋", color="#555")
        self.log = scrolledtext.ScrolledText(
            f, height=10, wrap=tk.WORD,
            bg="#1C1C1E", fg="#D4D4D4",
            font=("Courier", 10), insertbackground=C_WHITE)
        self.log.pack(fill=tk.BOTH, expand=True)
        self.log.config(state=tk.DISABLED)

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log.config(state=tk.NORMAL)
        self.log.insert(tk.END, f"[{ts}]  {msg}\n")
        self.log.see(tk.END)
        self.log.config(state=tk.DISABLED)


# ══════════════════════════════════════════════════════════
#  Clubs data & Dropbox utilities (Sports variant)
# ══════════════════════════════════════════════════════════

DEFAULT_ROOT       = "/Users/pascal/Dropbox/Billets"  # remplacé par la config si disponible
SPORTS_CONFIG_PATH = os.path.join(BASE_DIR, "flashfm_sports.json")


def load_clubs():
    if os.path.exists(CLUBS_PATH):
        with open(CLUBS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_clubs(clubs):
    with open(CLUBS_PATH, 'w', encoding='utf-8') as f:
        json.dump(clubs, f, ensure_ascii=False, indent=2)


def load_sports_config():
    if os.path.exists(SPORTS_CONFIG_PATH):
        with open(SPORTS_CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_sports_config(cfg):
    with open(SPORTS_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_spectacle_config():
    if os.path.exists(SPECTACLE_CONFIG_PATH):
        with open(SPECTACLE_CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_spectacle_config(cfg):
    with open(SPECTACLE_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def load_events():
    if os.path.exists(EVENTS_PATH):
        with open(EVENTS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_events(events):
    with open(EVENTS_PATH, 'w', encoding='utf-8') as f:
        json.dump(events, f, ensure_ascii=False, indent=2)


def find_credentials_file():
    """Cherche automatiquement un fichier service account Google dans BASE_DIR."""
    try:
        for fname in sorted(os.listdir(BASE_DIR)):
            if not fname.endswith('.json'):
                continue
            path = os.path.join(BASE_DIR, fname)
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if data.get('type') == 'service_account':
                return path
    except Exception:
        pass
    return None


# ── OAuth Dropbox (refresh token permanent) ──────────────────────────────────

def dropbox_get_auth_url(app_key):
    """Retourne l'URL d'autorisation OAuth2 Dropbox (offline = refresh token)."""
    return (f"https://www.dropbox.com/oauth2/authorize"
            f"?client_id={app_key}&response_type=code&token_access_type=offline")


def dropbox_exchange_code(app_key, app_secret, code):
    """Échange le code d'autorisation contre access_token + refresh_token."""
    import urllib.request, urllib.parse, urllib.error as _ue, base64, ssl
    _ssl_ctx = ssl.create_default_context()
    _ssl_ctx.check_hostname = False
    _ssl_ctx.verify_mode = ssl.CERT_NONE
    credentials = base64.b64encode(f"{app_key}:{app_secret}".encode()).decode()
    data = urllib.parse.urlencode({
        'code': code.strip(),
        'grant_type': 'authorization_code',
    }).encode()
    req = urllib.request.Request(
        'https://api.dropbox.com/oauth2/token',
        data=data,
        headers={'Authorization': f'Basic {credentials}',
                 'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST')
    with urllib.request.urlopen(req, timeout=20, context=_ssl_ctx) as r:
        return json.loads(r.read())


def dropbox_refresh_access_token(app_key, app_secret, refresh_token):
    """Obtient un nouvel access token à partir du refresh token (ne expire pas)."""
    import urllib.request, urllib.parse, urllib.error as _ue, base64, ssl
    _ssl_ctx = ssl.create_default_context()
    _ssl_ctx.check_hostname = False
    _ssl_ctx.verify_mode = ssl.CERT_NONE
    credentials = base64.b64encode(f"{app_key}:{app_secret}".encode()).decode()
    data = urllib.parse.urlencode({
        'refresh_token': refresh_token,
        'grant_type': 'refresh_token',
    }).encode()
    req = urllib.request.Request(
        'https://api.dropbox.com/oauth2/token',
        data=data,
        headers={'Authorization': f'Basic {credentials}',
                 'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST')
    with urllib.request.urlopen(req, timeout=20, context=_ssl_ctx) as r:
        resp = json.loads(r.read())
    return resp['access_token']


def _get_dropbox_root(configured_root=None):
    """Détecte la racine locale Dropbox.
    Essaie dans l'ordre :
      1. ~/.dropbox/info.json  (ancien style)
      2. ~/Library/CloudStorage/Dropbox  (macOS 12.3+ / nouveau style)
      3. Extrait du chemin configuré (remonte jusqu'au dossier 'Dropbox')
    """
    for candidate in (
        os.path.expanduser("~/.dropbox/info.json"),
        os.path.expanduser("~/.dropbox/instance1/info.json"),
    ):
        try:
            with open(candidate, encoding='utf-8') as f:
                data = json.load(f)
            path = (data.get('personal', {}).get('path') or
                    data.get('business', {}).get('path'))
            if path:
                return path
        except Exception:
            pass
    # macOS nouveau style (CloudStorage)
    cs_path = os.path.expanduser("~/Library/CloudStorage/Dropbox")
    if os.path.isdir(cs_path):
        return cs_path
    # Fallback : extraire depuis le chemin configuré ou DEFAULT_ROOT
    ref = configured_root or DEFAULT_ROOT
    parts = os.path.normpath(ref).split(os.sep)
    for i, part in enumerate(parts):
        if part.lower() == 'dropbox':
            joined = os.sep.join(parts[:i + 1])
            return joined if joined else os.sep
    return None


def local_to_dropbox_api_path(local_path, configured_root=None):
    """Convertit un chemin local en chemin API Dropbox (/Billets/xxx/...)."""
    dbx_root = _get_dropbox_root(configured_root)
    if not dbx_root:
        return None
    norm_local = os.path.normpath(local_path)
    norm_root  = os.path.normpath(dbx_root)
    # Comparaison insensible à la casse (macOS case-insensitive)
    if norm_local.lower().startswith(norm_root.lower() + os.sep.lower()):
        rel = norm_local[len(norm_root):]  # garde la casse réelle
        return rel.replace(os.sep, '/')    # commence déjà par '/'
    return None


def get_or_create_dropbox_link(token, api_path):
    """
    Récupère ou crée un lien de partage public Dropbox.
    Lève une exception avec un message clair en cas d'échec.
    """
    import urllib.request, urllib.error as _ue, ssl

    # Contourne les problèmes de certificats SSL sur macOS
    _ssl_ctx = ssl.create_default_context()
    _ssl_ctx.check_hostname = False
    _ssl_ctx.verify_mode = ssl.CERT_NONE

    hdrs = {'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'}

    def _call(endpoint, payload):
        req = urllib.request.Request(
            f'https://api.dropboxapi.com/2/{endpoint}',
            data=json.dumps(payload).encode(),
            headers=hdrs, method='POST')
        with urllib.request.urlopen(req, timeout=20, context=_ssl_ctx) as r:
            return json.loads(r.read())

    # Créer le lien directement ; si 409 = lien déjà existant, l'URL est dans le corps de l'erreur
    try:
        resp = _call('sharing/create_shared_link_with_settings',
                     {'path': api_path,
                      'settings': {'requested_visibility': 'public'}})
        return resp.get('url', '')
    except _ue.HTTPError as e:
        body_txt = e.read().decode(errors='replace')
        if e.code == 409:
            # Dropbox inclut l'URL existante dans le corps de la réponse 409
            try:
                err_body = json.loads(body_txt)
                url = (err_body.get('error', {})
                               .get('shared_link_already_exists', {})
                               .get('metadata', {})
                               .get('url', ''))
                if url:
                    return url
            except Exception:
                pass
            raise RuntimeError(
                f"Lien déjà existant mais URL introuvable dans la réponse : {body_txt}") from None
        raise RuntimeError(
            f"create_shared_link HTTP {e.code} : {body_txt}") from None


# ── Google Sheets (sports) ────────────────────────────────

def extract_sports_winners(all_vals):
    """
    Extrait les triplets (nom, prenom, phone) de tous les tableaux d'un onglet sport.
    Ignore les lignes de titres et d'en-têtes.
    """
    SKIP = {'nom', 'prenom', 'prénom', 'ville', 'email', 'telephone',
            'téléphone', 'lien', 'dropbox', 'lien dropbox', 'lien e-billet'}
    winners = []
    for row in all_vals:
        nom    = row[0].strip() if len(row) > 0 else ''
        prenom = row[1].strip() if len(row) > 1 else ''
        phone  = row[4].strip() if len(row) > 4 else ''
        if not nom or not prenom:
            continue
        if normalize(nom) in SKIP or normalize(prenom) in SKIP:
            continue
        winners.append((nom, prenom, phone))
    return winners


def find_insert_row(all_vals):
    """
    Retourne la ligne (1-indexée) où commencer le prochain tableau :
    2 lignes vides après la dernière cellule non-vide de la colonne E (index 4).
    """
    last = 0
    for i, row in enumerate(all_vals):
        if len(row) > 4 and row[4].strip():
            last = i + 1
    return last + 3 if last else 1


def sports_export_to_sheet(ws, winners, nom_jeu, date, lieu, winner_urls):
    """Ajoute un tableau de gagnants dans l'onglet sélectionné."""
    all_vals  = ws.get_all_values()
    start_row = find_insert_row(all_vals)

    titre   = f"{nom_jeu}  –  {date}  –  {lieu}"
    headers = ["Nom", "Prénom", "Ville", "Email", "Téléphone", "Lien e-billet"]
    rows = (
        [[titre, "", "", "", "", ""]]
        + [headers]
        + [
            [w['nom'], w['prenom'], w.get('ville', ''),
             w['email'], format_phone(w['phone']),
             winner_urls.get(w['email'], '')]
            for w in winners
        ]
    )
    ws.update(values=rows,
              range_name=f"A{start_row}:F{start_row + len(rows) - 1}")

    sid    = ws.id
    n_data = len(winners)
    _NAVY  = {"red": 0.098, "green": 0.235, "blue": 0.467}   # #192F77 – titre
    _BLUE  = {"red": 0.180, "green": 0.380, "blue": 0.671}   # #2E61AB – en-têtes
    _GRAY  = {"red": 0.750, "green": 0.750, "blue": 0.750}   # bordures données
    _WHITE = {"red": 1.0,   "green": 1.0,   "blue": 1.0}
    _ALT   = {"red": 0.898, "green": 0.937, "blue": 0.988}   # bleu très pâle

    def _border(color, w=1):
        s = {"style": "SOLID", "width": w, "color": color}
        return {"top": s, "bottom": s, "left": s, "right": s}

    ws.spreadsheet.batch_update({"requests": [
        # ── Dé-fusion préventive (évite l'erreur si fusion existante) ──────
        {"unmergeCells": {
            "range": {"sheetId": sid,
                      "startRowIndex": start_row - 1, "endRowIndex": start_row,
                      "startColumnIndex": 0, "endColumnIndex": 26}}},
        # ── Titre ──────────────────────────────────────────────────────────
        {"mergeCells": {
            "range": {"sheetId": sid,
                      "startRowIndex": start_row - 1, "endRowIndex": start_row,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "mergeType": "MERGE_ALL"}},
        {"repeatCell": {
            "range": {"sheetId": sid,
                      "startRowIndex": start_row - 1, "endRowIndex": start_row,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "backgroundColor": _NAVY,
                "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "textFormat": {"bold": True, "fontSize": 12, "foregroundColor": _WHITE}}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
        # ── En-têtes ───────────────────────────────────────────────────────
        {"repeatCell": {
            "range": {"sheetId": sid,
                      "startRowIndex": start_row, "endRowIndex": start_row + 1,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "backgroundColor": _BLUE,
                "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "textFormat": {"bold": True, "fontSize": 10, "foregroundColor": _WHITE},
                "borders": _border(_NAVY, 2)}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat,borders)"}},
        # ── Données : alignement + bordures (sans couleur de fond = laissé au banding) ─
        {"repeatCell": {
            "range": {"sheetId": sid,
                      "startRowIndex": start_row + 1, "endRowIndex": start_row + 1 + n_data,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "textFormat": {"fontSize": 10},
                "borders": _border(_GRAY)}},
            "fields": "userEnteredFormat(horizontalAlignment,verticalAlignment,textFormat,borders)"}},
        # ── Lignes alternées blanc / bleu pâle ────────────────────────────
        {"addBanding": {
            "bandedRange": {
                "range": {"sheetId": sid,
                          "startRowIndex": start_row + 1, "endRowIndex": start_row + 1 + n_data,
                          "startColumnIndex": 0, "endColumnIndex": 6},
                "rowProperties": {
                    "firstBandColorStyle":  {"rgbColor": _WHITE},
                    "secondBandColorStyle": {"rgbColor": _ALT}}}}},
        # ── Redimensionner colonnes A–E automatiquement (F = lien, largeur libre) ─
        {"autoResizeDimensions": {
            "dimensions": {"sheetId": sid, "dimension": "COLUMNS",
                           "startIndex": 0, "endIndex": 5}}},
    ]})
    return start_row


def sports_register_winners_in_history(sh, winners, nom_jeu, log_cb):
    """
    Enregistre les gagnants d'un tirage sports dans l'onglet « liste des gagnants ».
    - Si le gagnant a déjà une ligne (victoire récente bypass) : ajoute la date
      dans la colonne nouvellement insérée.
    - Sinon : ajoute une nouvelle ligne puis ajoute la date.
    Insère une colonne une seule fois pour tout le batch.
    """
    try:
        ws       = sh.worksheet("liste des gagnants")
        all_vals = ws.get_all_values()
    except Exception as exc:
        log_cb(f"⚠  « liste des gagnants » introuvable ({exc}) – mise à jour ignorée.")
        return

    header_row = all_vals[2] if len(all_vals) > 2 else []
    nom_col    = _find_col(header_row, ['nom'])
    prenom_col = _find_col(header_row, ['prenom', 'prénom'])
    if nom_col    is None: nom_col    = 0
    if prenom_col is None: prenom_col = 1

    today   = datetime.now()
    MOIS_FR = ["janvier","février","mars","avril","mai","juin",
               "juillet","août","septembre","octobre","novembre","décembre"]
    mois_an = f"{MOIS_FR[today.month - 1]} {today.year}"

    # Insérer la colonne de date une seule fois
    sh.batch_update({"requests": [{"insertDimension": {
        "range": {"sheetId": ws.id, "dimension": "COLUMNS",
                  "startIndex": 5, "endIndex": 6},
        "inheritFromBefore": False
    }}]})
    ws.update(values=[[f"{nom_jeu} {mois_an}"]], range_name="F3")

    # Re-lire après insertion de colonne
    all_vals = ws.get_all_values()

    for candidate in winners:
        nom_norm = normalize(candidate['nom'])
        prn_norm = normalize(candidate['prenom'])

        row_1idx = None
        for i, row in enumerate(all_vals):
            if i < 3 or not any(c.strip() for c in row):
                continue
            n_val = row[nom_col].strip()    if nom_col    < len(row) else ""
            p_val = row[prenom_col].strip() if prenom_col < len(row) else ""
            if normalize(n_val) == nom_norm and normalize(p_val) == prn_norm:
                row_1idx = i + 1
                break

        if row_1idx is None:
            # Nouvelle ligne
            first_empty = len(all_vals) + 1
            for i in range(3, len(all_vals)):
                if not any(c.strip() for c in all_vals[i]):
                    first_empty = i + 1
                    break
            ws.update(
                values=[[candidate['nom'], candidate['prenom'],
                         candidate.get('ville', ''), candidate['email'],
                         format_phone(candidate['phone'])]],
                range_name=f"A{first_empty}:E{first_empty}"
            )
            row_1idx = first_empty
            # Mise à jour locale pour les prochains candidats
            while len(all_vals) < first_empty:
                all_vals.append([])
            all_vals[first_empty - 1] = [
                candidate['nom'], candidate['prenom'],
                candidate.get('ville', ''), candidate['email'],
                format_phone(candidate['phone'])
            ]
            log_cb(f"✓  Ajout dans « liste des gagnants » : "
                   f"{candidate['prenom']} {candidate['nom']}")
        else:
            log_cb(f"✓  Mise à jour « liste des gagnants » : "
                   f"{candidate['prenom']} {candidate['nom']} (ligne {row_1idx})")

        ws.update(values=[[today.strftime("%d/%m/%Y")]], range_name=f"F{row_1idx}")


def sports_draw_with_checks(participants, n, creds_path, ws_name,
                             log_cb, done_cb, error_cb,
                             bypass_6months=False, nom_jeu=""):
    """
    Tirage au sort pour la variante sports avec 4 règles d'exclusion :
      0. Présent dans l'onglet « Joueurs à bannir des jeux ».
      1. Déjà gagnant cette saison (nom + prénom exact, onglet sélectionné).
      2. Même nom de famille qu'un gagnant déjà tiré dans CE tirage
         (pour éviter qu'une même famille gagne deux fois).
      3. A gagné un cadeau dans les 6 derniers mois
         (vérifié dans l'onglet « liste des gagnants »).
         Ignoré si bypass_6months=True.
    Enregistre les gagnants dans « liste des gagnants » à la fin du tirage.
    """
    sh       = _sheets_client(creds_path)
    ws       = sh.worksheet(ws_name)
    all_vals = ws.get_all_values()
    existing = extract_sports_winners(all_vals)
    log_cb(f"Onglet « {ws_name} » : {len(existing)} gagnant(s) trouvé(s) cette saison.")

    # ── Charger la liste des bannis ─────────────────────────────────────────
    banned_rows = []
    try:
        banned_ws  = sh.worksheet("Joueurs à bannir des jeux")
        all_banned = banned_ws.get_all_values()
        banned_rows = [row for row in all_banned[1:] if any(c.strip() for c in row)]
        log_cb(f"Liste des bannis : {len(banned_rows)} joueur(s) chargé(s).")
    except Exception as exc:
        log_cb(f"⚠  « Joueurs à bannir des jeux » introuvable ({exc})"
               f" — vérification bannis ignorée.")

    # ── Charger l'historique 6 mois depuis « liste des gagnants » ──────────
    six_months_ago  = datetime.now() - timedelta(days=183)
    hist_rows       = []
    hist_nom_col    = 0
    hist_prn_col    = 1
    hist_phone_col  = 4
    hist_date_cols  = []
    use_history = False
    if bypass_6months:
        log_cb("ℹ  Vérification 6 mois désactivée (mode bypass).")
    else:
        try:
            hist_ws   = sh.worksheet("liste des gagnants")
            hist_vals = hist_ws.get_all_values()
            header_row = hist_vals[2] if len(hist_vals) > 2 else []
            c_nom   = _find_col(header_row, ['nom'])
            c_prn   = _find_col(header_row, ['prenom', 'prénom'])
            c_phone = _find_col(header_row, ['telephone', 'téléphone', 'tel'])
            hist_nom_col   = c_nom   if c_nom   is not None else 0
            hist_prn_col   = c_prn   if c_prn   is not None else 1
            hist_phone_col = c_phone if c_phone is not None else 4
            hist_date_cols = [i for i in range(5, len(header_row))
                              if header_row[i].strip()]
            hist_rows = [row for i, row in enumerate(hist_vals)
                         if i >= 3 and any(c.strip() for c in row)]
            log_cb(f"Historique « liste des gagnants » : {len(hist_rows)} ligne(s) chargée(s).")
            use_history = True
        except Exception as exc:
            log_cb(f"⚠  « liste des gagnants » introuvable ({exc})"
                   f" — vérification 6 mois ignorée.")

    pool = [p for p in participants if p['email']]
    random.shuffle(pool)
    winners      = []
    drawn_noms   = set()   # noms de famille déjà dans ce tirage
    drawn_phones = set()   # téléphones déjà gagnants dans ce tirage
    excluded     = 0

    for candidate in pool:
        if len(winners) >= n:
            break
        nom_norm   = normalize(candidate['nom'])
        prn_norm   = normalize(candidate['prenom'])
        phone_norm = normalize_phone(candidate.get('phone', ''))

        # ── Règle 0 : joueur banni (nom/prénom ou téléphone) ────────────────
        is_banned = False
        for brow in banned_rows:
            row_text = normalize(' '.join(brow))
            if nom_norm in row_text and prn_norm in row_text:
                is_banned = True
                break
            if phone_norm:
                for cell in brow:
                    if normalize_phone(cell) == phone_norm:
                        is_banned = True
                        break
            if is_banned:
                break
        if is_banned:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                   f" — présent dans la liste des bannis → exclu")
            continue

        # ── Règle 1 : déjà gagnant cette saison (nom+prénom ou téléphone) ───
        season_match = False
        for en, ep, ephone in existing:
            if normalize(en) == nom_norm and normalize(ep) == prn_norm:
                season_match = True
                break
            if phone_norm and normalize_phone(ephone) == phone_norm:
                season_match = True
                break
        if season_match:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                   f" — déjà gagnant cette saison → exclu")
            continue

        # ── Règle 2 : même nom de famille dans CE tirage (anti-famille) ─────
        if nom_norm in drawn_noms:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                   f" — même nom qu'un gagnant déjà tiré → exclu")
            continue

        # ── Règle 2b : même téléphone dans CE tirage ────────────────────────
        if phone_norm and phone_norm in drawn_phones:
            excluded += 1
            log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                   f" — même téléphone qu'un gagnant déjà tiré → exclu")
            continue

        # ── Règle 3 : a gagné dans les 6 derniers mois (nom+prénom ou tel) ──
        if use_history:
            recent_win  = None
            phone_alias = None
            for row in hist_rows:
                n_val = row[hist_nom_col].strip()   if hist_nom_col   < len(row) else ""
                p_val = row[hist_prn_col].strip()   if hist_prn_col   < len(row) else ""
                ph_val = row[hist_phone_col].strip() if hist_phone_col < len(row) else ""
                name_match  = normalize(n_val) == nom_norm and normalize(p_val) == prn_norm
                phone_match = phone_norm and normalize_phone(ph_val) == phone_norm
                if name_match or phone_match:
                    if phone_match and not name_match:
                        phone_alias = f"{n_val} {p_val}".strip()
                    for dc in hist_date_cols:
                        if dc < len(row) and row[dc].strip():
                            d = parse_date(row[dc])
                            if d and d > six_months_ago:
                                recent_win = d
                                break
                    break
            if recent_win:
                excluded += 1
                suffix = f" (connu sous : {phone_alias})" if phone_alias else ""
                log_cb(f"⚠  {candidate['prenom']} {candidate['nom']}"
                       f" — a gagné le {recent_win.strftime('%d/%m/%Y')}"
                       f" (moins de 6 mois){suffix} → exclu")
                continue

        winners.append(candidate)
        drawn_noms.add(nom_norm)
        if phone_norm:
            drawn_phones.add(phone_norm)
        log_cb(f"✓  {candidate['prenom']} {candidate['nom']}")

    if len(winners) < n:
        raisons = "banni, déjà gagnant cette saison, même famille"
        if not bypass_6months:
            raisons += ", ou < 6 mois"
        error_cb(f"Seulement {len(winners)}/{n} gagnants éligibles "
                 f"({excluded} exclu(s) : {raisons}).")

    done_cb(winners)


# ══════════════════════════════════════════════════════════
#  Application E-Billets Clubs Sportifs
# ══════════════════════════════════════════════════════════

class SportsApp(SmsMixin, tk.Toplevel):
    C_SPORT    = "#1A4B8C"
    DRAW_CACHE = DRAW_CACHE_SPORTS

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Flash FM – E-Billets Clubs Sportifs")
        self.geometry("1200x900")
        self.minsize(900, 700)
        self.configure(bg=C_LIGHT)
        self.resizable(True, True)

        cfg              = load_sports_config()
        self.clubs       = load_clubs()
        self.templates   = load_templates()
        self.participants  = []
        self.winners       = []
        self.winner_urls   = {}
        self._bypass_6months = tk.BooleanVar(value=False)
        self._drawn_phones  = set()
        self._drawn_noms    = set()
        self.creds_path  = tk.StringVar(
            value=find_credentials_file() or '')
        self.v_tab_name  = tk.StringVar()
        self.v_dbx_key     = tk.StringVar(value=cfg.get('dropbox_app_key', ''))
        self.v_dbx_secret  = tk.StringVar(value=cfg.get('dropbox_app_secret', ''))
        self.v_dbx_refresh = tk.StringVar(value=cfg.get('dropbox_refresh_token', ''))
        self.root_dir    = cfg.get('billets_root', DEFAULT_ROOT)
        self._init_sms()

        self._build_header()
        self._build_scroll_area()

    # ── En-tête ───────────────────────────────────────────
    def _build_header(self):
        h = tk.Frame(self, bg=self.C_SPORT)
        h.pack(fill=tk.X)
        tk.Label(h, text="FLASH FM", bg=self.C_SPORT, fg=C_RED,
                 font=("", 20, "bold"), pady=10).pack(side=tk.LEFT, padx=20)
        tk.Label(h, text="E-Billets Clubs Sportifs",
                 bg=self.C_SPORT, fg=C_WHITE, font=("", 12)).pack(side=tk.LEFT)

    # ── Zone défilante ────────────────────────────────────
    def _build_scroll_area(self):
        container = tk.Frame(self, bg=C_LIGHT)
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(container, bg=C_LIGHT, highlightthickness=0)
        sb = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._inner = tk.Frame(canvas, bg=C_LIGHT)
        win_id = canvas.create_window((0, 0), window=self._inner, anchor="nw")
        self._cols_frame = tk.Frame(self._inner, bg=C_LIGHT)
        self._cols_frame.pack(fill=tk.X)
        self._cols_frame.columnconfigure(0, weight=1, uniform="halves")
        self._cols_frame.columnconfigure(1, weight=1, uniform="halves")
        self._left_col  = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._right_col = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._left_col.grid(row=0, column=0, sticky="nsew")
        self._right_col.grid(row=0, column=1, sticky="nsew")
        self._inner.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
            lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.bind_all("<MouseWheel>",
            lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))
        self._build_steps()
        tk.Frame(self._inner, bg=C_LIGHT, height=24).pack()

    def _section(self, title, number, color=None):
        parent = getattr(self, '_current_col', self._inner)
        outer = tk.Frame(parent, bg=C_LIGHT)
        outer.pack(fill=tk.X, padx=18, pady=(10, 2))
        hdr = tk.Frame(outer, bg=color or self.C_SPORT)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=f"   {number}   {title}", bg=self.C_SPORT,
                 fg=C_WHITE, font=("", 11, "bold"), anchor="w",
                 pady=7).pack(fill=tk.X)
        body = tk.Frame(outer, bg=C_WHITE, bd=1, relief=tk.GROOVE)
        body.pack(fill=tk.X)
        inner = tk.Frame(body, bg=C_WHITE, padx=16, pady=12)
        inner.pack(fill=tk.X)
        return inner

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_widget.config(state=tk.NORMAL)
        self.log_widget.insert(tk.END, f"[{ts}]  {msg}\n")
        self.log_widget.see(tk.END)
        self.log_widget.config(state=tk.DISABLED)

    def _build_steps(self):
        self._current_col = self._left_col
        self._build_step1()
        self._build_step2()
        self._build_step3()
        self._build_step4()
        self._current_col = self._right_col
        self._build_step5()
        self._build_step6()
        self._build_step7()
        self._build_step8()
        self._build_step_sms("⑨")
        del self._current_col
        self._build_log()

    # ① Paramètres du match
    def _build_step1(self):
        f = self._section("Paramètres du match", "①")
        self.gv = {}
        for i, (lbl, key, ph) in enumerate([
            ("Nom du jeu :",    "nom_jeu", "Limoges CSP vs Adversaire"),
            ("Date et heure :", "date",    "samedi 6 juin 2026 à 20h00"),
            ("Lieu :",          "lieu",    "Palais des Sports de Beaublanc"),
        ]):
            tk.Label(f, text=lbl, bg=C_WHITE, width=18, anchor="w",
                     font=("", 10)).grid(row=i, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=ph)
            self.gv[key] = var
            ttk.Entry(f, textvariable=var, width=52).grid(
                row=i, column=1, sticky="ew", padx=8)
        tk.Label(f, text="Nombre de gagnants :", bg=C_WHITE, width=18,
                 anchor="w", font=("", 10)).grid(row=3, column=0, sticky="w", pady=4)
        self.nb_winners = tk.IntVar(value=5)
        ttk.Spinbox(f, from_=1, to=100, textvariable=self.nb_winners,
                    width=6, font=("", 11)).grid(row=3, column=1, sticky="w", padx=8)
        f.columnconfigure(1, weight=1)

    # ② CSV participants
    def _build_step2(self):
        f = self._section("Fichier CSV des participants", "②")
        row = tk.Frame(f, bg=C_WHITE)
        row.pack(fill=tk.X)
        ColorButton(row, text="📂  Parcourir…", command=self._pick_csv,
                    bg=C_DARK).pack(side=tk.LEFT)
        self.lbl_csv = tk.Label(row, text="Aucun fichier sélectionné",
                                bg=C_WHITE, fg=C_GRAY, font=("", 10, "italic"))
        self.lbl_csv.pack(side=tk.LEFT, padx=12)
        self.lbl_csv_info = tk.Label(f, text="", bg=C_WHITE,
                                     fg=C_GREEN, font=("", 10))
        self.lbl_csv_info.pack(anchor="w", pady=(4, 0))

        # Filtre départements (masqué jusqu'au chargement d'un CSV avec CP)
        self._dept_frame = tk.Frame(f, bg=C_WHITE)
        tk.Label(self._dept_frame, text="Filtrer par département :",
                 bg=C_WHITE, font=("", 10, "bold")).pack(anchor="w", pady=(8, 2))
        cb_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        cb_row.pack(anchor="w")
        self._dept_vars = {}
        for dept in DEPT_FILTER_DEFAULT:
            var = tk.BooleanVar(value=False)
            self._dept_vars[dept] = var
            tk.Checkbutton(cb_row, text=f"Dép. {dept}", variable=var,
                           bg=C_WHITE, font=("", 10),
                           command=self._update_dept_info).pack(side=tk.LEFT, padx=4)
        btn_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        btn_row.pack(anchor="w", pady=(4, 0))
        ColorButton(btn_row, text="Tout cocher",   command=self._dept_check_all,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT, padx=(0, 6))
        ColorButton(btn_row, text="Tout décocher", command=self._dept_uncheck_all,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT)
        self.lbl_dept_info = tk.Label(self._dept_frame, text="", bg=C_WHITE,
                                      fg=C_BLUE, font=("", 10))
        self.lbl_dept_info.pack(anchor="w", pady=(4, 0))

    def _dept_check_all(self):
        for v in self._dept_vars.values():
            v.set(True)
        self._update_dept_info()

    def _dept_uncheck_all(self):
        for v in self._dept_vars.values():
            v.set(False)
        self._update_dept_info()

    def _update_dept_info(self):
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        if not selected:
            self.lbl_dept_info.config(text="Aucun filtre — tous les participants inclus")
            return
        pool = apply_dept_filter(self.participants, selected)
        self.lbl_dept_info.config(
            text=f"Dép. {', '.join(sorted(selected))} → {len(pool)} participant(s) éligible(s)")

    def _get_dept_filtered(self):
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        return apply_dept_filter(self.participants, selected)

    def _pick_csv(self):
        path = filedialog.askopenfilename(
            title="Sélectionner le fichier CSV",
            filetypes=[("CSV", "*.csv"), ("Tous", "*.*")])
        if not path:
            return
        try:
            self.participants = parse_csv(path)
            self.lbl_csv.config(text=os.path.basename(path),
                                fg=C_DARK, font=("", 10))
            self.lbl_csv_info.config(
                text=f"✓  {len(self.participants)} participants uniques chargés")
            has_cp = any(p.get('cp') for p in self.participants)
            if has_cp:
                self._dept_frame.pack(fill=tk.X, pady=(6, 0))
                self._update_dept_info()
            else:
                self._dept_frame.pack_forget()
        except Exception as e:
            messagebox.showerror("Erreur CSV", str(e), parent=self)

    # ③ Configuration
    def _build_step3(self):
        f = self._section("Configuration Google Sheets & Dropbox", "③")

        # Credentials Google
        cr = tk.Frame(f, bg=C_WHITE)
        cr.pack(fill=tk.X, pady=(0, 8))
        tk.Label(cr, text="Credentials Google :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        ColorButton(cr, text="📄  JSON…", command=self._pick_creds,
                    bg="#555", font_size=9).pack(side=tk.LEFT, padx=8)
        _auto = self.creds_path.get()
        self.lbl_creds = tk.Label(
            cr,
            text=os.path.basename(_auto) if _auto else "Aucun fichier",
            bg=C_WHITE,
            fg=C_DARK if _auto else C_GRAY,
            font=("", 10, "italic"))
        self.lbl_creds.pack(side=tk.LEFT)

        # Onglet Google Sheets
        tab_row = tk.Frame(f, bg=C_WHITE)
        tab_row.pack(fill=tk.X, pady=(0, 10))
        tk.Label(tab_row, text="Onglet Sheets :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self.cb_tab = ttk.Combobox(tab_row, textvariable=self.v_tab_name,
                                    state="readonly", width=28, font=("", 10))
        self.cb_tab.pack(side=tk.LEFT, padx=8)
        ColorButton(tab_row, text="⟳  Charger les onglets",
                    command=self._load_tabs,
                    bg=self.C_SPORT, font_size=9).pack(side=tk.LEFT)

        # Connexion Dropbox (OAuth2 permanent)
        sep = tk.Frame(f, bg=C_LGRAY, height=1)
        sep.pack(fill=tk.X, pady=(4, 8))
        tk.Label(f, text="Connexion Dropbox (token permanent) :",
                 bg=C_WHITE, font=("", 10, "bold")).pack(anchor="w")
        tk.Label(f,
                 text="Sur https://www.dropbox.com/developers/apps → votre app → "
                      "onglet Settings → copiez App key et App secret.",
                 bg=C_WHITE, fg=C_GRAY, font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(2, 6))

        row_key = tk.Frame(f, bg=C_WHITE)
        row_key.pack(fill=tk.X, pady=2)
        tk.Label(row_key, text="App key :", bg=C_WHITE, width=12,
                 anchor="w", font=("", 10)).pack(side=tk.LEFT)
        ttk.Entry(row_key, textvariable=self.v_dbx_key,
                  width=36, font=("", 9)).pack(side=tk.LEFT)

        row_sec = tk.Frame(f, bg=C_WHITE)
        row_sec.pack(fill=tk.X, pady=2)
        tk.Label(row_sec, text="App secret :", bg=C_WHITE, width=12,
                 anchor="w", font=("", 10)).pack(side=tk.LEFT)
        ttk.Entry(row_sec, textvariable=self.v_dbx_secret,
                  width=36, show="*", font=("", 9)).pack(side=tk.LEFT)

        row_auth = tk.Frame(f, bg=C_WHITE)
        row_auth.pack(fill=tk.X, pady=(6, 2))
        ColorButton(row_auth, text="🌐  Étape 1 : Ouvrir l'autorisation Dropbox",
                    command=self._dbx_open_auth,
                    bg=self.C_SPORT, font_size=9).pack(side=tk.LEFT)

        row_code = tk.Frame(f, bg=C_WHITE)
        row_code.pack(fill=tk.X, pady=2)
        tk.Label(row_code, text="Code obtenu :", bg=C_WHITE, width=14,
                 anchor="w", font=("", 10)).pack(side=tk.LEFT)
        self.v_dbx_code = tk.StringVar()
        ttk.Entry(row_code, textvariable=self.v_dbx_code,
                  width=34, font=("", 9)).pack(side=tk.LEFT)
        ColorButton(row_code, text="✅  Étape 2 : Valider",
                    command=self._dbx_validate_code,
                    bg="#2e7d32", font_size=9).pack(side=tk.LEFT, padx=8)

        self.lbl_dbx_status = tk.Label(f, text="", bg=C_WHITE,
                                        font=("", 9, "italic"))
        self.lbl_dbx_status.pack(anchor="w", pady=(2, 0))
        self._dbx_refresh_status()

        # Dossier racine e-billets
        tk.Frame(f, bg=C_LGRAY, height=1).pack(fill=tk.X, pady=(8, 4))
        root_row = tk.Frame(f, bg=C_WHITE)
        root_row.pack(fill=tk.X)
        tk.Label(root_row, text="Dossier racine e-billets :",
                 bg=C_WHITE, font=("", 10)).pack(side=tk.LEFT)
        ColorButton(root_row, text="📁  Choisir…", command=self._pick_root_dir,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT, padx=8)
        self.lbl_root_dir = tk.Label(root_row, text=self.root_dir,
                                     bg=C_WHITE, fg=C_DARK, font=("", 9))
        self.lbl_root_dir.pack(side=tk.LEFT)

    def _pick_creds(self):
        path = filedialog.askopenfilename(
            title="Credentials Google (.json)",
            filetypes=[("JSON", "*.json"), ("Tous", "*.*")])
        if path:
            self.creds_path.set(path)
            self.lbl_creds.config(text=os.path.basename(path),
                                   fg=C_DARK, font=("", 10))

    def _pick_root_dir(self):
        path = filedialog.askdirectory(
            title="Choisir le dossier racine des e-billets",
            initialdir=self.root_dir if os.path.isdir(self.root_dir) else os.path.expanduser("~"))
        if path:
            self.root_dir = path
            self.lbl_root_dir.config(text=path)
            cfg = load_sports_config()
            cfg['billets_root'] = path
            save_sports_config(cfg)

    def _dbx_refresh_status(self):
        """Met à jour le label de statut Dropbox."""
        rt = self.v_dbx_refresh.get().strip()
        if rt:
            self.lbl_dbx_status.config(
                text="✅  Connexion Dropbox configurée (token permanent actif).",
                fg=C_GREEN)
        else:
            self.lbl_dbx_status.config(
                text="⚠  Pas encore autorisé — suivez les étapes ci-dessus.",
                fg="#e65100")

    def _dbx_open_auth(self):
        app_key = self.v_dbx_key.get().strip()
        if not app_key:
            messagebox.showwarning("App key manquante",
                "Saisissez l'App key Dropbox avant de continuer.", parent=self)
            return
        import webbrowser
        url = dropbox_get_auth_url(app_key)
        webbrowser.open(url)
        self._log("Navigateur ouvert → autorisez l'application puis collez le code.")

    def _dbx_validate_code(self):
        app_key    = self.v_dbx_key.get().strip()
        app_secret = self.v_dbx_secret.get().strip()
        code       = self.v_dbx_code.get().strip()
        if not (app_key and app_secret and code):
            messagebox.showwarning("Champs manquants",
                "App key, App secret et code sont requis.", parent=self)
            return
        try:
            resp = dropbox_exchange_code(app_key, app_secret, code)
        except Exception as e:
            messagebox.showerror("Erreur OAuth", str(e), parent=self)
            return
        refresh_token = resp.get('refresh_token', '')
        if not refresh_token:
            messagebox.showerror("Erreur OAuth",
                f"Pas de refresh_token dans la réponse :\n{resp}", parent=self)
            return
        self.v_dbx_refresh.set(refresh_token)
        cfg = load_sports_config()
        cfg['dropbox_app_key']      = app_key
        cfg['dropbox_app_secret']   = app_secret
        cfg['dropbox_refresh_token'] = refresh_token
        cfg.pop('dropbox_token', None)
        save_sports_config(cfg)
        self.v_dbx_code.set('')
        self._dbx_refresh_status()
        self._log("✅  Token permanent Dropbox enregistré. Plus besoin de renouveler.")

    def _get_dropbox_access_token(self):
        """Retourne un access token frais à partir du refresh token."""
        key     = self.v_dbx_key.get().strip()
        secret  = self.v_dbx_secret.get().strip()
        refresh = self.v_dbx_refresh.get().strip()
        if not (key and secret and refresh):
            return None
        return dropbox_refresh_access_token(key, secret, refresh)

    def _load_tabs(self):
        if not self.creds_path.get():
            messagebox.showwarning("Credentials manquants",
                "Sélectionnez d'abord les credentials Google.", parent=self)
            return
        if not GSPREAD_OK:
            messagebox.showerror("Module manquant",
                "pip install gspread google-auth", parent=self)
            return
        try:
            sh   = _sheets_client(self.creds_path.get())
            tabs = [ws.title for ws in sh.worksheets()]
            self.cb_tab['values'] = tabs
            if tabs:
                if self.v_tab_name.get() not in tabs:
                    self.v_tab_name.set(tabs[0])
            self._log(f"{len(tabs)} onglet(s) chargé(s).")
        except Exception as e:
            messagebox.showerror("Erreur Sheets", str(e), parent=self)

    # ④ Clubs partenaires & adversaires
    def _build_step4(self):
        f = self._section("Clubs partenaires & adversaires", "④")

        tk.Label(f, text="Club partenaire :", bg=C_WHITE,
                 font=("", 10, "bold")).pack(anchor="w")
        pr = tk.Frame(f, bg=C_WHITE)
        pr.pack(fill=tk.X, pady=(4, 2))
        self.v_partner = tk.StringVar()
        self.cb_partner = ttk.Combobox(pr, textvariable=self.v_partner,
                                        state="readonly", width=28, font=("", 10))
        self.cb_partner.pack(side=tk.LEFT)
        self.cb_partner.bind("<<ComboboxSelected>>",
                             lambda e: self._on_partner_change())
        ColorButton(pr, text="＋ Nouveau",  command=self._add_partner,
                    bg="#444", font_size=9).pack(side=tk.LEFT, padx=(8, 2))
        ColorButton(pr, text="✏ Renommer", command=self._rename_partner,
                    bg="#444", font_size=9).pack(side=tk.LEFT, padx=2)
        ColorButton(pr, text="🗑 Supprimer", command=self._del_partner,
                    bg=C_RED, font_size=9).pack(side=tk.LEFT, padx=2)
        self.lbl_partner_path = tk.Label(f, text="", bg=C_WHITE,
                                          fg=C_GRAY, font=("", 9, "italic"))
        self.lbl_partner_path.pack(anchor="w", pady=(2, 8))

        tk.Label(f, text="Club adverse :", bg=C_WHITE,
                 font=("", 10, "bold")).pack(anchor="w")
        ar = tk.Frame(f, bg=C_WHITE)
        ar.pack(fill=tk.X, pady=(4, 2))
        self.v_opposing = tk.StringVar()
        self.cb_opposing = ttk.Combobox(ar, textvariable=self.v_opposing,
                                         state="readonly", width=28, font=("", 10))
        self.cb_opposing.pack(side=tk.LEFT)
        self.cb_opposing.bind("<<ComboboxSelected>>",
                              lambda e: self._update_tickets_count())
        ColorButton(ar, text="＋ Nouveau",  command=self._add_opposing,
                    bg="#444", font_size=9).pack(side=tk.LEFT, padx=(8, 2))
        ColorButton(ar, text="✏ Renommer", command=self._rename_opposing,
                    bg="#444", font_size=9).pack(side=tk.LEFT, padx=2)
        ColorButton(ar, text="🗑 Supprimer", command=self._del_opposing,
                    bg=C_RED, font_size=9).pack(side=tk.LEFT, padx=2)
        self.lbl_opposing_path = tk.Label(f, text="", bg=C_WHITE,
                                           fg=C_GRAY, font=("", 9, "italic"))
        self.lbl_opposing_path.pack(anchor="w", pady=(2, 4))
        self.lbl_tickets_found = tk.Label(f, text="", bg=C_WHITE,
                                           fg=C_GRAY, font=("", 10))
        self.lbl_tickets_found.pack(anchor="w")

        self._refresh_partners()

    # ── Gestion clubs ─────────────────────────────────────
    def _refresh_partners(self):
        names = sorted(self.clubs.keys())
        self.cb_partner['values'] = names
        if names:
            if self.v_partner.get() not in names:
                self.v_partner.set(names[0])
            self._on_partner_change()

    def _on_partner_change(self):
        partner = self.v_partner.get()
        if partner:
            path = os.path.join(self.root_dir, partner)
            self.lbl_partner_path.config(
                text=f"📁  {path}",
                fg=C_DARK if os.path.isdir(path) else C_RED)
        else:
            self.lbl_partner_path.config(text="")
        self._refresh_opposing()

    def _refresh_opposing(self):
        partner   = self.v_partner.get()
        opponents = sorted(self.clubs.get(partner, []))
        self.cb_opposing['values'] = opponents
        if opponents:
            if self.v_opposing.get() not in opponents:
                self.v_opposing.set(opponents[0])
        else:
            self.v_opposing.set("")
        self._update_tickets_count()

    def _update_tickets_count(self):
        partner  = self.v_partner.get()
        opposing = self.v_opposing.get()
        if not (partner and opposing):
            self.lbl_opposing_path.config(text="")
            self.lbl_tickets_found.config(text="")
            return
        path = os.path.join(self.root_dir, partner, opposing)
        self.lbl_opposing_path.config(
            text=f"📁  {path}",
            fg=C_DARK if os.path.isdir(path) else C_RED)
        if os.path.isdir(path):
            n    = len(self._list_tickets(path))
            need = self.nb_winners.get() * 2
            self.lbl_tickets_found.config(
                text=f"{'✓' if n >= need else '⚠'}  {n} e-billet(s) disponible(s)"
                     f"  (besoin : {need})",
                fg=C_GREEN if n >= need else C_RED)
        else:
            self.lbl_tickets_found.config(text="⚠  Dossier non trouvé", fg=C_RED)

    @staticmethod
    def _list_tickets(folder):
        try:
            files = [f for f in os.listdir(folder)
                     if os.path.isfile(os.path.join(folder, f))
                     and not f.startswith('.')]
            def _key(fn):
                m = re.search(r'(\d+)\s*$', os.path.splitext(fn)[0])
                return (int(m.group(1)) if m else float('inf'), fn)
            return sorted(files, key=_key)
        except OSError:
            return []

    def _ask_name(self, title, label, default=""):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.geometry("340x130")
        dlg.resizable(False, False)
        dlg.configure(bg=C_LIGHT)
        dlg.grab_set()
        result = [None]
        tk.Label(dlg, text=label, bg=C_LIGHT, font=("", 10)).pack(pady=(16, 4))
        var = tk.StringVar(value=default)
        e   = ttk.Entry(dlg, textvariable=var, width=36, font=("", 10))
        e.pack()
        e.focus()
        e.select_range(0, tk.END)
        def ok():
            result[0] = var.get().strip()
            dlg.destroy()
        e.bind("<Return>", lambda _: ok())
        bf = tk.Frame(dlg, bg=C_LIGHT)
        bf.pack(pady=12)
        ColorButton(bf, text="OK", command=ok,
                    bg=self.C_SPORT).pack(side=tk.LEFT, padx=6)
        ColorButton(bf, text="Annuler", command=dlg.destroy,
                    bg=C_LGRAY, fg=C_DARK).pack(side=tk.LEFT)
        dlg.wait_window()
        return result[0]

    def _add_partner(self):
        name = self._ask_name("Nouveau club partenaire", "Nom du club :")
        if not name:
            return
        if name in self.clubs:
            messagebox.showwarning("Existant", f"« {name} » existe déjà.",
                                   parent=self)
            return
        self.clubs[name] = []
        save_clubs(self.clubs)
        os.makedirs(os.path.join(self.root_dir, name), exist_ok=True)
        self.v_partner.set(name)
        self._refresh_partners()
        self._log(f"Club partenaire ajouté : {name}")

    def _rename_partner(self):
        old = self.v_partner.get()
        if not old:
            return
        new = self._ask_name("Renommer le club", "Nouveau nom :", default=old)
        if not new or new == old:
            return
        self.clubs[new] = self.clubs.pop(old)
        save_clubs(self.clubs)
        src = os.path.join(self.root_dir, old)
        dst = os.path.join(self.root_dir, new)
        if os.path.isdir(src):
            os.rename(src, dst)
        self.v_partner.set(new)
        self._refresh_partners()
        self._log(f"Club partenaire renommé : {old} → {new}")

    def _del_partner(self):
        name = self.v_partner.get()
        if not name:
            return
        if not messagebox.askyesno("Supprimer",
                f"Supprimer le club « {name} » ?\n"
                "(Le dossier local n'est PAS supprimé.)", parent=self):
            return
        self.clubs.pop(name, None)
        save_clubs(self.clubs)
        self._refresh_partners()
        self._log(f"Club partenaire supprimé : {name}")

    def _add_opposing(self):
        partner = self.v_partner.get()
        if not partner:
            messagebox.showwarning("Club manquant",
                "Sélectionnez d'abord un club partenaire.", parent=self)
            return
        name = self._ask_name("Nouveau club adverse", "Nom du club adverse :")
        if not name:
            return
        if name in self.clubs.get(partner, []):
            messagebox.showwarning("Existant", f"« {name} » existe déjà.",
                                   parent=self)
            return
        self.clubs.setdefault(partner, []).append(name)
        save_clubs(self.clubs)
        folder = os.path.join(self.root_dir, partner, name)
        os.makedirs(folder, exist_ok=True)
        self._refresh_opposing()
        self.v_opposing.set(name)
        self._log(f"Club adverse ajouté : {partner} / {name} — dossier créé")

    def _rename_opposing(self):
        partner = self.v_partner.get()
        old     = self.v_opposing.get()
        if not (partner and old):
            return
        new = self._ask_name("Renommer le club adverse", "Nouveau nom :", default=old)
        if not new or new == old:
            return
        lst = self.clubs.get(partner, [])
        if old in lst:
            lst[lst.index(old)] = new
        save_clubs(self.clubs)
        src = os.path.join(self.root_dir, partner, old)
        dst = os.path.join(self.root_dir, partner, new)
        if os.path.isdir(src):
            os.rename(src, dst)
        self._refresh_opposing()
        self.v_opposing.set(new)
        self._log(f"Club adverse renommé : {old} → {new}")

    def _del_opposing(self):
        partner  = self.v_partner.get()
        opposing = self.v_opposing.get()
        if not (partner and opposing):
            return
        if not messagebox.askyesno("Supprimer",
                f"Supprimer « {opposing} » ?\n"
                "(Le dossier local n'est PAS supprimé.)", parent=self):
            return
        lst = self.clubs.get(partner, [])
        if opposing in lst:
            lst.remove(opposing)
        save_clubs(self.clubs)
        self._refresh_opposing()
        self._log(f"Club adverse supprimé : {opposing}")

    # ⑤ Tirage au sort
    def _build_step5(self):
        f = self._section("Tirage au sort — vérification saison", "⑤")
        tk.Label(f,
                 text="ℹ  Vérifie que chaque candidat n'a pas déjà gagné cette "
                      "saison en lisant l'onglet Google Sheets sélectionné en ③. "
                      "Les gagnants sont enregistrés dans « liste des gagnants » "
                      "lors de l'export Google Sheets (⑦).",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 6))

        # Option bypass 6 mois
        bypass_row = tk.Frame(f, bg=C_WHITE)
        bypass_row.pack(fill=tk.X, pady=(0, 4))
        tk.Checkbutton(
            bypass_row,
            text="Ignorer la vérification 6 mois (participants peu nombreux)",
            variable=self._bypass_6months,
            bg=C_WHITE, font=("", 10),
            activebackground=C_WHITE,
        ).pack(side=tk.LEFT)
        tk.Label(bypass_row,
                 text="  ⚠ Si coché après un 1er tirage : tirage de complément "
                      "(ajoute des gagnants en privilégiant ceux dont le gain est le plus ancien)",
                 bg=C_WHITE, fg=C_RED, font=("", 8),
                 wraplength=500, justify=tk.LEFT).pack(side=tk.LEFT)

        btn_row = tk.Frame(f, bg=C_WHITE)
        btn_row.pack(fill=tk.X, pady=(4, 0))
        self.btn_draw = ColorButton(btn_row, text="🎲   LANCER LE TIRAGE",
                                     command=self._do_draw,
                                     bg=C_RED, font_size=13)
        self.btn_draw.pack(side=tk.LEFT, pady=(0, 12))
        ColorButton(btn_row, text="🗑  Réinitialiser",
                    command=self._reset_draw,
                    bg="#999", font_size=10).pack(side=tk.LEFT, padx=(12, 0), pady=(0, 12))
        ColorButton(btn_row, text="📂  Recharger",
                    command=self._reload_draw,
                    bg="#5D4037", font_size=10).pack(side=tk.LEFT, padx=(8, 0), pady=(0, 12))

        self.lbl_session = tk.Label(f, text="Session : 0 gagnant(s)",
                                     bg=C_WHITE, fg="#888", font=("", 9))
        self.lbl_session.pack(anchor="w", pady=(0, 4))

        cols = ("nom", "prenom", "ville", "email", "telephone")
        self.tree = ttk.Treeview(f, columns=cols, show="headings",
                                  height=6, selectmode="browse")
        for c, h, w in zip(cols,
                           ["Nom", "Prénom", "Ville", "Email", "Téléphone"],
                           [120, 110, 120, 200, 115]):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, minwidth=50, anchor="w")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.X, expand=True)
        sb.pack(side=tk.LEFT, fill=tk.Y)
        self.lbl_draw = tk.Label(f, text="", bg=C_WHITE, fg=C_GREEN, font=("", 10))
        self.lbl_draw.pack(anchor="w", pady=(8, 0))

    def _do_draw(self):
        if not self.participants:
            messagebox.showwarning("CSV manquant",
                "Chargez d'abord un fichier CSV (étape ②).", parent=self)
            return
        n = self.nb_winners.get()

        filtered = self._get_dept_filtered()
        if len(filtered) < len(self.participants):
            self._log(f"Filtre départements : {len(filtered)} participant(s) sur "
                      f"{len(self.participants)} après filtrage.")

        if not self.creds_path.get() or not self.v_tab_name.get():
            if not messagebox.askyesno("Sans vérification",
                    "Credentials Google ou onglet non configurés.\n"
                    "Tirage simple sans vérification de la saison ?", parent=self):
                return
            pool = [p for p in filtered if p['email']]
            self.winners     = random.sample(pool, min(n, len(pool)))
            self.winner_urls = {}
            self._update_tree()
            self.lbl_draw.config(
                text=f"✓  {len(self.winners)} gagnant(s) (sans vérification)",
                fg=C_GREEN)
            return

        if not GSPREAD_OK:
            messagebox.showerror("Module manquant",
                "pip install gspread google-auth", parent=self)
            return

        bypass          = self._bypass_6months.get()
        nom_jeu         = self.gv['nom_jeu'].get()
        complement_mode = len(self.winners) > 0 and bypass
        n_needed        = n - len(self.winners) if complement_mode else n

        if complement_mode:
            self.btn_draw.config(state=tk.DISABLED,
                                  text=f"⏳  Tirage de complément ({n_needed} place(s))…")
            self.lbl_draw.config(text="Chargement des données…", fg=C_GRAY)
            self.update()

            existing = list(self.winners)
            exc_noms = set(self._drawn_noms)

            def run_complement():
                try:
                    draw_complementary(
                        filtered, n_needed, existing, exc_noms,
                        self.creds_path.get(), nom_jeu,
                        log_cb   = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb  = lambda w: self.after(0,
                                       lambda wl=w: self._draw_done_complement(wl)),
                        error_cb = lambda m: self.after(0, lambda msg=m:
                                       messagebox.showwarning("Tirage de complément", msg,
                                                              parent=self)),
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self._log(f"Erreur tirage complément : {e}"))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE"))

            threading.Thread(target=run_complement, daemon=True).start()

        else:
            self.btn_draw.config(state=tk.DISABLED, text="⏳  Tirage en cours…")
            self.lbl_draw.config(text="Lecture de l'onglet…", fg=C_GRAY)
            self.update()

            def run():
                try:
                    sports_draw_with_checks(
                        filtered, n,
                        self.creds_path.get(), self.v_tab_name.get(),
                        log_cb        = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb       = lambda w: self.after(0, lambda wl=w: self._draw_done(wl)),
                        error_cb      = lambda m: self.after(0, lambda msg=m:
                                           messagebox.showwarning("Tirage incomplet", msg,
                                                                  parent=self)),
                        bypass_6months = bypass,
                        nom_jeu        = nom_jeu,
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE"))

            threading.Thread(target=run, daemon=True).start()

    def _draw_done(self, winners):
        self.winners       = winners
        self.winner_urls   = {}
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in winners}
        self._update_tree()
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE")
        self.lbl_draw.config(
            text=f"✓  {len(winners)} gagnant(s) — à enregistrer via l'export ⑦",
            fg=C_GREEN)
        self._log(f"Tirage terminé : {len(winners)} gagnant(s) (en attente d'export).")

    def _draw_done_complement(self, new_winners):
        self.winners.extend(new_winners)
        self._drawn_phones.update(normalize_phone(w.get('phone', ''))
                                   for w in new_winners
                                   if normalize_phone(w.get('phone', '')))
        self._drawn_noms.update(normalize(w['nom']) for w in new_winners)
        self._update_tree()
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE")
        self.lbl_draw.config(
            text=f"✓  {len(self.winners)} gagnant(s) au total — à enregistrer via l'export ⑦",
            fg=C_GREEN)
        self._log(f"Complément : +{len(new_winners)} gagnant(s), "
                  f"total {len(self.winners)} (en attente d'export).")

    def _reload_draw(self):
        data = load_draw_cache(self.DRAW_CACHE)
        if not data or not data.get('winners'):
            messagebox.showinfo("Aucun cache",
                "Aucun tirage précédent trouvé.\n"
                "Le cache est créé automatiquement après chaque export Google Sheets.",
                parent=self)
            return
        nom = data.get('nom_jeu', '?')
        n   = len(data['winners'])
        dt  = data.get('exported_at', '')[:16].replace('T', ' ')
        if not messagebox.askyesno("Recharger le tirage",
                f"Recharger le tirage de :\n« {nom} »\n"
                f"({n} gagnant(s) exporté(s) le {dt})\n\n"
                f"Les gagnants actuels seront remplacés.", parent=self):
            return
        self.winners     = data['winners']
        self.winner_urls = data.get('winner_urls', {})
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in self.winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in self.winners}
        self._update_tree()
        self._update_session_label()
        self.lbl_draw.config(
            text=f"✓  {n} gagnant(s) rechargés (exporté le {dt})", fg=C_GREEN)
        self._log(f"Cache rechargé : {n} gagnant(s) pour « {nom} ».")

    def _reset_draw(self):
        if self.winners:
            if not messagebox.askyesno("Réinitialiser",
                    f"Effacer les {len(self.winners)} gagnant(s) actuels ?\n"
                    f"(ils ne seront PAS enregistrés dans l'historique)", parent=self):
                return
        self.winners       = []
        self.winner_urls   = {}
        self._drawn_phones = set()
        self._drawn_noms   = set()
        self._update_tree()
        self._update_session_label()
        self.lbl_draw.config(text="", fg=C_GREEN)
        self._log("Session de tirage réinitialisée.")

    def _update_session_label(self):
        n   = len(self.winners)
        tgt = self.nb_winners.get() if hasattr(self, 'nb_winners') else '?'
        self.lbl_session.config(
            text=f"Session : {n} gagnant(s)",
            fg=C_GREEN if n >= tgt else "#888")

    def _update_tree(self):
        self.tree.delete(*self.tree.get_children())
        for w in self.winners:
            self.tree.insert("", tk.END, values=(
                w['nom'], w['prenom'], w.get('ville', ''),
                w['email'], format_phone(w['phone'])
            ))

    # ⑥ Distribution des e-billets
    def _build_step6(self):
        f = self._section("Distribution des e-billets", "⑥")
        tk.Label(f,
                 text="Crée un sous-dossier par gagnant, déplace 2 e-billets et "
                      "récupère automatiquement le lien Dropbox via l'API.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 10))
        self.btn_distrib = ColorButton(
            f, text="📂   CRÉER LES DOSSIERS & DISTRIBUER LES BILLETS",
            command=self._do_distribute,
            bg=self.C_SPORT, font_size=11)
        self.btn_distrib.pack(anchor="w", pady=(0, 6))
        self.lbl_distrib = tk.Label(f, text="", bg=C_WHITE,
                                     fg=C_GREEN, font=("", 10))
        self.lbl_distrib.pack(anchor="w")

    def _do_distribute(self):
        if not self.winners:
            messagebox.showwarning("Tirage manquant",
                "Effectuez d'abord le tirage (étape ⑤).", parent=self)
            return
        partner  = self.v_partner.get()
        opposing = self.v_opposing.get()
        token    = self._get_dropbox_access_token()
        if not (partner and opposing):
            messagebox.showwarning("Clubs manquants",
                "Sélectionnez club partenaire et club adverse (étape ④).",
                parent=self)
            return

        tickets_dir = os.path.join(self.root_dir, partner, opposing)
        if not os.path.isdir(tickets_dir):
            messagebox.showerror("Dossier introuvable",
                f"Dossier introuvable :\n{tickets_dir}", parent=self)
            return

        tickets = self._list_tickets(tickets_dir)
        needed  = len(self.winners) * 2
        if len(tickets) < needed:
            messagebox.showerror("E-billets insuffisants",
                f"{needed} billets requis pour {len(self.winners)} gagnant(s), "
                f"seulement {len(tickets)} trouvé(s) dans :\n{tickets_dir}",
                parent=self)
            return

        if not messagebox.askyesno("Confirmation",
                f"Créer {len(self.winners)} dossiers et déplacer "
                f"{needed} e-billets ?\n\nDossier : {tickets_dir}", parent=self):
            return

        self.btn_distrib.config(state=tk.DISABLED, text="⏳  Distribution…")
        self.lbl_distrib.config(text="Distribution en cours…", fg=C_GRAY)
        self.update()

        def run():
            errors = []
            for i, winner in enumerate(self.winners):
                folder_name = f"{winner['prenom']} {winner['nom']}"
                winner_dir  = os.path.join(tickets_dir, folder_name)
                try:
                    os.makedirs(winner_dir, exist_ok=True)
                    for j in range(2):
                        shutil.move(
                            os.path.join(tickets_dir, tickets[i * 2 + j]),
                            os.path.join(winner_dir,  tickets[i * 2 + j]))
                    self.after(0, lambda m=f"✓  {folder_name} — billets déplacés": self._log(m))
                except Exception as e:
                    errors.append(folder_name)
                    self.after(0, lambda m=f"✗  {folder_name} : {e}": self._log(m))
                    continue

                # Récupération du lien Dropbox (étape séparée — n'annule pas le déplacement)
                url = ''
                if token:
                    try:
                        api_path = local_to_dropbox_api_path(winner_dir, self.root_dir)
                        if api_path:
                            # Retry jusqu'à 5 fois (Dropbox peut prendre du temps à synchroniser)
                            for attempt in range(1, 6):
                                try:
                                    url = get_or_create_dropbox_link(token, api_path)
                                    self.after(0, lambda m=f"   🔗 {folder_name} → {url}": self._log(m))
                                    break
                                except RuntimeError as e_retry:
                                    if 'not_found' in str(e_retry) and attempt < 5:
                                        self.after(0, lambda m=f"   ⏳ Dropbox sync en cours, tentative {attempt}/5…": self._log(m))
                                        time.sleep(4)
                                    else:
                                        raise
                        else:
                            dbx_root = _get_dropbox_root()
                            self.after(0, lambda m=f"   ⚠ {folder_name} : chemin Dropbox introuvable (root={dbx_root!r})": self._log(m))
                    except Exception as e_dbx:
                        self.after(0, lambda m=f"   ✗ Dropbox {folder_name} : {e_dbx}": self._log(m))
                self.winner_urls[winner['email']] = url

            def finish():
                self.btn_distrib.config(state=tk.NORMAL,
                    text="📂   CRÉER LES DOSSIERS & DISTRIBUER LES BILLETS")
                if errors:
                    self.lbl_distrib.config(
                        text=f"✗  {len(errors)} erreur(s) — voir journal", fg=C_RED)
                else:
                    self.lbl_distrib.config(
                        text=f"✓  {len(self.winners)} dossier(s) créé(s), "
                             f"billets distribués", fg=C_GREEN)
            self.after(0, finish)

        threading.Thread(target=run, daemon=True).start()

    # ⑦ Export Google Sheets
    def _build_step7(self):
        f = self._section("Export vers Google Sheets", "⑦")
        tk.Label(f,
                 text="Ajoute le tableau des gagnants dans l'onglet sélectionné en ③, "
                      "à la suite des tableaux existants.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 10))
        ColorButton(f, text="📊   EXPORTER VERS GOOGLE SHEETS",
                    command=self._do_export_sheet,
                    bg="#1A6B35", font_size=11).pack(anchor="w", pady=(0, 6))
        ColorButton(f, text="📥 Charger depuis Sheets",
                    command=self._import_from_sheet,
                    bg="#5D4037", font_size=10).pack(anchor="w", pady=(0, 6))
        self.lbl_sheets = tk.Label(f, text="", bg=C_WHITE,
                                    fg=C_GREEN, font=("", 10))
        self.lbl_sheets.pack(anchor="w")

    def _import_from_sheet(self):
        if not self.creds_path.get() or not self.v_tab_name.get():
            messagebox.showwarning("Configuration manquante",
                "Configurez les credentials et l'onglet (étape ③).", parent=self)
            return
        tab = self.v_tab_name.get()
        if not messagebox.askyesno("Charger depuis Sheets",
                f"Recharger les gagnants depuis l'onglet :\n« {tab} »\n\n"
                f"Les gagnants actuels seront remplacés.", parent=self):
            return
        self.lbl_sheets.config(text="⏳  Chargement…", fg=C_GRAY)
        self.update()

        def run():
            try:
                sh   = _sheets_client(self.creds_path.get())
                ws   = sh.worksheet(tab)
                rows = ws.get_all_values()
                # Find header row (contains "Nom", "Prénom", "Email")
                hdr_idx = None
                for i, row in enumerate(rows):
                    if len(row) >= 4 and row[0].strip() == "Nom" and "mail" in row[3].lower():
                        hdr_idx = i
                        break
                if hdr_idx is None:
                    self.after(0, lambda: self.lbl_sheets.config(
                        text="✗  Impossible de trouver les en-têtes dans cet onglet.", fg=C_RED))
                    return
                winners = []
                winner_urls = {}
                for row in rows[hdr_idx + 1:]:
                    if not row or not row[0].strip():
                        continue
                    nom    = row[0].strip() if len(row) > 0 else ''
                    prenom = row[1].strip() if len(row) > 1 else ''
                    ville  = row[2].strip() if len(row) > 2 else ''
                    email  = row[3].strip() if len(row) > 3 else ''
                    phone  = row[4].strip() if len(row) > 4 else ''
                    lien   = row[5].strip() if len(row) > 5 else ''
                    if not nom and not email:
                        continue
                    w = {'nom': nom, 'prenom': prenom, 'ville': ville,
                         'email': email, 'phone': phone}
                    winners.append(w)
                    if lien:
                        winner_urls[email] = lien
                n = len(winners)
                self.winners     = winners
                self.winner_urls = winner_urls
                self._drawn_phones = {normalize_phone(w.get('phone',''))
                                       for w in winners
                                       if normalize_phone(w.get('phone',''))}
                self._drawn_noms   = {normalize(w['nom']) for w in winners}
                self.after(0, self._update_tree)
                self.after(0, self._update_session_label)
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✓  {n} gagnant(s) rechargé(s) depuis « {tab} ».", fg=C_GREEN))
                self.after(0, lambda: self._log(
                    f"Import Sheets : {n} gagnant(s) rechargé(s) depuis « {tab} »."))
            except Exception as e:
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✗  Erreur : {e}", fg=C_RED))

        threading.Thread(target=run, daemon=True).start()

    def _do_export_sheet(self):
        if not self.winners:
            messagebox.showwarning("Tirage manquant",
                "Effectuez d'abord le tirage (étape ⑤).", parent=self)
            return
        if not self.creds_path.get() or not self.v_tab_name.get():
            messagebox.showwarning("Configuration manquante",
                "Configurez les credentials et l'onglet (étape ③).", parent=self)
            return
        if not GSPREAD_OK:
            messagebox.showerror("Module manquant",
                "pip install gspread google-auth", parent=self)
            return

        self.lbl_sheets.config(text="⏳  Export en cours…", fg=C_GRAY)
        self.update()

        nom_jeu = self.gv['nom_jeu'].get()
        date    = self.gv['date'].get()
        lieu    = self.gv['lieu'].get()
        tab     = self.v_tab_name.get()
        bypass  = self._bypass_6months.get()

        def run():
            try:
                sh  = _sheets_client(self.creds_path.get())
                ws  = sh.worksheet(tab)
                row = sports_export_to_sheet(
                    ws, self.winners, nom_jeu, date, lieu, self.winner_urls)
                col_inserted = [False]
                nom_jeu_export = nom_jeu or tab
                for w in self.winners:
                    try:
                        register_winner_in_history(sh, w, nom_jeu_export, col_inserted)
                    except Exception as ex:
                        self.after(0, lambda err=str(ex): self._log(
                            f"⚠  Historique : {err}"))
                save_draw_cache(self.DRAW_CACHE, self.winners,
                                self.winner_urls, nom_jeu_export)
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✓  Tableau ajouté dans « {tab} » à partir de la ligne {row}",
                    fg=C_GREEN))
                self.after(0, lambda: self._log(
                    f"Sheets : tableau exporté dans « {tab} » (ligne {row})"))
            except Exception as e:
                err = str(e)
                self.after(0, lambda: self.lbl_sheets.config(
                    text=f"✗  Erreur : {err}", fg=C_RED))
                self.after(0, lambda: self._log(f"Erreur export Sheets : {err}"))

        threading.Thread(target=run, daemon=True).start()

    # ⑧ Modèle d'email & Envoi
    def _build_step8(self):
        f = self._section("Modèle d'email & Envoi", "⑧")
        tpl_row = tk.Frame(f, bg=C_WHITE)
        tpl_row.pack(fill=tk.X)
        tk.Label(tpl_row, text="Modèle :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self.tpl_var   = tk.StringVar()
        self.tpl_combo = ttk.Combobox(tpl_row, textvariable=self.tpl_var,
                                       state="readonly", width=28, font=("", 10))
        self.tpl_combo.pack(side=tk.LEFT, padx=8)
        self._refresh_templates()
        tpl_btns = tk.Frame(f, bg=C_WHITE)
        tpl_btns.pack(fill=tk.X, pady=(4, 0))
        for txt, cmd in [("＋ Nouveau", self._tpl_new),
                          ("✏  Modifier", self._tpl_edit),
                          ("🗑  Supprimer", self._tpl_del)]:
            ColorButton(tpl_btns, text=txt, command=cmd,
                        bg="#444", font_size=9, padx=10, pady=5).pack(side=tk.LEFT, padx=3)
        tk.Label(f,
                 text="Variable supplémentaire disponible : {lien_dropbox}",
                 bg=C_WHITE, fg=C_GRAY, font=("", 9)).pack(anchor="w", pady=(4, 10))
        row2 = tk.Frame(f, bg=C_WHITE)
        row2.pack(fill=tk.X)
        ColorButton(row2, text=f"📧  Test → {TEST_EMAIL}",
                    command=self._send_test,
                    bg=C_BLUE, font_size=10).pack(side=tk.LEFT, padx=(0, 10))
        ColorButton(row2, text="🚀  Envoyer aux gagnants",
                    command=self._send_all,
                    bg=C_GREEN, font_size=10).pack(side=tk.LEFT)
        self.lbl_send = tk.Label(f, text="", bg=C_WHITE,
                                  fg=C_GREEN, font=("", 10))
        self.lbl_send.pack(anchor="w", pady=(8, 0))

    def _refresh_templates(self):
        self.templates = load_templates()
        names = [t['name'] for t in self.templates]
        self.tpl_combo['values'] = names
        if names and not self.tpl_var.get():
            self.tpl_var.set(names[0])

    def _get_tpl(self):
        name = self.tpl_var.get()
        return next((t for t in self.templates if t['name'] == name), None)

    def _tpl_new(self):
        def on_save(tpl):
            self.templates = load_templates()
            self.templates.append(tpl)
            save_templates(self.templates)
            self._refresh_templates()
            self.tpl_var.set(tpl['name'])
            self._log(f"Modèle « {tpl['name']} » créé.")
        TemplateEditor(self, on_save=on_save)

    def _tpl_edit(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Sélection", "Sélectionnez un modèle.", parent=self)
            return
        def on_save(updated):
            self.templates = load_templates()
            try:
                idx = next(i for i, t in enumerate(self.templates) if t['name'] == tpl['name'])
                self.templates[idx] = updated
            except StopIteration:
                self.templates.append(updated)
            save_templates(self.templates)
            self._refresh_templates()
            self.tpl_var.set(updated['name'])
            self._log(f"Modèle « {updated['name']} » mis à jour.")
        TemplateEditor(self, template=tpl, on_save=on_save)

    def _tpl_del(self):
        tpl = self._get_tpl()
        if not tpl:
            return
        if messagebox.askyesno("Supprimer",
                f"Supprimer le modèle « {tpl['name']} » ?", parent=self):
            self.templates = load_templates()
            self.templates = [t for t in self.templates if t['name'] != tpl['name']]
            save_templates(self.templates)
            self._refresh_templates()
            self._log(f"Modèle « {tpl['name']} » supprimé.")

    def _variables(self, winner=None):
        d = {k: v.get() for k, v in self.gv.items()}
        if winner:
            d["prenom"]       = winner['prenom']
            d["nom"]          = winner['nom']
            d["lien_dropbox"] = self.winner_urls.get(winner['email'], '')
        else:
            d["prenom"]       = "Pascal"
            d["nom"]          = "Thomas"
            d["lien_dropbox"] = "(lien dropbox)"
        return d

    def _send_test(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.", parent=self)
            return

        if self.winners:
            w = self.winners[0]
            v = self._variables(winner=w)
        else:
            w = None
            v = self._variables()

        self.lbl_send.config(text="⏳  Envoi du mail de test…", fg=C_GRAY)
        self.update()

        def run():
            ok_count, errs = 0, []
            subject = f"[TEST] {apply_vars(tpl['subject'], v)}"
            html    = apply_vars(tpl['html'],  v)
            plain   = apply_vars(tpl['plain'], v)
            try:
                send_smtp(TEST_EMAIL, subject, html, plain)
                ok_count += 1
                name = f"{w['prenom']} {w['nom']}" if w else "test"
                self.after(0, lambda n=name: self._log(
                    f"✓  Test ({n}) → {TEST_EMAIL}"))
            except Exception as e:
                errs.append(str(e))
                self.after(0, lambda err=str(e): self._log(
                    f"✗  Erreur SMTP : {err}"))

            def finish():
                if not errs:
                    self.lbl_send.config(
                        text=f"✓  Mail de test envoyé à {TEST_EMAIL}",
                        fg=C_GREEN)
                    messagebox.showinfo("Test envoyé",
                        f"Mail de test envoyé à {TEST_EMAIL}\n"
                        f"(sujet préfixé [TEST])", parent=self)
                else:
                    self.lbl_send.config(
                        text=f"✗  Erreur SMTP : {errs[0]}", fg=C_RED)
                    messagebox.showerror("Erreur SMTP", errs[0], parent=self)
            self.after(0, finish)

        threading.Thread(target=run, daemon=True).start()

    def _send_all(self):
        if not self.winners:
            messagebox.showwarning("Tirage", "Effectuez d'abord le tirage (⑤).",
                                   parent=self)
            return
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.", parent=self)
            return
        if not self.winner_urls and not messagebox.askyesno(
                "Liens manquants",
                "La distribution n'a pas encore été effectuée.\n"
                "{lien_dropbox} sera vide. Continuer ?", parent=self):
            return
        if not messagebox.askyesno("Confirmation",
                f"Envoyer {len(self.winners)} email(s) aux gagnants ?",
                parent=self):
            return
        self.lbl_send.config(text="⏳  Envoi en cours…", fg=C_GRAY)
        self.update()

        def run():
            ok_count, errs = 0, []
            for w in self.winners:
                if not w['email']:
                    continue
                v       = self._variables(winner=w)
                subject = apply_vars(tpl['subject'], v)
                html    = apply_vars(tpl['html'],    v)
                plain   = apply_vars(tpl['plain'],   v)
                try:
                    send_smtp(w['email'], subject, html, plain)
                    ok_count += 1
                    ww = dict(w)
                    self.after(0, lambda x=ww: self._log(
                        f"✓  {x['prenom']} {x['nom']} → {x['email']}"))
                except Exception as e:
                    errs.append(w['email'])
                    ww, ee = dict(w), str(e)
                    self.after(0, lambda x=ww, err=ee: self._log(
                        f"✗  {x['email']} : {err}"))
            msg   = f"✓  {ok_count} email(s) envoyé(s)"
            if errs:
                msg += f"  —  {len(errs)} erreur(s)"
            self.after(0, lambda: self.lbl_send.config(
                text=msg, fg=C_GREEN if not errs else C_RED))

        threading.Thread(target=run, daemon=True).start()

    # Journal
    def _build_log(self):
        f = self._section("Journal", "📋")
        self.log_widget = scrolledtext.ScrolledText(
            f, height=8, wrap=tk.WORD,
            bg="#1C1C1E", fg="#D4D4D4",
            font=("Courier", 10), insertbackground=C_WHITE)
        self.log_widget.pack(fill=tk.BOTH, expand=True)
        self.log_widget.config(state=tk.DISABLED)

# ══════════════════════════════════════════════════════════
#  Export Google Sheets – variante Spectacle
# ══════════════════════════════════════════════════════════

def spectacle_export_to_sheet(creds_path, tab_name, winners, game_info, winner_urls):
    """
    Crée un onglet pour le spectacle avec colonne lien e-billet (style Flash FM rouge).
    La 'liste des gagnants' est déjà mise à jour par draw_with_checks pendant le tirage.
    """
    sh = _sheets_client(creds_path)
    try:
        sh.del_worksheet(sh.worksheet(tab_name))
    except gspread.exceptions.WorksheetNotFound:
        pass
    ws = sh.add_worksheet(title=tab_name, rows=len(winners) + 5, cols=6)

    title  = (f"{game_info['nom_jeu']}  –  "
              f"{game_info['date']}  –  {game_info['lieu']}")
    header = ["Nom", "Prénom", "Ville", "Email", "Téléphone", "Lien e-billet"]
    data   = [
        [w['nom'], w['prenom'], w.get('ville', ''),
         w['email'], format_phone(w['phone']),
         winner_urls.get(w['email'], '')]
        for w in winners
    ]
    ws.update("A1", [[title, "", "", "", "", ""], ["", "", "", "", "", ""],
                     header] + data)

    sid    = ws.id
    n_data = len(winners)
    _RED   = {"red": 0.75, "green": 0.05, "blue": 0.05}
    _NAVY  = {"red": 0.13, "green": 0.24, "blue": 0.49}
    _WHITE = {"red": 1.0,  "green": 1.0,  "blue": 1.0}
    _GRAY  = {"red": 0.75, "green": 0.75, "blue": 0.75}
    _ALT   = {"red": 0.98, "green": 0.95, "blue": 0.99}

    def _bdr(color, w=1):
        s = {"style": "SOLID", "width": w, "color": color}
        return {"top": s, "bottom": s, "left": s, "right": s}

    sh.batch_update({"requests": [
        {"mergeCells": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "mergeType": "MERGE_ALL"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "backgroundColor": _RED, "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "textFormat": {"bold": True, "fontSize": 13, "foregroundColor": _WHITE}}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)"}},
        {"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "ROWS",
                      "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 42}, "fields": "pixelSize"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 2, "endRowIndex": 3,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "backgroundColor": _NAVY, "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "textFormat": {"bold": True, "fontSize": 10, "foregroundColor": _WHITE},
                "borders": _bdr(_NAVY, 2)}},
            "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat,borders)"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 3, "endRowIndex": 3 + n_data,
                      "startColumnIndex": 0, "endColumnIndex": 6},
            "cell": {"userEnteredFormat": {
                "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE",
                "textFormat": {"fontSize": 10}, "borders": _bdr(_GRAY)}},
            "fields": "userEnteredFormat(horizontalAlignment,verticalAlignment,textFormat,borders)"}},
        {"addBanding": {
            "bandedRange": {
                "range": {"sheetId": sid, "startRowIndex": 3, "endRowIndex": 3 + n_data,
                          "startColumnIndex": 0, "endColumnIndex": 6},
                "rowProperties": {
                    "firstBandColorStyle":  {"rgbColor": _WHITE},
                    "secondBandColorStyle": {"rgbColor": _ALT}}}}},
        {"autoResizeDimensions": {
            "dimensions": {"sheetId": sid, "dimension": "COLUMNS",
                           "startIndex": 0, "endIndex": 5}}},
    ]})
    return (f"https://docs.google.com/spreadsheets/d/"
            f"{SPREADSHEET_ID}/edit#gid={sid}")


# ══════════════════════════════════════════════════════════
#  SpectacleApp – E-Billets Spectacle
# ══════════════════════════════════════════════════════════

class SpectacleApp(SmsMixin, tk.Toplevel):
    C_SPECTACLE = "#7B1FA2"  # violet
    DRAW_CACHE  = DRAW_CACHE_SPECTACLE

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Flash FM – E-Billets Spectacle")
        self.geometry("1200x900")
        self.minsize(900, 700)
        self.configure(bg=C_LIGHT)
        self.resizable(True, True)

        cfg               = load_spectacle_config()
        self.events       = load_events()
        self.templates    = load_templates()
        self.participants = []
        self.winners      = []
        self.winner_urls  = {}
        self._bypass_6months = tk.BooleanVar(value=False)
        self._drawn_phones   = set()
        self._drawn_noms     = set()
        self.creds_path   = tk.StringVar(
            value=find_credentials_file() or '')
        self.v_dbx_key     = tk.StringVar(value=cfg.get('dropbox_app_key', ''))
        self.v_dbx_secret  = tk.StringVar(value=cfg.get('dropbox_app_secret', ''))
        self.v_dbx_refresh = tk.StringVar(value=cfg.get('dropbox_refresh_token', ''))
        self.root_dir     = cfg.get('billets_root', DEFAULT_ROOT)
        self._init_sms()

        self._build_header()
        self._build_scroll_area()

    def _build_header(self):
        h = tk.Frame(self, bg=self.C_SPECTACLE)
        h.pack(fill=tk.X)
        tk.Label(h, text="FLASH FM", bg=self.C_SPECTACLE, fg=C_RED,
                 font=("", 20, "bold"), pady=10).pack(side=tk.LEFT, padx=20)
        tk.Label(h, text="E-Billets Spectacle",
                 bg=self.C_SPECTACLE, fg=C_WHITE, font=("", 12)).pack(side=tk.LEFT)

    def _build_scroll_area(self):
        container = tk.Frame(self, bg=C_LIGHT)
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(container, bg=C_LIGHT, highlightthickness=0)
        sb = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._inner = tk.Frame(canvas, bg=C_LIGHT)
        win_id = canvas.create_window((0, 0), window=self._inner, anchor="nw")
        self._cols_frame = tk.Frame(self._inner, bg=C_LIGHT)
        self._cols_frame.pack(fill=tk.X)
        self._cols_frame.columnconfigure(0, weight=1, uniform="halves")
        self._cols_frame.columnconfigure(1, weight=1, uniform="halves")
        self._left_col  = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._right_col = tk.Frame(self._cols_frame, bg=C_LIGHT)
        self._left_col.grid(row=0, column=0, sticky="nsew")
        self._right_col.grid(row=0, column=1, sticky="nsew")
        self._inner.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
            lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.bind_all("<MouseWheel>",
            lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))
        self._build_steps()
        tk.Frame(self._inner, bg=C_LIGHT, height=24).pack()

    def _section(self, title, number, color=None):
        parent = getattr(self, '_current_col', self._inner)
        outer = tk.Frame(parent, bg=C_LIGHT)
        outer.pack(fill=tk.X, padx=18, pady=(10, 2))
        hdr = tk.Frame(outer, bg=color or self.C_SPECTACLE)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=f"   {number}   {title}", bg=self.C_SPECTACLE,
                 fg=C_WHITE, font=("", 11, "bold"), anchor="w",
                 pady=7).pack(fill=tk.X)
        body = tk.Frame(outer, bg=C_WHITE, bd=1, relief=tk.GROOVE)
        body.pack(fill=tk.X)
        inner = tk.Frame(body, bg=C_WHITE, padx=16, pady=12)
        inner.pack(fill=tk.X)
        return inner

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_widget.config(state=tk.NORMAL)
        self.log_widget.insert(tk.END, f"[{ts}]  {msg}\n")
        self.log_widget.see(tk.END)
        self.log_widget.config(state=tk.DISABLED)

    def _build_steps(self):
        self._current_col = self._left_col
        self._build_step1()
        self._build_step2()
        self._build_step3()
        self._build_step4()
        self._current_col = self._right_col
        self._build_step5()
        self._build_step6()
        self._build_step7()
        self._build_step8()
        self._build_step_sms("⑨")
        del self._current_col
        self._build_log()

    # ① Paramètres du spectacle
    def _build_step1(self):
        f = self._section("Paramètres du spectacle", "①")
        self.gv = {}
        for i, (lbl, key, ph) in enumerate([
            ("Nom du jeu :",    "nom_jeu", "Grand Jeu Flash FM"),
            ("Date et heure :", "date",    "samedi 6 juin 2026 à 20h00"),
            ("Lieu :",          "lieu",    "Zénith Limoges Métropole"),
        ]):
            tk.Label(f, text=lbl, bg=C_WHITE, width=18, anchor="w",
                     font=("", 10)).grid(row=i, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=ph)
            self.gv[key] = var
            ttk.Entry(f, textvariable=var, width=52).grid(
                row=i, column=1, sticky="ew", padx=8)
        tk.Label(f, text="Nombre de gagnants :", bg=C_WHITE, width=18,
                 anchor="w", font=("", 10)).grid(row=3, column=0, sticky="w", pady=4)
        self.nb_winners = tk.IntVar(value=5)
        ttk.Spinbox(f, from_=1, to=100, textvariable=self.nb_winners,
                    width=6, font=("", 11)).grid(row=3, column=1, sticky="w", padx=8)
        f.columnconfigure(1, weight=1)

    # ② Fichier CSV participants
    def _build_step2(self):
        f = self._section("Fichier CSV des participants", "②")
        row = tk.Frame(f, bg=C_WHITE)
        row.pack(fill=tk.X)
        ColorButton(row, text="📂   Choisir le fichier CSV",
                    command=self._pick_csv,
                    bg=self.C_SPECTACLE, font_size=10).pack(side=tk.LEFT)
        self.lbl_csv = tk.Label(row, text="Aucun fichier sélectionné",
                                 bg=C_WHITE, fg=C_GRAY, font=("", 10))
        self.lbl_csv.pack(side=tk.LEFT, padx=12)

        # Filtre départements (masqué jusqu'au chargement d'un CSV avec CP)
        self._dept_frame = tk.Frame(f, bg=C_WHITE)
        tk.Label(self._dept_frame, text="Filtrer par département :",
                 bg=C_WHITE, font=("", 10, "bold")).pack(anchor="w", pady=(8, 2))
        cb_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        cb_row.pack(anchor="w")
        self._dept_vars = {}
        for dept in DEPT_FILTER_DEFAULT:
            var = tk.BooleanVar(value=False)
            self._dept_vars[dept] = var
            tk.Checkbutton(cb_row, text=f"Dép. {dept}", variable=var,
                           bg=C_WHITE, font=("", 10),
                           command=self._update_dept_info).pack(side=tk.LEFT, padx=4)
        btn_row = tk.Frame(self._dept_frame, bg=C_WHITE)
        btn_row.pack(anchor="w", pady=(4, 0))
        ColorButton(btn_row, text="Tout cocher",   command=self._dept_check_all,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT, padx=(0, 6))
        ColorButton(btn_row, text="Tout décocher", command=self._dept_uncheck_all,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT)
        self.lbl_dept_info = tk.Label(self._dept_frame, text="", bg=C_WHITE,
                                      fg=C_BLUE, font=("", 10))
        self.lbl_dept_info.pack(anchor="w", pady=(4, 0))

    def _dept_check_all(self):
        for v in self._dept_vars.values():
            v.set(True)
        self._update_dept_info()

    def _dept_uncheck_all(self):
        for v in self._dept_vars.values():
            v.set(False)
        self._update_dept_info()

    def _update_dept_info(self):
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        if not selected:
            self.lbl_dept_info.config(text="Aucun filtre — tous les participants inclus")
            return
        pool = apply_dept_filter(self.participants, selected)
        self.lbl_dept_info.config(
            text=f"Dép. {', '.join(sorted(selected))} → {len(pool)} participant(s) éligible(s)")

    def _get_dept_filtered(self):
        selected = [d for d, v in self._dept_vars.items() if v.get()]
        return apply_dept_filter(self.participants, selected)

    def _pick_csv(self):
        path = filedialog.askopenfilename(
            title="Fichier CSV participants",
            filetypes=[("CSV", "*.csv"), ("Tous", "*.*")])
        if not path:
            return
        try:
            self.participants = parse_csv(path)
            self.lbl_csv.config(
                text=f"{os.path.basename(path)} — {len(self.participants)} participant(s)",
                fg=C_DARK, font=("", 10))
            self._log(f"CSV chargé : {len(self.participants)} participant(s) uniques.")
            has_cp = any(p.get('cp') for p in self.participants)
            if has_cp:
                self._dept_frame.pack(fill=tk.X, pady=(6, 0))
                self._update_dept_info()
            else:
                self._dept_frame.pack_forget()
        except Exception as e:
            messagebox.showerror("Erreur CSV", str(e), parent=self)

    # ③ Configuration Google Sheets & Dropbox
    def _build_step3(self):
        f = self._section("Configuration Google Sheets & Dropbox", "③")

        cred_row = tk.Frame(f, bg=C_WHITE)
        cred_row.pack(fill=tk.X, pady=(0, 4))
        tk.Label(cred_row, text="Credentials Google :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        _auto = self.creds_path.get()
        self.lbl_creds = tk.Label(
            cred_row,
            text=os.path.basename(_auto) if _auto else "Aucun fichier",
            bg=C_WHITE,
            fg=C_DARK if _auto else C_GRAY,
            font=("", 10, "italic"))
        self.lbl_creds.pack(side=tk.LEFT, padx=8)
        ColorButton(cred_row, text="📂  Choisir",
                    command=self._pick_creds,
                    bg=self.C_SPECTACLE, font_size=9).pack(side=tk.LEFT)

        tk.Frame(f, bg=C_LGRAY, height=1).pack(fill=tk.X, pady=(8, 6))
        tk.Label(f, text="Connexion Dropbox (token permanent) :",
                 bg=C_WHITE, font=("", 10, "bold")).pack(anchor="w")
        tk.Label(f,
                 text="Sur https://www.dropbox.com/developers/apps → votre app → "
                      "onglet Settings → copiez App key et App secret.",
                 bg=C_WHITE, fg=C_GRAY, font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(2, 6))

        for label, var, show in [
            ("App key :",    self.v_dbx_key,    ""),
            ("App secret :", self.v_dbx_secret, "*"),
        ]:
            r = tk.Frame(f, bg=C_WHITE)
            r.pack(fill=tk.X, pady=2)
            tk.Label(r, text=label, bg=C_WHITE, width=12,
                     anchor="w", font=("", 10)).pack(side=tk.LEFT)
            ttk.Entry(r, textvariable=var, width=36,
                      show=show, font=("", 9)).pack(side=tk.LEFT)

        row_auth = tk.Frame(f, bg=C_WHITE)
        row_auth.pack(fill=tk.X, pady=(6, 2))
        ColorButton(row_auth, text="🌐  Étape 1 : Ouvrir l'autorisation Dropbox",
                    command=self._dbx_open_auth,
                    bg=self.C_SPECTACLE, font_size=9).pack(side=tk.LEFT)

        row_code = tk.Frame(f, bg=C_WHITE)
        row_code.pack(fill=tk.X, pady=2)
        tk.Label(row_code, text="Code obtenu :", bg=C_WHITE, width=14,
                 anchor="w", font=("", 10)).pack(side=tk.LEFT)
        self.v_dbx_code = tk.StringVar()
        ttk.Entry(row_code, textvariable=self.v_dbx_code,
                  width=34, font=("", 9)).pack(side=tk.LEFT)
        ColorButton(row_code, text="✅  Étape 2 : Valider",
                    command=self._dbx_validate_code,
                    bg="#2e7d32", font_size=9).pack(side=tk.LEFT, padx=8)

        self.lbl_dbx_status = tk.Label(f, text="", bg=C_WHITE,
                                        font=("", 9, "italic"))
        self.lbl_dbx_status.pack(anchor="w", pady=(2, 0))
        self._dbx_refresh_status()

        tk.Frame(f, bg=C_LGRAY, height=1).pack(fill=tk.X, pady=(8, 4))
        root_row = tk.Frame(f, bg=C_WHITE)
        root_row.pack(fill=tk.X)
        tk.Label(root_row, text="Dossier racine e-billets :",
                 bg=C_WHITE, font=("", 10)).pack(side=tk.LEFT)
        ColorButton(root_row, text="📁  Choisir…", command=self._pick_root_dir,
                    bg=C_GRAY, font_size=9).pack(side=tk.LEFT, padx=8)
        self.lbl_root_dir = tk.Label(root_row, text=self.root_dir,
                                     bg=C_WHITE, fg=C_DARK, font=("", 9))
        self.lbl_root_dir.pack(side=tk.LEFT)

    def _pick_creds(self):
        path = filedialog.askopenfilename(
            title="Credentials Google (.json)",
            filetypes=[("JSON", "*.json"), ("Tous", "*.*")])
        if path:
            self.creds_path.set(path)
            self.lbl_creds.config(text=os.path.basename(path),
                                   fg=C_DARK, font=("", 10))

    def _pick_root_dir(self):
        path = filedialog.askdirectory(
            title="Choisir le dossier racine des e-billets",
            initialdir=self.root_dir if os.path.isdir(self.root_dir) else os.path.expanduser("~"))
        if path:
            self.root_dir = path
            self.lbl_root_dir.config(text=path)
            cfg = load_spectacle_config()
            cfg['billets_root'] = path
            save_spectacle_config(cfg)

    def _dbx_refresh_status(self):
        if self.v_dbx_refresh.get().strip():
            self.lbl_dbx_status.config(
                text="✅  Connexion Dropbox configurée (token permanent actif).",
                fg=C_GREEN)
        else:
            self.lbl_dbx_status.config(
                text="⚠  Pas encore autorisé — suivez les étapes ci-dessus.",
                fg="#e65100")

    def _dbx_open_auth(self):
        app_key = self.v_dbx_key.get().strip()
        if not app_key:
            messagebox.showwarning("App key manquante",
                "Saisissez l'App key Dropbox.", parent=self)
            return
        import webbrowser
        webbrowser.open(dropbox_get_auth_url(app_key))
        self._log("Navigateur ouvert → autorisez l'application puis collez le code.")

    def _dbx_validate_code(self):
        app_key    = self.v_dbx_key.get().strip()
        app_secret = self.v_dbx_secret.get().strip()
        code       = self.v_dbx_code.get().strip()
        if not (app_key and app_secret and code):
            messagebox.showwarning("Champs manquants",
                "App key, App secret et code sont requis.", parent=self)
            return
        try:
            resp = dropbox_exchange_code(app_key, app_secret, code)
        except Exception as e:
            messagebox.showerror("Erreur OAuth", str(e), parent=self)
            return
        refresh_token = resp.get('refresh_token', '')
        if not refresh_token:
            messagebox.showerror("Erreur OAuth",
                f"Pas de refresh_token :\n{resp}", parent=self)
            return
        self.v_dbx_refresh.set(refresh_token)
        cfg = load_spectacle_config()
        cfg['dropbox_app_key']       = app_key
        cfg['dropbox_app_secret']    = app_secret
        cfg['dropbox_refresh_token'] = refresh_token
        save_spectacle_config(cfg)
        self.v_dbx_code.set('')
        self._dbx_refresh_status()
        self._log("✅  Token permanent Dropbox enregistré.")

    def _get_dropbox_access_token(self):
        key     = self.v_dbx_key.get().strip()
        secret  = self.v_dbx_secret.get().strip()
        refresh = self.v_dbx_refresh.get().strip()
        if not (key and secret and refresh):
            return None
        return dropbox_refresh_access_token(key, secret, refresh)

    # ④ Type d'événements & Événements
    def _build_step4(self):
        f = self._section("Type d'événements & Événements", "④")
        tk.Label(f,
                 text=f"Les e-billets sont cherchés dans {self.root_dir}"
                      "/[type]/[événement]/",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 10))

        cols = tk.Frame(f, bg=C_WHITE)
        cols.pack(fill=tk.X)

        left = tk.Frame(cols, bg=C_WHITE)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        tk.Label(left, text="Type d'événements :", bg=C_WHITE,
                 font=("", 10, "bold")).pack(anchor="w")
        self.v_type_evt = tk.StringVar()
        self.cb_type = ttk.Combobox(left, textvariable=self.v_type_evt,
                                     state="readonly", width=22, font=("", 10))
        self.cb_type.pack(fill=tk.X, pady=(4, 4))
        self.cb_type.bind("<<ComboboxSelected>>", lambda e: self._on_type_change())
        btn_t = tk.Frame(left, bg=C_WHITE)
        btn_t.pack(fill=tk.X)
        for txt, cmd in [("＋ Ajouter", self._add_type),
                          ("✎ Renommer", self._rename_type),
                          ("✕ Supprimer", self._del_type)]:
            ColorButton(btn_t, text=txt, command=cmd,
                        bg=self.C_SPECTACLE, font_size=8,
                        padx=8, pady=4).pack(side=tk.LEFT, padx=2, pady=2)

        right = tk.Frame(cols, bg=C_WHITE)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))
        tk.Label(right, text="Événement :", bg=C_WHITE,
                 font=("", 10, "bold")).pack(anchor="w")
        self.v_event = tk.StringVar()
        self.cb_event = ttk.Combobox(right, textvariable=self.v_event,
                                      state="readonly", width=22, font=("", 10))
        self.cb_event.pack(fill=tk.X, pady=(4, 4))
        self.cb_event.bind("<<ComboboxSelected>>",
                            lambda e: self._update_tickets_count())
        btn_e = tk.Frame(right, bg=C_WHITE)
        btn_e.pack(fill=tk.X)
        for txt, cmd in [("＋ Ajouter", self._add_event),
                          ("✎ Renommer", self._rename_event),
                          ("✕ Supprimer", self._del_event)]:
            ColorButton(btn_e, text=txt, command=cmd,
                        bg=self.C_SPECTACLE, font_size=8,
                        padx=8, pady=4).pack(side=tk.LEFT, padx=2, pady=2)

        self.lbl_tickets = tk.Label(f, text="", bg=C_WHITE,
                                     fg=C_GRAY, font=("", 9, "italic"))
        self.lbl_tickets.pack(anchor="w", pady=(8, 0))
        self._refresh_types()

    def _refresh_types(self):
        types = sorted(self.events.keys())
        self.cb_type['values'] = types
        if types and not self.v_type_evt.get():
            self.v_type_evt.set(types[0])
            self._on_type_change()

    def _on_type_change(self):
        t = self.v_type_evt.get()
        evts = sorted(self.events.get(t, []))
        self.cb_event['values'] = evts
        self.v_event.set(evts[0] if evts else '')
        self._update_tickets_count()

    def _refresh_events(self):
        t = self.v_type_evt.get()
        evts = sorted(self.events.get(t, []))
        self.cb_event['values'] = evts
        if evts and not self.v_event.get():
            self.v_event.set(evts[0])
        self._update_tickets_count()

    def _update_tickets_count(self):
        t  = self.v_type_evt.get()
        ev = self.v_event.get()
        if not (t and ev):
            self.lbl_tickets.config(text="")
            return
        folder = os.path.join(self.root_dir, t, ev)
        if not os.path.isdir(folder):
            self.lbl_tickets.config(
                text=f"⚠  Dossier introuvable : {folder}", fg=C_RED)
            return
        tickets = self._list_tickets(folder)
        needed  = self.nb_winners.get() * 2
        color   = C_GREEN if len(tickets) >= needed else C_RED
        self.lbl_tickets.config(
            text=f"{len(tickets)} e-billet(s) dans {folder}  (besoin : {needed})",
            fg=color)

    def _list_tickets(self, folder):
        exts = {'.pdf', '.pkpass', '.png', '.jpg', '.jpeg'}
        files = [f for f in os.listdir(folder)
                 if os.path.isfile(os.path.join(folder, f))
                 and os.path.splitext(f)[1].lower() in exts
                 and not f.startswith('.')]
        def _key(fn):
            m = re.search(r'(\d+)\s*$', os.path.splitext(fn)[0])
            return (int(m.group(1)) if m else float('inf'), fn)
        return sorted(files, key=_key)

    def _ask_name(self, title, prompt, initial=""):
        d = tk.Toplevel(self)
        d.title(title)
        d.resizable(False, False)
        d.grab_set()
        tk.Label(d, text=prompt, padx=16, pady=10).pack()
        var = tk.StringVar(value=initial)
        e = ttk.Entry(d, textvariable=var, width=30)
        e.pack(padx=16, pady=(0, 10))
        e.focus_set()
        result = [None]

        def ok(ev=None):
            result[0] = var.get().strip()
            d.destroy()

        e.bind("<Return>", ok)
        ColorButton(d, text="OK", command=ok, bg=self.C_SPECTACLE).pack(pady=(0, 12))
        d.wait_window()
        return result[0]

    def _add_type(self):
        name = self._ask_name("Nouveau type", "Nom du type d'événements :")
        if not name:
            return
        if name in self.events:
            messagebox.showwarning("Doublon", "Ce type existe déjà.", parent=self)
            return
        self.events[name] = []
        save_events(self.events)
        self._refresh_types()
        self.v_type_evt.set(name)
        self._on_type_change()
        os.makedirs(os.path.join(self.root_dir, name), exist_ok=True)

    def _rename_type(self):
        old = self.v_type_evt.get()
        if not old:
            return
        new = self._ask_name("Renommer", "Nouveau nom :", initial=old)
        if not new or new == old:
            return
        self.events[new] = self.events.pop(old)
        save_events(self.events)
        src = os.path.join(self.root_dir, old)
        dst = os.path.join(self.root_dir, new)
        if os.path.isdir(src):
            os.rename(src, dst)
        self._refresh_types()
        self.v_type_evt.set(new)
        self._on_type_change()

    def _del_type(self):
        t = self.v_type_evt.get()
        if not t:
            return
        if not messagebox.askyesno("Supprimer",
                f"Supprimer le type « {t} » ?", parent=self):
            return
        self.events.pop(t, None)
        save_events(self.events)
        self._refresh_types()

    def _add_event(self):
        t = self.v_type_evt.get()
        if not t:
            messagebox.showwarning("Type manquant",
                "Sélectionnez d'abord un type d'événement.", parent=self)
            return
        name = self._ask_name("Nouvel événement", "Nom de l'événement :")
        if not name:
            return
        if name in self.events.get(t, []):
            messagebox.showwarning("Doublon", "Cet événement existe déjà.", parent=self)
            return
        self.events.setdefault(t, []).append(name)
        save_events(self.events)
        os.makedirs(os.path.join(self.root_dir, t, name), exist_ok=True)
        self._refresh_events()
        self.v_event.set(name)
        self._update_tickets_count()

    def _rename_event(self):
        t   = self.v_type_evt.get()
        old = self.v_event.get()
        if not (t and old):
            return
        new = self._ask_name("Renommer", "Nouveau nom :", initial=old)
        if not new or new == old:
            return
        lst = self.events.get(t, [])
        if old in lst:
            lst[lst.index(old)] = new
        save_events(self.events)
        src = os.path.join(self.root_dir, t, old)
        dst = os.path.join(self.root_dir, t, new)
        if os.path.isdir(src):
            os.rename(src, dst)
        self._refresh_events()
        self.v_event.set(new)
        self._update_tickets_count()

    def _del_event(self):
        t  = self.v_type_evt.get()
        ev = self.v_event.get()
        if not (t and ev):
            return
        if not messagebox.askyesno("Supprimer",
                f"Supprimer l'événement « {ev} » ?", parent=self):
            return
        lst = self.events.get(t, [])
        if ev in lst:
            lst.remove(ev)
        save_events(self.events)
        self._refresh_events()

    # ⑤ Tirage au sort
    def _build_step5(self):
        f = self._section("Tirage au sort", "⑤")
        tk.Label(f,
                 text="Vérifie les joueurs bannis et les gains récents (< 6 mois) "
                      "dans « liste des gagnants » du Google Sheets. "
                      "Les gagnants sont enregistrés dans cet onglet lors de l'export (⑦).",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 6))

        bypass_row = tk.Frame(f, bg=C_WHITE)
        bypass_row.pack(fill=tk.X, pady=(0, 4))
        tk.Checkbutton(
            bypass_row,
            text="Ignorer la vérification 6 mois (participants peu nombreux)",
            variable=self._bypass_6months,
            bg=C_WHITE, font=("", 10),
            activebackground=C_WHITE,
        ).pack(side=tk.LEFT)
        tk.Label(bypass_row,
                 text="  ⚠ Si coché après un 1er tirage : tirage de complément "
                      "(ajoute des gagnants en privilégiant ceux dont le gain est le plus ancien)",
                 bg=C_WHITE, fg=C_RED, font=("", 8),
                 wraplength=500, justify=tk.LEFT).pack(side=tk.LEFT)

        btn_row = tk.Frame(f, bg=C_WHITE)
        btn_row.pack(fill=tk.X, pady=(4, 0))
        self.btn_draw = ColorButton(btn_row, text="🎲   LANCER LE TIRAGE AU SORT",
                                     command=self._do_draw,
                                     bg=self.C_SPECTACLE, font_size=12)
        self.btn_draw.pack(side=tk.LEFT, pady=(0, 12))
        ColorButton(btn_row, text="🗑  Réinitialiser",
                    command=self._reset_draw,
                    bg="#999", font_size=10).pack(side=tk.LEFT, padx=(12, 0), pady=(0, 12))
        ColorButton(btn_row, text="📂 Recharger",
                    command=self._reload_draw,
                    bg="#5D4037", font_size=10).pack(side=tk.LEFT, padx=(8, 0), pady=(0, 12))

        self.lbl_session = tk.Label(f, text="Session : 0 gagnant(s)",
                                     bg=C_WHITE, fg="#888", font=("", 9))
        self.lbl_session.pack(anchor="w", pady=(0, 4))

        cols = ("nom", "prenom", "ville", "email", "telephone")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=6)
        for col, lbl, w in [("nom","Nom",120), ("prenom","Prénom",100),
                              ("ville","Ville",110), ("email","Email",180),
                              ("telephone","Téléphone",110)]:
            self.tree.heading(col, text=lbl)
            self.tree.column(col, width=w, minwidth=60)
        self.tree.pack(fill=tk.X, pady=(10, 0))
        self.lbl_draw = tk.Label(f, text="", bg=C_WHITE, font=("", 10))
        self.lbl_draw.pack(anchor="w", pady=(6, 0))

    def _do_draw(self):
        if not self.participants:
            messagebox.showwarning("CSV", "Chargez d'abord le fichier CSV (②).",
                                   parent=self)
            return
        if not self.creds_path.get():
            messagebox.showwarning("Credentials",
                "Sélectionnez les credentials Google (③).", parent=self)
            return
        n = self.nb_winners.get()

        filtered = self._get_dept_filtered()
        if len(filtered) < len(self.participants):
            self._log(f"Filtre départements : {len(filtered)} participant(s) sur "
                      f"{len(self.participants)} après filtrage.")

        bypass          = self._bypass_6months.get()
        nom_jeu         = self.gv['nom_jeu'].get()
        complement_mode = len(self.winners) > 0 and bypass
        n_needed        = n - len(self.winners) if complement_mode else n

        if complement_mode:
            self.btn_draw.config(state=tk.DISABLED,
                                  text=f"⏳  Tirage de complément ({n_needed} place(s))…")
            self.lbl_draw.config(text="Chargement des données…", fg=C_GRAY)
            self.update()

            existing = list(self.winners)
            exc_noms = set(self._drawn_noms)

            def run_complement():
                try:
                    draw_complementary(
                        filtered, n_needed, existing, exc_noms,
                        self.creds_path.get(), nom_jeu,
                        log_cb   = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb  = lambda w: self.after(0,
                                       lambda wl=w: self._draw_done_complement(wl)),
                        error_cb = lambda m: self.after(0, lambda msg=m:
                                       messagebox.showwarning("Tirage de complément", msg,
                                                              parent=self)),
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self._log(f"Erreur tirage complément : {e}"))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE AU SORT"))

            threading.Thread(target=run_complement, daemon=True).start()

        else:
            self.btn_draw.config(state=tk.DISABLED, text="⏳  Tirage en cours…")
            self.lbl_draw.config(text="Vérification des éligibilités en cours…", fg=C_GRAY)
            self.update()

            def run():
                try:
                    draw_with_checks(
                        filtered, n,
                        self.creds_path.get(), nom_jeu,
                        log_cb        = lambda m: self.after(0, lambda msg=m: self._log(msg)),
                        done_cb       = lambda w: self.after(0, lambda wl=w: self._draw_done(wl)),
                        error_cb      = lambda m: self.after(0, lambda msg=m:
                                           messagebox.showwarning("Tirage incomplet", msg,
                                                                  parent=self)),
                        bypass_6months = bypass,
                        dry_run        = True,
                    )
                except Exception as e:
                    self.after(0, lambda: self.lbl_draw.config(
                        text=f"✗  Erreur : {e}", fg=C_RED))
                    self.after(0, lambda: self._log(f"Erreur tirage : {e}"))
                    self.after(0, lambda: self.btn_draw.config(
                        state=tk.NORMAL, text="🎲   LANCER LE TIRAGE AU SORT"))

            threading.Thread(target=run, daemon=True).start()

    def _draw_done(self, winners):
        self.winners       = winners
        self.winner_urls   = {}
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in winners}
        self.tree.delete(*self.tree.get_children())
        for w in winners:
            self.tree.insert("", tk.END, values=(
                w['nom'], w['prenom'], w.get('ville', ''),
                w['email'], format_phone(w['phone'])))
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE AU SORT")
        self.lbl_draw.config(
            text=f"✓  {len(winners)} gagnant(s) — à enregistrer via l'export ⑦",
            fg=C_GREEN)
        self._log(f"Tirage terminé : {len(winners)} gagnant(s) (en attente d'export).")

    def _draw_done_complement(self, new_winners):
        self.winners.extend(new_winners)
        self._drawn_phones.update(normalize_phone(w.get('phone', ''))
                                   for w in new_winners
                                   if normalize_phone(w.get('phone', '')))
        self._drawn_noms.update(normalize(w['nom']) for w in new_winners)
        self.tree.delete(*self.tree.get_children())
        for w in self.winners:
            self.tree.insert("", tk.END, values=(
                w['nom'], w['prenom'], w.get('ville', ''),
                w['email'], format_phone(w['phone'])))
        self._update_session_label()
        self.btn_draw.config(state=tk.NORMAL, text="🎲   LANCER LE TIRAGE AU SORT")
        self.lbl_draw.config(
            text=f"✓  {len(self.winners)} gagnant(s) au total — à enregistrer via l'export ⑦",
            fg=C_GREEN)
        self._log(f"Complément : +{len(new_winners)} gagnant(s), "
                  f"total {len(self.winners)} (en attente d'export).")

    def _reload_draw(self):
        data = load_draw_cache(self.DRAW_CACHE)
        if not data or not data.get('winners'):
            messagebox.showinfo("Aucun cache",
                "Aucun tirage précédent trouvé.\n"
                "Le cache est créé automatiquement après chaque export Google Sheets.",
                parent=self)
            return
        nom = data.get('nom_jeu', '?')
        n   = len(data['winners'])
        dt  = data.get('exported_at', '')[:16].replace('T', ' ')
        if not messagebox.askyesno("Recharger le tirage",
                f"Recharger le tirage de :\n« {nom} »\n"
                f"({n} gagnant(s) exporté(s) le {dt})\n\n"
                f"Les gagnants actuels seront remplacés.", parent=self):
            return
        self.winners     = data['winners']
        self.winner_urls = data.get('winner_urls', {})
        self._drawn_phones = {normalize_phone(w.get('phone', ''))
                               for w in self.winners
                               if normalize_phone(w.get('phone', ''))}
        self._drawn_noms   = {normalize(w['nom']) for w in self.winners}
        self.tree.delete(*self.tree.get_children())
        for w in self.winners:
            self.tree.insert("", tk.END, values=(
                w.get('nom',''), w.get('prenom',''), w.get('ville',''),
                w.get('email',''), w.get('phone','')))
        self._update_session_label()
        self.lbl_draw.config(
            text=f"✓  {n} gagnant(s) rechargés (exporté le {dt})", fg=C_GREEN)
        self._log(f"Cache rechargé : {n} gagnant(s) pour « {nom} ».")

    def _reset_draw(self):
        if self.winners:
            if not messagebox.askyesno("Réinitialiser",
                    f"Effacer les {len(self.winners)} gagnant(s) actuels ?\n"
                    f"(ils ne seront PAS enregistrés dans l'historique)", parent=self):
                return
        self.winners       = []
        self.winner_urls   = {}
        self._drawn_phones = set()
        self._drawn_noms   = set()
        self.tree.delete(*self.tree.get_children())
        self._update_session_label()
        self.lbl_draw.config(text="", fg=C_GREEN)
        self._log("Session de tirage réinitialisée.")

    def _update_session_label(self):
        n   = len(self.winners)
        tgt = self.nb_winners.get() if hasattr(self, 'nb_winners') else '?'
        self.lbl_session.config(
            text=f"Session : {n} gagnant(s)",
            fg=C_GREEN if n >= tgt else "#888")

    # ⑥ Distribution des e-billets
    def _build_step6(self):
        f = self._section("Distribution des e-billets", "⑥")
        tk.Label(f,
                 text="Crée un sous-dossier par gagnant dans le dossier de l'événement, "
                      "déplace 2 billets par gagnant et récupère le lien Dropbox.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 10))
        self.btn_distrib = ColorButton(
            f, text="📂   CRÉER LES DOSSIERS & DISTRIBUER LES BILLETS",
            command=self._do_distribute, bg=self.C_SPECTACLE, font_size=11)
        self.btn_distrib.pack(anchor="w")
        self.lbl_distrib = tk.Label(f, text="", bg=C_WHITE, font=("", 10))
        self.lbl_distrib.pack(anchor="w", pady=(6, 0))

    def _do_distribute(self):
        if not self.winners:
            messagebox.showwarning("Tirage manquant",
                "Effectuez d'abord le tirage (⑤).", parent=self)
            return
        type_evt = self.v_type_evt.get()
        event    = self.v_event.get()
        if not (type_evt and event):
            messagebox.showwarning("Événement manquant",
                "Sélectionnez type et événement (④).", parent=self)
            return
        tickets_dir = os.path.join(self.root_dir, type_evt, event)
        if not os.path.isdir(tickets_dir):
            messagebox.showerror("Dossier introuvable",
                f"Dossier introuvable :\n{tickets_dir}", parent=self)
            return
        tickets = self._list_tickets(tickets_dir)
        needed  = len(self.winners) * 2
        if len(tickets) < needed:
            messagebox.showerror("E-billets insuffisants",
                f"{needed} billets requis, {len(tickets)} disponible(s).", parent=self)
            return
        if not messagebox.askyesno("Confirmation",
                f"Créer {len(self.winners)} dossier(s) et déplacer "
                f"{needed} e-billets ?\n\nDossier : {tickets_dir}", parent=self):
            return

        self.btn_distrib.config(state=tk.DISABLED, text="⏳  Distribution…")
        self.lbl_distrib.config(text="Distribution en cours…", fg=C_GRAY)
        self.update()

        def run():
            errors = []
            token  = None
            try:
                token = self._get_dropbox_access_token()
            except Exception as e_tok:
                self.after(0, lambda m=f"⚠ Token Dropbox : {e_tok}": self._log(m))

            for i, winner in enumerate(self.winners):
                folder_name = f"{winner['prenom']} {winner['nom']}"
                winner_dir  = os.path.join(tickets_dir, folder_name)
                try:
                    os.makedirs(winner_dir, exist_ok=True)
                    for j in range(2):
                        shutil.move(
                            os.path.join(tickets_dir, tickets[i * 2 + j]),
                            os.path.join(winner_dir,  tickets[i * 2 + j]))
                    self.after(0, lambda m=f"✓  {folder_name} — billets déplacés": self._log(m))
                except Exception as e:
                    errors.append(folder_name)
                    self.after(0, lambda m=f"✗  {folder_name} : {e}": self._log(m))
                    continue

                url = ''
                if token:
                    try:
                        api_path = local_to_dropbox_api_path(winner_dir, self.root_dir)
                        if api_path:
                            for attempt in range(1, 6):
                                try:
                                    url = get_or_create_dropbox_link(token, api_path)
                                    self.after(0, lambda m=f"   🔗 {folder_name} → {url}": self._log(m))
                                    break
                                except RuntimeError as e_r:
                                    if 'not_found' in str(e_r) and attempt < 5:
                                        self.after(0, lambda m=f"   ⏳ Sync Dropbox tentative {attempt}/5…": self._log(m))
                                        time.sleep(4)
                                    else:
                                        raise
                        else:
                            self.after(0, lambda m=f"   ⚠ {folder_name} : chemin Dropbox introuvable": self._log(m))
                    except Exception as e_dbx:
                        self.after(0, lambda m=f"   ✗ Dropbox {folder_name} : {e_dbx}": self._log(m))
                self.winner_urls[winner['email']] = url

            def finish():
                self.btn_distrib.config(state=tk.NORMAL,
                    text="📂   CRÉER LES DOSSIERS & DISTRIBUER LES BILLETS")
                if errors:
                    self.lbl_distrib.config(
                        text=f"✗  {len(errors)} erreur(s) — voir journal", fg=C_RED)
                else:
                    self.lbl_distrib.config(
                        text=f"✓  {len(self.winners)} dossier(s) créé(s), billets distribués",
                        fg=C_GREEN)
            self.after(0, finish)

        threading.Thread(target=run, daemon=True).start()

    # ⑦ Export Google Sheets
    def _build_step7(self):
        f = self._section("Export Google Sheets", "⑦")
        tk.Label(f,
                 text="Crée un nouvel onglet pour ce spectacle dans le Google Sheets. "
                      "L'onglet « liste des gagnants » a déjà été mis à jour lors du tirage.",
                 bg=C_WHITE, fg="#666", font=("", 9),
                 wraplength=680, justify=tk.LEFT).pack(anchor="w", pady=(0, 10))
        ColorButton(f, text="📊   EXPORTER VERS GOOGLE SHEETS",
                    command=self._do_export_sheet,
                    bg=self.C_SPECTACLE, font_size=11).pack(anchor="w", pady=(0, 6))
        ColorButton(f, text="📥 Charger depuis Sheets",
                    command=self._import_from_sheet,
                    bg="#5D4037", font_size=10).pack(anchor="w", pady=(0, 6))
        self.lbl_export = tk.Label(f, text="", bg=C_WHITE, font=("", 10))
        self.lbl_export.pack(anchor="w", pady=(6, 0))

    def _import_from_sheet(self):
        nom_jeu  = self.gv['nom_jeu'].get().strip()
        now      = datetime.now()
        mois     = ["janvier","février","mars","avril","mai","juin","juillet",
                    "août","septembre","octobre","novembre","décembre"][now.month - 1]
        tab_name = f"{nom_jeu} {mois} {now.year}"
        if not self.creds_path.get():
            messagebox.showwarning("Credentials",
                "Sélectionnez les credentials Google (③).", parent=self)
            return
        if not messagebox.askyesno("Charger depuis Sheets",
                f"Recharger les gagnants depuis l'onglet :\n« {tab_name} »\n\n"
                f"Les gagnants actuels seront remplacés.", parent=self):
            return
        self.lbl_export.config(text="⏳  Chargement…", fg=C_GRAY)
        self.update()

        def run():
            try:
                sh   = _sheets_client(self.creds_path.get())
                ws   = sh.worksheet(tab_name)
                rows = ws.get_all_values()
                hdr_idx = None
                for i, row in enumerate(rows):
                    if len(row) >= 4 and row[0].strip() == "Nom" and "mail" in row[3].lower():
                        hdr_idx = i
                        break
                if hdr_idx is None:
                    self.after(0, lambda: self.lbl_export.config(
                        text="✗  Impossible de trouver les en-têtes dans cet onglet.", fg=C_RED))
                    return
                winners = []
                winner_urls = {}
                for row in rows[hdr_idx + 1:]:
                    if not row or not row[0].strip():
                        continue
                    nom    = row[0].strip() if len(row) > 0 else ''
                    prenom = row[1].strip() if len(row) > 1 else ''
                    ville  = row[2].strip() if len(row) > 2 else ''
                    email  = row[3].strip() if len(row) > 3 else ''
                    phone  = row[4].strip() if len(row) > 4 else ''
                    lien   = row[5].strip() if len(row) > 5 else ''
                    if not nom and not email:
                        continue
                    w = {'nom': nom, 'prenom': prenom, 'ville': ville,
                         'email': email, 'phone': phone}
                    winners.append(w)
                    if lien:
                        winner_urls[email] = lien
                n = len(winners)
                self.winners     = winners
                self.winner_urls = winner_urls
                self._drawn_phones = {normalize_phone(w.get('phone',''))
                                       for w in winners
                                       if normalize_phone(w.get('phone',''))}
                self._drawn_noms   = {normalize(w['nom']) for w in winners}
                self.after(0, lambda: [
                    self.tree.delete(*self.tree.get_children()),
                    [self.tree.insert("", tk.END, values=(
                        w.get('nom',''), w.get('prenom',''), w.get('ville',''),
                        w.get('email',''), w.get('phone',''))) for w in self.winners]])
                self.after(0, self._update_session_label)
                self.after(0, lambda: self.lbl_export.config(
                    text=f"✓  {n} gagnant(s) rechargé(s) depuis « {tab_name} ».", fg=C_GREEN))
                self.after(0, lambda: self._log(
                    f"Import Sheets : {n} gagnant(s) rechargé(s) depuis « {tab_name} »."))
            except Exception as e:
                self.after(0, lambda: self.lbl_export.config(
                    text=f"✗  Erreur : {e}", fg=C_RED))

        threading.Thread(target=run, daemon=True).start()

    def _do_export_sheet(self):
        if not self.winners:
            messagebox.showwarning("Tirage",
                "Effectuez d'abord le tirage (⑤).", parent=self)
            return
        if not self.creds_path.get():
            messagebox.showwarning("Credentials",
                "Sélectionnez les credentials Google (③).", parent=self)
            return
        nom_jeu = self.gv['nom_jeu'].get().strip()
        date    = self.gv['date'].get().strip()
        lieu    = self.gv['lieu'].get().strip()
        now     = datetime.now()
        mois    = ["janvier","février","mars","avril","mai","juin","juillet",
                   "août","septembre","octobre","novembre","décembre"][now.month - 1]
        tab_name = f"{nom_jeu} {mois} {now.year}"

        self.lbl_export.config(text="⏳  Export en cours…", fg=C_GRAY)
        self.update()

        def run():
            try:
                url = spectacle_export_to_sheet(
                    self.creds_path.get(), tab_name, self.winners,
                    {'nom_jeu': nom_jeu, 'date': date, 'lieu': lieu},
                    self.winner_urls)
                sh = _sheets_client(self.creds_path.get())
                col_inserted = [False]
                nom_jeu_export = nom_jeu or tab_name
                for w in self.winners:
                    try:
                        register_winner_in_history(sh, w, nom_jeu_export, col_inserted)
                    except Exception as ex:
                        self.after(0, lambda err=str(ex): self._log(
                            f"⚠  Historique : {err}"))
                save_draw_cache(self.DRAW_CACHE, self.winners,
                                self.winner_urls, nom_jeu_export)
                self.after(0, lambda: self.lbl_export.config(
                    text=f"✓  Onglet « {tab_name} » créé.", fg=C_GREEN))
                self.after(0, lambda: self._log(f"Export Sheets OK → {url}"))
            except Exception as e:
                self.after(0, lambda: self.lbl_export.config(
                    text=f"✗  Erreur : {e}", fg=C_RED))
                self.after(0, lambda: self._log(f"✗ Export Sheets : {e}"))

        threading.Thread(target=run, daemon=True).start()

    # ⑧ Modèle email & envoi
    def _build_step8(self):
        f = self._section("Modèle d'email & Envoi aux gagnants", "⑧")
        tk.Label(f, text="Variable supplémentaire disponible : {lien_dropbox}",
                 bg=C_WHITE, fg="#666", font=("", 9)).pack(anchor="w", pady=(0, 6))

        tpl_row = tk.Frame(f, bg=C_WHITE)
        tpl_row.pack(fill=tk.X, pady=(0, 8))
        tk.Label(tpl_row, text="Modèle :", bg=C_WHITE,
                 font=("", 10)).pack(side=tk.LEFT)
        self.v_tpl = tk.StringVar()
        self.cb_tpl = ttk.Combobox(tpl_row, textvariable=self.v_tpl,
                                    state="readonly", width=28, font=("", 10))
        self.cb_tpl.pack(side=tk.LEFT, padx=8)

        btn_row = tk.Frame(f, bg=C_WHITE)
        btn_row.pack(fill=tk.X, pady=(0, 10))
        for txt, cmd in [("＋ Nouveau", self._tpl_new),
                          ("✎ Modifier", self._tpl_edit),
                          ("✕ Supprimer", self._tpl_del)]:
            ColorButton(btn_row, text=txt, command=cmd,
                        bg=self.C_SPECTACLE, font_size=9,
                        padx=10, pady=5).pack(side=tk.LEFT, padx=4)

        send_row = tk.Frame(f, bg=C_WHITE)
        send_row.pack(fill=tk.X, pady=(4, 0))
        ColorButton(send_row, text=f"📧   Test → {TEST_EMAIL}",
                    command=self._send_test,
                    bg=C_BLUE, font_size=11).pack(side=tk.LEFT, padx=(0, 12))
        ColorButton(send_row, text="🚀   Envoyer aux gagnants",
                    command=self._send_all,
                    bg=C_GREEN, font_size=11).pack(side=tk.LEFT)
        self.lbl_send = tk.Label(f, text="", bg=C_WHITE, fg=C_GREEN, font=("", 10))
        self.lbl_send.pack(anchor="w", pady=(8, 0))
        self._refresh_templates()

    def _refresh_templates(self):
        self.templates = load_templates()
        names = [t['name'] for t in self.templates]
        self.cb_tpl['values'] = names
        if names and not self.v_tpl.get():
            self.v_tpl.set(names[0])

    def _get_tpl(self):
        name = self.v_tpl.get()
        for t in self.templates:
            if t['name'] == name:
                return t
        return None

    def _tpl_new(self):
        def on_save(tpl):
            self.templates = load_templates()
            self.templates.append(tpl)
            save_templates(self.templates)
            self._refresh_templates()
        TemplateEditor(self, on_save=on_save)

    def _tpl_edit(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.", parent=self)
            return
        old_name = tpl['name']

        def on_save(updated):
            self.templates = load_templates()
            for i, t in enumerate(self.templates):
                if t['name'] == old_name:
                    self.templates[i] = updated
                    break
            save_templates(self.templates)
            self._refresh_templates()
        TemplateEditor(self, template=tpl, on_save=on_save)

    def _tpl_del(self):
        tpl = self._get_tpl()
        if not tpl:
            return
        if not messagebox.askyesno("Supprimer",
                f"Supprimer « {tpl['name']} » ?", parent=self):
            return
        self.templates = [t for t in self.templates if t['name'] != tpl['name']]
        save_templates(self.templates)
        self._refresh_templates()

    def _variables(self, prenom="Pascal", nom="Thomas", winner=None):
        v = {
            'nom_jeu': self.gv['nom_jeu'].get(),
            'date':    self.gv['date'].get(),
            'lieu':    self.gv['lieu'].get(),
            'prenom':  prenom,
            'nom':     nom,
            'lien_dropbox': (self.winner_urls.get(winner['email'], '')
                             if winner else '(lien dropbox)'),
        }
        return v

    def _send_test(self):
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.", parent=self)
            return
        if self.winners:
            w = self.winners[0]
            v = self._variables(prenom=w['prenom'], nom=w['nom'], winner=w)
        else:
            w = None
            v = self._variables()
        self.lbl_send.config(text="⏳  Envoi du mail de test…", fg=C_GRAY)
        self.update()

        def run():
            ok, errs = 0, []
            try:
                send_smtp(TEST_EMAIL,
                          f"[TEST] {apply_vars(tpl['subject'], v)}",
                          apply_vars(tpl['html'],  v),
                          apply_vars(tpl['plain'], v))
                ok += 1
                name = f"{w['prenom']} {w['nom']}" if w else "test"
                self.after(0, lambda n=name: self._log(
                    f"✓  Test ({n}) → {TEST_EMAIL}"))
            except Exception as e:
                errs.append(str(e))
                self.after(0, lambda err=str(e): self._log(
                    f"✗  Erreur SMTP : {err}"))

            color = C_GREEN if not errs else C_RED
            msg   = (f"✓  Mail de test envoyé à {TEST_EMAIL}"
                     if not errs else f"⚠  {len(errs)} erreur(s) — voir journal")
            self.after(0, lambda: self.lbl_send.config(text=msg, fg=color))

        threading.Thread(target=run, daemon=True).start()

    def _send_all(self):
        if not self.winners:
            messagebox.showwarning("Tirage",
                "Effectuez d'abord le tirage (⑤).", parent=self)
            return
        tpl = self._get_tpl()
        if not tpl:
            messagebox.showwarning("Modèle", "Sélectionnez un modèle.", parent=self)
            return
        if not self.winner_urls:
            if not messagebox.askyesno("Liens Dropbox manquants",
                    "{lien_dropbox} sera vide. Continuer ?", parent=self):
                return
        if not messagebox.askyesno("Confirmation",
                f"Envoyer {len(self.winners)} emails aux gagnants ?", parent=self):
            return
        self.lbl_send.config(text="⏳  Envoi en cours…", fg=C_GRAY)
        self.update()

        def run():
            ok, errs = 0, []
            for w in self.winners:
                if not w['email']:
                    continue
                v = self._variables(prenom=w['prenom'], nom=w['nom'], winner=w)
                try:
                    send_smtp(w['email'],
                              apply_vars(tpl['subject'], v),
                              apply_vars(tpl['html'],    v),
                              apply_vars(tpl['plain'],   v))
                    ok += 1
                    ww = dict(w)
                    self.after(0, lambda x=ww: self._log(
                        f"✓  {x['prenom']} {x['nom']} → {x['email']}"))
                except Exception as e:
                    errs.append(w['email'])
                    ww, ee = dict(w), str(e)
                    self.after(0, lambda x=ww, err=ee: self._log(
                        f"✗  {x['email']} : {err}"))
            msg   = f"✓  {ok} email(s) envoyé(s)"
            if errs:
                msg += f"  —  {len(errs)} erreur(s)"
            self.after(0, lambda: self.lbl_send.config(
                text=msg, fg=C_GREEN if not errs else C_RED))
            self.after(0, lambda: self._log(
                f"Envoi : {ok} OK, {len(errs)} erreur(s)"))

        threading.Thread(target=run, daemon=True).start()

    # Journal
    def _build_log(self):
        f = self._section("Journal", "📋")
        self.log_widget = scrolledtext.ScrolledText(
            f, height=8, wrap=tk.WORD,
            bg="#1C1C1E", fg="#D4D4D4",
            font=("Courier", 10), insertbackground=C_WHITE)
        self.log_widget.pack(fill=tk.BOTH, expand=True)
        self.log_widget.config(state=tk.DISABLED)


if __name__ == "__main__":
    app = FlashFMApp()
    app.mainloop()
