# Rapport des publicités, toutes les 48 heures (corps d'un ticket GitHub, en Markdown).
#   python3 rapport48.py registre.json budget.json RESULTATS.md url_du_depot
import json, os, sys, datetime
reg = json.load(open(sys.argv[1])) if os.path.exists(sys.argv[1]) else []
bud = json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else {}
res = open(sys.argv[3]).read() if os.path.exists(sys.argv[3]) else ""
depot = sys.argv[4]
depuis = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=48)).isoformat()
recentes = [p for p in reg if p.get("cree_le", "") >= depuis]
pub48 = [p for p in reg if p.get("statut") == "publiee" and p.get("publiee_le", "") >= depuis]
tot = lambda k: sum((p.get("mesures") or {}).get(k, 0) or 0 for p in reg if p.get("statut") == "publiee")
compte = lambda s: sum(1 for p in reg if p.get("statut") == s)
print("## Les 48 dernières heures\n")
print(f"- Publicités produites : **{len(recentes)}** (dont {sum(1 for p in recentes if p.get('validation_auto_ok'))} avec tous les contrôles réussis)")
print(f"- Publiées sur Facebook : **{len(pub48)}**")
for p in pub48:
    print(f"  - {p['id']} · accroche « {p['accroche']} » · {p.get('lien_facebook') or 'lien en traitement'}")
print(f"- En attente de ta décision : {compte('proposee')} · validées automatiquement, à publier : {compte('approuvee_auto')}\n")
print("## Depuis le début (publicités publiées)\n")
print(f"| Vues | Arrivées sur le site | Demandes | Essais gratuits | Clients payants |\n|---|---|---|---|---|")
print(f"| {tot('vues')} | {tot('arrivees')} | {tot('demandes')} | {tot('essais')} | {tot('clients')} |\n")
if bud:
    print("## Minutes GitHub Actions (gratuit : 2 000 par mois)\n")
    print(f"Compte entier : {bud.get('compte_utilisees', 'non lu')} / {bud.get('limite_compte')} (projection fin de mois {bud.get('projection_compte')}) · ce système : {bud.get('utilisees')} / {bud.get('budget')} · publicités par jour : {bud.get('nombre')}" + (f" — **ARRÊT PRÉVENTIF** : {bud.get('raison', '')}" if bud.get("nombre") == 0 else "") + "\n")
if res:
    print("## Détail par publicité\n")
    print(res)
print(f"\nTickets à valider : {depot}/issues?q=is%3Aopen+label%3Apub-proposee")
