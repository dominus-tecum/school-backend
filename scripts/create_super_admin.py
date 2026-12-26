from app.database import SessionLocal
from app.models.user import User, UserRole
from app.utils.security import hash_password

db = SessionLocal()

if db.query(User).filter(User.username == "superadmin").first():
    print("superadmin already exists")
else:
    db.add(User(
        school_id=None,
        username="superadmin",
        full_name="Platform Owner",
        hashed_password=hash_password("change-me-now"),
        role=UserRole.SUPER_ADMIN,
        is_active=True,
    ))
    db.commit()
    print("superadmin created")

db.close()