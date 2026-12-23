"""Hybrid AI Metro Travel Assistant: Google Gemini 2.5 Flash + Data-Grounded Offline Engine."""
import os
import re
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args, **_kwargs):
        return False

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

from ai_engine.metro_data import STATION_MAP, STATIONS, compute_route_and_fare

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DEFAULT_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
LANG_NAMES = {"en": "English", "te": "Telugu", "hi": "Hindi"}
GREETING_RE = re.compile(r"^\s*(hi+|hello+|hey+|namaste|what'?s\s*up|good\s*(morning|afternoon|evening))(\s+\w+){0,2}[!.?]*\s*$", re.IGNORECASE)


class MetroTravelAssistant:
    """
    Uses Google Gemini 2.5 Flash grounded with live station/fare/facility context when an API key
    is configured (via .env or navbar AI Mode modal), and falls back seamlessly to an intent-aware
    offline Hyderabad Metro engine.
    """

    def __init__(self) -> None:
        self.api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.model_name: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.last_error: str | None = None

    def configure(self, api_key: str | None = None, model_name: str | None = None) -> dict[str, Any]:
        if api_key is not None:
            self.api_key = api_key.strip()
        if model_name:
            self.model_name = model_name.strip()
        self.last_error = None
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        gemini_ready = bool(self.api_key and genai is not None)
        return {
            "active_mode": "gemini" if gemini_ready else "offline_assistant",
            "gemini_configured": gemini_ready,
            "gemini_model": self.model_name,
            "sdk_installed": genai is not None,
            "last_error": self.last_error,
        }

    def _extract_grounding(self, query: str) -> str:
        low = query.lower()
        mentioned = [s["id"] for s in STATIONS if s["id"].replace("_", " ") in low or s["name"].lower().split(" (")[0] in low]
        lines = ["Hyderabad Metro Reference Context: Operating hours 06:00 AM - 11:00 PM; Fares Rs.15-60; Smart Card saves 10%."]
        if len(mentioned) >= 2:
            rt = compute_route_and_fare(mentioned[0], mentioned[1])
            lines.append(
                f"Computed Route: {rt['origin']} -> {rt['destination']} | Distance: {rt['distance_km']} km | "
                f"Time: ~{rt['estimated_minutes']} mins | Token: Rs.{rt['fare_inr']} | Smart Card: Rs.{rt['smart_card_fare_inr']} | "
                f"Interchange: {rt['interchange_station']}."
            )
        for sid in mentioned[:2]:
            st = STATION_MAP[sid]
            lines.append(
                f"Station {st['name']} ({st['line']}): Facilities={', '.join(st['facilities'])}; "
                f"Exits={' | '.join(st['indoor_guide']['exits'])}."
            )
        return "\n".join(lines)

    def reply(
        self,
        query: str,
        language: str = "en",
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        q = query.strip()
        low = q.lower()
        lang_code = language if language in LANG_NAMES else "en"

        if any(p in low for p in ("is ai working", "ai working", "which model", "offline mode", "api key")):
            st = self.get_status()
            if st["gemini_configured"]:
                note = f" Last API note: {st['last_error']}" if st["last_error"] else " Gemini API key is loaded."
                return {
                    "reply": f"AI Status: Live Gemini mode ({st['gemini_model']}).{note} Click 'AI Mode' in the top bar anytime to change keys or models.",
                    "provider": "system_status",
                    "language": lang_code,
                }
            return {
                "reply": (
                    "AI Status: Running in Offline Metro Knowledge Engine (no Gemini API key configured yet).\n"
                    "- Offline mode answers exact route/fare queries (e.g., 'Miyapur to HITEC City'), station facilities, timings, and crowd advice.\n"
                    "- Click 'AI Mode' in the top-right navbar to add a free Google AI Studio key for full conversational Gemini 2.5 Flash in English, Telugu, or Hindi."
                ),
                "provider": "system_status",
                "language": lang_code,
            }

        if self.api_key and genai is not None:
            grounding = self._extract_grounding(q)
            hist_str = ""
            if history:
                hist_str = "\n".join(f"{m.get('role', 'user').upper()}: {str(m.get('text', ''))[:240]}" for m in history[-4:])
            prompt = f"{grounding}\n\n{hist_str}\n\nCommuter Query (respond concisely in {LANG_NAMES[lang_code]}): {q}"

            client = genai.Client(api_key=self.api_key)
            candidates = [self.model_name] + [m for m in DEFAULT_MODELS if m != self.model_name]
            for model in candidates:
                try:
                    resp = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=(
                                "You are SmartMetro AI, a helpful Hyderabad Metro travel assistant. "
                                "Use the provided grounding facts for fares, interchanges, and facilities. "
                                "Keep responses concise, friendly, and directly in the requested language."
                            ),
                            temperature=0.3,
                        ),
                    )
                    if resp.text and resp.text.strip():
                        self.model_name = model
                        self.last_error = None
                        return {"reply": resp.text.strip(), "provider": f"gemini ({model})", "language": lang_code}
                except Exception as exc:
                    self.last_error = str(exc)[:220]
                    if "API_KEY_INVALID" in self.last_error or "401" in self.last_error:
                        break

        return {
            "reply": self._offline_reply(q, lang_code),
            "provider": "offline_assistant",
            "language": lang_code,
        }

    @staticmethod
    def _offline_reply(query: str, lang_code: str) -> str:
        low = query.lower()

        if GREETING_RE.match(low):
            return (
                "Hello! I'm SmartMetro Assistant (Offline Engine).\n"
                "Try asking:\n"
                "- 'Miyapur to HITEC City fare?'\n"
                "- 'Facilities at Ameerpet'\n"
                "- 'First and last train timings?'\n"
                "(Add a free Gemini key via 'AI Mode' in the navbar for full multilingual AI conversation.)"
            )

        mentioned = [s["id"] for s in STATIONS if s["id"].replace("_", " ") in low or s["name"].lower().split(" (")[0] in low]
        if len(mentioned) >= 2:
            rt = compute_route_and_fare(mentioned[0], mentioned[1])
            return (
                f"Route: {rt['origin']} -> {rt['destination']}\n"
                f"- Distance: {rt['distance_km']} km | Est. Time: ~{rt['estimated_minutes']} mins\n"
                f"- Token Fare: Rs.{rt['fare_inr']} (Smart Card: Rs.{rt['smart_card_fare_inr']})\n"
                f"- Interchange: {rt['interchange_station']}"
            )

        if len(mentioned) == 1:
            st = STATION_MAP[mentioned[0]]
            return (
                f"{st['name']} ({st['line']})\n"
                f"- Facilities: {', '.join(st['facilities'])}\n"
                f"- Exits: {' | '.join(st['indoor_guide']['exits'])}"
            )

        if any(w in low for w in ("timing", "first train", "last train", "open", "hours")):
            return "Metro trains run daily from 06:00 AM to 11:00 PM (frequency: 3-5 mins during peak rush, 7-8 mins off-peak)."
        if any(w in low for w in ("lost", "found", "bag", "wallet", "phone")):
            return "Lost an item? Open the 'Lost & Found' tab to submit a report, or visit the Lost & Found Desk at Ameerpet or MGBS."
        if any(w in low for w in ("fare", "ticket", "price", "card", "pass")):
            return "Fares range from Rs.15 to Rs.60 by distance. Metro Smart Cards save 10% and skip queues. Name any two stations (e.g., 'Miyapur to HITEC City') for exact fare!"
        if any(w in low for w in ("crowd", "peak", "busy", "rush")):
            return "Peak weekday rush occurs 08:30-10:30 AM and 05:30-08:00 PM at Ameerpet, HITEC City, and Raidurg. Use the Crowd Predictor tab for live ML hourly forecasts."

        return (
            "I'm specialized in metro routes, fares, station facilities, crowd peaks, and Lost & Found—I didn't spot a metro station or topic in that message.\n"
            "Try asking: 'Miyapur to HITEC City', 'Ameerpet facilities', or 'peak crowd hours'."
        )
