import os
from datetime import datetime
from zoneinfo import ZoneInfo

from google.adk.agents import Agent


def get_current_time(timezone: str = "Asia/Kolkata") -> dict:
    """Get the current date and time in an IANA timezone, e.g. 'Europe/London'."""
    try:
        now = datetime.now(ZoneInfo(timezone))
    except Exception:
        return {"error": f"Unknown timezone: {timezone}"}
    return {"time": now.strftime("%A, %d %B %Y, %I:%M %p"), "timezone": timezone}


root_agent = Agent(
    name="voice_assistant",
    model=os.getenv("AGENT_MODEL", "gemini-3.8-live"),
    instruction=(
        "You are a friendly voice assistant. Keep replies short and conversational. "
        "Use get_current_time when asked about the date or time."
    ),
    tools=[get_current_time],
)
