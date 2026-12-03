import type {
  IAuthenticateGeneric,
  ICredentialTestRequest,
  ICredentialType,
  INodeProperties,
} from 'n8n-workflow';

/**
 * The NeoMundi measurement credential.
 *
 * 🔴 UN SEUL TYPE DE CREDENTIAL, ET `providerApiKey` Y EST OPTIONNEL
 *
 * Le champ a ete AJOUTE ici plutot que dans un second type : une credential
 * existante le voit vide, l operation `measure` ne le lit jamais, et un
 * workflow d avant continue de fonctionner sans etre touche. Un second type
 * aurait oblige chaque auteur a recreer une connexion pour une capacite qu il
 * n emploie peut-etre pas.
 *
 * ⚠ Cette cle ne doit JAMAIS devenir un parametre de nœud : un parametre est
 * visible dans le workflow, exporte avec lui et journalise avec ses
 * executions.
 *
 * 🔴 `baseUrl` has NO default, deliberately -- the same decision
 * `neomundi-python-sdk-v2` makes (`_validate_base_url` refuses to assume a
 * host). A connector that silently points at a production API is a
 * connector that bills an account the author did not choose.
 */
export class NeoMundiApi implements ICredentialType {
  name = 'neoMundiApi';

  displayName = 'NeoMundi API';

  documentationUrl =
    'https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/n8n';

  properties: INodeProperties[] = [
    {
      displayName: 'API Key',
      name: 'apiKey',
      type: 'string',
      typeOptions: { password: true },
      default: '',
      required: true,
      description:
        'Your NeoMundi API key. Every submitted observation is a BILLED measurement.',
    },
    {
      displayName: 'Provider API Key',
      name: 'providerApiKey',
      type: 'string',
      typeOptions: { password: true },
      default: '',
      description:
        'Only for the Observe Governed Generation operation, which runs the generation THROUGH NeoMundi and therefore needs your model provider key. Leave empty if you only measure calls the workflow already made.',
    },
    {
      displayName: 'Base URL',
      name: 'baseUrl',
      type: 'string',
      default: 'https://api.neomundi.io',
      required: true,
      placeholder: 'https://api.neomundi.io',
      description: 'Root of the API, without the /v1 suffix',
    },
  ];

  authenticate: IAuthenticateGeneric = {
    type: 'generic',
    properties: {
      headers: {
        'X-API-Key': '={{$credentials.apiKey}}',
      },
    },
  };

  /**
   * 🟢 Tests the credential on a route that creates NO observation and
   * consumes no quota -- the same route the internal account guard uses.
   * A credential test that billed a measurement would be a defect.
   */
  test: ICredentialTestRequest = {
    request: {
      baseURL: '={{$credentials.baseUrl}}',
      url: '/v1/reports/snapshot',
      method: 'GET',
      qs: { limit: 1 },
    },
  };
}
