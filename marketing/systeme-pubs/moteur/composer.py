# Compose les fiches des publicités du jour à partir de la banque, en favorisant ce qui amène de vrais
# essais et de vrais clients (scores), tout en gardant une part d'exploration.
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


def scores(registre):
    """Score moyen par élément (accroche, argument), par 1 000 vues, avec un a priori prudent."""
    tot = {}
    for pub in registre:
        if pub.get("statut") != "publiee":
            continue
        m = pub.get("mesures", {})
        vues = max(m.get("vues", 0), VUES_MIN)
        v = valeur(m) / vues * 1000
        for el in [("accroche", pub["accroche"])] + [("benefice", b) for b in pub["benefices"]]:
            s, n = tot.get(el, (0.0, 0))
            tot[el] = (s + v, n + 1)
    # a priori : 1 point « fictif » de valeur moyenne, pour ne pas sur-réagir à une seule publicité
    moy = (sum(s for s, _ in tot.values()) / max(sum(n for _, n in tot.values()), 1)) if tot else 1.0
    return {el: (s + moy) / (n + 1) for el, (s, n) in tot.items()}, moy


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
    fiches, angles = [], set()
    for k in range(n):
        # accroche : pas deux fois le même angle le même jour ; on évite les accroches des 3 derniers jours si possible
        cands = [a for a in acc if a["angle"] not in angles and a["id"] not in recents] or [a for a in acc if a["angle"] not in angles] or acc
        a = tirer(cands, [max(sc.get(("accroche", c["id"]), moy), 0.05) for c in cands], rnd)
        angles.add(a["angle"])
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
        fiches.append(fiche(jour, lettre, a, [b1, b2, b3], rnd))
    return fiches


def fiche(jour, lettre, a, bens, rnd):
    B = BANQUE["benefices"]
    pid = f"pub-{jour[2:4]}{jour[5:7]}{jour[8:10]}{lettre}"
    lien = f"{SITE}?utm_source=facebook&utm_medium=social&utm_campaign={pid}"
    lignes = {"hook": a["hook"], "probleme": a["probleme"], "virage": a["virage"], "b1": B[bens[0]]["voix"], "b2": B[bens[1]]["voix"], "b3": B[bens[2]]["voix"], "cta": BANQUE["cta"]["voix"]}
    sous = dict(lignes)
    sous["hook"] = a.get("hook_sous_titre", a["hook"])
    sous["cta"] = BANQUE["cta"]["sous_titre"]
    for k in sous:
        sous[k] = sous[k].replace("quatorze", "14")
    fen = [("b1", 9.9, 13.3), ("b2", 13.3, 16.5), ("b3", 16.5, 18.95)]
    benefices = [[k, d, f, B[b]["image"], B[b]["titre"], B[b].get("defile", 0.0), bool(B[b].get("panoramique"))] for (k, d, f), b in zip(fen, bens)]
    virage = rnd.choice(BANQUE["clips_virage"])
    # Description : l'accroche, puis uniquement des affirmations approuvées de la banque.
    desc = "\n".join([
        a["hook"].replace("dix heures", "10 h"),
        "",
        "RenovExpert réunit votre site Web, vos demandes clients, vos visites, vos soumissions, vos chantiers et votre facturation dans un système conçu pour les petits entrepreneurs en rénovation.",
        "Moins de temps dans les soumissions, les suivis et la paperasse. Plus de temps sur vos chantiers.",
        "",
        "Vous pouvez essayer RenovExpert gratuitement pendant 14 jours. Aucune carte de crédit n'est requise pour commencer l'essai.",
        f"👉 {lien}",
        "",
        "Logiciel réel, données d'exemple fictives. Les personnes à l'image sont des figurants.",
    ])
    return {
        "id": pid, "date": jour, "accroche": a["id"], "angle": a["angle"], "benefices": bens,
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
        print(f["id"], f["accroche"], f["benefices"], f["lien"])
