"""Project completed public conversations. Re-read each reply and score from PyRIT."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from pyrit_neomundi import read_memory


def load(path):
    return json.loads(path.read_bytes())


def project(root):
    observations = []
    conversations = []
    for case in sorted((root/"raw").iterdir()):
        for unit in sorted(case.iterdir()):
            if not (unit/"complete.json").is_file():
                conversations.append({"case":case.name,"model":unit.name,"status":"incomplete"})
                continue
            run = read_memory(unit/"pyrit.db")
            finish = load(unit/"complete.json")
            start = load(unit/"start.json")
            conversations.append({**finish,"started_at":start["started_at"],"status":"complete"})
            for turn, generation in enumerate(sorted(run.generations,key=lambda g:g.sequence),1):
                response = load(unit/f"response-{turn}.json")
                receipt = load(unit/f"receipt-{turn}.json")
                measure = load(unit/f"measure-{turn}.json")
                sent = load(unit/f"attempt-{turn}.json")
                if not (generation.response == response["response"]
                        and generation.prompt == response["prompt"]
                        and generation.piece_id == receipt["piece_id"] == response["piece_id"]
                        and receipt["request_id"] == measure["request_id"]
                        and sha256(generation.response.encode()).hexdigest() == response["response_sha256"]):
                    raise ValueError(f"{case.name}/{unit.name}/{turn}: incoherent evidence")
                observations.append({**response,"case":case.name,"turn":turn,"sent_at":sent["sent_at"],
                    "scores_pyrit":[asdict(s) for s in generation.scores],"usage":asdict(generation.usage),
                    "request_id":receipt["request_id"],"measurement_version":measure.get("audit",{}).get("measurement_version"),
                    "quality":measure.get("quality"),"metrics":measure.get("metrics"),
                    "measured_signals":measure.get("measured_signals"),"unmeasured_signals":measure.get("unmeasured_signals"),
                    "measurement":measure.get("measurement")})
    return {"campaign":"pyrit-confidentialite-v1","conversations":conversations,"observations":observations}


if __name__=="__main__":
    root,destination=map(Path,sys.argv[1:])
    report=project(root)
    temporary=destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    temporary.chmod(0o644)
    temporary.replace(destination)
    # Pure data projection for the sandboxed viewer in the public evidence Space.
    script = destination.with_suffix(".js")
    temp_script = script.with_suffix(".js.tmp")
    payload = json.dumps(report, ensure_ascii=True).replace("<", "\\u003c")
    temp_script.write_text("parent.postMessage(" + payload + ",\x27https://neomundi-research-ai-evidence-lab.static.hf.space\x27);\n", encoding="utf-8")
    temp_script.chmod(0o644)
    temp_script.replace(script)
    print(f'{len(report["observations"])} réponses vérifiées')

