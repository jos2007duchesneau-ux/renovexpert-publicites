# Compose les fiches des publicités du jour à partir de la banque, en favorisant ce qui amène de vrais
# clients payants, puis des essais (scores), tout en gardant une part d'exploration :
#   - familles (clientèle et site Web / gestion / rénovation) : parts de départ de la banque, ajustées selon
#     les résultats réels, jamais sous 5 % ;
#   - accroches jamais essayées favorisées ; accroches publiées 3 fois ou plus sans aucun résultat mises de côté
#     progressivement ; publics « essai » à poids réduit tant qu'ils n'ont rien donné ;
#   - appels à l'action variés et choisis selon les résultats.
#   python3 composer.py AAAA-MM-JJ dossier_sortie [nombre=2] [registre.json]
# Écrit dossier_sortie/<id>/fiche.json pour chaque publicité.
import json, os, random, sys, datetime

ICI = os.path.dirname(os.path.abspath(__file__))
BANQUE = json.load(open(os.path.join(ICI, "..", "banque.json")))
SITE = "https://renovexpertapp.ca/"
EXPLORATION = 0.3  # part des choix faits au hasard, pour continuer d'apprendre


def valeur(m):
    """Valeur d'une publicité publiée : les clients payants d'abord, puis les essais, les demandes, les visites."""
    # Arrivées plafonnées aux vues : une arrivée sans vue vient des robots de Meta qui ouvrent les liens publiés.
    arrivees = min(m.get("arrivees", 0), m.get("vues", 0))
    return 100 * m.get("clients", 0) + 20 * m.get("essais", 0) + 8 * m.get("demandes", 0) + 1 * arrivees


VUES_MIN = 300  # en dessous, on divise quand même par 300 : 1 visite sur 2 vues ne vaut pas 500 pour 1 000 vues


ACC = {a["id"]: a for a in BANQUE["accroches"]}
CTAS = BANQUE["cta"] if isinstance(BANQUE["cta"], list) else [dict(BANQUE["cta"], id="essai14")]
FAMILLES = {k: v["part"] for k, v in BANQUE.get("familles", {}).items() if not k.startswith("_")} or {"toutes": 1.0}
PUBLICS = {k: v for k, v in BANQUE.get("publics", {}).items() if not k.startswith("_")}
PART_MIN = 0.05


def attribut(pub, cle, defaut=""):
    """Famille, public… d'une publicité ; pour les anciennes, déduits de son accroche dans la banque."""
    return pub.get(cle) or ACC.get(pub.get("accroche"), {}).get(cle, defaut)


def elements(pub):
    return ([("accroche", pub["accroche"]), ("famille", attribut(pub, "famille", "renovation")), ("public", attribut(pub, "public", "entrepreneurs")),
             ("cta", pub.get("cta") or "essai14"), ("destination", pub.get("destination") or "accueil")] + [("benefice", b) for b in pub["benefices"]])


def scores(registre):
    """Score moyen par élément (accroche, argument, famille, public, appel à l'action), par 1 000 vues, avec un a priori prudent."""
    tot = {}
    for pub in registre:
        if pub.get("statut") != "publiee":
            continue
        m = pub.get("mesures", {})
        vues = max(m.get("vues", 0), VUES_MIN)
        v = valeur(m) / vues * 1000
        for el in elements(pub):
            s, n = tot.get(el, (0.0, 0))
            tot[el] = (s + v, n + 1)
    # a priori : 1 point « fictif » de valeur moyenne, pour ne pas sur-réagir à une seule publicité
    moy = (sum(s for s, _ in tot.values()) / max(sum(n for _, n in tot.values()), 1)) if tot else 1.0
    return {el: (s + moy) / (n + 1) for el, (s, n) in tot.items()}, moy


def proportions(registre):
    """Part de chaque famille aujourd'hui : part de départ × résultats relatifs (×0,3 à ×3), au moins 5 %."""
    sc, moy = scores(registre)
    if moy <= 0:
        w = dict(FAMILLES)
    else:
        w = {f: p * min(3.0, max(0.3, sc.get(("famille", f), moy) / moy)) for f, p in FAMILLES.items()}
    for _ in range(3):
        t = sum(w.values()); w = {f: max(PART_MIN, x / t) for f, x in w.items()}
    t = sum(w.values())
    return {f: round(x / t, 3) for f, x in w.items()}


