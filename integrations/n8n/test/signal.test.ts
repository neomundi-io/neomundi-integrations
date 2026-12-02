/**
 * L3 — le signal que le connecteur recevait deja est rendu au workflow.
 *
 * 🔴 CE QUE CES CAS EPINGLENT, ET CE QUI A ETE MESURE D ABORD
 *
 * Releve du 2026-12-02 sur les DIX integrations de cette bibliotheque :
 * aucune ne restituait le signal du serveur a son hote. Le mot `decision` y
 * apparait plusieurs fois et designe chaque fois la decision LOCALE de
 * soumettre -- jamais `governance.decision`. Ce connecteur allait le plus
 * loin : son transport ANALYSAIT `decision` et `measurement.status`, et le
 * noeud JETAIT les deux. Un workflow apprenait donc QU on avait mesure,
 * jamais CE QU on avait mesure, et ne pouvait brancher sur rien.
 *
 * Le signal n avait pas a etre construit. Il avait a etre rendu.
 *
 * 🔴 LES QUATRE NIVEAUX, TENUS PAR LA STRUCTURE
 *
 * Mesure, decision, recommandation, action restent distinguables parce que
 * chacun a son emplacement NOMME -- y compris les deux qui sont VIDES. Un
 * emplacement vide est un enonce ; une omission n en est pas un.
 *
 * 🔴 ET AUCUNE POLITIQUE N EST IMPOSEE
 *
 * Il n y a ici ni `shouldStop`, ni `intervene`, ni seuil, ni classement de
 * severite. NeoMundi mesure et le dit ; le workflow decide. Un booleen nomme
 * d apres une action serait cette bibliotheque decidant a la place du client
 * -- l erreur exacte que `gov_runtime.py` a ete reecrit, le jour meme de sa
 * premiere version, pour defaire. Le cas
 * `aucun champ n impose une politique` tient cette propriete.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  submitObservation,
  CONTEXT_HEADER,
  type FetchLike,
} from '../src/core/submit';
import { submitted, refused, REFUSALS, type Outcome } from '../src/core/outcome';

/** Une reponse d API complete, telle que `POST /v1/govern` la sert. */
const CORPS_SERVI = {
  request_id: 'req-l3-0001',
  audit: { measurement_version: '3.8.0' },
  governance: {
    decision: 'FLAG',
    decision_basis: 'incomplete_measurement',
    reasons: [
      'Measurement incomplete: required signal(s) not measured (coherence_score).',
    ],
    confidence: 0.66,
  },
  measurement: {
    status: 'partial',
    checks_attempted: 3,
    checks_succeeded: 2,
    coverage: 0.66,
    confidence_basis: 'measurement_coverage',
  },
  quality: { g_score: 0.41, stability_score: null },
  measured_signals: ['semantic_risk', 'factual_hallucination_score'],
  unmeasured_signals: { coherence_score: 'coherence_service_unavailable' },
};

function fetchServi(
  corps: unknown = CORPS_SERVI,
  entetes: Record<string, string> | null = { [CONTEXT_HEADER]: 'bras-a' },
): FetchLike {
  return async () => ({
    ok: true,
    status: 200,
    text: async () => JSON.stringify(corps),
    ...(entetes === null
      ? {}
      : {
          headers: {
            get: (nom: string) =>
              entetes[nom] ?? entetes[nom.toLowerCase()] ?? null,
          },
        }),
  });
}

const DEMANDE = {
  baseUrl: 'https://api.invalid',
  apiKey: 'nm_fixture',
  request: { metrics: { tokenCount: 42, latencyMs: 900 } },
};

// ======================================================================
// 1. RECEVOIR — le signal traverse le transport
// ======================================================================

test('le transport rend les quatre niveaux, chacun sous son propre nom', async () => {
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi() });

  // MESURE
  assert.equal(res.signal.measurement.status, 'partial');
  assert.deepEqual(res.signal.measurement.measuredSignals, [
    'semantic_risk',
    'factual_hallucination_score',
  ]);
  assert.deepEqual(res.signal.measurement.unmeasuredSignals, {
    coherence_score: 'coherence_service_unavailable',
  });

  // DECISION
  assert.equal(res.signal.governance.decision, 'FLAG');
  assert.equal(res.signal.governance.decisionBasis, 'incomplete_measurement');
  assert.equal(res.signal.governance.reasons?.length, 1);

  // RECOMMANDATION — aucune sur cette route, et c est DIT
  assert.equal(res.signal.advisory, null);

  // ACTION — jamais
  assert.equal(res.signal.enforcement.applied, false);
  assert.equal(res.signal.enforcement.by, null);
});

