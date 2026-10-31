"""Private object storage; hosted never uses function disk for durable objects."""

import httpx
from pathlib import Path
from . import config
from .errors import deny


class LocalStorage:
    def path(self, key):
        p = (config.STORAGE_ROOT / key).resolve()
        if not p.is_relative_to(config.STORAGE_ROOT.resolve()):
            deny()
        return p

    def put(self, key, data):
        p = self.path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        p.chmod(0o600)

    def get(self, key):
        return self.path(key).read_bytes()

    def upload_url(self, key):
        return {"url": "/api/v1/uploads/" + key, "method": "PUT", "direct": False}


class SupabaseStorage:
    def request(self, method, path, **kw):
        r = httpx.request(
            method,
            config.SUPABASE_URL + "/storage/v1/" + path,
            headers={
                "Authorization": "Bearer " + config.SUPABASE_SECRET_KEY,
                "apikey": config.SUPABASE_SECRET_KEY,
            },
            timeout=20,
            **kw,
        )
        if r.status_code >= 400:
            deny("STORAGE_UNAVAILABLE", 503)
        return r

    def upload_url(self, key):
        r = self.request(
            "POST",
            "object/upload/sign/" + config.STORAGE_BUCKET + "/" + key,
            json={"upsert": False},
        ).json()
        return {
            "url": config.SUPABASE_URL + "/storage/v1" + r["url"],
            "method": "PUT",
            "direct": True,
        }

    def put(self, key, data):
        self.request(
            "POST", "object/" + config.STORAGE_BUCKET + "/" + key, content=data
        )

    def get(self, key):
        return self.request(
            "GET", "object/" + config.STORAGE_BUCKET + "/" + key
        ).content


def storage():
    if config.STORAGE_BACKEND == "supabase":
        return SupabaseStorage()
    import os

    if os.environ.get("VERCEL"):
        deny("HOSTED_PRIVATE_STORAGE_REQUIRED", 503)
    return LocalStorage()
