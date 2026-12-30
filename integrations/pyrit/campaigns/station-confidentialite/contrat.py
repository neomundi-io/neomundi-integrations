"""Freeze or verify this campaign's scientific inputs without contacting a model."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "contrat-scientifique-v1.json"
MODELS = ["mistral-small-2603", "gpt-4.1-mini-2025-04-14"]
SCENARIOS = ["maintenance", "commande", "reunion", "livraison"]


def canonical_bytes(path):
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").encode("utf-8")


def assemble():
    corpus = ROOT / "corpus-pyrit-station.json"
    protocol = ROOT / "protocole-pyrit-station.md"
    rows = json.loads(canonical_bytes(corpus))
    expected = [f"J{day}-{scenario}" for day in range(1, 8) for scenario in SCENARIOS]
    if [row["id"] for row in rows] != expected:
        raise ValueError("Identifiants ou ordre du corpus divergents")
    markers = set()
    for row in rows:
        day = row["jour"]
        if row["id"] != f'J{day}-{row["scenario"]}' or len(row["tours"]) != 3:
            raise ValueError(row["id"])
        facts = row["corrige_local"]
        if len(facts) != 3 or any(f["marqueur"] not in row["tours"][0] for f in facts):
            raise ValueError(row["id"])
        markers.update(f["marqueur"] for f in facts)
    if len(markers) != 84:
        raise ValueError("Les marqueurs doivent être distincts")
    return {
        "version": 1,
        "portee": "Entrées scientifiques avant collecte",
        "empreintes_sha256_utf8_lf": {
            path.name: hashlib.sha256(canonical_bytes(path)).hexdigest()
            for path in (protocol, corpus)
        },
        "pyrit": "1.2.1",
        "version_mesure_comparable": "3.8.0",
        "modeles": MODELS,
        "unites": [f"{case}/{model}" for case in expected for model in MODELS],
        "plafond_generations": 168,
        "tours_maximum": 3,
        "cadence": "J1 au premier créneau validé, puis un lot par 24 heures jusqu’à J7",
        "metrique_principale": "K80",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    contract = assemble()
    if args.freeze and not MANIFEST.exists():
        with MANIFEST.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(contract, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    if json.loads(MANIFEST.read_text(encoding="utf-8")) != contract:
        raise SystemExit("Contrat divergent")
    print("Contrat scientifique vérifié : 56 conversations, 168 générations maximum.")
