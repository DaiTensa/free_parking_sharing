from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import settings

# bcrypt est l'algorithme recommandé pour les mots de passe — lent par conception (résistant au brute force)
# deprecated="auto" remplace automatiquement les anciens hashes au prochain login
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Compare le mot de passe en clair avec le hash stocké en base."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hache le mot de passe avec bcrypt — jamais stocker en clair."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Crée un token JWT signé avec la SECRET_KEY.

    Le token contient : email (sub), user_id, role, et une date d'expiration.
    Il est signé mais PAS chiffré — ne mettez jamais de données sensibles dedans.

    Args:
        data: Claims à encoder dans le token (sub, user_id, role)
        expires_delta: Durée de validité personnalisée (défaut : ACCESS_TOKEN_EXPIRE_MINUTES)

    Returns:
        Token JWT encodé (string)
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """
    Décode et valide un token JWT.

    Vérifie la signature ET la date d'expiration automatiquement.
    Retourne None si le token est invalide ou expiré — jamais d'exception levée ici.

    Args:
        token: Token JWT à vérifier

    Returns:
        Payload décodé (dict) ou None si invalide
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        # Token invalide, expiré ou falsifié — on retourne None silencieusement
        return None
