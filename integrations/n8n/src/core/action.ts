/**
 * `RUNTIME-EXT-51` — la trace de l'ACTION du consommateur, et ce qui l'atteste.
 *
 * ## 🔴 Le problème, et pourquoi un contrat SÉPARÉ
 *
 * `neomundi.consumer.decision/1.0` est produit par `consumeStream` : il est
 * complet quand le flux se ferme, et notre code le remplit entièrement. Une
 * ACTION, elle :
 *
 *   - est produite par le **workflow**, pas par le lecteur de flux ;
 *   - survient **après** la fermeture du flux ;
 *   - est **déclarative** jusqu'à preuve du contraire.
 *
 * Trois propriétés différentes, donc un contrat différent. Les mélanger aurait
 * mis, dans un enregistrement que notre code produit, un champ que seul
 * l'auteur peut remplir — et un champ vide s'y lirait comme « rien ne s'est
 * passé », exactement l'ambiguïté que ce chantier a déjà fermée deux fois
 * (`done.runtime.silence_means`, puis `decision.outcome`).
 *
 * ## 🔴 CE QUE CE MODULE REFUSE DE CROIRE
 *
 * > **Une action déclarée n'est pas une action exécutée.**
 *
 * `recordAction` ne prend pas un statut sur parole. Un appelant qui prétend
 * `executed` **sans attestation** obtient `attempted`, et le relevé dit
 * pourquoi. C'est le seul garde qui compte : sans lui, « exécuté » ne
 * vaudrait pas plus que « je le dis ».
 *
 * ## 🟢 CE QUI ATTESTE, ET POURQUOI C'EST INDÉPENDANT DU WORKFLOW
 *
 * Une attestation est un **identifiant d'observation NeoMundi**
 * (`request_id`), persisté par le serveur dans `governance_logs` et relisible.
 * L'existence et le contenu de cette observation sont le registre de NeoMundi,
 * **pas** la déclaration de l'auteur : c'est ce qui rend l'action observable
 * autrement que sur parole.
 *
 * ⚠ Trois voies ont été écartées, et elles sont nommées pour qu'on ne les
 * reprenne pas :
 *
 *   - `request.metadata` — accepté par l'API, documenté « forwarded for
 *     tracing », et **jamais lu** côté serveur. Un lien de parenté y serait
 *     silencieusement perdu.
 *   - `measurement_context_id` — c'est la **portée d'isolation des indicateurs
 *     temporels** (`delta_g`, `esi_q`). Le détourner en clef de jointure
 *     changerait ce qui est mesuré.
 *   - la parole du workflow seule — c'est précisément ce que `attested`
 *     existe pour ne pas accepter.
 *
 * ## ⚠ CE QUE CE MODULE NE FAIT PAS, ET NE DOIT PAS FAIRE
 *
 * Il ne mesure **aucune** efficacité et ne calcule **aucun** effet. Il
 * conserve des **identifiants** et des **instants**, jamais des valeurs
 * comparées : une qualification future joindra sur ces identifiants sans que
 * rien n'ait à être rebâti. Construire ici un moteur causal reviendrait à
 * décider d'avance de ce que la mesure dira.
 */

import { DECISION_CONTRACT } from './stream';
import type { ConsumerDecision } from './stream';

/**
 * Le contrat de l'enregistrement d'action, versionné à part des deux autres.
 *
 * 🔴 Trois axes, trois versions : `neomundi.govern.signal/1.0` (ce que le
 * serveur émet), `neomundi.consumer.decision/1.0` (ce que le consommateur a
 * décidé), et celui-ci (ce que le consommateur a fait). Les confondre
 * rendrait impossible de faire évoluer l'un sans casser les lecteurs des
 * autres.
 */
export const ACTION_CONTRACT = 'neomundi.consumer.action/1.0' as const;

/**
 * Le domaine FERMÉ des états d'une action.
 *
 * 🔴 Cinq états, parce qu'il y a cinq situations réellement distinctes — et
 * surtout parce que `attempted` et `executed` ne doivent jamais se confondre.
 */
export const ACTION_REQUESTED = 'requested' as const;
export const ACTION_ATTEMPTED = 'attempted' as const;
export const ACTION_EXECUTED = 'executed' as const;
export const ACTION_REFUSED = 'refused' as const;
export const ACTION_FAILED = 'failed' as const;

export type ActionStatus =
  | typeof ACTION_REQUESTED
  | typeof ACTION_ATTEMPTED
  | typeof ACTION_EXECUTED
  | typeof ACTION_REFUSED
  | typeof ACTION_FAILED;

export const ACTION_STATUSES: readonly ActionStatus[] = [
  ACTION_REQUESTED,
  ACTION_ATTEMPTED,
  ACTION_EXECUTED,
  ACTION_REFUSED,
  ACTION_FAILED,
];

