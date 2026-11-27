import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from fitai.config import settings
from fitai.db import get_db
from fitai.models import Meal, MealItem, User, UserProfile
from fitai.schemas import (
    Credentials,
    DailySummary,
    FoodResult,
    MealCreate,
    MealResponse,
    NutritionTotals,
    ProfileResponse,
    ProfileUpdate,
    TokenResponse,
    UserResponse,
)
from fitai.security import create_access_token, get_current_user, hash_password, verify_password
from fitai.services.food_data import get_food, search_foods
from fitai.services.nutrition import per_portion, sum_nutrients

app = FastAPI(title="FitAI API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    connect_sources = [
        "'self'",
        "https://identitytoolkit.googleapis.com",
        "https://securetoken.googleapis.com",
        "https://www.googleapis.com",
        "https://firebaseinstallations.googleapis.com",
    ]
    if settings.firebase_auth_emulator_host and settings.environment.lower() != "production":
        connect_sources.append(f"http://{settings.firebase_auth_emulator_host}")
    firebase_frame_source = (
        f"https://{settings.firebase_auth_domain}" if settings.firebase_auth_domain else "https://*.firebaseapp.com"
    )
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        f"connect-src {' '.join(connect_sources)}; "
        f"frame-src 'self' {firebase_frame_source} https://*.firebaseapp.com; "
        "object-src 'none'; base-uri 'self'"
    )
    return response


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/config/firebase")
def firebase_config() -> dict[str, object]:
    config = settings.firebase_client_config
    emulator_url = (
        f"http://{settings.firebase_auth_emulator_host}"
        if settings.firebase_auth_emulator_host and settings.environment.lower() != "production"
        else None
    )
    return {"enabled": config is not None, "config": config, "emulatorUrl": emulator_url}


@app.post("/api/v1/auth/firebase/session", response_model=UserResponse)
def firebase_session(user: User = Depends(get_current_user)) -> User:
    if not settings.firebase_project_id:
        raise HTTPException(status_code=404, detail="Firebase Authentication is not enabled")
    return user


@app.post("/api/v1/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: Credentials, db: Session = Depends(get_db)) -> User:
    if settings.firebase_project_id:
        raise HTTPException(status_code=410, detail="Use Firebase Authentication to create an account")
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from None
    db.refresh(user)
    return user


@app.post("/api/v1/auth/login", response_model=TokenResponse)
def login(payload: Credentials, db: Session = Depends(get_db)) -> TokenResponse:
    if settings.firebase_project_id:
        raise HTTPException(status_code=410, detail="Use Firebase Authentication to sign in")
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return TokenResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_minutes * 60,
    )


@app.get("/api/v1/users/me", response_model=UserResponse)
def current_user(user: User = Depends(get_current_user)) -> User:
    return user


@app.get("/api/v1/users/me/profile", response_model=ProfileResponse)
def get_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = db.get(UserProfile, user.id)
    if profile is None:
        return ProfileResponse(
            display_name=None,
            height_cm=None,
            weight_kg=None,
            goal=None,
            activity_level=None,
            dietary_preferences=[],
            allergies=[],
            updated_at=user.created_at,
        )
    return ProfileResponse(
        display_name=profile.display_name,
        height_cm=profile.height_cm,
        weight_kg=profile.weight_kg,
        goal=profile.goal,
        activity_level=profile.activity_level,
        dietary_preferences=json.loads(profile.dietary_preferences),
        allergies=json.loads(profile.allergies),
        updated_at=profile.updated_at,
    )


@app.patch("/api/v1/users/me/profile", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key in {"dietary_preferences", "allergies"}:
            value = json.dumps(value)
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return get_profile(db, user)


@app.get("/api/v1/foods", response_model=list[FoodResult])
async def foods(q: str = Query(min_length=2, max_length=120), limit: int = Query(15, ge=1, le=25)):
    return await search_foods(q, limit)


@app.post("/api/v1/meals", response_model=MealResponse, status_code=status.HTTP_201_CREATED)
async def create_meal(
    payload: MealCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    meal = Meal(
        user_id=user.id,
        meal_type=payload.meal_type,
        logged_at=payload.logged_at or datetime.now(timezone.utc),
    )
    for item in payload.items:
        food = await get_food(item.fdc_id)
        try:
            nutrient_values = per_portion(food, item.portion_g)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        meal.items.append(
            MealItem(
                fdc_id=food.fdc_id,
                name=food.name,
                data_source=food.source,
                portion_g=item.portion_g,
                **nutrient_values,
            )
        )
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal


@app.get("/api/v1/meals", response_model=list[MealResponse])
def meals(
    on: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    start = datetime.combine(on, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return list(
        db.scalars(
            select(Meal)
            .options(selectinload(Meal.items))
            .where(Meal.user_id == user.id, Meal.logged_at >= start, Meal.logged_at < end)
            .order_by(Meal.logged_at)
        )
    )


@app.get("/api/v1/health/summary", response_model=DailySummary)
def daily_summary(
    on: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    day_meals = meals(on, db, user)
    items = [item for meal in day_meals for item in meal.items]
    return DailySummary(
        date=on.isoformat(),
        meals=day_meals,
        totals=sum_nutrients(items),
    )


WEB_ROOT = Path(__file__).parent / "static"
app.mount("/assets", StaticFiles(directory=WEB_ROOT), name="assets")


@app.get("/", include_in_schema=False)
def web_app():
    return FileResponse(WEB_ROOT / "index.html")
