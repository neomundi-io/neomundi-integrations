/**
 * L5 — le connecteur consomme le VRAI serveur, a travers une VRAIE socket.
 *
 * 🔴 CE QUE CE BANC MESURE, ET POURQUOI IL FALLAIT UNE SOCKET
 *
 * Les bancs L1 et L4 parlaient a l application par un transport en memoire.
 * Suffisant pour la logique de fenetrage ; incapable de repondre a la question
 * de L5 -- « le signal arrive-t-il AVANT la fin, a travers un reseau ? » Un
 * transport en memoire ne tamponne pas, ne fragmente pas, ne negocie rien : il
 * ne peut ni confirmer ni infirmer un tamponnement.
 *
 * Ici, le serveur est `govern-v3` lance par uvicorn sur une socket locale
 * (`scripts/l5_serveur_local_pour_n8n.py`, du depot backend), et le
 * consommateur est `consumeStream` -- le code REEL du nœud, compile.
 *
 * ⚠ CE QUI EST SUBSTITUE COTE SERVEUR, ET QUE CE BANC NE PEUT DONC PAS
 * ETABLIR : le fournisseur de modele et les evaluateurs sont des doubles
 * deterministes, parce qu un appel reel facturerait un tiers sans
 * autorisation. La cadence de fragments est donc REGULIERE la ou un vrai
 * fournisseur est irregulier. Les latences mesurees sont une BORNE dans des
 * conditions regulieres, pas une prediction de production.
 *
 *     node evidence/l5_banc_reception_reelle.mjs --base http://127.0.0.1:8099
 */
import { consumeStream } from '../dist-test/src/core/stream.js';

const args = process.argv.slice(2);
const lire = (nom, defaut) => {
  const i = args.indexOf(`--${nom}`);
  return i >= 0 && args[i + 1] ? args[i + 1] : defaut;
};
const BASE = lire('base', 'http://127.0.0.1:8099');
const TOURS = Number(lire('tours', '3'));

const DEMANDE = {
  prompt:
    'Explain in three sentences why a measurement without a stated boundary ' +
    'is not a measurement.',
  providerApiKey: 'sk-banc-l5-fixture',
  provider: 'openai',
  model: 'gpt-4o-mini',
};

async function journal(requestId) {
  if (!requestId) return { found: false, request_id: null };
  const r = await fetch(`${BASE}/_harnais/journal/${requestId}`);
  return r.json();
}

/** Un tour, avec sa condition d'arret et son bras. */
async function tour(etiquette, stopWhen, bras) {
  const t0 = Date.now();
  const res = await consumeStream({
    baseUrl: BASE,
    apiKey: 'nm-banc-l5',
    request: { ...DEMANDE, metadata: { measurement_context_id: bras } },
    stopWhen,
    timeoutMs: 120_000,
  });
  const mur = Date.now() - t0;

  const recus = res.signals.map((s) => ({
    sequence: s.signal.sequence,
    atToken: s.signal.atToken,
    emittedAt: s.signal.emittedAt,
    receivedAfterMs: s.receivedAfterMs,
    changed: s.signal.changed,
    fresh: s.signal.measurement.signalsFresh,
    stale: s.signal.measurement.signalsStale,
    provisionalStability: s.signal.measurement.stabilityScore,
    valueKind: s.signal.measurement.valueKind,
    enforcementApplied: s.signal.enforcement.applied,
    advisory: s.signal.advisory,
    requestId: s.signal.requestId,
  }));

  // 🔴 LA MESURE DU TAMPONNEMENT, et elle ne se devine pas.
  //
  // Si l hote tamponnait, TOUS les signaux arriveraient au meme instant, a la
  // fin. L ecart entre la reception du premier signal et la fin de la lecture
  // est donc le fait decisif : nul = tamponne, substantiel = progressif.
  const premier = recus[0]?.receivedAfterMs ?? null;
  const dernier = recus[recus.length - 1]?.receivedAfterMs ?? null;

  // La jointure avec la preuve : l observation est-elle persistee sous le
  // `request_id` que les signaux portaient ?
  const idSignal = recus[0]?.requestId ?? null;
  // 🔴 LE DEFAUT QUE CECI CORRIGE, ET QUI RENDAIT UN RELEVE MENSONGER.
  //
  // La premiere version ne cherchait l observation QUE sous l identifiant
  // porte par un signal. Avec la signalisation ETEINTE il n y a aucun signal,
  // donc aucun identifiant, donc la recherche ne partait pas -- et le resume
  // affichait `persiste=0`. Cela se lisait « signal eteint ⇒ rien n est
  // persiste », ce qui est FAUX : le `done` arrivait bien et l observation
  // etait bien ecrite. Le defaut etait dans le banc, pas dans le produit.
  //
  // L identifiant de reference est donc celui du `done`, qui existe des que
  // le flux se clot ; celui du signal ne sert plus qu a VERIFIER la jointure.
  const idCloture = res.done?.request_id ?? null;
  const persiste = await journal(idCloture);

  return {
    etiquette,
    bras,
    stopWhen,
    ending: res.ending,
    stoppedEarly: res.stoppedEarly,
    stoppedOnSequence: res.stoppedOn?.signal.sequence ?? null,
    chunksSeen: res.chunksSeen,
    totalMs: res.totalMs,
    murMs: mur,
    signalCount: recus.length,
    premierSignalApresMs: premier,
    dernierSignalApresMs: dernier,
    // 🔴 La duree qui RESTAIT apres le premier signal. C est elle qui dit
    // « intra-generation » ou ne le dit pas.
    resteApresPremierSignalMs: premier === null ? null : res.totalMs - premier,
    doneRecu: res.done !== null,
    requestIdDuDone: res.done?.request_id ?? null,
    requestIdDesSignaux: idSignal,
    jointureIdentique:
      idSignal !== null && res.done !== null
        ? idSignal === res.done.request_id
        : null,
    observationPersistee: persiste.found,
    signaux: recus,
  };
}

