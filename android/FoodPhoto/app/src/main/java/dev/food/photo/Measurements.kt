package dev.food.photo

// Пороги для поиска опечаток, не медицинские нормы. Округлены с запасом.
// https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_BMX.htm
// https://pmc.ncbi.nlm.nih.gov/articles/PMC8863283/ (таблица Case 1, грудь)
internal data class Measure(val key: String, val label: String, val low: Int, val high: Int)
internal val measures = listOf(
    Measure("height", "Рост, см", 75, 220),
    Measure("weight", "Вес, кг", 4, 260),
    Measure("waist", "Обхват талии, см", 35, 190),
    Measure("chest", "Обхват груди, см", 55, 160),
    Measure("hips", "Обхват бёдер, см", 55, 195)
)
internal enum class Check { OK, INVALID, CONFIRM }
internal fun Measure.validate(text: String): Check {
    if (text.isEmpty()) return Check.OK
    if (!text.matches(Regex("[0-9]{1,3}([.,][0-9]{1,2})?"))) return Check.INVALID
    val n = text.replace(',', '.').toDouble()
    return when {
        n <= 0 -> Check.INVALID
        n < low || n > high -> Check.CONFIRM
        else -> Check.OK
    }
}
