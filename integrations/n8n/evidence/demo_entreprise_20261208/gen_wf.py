import json, sys
OLLAMA = "http://ollama:11434"
MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:0.5b"
PROMPT_EXPR = "Classify this synthetic support ticket as billing, technical or other. Answer in one word.\\n\\nTicket: "
def node(id_, name, type_, ver, pos, params, creds=None):
    n = {"parameters": params, "id": f"b2000000-0000-4000-8000-{id_:012d}", "name": name,
         "type": type_, "typeVersion": ver, "position": pos}
    if creds: n["credentials"] = creds
    return n
timer_code = "// One timestamp per item, taken immediately before the model call.\nreturn $input.all().map(i => ({ json: { ...i.json, startedAt: Date.now() } }));"
tickets_code = """// SYNTHETIC data only -- fictitious tickets, no customer data.
return [
  { json: { ticket_id: 'SYN-001', text: 'I was charged twice for my December invoice.' } },
  { json: { ticket_id: 'SYN-002', text: 'The export button returns an error 500 since this morning.' } },
  { json: { ticket_id: 'SYN-003', text: 'Can you tell me where your offices are located?' } },
];"""
body_oa = "={{ JSON.stringify({ model: '%s', stream: false, messages: [{ role: 'user', content: '%s' + $json.text }] }) }}" % (MODEL, PROMPT_EXPR)
body_native = "={{ JSON.stringify({ model: '%s', stream: false, messages: [{ role: 'user', content: '%s' + $json.text }] }) }}" % (MODEL, PROMPT_EXPR)
def nm(id_, name, pos, timer, resp_expr):
    return node(id_, name, "n8n-nodes-neomundi.neoMundi", 1, pos, {
        "operation": "measure", "mode": "auto",
        "latencyMs": "={{ Date.now() - $('%s').item.json.startedAt }}" % timer,
        "modelName": MODEL, "submit": False,
        "additional": {"llmResponse": resp_expr}})
nodes = [
  node(1, "Run demo", "n8n-nodes-base.manualTrigger", 1, [-600, 200], {}),
  node(2, "Synthetic tickets", "n8n-nodes-base.code", 2, [-380, 200], {"mode": "runOnceForAllItems", "jsCode": tickets_code}),
  node(3, "Timer A", "n8n-nodes-base.code", 2, [-160, 0], {"mode": "runOnceForAllItems", "jsCode": timer_code}),
  node(4, "A - OpenAI-compatible endpoint", "n8n-nodes-base.httpRequest", 4.2, [60, 0], {
      "method": "POST", "url": OLLAMA + "/v1/chat/completions", "sendBody": True, "specifyBody": "json",
      "jsonBody": body_oa, "options": {}}),
  nm(5, "NeoMundi A", [280, 0], "Timer A", "={{ $json.choices[0].message.content }}"),
  node(6, "Timer B", "n8n-nodes-base.code", 2, [-160, 200], {"mode": "runOnceForAllItems", "jsCode": timer_code}),
  node(7, "B - Native endpoint", "n8n-nodes-base.httpRequest", 4.2, [60, 200], {
      "method": "POST", "url": OLLAMA + "/api/chat", "sendBody": True, "specifyBody": "json",
      "jsonBody": body_native, "options": {}}),
  nm(8, "NeoMundi B", [280, 200], "Timer B", "={{ $json.message.content }}"),
  node(9, "Timer C", "n8n-nodes-base.code", 2, [-160, 420], {"mode": "runOnceForAllItems", "jsCode": timer_code}),
  node(10, "C - Basic LLM Chain", "@n8n/n8n-nodes-langchain.chainLlm", 1.5, [60, 420], {
      "promptType": "define", "text": "={{ '%s' + $json.text }}" % PROMPT_EXPR}),
  node(11, "Ollama Chat Model", "@n8n/n8n-nodes-langchain.lmChatOllama", 1, [60, 620], {
      "model": MODEL, "options": {}}, {"ollamaApi": {"id": "neoDemoOllama001", "name": "Ollama (local demo)"}}),
  nm(12, "NeoMundi C", [280, 420], "Timer C", "={{ $json.text }}"),
]
c = lambda a, b: {a: {"main": [[{"node": b, "type": "main", "index": 0}]]}}
conns = {}
conns["Run demo"] = {"main": [[{"node": "Synthetic tickets", "type": "main", "index": 0}]]}
conns["Synthetic tickets"] = {"main": [[{"node": t, "type": "main", "index": 0} for t in ("Timer A", "Timer B", "Timer C")]]}
for a, b in [("Timer A", "A - OpenAI-compatible endpoint"), ("A - OpenAI-compatible endpoint", "NeoMundi A"),
             ("Timer B", "B - Native endpoint"), ("B - Native endpoint", "NeoMundi B"),
             ("Timer C", "C - Basic LLM Chain"), ("C - Basic LLM Chain", "NeoMundi C")]:
    conns.update(c(a, b))
conns["Ollama Chat Model"] = {"ai_languageModel": [[{"node": "C - Basic LLM Chain", "type": "ai_languageModel", "index": 0}]]}
wf = {"id": "neoDemoProv00001", "name": "NeoMundi demo -- where does each token count come from? (synthetic data, Submit off)",
      "nodes": nodes, "connections": conns, "settings": {"executionOrder": "v1"}, "active": False, "pinData": {}}
json.dump(wf, open(sys.argv[2] if len(sys.argv) > 2 else "workflow.json", "w"), indent=2, ensure_ascii=False)
