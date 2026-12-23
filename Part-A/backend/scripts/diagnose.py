"""Run INC-101 in Part A. Replay is offline. Live use requires two explicit switches."""
import argparse
import json
import os

from dotenv import load_dotenv

from app.contracts import MemoryMode
from app.integrations.replay import ReplayService
from scripts.diagnosis_check import target_incident


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=[mode.value for mode in MemoryMode], default="on")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    mode = MemoryMode(args.mode)
    incident = target_incident()
    environment = os.getenv("DEMO_MODE", "replay")
    if environment == "replay" and not args.live:
        result = ReplayService().diagnose(incident, mode)
    elif environment == "live" and args.live:
        from contextlib import ExitStack
        from pathlib import Path

        from hindsight_client import Hindsight

        from app.integrations.hindsight_memory import HindsightMemoryService
        from app.integrations.llm_client import FallbackDiagnosisClient
        from app.services.diagnosis_service import DiagnosisService

        load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
        with ExitStack() as stack:
            model = FallbackDiagnosisClient.configured()
            stack.callback(model.close)
            memory = None
            if mode is MemoryMode.on:
                client = Hindsight(os.environ["HINDSIGHT_API_URL"], os.environ["HINDSIGHT_API_KEY"],
                                   timeout=30, max_attempts=1)
                stack.callback(client.close)
                memory = HindsightMemoryService(
                    client, bank_id=os.getenv("HINDSIGHT_BANK_ID", "scar-tissue-demo")
                )
            result = DiagnosisService(memory, model).diagnose(incident, mode)
    else:
        parser.error("Use DEMO_MODE=replay without --live or DEMO_MODE=live with --live")
    print(json.dumps({"source": environment, "result": result.model_dump(mode="json")}, indent=2))
    return 0 if result.validation_status == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
