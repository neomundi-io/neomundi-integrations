from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError


class NeoMundiProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        # The key is optional (free local mode). It is not checked against the
        # API here: the only authenticated route is a billed measurement, and
        # saving a credential must not cost anything. A wrong key surfaces on
        # the first submitted measurement as an HTTP 401, with the key scrubbed.
        key = str(credentials.get("api_key") or "")
        if key and key != key.strip():
            raise ToolProviderCredentialValidationError(
                "The API key has leading or trailing spaces."
            )
