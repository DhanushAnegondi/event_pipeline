import csv
import os
import random
import uuid
import time
from datetime import datetime
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="Real-Time Event Stream API")


def _load_user_ids() -> list:
    users_csv = os.path.join(os.path.dirname(__file__), "..", "mock_data", "transactions", "users.csv")
    if os.path.exists(users_csv):
        with open(users_csv, newline="") as f:
            return [row["user_id"] for row in csv.DictReader(f)]
    return [f"user_{i}" for i in range(1, 201)]


USER_IDS = _load_user_ids()
PRODUCT_IDS = [f"PROD_{i}" for i in range(1, 51)]
EVENT_TYPES = ["page_view", "add_to_cart", "checkout", "purchase"]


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


@app.get("/events/stream", response_model=List[Event])
def get_event_stream(batch_size: int = 100):
    """
    Simulates a real-time event stream.
    A consumer polls this endpoint and pulls the latest `batch_size` events.
    """
    # Simulate slight processing delay for realism
    time.sleep(random.uniform(0.1, 0.5))

    events = [generate_random_event() for _ in range(batch_size)]
    return events


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    # To run: uvicorn scripts.mock_api:app --reload
    uvicorn.run(app, host="0.0.0.0", port=8000)