def poids_accroche(a, registre, sc, moy):
    """Résultats de l'accroche, prime à la nouveauté, usure si elle ne donne rien, prudence sur les publics à l'essai."""
    pubs = [p for p in registre if p.get("statut") == "publiee" and p.get("accroche") == a["id"]]
    base = max(sc.get(("accroche", a["id"]), moy), 0.05) if moy > 0 else 1.0
    rien = pubs and sum(valeur(p.get("mesures", {})) for p in pubs) == 0
    if not pubs:
        base *= 1.5                                   # jamais essayée : on la teste
    elif rien and len(pubs) >= 3:
        base *= 0.5 ** (len(pubs) - 2)                # 3 publications sans résultat : on passe à autre chose
    pub = PUBLICS.get(a.get("public"), {})
    if pub.get("essai"):
        res = sum(valeur(p.get("mesures", {})) for p in registre if p.get("statut") == "publiee" and attribut(p, "public") == a.get("public"))
        base *= 1.0 if res > 0 else 0.5
    return base


def tirer(options, poids, rnd):
    if rnd.random() < EXPLORATION:
        return rnd.choice(options)
    tot = sum(poids)
    x = rnd.random() * tot
    for o, p in zip(options, poids):
        x -= p
        if x <= 0:
            return o
    return options[-1]


def composer(jour, n=2, registre=()):
    rnd = random.Random(jour)
    sc, moy = scores(registre)
    recents = {p["accroche"] for p in registre if p.get("date", "") >= (datetime.date.fromisoformat(jour) - datetime.timedelta(days=3)).isoformat()}
    refusees = {(p["accroche"], tuple(p["benefices"])) for p in registre if p.get("statut") == "refusee"}
    acc = BANQUE["accroches"]
    parts = proportions(registre)
    fiches, angles, publics = [], set(), set()
    for k in range(n):
        # famille selon les parts du jour (tirage pondéré, sans exploration au hasard : les parts gardent déjà 5 % minimum)
        fams = list(parts)
        r = rnd.random() * sum(parts.values()); fam = fams[-1]
        for f in fams:
            r -= parts[f]
            if r <= 0:
                fam = f; break
        # accroche : dans la famille ; pas deux fois le même angle ni le même public le même jour ; pas des 3 derniers jours si possible
        dans = [a for a in acc if a.get("famille", "renovation") == fam] or acc
        cands = ([a for a in dans if a["angle"] not in angles and a.get("public") not in publics and a["id"] not in recents]
                 or [a for a in dans if a["angle"] not in angles and a["id"] not in recents] or [a for a in dans if a["angle"] not in angles] or dans)
        a = tirer(cands, [poids_accroche(c, registre, sc, moy) for c in cands], rnd)
        angles.add(a["angle"]); publics.add(a.get("public"))
        for _ in range(20):
            pool = list(a["benefices"])
            courts = [b for b in pool if BANQUE["benefices"][b].get("court")]
            b3 = tirer(courts, [max(sc.get(("benefice", b), moy), 0.05) for b in courts], rnd) if courts else pool[-1]
            reste = [b for b in pool if b != b3 and not BANQUE["benefices"][b].get("court")] or [b for b in pool if b != b3]
            b1 = tirer(reste, [max(sc.get(("benefice", b), moy), 0.05) for b in reste], rnd)
            reste2 = [b for b in reste if b != b1 and BANQUE["benefices"][b]["image"] != BANQUE["benefices"][b1]["image"]] or [b for b in reste if b != b1]
            b2 = tirer(reste2, [max(sc.get(("benefice", b), moy), 0.05) for b in reste2], rnd)
            images = {BANQUE["benefices"][x]["image"] for x in (b1, b2, b3)}
            if len(images) == 3 and len({b1, b2, b3}) == 3 and (a["id"], (b1, b2, b3)) not in refusees:
                break
        # Lettre libre du jour : jamais un identifiant (donc un lien de suivi) déjà utilisé, même par une publicité refusée.
        pris = {p["id"] for p in registre} | {x["id"] for x in fiches}
        base = f"pub-{jour[2:4]}{jour[5:7]}{jour[8:10]}"
        lettre = next((l for l in "abcdefgh" if base + l not in pris), None)
        if lettre is None:
            break
        cta = tirer(CTAS, [max(sc.get(("cta", c["id"]), moy), 0.05) if moy > 0 else 1.0 for c in CTAS], rnd)
        dests = a.get("destinations") or BANQUE.get("destinations", {}).get(a.get("famille", "renovation")) or ["accueil"]
        dest = tirer(dests, [max(sc.get(("destination", x), moy), 0.05) if moy > 0 else 1.0 for x in dests], rnd)
        fiches.append(fiche(jour, lettre, a, [b1, b2, b3], rnd, cta, dest))
    return fiches


