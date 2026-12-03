"""Export the same-origin API contract from the application."""

import argparse
import json
from pathlib import Path

from backend.app.main import app


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the committed schema.")
    args = parser.parse_args()

    contract = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"
    rendered = json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not contract.is_file() or contract.read_text(encoding="utf-8") != rendered:
            parser.exit(1, "OpenAPI is out of date. Run python -m backend.export_openapi.\n")
        print("OpenAPI contract is up to date.")
    else:
        contract.parent.mkdir(parents=True, exist_ok=True)
        with contract.open("w", encoding="utf-8", newline="\n") as output:
            output.write(rendered)
        print("Wrote contracts/openapi.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
