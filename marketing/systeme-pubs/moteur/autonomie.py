# Surveillance des déclenchements et validation de l'autonomie sur 72 heures (sans aucun lancement manuel).
#   python3 autonomie.py runs-publication.json runs-production.json registre.json [debut] [corrections.json]
# debut : première exécution lancée par le déclencheur horaire externe (ISO).
# corrections.json : commits du dépôt public [{date, message}] = corrections du code (intervention de Claude
#   ou du propriétaire). Toute correction relance la fenêtre de 72 h : seules comptent les reprises autonomes.
# Première ligne de la sortie :
#   <!-- etat: en-attente-declencheur | en-cours | validation-prete [declencheur-muet] -->
# puis le rapport en Markdown (corps d'un ticket du dépôt privé).
import collections, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import composer

Q = ZoneInfo("America/Toronto")
DUREE = dt.timedelta(hours=72)
lire = lambda f: json.load(open(f)) if os.path.exists(f) else []
quand = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def source(run):
    t = run.get("display_title") or ""
    if run.get("event") == "schedule" or "planifié" in t:
        return "planifié"
    for s in ("declencheur", "relance-auto", "manuel"):
        if s in t:
            return s
    return "manuel" if run.get("event") == "workflow_dispatch" else run.get("event", "?")


def analyse(pubs, prods, reg, debut, now, corrections=()):
    etats, L = [], []
    interventions = sorted((c for c in corrections if debut and quand(c["date"]) >= quand(debut)), key=lambda c: c["date"])
    if interventions:  # la fenêtre recommence après la dernière correction
        debut = max(debut, interventions[-1]["date"], key=quand)
    dern = [quand(r["created_at"]) for r in pubs if source(r) == "declencheur"]
    if not debut:
        etats.append("en-attente-declencheur")
    elif not dern or now - max(dern) > dt.timedelta(hours=3):
        etats.append("declencheur-muet")
        L += ["## ⚠️ Déclencheur horaire muet", "",
              f"Aucun lancement du déclencheur externe depuis {'son installation' if not dern else max(dern).astimezone(Q).strftime('%Y-%m-%d %H:%M')} (heure du Québec).",
              "Cause probable : jeton GitHub du déclencheur expiré ou révoqué, ou déclencheur Google arrêté. Google envoie aussi un courriel d'échec.",
              "Correction : créer un nouveau jeton (mêmes réglages) et le remplacer dans les propriétés du script Google (GITHUB_TOKEN).", ""]
    if debut:
        d0 = quand(debut); d1 = d0 + DUREE
        L.append(f"<!-- fenetre: {d0.astimezone(Q):%Y-%m-%d %H:%M} -->")
        fini = now >= d1
        etats.append("validation-prete" if fini else "en-cours")
        fen = lambda r: d0 <= quand(r["created_at"]) < min(d1, now)
        P = [r for r in pubs if fen(r)]; R = [r for r in prods if fen(r)]
        heures = int((min(d1, now) - d0).total_seconds() // 3600) or 1
        couvertes = {int((quand(r["created_at"]) - d0).total_seconds() // 3600) for r in P if source(r) != "manuel"}
        manuels = [r for r in P + R if source(r) == "manuel"]
        echecs = [r for r in P + R if r.get("conclusion") == "failure"]
        repris = [r for r in echecs if any(x.get("conclusion") == "success" and quand(x["created_at"]) > quand(r["created_at"]) for x in (P if r in P else R))]
        jours = []
        j = (d0.astimezone(Q) + dt.timedelta(days=1)).date()
        while dt.datetime.combine(j + dt.timedelta(days=1), dt.time(), Q) <= min(d1, now):
            jours.append(j); j += dt.timedelta(days=1)
        prod_j = {d: sum(1 for p in reg if p.get("date") == d.isoformat()) for d in jours}
        pub_j = {d: sum(1 for p in reg if p.get("statut") == "publiee" and p.get("publiee_le") and quand(p["publiee_le"]).astimezone(Q).date() == d) for d in jours}
        publiees = [p for p in reg if p.get("statut") == "publiee" and p.get("publiee_le") and d0 <= quand(p["publiee_le"]) < d1]
        sans_com = [p["id"] for p in publiees if not p.get("commentaire_lien")]
        robots = [p["id"] for p in publiees if (p.get("mesures") or {}).get("arrivees", 0) > max((p.get("mesures") or {}).get("vues", 0), 0) + 2]
        sources = collections.Counter(source(r) for r in P + R)
        crit = [
            ("Déclenchements toutes les heures (≥ 90 % des heures)", len(couvertes) / heures >= 0.9, f"{len(couvertes)} / {heures} heures"),
            ("Aucun lancement manuel", not manuels, f"{len(manuels)} lancement(s) manuel(s)"),
            ("2 publicités produites chaque jour", bool(jours) and all(v >= 2 for v in prod_j.values()), " · ".join(f"{d} : {v}" for d, v in prod_j.items()) or "aucun jour complet"),
            ("Publication sans validation humaine chaque jour", bool(jours) and all(v >= 1 for v in pub_j.values()), " · ".join(f"{d} : {v}" for d, v in pub_j.items()) or "aucun jour complet"),
            ("Lien de suivi en commentaire sous chaque Reel", bool(publiees) and not sans_com, f"{len(publiees) - len(sans_com)} / {len(publiees)}" + (f" (manquants : {', '.join(sans_com)})" if sans_com else "")),
            ("Reprise automatique après chaque échec", len(repris) == len(echecs), f"{len(echecs)} échec(s), {len(repris)} repris"),
        ]
        ok = all(c[1] for c in crit)
        L += [f"# Autonomie : {'✅ VALIDÉE' if fini and ok else ('❌ NON VALIDÉE' if fini else 'validation en cours')}", "",
              f"Fenêtre : {d0.astimezone(Q):%Y-%m-%d %H:%M} → {d1.astimezone(Q):%Y-%m-%d %H:%M} (heure du Québec){'' if fini else ' — en cours'}.", "",
              "| Critère | Résultat | Détail |", "|---|---|---|"]
        L += [f"| {n} | {'✅' if v else '❌'} | {d} |" for n, v, d in crit]
        L += ["", "Lancements par origine : " + " · ".join(f"{k} {v}" for k, v in sources.most_common()), ""]
        L += ["## Reprises autonomes (sans intervention)", ""]
        L += [f"- {quand(r['created_at']).astimezone(Q):%Y-%m-%d %H:%M} : {r.get('display_title', '')} en échec, repris automatiquement." for r in repris] or ["- Aucune (aucun échec dans la fenêtre)."]
        L += ["", "## Corrections nécessitant une intervention (relancent la fenêtre de 72 h)", ""]
        L += [f"- {quand(c['date']).astimezone(Q):%Y-%m-%d %H:%M} : {c['message'].splitlines()[0]}" for c in interventions] or ["- Aucune."]
        L += [""]
        if robots:
            L += [f"⚠️ Arrivées supérieures aux vues (robots de Meta probablement encore comptés sur le site) : {', '.join(robots)}.", ""]
    # Performances par public (toutes les publicités publiées) : clients payants d'abord.
    tab = collections.defaultdict(lambda: collections.Counter())
    for p in reg:
        if p.get("statut") != "publiee":
            continue
        m = p.get("mesures") or {}
        t = tab[composer.attribut(p, "public", "entrepreneurs")]
        t["pubs"] += 1
        for k in ("vues", "demandes", "essais", "clients"):
            t[k] += m.get(k, 0) or 0
        t["arrivees"] += min(m.get("arrivees", 0) or 0, m.get("vues", 0) or 0)
    if tab:
        L += ["## Résultats par public cible", "", "| Public | Publiées | Vues | Arrivées | Demandes | Essais | Clients payants |", "|---|---|---|---|---|---|---|"]
        for k, t in sorted(tab.items(), key=lambda x: (-x[1]["clients"], -x[1]["essais"], -x[1]["arrivees"])):
            L.append(f"| {composer.PUBLICS.get(k, {}).get('nom', k)} | {t['pubs']} | {t['vues']} | {t['arrivees']} | {t['demandes']} | {t['essais']} | {t['clients']} |")
    return etats, L


if __name__ == "__main__":
    pubs, prods, reg = lire(sys.argv[1]), lire(sys.argv[2]), lire(sys.argv[3])
    debut = (sys.argv[4] if len(sys.argv) > 4 else "").strip()
    corrections = lire(sys.argv[5]) if len(sys.argv) > 5 else []
    now = dt.datetime.fromisoformat(os.environ["MAINTENANT"]) if os.environ.get("MAINTENANT") else dt.datetime.now(dt.timezone.utc)
    etats, L = analyse(pubs, prods, reg, debut, now, corrections)
    print(f"<!-- etat: {' '.join(etats)} -->")
    print("\n".join(L))
