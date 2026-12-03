/**
 * L'operation « Observe Governed Generation », eprouvee par son execution.
 *
 * 🔴 POURQUOI CE FICHIER EXISTE ALORS QUE LE DEPOT NE TESTAIT PAS LE NŒUD
 *
 * La convention de ce paquet est d eprouver le cœur pur et de garder le nœud
 * mince -- et elle est bonne. Mais cette operation a mis de la decision DANS
 * le nœud : l interrupteur a l arret, le refus d une condition hors domaine,
 * le refus d une cle absente, la forme de la restitution. Ces quatre
 * proprietes sont precisement celles que la mission demande de garantir, et
 * une propriete non eprouvee n est pas une garantie.
 *
 * 🔴 LA PLUS IMPORTANTE : AUCUN SOCKET TANT QUE L AUTEUR N A PAS ARME
 *
 * Le double de `fetch` ci-dessous COMPTE ses appels et JETTE si on l appelle,
 * et l essai a blanc exige que ce compte soit ZERO. Sans cela, « rien n est
 * facture » serait une phrase de commentaire, pas un fait.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { NeoMundi } from '../src/nodes/NeoMundi/NeoMundi.node';
import { NeoMundiApi } from '../src/credentials/NeoMundiApi.credentials';
import { STOP_WHEN_VALUES } from '../src/core/stream';

const CLE_FOURNISSEUR = 'sk-fixture-provider-key';

/**
 * Combien de fois le reseau a ete touche pendant un test.
 *
 * 🔴 ET IL EST REELLEMENT COMPTE, pas simplement declare.
 *
 * La premiere version de ce fichier portait ce compteur et l affirmait dans
 * son en-tete -- sans jamais l incrementer. L assertion `appelsReseau === 0`
 * etait donc vraie quoi qu il arrive : une garde qui ne garde rien, et le pire
 * des deux mondes, parce qu elle se LIT comme une preuve. `fetch` est
 * remplace ci-dessous pour que le compte soit un fait.
 */
let appelsReseau = 0;

const FETCH_REEL = globalThis.fetch;

/**
 * ⚠ Oui, `globalThis` -- dans un TEST. Le scanner de nœuds communautaires
 * l interdit dans la SOURCE, et `stream.ts` reference `fetch` nu pour cette
 * raison. Ici, c est le seul moyen d eprouver qu aucun socket n est ouvert.
 */
globalThis.fetch = (async (...args: unknown[]) => {
  appelsReseau += 1;
  throw new Error(
    'un test a touche le reseau : ' + String((args[0] as string) ?? '(sans url)'),
  );
}) as typeof fetch;

process.on('exit', () => {
  globalThis.fetch = FETCH_REEL;
});

function contexte(params: Record<string, unknown>, creds: Record<string, unknown> = {}) {
  appelsReseau = 0;
  return {
    getInputData: () => [{ json: {} }],
    continueOnFail: () => false,
    getNode: () => ({ name: 'NeoMundi' }),
    getCredentials: async () => ({
      apiKey: 'nm-fixture-key',
      baseUrl: 'https://api.example.test',
      ...creds,
    }),
    getNodeParameter: (nom: string, _i: number, defaut?: unknown) =>
      nom in params ? params[nom] : defaut,
  } as never;
}

const BASE = {
  operation: 'observeStream',
  streamPrompt: 'mesure ceci',
  runStream: false,
  stopWhen: 'never',
  signalOutput: 'summary',
  streamOptions: {},
};

async function lancer(params: Record<string, unknown>, creds?: Record<string, unknown>) {
  const sorties = await NeoMundi.prototype.execute.call(
    contexte({ ...BASE, ...params }, creds),
  );
  return sorties[0];
}

// ======================================================================
// L'interrupteur
// ======================================================================

test("🔴 l'interrupteur est a l'arret par defaut : aucun socket, rien de facture", async () => {
  const out = await lancer({});
  assert.equal(out.length, 1);
  assert.equal(out[0].json.status, 'refused');
  assert.equal(out[0].json.refusal, 'not_submitted_local_only');
  assert.match(String(out[0].json.detail), /NOTHING WAS BILLED/);
  // 🔴 LA PREUVE, et non la phrase : le reseau n'a pas ete touche.
  assert.equal(appelsReseau, 0);
});

