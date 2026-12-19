import asyncio, os, secrets, sqlite3, time
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from cryptography.fernet import Fernet
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError

DB = os.getenv("DATABASE_PATH", "tgcon.sqlite3")
MASTER_KEY = os.getenv("MASTER_ENCRYPTION_KEY")
if not MASTER_KEY:
    raise RuntimeError("Set MASTER_ENCRYPTION_KEY to a Fernet key.")
fernet = Fernet(MASTER_KEY.encode())
PENDING = {}  # Single-process starter: live Telethon login clients.
LOCK = asyncio.Lock()
CODE_TTL = int(os.getenv("PAIRING_TTL_SECONDS", "600"))

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS pairings (
          code TEXT PRIMARY KEY, app_secret_hash TEXT NOT NULL, api_id INTEGER NOT NULL,
          api_hash_enc TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL,
          phone_code_hash TEXT, phone TEXT, session_enc TEXT
        )""")

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
    for item in list(PENDING.values()):
        try: await item["client"].disconnect()
        except Exception: pass

app = FastAPI(title="TG CON Authentication", lifespan=lifespan)

class PairRequest(BaseModel):
    api_id: int
    api_hash: str = Field(min_length=20, max_length=128)

class PairPoll(BaseModel):
    code: str
    app_secret: str

class CodeRequest(BaseModel):
    code: str
    phone: str = Field(min_length=5, max_length=32)

class VerifyRequest(BaseModel):
    code: str
    telegram_code: str = Field(min_length=1, max_length=32)
    password: str | None = None

def get_pair(code):
    with db() as c:
        row=c.execute("SELECT * FROM pairings WHERE code=?", (code,)).fetchone()
    if not row or time.time()-row["created"] > CODE_TTL:
        raise HTTPException(404, "Pairing code is invalid or expired.")
    return row

@app.get("/", response_class=HTMLResponse)
async def home():
    return HTMLResponse("""<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>TG CON</title>
