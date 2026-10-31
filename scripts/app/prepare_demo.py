"""Release only disposable acceptance-test bookings, leaving fixtures/audit untouched."""

import psycopg
from local import local_settings

s = local_settings()
with psycopg.connect(s["DB_URL"]) as db:
    r = db.execute("delete from care.appointments where actor_id like 'test-%'")
    db.execute("delete from care.documents where actor_id like 'test-%'")
    print(
        "Released", r.rowcount, "disposable test bookings. Original datasets untouched."
    )