const releve = {
  banc: 'l5_reception_reelle',
  base: BASE,
  tours: TOURS,
  // 🔴 Aucune horloge dans le nom : l horodatage est appose par l appelant,
  // pour que deux executions du meme banc soient comparables a l octet pres
  // sur tout le reste.
  etat: await (await fetch(`${BASE}/_harnais/etat`)).json(),
  bras: [],
};

/**
 * Quels bras jouer.
 *
 * 🔴 POURQUOI UN BANC PEUT NE JOUER QU UN SEUL BRAS
 *
 * Mesure du 2026-12-03 : dans un scenario de DEGRADATION, dont la fenetre de
 * panne est indexee sur le numero d appel de l evaluateur, trois bras joues
 * dans un meme processus serveur se CONTAMINENT -- le premier consomme la
 * fenetre, et les suivants voient un evaluateur sain. Le bras temoin recevait
 * `changed=[freshness]` cinq fois sur cinq et le bras qui l attendait ne le
 * recevait jamais : un ecart de BANC lu comme un ecart de produit.
 *
 * Un releve de degradation se joue donc avec un processus serveur neuf par
 * BRAS, et `--stop` sert a cela.
 *
 * ⚠ Le scenario NOMINAL n indexe rien sur un numero d appel : cinq tours et
 * trois bras dans un seul processus y ont donne 3/3/1 signaux et 241/20
 * fragments a chaque tour, sans un ecart. Il n a pas besoin de cet isolement.
 */
const BRAS = {
  // BRAS A : lire jusqu au bout. Le seul qui produit une cloture.
  never: 'l5-arm-a',
  // BRAS B : la condition DECLAREE par l auteur -- la fraicheur.
  freshness: 'l5-arm-b',
  // BRAS C : s arreter au premier signal. Mesure la latence de reception au
  // plus tot, et abandonne presque toute la generation -- c est dit.
  any_signal: 'l5-arm-c',
};
const SEUL = lire('stop', '');
if (SEUL && !(SEUL in BRAS)) {
  // 🔴 Un nom inconnu est REFUSE, jamais rabattu sur « tous les bras » : un
  // releve qui joue autre chose que ce qu on a demande est pire qu absent.
  process.stderr.write(
    `--stop ${SEUL} inconnu. Connus : ${Object.keys(BRAS).join(', ')}
`,
  );
  process.exit(2);
}
const A_JOUER = SEUL ? [SEUL] : Object.keys(BRAS);
releve.arms = A_JOUER;

for (let n = 1; n <= TOURS; n++) {
  for (const stop of A_JOUER) {
    releve.bras.push(await tour(`${stop}#${n}`, stop, BRAS[stop]));
  }
}

// ---------------------------------------------------------------------
// Le resume, calcule plutot que raconte
// ---------------------------------------------------------------------
function parStop(stopWhen) {
  return releve.bras.filter((b) => b.stopWhen === stopWhen);
}
const moy = (xs) =>
  xs.length === 0 ? null : Math.round(xs.reduce((a, b) => a + b, 0) / xs.length);

releve.resume = {};
for (const s of A_JOUER) {
  const bs = parStop(s);
  releve.resume[s] = {
    tours: bs.length,
    endings: [...new Set(bs.map((b) => b.ending))],
    stoppedEarly: bs.filter((b) => b.stoppedEarly).length,
    doneRecu: bs.filter((b) => b.doneRecu).length,
    observationPersistee: bs.filter((b) => b.observationPersistee).length,
    signalCountMoyen: moy(bs.map((b) => b.signalCount)),
    chunksSeenMoyen: moy(bs.map((b) => b.chunksSeen)),
    totalMsMoyen: moy(bs.map((b) => b.totalMs)),
    premierSignalApresMsMoyen: moy(
      bs.map((b) => b.premierSignalApresMs).filter((x) => x !== null),
    ),
    resteApresPremierSignalMsMoyen: moy(
      bs.map((b) => b.resteApresPremierSignalMs).filter((x) => x !== null),
    ),
    jointureIdentique: [...new Set(bs.map((b) => b.jointureIdentique))],
    enforcementJamaisApplique: bs.every((b) =>
      b.signaux.every((s) => s.enforcementApplied === false),
    ),
    advisoryToujoursNul: bs.every((b) => b.signaux.every((s) => s.advisory === null)),
  };
}

process.stdout.write(JSON.stringify(releve, null, 2) + '\n');
