"""Container-only write/read command used by the isolated Compose smoke test."""

import argparse
from uuid import UUID

from app.repositories.foundation import insert_probe, read_probe


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("insert", "read"))
    parser.add_argument("id", type=UUID)
    args = parser.parse_args()

    if args.operation == "insert":
        insert_probe(args.id)

    probe = read_probe(args.id)
    if probe is None:
        parser.exit(1, "Persistence probe is missing.\n")

    print(f"{probe.id} {probe.created_at.isoformat()}")


if __name__ == "__main__":
    main()
