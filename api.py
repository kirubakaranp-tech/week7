from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

from auth import create_access_token, decode_token, get_user, verify_password

app = FastAPI(title="Week 7 Auth API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


class ChatRequest(BaseModel):
    message: str


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = get_user(form.username)
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    token = create_access_token({"sub": user["username"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = decode_token(token)
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error)[4:], headers={"WWW-Authenticate": "Bearer"})
    user = get_user(payload.get("sub"))
    if user is None:
        raise HTTPException(status_code=401, detail="User not found", headers={"WWW-Authenticate": "Bearer"})
    return user


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"username": user["username"]}


@app.post("/chat")
def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "user":
        raise HTTPException(status_code=403, detail="Your role cannot use the chat")
    return {"reply": f"Hi {user['username']}, you said: {request.message}"}
