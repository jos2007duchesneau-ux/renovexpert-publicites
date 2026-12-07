// Suivi des résultats RÉELS de chaque publicité (pas seulement les vues) :
//   node suivi.mjs site registre.json     → arrivées, demandes, essais et clients par publicité (rapport privé du site)
//   node suivi.mjs rapport registre.json  → tableau Markdown : publicités et éléments classés par valeur
// Le site attribue chaque visite à sa publicité par utm_campaign=pub-… (lien propre à chaque publicité).
// Secret : RAPPORT_TOKEN (même valeur que le secret du site). Totaux seulement.
import { readFileSync, writeFileSync } from "node:fs";

// Adresse du rapport : variable RAPPORT_URL (configuration privée, jamais dans le code public).
const URL_RAPPORT = process.env.RAPPORT_URL || "";
const [cmd, fichier] = process.argv.slice(2);
const reg = JSON.parse(readFileSync(fichier, "utf8"));
// Même formule que composer.py : un client payant vaut plus que tout le reste.
const valeur = (m = {}) => 100 * (m.clients || 0) + 20 * (m.essais || 0) + 8 * (m.demandes || 0) + Math.min(m.arrivees || 0, m.vues || 0); // arrivées sans vue = robots

if (cmd === "site") {
  const tok = process.env.RAPPORT_TOKEN || "";
  if (!URL_RAPPORT) { console.log("RAPPORT_URL absente : résultats du site non lus."); process.exit(0); }
  if (tok.length < 32) { console.log("RAPPORT_TOKEN absent : résultats du site non lus (vues Facebook seulement)."); process.exit(0); }
  const r = await fetch(URL_RAPPORT, { headers: { "x-rapport-token": tok, "user-agent": "curl/suivi-publicites-renovexpert" } });
  if (!r.ok) { console.log(`Rapport du site indisponible (${r.status}) : fonction pas encore déployée ?`); process.exit(0); }
  const b = await r.json();
  const parPub = new Map((b.jours_30?.ad_campaigns || []).map((x) => [x.campaign, x]));
  for (const p of reg) {
    const x = parPub.get(p.id);
    if (!x) continue;
    // Fenêtre de 30 jours : on garde le maximum observé pour ne pas « perdre » les vieux résultats.
    const m = (p.mesures ||= {});
    m.arrivees = Math.max(m.arrivees || 0, x.arrivals);
    m.demandes = Math.max(m.demandes || 0, x.requests);
    m.essais = Math.max(m.essais || 0, x.trials);
    m.clients = Math.max(m.clients || 0, x.clients);
    m.site_mesure_le = b.at;
  }
  writeFileSync(fichier, JSON.stringify(reg, null, 1));
  console.log(process.env.PUBS_PUBLIC === "1" ? "Résultats du site lus (détail privé)." : `Résultats du site : ${parPub.size} publicité(s) avec des visites.`);
} else if (cmd === "rapport") {
  const pubs = reg.filter((p) => p.statut === "publiee").sort((a, b) => valeur(b.mesures) - valeur(a.mesures));
  const L = ["# Résultats des publicités RenovExpert", "", `Mis à jour le ${new Date().toISOString().slice(0, 10)}. Valeur = 100 × clients payants + 20 × essais + 8 × demandes + arrivées (au plus une par vue : les robots de Meta sont écartés).`, "",
    "| Publicité | Famille · public · page | Accroche | Arguments | Vues | Arrivées | Demandes | Essais | Clients | Valeur |", "|---|---|---|---|---|---|---|---|---|---|"];
  for (const p of pubs) { const m = p.mesures || {}; L.push(`| [${p.id}](${p.lien_facebook || "#"}) | ${p.famille || "?"} · ${p.public || "?"} · ${p.destination || "accueil"} | ${p.accroche} | ${p.benefices.join(", ")} | ${m.vues || 0} | ${m.arrivees || 0} | ${m.demandes || 0} | ${m.essais || 0} | ${m.clients || 0} | ${valeur(m)} |`); }
  const el = new Map();
  for (const p of pubs) for (const k of [`accroche:${p.accroche}`, ...p.benefices.map((b) => `argument:${b}`), ...["famille", "public", "cta", "destination"].filter((x) => p[x]).map((x) => `${x}:${p[x]}`)]) { const e = el.get(k) || { n: 0, v: 0, vues: 0 }; e.n++; e.v += valeur(p.mesures); e.vues += p.mesures?.vues || 0; el.set(k, e); }
  L.push("", "## Ce qui fonctionne (utilisé davantage dans les prochaines publicités)", "", "| Élément | Publicités | Vues | Valeur | Valeur par 1 000 vues |", "|---|---|---|---|---|");
  for (const [k, e] of [...el].sort((a, b) => b[1].v / Math.max(b[1].vues, 1) - a[1].v / Math.max(a[1].vues, 1))) L.push(`| ${k} | ${e.n} | ${e.vues} | ${e.v} | ${Math.round((e.v / Math.max(e.vues, 1)) * 1000 * 10) / 10} |`);
  const ref = reg.filter((p) => p.statut === "refusee").length, att = reg.filter((p) => p.statut === "proposee").length;
  L.push("", `En attente de validation : ${att} · refusées : ${ref} · publiées : ${pubs.length}.`);
  console.log(L.join("\n"));
} else { console.log("Usage : node suivi.mjs site|rapport registre.json"); process.exit(2); }
