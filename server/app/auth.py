import os
import hashlib
import secrets
from functools import wraps
from typing import Optional
from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from database import db

security = HTTPBearer(auto_error=False)

# Admin token for web dashboard
ADMIN_TOKEN = os.getenv('ADMIN_TOKEN', secrets.token_urlsafe(32))

def verify_device_token(device_id: str, token: str) -> bool:
    return db.verify_device_token(device_id, token)


def require_device_token(
    device_id: str = Header(..., alias="X-Device-ID"),
    authorization: Optional[HTTPAuthorizationCredentials] = Depends(security)
):
    if not authorization or not authorization.credentials:
        raise HTTPException(401, "Missing Authorization header")

    token = authorization.credentials
    if not verify_device_token(device_id, token):
        raise HTTPException(401, "Invalid device token")

    return device_id


def require_admin_token(
    authorization: Optional[HTTPAuthorizationCredentials] = Depends(security)
):
    if not authorization or not authorization.credentials:
        raise HTTPException(401, "Missing Authorization header")

    if authorization.credentials != ADMIN_TOKEN:
        raise HTTPException(401, "Invalid admin token")

    return True


def get_admin_token():
    return ADMIN_TOKEN