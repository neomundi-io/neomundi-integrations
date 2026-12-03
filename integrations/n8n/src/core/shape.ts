/**
 * Les gardes de lecture, partages par les deux surfaces du serveur.
 *
 * 🔴 POURQUOI UN FICHIER POUR TROIS FONCTIONS
 *
 * `submit.ts` lit la reponse de `POST /v1/govern` ; `stream.ts` lit
 * l evenement `governance_signal` de `POST /v1/govern/stream`. Les deux
 * doivent refuser exactement de la meme facon -- sinon le meme defaut de
 * contenu produirait deux resultats differents selon la route, et c est la
 * famille de defauts que ce depot a payee le plus cher.
 *
 * ⚠ ET CE QUI N EST PAS PARTAGE, A DESSEIN : la CARTE des champs.
 *
 * Le serveur publie deux dispositions differentes, et c est un fait, pas une
 * maladresse :
 *
 *   `POST /v1/govern`          `measurement.status`, `quality.stability_score`,
 *                              `measured_signals` au premier niveau
 *   `governance_signal`        `measurement.status`, `measurement.stability_score`,
 *                              `measurement.signals_available`
 *
 * Un mappeur unique devrait donc deviner laquelle il lit. Chaque module garde
 * le sien, et declare la disposition qu il lit -- une duplication de trois
 * lignes vaut mieux qu une devinette.
 */

/**
 * Une liste de chaines, ou `null`. Jamais une liste partiellement convertie.
 *
 * 🔴 Nettoyer en silence publierait, sous le meme nom, une liste qui n est pas
 * celle que l API a servie.
 */
export function asStringArray(value: unknown): readonly string[] | null {
  if (!Array.isArray(value)) return null;
  return value.every((v) => typeof v === 'string') ? (value as string[]) : null;
}

/** Un objet simple, ou `null`. Un tableau n en est pas un. */
export function asRecord(value: unknown): Readonly<Record<string, unknown>> | null {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return null;
  return value as Record<string, unknown>;
}

/**
 * Un nombre fini, ou `null`.
 *
 * 🔴 Le garde qui gagne son salaire : l API publie `null` pour un agregat
 * retenu, et toute conversion lache de JavaScript en fait `0` -- la valeur la
 * plus FAVORABLE de l echelle. Une panne d evaluateur ne doit pas se lire
 * comme une qualite mesuree au pire.
 */
export function asNumberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

/** Une chaine non vide, ou `null`. */
export function asStringOrNull(value: unknown): string | null {
  return typeof value === 'string' && value !== '' ? value : null;
}

/** Un entier positif ou nul, ou `null`. */
export function asIntOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0
    ? value
    : null;
}
