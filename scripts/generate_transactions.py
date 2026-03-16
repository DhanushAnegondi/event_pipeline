import csv
import random
import os
from datetime import datetime, timedelta
import uuid
from faker import Faker

fake = Faker()
NUM_TRANSACTIONS = 500

USER_IDS = [str(uuid.uuid4()) for _ in range(200)]
PRODUCT_NAMES = [
    "Laptop",
    "Mouse",
    "Keyboard",
    "Monitor",
    "Headphones",
    "Desk",
    "Chair",
    "Webcam",
    "Microphone",
    "Cable",
]
PRODUCT_IDS = [f"PROD_{str(uuid.uuid4())[:8]}" for _ in range(50)]


def generate_transactions(start_date: datetime, days: int = 1):
    transactions = []

    current_time = start_date
    end_time = start_date + timedelta(days=days)

    while current_time < end_time and len(transactions) < NUM_TRANSACTIONS:
        user_id = random.choice(USER_IDS)
        product_id = random.choice(PRODUCT_IDS)

        transaction = {
            "order_id": f"ORD_{str(uuid.uuid4())[:8]}",
            "user_id": user_id,
            "product_id": product_id,
            "quantity": random.randint(1, 5),
            "total_amount": round(random.uniform(20.0, 1500.0), 2),
            "order_date": current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": random.choice(
                ["completed", "completed", "completed", "refunded", "failed"]
            ),
        }

        transactions.append(transaction)
        current_time += timedelta(seconds=random.randint(30, 300))

    return transactions


def generate_users():
    users = []
    for uid in USER_IDS:
        users.append(
            {
                "user_id": uid,
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "email": fake.email(),
                "signup_date": fake.date_between(
                    start_date="-1y", end_date="today"
                ).strftime("%Y-%m-%d"),
            }
        )
    return users


if __name__ == "__main__":
    output_dir = os.path.join(
        os.path.dirname(__file__), "..", "mock_data", "transactions"
    )
    os.makedirs(output_dir, exist_ok=True)

    today = datetime.now()

    # Generate daily orders
    orders = generate_transactions(today - timedelta(days=1), days=1)
    orders_file = os.path.join(output_dir, f"orders_{today.strftime('%Y%m%d')}.csv")
    with open(orders_file, "w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "order_id",
                "user_id",
                "product_id",
                "quantity",
                "total_amount",
                "order_date",
                "status",
            ],
        )
        writer.writeheader()
        writer.writerows(orders)

    print(f"Generated {len(orders)} orders in {orders_file}")

    # Generate static users — always rewrite so user IDs stay consistent with orders
    users = generate_users()
    users_file = os.path.join(output_dir, "users.csv")
    with open(users_file, "w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "user_id",
                "first_name",
                "last_name",
                "email",
                "signup_date",
            ],
        )
        writer.writeheader()
        writer.writerows(users)
    print(f"Generated {len(users)} users in {users_file}")
