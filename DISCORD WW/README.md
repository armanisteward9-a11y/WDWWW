# Discord Bot Live Stats Dashboard

A discord.py bot with an embedded Flask API and a live-updating web dashboard.
The dashboard shows server count, member count, latency, uptime, and recent
command activity — refreshing automatically every 3 seconds.

## How it works

The Flask API runs **in the same process** as the bot, in a background
thread. This means it reads the bot's live in-memory state directly
(`bot.guilds`, `bot.latency`, etc.) with no database, no file syncing, and
no extra moving parts.

```
bot.py               <- discord.py bot + Flask API (run this)
static/index.html    <- dashboard frontend (served by Flask automatically)
requirements.txt
```

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Get a bot token from the [Discord Developer Portal](https://discord.com/developers/applications)
   (Bot tab → Reset Token). Make sure to enable the **Server Members Intent**
   and **Message Content Intent** under Privileged Gateway Intents, since the
   bot code requests both.

3. Set your token as an environment variable:
   ```bash
   export DISCORD_TOKEN="your-token-here"
   ```

4. Run it:
   ```bash
   python bot.py
   ```

5. Open the dashboard:
   ```
   http://localhost:5000
   ```

## Configuration

All configurable via environment variables:

| Variable          | Default   | Description                        |
|--------------------|-----------|-------------------------------------|
| `DISCORD_TOKEN`    | required  | Your bot's token                    |
| `API_HOST`         | `0.0.0.0` | Host the dashboard binds to         |
| `API_PORT`         | `5000`    | Port the dashboard binds to         |
| `COMMAND_PREFIX`   | `!`       | Bot command prefix                  |

## Extending it

- **Add more stats**: update `get_live_stats()` in `bot.py` — anything you
  add to the returned dict automatically becomes available to the frontend.
- **Add commands**: use `@bot.command()` as normal; every command is
  auto-logged to the "Recent Commands" panel via the `on_command` listener.
- **Deploy it**: since the API binds to `0.0.0.0`, you can put this behind
  nginx/Caddy, or run it on a host like Railway/Render — just make sure the
  bot process (not just the web port) stays running, since the dashboard
  depends on the live bot instance.
- **Auth**: this dashboard has no login/auth by default (stats-only, public
  read endpoint). If you later add config-editing features, put an auth
  layer in front of any `POST`/write routes before exposing it publicly.

## Test command

The bot includes a `!ping` command so you can verify command logging and
latency stats show up correctly on the dashboard right away.
