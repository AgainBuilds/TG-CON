# TG CON — Telegram authentication bridge

A central pairing website and asynchronous Python SDK. Developers run their own program on Railway/Render, copy a short-lived code from deployment logs, authenticate on the TG CON website, and receive a Telethon client.

## Important architecture notes

- Each developer supplies their own Telegram `API_ID` and `API_HASH` as environment variables to their own app. They are sent over HTTPS to TG CON for the login operation and held encrypted in the database while pairing is pending.
- Telegram session strings are encrypted at rest and delivered only to the matching app using its random per-pairing secret.
- The SDK uses the developer's existing asyncio event loop. `await TelegramAuth().connect()` waits asynchronously; it does not call `asyncio.run()` or block the event loop.
- This starter currently uses in-memory Telethon login clients and SQLite. Run one server process/replica with persistent storage. It is a functional prototype, not a hardened multi-replica production service. For public multi-user deployment, replace SQLite with PostgreSQL, move login state to a shared session service, add rate limiting, abuse controls, audit logging, deletion/revocation, and stronger operational monitoring.

## Deploy the central server

1. Push this repository to the TG CON GitHub repository.
2. Create a Railway service from the repository.
3. Set `PUBLIC_BASE_URL` to the public HTTPS URL of the service.
4. Generate a Fernet key and set `MASTER_ENCRYPTION_KEY`.
5. Attach a persistent volume and set `DATABASE_PATH=/data/tgcon.sqlite3`.
6. Use one replica for this prototype.

Generate a Fernet key locally:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Developer app setup

Install the SDK from the TG CON repository (or copy the ``againbuilds_telegram.py` package into the developer's project), and set:

```env
TG_CON_AUTH_URL=https://YOUR-TG-CON-DOMAIN
TG_CON_API_ID=your_api_id
TG_CON_API_HASH=your_api_hash
```

Then:

```python
import asyncio
from againbuilds_telegram import TelegramAuth

async def run_my_program(client):
    # Put the developer's Telegram work here.
    print("Telegram is ready")

async def main():
    telegram = TelegramAuth()
    client = await telegram.connect()
    try:
        await run_my_program(client)
    finally:
        await telegram.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
```

The `asyncio.run()` above belongs to the developer's application entry point, not the SDK. If their program already has an event loop, call `await telegram.connect()` from it.

## Current limitations

- One server process only: active Telethon login clients are held in memory.
- Pairing codes expire after `PAIRING_TTL_SECONDS`.
- A connected session is delivered once and removed from the database after consumption.
- The website currently asks for phone number, Telegram login code, and optional 2FA password.
- The prototype does not yet include an account-disconnected reauthentication flow, admin dashboard, CAPTCHA, per-IP throttling, or automated cleanup job.
- Do not expose this publicly until the hardening items above are implemented and tested. Protect the server encryption key and database backups. Never commit `.env`, API hashes, or session strings.

## Security

Use HTTPS only. Keep the encryption key outside the repository. Treat API hashes, pairing secrets, Telegram login codes, 2FA passwords, and session strings as sensitive. Revoke sessions from Telegram's active sessions settings if compromise is suspected.
