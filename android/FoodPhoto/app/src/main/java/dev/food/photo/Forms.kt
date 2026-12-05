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

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.selection.selectable
import androidx.compose.ui.semantics.Role

@Composable
fun Profile(meals: List<Meal>, go: (String)->Unit, back: () -> Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile",0)
    val summary = listOf("height" to "см", "weight" to "кг").mapNotNull { (key,unit) ->
        prefs.getString(key,null)?.takeIf { it.isNotBlank() }?.let { "$it $unit" }
    }.joinToString("  ·  ")
    Page("Профиль",back) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Portrait(98)
            Heading(prefs.getString("name","").orEmpty())
            Text("Дней с записями: ${meals.distinctBy { it.day }.size}  ·  Записей: ${meals.size}",color=muted)
            TextButton({go("editor")}) { Text("Редактировать профиль") }
        }
        Link("Состав тела",summary.ifBlank { "Рост, вес и обхваты" }) {go("body")}
        Link("Питомец", "Уход, кормление и события") {go("pet")}
        Panel {
            Heading("Дневные цели")
            nutrients.forEachIndexed { i, label ->
                val value = prefs.getString("goal$i", "").orEmpty()
                Row {
                    Text(label, Modifier.weight(1f))
                    Text(if (value.isBlank()) "—" else "$value ${units[i]}")
                }
            }
        }
        val account = CurrentAccount.current
        TextButton(account.logout, wide) {
            Text(if (account.login.isEmpty()) "Выйти из локального профиля" else "Выйти из @${account.login}")
        }
        Link("Локальный сервер", "Сохранить копию профиля на Mac") {go("server")}
        Link("Настройки", "Оформление и дневник") {go("settings")}
    }
}

@Composable
fun Settings(theme: String, setTheme: (String)->Unit, back: ()->Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile",0)
    var thumbs by remember { mutableStateOf(prefs.getBoolean("thumbs",true)) }
    var about by rememberSaveable { mutableStateOf(false) }
    Page("Настройки",back) {
        Heading("Тема")
        Panel {
            listOf("Системная","Светлая","Тёмная").forEach { label ->
                Row(Modifier.fillMaxWidth().heightIn(min=48.dp).selectable(theme==label,role=Role.RadioButton,
                    onClick={setTheme(label)}),verticalAlignment=Alignment.CenterVertically) {
                    Text(label,Modifier.weight(1f))
                    RadioButton(theme==label,null)
                }
            }
        }
        Heading("Дневник")
        Panel {
            Row(verticalAlignment=Alignment.CenterVertically) {
                Text("Фото овощей и фруктов",Modifier.weight(1f))
                Switch(thumbs, { thumbs=it; prefs.edit().putBoolean("thumbs",it).apply() },
                    colors=SwitchDefaults.colors(checkedTrackColor=ink,checkedThumbColor=paper))
            }
            Text("Скрывает фото в списках. Снимки остаются в записях.",color=muted,fontSize=14.sp)
        }
        Link("О приложении и данных") {about=true}
    }
    if (about) AlertDialog(onDismissRequest={about=false},title={Text("Овощи и фрукты")},
        text={Text("Дневник работает локально. Снимки и замеры хранятся на телефоне. Профиль можно вручную отправить на Mac. После удаления приложения данные могут быть потеряны.\n\nРаспознавание пока не подключено. Указывайте КБЖУ на всю порцию вручную. Нажмите на запись, чтобы изменить или удалить её.")},
        confirmButton={TextButton({about=false}){Text("Закрыть")}})
}

@Composable
private fun AmountFields(values: List<String>, update: (Int,String)->Unit) {
    nutrients.forEachIndexed { i,label ->
        val bad = !validAmount(values[i])
        OutlinedTextField(values[i], { update(i,it.trim()) }, Modifier.fillMaxWidth(),
            label={Text(label)}, suffix={Text(units[i])}, singleLine=true, isError=bad,
            keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Decimal),shape=RoundedCornerShape(16.dp))
        if (bad) Text("Введите неотрицательное число до 99 999,99.",color=MaterialTheme.colorScheme.error)
    }
}

