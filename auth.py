import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from jose import ExpiredSignatureError, JWTError, jwt
from passlib.context import CryptContext

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
password_context = CryptContext(schemes=["bcrypt"])


def hash_password(password):
    return password_context.hash(password)


def verify_password(password, hashed):
    return password_context.verify(password, hashed)


def create_access_token(data, expires_minutes=30):
    payload = dict(data)
    payload["exp"] = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        raise ValueError("401 Token expired")
    except JWTError:
        raise ValueError("401 Invalid token")


def main():
    hashed = hash_password("arun@123")
    print("Password hash:", hashed[:20] + "...")
    print("Password check arun@123:", verify_password("arun@123", hashed))
    print("Password check wrong:", verify_password("wrong", hashed))

    token = create_access_token({"sub": "arun"})
    print("\nToken created (30 min)")
    print("Decoded:", decode_token(token))

    expired = create_access_token({"sub": "arun"}, expires_minutes=-1)
    try:
        decode_token(expired)
    except ValueError as error:
        print("Expired token ->", error)

    tampered = token[:-2] + ("aa" if token[-2:] != "aa" else "bb")
    try:
        decode_token(tampered)
    except ValueError as error:
        print("Tampered token ->", error)


if __name__ == "__main__":
    main()
