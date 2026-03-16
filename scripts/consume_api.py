import requests
import json
import os
from datetime import datetime

API_URL = "http://localhost:8000/events/stream?batch_size=500"
OUTPUT_DIR = os.path.join(
    os.path.dirname(__file__), "..", "mock_data", "events_realtime"
)


def fetch_and_save_events():
    """Polls the API and saves the micro-batch to the landing zone."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    try:
        response = requests.get(API_URL)
        response.raise_for_status()
        events = response.json()

        # Use timestamp block to guarantee idempotency and no overwriting
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(OUTPUT_DIR, f"events_rt_{timestamp_str}.json")

        with open(file_path, "w") as f:
            json.dump(events, f, indent=2)

        print(
            f"[{datetime.now().isoformat()}] Successfully fetched and saved "
            f"{len(events)} events to {file_path}"
        )

    except requests.exceptions.RequestException as e:
        print(f"Error fetching from API: {e}")
        raise


if __name__ == "__main__":
    fetch_and_save_events()