@Composable
fun Goals(back: ()->Unit) {
    val prefs = LocalContext.current.getSharedPreferences("profile",0)
    var values by rememberSaveable { mutableStateOf(ArrayList(nutrients.indices.map { prefs.getString("goal$it","").orEmpty() })) }
    Page("Дневные цели",back) {
        Text("Задайте свои цели на день. Оставьте поле пустым, чтобы скрыть цель.",color=muted)
        AmountFields(values) { i,v -> values=ArrayList(values).apply {set(i,v)} }
        if (values.any { it.isNotEmpty() && number(it)==0.0 }) Text("Цель должна быть больше нуля.",color=muted)
        Button({
            val edit=prefs.edit()
            values.forEachIndexed { i,v -> edit.putString("goal$i",v) }
            edit.apply()
            back()
        },wide,enabled=values.all { it.isEmpty() || validAmount(it) && number(it)>0 }) {Text("Сохранить цели")}
        TextButton(back, wide) { Text("Отмена") }
    }
}

@Composable
fun MealEditor(meal: Meal?, photo: String?, back: ()->Unit, onSave: (Meal, List<Food>)->Unit, onDelete: (Meal)->Unit,
               recognizer: FoodRecognizer? = null) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var title by rememberSaveable { mutableStateOf(meal?.name.orEmpty()) }
    var values by rememberSaveable { mutableStateOf(ArrayList(meal?.amounts ?: List(4){""})) }
    var stamp by rememberSaveable { mutableStateOf((meal?.time ?: LocalDateTime.now().withSecond(0).withNano(0)).toString()) }
    val time = LocalDateTime.parse(stamp)
    var category by rememberSaveable { mutableStateOf(meal?.kind.orEmpty()) }
    var grams by rememberSaveable { mutableStateOf(meal?.grams.orEmpty()) }
    val validWeight = grams.isEmpty() || (validAmount(grams) && number(grams)>0)
    val chosen = produceName(category,title)
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    var recognizedFoods by remember(photo) { mutableStateOf(emptyList<Food>()) }
    var dialog by rememberSaveable { mutableStateOf("") }
    val close = {
        if (!busy) {
            if (meal == null || title != meal.name || values != meal.amounts || time != meal.time || category != meal.kind || grams != meal.grams)
                dialog="discard" else back()
        }
    }
    BackHandler { close() }
    Page(if (meal == null) "Овощ или фрукт" else "Редактировать запись",close) {
        val image = photo?.let { Uri.parse(it) } ?: meal?.image?.let { File(ctx.filesDir,it) }
        if (image != null) {
            AsyncImage(image, "Фото овоща или фрукта", Modifier.fillMaxWidth().height(218.dp)
                .clip(RoundedCornerShape(24.dp)).background(pale),contentScale=ContentScale.Fit,
                onError={error="Не удалось открыть изображение."})
            if (photo != null && recognizer == null) {
                Text("Войдите в аккаунт для распознавания по фото. Продукт можно выбрать вручную.",color=muted,fontSize=14.sp)
            } else if (photo != null && recognizer != null) {
                OutlinedButton({
                    busy = true
                    scope.launch {
                        try {
                            error = ""
                            recognizedFoods = emptyList()
                            val foods = recognizer.recognize(photo)
                            recognizedFoods = foods
                            if (foods.isEmpty()) error = "На фото не найдены фрукты."
                            else {
                                val match = foods.first().name
                                category = kinds.firstOrNull { produceName(it, match) != null }.orEmpty()
                                title = match
                                error = ""
                            }
                        } catch (e: kotlinx.coroutines.CancellationException) {
                            throw e
                        } catch (e: RecognitionError) {
                            error = e.message.orEmpty()
                        } catch (e: Exception) {
                            error = "Не удалось распознать фото. Проверьте Wi-Fi и сервер на Mac."
                        } finally { busy = false }
                    }
                }, wide, enabled = !busy) { Text(if (busy) "Обработка…" else "Определить продукт") }
                if (recognizedFoods.isNotEmpty()) {
                    val counts = recognizedFoods.groupingBy { it.name }.eachCount()
                    Text(counts.entries.joinToString(", ") { "${it.key}: ${it.value}" }, color = muted)
                }
            }
        }
        if (meal?.kind == archive) {
            Text("Из архива · ${meal.name}", color = muted)
            Text("Если это овощ или фрукт, выберите его ниже и проверьте КБЖУ перед сохранением.")
        }
        Row(horizontalArrangement=Arrangement.spacedBy(10.dp)) {
            kinds.forEach { label ->
                val active=category==label
                OutlinedButton({ if (!active) { category=label; title="" } },Modifier.weight(1f),
                    colors=ButtonDefaults.outlinedButtonColors(containerColor=if(active) ink else paper,
                        contentColor=if(active) paper else ink)) {Text(label)}
            }
        }
        if (category in kinds) {
            OutlinedTextField(title,{title=it.take(60)},Modifier.fillMaxWidth(),singleLine=true,
                label={Text("Поиск по списку")},shape=RoundedCornerShape(16.dp),
                trailingIcon={ if (title.isNotEmpty()) TextButton({ title="" }) { Text("Сброс") } })
            if (chosen == null) {
                val options = catalog.getValue(category).filter { normalized(it).contains(normalized(title)) }
                if (options.isEmpty()) Text("Такого названия в списке пока нет.", color=muted)
                else LazyColumn(Modifier.fillMaxWidth().heightIn(max=212.dp).background(pale,RoundedCornerShape(18.dp))) {
                    items(options.size) { index ->
                        Text(options[index], Modifier.fillMaxWidth().clickable { title=options[index] }.padding(15.dp))
                    }
                }
            } else Text("Выбрано · $chosen", fontWeight=FontWeight.SemiBold)
        } else Text("Выберите категорию, затем продукт.", color=muted)
        OutlinedTextField(grams,{grams=it.trim()},Modifier.fillMaxWidth(),singleLine=true,
            label={Text("Масса порции, г")},isError=!validWeight,
            keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Decimal),shape=RoundedCornerShape(16.dp))
        if (!validWeight) Text("Введите положительную массу или оставьте поле пустым.",color=MaterialTheme.colorScheme.error)
        Row(verticalAlignment=Alignment.CenterVertically) {
            TextButton({
                android.app.DatePickerDialog(ctx, { _,y,m,d ->
                    stamp=LocalDate.of(y,m+1,d).atTime(time.toLocalTime()).toString()
                },time.year,time.monthValue-1,time.dayOfMonth).apply {
                    datePicker.maxDate=System.currentTimeMillis()
                }.show()
            },Modifier.weight(1f)) {Text(time.format(dateFormat))}
            TextButton({
                android.app.TimePickerDialog(ctx,{_,h,m -> stamp=time.withHour(h).withMinute(m).toString()},
                    time.hour,time.minute,true).show()
            }) {Text(time.format(timeFormat))}
        }
        Heading("КБЖУ всей порции")
        Text("Заполните только известные значения.",color=muted)
        AmountFields(values) { i,v -> values=ArrayList(values).apply {set(i,v)} }
        if (error.isNotEmpty()) Text(error,color=MaterialTheme.colorScheme.error)
        Button({
            if (time.isAfter(LocalDateTime.now())) {error="Выберите прошедшее время."; return@Button}
            busy=true
            val entry=Meal(meal?.id ?: "entry_${System.currentTimeMillis()}",requireNotNull(chosen),
                time,values,category,meal?.image,grams)
            scope.launch {
                val file=photo?.let { saveImage(ctx,Uri.parse(it),"meal") }
                if (photo!=null && file==null) error="Не удалось сохранить фото."
                else onSave(entry.copy(image=file?.name ?: entry.image), recognizedFoods)
                busy=false
            }
        },wide,enabled=!busy && chosen!=null && validWeight && values.all(::validAmount)) {
            Text(if(busy) "Сохранение…" else if(meal==null) "Добавить в дневник" else "Сохранить изменения")
        }
        if (meal!=null) TextButton({dialog="delete"},wide, enabled=!busy) {
            Text("Удалить запись",color=MaterialTheme.colorScheme.error)
        }
    }
    if (dialog.isNotEmpty()) {
        val deleting=dialog=="delete"
        AlertDialog(onDismissRequest={dialog=""}, title={Text(if(deleting) "Удалить запись?" else "Выйти без сохранения?")},
            text={Text(if(deleting) "Запись и её копия фото будут удалены из дневника." else "Изменения в этой записи будут потеряны.")},
            confirmButton={TextButton({dialog=""; if(deleting && meal!=null) onDelete(meal) else back()}) {
                Text(if(deleting) "Удалить" else "Выйти") }},
            dismissButton={TextButton({dialog=""}) {Text("Отмена")}})
    }
}