/** Pourquoi une jointure est refusée. Domaine fermé, et chaque nom est lu. */
export type JoinRefusal =
  | 'no_decision'
  | 'decision_contract_unknown'
  | 'decision_not_satisfied'
  | 'decision_has_no_join_key';

/**
 * Le bras expérimental, déclaré et jamais inféré.
 *
 * 🔴 `unassigned` est le défaut, et ce n'est pas un trou : un bras inféré
 * serait un bras choisi après coup. Une future qualification exige des bras
 * déclarés AVANT, et ce champ existe pour qu'elle n'ait rien à rebâtir.
 */
export type ExperimentalArm = 'control' | 'experimental' | 'unassigned';

/** Ce que l'appelant déclare. Rien ici n'est cru sans contrôle. */
export interface ActionClaim {
  /** Ce que le workflow a fait, dans ses mots. Libre, et jamais interprété. */
  readonly kind: string;
  /** Le statut que l'appelant PRÉTEND. Il peut être dégradé. */
  readonly status: ActionStatus;
  /**
   * L'identifiant d'observation NeoMundi qui atteste l'exécution, s'il existe.
   *
   * 🟢 C'est la seule preuve admise, parce qu'elle est relisible dans le
   * registre du serveur et non dans la parole du workflow.
   */
  readonly attestedByRequestId?: string | null;
  /** L'instant de l'exécution, tel que l'appelant l'a observé. */
  readonly executedAt?: string | null;
  /** Le détail d'un refus ou d'un échec, dans les mots de la cible. */
  readonly detail?: string | null;
  /** Les identifiants d'observation d'AVANT et d'APRÈS, pour plus tard. */
  readonly observedBeforeRequestId?: string | null;
  readonly observedAfterRequestId?: string | null;
  /** La fenêtre d'observation déclarée, en millisecondes. */
  readonly observationWindowMs?: number | null;
  /** Le bras, déclaré. Jamais inféré. */
  readonly arm?: ExperimentalArm;
  /** Ce qui rend l'avant et l'après comparables, déclaré par l'auteur. */
  readonly comparability?: readonly string[] | null;
}

/** L'enregistrement produit. Il ne contient que ce qui a été contrôlé. */
export interface ConsumerAction {
  readonly actionContract: typeof ACTION_CONTRACT;
  /** Ce que le workflow dit avoir fait. */
  readonly kind: string;
  /** Le statut RETENU, qui peut différer de celui prétendu. */
  readonly status: ActionStatus;
  /** Le statut prétendu, conservé quand il a été dégradé. Sinon `null`. */
  readonly claimedStatus: ActionStatus | null;
  /** Pourquoi le statut a été dégradé, en une phrase. Sinon `null`. */
  readonly downgradedBecause: string | null;
  /** L'action est-elle attestée par une observation relisible ? */
  readonly attested: boolean;
  readonly attestedByRequestId: string | null;
  /** La jointure à la décision d'origine. */
  readonly join: {
    readonly valid: boolean;
    readonly refusedBecause: JoinRefusal | null;
    readonly decisionContract: string | null;
    readonly decisionOutcome: string | null;
    readonly signalSequence: number | null;
    readonly signalRequestId: string | null;
  };
  readonly executedAt: string | null;
  readonly detail: string | null;
  /** 🔴 Des IDENTIFIANTS, jamais des valeurs : voir le préambule. */
  readonly observation: {
    readonly beforeRequestId: string | null;
    readonly afterRequestId: string | null;
    readonly windowMs: number | null;
    readonly arm: ExperimentalArm;
    readonly comparability: readonly string[] | null;
    /** Y a-t-il de quoi tenter une comparaison plus tard ? */
    readonly sufficientForComparison: boolean;
    readonly whatIsMissing: readonly string[];
  };
  /** 🔴 TOUJOURS `null`, et le type l'interdit autrement. */
  readonly effectMeasured: null;
  readonly effectMeasuredMeans: string;
}

const PHRASE_SANS_EFFET =
  'aucune efficacite ne est mesuree par cet enregistrement. Il dit ce qui a ' +
  'ete FAIT, jamais ce que cela a PRODUIT. Une variation mesuree ne serait ' +
  'pas davantage une relation causale.';

/**
 * Valider la jointure d'une action à sa décision d'origine.
 *
 * 🔴 Une action ne se rattache qu'à une décision **satisfaite**. Agir sur une
 * politique non satisfaite, ou sur aucune politique, serait agir sans raison
 * declaree -- et l'enregistrement le dirait faux.
 */