def fiche(jour, lettre, a, bens, rnd, cta=None, dest="accueil"):
    cta = cta or CTAS[0]
    B = BANQUE["benefices"]
    pid = f"pub-{jour[2:4]}{jour[5:7]}{jour[8:10]}{lettre}"
    page = "" if dest == "accueil" else f"p={dest}&"
    lien = f"{SITE}?{page}utm_source=facebook&utm_medium=social&utm_campaign={pid}"
    lignes = {"hook": a["hook"], "probleme": a["probleme"], "virage": a["virage"], "b1": B[bens[0]]["voix"], "b2": B[bens[1]]["voix"], "b3": B[bens[2]]["voix"], "cta": cta["voix"]}
    sous = dict(lignes)
    sous["hook"] = a.get("hook_sous_titre", a["hook"])
    sous["cta"] = cta["sous_titre"]
    for k in sous:
        sous[k] = sous[k].replace("quatorze", "14")
    fen = [("b1", 9.9, 13.3), ("b2", 13.3, 16.5), ("b3", 16.5, 18.95)]
    benefices = [[k, d, f, B[b]["image"], B[b]["titre"], B[b].get("defile", 0.0), bool(B[b].get("panoramique"))] for (k, d, f), b in zip(fen, bens)]
    virage = rnd.choice(BANQUE["clips_virage"])
    # Description : l'accroche, puis uniquement des affirmations approuvées de la banque.
    pub = PUBLICS.get(a.get("public"), {"site_ok": True})
    if not pub.get("site_ok", True):
        # Public hors rénovation : seulement la gestion, et la vérité sur le produit.
        corps = ["De la demande du client jusqu'au paiement, au même endroit.",
                 "Vos clients, vos rendez-vous, vos soumissions (TPS et TVQ calculées), vos factures et le suivi de vos paiements, dans un seul logiciel.",
                 "RenovExpert est d'abord conçu pour les entrepreneurs en rénovation : l'essai gratuit vous permet de voir s'il convient à votre entreprise."]
    elif a.get("famille") == "clientele_site":
        corps = ["De la demande du client jusqu'au paiement, au même endroit.",
                 "RenovExpert réunit votre site Web, vos demandes clients, vos prospects, vos rendez-vous et visites, vos soumissions, vos chantiers, vos factures et le suivi de vos paiements."]
    else:
        corps = ["RenovExpert réunit votre site Web, vos demandes clients, vos visites, vos soumissions, vos chantiers et votre facturation dans un système conçu pour les petits entrepreneurs en rénovation.",
                 "Moins de temps dans les soumissions, les suivis et la paperasse. Plus de temps sur vos chantiers."]
    desc = "\n".join([
        a.get("hook_sous_titre", a["hook"]).replace("dix heures", "10 h"),
        "",
        *corps,
        "",
        "Vous pouvez essayer RenovExpert gratuitement pendant 14 jours. Aucune carte de crédit n'est requise pour commencer l'essai.",
        f"👉 {lien}",
        "",
        "Logiciel réel, données d'exemple fictives. Les personnes à l'image sont des figurants.",
    ])
    return {
        "id": pid, "date": jour, "accroche": a["id"], "angle": a["angle"], "benefices": bens,
        "famille": a.get("famille", "renovation"), "public": a.get("public", "entrepreneurs"), "cta": cta["id"], "destination": dest,
        "lignes": lignes, "sous_titres": sous,
        "etiquette": a["etiquette"], "etiquette_petit": a["etiquette_petit"], "etiquette_horloge": bool(a.get("etiquette_horloge")),
        "titre": a["titre"], "probleme_titre": a["probleme_titre"], "cartes": a["cartes"], "virage_titre": a["virage_titre"],
        "benefices_ecran": benefices,
        "clips": {"s1": a["clips"]["s1"], "s2a": a["clips"]["s2"][0], "s2b": a["clips"]["s2"][1], "s3": virage, "s4": BANQUE["clips_logiciel"][0], "s4b": BANQUE["clips_logiciel"][1], "s5": BANQUE["clips_logiciel"][1]},
        "lien": lien, "description": desc,
    }


if __name__ == "__main__":
    jour, out = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    reg = json.load(open(sys.argv[4])) if len(sys.argv) > 4 and os.path.exists(sys.argv[4]) else []
    for f in composer(jour, n, reg):
        os.makedirs(os.path.join(out, f["id"]), exist_ok=True)
        json.dump(f, open(os.path.join(out, f["id"], "fiche.json"), "w"), ensure_ascii=False, indent=1)
        print(f["id"], f["famille"], f["public"], f["accroche"], f["benefices"], f["cta"], f["destination"], f["lien"])
