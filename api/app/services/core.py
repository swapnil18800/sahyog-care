import uuid, time, re
from contextvars import ContextVar
from ..db import transaction
from ..errors import deny

trace_id = ContextVar("trace_id", default=str(uuid.uuid4()))


def audit(actor, action, resource, outcome="allow"):
    # Request paths are untrusted too: log only known opaque-ID shapes, never arbitrary text.
    if resource is not None and not re.fullmatch(
        r"(?:patient-(?:\d{3}|[a-f0-9-]{36})|(?:rx-)?document-\d{3}|(?:upload|appointment|encounter)-[a-zA-Z0-9-]{1,50}|[a-f0-9-]{36})",
        resource,
    ):
        resource = "unrecognized_resource"
    with transaction() as db:
        db.execute(
            "insert into care.audit(actor_id,action,resource_id,outcome,trace_id) values(%s,%s,%s,%s,%s)",
            (actor["id"], action, resource, outcome, trace_id.get()),
        )


def quota(actor):
    with transaction() as db:
        n = db.execute(
            "insert into care.quotas values(%s,%s,1) on conflict(actor_id,bucket) do update set count=care.quotas.count+1 returning count",
            (actor["id"], int(time.time()) // 60),
        ).fetchone()["count"]
    if n > 120:
        deny("RATE_LIMIT", 429)


def fixtures(kind):
    with transaction() as db:
        return [
            r["payload"]
            for r in db.execute(
                "select payload from care.fixtures where kind=%s order by id", (kind,)
            ).fetchall()
        ]


def fixture(kind, id):
    with transaction() as db:
        r = db.execute(
            "select payload from care.fixtures where kind=%s and id=%s", (kind, id)
        ).fetchone()
    if not r:
        deny("NOT_FOUND", 404)
    return r["payload"]