export function validateJoin(
  decision: ConsumerDecision | null | undefined,
): { valid: boolean; refusedBecause: JoinRefusal | null } {
  if (!decision) return { valid: false, refusedBecause: 'no_decision' };
  if (decision.decisionContract !== DECISION_CONTRACT) {
    return { valid: false, refusedBecause: 'decision_contract_unknown' };
  }
  if (decision.outcome !== 'satisfied') {
    return { valid: false, refusedBecause: 'decision_not_satisfied' };
  }
  // ⚠ Une decision satisfaite SANS clef de jointure serait une trace
  // orpheline : rien ne la relierait a l observation persistee.
  if (
    !decision.satisfiedBy ||
    (decision.satisfiedBy.sequence === null &&
      decision.satisfiedBy.requestId === null)
  ) {
    return { valid: false, refusedBecause: 'decision_has_no_join_key' };
  }
  return { valid: true, refusedBecause: null };
}

/**
 * Construire l'enregistrement d'action, en contrôlant ce qui est déclaré.
 *
 * 🟢 Aucun moteur de décision ici non plus : la décision appartient à
 * `satisfiesStop`, la trace de décision à `recordDecision`, et ce module ne
 * fait que consigner ce que le workflow a fait ensuite — en refusant de croire
 * ce qui n'est pas attesté.
 */
export function recordAction(
  decision: ConsumerDecision | null | undefined,
  claim: ActionClaim,
): ConsumerAction {
  const join = validateJoin(decision);
  const attestation = (claim.attestedByRequestId ?? '').trim();
  const attested = attestation.length > 0;

  // 🔴 LE GARDE QUI COMPTE : `executed` sans attestation devient `attempted`.
  //
  // Et il s applique AUSSI quand la jointure est refusee : une action
  // rattachee a rien ne peut pas etre tenue pour executee, meme attestee,
  // parce qu on ne saurait pas de quelle decision elle decoule.
  let status: ActionStatus = claim.status;
  let claimedStatus: ActionStatus | null = null;
  let downgradedBecause: string | null = null;

  if (claim.status === ACTION_EXECUTED && !attested) {
    status = ACTION_ATTEMPTED;
    claimedStatus = ACTION_EXECUTED;
    downgradedBecause =
      'statut « executed » declare SANS attestation : aucun identifiant ' +
      'd observation NeoMundi relisible n a ete fourni. Une action declaree ' +
      'n est pas une action executee.';
  } else if (claim.status === ACTION_EXECUTED && !join.valid) {
    status = ACTION_ATTEMPTED;
    claimedStatus = ACTION_EXECUTED;
    downgradedBecause =
      'statut « executed » declare mais la jointure a la decision est ' +
      `refusee (${join.refusedBecause}) : on ne saurait pas de quelle ` +
      'decision cette action decoule.';
  }

  // ------------------------------------------- de quoi comparer, plus tard
  const manque: string[] = [];
  if (!(claim.observedBeforeRequestId ?? '').trim()) manque.push('observedBeforeRequestId');
  if (!(claim.observedAfterRequestId ?? '').trim()) manque.push('observedAfterRequestId');
  if (typeof claim.observationWindowMs !== 'number' || !(claim.observationWindowMs > 0)) {
    manque.push('observationWindowMs');
  }
  if ((claim.arm ?? 'unassigned') === 'unassigned') manque.push('arm');
  if (!claim.comparability || claim.comparability.length === 0) manque.push('comparability');
  // 🔴 Et une comparaison n a de sens que sur une action REELLEMENT executee.
  if (status !== ACTION_EXECUTED) manque.push('status=executed');

  return {
    actionContract: ACTION_CONTRACT,
    kind: claim.kind,
    status,
    claimedStatus,
    downgradedBecause,
    attested,
    attestedByRequestId: attested ? attestation : null,
    join: {
      valid: join.valid,
      refusedBecause: join.refusedBecause,
      decisionContract: decision?.decisionContract ?? null,
      decisionOutcome: decision?.outcome ?? null,
      signalSequence: decision?.satisfiedBy?.sequence ?? null,
      signalRequestId: decision?.satisfiedBy?.requestId ?? null,
    },
    executedAt: (claim.executedAt ?? '').trim() || null,
    detail: (claim.detail ?? '').trim() || null,
    observation: {
      beforeRequestId: (claim.observedBeforeRequestId ?? '').trim() || null,
      afterRequestId: (claim.observedAfterRequestId ?? '').trim() || null,
      windowMs:
        typeof claim.observationWindowMs === 'number' && claim.observationWindowMs > 0
          ? claim.observationWindowMs
          : null,
      arm: claim.arm ?? 'unassigned',
      comparability:
        claim.comparability && claim.comparability.length > 0 ? claim.comparability : null,
      sufficientForComparison: manque.length === 0,
      whatIsMissing: manque,
    },
    effectMeasured: null,
    effectMeasuredMeans: PHRASE_SANS_EFFET,
  };
}
