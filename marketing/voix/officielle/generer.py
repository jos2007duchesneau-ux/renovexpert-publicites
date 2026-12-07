# Voix officielle RenovExpert : Parler-TTS « Daniel » (Apache-2.0). Génère N prises par réplique.
#   python generer.py lignes.json dossier_sortie
import json, sys, os, time, torch, soundfile as sf
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
torch.set_num_threads(os.cpu_count() or 4)
V = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "voix.json")))
lignes, out = json.load(open(sys.argv[1])), sys.argv[2]
os.makedirs(out, exist_ok=True)
m = ParlerTTSForConditionalGeneration.from_pretrained(V["moteur"]); tok = AutoTokenizer.from_pretrained(V["moteur"]); dtok = AutoTokenizer.from_pretrained(m.config.text_encoder._name_or_path)
d = dtok(V["description"], return_tensors="pt")
for cle, texte in lignes:
    dit = texte
    for mot, son in V["prononciation"].items(): dit = dit.replace(mot, son)
    for s in [int(x) for x in os.environ.get("PRISES","").split(",") if x] or V["prises"]:
        torch.manual_seed(s); t0 = time.time()
        p = tok(dit, return_tensors="pt")
        a = m.generate(input_ids=d.input_ids, attention_mask=d.attention_mask, prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        sf.write(f"{out}/{cle}_p{s}.wav", a.cpu().numpy().squeeze(), m.config.sampling_rate)
        print(cle, s, round(a.shape[-1] / m.config.sampling_rate, 2), "s", round(time.time() - t0), "s de calcul", flush=True)
