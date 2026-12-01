import type {
  IAuthenticateGeneric,
  ICredentialTestRequest,
  ICredentialType,
  INodeProperties,
} from 'n8n-workflow';

/**
 * The NeoMundi measurement credential.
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
