package dev.food.photo

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.*
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

private data class Line(val mine: Boolean, val text: String)
private fun encode(lines: List<Line>) = JSONArray().apply {
    lines.forEach { put(JSONObject().put("role", if (it.mine) "user" else "assistant").put("content",it.text)) }
}
private fun decode(raw: String): List<Line> = runCatching {
    val data = JSONArray(raw)
    List(data.length()) { i ->
        val item = data.getJSONObject(i)
        Line(item.getString("role") == "user", item.getString("content"))
    }
}.getOrDefault(emptyList())

private suspend fun ask(lines: List<Line>): String = withContext(Dispatchers.IO) {
    val connection = wifiConnection("chat")
    try {
        connection.instanceFollowRedirects = false
        connection.requestMethod = "POST"
        connection.connectTimeout = 4000
        connection.readTimeout = 110000
        connection.doOutput = true
        connection.setRequestProperty("Content-Type","application/json; charset=utf-8")
        val payload = JSONObject().put("messages",encode(lines.takeLast(9)))
        connection.outputStream.use { it.write(payload.toString().toByteArray()) }
        when(connection.responseCode) {
            503 -> error("ollama")
            404 -> error("version")
            200 -> JSONObject(connection.inputStream.bufferedReader().use { it.readText() })
                .getString("reply").also { require(it.isNotBlank()) }
            else -> error("response")
        }
    } finally { connection.disconnect() }
}

@Composable
fun AssistantChat(back: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("chat",0)
    var lines by remember { mutableStateOf(decode(prefs.getString("lines","[]")!!)) }
    var draft by rememberSaveable { mutableStateOf(prefs.getString("draft","").orEmpty()) }
    var busy by remember { mutableStateOf(false) }
    var problem by rememberSaveable { mutableStateOf("") }
    var confirm by rememberSaveable { mutableStateOf(false) }
    var help by rememberSaveable { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val scroll = rememberLazyListState()
    fun input(text:String) {
        draft = text.take(1500)
        prefs.edit().putString("draft",draft).apply()
    }
    fun send() {
        if (busy || draft.isBlank()) return
        val question = draft.trim()
        val request = lines + Line(true,question)
        busy = true
        problem = ""
        scope.launch {
            try {
                val reply = ask(request)
                lines = (request + Line(false,reply)).takeLast(100)
                prefs.edit().putString("lines",encode(lines).toString()).remove("draft").apply()
                draft = ""
            } catch (e: CancellationException) { throw e }
            catch (e: Exception) {
                problem = when(e.message) {
                    "ollama" -> "Сервер доступен. Запустите Ollama и загрузите qwen2.5:3b."
                    "version" -> "Перезапустите обновлённый сервер на Mac."
                    "response" -> "Модель не вернула ответ. Попробуйте ещё раз."
                    else -> "Нет ответа от Mac. Проверьте Wi-Fi и запуск сервера."
                }
            } finally { busy = false }
        }
    }
    LaunchedEffect(lines.size,busy) {
        if (lines.isNotEmpty() || busy) scroll.scrollToItem(if(busy) lines.size else lines.lastIndex)
    }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(6.dp),verticalAlignment=Alignment.CenterVertically) {
            IconButton(back) { Icon(painterResource(R.drawable.ic_back),"Назад") }
            Box(Modifier.weight(1f)) { Heading("Помощник") }
            TextButton({confirm=true},enabled=!busy && (lines.isNotEmpty() || draft.isNotEmpty())) {Text("Очистить")}
        }
        TextButton({help=true},Modifier.fillMaxWidth()) {Text("Модель на Mac  ·  Как подключить?")}
        HorizontalDivider()
        LazyColumn(Modifier.weight(1f).fillMaxWidth(),state=scroll,contentPadding=PaddingValues(16.dp),
            verticalArrangement=Arrangement.spacedBy(12.dp)) {
            if (lines.isEmpty() && !busy) item {
                Panel {
                    Heading("Что хотите узнать?")
                    Text("Спросите про выбор, хранение или сочетания овощей и фруктов.",color=muted)
                    listOf("Как выбрать спелое авокадо?", "Как хранить зелень?", "Что приготовить из яблок и моркови?").forEach { prompt ->
                        OutlinedButton({input(prompt)},Modifier.fillMaxWidth()) {Text(prompt)}
                    }
                }
            }
            items(lines.size) { i -> Bubble(lines[i]) }
            if (busy) item {
                Bubble(Line(true,draft))
                Text("Жду ответ модели…",Modifier.padding(top=10.dp),color=muted)
            }
        }
        if (problem.isNotEmpty()) Text(problem,Modifier.padding(horizontal=16.dp),color=MaterialTheme.colorScheme.error)
        Row(Modifier.fillMaxWidth().padding(12.dp),verticalAlignment=Alignment.CenterVertically,
            horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(if (busy) "" else draft,{input(it); problem=""},Modifier.weight(1f),
                enabled=!busy, maxLines=4,shape=RoundedCornerShape(22.dp),placeholder={Text("Ваш вопрос")})
            Button({send()},enabled=!busy && draft.isNotBlank(),contentPadding=PaddingValues(12.dp)) {
                Text(if(problem.isBlank()) "Отправить" else "Повторить")
            }
        }
    }
    if (help) AlertDialog(onDismissRequest={help=false},title={Text("Подключение по Wi-Fi")},
        text={Text("На Mac запустите Ollama и выполните в терминале ollama pull qwen2.5:3b. Подключите Mac и телефон к одной сети Wi-Fi. Откройте WiFi.command на Mac.\n\nНа телефон сохраняются 50 последних пар сообщений. На Mac отправляются только вопрос и четыре предыдущие пары. Профиль, дневник и фото не передаются.")},
        confirmButton={TextButton({help=false}){Text("Понятно")}})
    if (confirm) AlertDialog(onDismissRequest={confirm=false},title={Text("Очистить чат?")},
        text={Text("Все сообщения и черновик будут удалены с телефона.")},
        confirmButton={TextButton({prefs.edit().clear().apply(); lines=emptyList(); draft=""; problem=""; confirm=false}){Text("Очистить")}},
        dismissButton={TextButton({confirm=false}){Text("Отмена")}})
}

@Composable
private fun Bubble(line: Line) {
    Box(Modifier.fillMaxWidth(),contentAlignment=if(line.mine) Alignment.CenterEnd else Alignment.CenterStart) {
        SelectionContainer {
            Text(line.text,Modifier.fillMaxWidth(.85f).background(if(line.mine) ink else pale,RoundedCornerShape(20.dp))
                .padding(15.dp),color=if(line.mine) paper else ink)
        }
    }
}
