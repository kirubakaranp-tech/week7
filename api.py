import asyncio
import time

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select

import database
from async_db import Document, SessionLocal, set_tenant
from auth import create_access_token, decode_token, verify_password

app = FastAPI(title="Week 7 Auth API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


class ChatRequest(BaseModel):
    message: str


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = database.get_user(form.username)
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    token = create_access_token({"sub": user["username"], "role": user["role"], "tenant_id": user["tenant_id"]})
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = decode_token(token)
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error)[4:], headers={"WWW-Authenticate": "Bearer"})
    user = database.get_user(payload.get("sub"))
    if user is None or user["tenant_id"] != payload.get("tenant_id"):
        raise HTTPException(status_code=401, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    return {"username": user["username"], "role": user["role"], "tenant_id": payload["tenant_id"]}


def get_connection(user: dict = Depends(get_current_user)):
    with database.connect(user["tenant_id"]) as connection:
        yield connection


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"username": user["username"], "tenant_id": user["tenant_id"]}


async def get_db(user: dict = Depends(get_current_user)):
    async with SessionLocal() as session:
        async with session.begin():
            await set_tenant(session, user["tenant_id"])
            yield session


@app.get("/documents")
async def documents(user: dict = Depends(get_current_user), session=Depends(get_db)):
    query = select(Document).where(Document.tenant_id == user["tenant_id"]).order_by(Document.id)
    result = await session.execute(query)
    return [{"id": doc.id, "title": doc.title, "content": doc.content} for doc in result.scalars()]


@app.get("/documents/{document_id}")
async def document(document_id: int, user: dict = Depends(get_current_user), session=Depends(get_db)):
    query = select(Document).where(Document.tenant_id == user["tenant_id"], Document.id == document_id)
    found = (await session.execute(query)).scalar_one_or_none()
    if found is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"id": found.id, "title": found.title, "content": found.content}


@app.post("/chat")
def chat(request: ChatRequest, user: dict = Depends(get_current_user), db=Depends(get_connection)):
    if user["role"] != "user":
        raise HTTPException(status_code=403, detail="Your role cannot use the chat")
    database.save_chat(db, user["tenant_id"], user["username"], request.message)
    return {"reply": f"Hi {user['username']}, you said: {request.message}"}


@app.get("/chats")
def chats(user: dict = Depends(get_current_user), db=Depends(get_connection)):
    return database.list_chats(db, user["tenant_id"])


@app.get("/slow/sync")
async def slow_sync():
    time.sleep(0.2)
    return {"mode": "sync"}


@app.get("/slow/async")
async def slow_async():
    await asyncio.sleep(0.2)
    return {"mode": "async"}
