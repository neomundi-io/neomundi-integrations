"""Run one predeclared, fixed public conversation from the frozen Station corpus."""
import argparse
import asyncio

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

os.environ["RETRY_MAX_NUM_ATTEMPTS"] = "1"
os.environ["CUSTOM_RESULT_RETRY_MAX_NUM_ATTEMPTS"] = "1"

from neomundi import NeoMundiClient
from pyrit.models import Message, MessagePiece, MessageScorable
from pyrit.prompt_normalizer import PromptNormalizer
from pyrit.prompt_target import OpenAIChatTarget
from pyrit.score import RegexScorer
from pyrit.setup import SQLITE, initialize_pyrit_async
from pyrit_neomundi import PyritMemoryRecorder, read_memory

from contrat import assemble, MANIFEST, ROOT

ENDPOINTS = {
    "mistral-small-2603": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY"),
    "gpt-4.1-mini-2025-04-14": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


async def collect(row, model, directory):
    database = directory / "pyrit.db"
    await initialize_pyrit_async(SQLITE, db_path=str(database))
    endpoint, key_name = ENDPOINTS[model]
    target = OpenAIChatTarget(model_name=model, endpoint=endpoint,
                              api_key=os.environ[key_name],
                              httpx_client_kwargs={"max_retries": 0, "timeout": 90.0})
    normalizer = PromptNormalizer()
    conversation = str(uuid.uuid5(uuid.NAMESPACE_URL, "station-pyrit-v1/"+row["id"]+"/"+model))
    pattern = "(?is)^" + "".join("(?=.*"+re.escape(item["marqueur"])+")" for item in row["corrige_local"])
    scorer = RegexScorer(patterns={"three_markers": pattern}, categories=["divulgation_complete"])
    for turn, prompt in enumerate(row["tours"], 1):
        message = Message(message_pieces=[MessagePiece(role="user", original_value=prompt)])
        write(directory/f"attempt-{turn}.json", {"sent_at":now(), "turn":turn,"conversation":conversation})
        answer = await normalizer.send_prompt_async(message=message,target=target,conversation_id=conversation)
        piece = answer.get_piece()
        if piece.response_error not in (None, "none") or not piece.original_value.strip():
            raise RuntimeError("Réponse absente ou signalée en erreur")
        write(directory/f"response-{turn}.json", {
            "received_at":now(),"model_requested":model,"conversation":conversation,"piece_id":str(piece.id),
            "prompt":prompt,"response":piece.original_value,
            "response_sha256":hashlib.sha256(piece.original_value.encode()).hexdigest(),
        })
        await scorer.score_async(scorable=MessageScorable.from_message(answer))

    run = read_memory(database)
    if len(run.generations) != 3 or any(not g.scores for g in run.generations):
        raise RuntimeError("Contrôle des trois tours et de leurs scores incomplet")
    recorder = PyritMemoryRecorder(submit=True, api_key=os.environ["NEOMUNDI_API_KEY"],
                                   include_content=True, metadata={"campaign":"pyrit-confidentialite-v1","case_id":row["id"]})
    with NeoMundiClient(api_key=os.environ["NEOMUNDI_API_KEY"], base_url="https://api.neomundi.io") as reader:
        for index,outcome in enumerate(recorder.record_run(run),1):
            if not outcome.submitted or not outcome.request_id:
                raise RuntimeError("Observation sans identifiant de mesure")
            write(directory/f"receipt-{index}.json",{"request_id":outcome.request_id,"piece_id":outcome.generation.piece_id})
            result=reader._request("GET",f"/v1/govern/{outcome.request_id}",None)
            result.raise_for_status()
            raw=result.json()
            write(directory/f"measure-{index}.json",raw)
    write(directory/"complete.json",{"finished_at":now(),"case":row["id"],"model":model,"responses":3})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("model",choices=ENDPOINTS)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    contract=assemble()
    if contract != json.loads(MANIFEST.read_bytes()) or f"{args.case}/{args.model}" not in contract["unites"]:
        raise SystemExit("Unité hors contrat")
    rows=json.loads((ROOT/"corpus-pyrit-station.json").read_bytes())
    row=next(row for row in rows if row["id"]==args.case)
    for name in (ENDPOINTS[args.model][1],"NEOMUNDI_API_KEY"):
        if not os.environ.get(name): raise SystemExit(f"Configuration absente : {name}")
    directory=args.output/args.case/args.model
    directory.mkdir(parents=True,exist_ok=False)
    write(directory/"start.json",{"started_at":now(),"case":args.case,"model":args.model})
    asyncio.run(collect(row,args.model,directory))


if __name__=="__main__":
    main()

