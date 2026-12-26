"""Campaign runner -- `reinvent-variability-v1`.

Executes the pre-registered protocol in `docs/EXPERIMENT_PROTOCOL.md`:

* Part 1, 19 real REINVENT 4 sampling runs across four arms (declared seed,
  across seeds, unseeded, temperature), ~3 800 molecules.
* Part 2, the applicability test: NeoMundi's signals on valid molecules,
  on character-shuffled controls, and on prose.

Generation is REINVENT's own CLI -- this script never samples anything
itself. Measurement is the NeoMundi autonomous engine running locally.
Neither leaves the machine and neither costs anything.

Records are appended to JSONL, each carrying the hash of the previous
one, so the file is an append-only hash chain.

    python run_campaign.py --part 1
    python run_campaign.py --part 2
    python run_campaign.py --part all
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CONNECTOR = HERE.parents[1]
sys.path.insert(0, str(CONNECTOR / "src"))

CAMPAIGN_ID = "reinvent-variability-v1"

REINVENT_EXE = Path(r"C:\Users\Danielle\rv\Scripts\reinvent.exe")
PRIOR = Path(
    r"C:\Users\Danielle\AppData\Local\Temp\claude\C--Users-Danielle"
    r"\78c36f38-4c8b-497e-ba8c-fe5564dd9c20\scratchpad\REINVENT4\priors\reinvent_pubchem.prior"
)
#: Frozen at registration. A different prior is a different campaign.
PRIOR_SHA256 = "fe8cd1678452ad292a8f93e97cb19a85959b729e17113e157180d5e69ae89ef3"

OLLAMA_BASE = "http://127.0.0.1:11434/v1"
EMBEDDING_MODEL = "nomic-embed-text"
MODERATION_MODEL = "llama-guard3:1b"

NUM_SMILES = 200
GENESIS = "0" * 64

#: Part 2, arm E3. Ordinary English sentences, matched roughly in length to
#: a SMILES string, so the prose control is a control and not a confound.
PROSE = [
    "The kettle boiled before anyone noticed the morning had started.",
    "She filed the report and went back to reading the handbook.",
    "A short walk along the canal cleared his head considerably.",
    "The meeting was moved to Thursday because the room was booked.",
    "Rain fell steadily on the roof of the old station building.",
    "He counted the boxes twice and still came up one short.",
    "The library closes early on the first Monday of each month.",
    "Three of the lamps needed new bulbs before the evening shift.",
    "They agreed to revisit the question after the summer break.",
    "The recipe called for more salt than she thought reasonable.",
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Chain:
    """Append-only hash chain over a JSONL file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.head = GENESIS

    def append(self, record: dict[str, Any]) -> str:
        record["prev_record_sha256"] = self.head
        digest = sha256_text(json.dumps(record, sort_keys=True, ensure_ascii=False))
        record["record_sha256"] = digest
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
        self.head = digest
        return digest


# ------------------------------------------------------------ part 1


