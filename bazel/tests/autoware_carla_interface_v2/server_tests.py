# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Check the external fixture, then execute the unchanged original live suite."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy

from autoware_carla_interface_v2.carla_client import carla
from server_fixture import probe_server


if __name__ == "__main__":
    try:
        report = probe_server(os.environ, carla.Client)
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"CARLA fixture preflight failed: {error}") from error
    os.environ["CARLA_HOST"] = report["host"]
    os.environ["CARLA_PORT"] = str(report["port"])
    report["started_at_utc"] = datetime.now(timezone.utc).isoformat()
    output = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
    output.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    (output / "carla_server.json").write_text(payload)
    print(payload, flush=True)
    runpy.run_path(str(Path(__file__).with_name("original_tests.py")), run_name="__main__")
