# Produit une publicité complète à partir de sa fiche (fiche.json) :
# voix « Daniel » (prises multiples, choix automatique par transcription), musique originale, mixage,
# animation (gabarit.html rendu image par image), fond en vraies vidéos Mixkit, montage final.
#   python3 produire.py dossier_pub   (contient fiche.json) → pub.mp4, description.txt, qc.json
# Variables : PYTHON_VOIX (python du venv Parler-TTS), CLIPS (dossier des clips Mixkit), NB_PRISES (3).
import hashlib, json, os, re, shutil, subprocess, sys, time
import numpy as np, soundfile as sf

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.abspath(os.path.join(ICI, "..", "..", ".."))
VOIX = os.path.join(RACINE, "marketing", "voix", "officielle")
BANQUE = json.load(open(os.path.join(ICI, "..", "banque.json")))
PY = os.environ.get("PYTHON_VOIX", sys.executable)
CLIPS = os.environ.get("CLIPS", os.path.join(ICI, "..", "clips"))
NB = int(os.environ.get("NB_PRISES", "3"))
SR = 44100
T = {"hook": 0.15, "probleme": 2.7, "virage": 7.2, "b1": 10.45, "b2": 13.5, "b3": 16.75, "cta": 19.1}
PLAGES = {"hook": 2.45, "probleme": 4.3, "virage": 2.75, "b1": 3.0, "b2": 3.3, "b3": 2.1, "cta": 4.9}
# Graphies du nom essayées tour après tour quand une réplique est mal comprise (« Rinof Expert »…).
VARIANTES = {"RenovExpert": ["RenovExpert", "Rénove Expert", "Rénov, Expert"]}
TOURS = int(os.environ.get("PUBS_TOURS", "6"))  # tours de reprise des répliques mal prononcées
SEUIL = 0.85  # fidélité minimale ; « Rénauf Expert » (0,82) est refusé et refait


def run(*a, **k):
    print("›", " ".join(str(x) for x in a)[:200], flush=True)
    subprocess.run([str(x) for x in a], check=True, **k)


def voix(d, f):
    """Prises de chaque réplique puis choix automatique ; réessaie les répliques mal prononcées (jusqu'à TOURS tours).
    Banque de prises validées : une réplique déjà bien prononcée (≥ SEUIL, dans sa plage de temps) est gardée en
    cache et réutilisée par les publicités suivantes (même texte) : qualité constante et production plus rapide."""
    lignes = [[k, f["lignes"][k]] for k in T]
    json.dump(lignes, open(f"{d}/lignes.json", "w"), ensure_ascii=False)
    json.dump(PLAGES, open(f"{d}/plages.json", "w"))
    env = dict(os.environ, HF_HUB_DISABLE_XET="1")
    banque = os.path.join(ICI, "..", "cache-voix", "validees")
    os.makedirs(banque, exist_ok=True)
    os.makedirs(f"{d}/prises", exist_ok=True)
    cle_texte = lambda k, t: hashlib.sha1(t.encode()).hexdigest()[:16]
    ancienne = lambda k, t: hashlib.sha1(f"{k}|{t}".encode()).hexdigest()[:16]
    a_faire = []
    for k, t in lignes:
        c = os.path.join(banque, cle_texte(k, t) + ".wav")
        if not os.path.exists(c):
            c = next((os.path.join(banque, ancienne(x, t) + ".wav") for x in T if os.path.exists(os.path.join(banque, ancienne(x, t) + ".wav"))), c)
        if os.path.exists(c):
            shutil.copy(c, f"{d}/prises/{k}_p0.wav")   # prise déjà validée : réévaluée avec les autres
        else:
            a_faire.append([k, t])
    def garder(choix):
        for k, t in lignes:
            v = choix.get(k)
            if v and v["fidelite"] >= SEUIL and v["duree"] <= PLAGES[k] * 1.05:
                shutil.copy(v["fichier"], os.path.join(banque, cle_texte(k, t) + ".wav"))
    print(f"Prises validées réutilisées : {len(lignes) - len(a_faire)} / {len(lignes)}", flush=True)
    for tour in range(TOURS):
        if a_faire:
            graines = [g + tour * NB for g in range(1, NB + 1)]
            v = tour // 2
            dits = [[k, t.replace(m, sons[v % len(sons)]) if v else t] for k, t in a_faire for m, sons in [next(iter(VARIANTES.items()))]]
            json.dump(dits, open(f"{d}/a_faire.json", "w"), ensure_ascii=False)
            run(PY, f"{VOIX}/generer.py", f"{d}/a_faire.json", f"{d}/prises", env=dict(env, PRISES=",".join(map(str, graines))))
        run(PY, f"{VOIX}/choisir.py", f"{d}/lignes.json", f"{d}/prises", f"{d}/plages.json", env=env)
        choix = json.load(open(f"{d}/prises/choix.json"))
        garder(choix)  # à chaque tour : une production interrompue garde ses prises validées
        faibles = [k for k, v in choix.items() if v["fidelite"] < SEUIL]
        if not faibles:
            break
        print(f"Tour {tour + 1} : répliques à reprendre {faibles}", flush=True)
        a_faire = [l for l in lignes if l[0] in faibles]
    return choix


