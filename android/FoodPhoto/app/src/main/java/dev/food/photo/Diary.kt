package dev.food.photo

import android.content.Context
import java.time.*
import java.time.format.DateTimeFormatter
import java.util.Locale

val ru = Locale.forLanguageTag("ru")
val dateFormat = DateTimeFormatter.ofPattern("d MMMM yyyy", ru)
val timeFormat = DateTimeFormatter.ofPattern("HH:mm")
val nutrients = listOf("Калории", "Белки", "Жиры", "Углеводы")
val units = listOf("ккал", "г", "г", "г")

fun number(s: String) = s.replace(',', '.').toDoubleOrNull() ?: 0.0
fun validAmount(s: String) = s.isEmpty() || s.matches(Regex("[0-9]{1,5}([.,][0-9]{1,2})?"))
fun fmt(n: Double) = "%.2f".format(ru,n).trimEnd('0').trimEnd(',')
data class Meal(val id: String, val name: String, val time: LocalDateTime,
    val amounts: List<String>, val kind: String, val image: String?, val grams: String = "") {
    val day get() = time.toLocalDate()
}
fun List<Meal>.totals() = nutrients.indices.map { i -> sumOf { number(it.amounts[i]) } }

fun decodeMeal(id: String, title: String, field: (String) -> String?): Meal? {
    val stamp = id.substringAfter('_').toLongOrNull() ?: return null
    val local = Instant.ofEpochMilli(stamp).atZone(ZoneId.systemDefault()).toLocalDateTime()
    val date = field("date")?.let { runCatching { LocalDateTime.parse(it) }.getOrNull() } ?: local
    return Meal(id, title, date, nutrients.indices.map { field(it.toString()).orEmpty() },
        field("kind")?.takeIf { it in kinds } ?: archive, field("image") ?: id.takeIf { it.startsWith("meal_") }, field("grams").orEmpty())
}

class Diary(ctx: Context) {
    private val labels = ctx.getSharedPreferences("diary", 0)
    private val data = ctx.getSharedPreferences("nutrition", 0)
    fun read(): List<Meal> = labels.all.mapNotNull { (id, title) ->
        decodeMeal(id, title.toString()) { key -> data.getString("$id.$key", null) }
    }.sortedByDescending { it.time }

    fun put(meal: Meal) {
        val id = meal.id
        val edit = data.edit().putString("$id.date", meal.time.toString())
            .putString("$id.grams", meal.grams).putString("$id.kind", meal.kind).putString("$id.image", meal.image)
        meal.amounts.forEachIndexed { i, s -> edit.putString("$id.$i", s) }
        edit.apply()
        labels.edit().putString(id, meal.name).apply()
    }
    fun remove(id: String) {
        labels.edit().remove(id).apply()
        val edit = data.edit()
        data.all.keys.filter { it.startsWith("$id.") }.forEach { edit.remove(it) }
        edit.apply()
    }
}
