import asyncio
import json
import logging
import time
import uuid

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select

import database
import llm
from async_db import Document, SessionLocal, set_tenant
from auth import create_access_token, decode_token, verify_password
from tasks import reindex_tenant

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("week7")
app = FastAPI(title="Week 7 Auth API")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


class ChatRequest(BaseModel):
    message: str


class NewUser(BaseModel):
    username: str
    password: str
    role: str = "viewer"


@app.middleware("http")
async def log_request(request: Request, call_next):
    start = time.perf_counter()
    request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:8])
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    log.info(json.dumps({
        "request_id": request_id,
        "user_id": getattr(request.state, "user_id", None),
        "tenant_id": getattr(request.state, "tenant_id", None),
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration_ms": round((time.perf_counter() - start) * 1000),
    }))
    return response


def send_welcome_email(username):
    log.info(f"[background] welcome email to {username} started")
    time.sleep(2)
    log.info(f"[background] welcome email sent to {username}")


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = database.get_user(form.username)
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    token = create_access_token({"sub": user["username"], "role": user["role"], "tenant_id": user["tenant_id"]})
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(request: Request, token: str = Depends(oauth2_scheme)):
    try:
        payload = decode_token(token)
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error)[4:], headers={"WWW-Authenticate": "Bearer"})
    user = database.get_user(payload.get("sub"))
    if user is None or user["tenant_id"] != payload.get("tenant_id"):
        raise HTTPException(status_code=401, detail="Invalid token", headers={"WWW-Authenticate": "Bearer"})
    request.state.user_id = user["username"]
    request.state.tenant_id = user["tenant_id"]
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


@app.post("/users", status_code=201)
def create_user(new_user: NewUser, tasks: BackgroundTasks, user: dict = Depends(get_current_user)):
    if new_user.role not in ["user", "viewer"]:
        raise HTTPException(status_code=400, detail="Role must be user or viewer")
    if database.get_user(new_user.username):
        raise HTTPException(status_code=409, detail="Username already exists")
    database.add_user(new_user.username, new_user.password, new_user.role, user["tenant_id"])
    tasks.add_task(send_welcome_email, new_user.username)
    return {"username": new_user.username, "tenant_id": user["tenant_id"]}


@app.post("/documents/reindex", status_code=202)
def reindex(user: dict = Depends(get_current_user)):
    job = reindex_tenant.delay(user["tenant_id"])
    return {"job_id": job.id, "tenant_id": user["tenant_id"]}


@app.post("/chat")
def chat(request: ChatRequest, user: dict = Depends(get_current_user), db=Depends(get_connection)):
    if user["role"] != "user":
        raise HTTPException(status_code=403, detail="Your role cannot use the chat")
    database.save_chat(db, user["tenant_id"], user["username"], request.message)
    return {"reply": f"Hi {user['username']}, {llm.ask_llm(request.message)}"}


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


@app.get("/health")
def health():
    db_status = "ok"
    try:
        with database.connect() as connection:
            connection.execute("SELECT 1")
    except Exception:
        db_status = "down"
    result = {"status": "ok", "db": db_status, "llm": llm.llm_status()}
    if "down" in result.values():
        result["status"] = "down"
        return JSONResponse(result, status_code=503)
    return result
