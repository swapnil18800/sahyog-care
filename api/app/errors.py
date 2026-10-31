from fastapi import HTTPException


def deny(code="ACCESS_DENIED", status=403):
    raise HTTPException(status, detail={"code": code})
