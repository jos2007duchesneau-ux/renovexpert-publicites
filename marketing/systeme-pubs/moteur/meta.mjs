// Publication sur la page Facebook officielle de RenovExpert avec l'API officielle et gratuite de Meta
// (Graph API, « Reels Publishing API »), et lecture des statistiques des Reels publiés.
//   node meta.mjs verifier                       → vérifie le jeton, la page et l'expiration (aucune publication)
//   node meta.mjs publier dossier_pub            → publie pub.mp4 + description.txt en Reel, puis le lien de
//                                                  suivi en commentaire de la page ; écrit publication.json
//   node meta.mjs mesures registre.json          → ajoute vues et réactions de chaque Reel publié au registre
//   node meta.mjs commenter registre.json        → ajoute le lien de suivi en commentaire sous chaque Reel publié
//                                                  qui ne l'a pas encore (jamais en double ; aucune republication)
// Secret (GitHub) META_TOKEN, au choix :
//   - jeton d'« utilisateur système » Meta Business, sans expiration (recommandé) : le jeton de la page est
//     redemandé à Meta à CHAQUE exécution, donc renouvelé automatiquement ;
//   - ou jeton de page longue durée (Explorateur de l'API Graph).
// Variable META_PAGE_ID (par défaut 1478403938694976). META_SANTE=fichier : écrit l'état du jeton en JSON.
import { readFileSync, writeFileSync, statSync } from "node:fs";
import { join } from "node:path";

const V = process.env.META_API_VERSION || "v24.0";
// META_GRAPH_URL et META_RUPLOAD_URL : seulement pour les essais automatiques (faux serveur local).
const G = process.env.META_GRAPH_URL || `https://graph.facebook.com/${V}`;
const RUP = process.env.META_RUPLOAD_URL || `https://rupload.facebook.com/video-upload/${V}`;
const SECRET = process.env.META_TOKEN || process.env.META_PAGE_TOKEN || "";
const PAGE = process.env.META_PAGE_ID || "1478403938694976";
const NOM_ATTENDU = /renov\s*expert|duchesneau\s*num[ée]rique/i; // page confirmée par le propriétaire le 2026-12-06
const REQUISES = ["pages_manage_posts", "pages_read_engagement"];
const CONSEILLEES = ["pages_show_list", "pages_manage_engagement", "read_insights", "pages_read_user_content"];
const MESSAGE_LIEN = (lien) => `👉 Essai gratuit de 14 jours, sans carte de crédit : ${lien}`;
const ALERTE_JOURS = 21;

let jetonPage = "";
const masque = (s) => [SECRET, jetonPage].filter(Boolean).reduce((t, k) => t.replaceAll(k, "«jeton»"), String(s));
async function api(method, path, params = {}, opts = {}) {
  const u = new URL(path.startsWith("http") ? path : G + path);
  const body = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) (method === "GET" ? u.searchParams : body).set(k, v);
  const r = await fetch(u, { method, headers: { Authorization: `OAuth ${opts.token || jetonPage || SECRET}`, ...(opts.headers || {}) }, body: method === "GET" ? undefined : opts.raw || body });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.error) throw new Error(masque(`${method} ${u.pathname} → ${r.status} ${JSON.stringify(j.error || j).slice(0, 400)}`));
  return j;
}
const attendre = (ms) => new Promise((r) => setTimeout(r, process.env.META_GRAPH_URL ? 5 : ms));

/** Obtient le jeton de la PAGE : soit le secret en est un, soit il est demandé à Meta avec le secret. */
async function jetonDeLaPage() {
  if (!SECRET) throw new Error("Secret META_TOKEN absent : rien ne peut être publié.");
  const me = await api("GET", "/me", { fields: "id,name" }, { token: SECRET });
  if (me.id === PAGE) { jetonPage = SECRET; return { page: me, type: "jeton de page" }; }
  const p = await api("GET", `/${PAGE}`, { fields: "id,name,access_token" }, { token: SECRET }).catch(async (e) => {
    // Diagnostic : pages réellement accessibles avec ce jeton (identifiants et noms seulement, jamais de jeton).
    const comptes = await api("GET", "/me/accounts", { fields: "id,name,tasks", limit: "50" }, { token: SECRET }).then((r) => r.data || []).catch((x) => `illisible (${x.message})`);
    const dbg = await api("GET", "/debug_token", { input_token: SECRET }, { token: SECRET }).then((r) => r.data || {}).catch(() => ({}));
    const pages = process.env.PUBS_PUBLIC === "1" ? (Array.isArray(comptes) ? `${comptes.length} page(s) ; détail masqué (journal public)` : "illisible") : Array.isArray(comptes) ? (comptes.map((c) => `« ${c.name} » (${c.id}, ${(c.tasks || []).join("/")})`).join(" ; ") || "aucune") : comptes;
    const cibles = (dbg.granular_scopes || []).map((g) => `${g.scope}:${(g.target_ids || ["toutes"]).join("|")}`).join(" ; ");
    throw new Error(`Ce jeton (« ${me.name} », ${me.id}) ne donne pas accès à la page ${PAGE}. ${e.message}\nPages accessibles : ${pages}\nPermissions : ${(dbg.scopes || []).join(", ") || "?"}${cibles ? `\nCibles : ${cibles}` : ""}`);
  });
  if (!p.access_token) throw new Error(`Meta ne fournit pas le jeton de la page ${PAGE} à « ${me.name} » : vérifier que la page lui est attribuée avec le contrôle total.`);
  jetonPage = p.access_token;
  return { page: { id: p.id, name: p.name }, type: `jeton de page obtenu par « ${me.name} » (renouvelé à chaque exécution)` };
}