test('🔴 un agregat retenu reste null, il ne devient pas zero', async () => {
  // `quality.stability_score` vaut `null` quand un requis n a pas ete mesure.
  // `Number(null)` vaut 0 -- la valeur la plus FAVORABLE de l echelle. Une
  // panne d evaluateur ne doit pas se lire comme une qualite mesuree au pire.
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi() });
  assert.equal(res.signal.measurement.stabilityScore, null);
  assert.notEqual(res.signal.measurement.stabilityScore, 0);
});

test('un nombre reellement servi est rendu tel quel', async () => {
  const corps = { ...CORPS_SERVI, quality: { stability_score: 0.9387 } };
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi(corps) });
  assert.equal(res.signal.measurement.stabilityScore, 0.9387);
});

test('les deux champs historiques gardent leur nom et leur valeur', async () => {
  // Retrocompatibilite : `decision` et `measurementStatus` existaient deja
  // sur `GovernResponse`. Ils sont desormais derives du signal, et doivent
  // rendre exactement la meme chose.
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi() });
  assert.equal(res.decision, res.signal.governance.decision);
  assert.equal(res.measurementStatus, res.signal.measurement.status);
  assert.equal(res.measurementVersion, '3.8.0');
  assert.equal(res.requestId, 'req-l3-0001');
});

// ======================================================================
// 2. LE BRAS EXPERIMENTAL — l autorite est le serveur, jamais l appelant
// ======================================================================

test('🔴 le contexte vient de l EN-TETE, pas de ce que l appelant a declare', async () => {
  // L API NORMALISE ce qu elle recoit : jeu de caracteres ferme, et forme
  // hachee au-dela d un plafond de longueur. La valeur tapee et la voie
  // reellement employee peuvent donc differer. Renvoyer la declaration de
  // l appelant donnerait au workflow un identifiant de voie que le serveur
  // n a peut-etre jamais utilise.
  const res = await submitObservation({
    ...DEMANDE,
    request: {
      metrics: { tokenCount: 1, latencyMs: 1 },
      metadata: { measurement_context_id: 'ce-que-l-auteur-a-tape' },
    },
    fetchImpl: fetchServi(CORPS_SERVI, {
      [CONTEXT_HEADER]: 'ce-que-le-serveur-a-retenu',
    }),
  });
  assert.equal(res.signal.measurementContext.id, 'ce-que-le-serveur-a-retenu');
  assert.equal(res.signal.measurementContext.source, 'server_echo');
  assert.notEqual(res.signal.measurementContext.id, 'ce-que-l-auteur-a-tape');
});

test('🔴 sans en-tete disponible, l absence est DECLAREE et jamais substituee', async () => {
  const res = await submitObservation({
    ...DEMANDE,
    request: {
      metrics: { tokenCount: 1, latencyMs: 1 },
      metadata: { measurement_context_id: 'bras-b' },
    },
    fetchImpl: fetchServi(CORPS_SERVI, null),
  });
  assert.equal(res.signal.measurementContext.id, null);
  assert.equal(res.signal.measurementContext.source, 'unavailable');
});

test('un en-tete vide est une absence, pas une voie nommee par la chaine vide', async () => {
  const res = await submitObservation({
    ...DEMANDE,
    fetchImpl: fetchServi(CORPS_SERVI, { [CONTEXT_HEADER]: '' }),
  });
  assert.equal(res.signal.measurementContext.id, null);
  assert.equal(res.signal.measurementContext.source, 'unavailable');
});

// ======================================================================
// 3. INTERPRETER — un corps hostile ne devient pas une mesure
// ======================================================================