test("l'essai a blanc rend ce qu'il AURAIT demande, bras experimental compris", async () => {
  const out = await lancer({
    stopWhen: 'freshness',
    streamOptions: {
      model: 'gpt-4o-mini',
      maxTokens: 400,
      measurementContextId: 'bras-b-20261203',
    },
  });
  const w = out[0].json.wouldRequest as Record<string, unknown>;
  assert.equal(w.stopWhen, 'freshness');
  assert.equal(w.model, 'gpt-4o-mini');
  assert.equal(w.maxTokens, 400);
  assert.deepEqual(w.metadata, { measurement_context_id: 'bras-b-20261203' });
  // 🔴 Le prompt est rendu par sa LONGUEUR, pas par son contenu : verifier un
  // cablage ne doit pas recopier le texte de l'auteur dans un journal.
  assert.equal(w.promptLength, 'mesure ceci'.length);
  assert.equal(w.prompt, undefined);
  assert.equal(appelsReseau, 0);
});

test("🔴 un champ laisse a zero est OMIS, et ne devient pas une valeur inventee", async () => {
  // Le serveur documente ses propres defauts. En inventer un ici ferait
  // divorcer ce nœud et le SDK sur ce qui a ete demande.
  const out = await lancer({
    streamOptions: { maxTokens: 0, temperature: 0, model: '', provider: '' },
  });
  const w = out[0].json.wouldRequest as Record<string, unknown>;
  for (const absent of ['maxTokens', 'temperature', 'model', 'provider', 'metadata']) {
    assert.ok(!(absent in w), `${absent} devrait etre absent`);
  }
});

// ======================================================================
// Les refus, et ce qu'ils ne font pas
// ======================================================================

test('🔴 une condition hors domaine est REFUSEE, jamais rabattue sur `never`', async () => {
  // La rabattre ferait lire le flux jusqu'au bout alors que l'auteur a demande
  // un arret : il croirait sa condition active et elle serait morte.
  const out = await lancer({ runStream: true, stopWhen: 'quand_ca_me_chante' });
  assert.equal(out[0].json.status, 'refused');
  assert.match(String(out[0].json.detail), /is not a stop condition/);
  assert.equal(appelsReseau, 0);
});

test('un prompt vide est refuse avant tout appel', async () => {
  const out = await lancer({ runStream: true, streamPrompt: '   ' });
  assert.equal(out[0].json.status, 'refused');
  assert.match(String(out[0].json.detail), /prompt is empty/);
  assert.equal(appelsReseau, 0);
});

test('🔴 une cle de fournisseur absente est refusee, et le refus la NOMME', async () => {
  const out = await lancer({ runStream: true });
  assert.equal(out[0].json.status, 'refused');
  assert.match(String(out[0].json.detail), /Provider API Key on the NeoMundi credential/);
  assert.equal(appelsReseau, 0);
});

test("🔴 aucun refus ne recopie la cle du fournisseur", async () => {
  // La famille de fuites la plus banale : une sortie qui recopie la requete.
  // Toute la sortie est balayee, pas seulement le champ `detail`.
  //
  // ⚠ ET CE QUI N EST PAS BALAYE ICI, A DESSEIN : le chemin qui ouvre
  // reellement le flux. La premiere version de ce test incluait le cas
  // « interrupteur arme, cle valide » -- et il a touche le VRAI reseau, parce
  // que le nœud ne porte aucune couture de transport (la meme convention que
  // `measureOne`, qui ne passe pas de `fetchImpl` a `submitObservation`). Ce
  // chemin est eprouve ou la couture existe : `stream.test.ts`, « une erreur
  // HTTP n echoue JAMAIS la cle du fournisseur ».
  for (const params of [
    {},
    { runStream: true, stopWhen: 'inconnu' },
    { runStream: true, streamPrompt: '' },
    { runStream: true },
  ]) {
    const creds =
      'runStream' in params && Object.keys(params).length === 1
        ? {} // le cas « cle absente » : rien a fuir, et le refus doit le dire
        : { providerApiKey: CLE_FOURNISSEUR };
    const out = await lancer(params, creds);
    const texte = JSON.stringify(out);
    assert.ok(!texte.includes(CLE_FOURNISSEUR), `fuite pour ${JSON.stringify(params)}`);
    assert.equal(out[0].json.status, 'refused', 'ce cas doit refuser, pas appeler');
  }
});

