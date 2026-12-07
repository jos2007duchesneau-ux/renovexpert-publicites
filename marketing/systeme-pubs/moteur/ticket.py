# Corps du ticket de validation d'une publicité (Markdown).
#   python3 ticket.py dossier_pub tag url_depot [statut]
import json, sys
d, tag, depot = sys.argv[1:4]
statut = sys.argv[4] if len(sys.argv) > 4 else "proposee"
f = json.load(open(f"{d}/fiche.json")); qc = json.load(open(f"{d}/qc.json"))
base = f"{depot}/releases/download/{tag}/{f['id']}"
L = [f"## {f['id']} · accroche « {f['accroche']} »", "",
     f"▶️ **[Regarder la vidéo (MP4, 26,5 s)]({base}.mp4)** · [vignette]({base}.jpg)", "",
     *(["🤖 **Validée automatiquement** (tous les contrôles passent) : elle sera publiée à la prochaine heure de publication (11 h 23 ou 18 h 13, heure du Québec).",
         "**Pour l'empêcher :** ajoutez l'étiquette `refuser` avant cette heure."] if statut == "approuvee_auto" else
       ["**Pour publier sur la page Facebook officielle :** ajoutez l'étiquette `publier` à ce ticket.",
        "**Pour la refuser :** ajoutez l'étiquette `refuser` (le système évitera cette combinaison)."]), "",
     "### Ce que dit Daniel", ""]
for k in ["hook", "probleme", "virage", "b1", "b2", "b3", "cta"]:
    q = qc["repliques"][k]
    L.append(f"- **{k}** : « {f['lignes'][k]} » — compris par la vérification : « {q['transcription']} » (fidélité {q['fidelite']:.2f})")
ctl = qc.get("controles", [])
if ctl:
    L += ["", "### Contrôles automatiques", ""] + [f"- {'✅' if c['ok'] else '❌'} {c['controle']}{(' — ' + c['detail'][:160]) if c['detail'] and not c['ok'] else ''}" for c in ctl]
L += ["", f"Qualité de la voix : {'✅ conforme' if qc['qualite_voix_ok'] else '⚠️ à écouter attentivement (une réplique est sous le seuil)'}", "",
      "### Description publiée avec la vidéo", "", "```", f["description"], "```", "",
      f"Lien de suivi propre à cette publicité : {f['lien']}", "",
      f"Arguments : {', '.join(f['benefices'])} · vidéos Mixkit (licence gratuite commerciale) : {', '.join(sorted(set(f['clips'].values())))}"]
print("\n".join(L))
