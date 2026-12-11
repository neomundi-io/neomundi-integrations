# Privacy policy — NeoMundi plugin for Dify

**What the plugin sends, and to whom.** When a NeoMundi API key is configured and
*Submit* is on, each tool call sends one HTTPS request to `api.neomundi.io`
(NeoMundi, operated from Switzerland) containing:

- the model answer and, if you map it, the prompt of the LLM call you measure;
- the model name, total token count and latency you map;
- the integration name (`dify-neomundi`).

Your API key travels in the `X-API-Key` header and is never logged or returned by
the plugin. No other destination is contacted.

**What it does not send.** Without an API key, or with *Submit* off, or for a run
outside the sample rate, the plugin sends nothing: it prepares the measurement
locally and returns it to your workflow. It reads no files, no environment and no
other Dify data than the parameters you map.

**What it stores.** The plugin itself stores nothing. NeoMundi stores each
submitted observation to produce a signed, verifiable measurement; retention and
deletion follow NeoMundi's privacy policy: <https://neomundi.io/privacy-policy/>.
Do not map personal or confidential data into the prompt or answer fields unless
your agreement with NeoMundi covers it.

**Contact.** contact@neomundi.org