// ======================================================================
// La compatibilite de l'operation d'avant
// ======================================================================

test("🔴 `measure` reste le defaut : un workflow d'avant ne porte pas `operation`", async () => {
  // Un workflow enregistre avant cette version n'a aucun champ `operation`.
  // `getNodeParameter` rend donc le defaut, et son chemin doit etre celui
  // d'avant -- pas le nouveau.
  const neuf = new NeoMundi();
  const op = neuf.description.properties.find((p) => p.name === 'operation');
  assert.equal(op?.default, 'measure');
});

test("les champs du comptage de jetons ne s'affichent QUE sur `measure`", async () => {
  // Sinon l'interface proposerait un mode de comptage a une operation qui n'en
  // fait aucun.
  const neuf = new NeoMundi();
  for (const nom of ['mode', 'latencyMs', 'modelName', 'submit', 'additional']) {
    const champ = neuf.description.properties.find((p) => p.name === nom);
    assert.deepEqual(
      champ?.displayOptions?.show?.operation,
      ['measure'],
      `${nom} n'est pas cantonne a measure`,
    );
  }
  // 🔴 Et `declaredTokenCount` garde SA condition en plus de la nouvelle : la
  // remplacer l'aurait fait reapparaitre en mode `auto`.
  const dtc = neuf.description.properties.find((p) => p.name === 'declaredTokenCount');
  assert.deepEqual(dtc?.displayOptions?.show?.operation, ['measure']);
  assert.deepEqual(dtc?.displayOptions?.show?.mode, ['declared']);
});

// ======================================================================
// La derive que ce fichier existe pour attraper
// ======================================================================

test("🔴 toute condition offerte par l'interface est honorable par le code", async () => {
  // LA DERIVE REELLE, payee le 2026-12-03 : l'interface a offert `coverage`
  // avant que le type ne le porte. L'auteur l'aurait choisi dans une liste
  // deroulante et la lecture ne se serait jamais arretee, en silence.
  const neuf = new NeoMundi();
  const champ = neuf.description.properties.find((p) => p.name === 'stopWhen');
  const offertes = (champ?.options ?? []).map((o) => (o as { value: string }).value);
  assert.ok(offertes.length >= 2);
  for (const v of offertes) {
    assert.ok(
      (STOP_WHEN_VALUES as readonly string[]).includes(v),
      `l'interface offre "${v}", que le code ne sait pas honorer`,
    );
  }
  // ⚠ L'inverse n'est PAS exige : `decision` est porte par le code et
  // deliberement ABSENT de l'interface, parce qu'il vaut `ALLOW` sur toutes
  // les fenetres mesurees et qu'une condition posee sur lui ne se produirait
  // jamais. L'omission est documentee, pas accidentelle.
  assert.ok(!offertes.includes('decision'));
  assert.ok((STOP_WHEN_VALUES as readonly string[]).includes('decision'));
});

test('🔴 la cle du fournisseur est sur la CREDENTIAL, pas sur un parametre', async () => {
  // Un parametre de nœud est visible dans le workflow, exporte avec lui et
  // journalise avec ses executions. Une cle de fournisseur n'a rien a faire la.
  const cred = new NeoMundiApi();
  const champ = cred.properties.find((p) => p.name === 'providerApiKey');
  assert.ok(champ, 'le champ devrait exister sur la credential');
  assert.equal(champ?.typeOptions?.password, true);
  // Optionnel : une credential existante le voit vide et `measure` ne le lit
  // jamais, donc un workflow d'avant continue sans etre touche.
  assert.notEqual(champ?.required, true);

  const neuf = new NeoMundi();
  for (const p of neuf.description.properties) {
    assert.ok(
      !/providerApiKey|provider_api_key/i.test(p.name),
      `"${p.name}" exposerait une cle de fournisseur comme parametre de nœud`,
    );
  }
});

