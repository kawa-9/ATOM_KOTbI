package dev.food.photo

import android.content.Context
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.res.imageResource
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.*
import coil.compose.AsyncImage
import kotlinx.coroutines.*
import java.io.File
import java.time.*
import java.time.format.DateTimeFormatter
import java.util.Locale

internal suspend fun saveImage(ctx: Context, uri: Uri, prefix: String) = withContext(Dispatchers.IO) {
    val file = File(ctx.filesDir, "${prefix}_${System.currentTimeMillis()}")
    try {
        requireNotNull(ctx.contentResolver.openInputStream(uri)).use { input ->
            file.outputStream().use { out -> check(input.copyTo(out) > 0) }
        }
        file
    } catch (e: Exception) {
        file.delete()
        null
    }
}

val pale: Color @Composable get() = MaterialTheme.colorScheme.surfaceVariant
val ink: Color @Composable get() = MaterialTheme.colorScheme.onSurface
val paper: Color @Composable get() = MaterialTheme.colorScheme.surface
val muted: Color @Composable get() = MaterialTheme.colorScheme.onSurfaceVariant
val wide = Modifier.fillMaxWidth().heightIn(min = 52.dp)

@Composable
fun Registration(finish: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile", 0)
    var name by rememberSaveable { mutableStateOf(prefs.getString("name", "").orEmpty()) }
    Column(Modifier.fillMaxSize().background(paper).safeDrawingPadding().imePadding()
        .verticalScroll(rememberScrollState()).padding(22.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text("Создать профиль", fontSize = 31.sp, lineHeight = 36.sp, fontWeight = FontWeight.Bold)
        Text("Профиль хранится только на этом устройстве. Почта, телефон и пароль не нужны.",
            color = muted)
        var draft by rememberSaveable { mutableStateOf(prefs.getString("avatar", null)) }
        var uploading by remember { mutableStateOf(false) }
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            Avatar(draft, { draft = it }) { uploading = it }
        }
        NameField(name) { name = it }
        Text("Замеры тела", fontSize = 22.sp, fontWeight = FontWeight.SemiBold)
        Text("Можно заполнить позже в профиле.", color = muted)
        Body("Создать профиль", name.isNotBlank() && !uploading) {
            prefs.edit().putString("name", name.trim()).putString("avatar", draft).apply()
            finish()
        }
    }
}

@Composable
fun BodyPage(back: () -> Unit, editing: Boolean = false) {
    Box(Modifier.fillMaxSize()) {
        val figure = ImageBitmap.imageResource(R.drawable.vitruvian)
        val invert = if (ink == Color.White) androidx.compose.ui.graphics.ColorFilter.colorMatrix(
            androidx.compose.ui.graphics.ColorMatrix(floatArrayOf(
                -1f,0f,0f,0f,255f, 0f,-1f,0f,0f,255f, 0f,0f,-1f,0f,255f, 0f,0f,0f,1f,0f))) else null
        Canvas(Modifier.matchParentSize()) {
            val side = size.height.toInt()
            drawImage(figure, dstOffset = IntOffset(-side / 2, 0),
                dstSize = IntSize(side, side), alpha = .11f, colorFilter = invert)
        }
        val prefs = LocalContext.current.getSharedPreferences("profile", 0)
        Page(if (editing) "Изменить замеры" else "Состав тела", back) {
            if (editing) {
                Body("Сохранить замеры", true, back)
                TextButton(back, wide) { Text("Отмена") }
            } else {
                val fields = listOf("sex" to "Пол") + measures.map { it.key to it.label }
                fields.forEach { (key,label) ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 10.dp)) {
                        Text(label, Modifier.weight(1f))
                        Text(prefs.getString(key, "").orEmpty().ifBlank { "—" }, fontWeight = FontWeight.Bold)
                    }
                    HorizontalDivider()
                }
                Text("Чтобы изменить замеры, откройте «Редактировать профиль» → «Состав тела».", color = muted)
            }
        }
    }
}