async function verifier() {
  const { page, type } = await jetonDeLaPage();
  console.log(`Page : « ${page.name} » (${page.id}) · ${type}`);
  if (page.id !== PAGE) throw new Error(`La page obtenue (${page.id}) n'est pas la page ${PAGE}. Rien ne sera publié.`);
  if (!NOM_ATTENDU.test(page.name)) throw new Error(`Nom de page inattendu : « ${page.name} ». Rien ne sera publié.`);
  const sante = { ok: true, page: page.id, nom: page.name, type, verifie_le: new Date().toISOString(), jours_restants: null, permissions: null, alerte: "" };
  try {
    const d = (await api("GET", "/debug_token", { input_token: SECRET }, { token: SECRET })).data || {};
    const fins = [d.expires_at, d.data_access_expires_at].filter((x) => x && x > 0);
    sante.permissions = d.scopes || null;
    sante.jours_restants = fins.length ? Math.floor((Math.min(...fins) * 1000 - Date.now()) / 864e5) : null;
    console.log(`Permissions : ${(d.scopes || []).join(", ") || "?"}`);
    console.log(`Expiration du jeton : ${d.expires_at > 0 ? new Date(d.expires_at * 1000).toISOString().slice(0, 10) : "jamais"} · accès aux données : ${d.data_access_expires_at > 0 ? new Date(d.data_access_expires_at * 1000).toISOString().slice(0, 10) : "sans limite"}`);
    const manque = REQUISES.filter((p) => d.scopes && !d.scopes.includes(p));
    if (manque.length) throw new Error(`Permissions manquantes : ${manque.join(", ")}`);
    const conseil = CONSEILLEES.filter((p) => d.scopes && !d.scopes.includes(p));
    if (conseil.length) console.log(`(permissions conseillées absentes : ${conseil.join(", ")} — lien en commentaire et statistiques limités)`);
    if (sante.jours_restants !== null && sante.jours_restants < ALERTE_JOURS) sante.alerte = `Le jeton Meta expire dans ${sante.jours_restants} jour(s) : le renouveler (README, section jeton).`;
  } catch (e) {
    if (/manquantes/.test(e.message)) throw e;
    console.log("(détail des permissions non lisible avec ce jeton ; la publication le confirmera)");
  }
  if (sante.alerte) console.log("ALERTE :", sante.alerte);
  if (process.env.META_SANTE) writeFileSync(process.env.META_SANTE, JSON.stringify(sante, null, 1));
  console.log("OK : prêt à publier sur la page officielle.");
  return sante;
}

