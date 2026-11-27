from decimal import Decimal

import pytest

from fitai.schemas import FoodResult
from fitai.services.food_data import parse_food
from fitai.services.nutrition import per_portion


def test_nutrient_calculation_uses_decimal_rounding():
    food = FoodResult(
        fdc_id=1,
        name="Food",
        data_type="Foundation",
        calories_per_100g=Decimal("88.17"),
        protein_per_100g=Decimal("2.12"),
        carbohydrates_per_100g=Decimal("11.21"),
        fat_per_100g=Decimal("3.31"),
    )
    values = per_portion(food, Decimal("125"))
    assert values == {
        "calories_kcal": Decimal("110.21"),
        "protein_g": Decimal("2.65"),
        "carbohydrates_g": Decimal("14.01"),
        "fat_g": Decimal("4.14"),
    }


def test_nutrition_rejects_missing_provider_nutrients():
    food = FoodResult(fdc_id=1, name="Food", data_type="Branded")
    with pytest.raises(ValueError, match="complete energy"):
        per_portion(food, Decimal("100"))


def test_food_provider_record_is_mapped_by_nutrient_id():
    food = parse_food(
        {
            "fdcId": 765,
            "description": "Cooked rice",
            "dataType": "Foundation",
            "foodNutrients": [
                {"nutrientId": 1008, "value": 130},
                {"nutrientId": 1003, "value": 2.7},
                {"nutrientId": 1005, "value": 28.2},
                {"nutrientId": 1004, "value": 0.3},
            ],
        }
    )
    assert food.fdc_id == 765
    assert food.calories_per_100g == Decimal("130")
    assert food.protein_per_100g == Decimal("2.7")
