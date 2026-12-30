# Provenance of the Wazuh references and of the laboratory alerts

Classification: **PUBLIC**. Nothing here is a credential, a customer record or
a network map.

🔴 **Read this before quoting any Wazuh fact from this integration.** Every
statement below was read from the source named beside it, on the date named
beside it, and nothing was taken from memory.

---

## 1. Versions, read from upstream

| fact | value | source, read 2026-12-30 |
|---|---|---|
| latest release | `v5.0.0`, published 2026-12-15 | `GET api.github.com/repos/wazuh/wazuh/releases/latest` |
| latest 4.x tag | `v4.14.12` | `GET api.github.com/repos/wazuh/wazuh/tags` |
| **version targeted here** | **4.14.12** | chosen deliberately, see §3 |
| 4.14 documentation | published and current | `documentation.wazuh.com/4.14/…` returned 200 |

## 2. Licence — and it changed in 5.0

| line | licence | read from |
|---|---|---|
| **4.14.12** | **GNU GPL version 2**, single licence | `raw.githubusercontent.com/wazuh/wazuh/v4.14.12/LICENSE` |
| **5.0 / `main`** | **split**: the engine under `src/engine/` is **AGPL-3.0-or-later**; five shared-module trees are dual `GPL-2.0-only OR AGPL-3.0-or-later` | `raw.githubusercontent.com/wazuh/wazuh/main/LICENSE` |

⚠ GitHub's licence API reports `NOASSERTION` for the repository, because the
`LICENSE` file is no longer a single standard text. The split above was read
from the file itself, not inferred from the API.

🔴 **This is a material change for anyone planning a Wazuh 5 deployment**, and
it is the reason this connector reads *exported files* rather than linking to
anything Wazuh distributes — see `ARCHITECTURE_DECISION.md`.

## 3. Why 4.14.12 and not 5.0.0

* 5.0.0 was 15 days old on the day of this mission.
* Its engine moved to a new licence (§2) and a new analysis engine.
* The SILL record (§5) declares GPL v2, which is the 4.x licence.
* 4.14's documentation set is complete and published; `current` already
  redirects some 4.x pages.

**This is a scoping decision, not a judgement on 5.0.** `LIMITATIONS.md` §2
says what it costs: the alert document schema of 5.x was not read, so nothing
here is claimed about it.

## 4. Artefacts archived for this mission

Fetched 2026-12-30 from `raw.githubusercontent.com/wazuh/wazuh/v4.14.12/`,
SHA-256 of the bytes received:

| artefact | SHA-256 | what it establishes |
|---|---|---|
| `extensions/elasticsearch/7.x/wazuh-template.json` | `b2d182f49cc68957849e77fd2d79528fd2273ebaec1106c9661c9e320577a089` | the alert document's field names and types |
| `ruleset/rules/0095-sshd_rules.xml` | `4c360a2693ded4dc272ff91d83e411a674bb185b52b7b6b480f81afe71b3b430` | rules 5710, 5712, 5715, 5716, 5760 |
| `ruleset/rules/0015-ossec_rules.xml` | `e43f51934158abd1ed20fdbd9ae8d80d53f4e99ab302a33fd56f66da3757d84d` | rules 502, 503, 504 |
| `ruleset/rules/0085-pam_rules.xml` | `ca12ba9fd871f5596af0dbb33f2913e60b18e4dae745ff0ae8b77dee8bb1e730` | rules 5501, 5502, 5551 |

🔴 **None of these files is vendored into this repository.** They are
GPL-2.0; this library is Apache-2.0. They were read, and what was taken from
them is factual metadata — rule identifiers, levels, group names, MITRE
technique ids and the one-line rule descriptions that any real alert document
necessarily embeds.

## 5. The SILL record, read from the catalogue and not from the page

Wazuh is listed in France's *Socle Interministériel de Logiciels Libres*:
<https://code.gouv.fr/sill/detail?id=414>.

⚠ That page renders in JavaScript and returns no facts to a fetch. The values
below come from the catalogue's own JSON, `code.gouv.fr/sill/api/sill.json`,
read 2026-12-30 (672 entries, one match on `Wazuh`):

| field | value |
|---|---|
| `id` | 414 |
| `license` | GNU General Public License (version 2) |
| `referencedSinceTime` | 2023-08-14 |
| `updateTime` | **2023-09-08** |
| `isStillInObservation` | false |
| `hasExpertReferent` | **false** |
| `instances` | **empty** |
| declared users | **Institut Laue-Langevin: 1 user, 0 referents · CNRS: 1 user, 0 referents** |
| `categories`, `keywords` | empty |

### 🔴 What this record does and does not establish

**It establishes:** Wazuh is referenced in the SILL, has been since
2023-08-14, and the record declares GPL v2.

**It does not establish**, and nothing here should be read as claiming:

* a deployment in any given ministry — the record declares **two users**, both
  research organisations (ILL, CNRS), and **no instance**;
* an ANSSI qualification — the SILL is a recommendation catalogue, not a
  security qualification scheme;
* any partnership between Wazuh and NeoMundi — there is none, and none has
  been sought for this mission.

⚠ The record has not been updated since **2023-09-08**, which is three years
before this mission. Treat it as a dated reading.

## 6. Laboratory alert documents — field by field

The four fixtures under `tests/fixtures/` are **laboratory documents**. No
Wazuh manager produced them.

| field group | source |
|---|---|
| `rule.id`, `rule.level`, `rule.description`, `rule.groups`, `rule.mitre.*`, compliance arrays | copied from the ruleset files in §4, verbatim |
| document structure and field names | Wazuh's index template in §4 |
| `agent.*`, `manager.name`, `location`, `decoder.*`, `predecoder.*` | **laboratory-authored** |
| `timestamp`, `id` | **laboratory-authored** |
| `full_log`, `data.srcip`, `data.srcport`, `data.srcuser`, `data.dstuser` | **laboratory-authored**, using RFC 5737 documentation addresses (`203.0.113.0/24`, `192.0.2.0/24`) |

🔴 **No real address, host or account appears in any fixture.**

## 7. The model, and what it was asked

| fact | value | kind |
|---|---|---|
| provider | Ollama, local endpoint `127.0.0.1:11434` | declared |
| model requested | `llama3.2:3b` | declared |
| model served | recorded per execution, from the provider's own reply | **measured** |
| model digest | recorded per campaign run, from `GET /api/tags` | **measured** |
| sampling | `temperature` 0, `seed` 7, `num_predict` 400 | declared |

⚠ `llama3.2:3b` is a small local model chosen because it is free and already
present. It is **not** a recommendation for a SOC, and the campaign's findings
about it do not transfer to another model.
