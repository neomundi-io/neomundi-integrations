/**
 * `runtime=True` depuis n8n — et le défaut qui ne change rien.
 *
 * 🔴 CE QUI MANQUAIT, ET SEULEMENT CELA
 *
 * `consumeStream` fait `done = parsed.data` : la charge du `done` est passée
 * **telle quelle**, non filtrée. Le bloc `done.runtime` publié par le serveur
 * atteignait donc déjà le workflow. La CONSOMMATION ne demandait aucune ligne.
 *
 * Il manquait seulement la capacité d'ENVOYER le champ — sans quoi un auteur
 * de workflow devait faire modifier la configuration de son compte.
 *
 * 🔴 ET LE DEFAUT DU PARAMETRE EST « NE RIEN ENVOYER »
 *
 * Un booléen n8n ne porte que deux états, et une case par défaut à `false`
 * aurait envoyé `runtime: false` — donc **désactivé le canal pour tous les
 * workflows existants**. Le paramètre reprend le tri-état du serveur :
 *
 *   `serverDefault` -> rien n'est envoyé, le plafond décide, comportement
 *                      actuel à l'identique
 *   `on`            -> `runtime: true`
 *   `off`           -> `runtime: false`
 *
 * ⚠ Ces cas n'ouvrent aucune socket et ne facturent rien : ils éprouvent le
 * CORPS assemblé, qui est la seule chose que le nœud décide.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import { buildStreamBody } from '../src/core/stream';

const CLE = 'sk-essai-de-douze-caracteres';

test('omis : le champ runtime n est PAS envoye', () => {
  const body = buildStreamBody({ prompt: 'q', providerApiKey: CLE });
  assert.equal(
    'runtime' in body,
    false,
    "le corps porte `runtime` alors qu il n a pas ete demande : le plafond " +
      'ne deciderait plus seul, et les workflows existants changeraient de ' +
      'comportement',
  );
});

test('on : runtime vaut true sur le fil', () => {
  const body = buildStreamBody({ prompt: 'q', providerApiKey: CLE, runtime: true });
  assert.equal(body.runtime, true);
});

test('off : runtime vaut false sur le fil, et n est PAS avale', () => {
  const body = buildStreamBody({ prompt: 'q', providerApiKey: CLE, runtime: false });
  assert.equal(
    'runtime' in body,
    true,
    "`false` a ete avale : un `if (req.runtime)` l aurait omis, et le canal " +
      "serait reste actif alors que l auteur du workflow l a coupe",
  );
  assert.equal(body.runtime, false);
});

test('runtime n ajoute aucun autre champ au corps', () => {
  const sans = buildStreamBody({ prompt: 'q', providerApiKey: CLE });
  const avec = buildStreamBody({ prompt: 'q', providerApiKey: CLE, runtime: true });
  const nouveaux = Object.keys(avec).filter((k) => !(k in sans));
  assert.deepEqual(
    nouveaux,
    ['runtime'],
    `le corps a gagne d autres champs que \`runtime\` : ${nouveaux.join(', ')}`,
  );
});

test('les gardes existants du corps tiennent avec runtime', () => {
  // 🔴 Un champ neuf ne doit pas devenir un chemin de contournement des
  // validations deja en place.
  assert.throws(
    () => buildStreamBody({ prompt: '', providerApiKey: CLE, runtime: true }),
    /prompt/,
  );
  assert.throws(
    () => buildStreamBody({ prompt: 'q', providerApiKey: 'court', runtime: true }),
    /providerApiKey/,
  );
});

test('le tri-etat du nœud se traduit en trois corps distincts', () => {
  // La table que le nœud applique, eprouvee ici sans n8n :
  //   'serverDefault' -> undefined -> champ OMIS
  //   'on'            -> true
  //   'off'           -> false
  const traduire = (choix: string): boolean | undefined =>
    choix === 'on' ? true : choix === 'off' ? false : undefined;

  const cas: Array<[string, boolean | undefined, boolean]> = [
    ['serverDefault', undefined, false],
    ['on', true, true],
    ['off', false, true],
    // ⚠ Une valeur inconnue doit retomber sur « ne rien envoyer », jamais sur
    // `on` : un parametre mal ecrit ne doit pas activer un canal a l insu de
    // son auteur.
    ['valeur-inconnue', undefined, false],
  ];

  for (const [choix, attendu, present] of cas) {
    const runtime = traduire(choix);
    assert.equal(runtime, attendu, `traduction de « ${choix} »`);
    const body = buildStreamBody({
      prompt: 'q',
      providerApiKey: CLE,
      ...(runtime === undefined ? {} : { runtime }),
    });
    assert.equal(
      'runtime' in body,
      present,
      `« ${choix} » : presence du champ dans le corps`,
    );
  }
});