async function publier(dossier) {
  await verifier();
  const video = join(dossier, "pub.mp4");
  const description = readFileSync(join(dossier, "description.txt"), "utf8").trim();
  const lien = (description.match(/https:\/\/renovexpertapp\.ca\/\?\S+/) || [""])[0];
  const taille = statSync(video).size;
  // 1. ouverture de l'envoi
  const { video_id } = await api("POST", `/${PAGE}/video_reels`, { upload_phase: "start" });
  // 2. envoi du fichier (serveur d'envoi de Meta)
  await api("POST", `${RUP}/${video_id}`, {}, { raw: readFileSync(video), headers: { offset: "0", file_size: String(taille), "Content-Type": "application/octet-stream" } });
  // 3. publication avec la description (lien de suivi compris)
  await api("POST", `/${PAGE}/video_reels`, { upload_phase: "finish", video_id, video_state: "PUBLISHED", description });
  // 4. attente du traitement par Meta
  let st = {};
  for (let i = 0; i < 40; i++) {
    st = await api("GET", `/${video_id}`, { fields: "status,permalink_url" });
    const p = st.status?.publishing_phase?.status, v = st.status?.video_status;
    if (v === "error" || p === "error") throw new Error(`Traitement refusé par Meta : ${JSON.stringify(st.status).slice(0, 300)}`);
    if (p === "complete" || v === "ready") break;
    await attendre(15000);
  }
  // 5. Le lien de suivi en commentaire de la page : dans un Reel, le lien de la description n'est pas
  //    toujours cliquable ; Facebook conseille lui-même de mettre le lien en commentaire.
  let commentaire = "";
  if (lien) {
    try {
      commentaire = (await api("POST", `/${video_id}/comments`, { message: MESSAGE_LIEN(lien) })).id || "";
    } catch (e) {
      console.log(`Commentaire avec le lien non publié (permission pages_manage_engagement ?) : ${e.message}`);
    }
  }
  const res = { video_id, lien: st.permalink_url ? `https://www.facebook.com${st.permalink_url.replace(/^https?:\/\/www\.facebook\.com/, "")}` : "", commentaire_lien: commentaire, publie_le: new Date().toISOString(), statut: st.status || null };
  writeFileSync(join(dossier, "publication.json"), JSON.stringify(res, null, 1));
  console.log("PUBLIÉ", JSON.stringify(res));
  return res;
}

async function mesures(fichier) {
  const reg = JSON.parse(readFileSync(fichier, "utf8"));
  await jetonDeLaPage();
  for (const p of reg) {
    if (p.statut !== "publiee" || !p.video_id) continue;
    try {
      const ins = (await api("GET", `/${p.video_id}/video_insights`)).data || [];
      const v = (nom) => ins.find((x) => x.name === nom)?.values?.[0]?.value;
      p.mesures = { ...(p.mesures || {}), vues: v("blue_reels_play_count") ?? v("fb_reels_total_plays") ?? p.mesures?.vues ?? 0, portee: v("post_impressions_unique") ?? 0, temps_moyen_ms: v("post_video_avg_time_watched") ?? 0, reactions: v("post_video_social_actions")?.REACTION ?? v("post_video_likes_by_reaction_type") ?? 0, mesure_le: new Date().toISOString() };
    } catch (e) {
      console.log(`Statistiques de ${p.id} non lues : ${e.message}`);
    }
  }
  writeFileSync(fichier, JSON.stringify(reg, null, 1));
  console.log("Statistiques Facebook à jour :", reg.filter((p) => p.mesures?.mesure_le).length, "publicité(s)");
}

/** Lien de suivi en commentaire sous les Reels publiés qui ne l'ont pas : vérifie d'abord les commentaires
 *  existants de la page (aucun doublon, même si un enregistrement précédent s'est perdu). */
async function commenter(fichier) {
  const reg = JSON.parse(readFileSync(fichier, "utf8"));
  await jetonDeLaPage();
  let n = 0;
  for (const p of reg) {
    if (p.statut !== "publiee" || !p.video_id || !p.lien || p.commentaire_lien) continue;
    try {
      const existants = (await api("GET", `/${p.video_id}/comments`, { fields: "id,from,message", limit: "100", filter: "stream" })).data || [];
      const deja = existants.find((c) => c.from?.id === PAGE && (c.message || "").includes(p.lien));
      p.commentaire_lien = deja ? deja.id : (await api("POST", `/${p.video_id}/comments`, { message: MESSAGE_LIEN(p.lien) })).id || "";
      p.commentaire_le = new Date().toISOString();
      if (p.commentaire_lien) n++;
      console.log(`${p.id} : lien de suivi ${deja ? "déjà présent" : "ajouté"} en commentaire.`);
    } catch (e) {
      console.log(`${p.id} : commentaire non ajouté (${e.message.split(" → ")[1]?.slice(0, 120) || "erreur"}).`);
    }
  }
  writeFileSync(fichier, JSON.stringify(reg, null, 1));
  console.log(`Commentaires avec lien : ${n} ajouté(s) ou retrouvé(s).`);
}

const [cmd, arg] = process.argv.slice(2);
try {
  if (cmd === "verifier") await verifier();
  else if (cmd === "publier") await publier(arg);
  else if (cmd === "mesures") await mesures(arg);
  else if (cmd === "commenter") await commenter(arg);
  else { console.log("Usage : node meta.mjs verifier | publier dossier | mesures registre.json | commenter registre.json"); process.exit(2); }
} catch (e) {
  console.error("ÉCHEC :", masque(e.message));
  if (process.env.META_SANTE) writeFileSync(process.env.META_SANTE, JSON.stringify({ ok: false, erreur: masque(e.message), verifie_le: new Date().toISOString() }, null, 1));
  process.exit(1);
}
