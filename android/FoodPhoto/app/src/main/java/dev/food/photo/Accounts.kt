package dev.food.photo

import android.content.Context
import android.content.ContextWrapper
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

class Account(val login: String, val sessionToken: String?, val logout: () -> Unit)
val CurrentAccount = staticCompositionLocalOf<Account> { error("Missing account") }

private class AccountContext(base: Context, val id: String) : ContextWrapper(base) {
    override fun getSharedPreferences(name: String, mode: Int) =
        super.getSharedPreferences(if (id.isEmpty()) name else "user_${id}_$name", mode)
}

@Composable
fun AccountGate(content: @Composable () -> Unit) {
    val base = LocalContext.current
    var id by rememberSaveable { mutableStateOf<String?>(null) }
    var login by rememberSaveable { mutableStateOf("") }
    var sessionToken by rememberSaveable { mutableStateOf<String?>(null) }
    val uid = id
    if (uid != null) {
        key(uid) {
            val scoped = remember { AccountContext(base, uid) }
            CompositionLocalProvider(LocalContext provides scoped,
                CurrentAccount provides Account(login, sessionToken) {
                    sessionToken = null
                    id = null
                    login = ""
                }) {
                content()
            }
        }
        return
    }
    val legacy = base.getSharedPreferences("profile",0).getBoolean("registered",false)
    var create by rememberSaveable { mutableStateOf(false) }
    var password by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    Column(Modifier.fillMaxSize().safeDrawingPadding().imePadding().verticalScroll(rememberScrollState())
        .padding(24.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        Spacer(Modifier.height(34.dp))
        Heading("Овощи и фрукты")
        Text(if(create) "Регистрация" else "Вход",style=MaterialTheme.typography.headlineLarge)
        OutlinedTextField(login,{login=it.trim().take(32)},wide,label={Text("Логин")},
            enabled=!busy,singleLine=true,keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Ascii))
        Text("От 3 до 32 символов. Начните с латинской буквы. Можно добавить цифры и знак _.",color=muted)
        OutlinedTextField(password,{password=it.take(128)},wide,label={Text("Пароль")},
            enabled=!busy,singleLine=true,visualTransformation=PasswordVisualTransformation(),
            keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Password))
        Text("Пароль от 8 символов",color=muted)
        if (message.isNotEmpty()) Text(message,color=MaterialTheme.colorScheme.error)
        Button({
            busy=true
            message=""
            scope.launch {
                try {
                    val user = authenticate(login,password,create)
                    val userId = UUID.fromString(user.getString("id")).toString()
                    sessionToken = user.getString("token")
                    login=user.getString("login")
                    val prefs=AccountContext(base,userId).getSharedPreferences("profile",0)
                    if (!prefs.contains("name")) prefs.edit().putString("name",login).apply()
                    id=userId
                } catch (e: Exception) {
                    message=when(e.message) {
                        "409" -> "Логин занят. Войдите или выберите другой."
                        "401" -> "Неверный логин или пароль."
                        "404" -> "Перезапустите обновлённый сервер на Mac."
                        else -> "Проверьте подключение по Wi-Fi и запуск сервера на Mac."
                    }
                } finally { busy=false }
            }
        },wide,enabled=!busy && login.matches(Regex("[A-Za-z][A-Za-z0-9_]{2,31}")) && password.length>=8) {
            Text(if(busy) "Подключение…" else if(create) "Создать аккаунт" else "Войти")
        }
        TextButton({create=!create; message=""},wide,enabled=!busy) {
            Text(if(create) "Уже есть аккаунт? Войти" else "Зарегистрироваться")
        }
        if(legacy) OutlinedButton({login=""; sessionToken=null; id=""},wide,enabled=!busy) {Text("Открыть прежний локальный профиль")}
    }
}

private suspend fun authenticate(login:String,password:String,create:Boolean) = withContext(Dispatchers.IO) {
    val route=if(create) "register" else "login"
    val conn=wifiConnection("auth/$route")
    try {
        conn.instanceFollowRedirects=false
        conn.connectTimeout=5000
        conn.readTimeout=10000
        conn.requestMethod="POST"
        conn.doOutput=true
        conn.setRequestProperty("Content-Type","application/json")
        val json=JSONObject().put("login",login).put("password",password)
        conn.outputStream.use { it.write(json.toString().toByteArray()) }
        if(conn.responseCode !in 200..201) error(conn.responseCode.toString())
        JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
    } finally { conn.disconnect() }
}
