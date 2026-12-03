/**
 * La DÉCLARATION du nœud, éprouvée sans charger le nœud.
 *
 * 🔴 LA LACUNE QUE CE MODULE COMBLE, ET CE QU'ELLE A COÛTÉ
 *
 * `node_stream.test.ts` porte un garde essentiel : la **première** entrée de
 * credential doit être applicable à **chaque** opération, parce que n8n fait
 * `.find()` dessus puis lève `Credentials not found` si elle n'est pas
 * « affichée » pour l'opération courante. Une opération absente de cette liste
 * est donc **inutilisable**.
 *
 * Mais ce garde importe le nœud, donc `n8n-workflow` — un import de **valeur**.
 * Sur un poste où l'installation de ce paquet pair est incomplète, il ne tourne
 * pas. En ajoutant l'opération `recordAction` j'ai oublié de la déclarer dans
 * la credential, et **seule la CI l'a vu** : trois travaux rouges sur trois
 * systèmes, pour un défaut qui tient en une ligne.
 *
 * 🟢 Celui-ci n'importe **rien** : il lit la SOURCE. La même propriété est donc
 * vérifiable là où le garde d'origine ne peut pas tourner, et le défaut se voit
 * avant la poussée.
 *
 * ⚠ Il ne REMPLACE pas le garde d'origine : lire une source n'est pas
 * instancier une classe. Les deux se doublent, et c'est voulu.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

// ⚠ `__dirname` et non `import.meta` : le paquet compile en **CommonJS**
// (`tsconfig.json`), et `import.meta` y est refuse par `tsc`. Resolu depuis le
// fichier compile plutot que depuis `process.cwd()`, pour que la suite tourne
// quel que soit le repertoire courant.
const SOURCE = readFileSync(
  join(__dirname, '..', '..', 'src', 'nodes', 'NeoMundi', 'NeoMundi.node.ts'),
  'utf8',
);

/** Les `value:` du bloc `options` de `operation`, dans l'ordre du fichier. */
function operationsDeclarees(): string[] {
  const i = SOURCE.indexOf("name: 'operation',");
  assert.ok(i > 0, "le parametre `operation` est introuvable dans la source");
  // On s'arrete au `default:` du parametre, qui clot son bloc d'options.
  const fin = SOURCE.indexOf("default: 'measure'", i);
  assert.ok(fin > i, "la fin du bloc `operation` est introuvable");
  const bloc = SOURCE.slice(i, fin);
  return [...bloc.matchAll(/value: '([a-zA-Z]+)'/g)].map((m) => m[1]);
}

/** Les operations nommees par la PREMIERE entree de credential. */
function operationsDeLaCredential(): string[] {
  const i = SOURCE.indexOf('credentials: [');
  assert.ok(i > 0, 'le bloc `credentials` est introuvable');
  const fin = SOURCE.indexOf('properties: [', i);
  assert.ok(fin > i, 'la fin du bloc `credentials` est introuvable');
  const bloc = SOURCE.slice(i, fin);
  const m = /show: \{ operation: \[([^\]]*)\] \}/.exec(bloc);
  assert.ok(m, "la premiere entree de credential ne nomme aucune operation");
  return [...m[1].matchAll(/'([a-zA-Z]+)'/g)].map((x) => x[1]);
}

test('🔴 CHAQUE operation declaree est nommee par la PREMIERE credential', () => {
  const ops = operationsDeclarees();
  const creds = operationsDeLaCredential();
  assert.ok(ops.length >= 3, `seulement ${ops.length} operation(s) lue(s) : la lecture est cassee`);

  const oubliees = ops.filter((o) => !creds.includes(o));
  assert.deepEqual(
    oubliees,
    [],
    `operation(s) absente(s) de la credential : ${oubliees.join(', ')} -- ` +
      "n8n ferait `.find()` sur la premiere entree, `displayParameter` serait " +
      'faux, et il leverait `Credentials not found`. Ces operations seraient ' +
      'INUTILISABLES, exactement comme `observeStream` l a ete.',
  );
});

test('la credential ne nomme AUCUNE operation qui n existe pas', () => {
  // 🔴 L'inverse compte aussi : un nom mort dans la credential survivrait au
  // retrait d'une operation et masquerait la prochaine faute de frappe.
  const ops = operationsDeclarees();
  const creds = operationsDeLaCredential();
  const fantomes = creds.filter((c) => !ops.includes(c));
  assert.deepEqual(fantomes, [], `nom(s) mort(s) dans la credential : ${fantomes.join(', ')}`);
});

test('CONTRE-EPREUVE — la lecture de la source MORD vraiment', () => {
  // 🔴 Sans ceci, les deux cas passeraient meme si les deux lectures rendaient
  // des listes vides. On verifie que ce qu'on lit est bien ce qu'on croit.
  const ops = operationsDeclarees();
  for (const attendu of ['measure', 'observeStream', 'recordAction']) {
    assert.ok(ops.includes(attendu), `« ${attendu} » n est pas lu parmi les operations`);
  }
  assert.ok(
    operationsDeLaCredential().includes('measure'),
    "« measure » n est pas lu parmi les operations de la credential",
  );
});

test('le defaut de `operation` reste `measure` -- la retrocompatibilite', () => {
  // ⚠ Un workflow existant ne porte aucun champ `operation` : `getNodeParameter`
  // rend le defaut. Le changer changerait le comportement de tous les
  // workflows livres, en silence.
  assert.match(SOURCE, /default: 'measure',/);
});
