import csv
import os
import random
import uuid
import time
from collections import deque
from datetime import datetime, timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="Real-Time Event Stream API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def _load_user_ids() -> list:
    users_csv = os.path.join(os.path.dirname(__file__), "..", "mock_data", "transactions", "users.csv")
    if os.path.exists(users_csv):
        with open(users_csv, newline="") as f:
            return [row["user_id"] for row in csv.DictReader(f)]
    return [f"user_{i}" for i in range(1, 201)]


USER_IDS = _load_user_ids()
PRODUCT_IDS = [f"PROD_{i}" for i in range(1, 51)]
EVENT_TYPES = ["page_view", "add_to_cart", "checkout", "purchase"]

# In-memory accumulator — max 10,000 events (~2 MB). Oldest dropped on overflow.
# Module-level (not startup handler) so TestClient picks it up on import.
_accumulator: deque = deque(maxlen=10_000)


class Event(BaseModel):
    event_id: str
    user_id: str
    event_type: str
    event_timestamp: str
    device_type: str
    session_id: str
    product_id: Optional[str] = None
    price: Optional[float] = None


def generate_random_event() -> dict:
    event_type = random.choices(EVENT_TYPES, weights=[60, 20, 10, 10], k=1)[0]

    event = {
        "event_id": str(uuid.uuid4()),
        "user_id": random.choice(USER_IDS),
        "event_type": event_type,
        "event_timestamp": datetime.now().isoformat(),
        "device_type": random.choice(["mobile", "desktop", "tablet"]),
        "session_id": str(uuid.uuid4()),
    }

    if event_type in ["add_to_cart", "purchase"]:
        event["product_id"] = random.choice(PRODUCT_IDS)
        event["price"] = round(random.uniform(10.0, 500.0), 2)

    return event


# Seed 200 events so /kpis returns data immediately on startup
for _i in range(200):
    _accumulator.append(generate_random_event())


@app.get("/events/stream", response_model=List[Event])
def get_event_stream(batch_size: int = 100):
    """
    Simulates a real-time event stream.
    A consumer polls this endpoint and pulls the latest `batch_size` events.
    """
    # Simulate slight processing delay for realism
    time.sleep(random.uniform(0.1, 0.5))

    events = [generate_random_event() for _ in range(batch_size)]
    _accumulator.extend(events)
    return events


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/kpis")
def get_kpis():
    """Aggregate accumulated events into KPI metrics for the demo dashboard."""
    today = datetime.now().date()
    last_7 = [today - timedelta(days=i) for i in range(6, -1, -1)]  # oldest → newest

    dau_users = {str(d): set() for d in last_7}
    revenue_totals = {str(d): 0.0 for d in last_7}
    funnel = {"page_view": 0, "add_to_cart": 0, "checkout": 0, "purchase": 0}

    for event in _accumulator:
        etype = event.get("event_type", "")
        if etype in funnel:
            funnel[etype] += 1

        try:
            # All events use datetime.now().isoformat() — naive local timestamps
            event_date = str(datetime.fromisoformat(event["event_timestamp"]).date())
        except (KeyError, ValueError):
            continue

        if event_date in dau_users:
            dau_users[event_date].add(event.get("user_id", ""))

        if etype == "purchase" and event.get("price") is not None:
            if event_date in revenue_totals:
                revenue_totals[event_date] += event["price"]

    return {
        "dau": [{"date": d, "users": len(dau_users[d])} for d in sorted(dau_users)],
        "funnel": funnel,
        "revenue": [
            {"date": d, "amount": round(revenue_totals[d], 2)}
            for d in sorted(revenue_totals)
        ],
    }


if __name__ == "__main__":
    import uvicorn

    # To run: uvicorn scripts.mock_api:app --reload
    uvicorn.run(app, host="0.0.0.0", port=8000)