test('un corps sans bloc de gouvernance rend des absences, pas des valeurs', async () => {
  const res = await submitObservation({
    ...DEMANDE,
    fetchImpl: fetchServi({ request_id: 'req-nu' }),
  });
  assert.equal(res.signal.governance.decision, null);
  assert.equal(res.signal.governance.decisionBasis, null);
  assert.equal(res.signal.governance.reasons, null);
  assert.equal(res.signal.measurement.status, null);
  assert.equal(res.signal.measurement.measuredSignals, null);
  assert.equal(res.signal.measurement.stabilityScore, null);
  // Et les deux emplacements vides restent des enonces.
  assert.equal(res.signal.advisory, null);
  assert.equal(res.signal.enforcement.applied, false);
});

test('une liste partiellement typee est refusee EN ENTIER, pas nettoyee', async () => {
  // Nettoyer en silence publierait une liste qui n est pas celle que l API a
  // servie, sous le meme nom.
  const corps = { ...CORPS_SERVI, measured_signals: ['semantic_risk', 7, null] };
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi(corps) });
  assert.equal(res.signal.measurement.measuredSignals, null);
});

test('un unmeasured_signals en tableau n est pas lu comme une table de causes', async () => {
  const corps = { ...CORPS_SERVI, unmeasured_signals: ['coherence_score'] };
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi(corps) });
  assert.equal(res.signal.measurement.unmeasuredSignals, null);
});

// ======================================================================
// 4. AUCUNE POLITIQUE IMPOSEE — la propriete structurelle
// ======================================================================

test('🔴 aucun champ du signal n impose une politique d intervention', async () => {
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi() });

  // Les cinq emplacements, et RIEN d autre. Un sixieme qui apparaitrait sans
  // passer par ce test serait exactement la derive que ce cas existe pour
  // empecher.
  assert.deepEqual(Object.keys(res.signal).sort(), [
    'advisory',
    'enforcement',
    'governance',
    'measurement',
    'measurementContext',
  ]);

  // Et aucun nom d action, nulle part dans la structure.
  const aplati = JSON.stringify(res.signal).toLowerCase();
  for (const interdit of [
    'shouldstop',
    'shouldintervene',
    'mustretry',
    'threshold',
    'severity',
    'recommendedaction',
    'action:',
  ]) {
    assert.ok(
      !aplati.includes(interdit),
      `le signal porte "${interdit}" : ce serait NeoMundi decidant a la place du client`,
    );
  }
});

// ======================================================================
// 5. EXPLOITER — un workflow peut effectivement brancher
// ======================================================================

test('un workflow peut brancher sur la decision, sans rien deduire', async () => {
  const res = await submitObservation({ ...DEMANDE, fetchImpl: fetchServi() });

  // C est tout ce qu un noeud `IF` de n8n evalue. Ecrit ici pour que
  // « le workflow peut exploiter le signal » soit une PROPRIETE TENUE par un
  // test, et pas une phrase de README.
  const brancheRevue = res.signal.governance.decision === 'FLAG';
  assert.equal(brancheRevue, true);

  // Et la seconde branche que le contrat rend possible : distinguer une
  // dégradation MESUREE d une mesure INCOMPLETE. Les deux sortent `FLAG`, et
  // seul `decisionBasis` les separe -- sans lui, un workflow escaladerait une
  // panne d evaluateur comme un probleme de contenu.
  const panneEtNonContenu =
    res.signal.governance.decisionBasis === 'incomplete_measurement';
  assert.equal(panneEtNonContenu, true);
});

// ======================================================================
// 6. RETROCOMPATIBILITE
// ======================================================================

test('un refus ne porte AUCUNE cle de signal', () => {
  const out: Outcome = refused(REFUSALS.NO_LATENCY, 'pas de latence');
  assert.ok(!('signal' in out), 'un refus n a ouvert aucune socket : il n y a rien a rapporter');
});

test('submitted() sans signal reste exactement ce qu il etait', () => {
  const out = submitted({
    requestId: 'r',
    tokenCount: 1,
    tokenSource: 'provider_published',
    latencyMs: 1,
  });
  assert.ok(!('signal' in out), 'absente et non nulle : rien n a ete rendu');
  assert.equal(out.submitted, true);
  assert.equal(out.reason, null);
});
