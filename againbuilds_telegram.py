
"""TG CON asynchronous Telegram authentication SDK."""

import asyncio
import os

import httpx
from telethon import TelegramClient
from telethon.sessions import StringSession


class TelegramAuth:
    """Connect a developer's application to TG CON."""

    def __init__(
        self,
        auth_url=None,
        api_id=None,
        api_hash=None,
        poll_interval=3,
        timeout=None,
    ):
        self.auth_url = (
            auth_url or os.environ["TG_CON_AUTH_URL"]
        ).rstrip("/")

        self.api_id = int(
            api_id or os.environ["TG_CON_API_ID"]
        )

        self.api_hash = (
            api_hash or os.environ["TG_CON_API_HASH"]
        )

        self.poll_interval = poll_interval
        self.timeout = timeout
        self.code = None
        self.app_secret = None
        self.client = None

    async def connect(self):
        async with httpx.AsyncClient(timeout=20) as http:

            # Request a unique pairing code from TG CON.
            response = await http.post(
                f"{self.auth_url}/v1/pair",
                json={
                    "api_id": self.api_id,
                    "api_hash": self.api_hash,
                },
            )
            response.raise_for_status()

            data = response.json()

            self.code = data["code"]
            self.app_secret = data["app_secret"]

            # Display the code in the developer's deployment logs.
            print("\n========== TG CON ==========")
            print(f"Pairing code: {self.code}")
            print(f"Open: {data.get('auth_url') or self.auth_url}")
            print("Enter the code on the TG CON website.")
            print("============================\n", flush=True)

            started = asyncio.get_running_loop().time()

            # Wait for the user to complete Telegram authentication.
            while True:

                if (
                    self.timeout
                    and asyncio.get_running_loop().time() - started
                    > self.timeout
                ):
                    raise TimeoutError(
                        "TG CON authentication timed out."
                    )

                try:
                    poll = await http.post(
                        f"{self.auth_url}/v1/poll",
                        json={
                            "code": self.code,
                            "app_secret": self.app_secret,
                        },
                    )
                    poll.raise_for_status()
                    result = poll.json()

                except httpx.HTTPError:
                    await asyncio.sleep(self.poll_interval)
                    continue

                if result["status"] == "connected":

                    self.client = TelegramClient(
                        StringSession(result["session"]),
                        result["api_id"],
                        result["api_hash"],
                    )

                    await self.client.connect()

                    if not await self.client.is_user_authorized():
                        raise RuntimeError(
                            "TG CON returned an unauthorized session."
                        )

                    # Tell TG CON that the session has been received.
                    consumed = await http.post(
                        f"{self.auth_url}/v1/consume",
                        json={
                            "code": self.code,
                            "app_secret": self.app_secret,
                        },
                    )
                    consumed.raise_for_status()

                    print(
                        "TG CON: Telegram authentication successful.",
                        flush=True,
                    )

                    return self.client

                if result["status"] in (
                    "expired",
                    "consumed",
                    "revoked",
                ):
                    raise RuntimeError(
                        f"TG CON pairing ended: {result['status']}"
                    )

                await asyncio.sleep(self.poll_interval)

    async def disconnect(self):
        if self.client and self.client.is_connected():
            await self.client.disconnect()
