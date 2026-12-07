# Contrôle final d'une publicité produite, base de la validation automatique.
#   python controle.py dossier_pub   → ajoute « controles » et « validation_auto_ok » à qc.json
# Une publicité n'est publiable sans regard humain que si TOUS les contrôles passent :
#   format (1080 × 1920, 26,5 s, H.264 + AAC), volume sonore, aucun écran noir, voix fidèle réplique par
#   réplique ET dans le mix final (musique comprise), lien de suivi propre, textes venant tous de la banque.
import json, os, re, subprocess, sys, difflib
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
BANQUE = json.load(open(os.path.join(ICI, "..", "banque.json")))
SEUIL_REPLIQUE = 0.85
SEUIL_MIX = 0.85


def norm(s):
    s = s.lower()
    for a, b in (("rénov expert", "renovexpert"), ("renov expert", "renovexpert"), ("quatorze", "14"), ("essaie", "essayez"), ("100 ", "sans "), ("taxes", "taxe")):
        s = s.replace(a, b)
    return re.sub(r"[^a-zàâçéèêëîïôûùüÿœ0-9 ]", " ", s).split()


def sonde(f):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
    return v, a, float(j["format"]["duration"])


def main(d):
    f = json.load(open(f"{d}/fiche.json")); qc = json.load(open(f"{d}/qc.json")); mp4 = f"{d}/pub.mp4"
    c = []
    ok = lambda nom, cond, detail="": c.append({"controle": nom, "ok": bool(cond), "detail": detail})
    v, a, dur = sonde(mp4)
    ok("format vertical 1080 × 1920", v["width"] == 1080 and v["height"] == 1920, f"{v['width']}×{v['height']}")
    ok("durée 26,5 s", 26.3 <= dur <= 26.7, f"{dur:.2f} s")
    ok("vidéo H.264 et son AAC", v["codec_name"] == "h264" and a.get("codec_name") == "aac", f"{v['codec_name']} / {a.get('codec_name')}")
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)
    lufs = float(m[-1]) if m else -99
    ok("volume sonore normal", -22 <= lufs <= -8, f"{lufs} LUFS")
    b = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-vf", "blackdetect=d=0.4:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    ok("aucun écran noir", "black_start" not in b, "; ".join(re.findall(r"black_start:\S+ black_end:\S+", b))[:200])
    faibles = {k: r["fidelite"] for k, r in qc["repliques"].items() if r["fidelite"] < SEUIL_REPLIQUE}
    ok("chaque réplique bien prononcée (≥ 0,85)", not faibles, ", ".join(f"{k} {v:.2f}" for k, v in faibles.items()))
    # Transcription du mix final (voix + musique), comparée au texte complet.
    from faster_whisper import WhisperModel
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(pcm, dtype=np.float32)
    hyp = " ".join(s.text for s in WhisperModel("small", device="cpu", compute_type="int8").transcribe(x, language="fr")[0])
    attendu = " ".join(f["lignes"][k] for k in ["hook", "probleme", "virage", "b1", "b2", "b3", "cta"])
    sim = difflib.SequenceMatcher(None, norm(attendu), norm(hyp)).ratio()
    ok("mix final compréhensible (≥ 0,85)", sim >= SEUIL_MIX, f"{sim:.2f} · « {hyp.strip()[:300]} »")
    dest = f.get("destination", "accueil")
    pages_ok = {x for v in BANQUE.get("destinations", {}).values() if isinstance(v, list) for x in v} | {"accueil"}
    page = "" if dest == "accueil" else f"p={dest}&"
    ok("lien de suivi propre à la publicité, vers une page existante", dest in pages_ok and f["lien"] == f"https://renovexpertapp.ca/?{page}utm_source=facebook&utm_medium=social&utm_campaign={f['id']}" and f["lien"] in f["description"], f["lien"])
    acc = next((x for x in BANQUE["accroches"] if x["id"] == f["accroche"]), None)
    textes_ok = acc and all(f["lignes"][k] == acc[k] for k in ("hook", "probleme", "virage")) and all(f["lignes"][k] == BANQUE["benefices"][b]["voix"] for k, b in zip(("b1", "b2", "b3"), f["benefices"])) and f["lignes"]["cta"] in [c["voix"] for c in (BANQUE["cta"] if isinstance(BANQUE["cta"], list) else [BANQUE["cta"]])]
    ok("textes tous issus de la banque approuvée", textes_ok)
    qc["controles"] = c
    qc["fidelite_mix"] = round(sim, 2)
    qc["validation_auto_ok"] = all(x["ok"] for x in c)
    json.dump(qc, open(f"{d}/qc.json", "w"), ensure_ascii=False, indent=1)
    for x in c:
        print("OK      " if x["ok"] else "ÉCHEC   ", x["controle"], "·", x["detail"])
    print("VALIDATION AUTOMATIQUE :", "possible" if qc["validation_auto_ok"] else "refusée → validation humaine")


if __name__ == "__main__":
    main(sys.argv[1])
