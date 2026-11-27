from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    height_cm: Decimal | None = Field(default=None, ge=50, le=260)
    weight_kg: Decimal | None = Field(default=None, ge=2, le=500)
    goal: Literal[
        "weight_management",
        "muscle_building",
        "fat_reduction",
        "general_fitness",
        "endurance",
        "healthy_eating",
        "habit_formation",
    ] | None = None
    activity_level: Literal["sedentary", "light", "moderate", "high"] | None = None
    dietary_preferences: list[str] = Field(default_factory=list, max_length=20)
    allergies: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("dietary_preferences", "allergies")
    @classmethod
    def validate_labels(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value or len(value) > 80 for value in cleaned):
            raise ValueError("Entries must be between 1 and 80 characters")
        return cleaned


class ProfileResponse(BaseModel):
    display_name: str | None
    height_cm: Decimal | None
    weight_kg: Decimal | None
    goal: str | None
    activity_level: str | None
    dietary_preferences: list[str]
    allergies: list[str]
    updated_at: datetime


class FoodResult(BaseModel):
    fdc_id: int
    name: str
    data_type: str
    calories_per_100g: Decimal | None = None
    protein_per_100g: Decimal | None = None
    carbohydrates_per_100g: Decimal | None = None
    fat_per_100g: Decimal | None = None
    source: str = "USDA FoodData Central"


class MealItemCreate(BaseModel):
    fdc_id: int = Field(gt=0)
    portion_g: Decimal = Field(gt=0, le=5000)


class MealCreate(BaseModel):
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]
    items: list[MealItemCreate] = Field(min_length=1, max_length=30)
    logged_at: datetime | None = None


class MealItemResponse(BaseModel):
    fdc_id: int
    name: str
    data_source: str
    portion_g: Decimal
    calories_kcal: Decimal
    protein_g: Decimal
    carbohydrates_g: Decimal
    fat_g: Decimal

    model_config = ConfigDict(from_attributes=True)


class MealResponse(BaseModel):
    id: str
    meal_type: str
    logged_at: datetime
    items: list[MealItemResponse]

    model_config = ConfigDict(from_attributes=True)


class NutritionTotals(BaseModel):
    calories_kcal: Decimal
    protein_g: Decimal
    carbohydrates_g: Decimal
    fat_g: Decimal


class DailySummary(BaseModel):
    date: str
    meals: list[MealResponse]
    totals: NutritionTotals
