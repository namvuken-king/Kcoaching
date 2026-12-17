"""Build the synthetic mini replay set and a matching accuracy baseline.

TODO(OQ-06): this is not the 500-frame real corpus.
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "apps" / "backend" / "src"
sys.path.insert(0, str(_SRC))

from tft_automation.config.loader import load_config  # noqa: E402
from tft_automation.data_catalog.loader import load_catalog  # noqa: E402
from tft_automation.game_state_recognition.benchmark import evaluate_dataset  # noqa: E402
from tft_automation.game_state_recognition.layout import load_layout  # noqa: E402
from tft_automation.game_state_recognition.mini_dataset import write_mini_dataset  # noqa: E402
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer  # noqa: E402
from tft_automation.game_state_recognition.templates import load_templates, sync_templates  # noqa: E402
from tft_automation.shared.enums import Mode  # noqa: E402


def main() -> int:
    import json

    loaded = load_config("test", config_dir=_ROOT / "config", overrides={"adapter.type": "replay"})
    catalog = load_catalog(loaded.config.data_catalog, _ROOT)
    layout = load_layout(_ROOT / loaded.config.recognition.layout_profile)
    templates_dir = _ROOT / loaded.config.recognition.templates_dir
    sync_templates(catalog, templates_dir, layout)
    templates = load_templates(templates_dir)
    dataset = _ROOT / "datasets" / "replay" / "fixture_mini_frames"
    # Repeat each logical label confirm_frames times so StateSmoother can settle (P5 M1).
    write_mini_dataset(
        dataset,
        layout,
        templates,
        confirm_repeats=int(loaded.config.recognition.confirm_frames),
    )
    contract = {
        "schema_version": 2,
        "tft_set": catalog.tft_set,
        "box_channels": 4,
        "output_channels": 9,
        "classes": ["c_bramble", "c_moss", "c_flint", "i_rod", "aug_gold"],
    }
    model_dir = _ROOT / loaded.config.recognition.models_dir
    model_dir.mkdir(parents=True, exist_ok=True)
    contract_path = model_dir / "model_contract.json"
    contract_path.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    recognizer = GameStateRecognizer(loaded.config, catalog, _ROOT, source=Mode.REPLAY)
    report = evaluate_dataset(
        dataset,
        recognizer,
        split="test",
        targets=loaded.config.quality.accuracy,
    )
    baseline = {
        "dataset": "fixture_mini_frames",
        "split": "test",
        "dataset_kind": report["dataset_kind"],
        "frames": report["frames"],
        "accuracy": report["accuracy"],
        "weak_rate": report["weak_rate"],
        "nfr05_met": False,
        "note": "Synthetic mini set. NFR-05 is not met. TODO(OQ-06).",
    }
    dest = _ROOT / "benchmarks" / "baseline.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "frames": report["frames"],
                "nfr05_met": report["nfr05_met"],
                "accuracy": report["accuracy"],
                "gaps": report["gaps"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
