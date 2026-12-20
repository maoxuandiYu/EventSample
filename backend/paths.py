"""Project resources, resolved independently of the caller's working directory."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
POLICIES = ROOT / "examples" / "policies"
CLASSROOM = ROOT / "data" / "classroom" / "rooms.csv"
GUANGDONG = ROOT / "data" / "guangdong" / "legacy_settlement.csv"
RUNS = ROOT / "runs"
