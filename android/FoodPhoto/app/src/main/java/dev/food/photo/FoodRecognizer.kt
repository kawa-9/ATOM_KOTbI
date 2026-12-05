package dev.food.photo

import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

data class Food(val name: String)

interface FoodRecognizer {
    suspend fun recognize(photoUri: String): List<Food>
}

class RecognitionError(message: String) : Exception(message)

class ServerFoodRecognizer(
    private val context: Context,
    private val sessionToken: String,
) : FoodRecognizer {
    override suspend fun recognize(photoUri: String): List<Food> = withContext(Dispatchers.IO) {
        val maxBytes = 12 * 1024 * 1024
        val uri = Uri.parse(photoUri)
        val photo = context.contentResolver.openInputStream(uri)?.use { stream ->
            val output = java.io.ByteArrayOutputStream()
            val buffer = ByteArray(16 * 1024)
            while (true) {
                val count = stream.read(buffer)
                if (count < 0) break
                if (output.size() + count > maxBytes) {
                    throw RecognitionError("Фото превышает 12 МБ.")
                }
                output.write(buffer, 0, count)
            }
            output.toByteArray()
        } ?: throw RecognitionError("Не удалось открыть фото.")
        if (photo.isEmpty()) throw RecognitionError("Файл фото пуст.")

        val connection = wifiConnection("scans/preview")
        try {
            connection.requestMethod = "POST"
            connection.connectTimeout = 5_000
            connection.readTimeout = 90_000
            connection.doOutput = true
            connection.setFixedLengthStreamingMode(photo.size)
            connection.setRequestProperty("Content-Type", "application/octet-stream")
            connection.setRequestProperty("Authorization", "Bearer $sessionToken")
            connection.outputStream.use { it.write(photo) }
            when (connection.responseCode) {
                200 -> parseFoods(connection.inputStream.bufferedReader().use { it.readText() })
                401 -> throw RecognitionError("Сеанс истёк. Выйдите из аккаунта и войдите снова.")
                413 -> throw RecognitionError("Фото превышает 12 МБ.")
                422 -> throw RecognitionError("Выберите фото JPEG или PNG размером до 32 Мп.")
                503 -> throw RecognitionError("Модель на сервере не готова. Проверьте веса и запуск сервера.")
                else -> throw RecognitionError("Не удалось распознать фото. Проверьте сервер на Mac.")
            }
        } finally {
            connection.disconnect()
        }
    }

    private fun parseFoods(response: String): List<Food> {
        val counts = JSONObject(response).getJSONObject("counts")
        val fruitNames = mapOf(
            "apple" to "Яблоко",
            "banana" to "Банан",
            "pear" to "Груша",
            "orange" to "Апельсин",
        )
        return buildList {
            counts.keys().forEach { label ->
                val name = fruitNames[label.lowercase()] ?: produceName("Фрукты", label)
                if (name != null) repeat(counts.getInt(label).coerceIn(0, 1000)) { add(Food(name)) }
            }
        }
    }
}
