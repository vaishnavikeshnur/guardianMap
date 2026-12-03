import json
from app.core.database import SessionLocal
from app.models.models import TrustedContact, User

db = SessionLocal()

try:
    contacts = db.query(TrustedContact).all()
    data = []

    for contact in contacts:
        user = db.query(User).filter(User.id == contact.user_id).first()

        if user:
            data.append(
                {
                    "email": user.email,
                    "name": contact.name,
                    "relation": contact.relation,
                    "phone": contact.phone,
                }
            )

    with open("trusted_contacts_backup.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

    print(f"Exported {len(data)} contacts with account emails.")

finally:
    db.close()