@Composable
fun Avatar(avatar: String?, change: (String?) -> Unit, busy: (Boolean) -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { ctx.getSharedPreferences("profile", 0) }
    val scope = rememberCoroutineScope()

    var error by remember { mutableStateOf(false) }
    var loading by remember { mutableStateOf(false) }
    val picker = rememberLauncherForActivityResult(PickVisualMedia()) { uri ->
        if (uri != null) scope.launch {
            loading = true
            busy(true)
            val file = saveImage(ctx, uri, "avatar")
            loading = false
            busy(false)
            error = file == null
            if (file != null) {
                if (avatar != null && avatar != prefs.getString("avatar", null)) File(ctx.filesDir, avatar).delete()
                change(file.name)
            }
        }
    }
    val choose = { picker.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly)) }
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
    Box(Modifier.size(120.dp).clip(CircleShape).background(pale).clickable(enabled = !loading) { choose() },
        contentAlignment = Alignment.Center) {
        if (avatar == null) Icon(painterResource(R.drawable.ic_person), "Добавить фото", Modifier.size(54.dp))
        else AsyncImage(File(ctx.filesDir, avatar!!), "Фото профиля", Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
    }
    TextButton({ choose() }, enabled = !loading) { Text(if (loading) "Загрузка…" else if (avatar == null) "Загрузить фото" else "Изменить фото") }
    if (error) Text("Не удалось сохранить фото.")
    }
}

@Composable
fun EditProfile(back: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile", 0)
    var name by rememberSaveable { mutableStateOf(prefs.getString("name", "").orEmpty()) }
    val ctx = LocalContext.current
    val old = remember { prefs.getString("avatar", null) }
    var draft by rememberSaveable { mutableStateOf(old) }
    var busy by remember { mutableStateOf(false) }
    val cancel = {
        if (!busy) {
            draft?.takeIf { it != old }?.let { File(ctx.filesDir, it).delete() }
            back()
        }
    }
    androidx.activity.compose.BackHandler { cancel() }
    Page("Личные данные", cancel) {
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            Avatar(draft, { draft = it }) { busy = it }
        }
        NameField(name) { name = it }
        Button({
            prefs.edit().putString("name", name.trim()).putString("avatar", draft).apply()
            if (old != null && old != draft) File(ctx.filesDir, old).delete()
            back()
        }, wide, enabled = !busy && name.isNotBlank()) { Text("Сохранить") }
        TextButton(cancel, wide, enabled = !busy) { Text("Отмена") }
    }
}

@Composable
private fun NameField(name: String, change: (String) -> Unit) {
    OutlinedTextField(name, { change(it.take(60)) }, Modifier.fillMaxWidth(),
        label = { Text("Имя или ник *") }, singleLine = true, shape = RoundedCornerShape(18.dp))
}

@Composable
private fun Body(action: String, enabled: Boolean, save: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile", 0)
    var sex by rememberSaveable {
        mutableStateOf(when (prefs.getString("sex", "")?.lowercase()?.firstOrNull()) {
            'м' -> "Муж"
            'ж' -> "Жен"
            else -> ""
        })
    }
    Text("Пол", Modifier.fillMaxWidth(), fontWeight = FontWeight.Medium)
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        listOf("Муж", "Жен").forEach { label ->
            val active = sex == label
            OutlinedButton({ sex = label }, Modifier.weight(1f).heightIn(min = 48.dp),
                colors = ButtonDefaults.outlinedButtonColors(
                    containerColor = if (active) ink else Color.Transparent,
                    contentColor = if (active) paper else ink)) { Text(label) }
        }
    }
    var values by rememberSaveable {
        mutableStateOf(ArrayList(measures.map { prefs.getString(it.key, "").orEmpty() }))
    }
    var confirmed by rememberSaveable { mutableStateOf(false) }
    val checks = measures.mapIndexed { i, m -> m.validate(values[i]) }
    measures.forEachIndexed { i, m ->
        val invalid = checks[i] == Check.INVALID
        OutlinedTextField(values[i], { input ->
            values = ArrayList(values).apply { set(i, input.trim()) }
            confirmed = false
        }, Modifier.fillMaxWidth(), label = { Text(m.label) }, singleLine = true,
            isError = invalid, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            shape = RoundedCornerShape(18.dp),
            colors = OutlinedTextFieldDefaults.colors(unfocusedContainerColor = Color.Transparent,
                focusedContainerColor = paper))
        if (invalid) Text("Введите число больше нуля, до трёх цифр перед запятой и двух после.",
            Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.error)
        if (checks[i] == Check.CONFIRM) Text("Проверьте единицы измерения. Значение вне диапазона ${m.low}–${m.high}.",
            Modifier.fillMaxWidth(), fontWeight = FontWeight.Medium)
    }
    val unusual = Check.CONFIRM in checks
    if (unusual) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Checkbox(confirmed, { confirmed = it })
        Text("Я проверил замеры и единицы измерения")
    }
    Button({
        val editor = prefs.edit().putString("sex", sex)
        measures.forEachIndexed { i, m -> editor.putString(m.key, values[i]) }
        editor.apply()
        save()
    }, wide, enabled = enabled && Check.INVALID !in checks && (!unusual || confirmed)) {
        Text(action, fontSize = 17.sp)
    }
}

