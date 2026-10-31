import os, time
from pathlib import Path
from .services.records import process_one

if __name__ == "__main__":
    last_schedule_refresh = 0.0
    while True:
        if time.monotonic() - last_schedule_refresh > 60:
            from .db import transaction

            with transaction() as db:
                db.execute("select care.refresh_slots()")
            last_schedule_refresh = time.monotonic()
        if os.environ.get("SAHYOG_DOCKER"):
            Path("/tmp/sahyog-worker-alive").touch()
        if not process_one():
            time.sleep(1)
