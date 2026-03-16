import csv
import json
import random
import os
from datetime import datetime, timedelta
import uuid

NUM_EVENTS = 1000

# Event Types
EVENT_TYPES = ["page_view", "add_to_cart", "checkout", "purchase"]


def _load_user_ids() -> list:
    users_csv = os.path.join(os.path.dirname(__file__), "..", "mock_data", "transactions", "users.csv")
    if os.path.exists(users_csv):
        with open(users_csv, newline="") as f:
            return [row["user_id"] for row in csv.DictReader(f)]
    return [str(uuid.uuid4()) for _ in range(200)]


# Users and Products (simulated IDs)
USER_IDS = _load_user_ids()
PRODUCT_IDS = [f"PROD_{str(uuid.uuid4())[:8]}" for _ in range(50)]


def generate_events(start_date: datetime, days: int = 1):
    events = []

    current_time = start_date
    end_time = start_date + timedelta(days=days)

    while current_time < end_time and len(events) < NUM_EVENTS:
        user_id = random.choice(USER_IDS)
        event_type = random.choices(EVENT_TYPES, weights=[60, 20, 10, 10], k=1)[0]

        event = {
            "event_id": str(uuid.uuid4()),
            "user_id": user_id,
            "event_type": event_type,
            "event_timestamp": current_time.isoformat(),
            "device_type": random.choice(["mobile", "desktop", "tablet"]),
            "session_id": str(uuid.uuid4()),
        }

        if event_type in ["add_to_cart", "purchase"]:
            event["product_id"] = random.choice(PRODUCT_IDS)
            event["price"] = round(random.uniform(10.0, 500.0), 2)

        events.append(event)

        # Increment time by random seconds (1 to 60)
        current_time += timedelta(seconds=random.randint(1, 60))

    return events


if __name__ == "__main__":
    output_dir = os.path.join(os.path.dirname(__file__), "..", "mock_data", "events")
    os.makedirs(output_dir, exist_ok=True)

    today = datetime.now()
    events = generate_events(today - timedelta(days=1), days=1)

    file_path = os.path.join(output_dir, f"events_{today.strftime('%Y%m%d')}.json")
    with open(file_path, "w") as f:
        json.dump(events, f, indent=2)

    print(f"Generated {len(events)} events in {file_path}")
