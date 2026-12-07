# Choix automatique de la meilleure prise par réplique : fidélité au texte (transcription Whisper),
# puis respect de la plage de temps du montage. → choix.json
#   python3 choisir.py lignes.json dossier_prises plages.json
import json, sys, os, re, glob, difflib, numpy as np, soundfile as sf
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
def norm(s):
    s = s.lower()
    for a, b in (("rénov expert", "renovexpert"), ("renov expert", "renovexpert"), ("rénove expert", "renovexpert"), ("dix", "10"), ("quatorze", "14"), ("essaie", "essayez"), ("pis", "puis"), ("100 ", "sans "), ("cent ", "sans "), ("taxes", "taxe"), ("calculées", "calculé"), ("rénov expert app", "renovexpertapp"), ("renovexpert app", "renovexpertapp"), (" point ", "."), ("c a", "ca")): s = s.replace(a, b)
    return re.sub(r"[^a-zàâçéèêëîïôûùüÿœ0-9 ]", " ", s).split()
lignes, dos, plages = json.load(open(sys.argv[1])), sys.argv[2], json.load(open(sys.argv[3]))
choix = {}
for cle, texte in lignes:
    best = None
    for f in sorted(glob.glob(f"{dos}/{cle}_p*.wav")):
        a, sr = sf.read(f, dtype="float32"); a = a.mean(1) if a.ndim > 1 else a
        x = np.interp(np.arange(int(len(a) * 16000 / sr)) * sr / 16000, np.arange(len(a)), a).astype("float32")
        hyp = " ".join(s.text for s in m.transcribe(x, language="fr")[0])
        sc = difflib.SequenceMatcher(None, norm(texte.replace("renovexpertapp.ca", "renovexpert app point ca")), norm(hyp)).ratio()
        dur = len(a) / sr; trop = max(0, dur / plages[cle] - 1)
        note = sc - 0.5 * trop
        print(f"{os.path.basename(f)} fidélité {sc:.2f} durée {dur:.2f}/{plages[cle]:.2f} s note {note:.2f} « {hyp.strip()} »", flush=True)
        if not best or note > best[0]: best = (note, f, dur, sc, hyp.strip())
    choix[cle] = {"fichier": best[1], "duree": round(best[2], 2), "fidelite": round(best[3], 2), "transcription": best[4]}
json.dump(choix, open(f"{dos}/choix.json", "w"), ensure_ascii=False, indent=1)
for k, v in choix.items(): print("RETENU", k, v["fichier"], v["duree"], "s", v["fidelite"])
