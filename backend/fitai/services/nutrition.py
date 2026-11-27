from decimal import Decimal, ROUND_HALF_UP

from fitai.schemas import FoodResult, NutritionTotals

ZERO = Decimal("0")
ROUNDING = Decimal("0.01")


def rounded(value: Decimal) -> Decimal:
    return value.quantize(ROUNDING, rounding=ROUND_HALF_UP)


def per_portion(food: FoodResult, portion_g: Decimal) -> dict[str, Decimal]:
    required = (
        food.calories_per_100g,
        food.protein_per_100g,
        food.carbohydrates_per_100g,
        food.fat_per_100g,
    )
    if any(value is None for value in required):
        raise ValueError("This USDA record does not contain complete energy and macronutrient values")
    return {
        "calories_kcal": rounded(food.calories_per_100g * portion_g / 100),
        "protein_g": rounded(food.protein_per_100g * portion_g / 100),
        "carbohydrates_g": rounded(food.carbohydrates_per_100g * portion_g / 100),
        "fat_g": rounded(food.fat_per_100g * portion_g / 100),
    }


def sum_nutrients(items: list[object]) -> NutritionTotals:
    return NutritionTotals(
        calories_kcal=rounded(sum((item.calories_kcal for item in items), ZERO)),
        protein_g=rounded(sum((item.protein_g for item in items), ZERO)),
        carbohydrates_g=rounded(sum((item.carbohydrates_g for item in items), ZERO)),
        fat_g=rounded(sum((item.fat_g for item in items), ZERO)),
    )
