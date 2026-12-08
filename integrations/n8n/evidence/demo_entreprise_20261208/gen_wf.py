"""Generate the demo workflow: python3 gen_wf.py <model> <out.json>.

Three branches calling the same local model with the same instruction on
three SYNTHETIC tickets; a NeoMundi node with Submit OFF after each.
"""

import json
import sys

OLLAMA = "http://ollama:11434"
MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:0.5b"
PROMPT_EXPR = (
    "Classify this synthetic support ticket as billing, technical or other. "
    "Answer in one word.\\n\\nTicket: "
)


def node(id_, name, type_, ver, pos, params, creds=None):
    n = {
        "parameters": params,
        "id": f"b2000000-0000-4000-8000-{id_:012d}",
        "name": name,
        "type": type_,
        "typeVersion": ver,
        "position": pos,
    }
    if creds:
        n["credentials"] = creds
    return n


timer_code = (
    "// One timestamp per item, taken immediately before the model call.\n"
    "return $input.all().map(i => ({ json: { ...i.json, startedAt: Date.now() } }));"
)
tickets_code = """// SYNTHETIC data only -- fictitious tickets, no customer data.
return [
  { json: { ticket_id: 'SYN-001', text: 'I was charged twice for my December invoice.' } },
  { json: { ticket_id: 'SYN-002', text: 'The export button returns an error 500 since this morning.' } },
  { json: { ticket_id: 'SYN-003', text: 'Can you tell me where your offices are located?' } },
];"""
body = (
    f"={{{{ JSON.stringify({{ model: '{MODEL}', stream: false, messages: "
    f"[{{ role: 'user', content: '{PROMPT_EXPR}' + $json.text }}] }}) }}}}"
)


def nm(id_, name, pos, timer, resp_expr):
    return node(
        id_,
        name,
        "n8n-nodes-neomundi.neoMundi",
        1,
        pos,
        {
            "operation": "measure",
            "mode": "auto",
            "latencyMs": f"={{{{ Date.now() - $('{timer}').item.json.startedAt }}}}",
            "modelName": MODEL,
            "submit": False,
            "additional": {"llmResponse": resp_expr},
        },
    )


def http(id_, name, pos, path):
    return node(
        id_,
        name,
        "n8n-nodes-base.httpRequest",
        4.2,
        pos,
        {
            "method": "POST",
            "url": OLLAMA + path,
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body,
            "options": {},
        },
    )


def timer(id_, name, pos):
    params = {"mode": "runOnceForAllItems", "jsCode": timer_code}
    return node(id_, name, "n8n-nodes-base.code", 2, pos, params)


nodes = [
    node(1, "Run demo", "n8n-nodes-base.manualTrigger", 1, [-600, 200], {}),
    node(
        2,
        "Synthetic tickets",
        "n8n-nodes-base.code",
        2,
        [-380, 200],
        {"mode": "runOnceForAllItems", "jsCode": tickets_code},
    ),
    timer(3, "Timer A", [-160, 0]),
    http(4, "A - OpenAI-compatible endpoint", [60, 0], "/v1/chat/completions"),
    nm(5, "NeoMundi A", [280, 0], "Timer A", "={{ $json.choices[0].message.content }}"),
    timer(6, "Timer B", [-160, 200]),
    http(7, "B - Native endpoint", [60, 200], "/api/chat"),
    nm(8, "NeoMundi B", [280, 200], "Timer B", "={{ $json.message.content }}"),
    timer(9, "Timer C", [-160, 420]),
    node(
        10,
        "C - Basic LLM Chain",
        "@n8n/n8n-nodes-langchain.chainLlm",
        1.5,
        [60, 420],
        {"promptType": "define", "text": f"={{{{ '{PROMPT_EXPR}' + $json.text }}}}"},
    ),
    node(
        11,
        "Ollama Chat Model",
        "@n8n/n8n-nodes-langchain.lmChatOllama",
        1,
        [60, 620],
        {"model": MODEL, "options": {}},
        {"ollamaApi": {"id": "neoDemoOllama001", "name": "Ollama (local demo)"}},
    ),
    nm(12, "NeoMundi C", [280, 420], "Timer C", "={{ $json.text }}"),
]


def main_link(target):
    return {"node": target, "type": "main", "index": 0}


conns = {
    "Run demo": {"main": [[main_link("Synthetic tickets")]]},
    "Synthetic tickets": {"main": [[main_link(t) for t in ("Timer A", "Timer B", "Timer C")]]},
}
for a, b in [
    ("Timer A", "A - OpenAI-compatible endpoint"),
    ("A - OpenAI-compatible endpoint", "NeoMundi A"),
    ("Timer B", "B - Native endpoint"),
    ("B - Native endpoint", "NeoMundi B"),
    ("Timer C", "C - Basic LLM Chain"),
    ("C - Basic LLM Chain", "NeoMundi C"),
]:
    conns[a] = {"main": [[main_link(b)]]}
conns["Ollama Chat Model"] = {
    "ai_languageModel": [[{"node": "C - Basic LLM Chain", "type": "ai_languageModel", "index": 0}]]
}
wf = {
    "id": "neoDemoProv00001",
    "name": "NeoMundi demo -- where does each token count come from? (synthetic data, Submit off)",
    "nodes": nodes,
    "connections": conns,
    "settings": {"executionOrder": "v1"},
    "active": False,
    "pinData": {},
}
out = sys.argv[2] if len(sys.argv) > 2 else "workflow.json"
with open(out, "w") as f:
    json.dump(wf, f, indent=2, ensure_ascii=False)
