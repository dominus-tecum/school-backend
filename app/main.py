import os
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.routers import auth, schools, users, students, staff, attendance, comments, homework, teachers
from app.config import settings
from app.database import engine, Base
from app.models import *  # noqa: F401,F403 — ensure models register with Base
from app.routers import auth, schools, users, students, staff, attendance, comments, homework, teachers, topics, exams, fees, parents, kg, notifications, announcements, emergency, account, audit

# Schema is managed by Alembic — do not create_all here

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def audit_middleware(request: Request, call_next):
    """Record every POST / PUT / PATCH / DELETE under /api — who, what, when, result."""
    response = await call_next(request)
    try:
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/"):
            from app.database import SessionLocal
            from app.models.audit import AuditLog
            from app.models.user import User
            from app.utils.security import decode_token

            user_id = None
            auth = request.headers.get("authorization") or ""
            if auth.lower().startswith("bearer "):
                try:
                    payload = decode_token(auth.split(" ", 1)[1])
                    user_id = int(payload.get("sub"))
                except Exception:
                    user_id = None

            with SessionLocal() as db:
                username = None
                school_id = None
                if user_id:
                    u = db.query(User).filter(User.id == user_id).first()
                    if u:
                        username = u.username
                        school_id = u.school_id
                db.add(AuditLog(
                    school_id=school_id,
                    user_id=user_id,
                    username=username,
                    method=request.method,
                    path=request.url.path[:500],
                    status_code=response.status_code,
                    ip=(request.client.host if request.client else None),
                ))
                db.commit()
    except Exception as e:
        print("audit log failed:", e, flush=True)
    return response

# Routers
from app.routers import auth, schools, users, students, staff, attendance

app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(schools.router, prefix="/api/schools", tags=["Schools"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(students.router, prefix="/api/students", tags=["Students"])
app.include_router(staff.router, prefix="/api/staff", tags=["Staff"])
app.include_router(attendance.router, prefix="/api/attendance", tags=["Attendance"])
app.include_router(comments.router, prefix="/api", tags=["Comments"])
app.include_router(homework.router, prefix="/api/homework", tags=["Homework"])
app.include_router(teachers.router, prefix="/api/teachers", tags=["Teachers"])
app.include_router(topics.router, prefix="/api/topics", tags=["Topics"])
app.include_router(exams.router, prefix="/api/exams", tags=["Exams"])
app.include_router(fees.router, prefix="/api/fees", tags=["Fees"])
app.include_router(parents.router, prefix="/api/parents", tags=["Parents"])
app.include_router(kg.router, prefix="/api/kg", tags=["Kindergarten"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(announcements.router, prefix="/api/announcements", tags=["Announcements"])
app.include_router(account.router, prefix="/api/users", tags=["Account"])
app.include_router(emergency.router, prefix="/api", tags=["Emergency"])
app.include_router(audit.router, prefix="/api/audit-logs", tags=["Audit"])

# Static admin dashboard — mounted after the API routers
_admin_dir = os.path.join(os.path.dirname(__file__), "static", "admin")
os.makedirs(_admin_dir, exist_ok=True)
app.mount("/admin", StaticFiles(directory=_admin_dir, html=True), name="admin")


@app.get("/privacy", include_in_schema=False)
def privacy_page():
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "privacy.html"))


@app.get("/health", tags=["Health"])
def health():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }

# ---------- run DB migrations on startup ----------
import os as _os


@app.on_event("startup")
def _run_migrations():
    if os.getenv("RUN_MIGRATIONS", "1") != "1":
        return
    try:
        from alembic import command
        from alembic.config import Config
        from sqlalchemy import text
        from app.database import engine, SessionLocal
        from app.models.user import User, UserRole
        from app.utils.security import hash_password

        if os.getenv("RESET_DB") == "1" and engine.dialect.name == "postgresql":
            with engine.begin() as conn:
                conn.execute(text("DROP SCHEMA public CASCADE"))
                conn.execute(text("CREATE SCHEMA public"))
            print("RESET_DB: schema dropped", flush=True)

        cfg = Config("alembic.ini")
        command.upgrade(cfg, "head")
        print("Alembic: database at head", flush=True)

        with SessionLocal() as db:
            if db.query(User).count() == 0:
                pw = os.getenv("BOOTSTRAP_SUPERADMIN_PASSWORD", "change-me-now")
                db.add(User(
                    username="superadmin",
                    full_name="Super Admin",
                    hashed_password=hash_password(pw),
                    role=UserRole.SUPER_ADMIN,
                    is_active=True,
                ))
                db.commit()
                print("Bootstrap: superadmin created", flush=True)

            
    except Exception as e:
        print("Startup migration failed:", e, flush=True)