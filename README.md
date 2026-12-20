TG CON

Telegram Authentication Bridge for Developers

TG CON makes it easier to integrate Telegram authentication into your Python applications.

Instead of building your own Telegram authentication and session-transfer infrastructure, you can use the TG CON SDK to connect a Telegram account to your application.

1. Requirements

Before getting started, you need:

- Python 3.10 or later.
- A Telegram API ID.
- A Telegram API Hash.
- An internet connection.
- A TG CON account authentication flow.

2. Get Your Telegram API Credentials

TG CON requires your own Telegram API credentials.

Follow these steps:

1. Visit the official Telegram API development portal: https://my.telegram.org
2. Log in using your Telegram phone number.
3. Complete the Telegram verification.
4. Open API development tools.
5. Create an application if you haven't already.
6. Copy your:
   - "api_id"
   - "api_hash"

Keep these credentials private. Do not publish them or commit them to a public repository.

3. Install the TG CON SDK

Install the SDK directly from GitHub:

pip install git+https://github.com/AgainBuilds/TG-CON.git

This installs the connector required to communicate with the TG CON authentication server.

4. Configure Environment Variables

Your application needs three environment variables:

TG_CON_AUTH_URL=https://tg-con-nen.up.railway.app
TG_CON_API_ID=YOUR_TELEGRAM_API_ID
TG_CON_API_HASH=YOUR_TELEGRAM_API_HASH

Replace the placeholders with your actual Telegram API credentials.

Never hardcode your API credentials into publicly accessible source code.

Where should you host your application?

We recommend Railway.

Railway makes it straightforward to deploy Python applications, configure environment variables, and keep your application running.

Visit: https://railway.com

You can also use another hosting provider that supports Python applications and environment variables.

On Railway:

1. Create or open your project.
2. Deploy your Python application.
3. Open your service's Variables section.
4. Add the three TG CON environment variables.
5. Redeploy your application if necessary.

5. Connect Your Telegram Account

Once the SDK is installed and your environment variables are configured, import the connector:

from againbuilds_telegram import TelegramAuth

Use this function in your application:

from againbuilds_telegram import TelegramAuth

async def connect_telegram():
    telegram_auth = TelegramAuth()

    client = await telegram_auth.connect()

    return telegram_auth, client

When called, the connector initiates the TG CON authentication process.

Follow the pairing instructions provided by the connector to authorize your Telegram account.

After successful authentication, your application receives an authorized Telethon client.

6. Complete Integration Example

Here is a complete example:

import asyncio
from againbuilds_telegram import TelegramAuth


async def main():
    telegram_auth = TelegramAuth()

    try:
        client = await telegram_auth.connect()

        print("Telegram connected successfully!")

        account = await client.get_me()

        print("Connected account:", account.username or account.id)

        # Put your Telegram application logic here.

    finally:
        await telegram_auth.disconnect()


if __name__ == "__main__":
    asyncio.run(main())

If your application already has an active asynchronous event loop, do not use "asyncio.run()" again. Call the connector from your existing async function instead.

7. What Happens After Connection?

Once authentication succeeds, the connector returns a Telethon client.

You can use this client to implement your own Telegram functionality, subject to Telegram's rules and permissions.

For example:

await client.send_message(
    "me",
    "Connected successfully through TG CON!"
)

The example sends a message to the authenticated account's Saved Messages.

You are responsible for implementing your application's functionality.

TG CON handles authentication and connection; it does not automatically send messages, join groups, or execute your application's business logic.

8. Important Notes

- Each developer must configure their own Telegram API credentials.
- Keep API credentials and session information private.
- Do not expose authentication codes or session strings in logs.
- Disconnect the client cleanly when your application shuts down.
- Do not use Telegram automation to spam, harass, or violate Telegram's terms.

9. Links

Resource| Link
Telegram API credentials| https://my.telegram.org
Railway hosting| https://railway.com
TG CON GitHub repository| https://github.com/AgainBuilds/TG-CON
Python| https://www.python.org

---

TG CON

Built by AgainBuilds.

Telegram authentication, simplified.
