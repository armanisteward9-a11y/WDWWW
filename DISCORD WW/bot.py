"""
Discord Bot + Live Stats Dashboard
-----------------------------------
Runs a discord.py bot and a Flask API in the same process.
The Flask server exposes live bot stats (guild count, member count,
latency, uptime, command usage) which the dashboard frontend polls.

Setup:
    pip install -r requirements.txt
    export DISCORD_TOKEN="your-bot-token-here"
    python bot.py
"""

import os
import time
import threading
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

import discord
from discord.ext import commands
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN")
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
API_PORT = int(os.environ.get("API_PORT", 5000))
COMMAND_PREFIX = os.environ.get("COMMAND_PREFIX", "!")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("dashboard-bot")


# ---------------------------------------------------------------------------
# Shared, thread-safe stats store
# ---------------------------------------------------------------------------

@dataclass
class BotStats:
    """Central store of live stats. Bot thread writes, Flask thread reads."""
    start_time: float = field(default_factory=time.time)
    commands_run: int = 0
    command_history: list = field(default_factory=list)  # (name, timestamp)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def record_command(self, name: str):
        with self._lock:
            self.commands_run += 1
            self.command_history.append(
                {"name": name, "ts": datetime.now(timezone.utc).isoformat()}
            )
            # keep history bounded
            if len(self.command_history) > 50:
                self.command_history.pop(0)

    def recent_commands(self, limit: int = 10):
        with self._lock:
            return list(reversed(self.command_history[-limit:]))


stats = BotStats()


# ---------------------------------------------------------------------------
# Discord bot
# ---------------------------------------------------------------------------

intents = discord.Intents.default()
intents.members = True  # needed for accurate member counts
intents.message_content = True

bot = commands.Bot(command_prefix=COMMAND_PREFIX, intents=intents)


@bot.event
async def on_ready():
    log.info(f"Logged in as {bot.user} (id={bot.user.id})")
    log.info(f"Connected to {len(bot.guilds)} guild(s)")


@bot.event
async def on_command(ctx):
    stats.record_command(ctx.command.qualified_name if ctx.command else "unknown")


@bot.command(name="ping")
async def ping(ctx):
    await ctx.send(f"Pong! `{round(bot.latency * 1000)}ms`")


def get_live_stats() -> dict:
    """Snapshot of current bot state, safe to call from the Flask thread."""
    if not bot.is_ready():
        return {
            "online": False,
            "guild_count": 0,
            "member_count": 0,
            "latency_ms": None,
            "uptime_seconds": 0,
            "commands_run": stats.commands_run,
            "recent_commands": stats.recent_commands(),
        }

    total_members = sum(g.member_count or 0 for g in bot.guilds)

    return {
        "online": True,
        "bot_name": str(bot.user),
        "guild_count": len(bot.guilds),
        "member_count": total_members,
        "latency_ms": round(bot.latency * 1000, 1) if bot.latency else None,
        "uptime_seconds": round(time.time() - stats.start_time),
        "commands_run": stats.commands_run,
        "recent_commands": stats.recent_commands(),
        "guilds": [
            {"name": g.name, "members": g.member_count, "id": g.id}
            for g in sorted(bot.guilds, key=lambda g: g.member_count or 0, reverse=True)[:10]
        ],
    }


# ---------------------------------------------------------------------------
# Flask API (runs in a background thread)
# ---------------------------------------------------------------------------

app = Flask(__name__, static_folder="static", static_url_path="")
CORS(app)


@app.route("/api/stats")
def api_stats():
    return jsonify(get_live_stats())


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


def run_flask():
    # threaded=True lets it serve multiple dashboard clients concurrently
    app.run(host=API_HOST, port=API_PORT, threaded=True, use_reloader=False)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main():
    if not DISCORD_TOKEN:
        raise SystemExit(
            "Set the DISCORD_TOKEN environment variable before running the bot."
        )

    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    log.info(f"Dashboard API running at http://{API_HOST}:{API_PORT}")

    bot.run(DISCORD_TOKEN)


if __name__ == "__main__":
    main()