// ======================================================================
// La declaration de credential — le defaut que n8n reel a trouve
// ======================================================================

test("🔴 la PREMIERE entree de credential est applicable a CHAQUE operation", async () => {
  // 🔴 LE DEFAUT QUE CE TEST EXISTE POUR ATTRAPER, ET QUI A ETE LIVRE.
  //
  // La credential etait declaree avec `show: { submit: [true] }`. `submit`
  // appartient a l operation `measure` ; `observeStream` ne le porte pas. La
  // credential n etait donc jamais « affichee » pour elle, et n8n levait
  // `NodeOperationError: Credentials not found`. Les trois epreuves qui
  // ouvrent un flux ont echoue dans une instance REELLE le 2026-12-03 : la
  // capacite etait inutilisable telle que livree.
  //
  // 🔴 ET POURQUOI CE TEST PARLE DE LA **PREMIERE** ENTREE.
  //
  // La premiere version de ce test modelisait une semantique FAUSSE : elle
  // acceptait plusieurs entrees, une par condition. Lu dans la source de n8n
  // (`node-execution-context.js:222`, instance 1.x du conteneur de
  // qualification) :
  //
  //     nodeCredentialDescription =
  //       nodeType.description.credentials.find(c => c.name === type);
  //     if (!NodeHelpers.displayParameter(...)) throw 'Credentials not found';
  //
  // `.find()` rend la PREMIERE entree portant ce nom. Une seconde n est jamais
  // evaluee -- et le correctif a deux entrees a donc echoue exactement comme
  // l original. Un test qui valide une semantique inventee valide le mauvais
  // correctif, et c est ce qui s est passe.
  //
  // ⚠ Ce test interroge la DECLARATION, pas le comportement : les autres
  // tests doublent `getCredentials`, donc ils n atteignent jamais le
  // mecanisme que l hote exige.
  const neuf = new NeoMundi();
  const creds = neuf.description.credentials ?? [];
  assert.ok(creds.length > 0, 'le nœud declare au moins une credential');

  const op = neuf.description.properties.find((p) => p.name === 'operation');
  const operations = (op?.options ?? [])
    .map((o) => (o as { value: string }).value)
    .filter((v) => !v.startsWith('__'));
  assert.ok(operations.length >= 2, 'au moins deux operations sont offertes');

  // Les noms de credential declares, dans l ordre.
  const noms = [...new Set(creds.map((c) => c.name))];
  for (const nom of noms) {
    const premiere = creds.find((c) => c.name === nom);
    assert.ok(premiere, `une premiere entree existe pour ${nom}`);
    const show = premiere.displayOptions?.show as
      | Record<string, unknown[]>
      | undefined;
    // Aucune condition : applicable partout, rien a verifier.
    if (show === undefined) continue;

    for (const operation of operations) {
      // 🔴 `displayOptions.show` ET-e les parametres differents. Une entree
      // n est donc applicable a une operation que si CHAQUE parametre qu elle
      // nomme peut etre satisfait pour cette operation.
      for (const [param, valeurs] of Object.entries(show)) {
        if (param === 'operation') {
          assert.ok(
            valeurs.includes(operation),
            `la premiere entree de "${nom}" nomme operation=${JSON.stringify(valeurs)} ` +
              `et exclut donc "${operation}" : getCredentials echouerait avec ` +
              '« Credentials not found »',
          );
          continue;
        }
        // Tout AUTRE parametre est un piege : il appartient a une operation
        // particuliere, et l entree devient inapplicable aux autres. C est
        // exactement le defaut d origine (`submit`).
        assert.fail(
          `la premiere entree de "${nom}" est conditionnee par "${param}", ` +
            'qui n existe pas sur toutes les operations. n8n n evalue que la ' +
            'PREMIERE entree, et `show` ET-e les parametres : cette ' +
            'declaration rend la credential introuvable pour au moins une ' +
            'operation.',
        );
      }
    }
  }
});