def mixage(d, choix):
    """Voix aux instants du montage (accélérée au plus de 15 %), musique baissée sous la voix."""
    music, _ = sf.read(f"{d}/musique.wav")
    N = len(music); vx = np.zeros(N); tl = {}
    for k, t0 in T.items():
        c = choix[k]; tempo = min(1.15, max(1.0, c["duree"] / PLAGES[k]))
        run("ffmpeg", "-v", "error", "-y", "-i", c["fichier"], "-af", f"atempo={tempo:.3f},silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse", "-ar", SR, "-ac", 1, f"{d}/v_{k}.wav")
        v, _ = sf.read(f"{d}/v_{k}.wav"); i = int(t0 * SR); n = min(len(v), N - i)
        vx[i:i + n] += v[:n]; tl[k] = [t0, round(t0 + n / SR, 3)]
    vx = vx / np.max(np.abs(vx)) * 0.9
    act = (np.abs(vx) > 0.02).astype(float); w = int(0.25 * SR)
    env = np.clip(np.convolve(act, np.ones(w) / w, "same") * 3, 0, 1)
    mix = music * (1 - 0.62 * env)[:, None] * 0.9 + vx[:, None]
    mix /= np.max(np.abs(mix)) * 1.02
    sf.write(f"{d}/audio.wav", mix, SR, subtype="PCM_16")
    return tl


def fond(d, clips):
    """Fond vidéo : 7 plans Mixkit recadrés en 1080 × 1920, léger zoom, assombris ; floutés sous le logiciel."""
    C = BANQUE["clips"]
    plans = [("s1", 2.7, 0, 0.04, 0.08), ("s2a", 2.2, 0, 0.06, 0.06), ("s2b", 2.25, 0, 0.06, 0.06), ("s3", 2.8, 0, 0.05, 0.08),
             ("s4", 6.5, 1, 0.08, 0.05), ("s4b", 2.5, 1, 0.08, 0.05), ("s5", 7.6, 1, 0.15, 0.02)]
    for nom, dur, flou, sombre, zoom in plans:
        cid = clips[nom]; info = C[cid]
        src = f"{CLIPS}/{cid}.mp4"
        long_ = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout)
        debut = max(0.0, min(float(info.get("debut", 0)), long_ - dur - 0.05))
        base = "scale=1080:1920" if info["vertical"] else "scale=-2:1920,crop=1080:1920"
        vf = f"{base},fps=30,scale=w='trunc(1080*(1+{zoom}*t/{dur})/2)*2':h=-2:eval=frame,crop=1080:1920,eq=brightness=-{sombre}:saturation=0.9"
        if flou:
            vf += ",boxblur=18:2"
        run("ffmpeg", "-v", "error", "-y", "-ss", debut, "-t", dur, "-i", src, "-an", "-vf", vf + ",setsar=1,format=yuv420p", "-r", 30, "-c:v", "libx264", "-crf", 18, "-preset", "fast", f"{d}/{nom}.mp4")
    open(f"{d}/liste.txt", "w").write("".join(f"file '{n}.mp4'\n" for n, *_ in plans))
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", f"{d}/liste.txt", "-c", "copy", f"{d}/fond.mp4")


def main(d):
    d = os.path.abspath(d); f = json.load(open(f"{d}/fiche.json")); t0 = time.time()
    for x in os.listdir(os.path.join(ICI, "..", "captures")):
        shutil.copy(os.path.join(ICI, "..", "captures", x), f"{d}/{x}")
    run(sys.executable, os.path.join(ICI, "musique.py"), cwd=d)
    choix = voix(d, f)
    tl = mixage(d, choix)
    h = open(os.path.join(ICI, "gabarit.html")).read()
    h = h.replace("__SPEC__", json.dumps(f, ensure_ascii=False))
    h = re.sub(r"const TL = \{.*?\};", "const TL = " + json.dumps(tl) + ";", h, count=1, flags=re.S)
    open(f"{d}/pub.html", "w").write(h)
    run("node", os.path.join(ICI, "rendu.cjs"), d, "images")
    fond(d, f["clips"])
    run("ffmpeg", "-v", "error", "-y", "-i", f"{d}/fond.mp4", "-framerate", 30, "-i", f"{d}/frames/f%04d.png", "-i", f"{d}/audio.wav",
        "-filter_complex", "[0:v][1:v]overlay=shortest=1,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "slow", "-crf", 19,
        "-c:a", "aac", "-b:a", "192k", "-t", 26.5, "-movflags", "+faststart", f"{d}/pub.mp4")
    run("ffmpeg", "-v", "error", "-y", "-ss", 21.5, "-i", f"{d}/pub.mp4", "-frames:v", 1, "-vf", "scale=540:-2", f"{d}/vignette.jpg")
    open(f"{d}/description.txt", "w").write(f["description"] + "\n")
    qc = {k: {"fidelite": v["fidelite"], "transcription": v["transcription"], "duree": v["duree"]} for k, v in choix.items()}
    ok = all(v["fidelite"] >= 0.7 for v in choix.values())
    json.dump({"id": f["id"], "qualite_voix_ok": ok, "repliques": qc, "minutes": round((time.time() - t0) / 60, 1)}, open(f"{d}/qc.json", "w"), ensure_ascii=False, indent=1)
    shutil.rmtree(f"{d}/frames", ignore_errors=True)
    run(PY, os.path.join(ICI, "controle.py"), d, env=dict(os.environ, HF_HUB_DISABLE_XET="1"))
    print("TERMINÉ", f["id"], "voix", "OK" if ok else "À REVOIR", round((time.time() - t0) / 60, 1), "min")


if __name__ == "__main__":
    main(sys.argv[1])
