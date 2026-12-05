package dev.food.photo

import android.content.SharedPreferences
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

private suspend fun upload(prefs: SharedPreferences): Boolean = withContext(Dispatchers.IO) {
    val id = prefs.getString("device_id", null) ?: UUID.randomUUID().toString().also {
        prefs.edit().putString("device_id", it).commit()
    }
    val snapshot = prefs.all
    val body = JSONObject().put("device_id", id)
    for (key in listOf("name", "sex") + measures.map { it.key }) body.put(key, snapshot[key] ?: "")
    val connection = wifiConnection("register")
    try {
        connection.instanceFollowRedirects = false
        connection.requestMethod = "POST"
        connection.connectTimeout = 3500
        connection.readTimeout = 5000
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        connection.outputStream.use { it.write(body.toString().toByteArray()) }
        if (connection.responseCode != 200) return@withContext false
        val result = JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
        result.optBoolean("saved") && result.optString("device_id") == id
    } finally { connection.disconnect() }
}

@Composable
fun ServerPage(back: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile", 0)
    val scope = rememberCoroutineScope()
    var sending by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    Page("Локальный сервер", back) {
        Panel {
            Heading("Профиль на телефоне")
            Text("Регистрация завершена. Изменения сохраняются на этом устройстве даже без подключения к Mac.")
        }
        Heading("Копия на Mac")
        Text("Подключите телефон и Mac к одной сети Wi-Fi. На Mac запустите WiFi.command.", color = muted)
        Text("По нажатию кнопки на Mac будут записаны имя, пол, замеры и случайный идентификатор профиля. Фото и дневник останутся на телефоне.")
        Text("Повторная отправка обновит копию. Автоматической синхронизации и восстановления пока нет.", color = muted)
        Button({
            sending = true
            status = ""
            scope.launch {
                val ok = try { upload(prefs) } catch (e: Exception) { false }
                status = if (ok) "Профиль сохранён на Mac." else "Не удалось связаться с сервером. Проверьте Wi-Fi и WiFi.command. Данные на телефоне сохранены."
                sending = false
            }
        }, wide, enabled = !sending) { Text(if (sending) "Сохранение…" else "Сохранить на Mac") }
        if (status.isNotBlank()) Text(status)
    }
}
