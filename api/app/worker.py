import os, time
from pathlib import Path
from .services.records import process_one
from .telemetry import safe_span, set_attributes

if __name__ == "__main__":
    last_schedule_refresh = 0.0
    while True:
        if time.monotonic() - last_schedule_refresh > 60:
            from .db import transaction

            with safe_span("worker.refresh_slots"):
                with transaction() as db:
                    db.execute("select care.refresh_slots()")
                    db.execute("select care.purge_expired_chat_memories()")
            last_schedule_refresh = time.monotonic()
        if os.environ.get("SAHYOG_DOCKER"):
            Path("/tmp/sahyog-worker-alive").touch()
        with safe_span("worker.process_record") as span:
            processed = process_one()
            set_attributes(span, **{"operation.processed": bool(processed)})
        if not processed:
            time.sleep(1)
