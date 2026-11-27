from decimal import Decimal
from decimal import InvalidOperation
from typing import Any

import httpx
from fastapi import HTTPException

from fitai.config import settings
from fitai.schemas import FoodResult

NUTRIENT_IDS = {1008: "calories_per_100g", 1003: "protein_per_100g", 1005: "carbohydrates_per_100g", 1004: "fat_per_100g"}


def parse_food(data: dict[str, Any]) -> FoodResult:
    nutrients: dict[str, Decimal] = {}
    try:
        if not isinstance(data, dict) or not isinstance(data.get("foodNutrients", []), list):
            raise ValueError("Invalid food response")
        for nutrient in data.get("foodNutrients", []):
            if not isinstance(nutrient, dict):
                raise ValueError("Invalid nutrient record")
            target = NUTRIENT_IDS.get(nutrient.get("nutrientId"))
            value = nutrient.get("value")
            if target and value is not None:
                nutrients[target] = Decimal(str(value))
        return FoodResult(
            fdc_id=int(data["fdcId"]),
            name=data.get("description", "Unnamed food"),
            data_type=data.get("dataType", "unknown"),
            calories_per_100g=nutrients.get("calories_per_100g"),
            protein_per_100g=nutrients.get("protein_per_100g"),
            carbohydrates_per_100g=nutrients.get("carbohydrates_per_100g"),
            fat_per_100g=nutrients.get("fat_per_100g"),
        )
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise HTTPException(status_code=502, detail="Food data provider returned an invalid record") from exc


async def search_foods(query: str, page_size: int = 15) -> list[FoodResult]:
    if not settings.fdc_api_key:
        raise HTTPException(
            status_code=503,
            detail="Food search is not configured. Set FDC_API_KEY to a USDA FoodData Central API key.",
        )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"{settings.fdc_api_url.rstrip('/')}/foods/search",
                params={"api_key": settings.fdc_api_key},
                json={"query": query, "pageSize": page_size},
            )
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Food data provider is temporarily unavailable") from exc
    if not isinstance(data.get("foods"), list):
        raise HTTPException(status_code=502, detail="Food data provider returned an invalid response")
    return [parse_food(food) for food in data["foods"]]


async def get_food(fdc_id: int) -> FoodResult:
    if not settings.fdc_api_key:
        raise HTTPException(
            status_code=503,
            detail="Food search is not configured. Set FDC_API_KEY to a USDA FoodData Central API key.",
        )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{settings.fdc_api_url.rstrip('/')}/food/{fdc_id}",
                params={"api_key": settings.fdc_api_key},
            )
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Food record not found")
        response.raise_for_status()
        return parse_food(response.json())
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Food data provider is temporarily unavailable") from exc
