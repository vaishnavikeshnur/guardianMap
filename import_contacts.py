import json
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.models import User, TrustedContact
from app.core.database import Base

database_url = os.environ["RENDER_DATABASE_URL"]

database_url = database_url.replace("postgres://", "postgresql://", 1)

engine = create_engine(database_url, connect_args={"sslmode": "require"})

Session = sessionmaker(bind=engine)
db = Session()

try:
    with open("trusted_contacts_backup.json", "r", encoding="utf-8") as file:
        contacts = json.load(file)

    imported = 0
    skipped = 0

    for item in contacts:
        user = db.query(User).filter(User.email == "pooja@gmail.com").first()

        if not user:
            print("Account not found:", item["email"])
            skipped += 1
            continue

        existing = (
            db.query(TrustedContact)
            .filter(
                TrustedContact.user_id == user.id, TrustedContact.phone == item["phone"]
            )
            .first()
        )

        if existing:
            skipped += 1
            continue

        db.add(
            TrustedContact(
                user_id=user.id,
                name=item["name"],
                relation=item["relation"],
                phone=item["phone"],
            )
        )
        imported += 1

    db.commit()
    print("Imported:", imported)
    print("Skipped:", skipped)

    print("\nAccounts currently in Render PostgreSQL:")

    users = db.query(User).all()

    for user in users:
        print(f"ID: {user.id} | Email: {user.email}")

finally:
    db.close()
    engine.dispose()
