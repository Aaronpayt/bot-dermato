# Bot qui surveille l'agenda Progenda de la Dr Daphné Delplace (dermatologue, Ath)
# et envoie un mail quand une place se libère (désistement) avant DATE_LIMITE.
# Il ne réserve JAMAIS rien : il regarde seulement.

import os
import sys
import json
import smtplib
import datetime
import urllib.request
from email.mime.text import MIMEText

SLUG = "docteur-delplace-daphne-dermatologue-ath-1cf29121-b19c-4393-abc8-a50a9ecb8f0e"
SERVICE_ID = 3915  # "Consultation" (20 min)
API = f"https://progenda.be/calendars/{SLUG}/suggestions.json?service_id={SERVICE_ID}"
LIEN_RDV = f"https://progenda.be/calendars/{SLUG}"

# Le calendrier normal est plein jusqu'en janvier 2028 : tout créneau avant
# cette date est forcément un désistement.
DATE_LIMITE = datetime.date.fromisoformat(os.environ.get("DATE_LIMITE") or "2028-01-01")

DESTINATAIRE = os.environ.get("DESTINATAIRE")  # secret GitHub
GMAIL = os.environ.get("GMAIL_ADRESSE")
GMAIL_MDP = os.environ.get("GMAIL_MDP_APP")

# Créneaux déjà signalés (pour ne pas renvoyer le même mail toutes les 10 min)
FICHIER_VUS = os.environ.get("FICHIER_VUS") or "deja_vus.json"

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def lire_creneaux():
    req = urllib.request.Request(API, headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if not isinstance(data, list):
        raise Exception(f"Réponse inattendue : {str(data)[:200]}")
    return sorted(datetime.datetime.fromisoformat(c["start"]) for c in data)


def joli(dt):
    return f"{JOURS[dt.weekday()]} {dt.day} {MOIS[dt.month - 1]} {dt.year} à {dt:%Hh%M}"


def charger_vus():
    try:
        with open(FICHIER_VUS, encoding="utf-8") as f:
            return set(json.load(f))
    except (FileNotFoundError, ValueError):
        return set()


def sauver_vus(vus):
    with open(FICHIER_VUS, "w", encoding="utf-8") as f:
        json.dump(sorted(vus), f)


def envoyer_mail(nouveaux):
    lignes = [f"- {joli(dt)}" for dt in nouveaux]
    corps = (
        "Bonjour,\n\n"
        "Une place vient de se libérer chez la Dr Daphné Delplace (dermatologue à Ath) :\n\n"
        + "\n".join(lignes)
        + "\n\nRéservez vite, ces places partent en quelques minutes :\n"
        + LIEN_RDV
        + "\n\nOu par téléphone : 068 54 24 68 (lun-ven 8h-12h / 13h-17h)."
        + "\n\n(Message automatique)"
    )
    msg = MIMEText(corps, "plain", "utf-8")
    msg["Subject"] = f"URGENT - Place dermato dispo le {nouveaux[0]:%d/%m/%Y à %Hh%M}"
    msg["From"] = GMAIL
    msg["To"] = DESTINATAIRE
    msg["X-Priority"] = "1"
    msg["Importance"] = "High"
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(GMAIL, GMAIL_MDP)
        s.send_message(msg)


def main():
    creneaux = lire_creneaux()

    # Mail de test envoyé à la destinataire, clairement marqué TEST
    if os.environ.get("TEST_MAIL") == "true":
        msg = MIMEText(
            "Bonjour,\n\n"
            "Ceci est un TEST : aucune place ne s'est libérée pour l'instant.\n\n"
            "Ce mail sert juste à vérifier que les alertes arrivent bien. Quand une place "
            "se libérera chez la Dr Daphné Delplace (dermatologue à Ath), vous recevrez un "
            "mail avec pour sujet « URGENT - Place dermato dispo le ... », avec la date, "
            "l'heure et le lien pour réserver.\n\n"
            "Pensez à ajouter cette adresse à vos contacts pour que les alertes "
            "n'arrivent pas dans les courriers indésirables.\n\n"
            "(Message automatique)",
            "plain", "utf-8")
        msg["Subject"] = "TEST - Alerte place dermato (Dr Delplace, Ath)"
        msg["From"] = GMAIL
        msg["To"] = DESTINATAIRE
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(GMAIL, GMAIL_MDP)
            s.send_message(msg)
        print("Mail de TEST envoyé à la destinataire")
        return

    print(f"{len(creneaux)} créneaux libres, le premier : {joli(creneaux[0]) if creneaux else 'aucun'}")

    bons = [dt for dt in creneaux if dt.date() < DATE_LIMITE]
    vus = charger_vus()
    nouveaux = [dt for dt in bons if dt.isoformat() not in vus]
    print(f"{len(bons)} avant le {DATE_LIMITE:%d/%m/%Y}, dont {len(nouveaux)} nouveaux")

    if nouveaux:
        if "--test" in sys.argv or not (GMAIL and GMAIL_MDP and DESTINATAIRE):
            print("Mode test, pas de mail. Il aurait annoncé :")
            for dt in nouveaux:
                print("  -", joli(dt))
            return
        envoyer_mail(nouveaux)
        print("Mail envoyé !")

    # On ne garde que les créneaux encore libres : si une place repart puis
    # se libère à nouveau plus tard, on la re-signale.
    sauver_vus({dt.isoformat() for dt in bons})


if __name__ == "__main__":
    main()
