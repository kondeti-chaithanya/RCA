from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from typing import Optional, List
from .security import decode_token

# Token Endpoint (matches api.py router prefix)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

async def get_current_user_token_payload(token: str = Depends(oauth2_scheme)) -> dict:
    """Dependency for validating JWT token from Authorization header."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    payload = decode_token(token)
    if payload is None:
        raise credentials_exception
        
    return payload

def require_roles(allowed_roles: List[str]):
    """Generic RBAC decorator to enforce specific role accessibility."""
    async def role_checker(payload: dict = Depends(get_current_user_token_payload)):
        user_role = payload.get("role")
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation restricted to roles: {', '.join(allowed_roles)}"
            )
        return payload
    return role_checker

# Convenience shorthand for Admin-only access
require_admin = require_roles(["admin"])
