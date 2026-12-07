# Registre des publicités (branche pubs-donnees) : une entrée par publicité produite.
#   python3 registre.py ajouter registre.json dossier_pub tag   (VALIDATION_AUTO=oui : « approuvee_auto » si tous les contrôles passent)
#   python3 registre.py publiee registre.json id publication.json
#   python3 registre.py refusee registre.json id
#   python3 registre.py erreur registre.json id            (échec de publication : jamais de nouvel essai automatique)
#   python3 registre.py prochaine registre.json               → id de la plus ancienne publicité approuvée automatiquement, à publier
#   python3 registre.py statut registre.json id               → statut actuel
import json, os, sys, datetime
cmd, fichier = sys.argv[1], sys.argv[2]
reg = json.load(open(fichier))
now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
ecrire = True
if cmd == "ajouter":
    d, tag = sys.argv[3], sys.argv[4]
    f = json.load(open(f"{d}/fiche.json")); qc = json.load(open(f"{d}/qc.json"))
    auto = os.environ.get("VALIDATION_AUTO", "") == "oui" and qc.get("validation_auto_ok") is True
    reg = [p for p in reg if p["id"] != f["id"]]
    reg.append({"id": f["id"], "date": f["date"], "accroche": f["accroche"], "angle": f["angle"], "benefices": f["benefices"], "famille": f.get("famille", ""), "public": f.get("public", ""), "cta": f.get("cta", ""), "destination": f.get("destination", "accueil"), "lien": f["lien"], "version": tag,
                "statut": "approuvee_auto" if auto else "proposee", "qualite_voix_ok": qc["qualite_voix_ok"], "validation_auto_ok": qc.get("validation_auto_ok", False),
                "minutes": qc.get("minutes"), "cree_le": now, "mesures": {}})
    print("approuvee_auto" if auto else "proposee")
elif cmd == "prochaine":
    ecrire = False
    a = sorted((p for p in reg if p["statut"] == "approuvee_auto"), key=lambda p: p["cree_le"])
    print(a[0]["id"] if a else "")
elif cmd == "statut":
    ecrire = False
    print(next((p["statut"] for p in reg if p["id"] == sys.argv[3]), ""))
else:
    pid = sys.argv[3]
    p = next(x for x in reg if x["id"] == pid)
    if cmd == "publiee":
        pub = json.load(open(sys.argv[4]))
        p.update(statut="publiee", video_id=pub["video_id"], lien_facebook=pub.get("lien", ""), publiee_le=pub["publie_le"])
        if pub.get("commentaire_lien"):
            p["commentaire_lien"] = pub["commentaire_lien"]
    elif cmd == "refusee":
        p.update(statut="refusee", refusee_le=now)
    elif cmd == "erreur":
        p.update(statut="erreur_publication", erreur_le=now)
    print(cmd, "OK")
if ecrire:
    json.dump(reg, open(fichier, "w"), ensure_ascii=False, indent=1)