<style>body{font:16px system-ui;max-width:430px;margin:12vh auto;padding:24px;color:#17202a}input,button{box-sizing:border-box;width:100%;padding:14px;margin:8px 0;border:1px solid #bbb;border-radius:8px}button{background:#171717;color:white;cursor:pointer}.hide{display:none}.muted{color:#667}</style></head><body>
<h2>TG CON</h2><p>Connect your Telegram account to your application.</p>
<section id='stage1'><label>Application pairing code</label><input id='pair' placeholder='Enter unique code' autocomplete='off'><button onclick='checkPair()'>Continue</button></section>
<section id='stage2' class='hide'><h3>Telegram account setup</h3><p>Only use this section if your saved Telegram session is disconnected.</p>
<input id='phone' placeholder='+234...' /><button onclick='sendCode()'>Send Telegram Code</button>
<input id='tgcode' placeholder='Telegram verification code' />
<input id='password' type='password' placeholder='Two-step verification password (if enabled)' />
<button onclick='verify()'>Verify and connect</button></section><p id='msg' class='muted'></p>
<script>
let code='';
async function post(path,data){let r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');return j}
async function checkPair(){try{code=document.getElementById('pair').value.trim().toUpperCase();await post('/web/validate',{code});document.getElementById('stage1').classList.add('hide');document.getElementById('stage2').classList.remove('hide');msg('Pairing code verified.');}catch(e){msg(e.message)}}
async function sendCode(){try{let j=await post('/web/send-code',{code,phone:phone.value.trim()});msg(j.message||'Telegram code sent.');}catch(e){msg(e.message)}}
async function verify(){try{let j=await post('/web/verify',{code,telegram_code:tgcode.value.trim(),password:password.value});msg(j.message||'Connected. Return to your deployment logs.');}catch(e){msg(e.message)}}
function msg(t){document.getElementById('msg').textContent=t}
</script></body></html>""")

@app.post("/v1/pair")
async def create_pair(body: PairRequest):
    code = "TG-" + secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8].upper()
    secret = secrets.token_urlsafe(32)
    with db() as c:
        c.execute("INSERT INTO pairings VALUES (?,?,?,?,?,?,?,?,?)",
          (code, secrets.token_hex(32), body.api_id, fernet.encrypt(body.api_hash.encode()).decode(),
           "waiting", time.time(), None, None, None))
    # Store the actual secret hash after deriving a stable digest.
    import hashlib
    with db() as c:
        c.execute("UPDATE pairings SET app_secret_hash=? WHERE code=?",
                  (hashlib.sha256(secret.encode()).hexdigest(), code))
    return {"code": code, "app_secret": secret, "expires_in": CODE_TTL, "auth_url": os.getenv("PUBLIC_BASE_URL","")}

def auth_row(code):
    row=get_pair(code)
    return row

@app.post("/web/validate")
async def validate(body: dict):
    row=auth_row(str(body.get("code","")).upper())
    if row["status"] not in ("waiting","code_sent","password_required","connected"):
        raise HTTPException(409,"This pairing is no longer available.")
    return {"valid": True}

@app.post("/web/send-code")
async def send_code(body: CodeRequest):
    code=body.code.upper()
    row=auth_row(code)
    if row["status"] not in ("waiting","code_sent","password_required"):
        raise HTTPException(409,"Pairing is not awaiting Telegram login.")
    async with LOCK:
        old=PENDING.pop(code,None)
        if old:
            try: await old["client"].disconnect()
            except Exception: pass
        api_hash=fernet.decrypt(row["api_hash_enc"].encode()).decode()
        client=TelegramClient(StringSession(), row["api_id"], api_hash)
        await client.connect()
        sent=await client.send_code_request(body.phone)
        PENDING[code]={"client":client,"phone_code_hash":sent.phone_code_hash,"phone":body.phone}
        with db() as c:
            c.execute("UPDATE pairings SET status='code_sent',phone_code_hash=?,phone=? WHERE code=?",
                      (sent.phone_code_hash,body.phone,code))
    return {"message":"Telegram verification code sent."}

@app.post("/web/verify")
async def verify(body: VerifyRequest):
    code=body.code.upper()
    row=auth_row(code)
    item=PENDING.get(code)
    if not item: raise HTTPException(409,"Request a Telegram code first.")
    client=item["client"]
    try:
        await client.sign_in(phone=item["phone"], code=body.telegram_code,
                             phone_code_hash=item["phone_code_hash"])
    except SessionPasswordNeededError:
        if not body.password:
            with db() as c: c.execute("UPDATE pairings SET status='password_required' WHERE code=?",(code,))
            raise HTTPException(401,"Two-step verification password required.")
        await client.sign_in(password=body.password)
    session=client.session.save()
    enc=fernet.encrypt(session.encode()).decode()
    with db() as c:
        c.execute("UPDATE pairings SET status='connected',session_enc=? WHERE code=?",(enc,code))
    await client.disconnect()
    PENDING.pop(code,None)
    return {"message":"Telegram connected. Your application can now continue."}

@app.post("/v1/poll")
async def poll(body: PairPoll):
    import hashlib
    row=auth_row(body.code.upper())
    if not secrets.compare_digest(row["app_secret_hash"],hashlib.sha256(body.app_secret.encode()).hexdigest()):
        raise HTTPException(401,"Invalid application credential.")
    if row["status"] == "connected":
        return {"status":"connected","session":fernet.decrypt(row["session_enc"].encode()).decode(),
                "api_id":row["api_id"],"api_hash":fernet.decrypt(row["api_hash_enc"].encode()).decode()}
    return {"status":row["status"]}

@app.post("/v1/consume")
async def consume(body: PairPoll):
    import hashlib
    row=auth_row(body.code.upper())
    if not secrets.compare_digest(row["app_secret_hash"],hashlib.sha256(body.app_secret.encode()).hexdigest()):
        raise HTTPException(401,"Invalid application credential.")
    if row["status"] != "connected": raise HTTPException(409,"Not connected yet.")
    with db() as c:
        c.execute("UPDATE pairings SET status='consumed',session_enc=NULL,api_hash_enc='' WHERE code=?",(body.code.upper(),))
    return {"status":"consumed"}