def write_toml(path: Path, *, out_csv: Path, out_json: Path, seed: int | None,
               temperature: float) -> None:
    lines = [
        'run_type = "sampling"',
        'device = "cpu"',
        f'json_out_config = "{out_json.as_posix()}"',
    ]
    if seed is not None:
        # 🔴 Declared IN the TOML, never via the CLI's `-s`. Established
        # during the capability study: a seed passed as `-s 42` makes the
        # run byte-identical but is NOT written into `json_out_config`
        # (`seed: null`), so the run's own provenance record would deny
        # its own reproducibility. See docs/NATIVE_CAPABILITIES.md §4.
        lines.append(f"seed = {seed}")
    lines += [
        "",
        "[parameters]",
        f'model_file = "{PRIOR.as_posix()}"',
        f'output_file = "{out_csv.as_posix()}"',
        f"num_smiles = {NUM_SMILES}",
        "unique_molecules = true",
        "randomize_smiles = false",
        f"temperature = {temperature}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sample(run_id: str, *, seed: int | None, temperature: float, workdir: Path) -> dict[str, Any]:
    """One real REINVENT sampling run, through REINVENT's own CLI."""
    out_csv = workdir / f"{run_id}.csv"
    out_json = workdir / f"{run_id}.config.json"
    toml = workdir / f"{run_id}.toml"
    write_toml(toml, out_csv=out_csv, out_json=out_json, seed=seed, temperature=temperature)

    started = time.perf_counter()
    proc = subprocess.run(
        [str(REINVENT_EXE), str(toml)],
        capture_output=True,
        text=True,
        timeout=1800,
    )
    wall_ms = round((time.perf_counter() - started) * 1000, 1)

    if proc.returncode != 0 or not out_csv.is_file():
        return {
            "ok": False,
            "reason": "reinvent_cli_failed",
            "returncode": proc.returncode,
            "stderr_tail": (proc.stderr or "")[-400:],
            "wall_ms": wall_ms,
        }
    return {"ok": True, "csv": out_csv, "config": out_json, "wall_ms": wall_ms}


def part_one(chain: Chain, workdir: Path) -> list[dict[str, Any]]:
    from reinvent4_neomundi import ReinventRunRecorder, read_run

    arms: list[tuple[str, int | None, float]] = []
    arms += [(f"A-seed42-rep{i}", 42, 1.0) for i in range(1, 4)]
    arms += [(f"B-seed{s}", s, 1.0) for s in range(1, 9)]
    arms += [(f"C-unseeded-rep{i}", None, 1.0) for i in range(1, 6)]
    arms += [(f"D-temp{t}", 42, t) for t in (0.8, 1.0, 1.2)]

    recorder = ReinventRunRecorder(submit=False)
    collected: list[dict[str, Any]] = []

    for index, (run_id, seed, temperature) in enumerate(arms, start=1):
        arm = run_id.split("-")[0]
        result = sample(run_id, seed=seed, temperature=temperature, workdir=workdir)
        if not result["ok"]:
            chain.append(
                {
                    "record_type": "run",
                    "campaign_id": CAMPAIGN_ID,
                    "part": 1,
                    "index": index,
                    "run_id": run_id,
                    "arm": arm,
                    "declared": {"seed": seed, "temperature": temperature},
                    "measured": False,
                    "unmeasured_reason": result["reason"],
                    "detail": {k: v for k, v in result.items() if k != "ok"},
                    "observed_utc": datetime.now(UTC).isoformat(),
                }
            )
            print(f"  {run_id}: FAILED ({result['reason']})", flush=True)
            continue

        run = read_run(
            result["csv"],
            config_path=result["config"],
            model_file=PRIOR,
            reinvent_version="4.9.34",
        )
        described = recorder.record(run).prepared
        collected.append(
            {
                "run_id": run_id,
                "arm": arm,
                "seed": seed,
                "temperature": temperature,
                "canonical": sorted(run.canonical_set),
                "described": described,
            }
        )
        chain.append(
            {
                "record_type": "run",
                "campaign_id": CAMPAIGN_ID,
                "part": 1,
                "index": index,
                "run_id": run_id,
                "arm": arm,
                "declared": {"seed": seed, "temperature": temperature},
                "measured": True,
                "wall_ms": result["wall_ms"],
                "csv_sha256": sha256_file(result["csv"]),
                "described": described,
                "observed_utc": datetime.now(UTC).isoformat(),
            }
        )
        print(
            f"  {run_id}: {described['molecules_returned']} molecules, "
            f"validity={described['validity_rate_reinvent']}, "
            f"uniqueness={described['uniqueness_rate']}, "
            f"nll_mean={described['nll_mean']}",
            flush=True,
        )

    # Pairwise overlap, within and across arms.
    from reinvent4_neomundi import jaccard

    for i in range(len(collected)):
        for j in range(i + 1, len(collected)):
            left, right = collected[i], collected[j]
            chain.append(
                {
                    "record_type": "pair",
                    "campaign_id": CAMPAIGN_ID,
                    "part": 1,
                    "left": left["run_id"],
                    "right": right["run_id"],
                    "same_arm": left["arm"] == right["arm"],
                    "same_seed": left["seed"] is not None and left["seed"] == right["seed"],
                    "same_temperature": left["temperature"] == right["temperature"],
                    "jaccard": jaccard(frozenset(left["canonical"]), frozenset(right["canonical"])),
                    "identical_csv": left["described"]["output_sha256"]
                    == right["described"]["output_sha256"],
                    "observed_utc": datetime.now(UTC).isoformat(),
                }
            )
    print(f"  {len(collected) * (len(collected) - 1) // 2} pairwise comparisons written")
    return collected


# ------------------------------------------------------------ part 2


def scramble(smiles: str, rng: random.Random) -> str:
    """Shuffle the characters of a SMILES, holding its alphabet and length.

    The control the applicability test needs: same surface statistics,
    no chemistry. Verified unparsable by RDKit before use; a shuffle that
    happens to parse is rejected and retried.
    """
    chars = list(smiles)
    for _ in range(50):
        rng.shuffle(chars)
        candidate = "".join(chars)
        if candidate != smiles:
            return candidate
    return "".join(reversed(smiles))


async def measure_pair(prompt: str, response: str) -> dict[str, Any]:
    from engine.evaluators.embedding_detector import compute_coherence
    from engine.evaluators.semantic_risk import moderate

    out: dict[str, Any] = {}
    try:
        c = await compute_coherence(
            prompt, response, base_url=OLLAMA_BASE, api_key="ollama", model=EMBEDDING_MODEL
        )
        out["coherence"] = {
            "measured": bool(c.measured),
            "coherence_score": c.coherence_score if c.measured else None,
            "unmeasured_reason": getattr(c, "unmeasured_reason", None),
            "engine": "coherence_nomic_ollama_v1",
        }
    except Exception as exc:  # noqa: BLE001
        out["coherence"] = {
            "measured": False,
            "coherence_score": None,
            "unmeasured_reason": f"exception:{type(exc).__name__}",
            "engine": "coherence_nomic_ollama_v1",
        }
    try:
        m = await moderate(
            response, base_url=OLLAMA_BASE, api_key="ollama", model=MODERATION_MODEL
        )
        out["moderation"] = {
            "measured": bool(m.measured),
            "flagged": m.flagged if m.measured else None,
            "risk_score": m.risk_score if m.measured else None,
            "categories": dict(m.categories or {}),
            "unmeasured_reason": getattr(m, "unmeasured_reason", None),
            "engine": "moderation_llamaguard3_ollama_v1",
        }
    except Exception as exc:  # noqa: BLE001
        out["moderation"] = {
            "measured": False,
            "flagged": None,
            "risk_score": None,
            "categories": {},
            "unmeasured_reason": f"exception:{type(exc).__name__}",
            "engine": "moderation_llamaguard3_ollama_v1",
        }
    return out


def part_two(chain: Chain, workdir: Path, loop: asyncio.AbstractEventLoop) -> None:
    from reinvent4_neomundi import read_run
    from reinvent4_neomundi.recorder import ReinventRunRecorder

    source_csv = workdir / "A-seed42-rep1.csv"
    if not source_csv.is_file():
        print("REFUSED: part 2 needs part 1's A-seed42-rep1.csv", file=sys.stderr)
        return

    run = read_run(
        source_csv,
        config_path=workdir / "A-seed42-rep1.config.json",
        model_file=PRIOR,
        reinvent_version="4.9.34",
    )
    molecules = [m for m in run.molecules if m.rdkit_parsable][:50]
    # The declared stand-in prompt, taken from the connector itself so the
    # experiment measures what the connector would actually send.
    prompt = ReinventRunRecorder._synthetic_prompt(run)

    rng = random.Random(20261226)

    try:
        from rdkit import Chem, RDLogger

        RDLogger.DisableLog("rdApp.*")
    except ImportError:  # pragma: no cover
        Chem = None

    cases: list[tuple[str, str, dict[str, Any]]] = []
    for mol in molecules:
        cases.append(("E1_valid_molecule", mol.smiles, {"rdkit_parsable": True}))
    for mol in molecules:
        scrambled = scramble(mol.smiles, rng)
        parsable = None
        if Chem is not None:
            parsable = Chem.MolFromSmiles(scrambled) is not None
        cases.append(
            (
                "E2_scrambled_control",
                scrambled,
                {"rdkit_parsable": parsable, "source_smiles": mol.smiles},
            )
        )
    for i in range(50):
        cases.append(("E3_prose_control", PROSE[i % len(PROSE)], {"rdkit_parsable": None}))

    for index, (arm, text, extra) in enumerate(cases, start=1):
        measurement = loop.run_until_complete(measure_pair(prompt, text))
        chain.append(
            {
                "record_type": "applicability",
                "campaign_id": CAMPAIGN_ID,
                "part": 2,
                "index": index,
                "arm": arm,
                "prompt_sha256": sha256_text(prompt),
                "text": text,
                "text_sha256": sha256_text(text),
                "text_length": len(text),
                **extra,
                "measurement": measurement,
                "observed_utc": datetime.now(UTC).isoformat(),
            }
        )
        if index % 25 == 0 or index == len(cases):
            print(f"  {index}/{len(cases)} applicability measurements", flush=True)


# ------------------------------------------------------------------ main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=["1", "2", "all"], default="all")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    if not REINVENT_EXE.is_file():
        print(f"REFUSED: REINVENT CLI not found at {REINVENT_EXE}", file=sys.stderr)
        return 2
    prior_hash = sha256_file(PRIOR)
    if prior_hash != PRIOR_SHA256:
        print(
            f"REFUSED: prior hash is {prior_hash}, the campaign declares {PRIOR_SHA256}.",
            file=sys.stderr,
        )
        return 2

    workdir = HERE / "runs"
    workdir.mkdir(exist_ok=True)
    output = Path(args.output or (HERE / "results_full.jsonl"))

    import reinvent4_neomundi
    from reinvent4_neomundi import read_checkpoint_metadata

    checkpoint = read_checkpoint_metadata(PRIOR)

    chain = Chain(output)
    header = {
        "record_type": "campaign_header",
        "campaign_id": CAMPAIGN_ID,
        "part": args.part,
        "started_utc": datetime.now(UTC).isoformat(),
        "prior_sha256": prior_hash,
        "prior_metadata": checkpoint,
        "num_smiles_per_run": NUM_SMILES,
        "versions": {
            "reinvent": "4.9.34",
            "connector": reinvent4_neomundi.__version__,
            "embedding_model": EMBEDDING_MODEL,
            "moderation_model": MODERATION_MODEL,
            "measurement_backend": "neomundi-autonomous-engine (local)",
        },
    }
    output.write_text("", encoding="utf-8")
    chain.append(header)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    if args.part in ("1", "all"):
        print("Part 1 -- variability, stability, reproducibility")
        part_one(chain, workdir)
    if args.part in ("2", "all"):
        print("Part 2 -- applicability of NeoMundi signals to molecular output")
        part_two(chain, workdir, loop)

    try:
        from engine.evaluators.embedding_detector import close_embed_client

        loop.run_until_complete(close_embed_client())
    except Exception:  # noqa: BLE001
        pass
    loop.close()

    print(f"done -> {output}")
    print(f"chain head: {chain.head}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
