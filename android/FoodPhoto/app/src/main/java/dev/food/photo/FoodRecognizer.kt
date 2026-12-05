package dev.food.photo

data class Food(val name: String, val grams: Double? = null, val kcal: Double? = null,
                val protein: Double? = null, val fat: Double? = null, val carbs: Double? = null)

interface FoodRecognizer {
    // null означает, что модель не подключена. Пустой список — еда не найдена.
    suspend fun recognize(photoUri: String): List<Food>?
}

object OfflinePlaceholder : FoodRecognizer {
    override suspend fun recognize(photoUri: String): List<Food>? = null
}
