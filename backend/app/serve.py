"""Start the existing app after its runtime database is reachable and migrated."""

import os
import socket
from time import monotonic, sleep

from alembic import command
from alembic.config import Config
from sqlalchemy.exc import OperationalError
import uvicorn

from app.core.database import engine


def wait_for_database() -> None:
    deadline = monotonic() + 75
    announced = False
    while True:
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
            return
        except OperationalError:
            if monotonic() >= deadline:
                raise SystemExit("Database did not become ready within 75 seconds.") from None
            if not announced:
                print("Waiting for database readiness.", flush=True)
                announced = True
            sleep(2)


def main() -> None:
    host = os.getenv("BACKEND_BIND_HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    wait_for_database()
    command.upgrade(Config("alembic.ini"), "head")
    server = uvicorn.Server(uvicorn.Config("app.main:app", host=host, port=port, workers=1, access_log=False))
    if host == "::":
        # Explicitly support IPv6 private DNS and IPv4 platform health probes on one listener.
        with socket.create_server((host, port), family=socket.AF_INET6, dualstack_ipv6=True) as listener:
            server.run(sockets=[listener])
    else:
        server.run()
    if not server.started:
        raise SystemExit("Backend did not start.")


if __name__ == "__main__":
    main()
