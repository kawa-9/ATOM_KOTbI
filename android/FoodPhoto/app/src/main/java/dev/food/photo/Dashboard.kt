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

import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextOverflow

@Composable
fun Heading(text: String) = Text(text, fontSize = 21.sp, lineHeight = 26.sp, fontWeight = FontWeight.Bold)

@Composable
fun Page(title: String, back: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(back) { Icon(painterResource(R.drawable.ic_back), "Назад") }
            Heading(title)
        }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp, 10.dp, 20.dp, 36.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp), content = content)
    }
}

@Composable
fun RowScope.NavItem(label: String, icon: Int, active: Boolean, click: () -> Unit) {
    val tint = if (active) ink else muted
    Column(Modifier.weight(1f).clickable(onClick = click).padding(vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally) {
        Icon(painterResource(icon), null, tint = tint)
        Text(label, fontSize = 12.sp, color = tint, fontWeight = if (active) FontWeight.Bold else FontWeight.Normal)
    }
}

@Composable
fun Panel(content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxWidth().background(pale, RoundedCornerShape(24.dp)).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp), content = content)
}

@Composable
fun Link(label: String, subtitle: String = "", click: () -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(pale).clickable(onClick = click)
        .padding(17.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(label, fontWeight = FontWeight.SemiBold, fontSize = 16.sp)
            if (subtitle.isNotEmpty()) Text(subtitle, color = muted, fontSize = 14.sp)
        }
        Icon(painterResource(R.drawable.ic_arrow), null, Modifier.size(19.dp), tint = muted)
    }
}

@Composable
fun Portrait(size: Int) {
    val ctx = LocalContext.current
    val file = ctx.getSharedPreferences("profile",0).getString("avatar", null)
    Box(Modifier.size(size.dp).clip(CircleShape).background(pale), contentAlignment = Alignment.Center) {
        if (file == null) Icon(painterResource(R.drawable.ic_person), "Профиль", Modifier.size((size/2).dp))
        else AsyncImage(File(ctx.filesDir,file), "Профиль", Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
    }
}

@Composable
fun Home(meals: List<Meal>, today: LocalDate, go: (String)->Unit, edit: (Meal)->Unit, add: ()->Unit) {
    val items = meals.produceOnly().filter { it.day == today }
    val prefs = LocalContext.current.getSharedPreferences("profile",0)
    val goals = nutrients.indices.map { number(prefs.getString("goal$it","").orEmpty()) }
    val sums = items.totals()
    val track = muted.copy(alpha = .16f)
    val accent = ink
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(today.format(DateTimeFormatter.ofPattern("EEEE, d MMMM",ru)).replaceFirstChar { it.uppercase() }, color = muted)
                Text("Сегодня", fontSize = 34.sp, lineHeight = 40.sp, fontWeight = FontWeight.Bold, letterSpacing = (-1).sp)
            }
            IconButton({ go("profile") }, Modifier.size(50.dp)) { Portrait(48) }
        }
        Panel {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Потреблено", color = muted)
                    Text(fmt(sums[0]), fontSize = 40.sp, lineHeight = 47.sp, fontWeight = FontWeight.Bold)
                    Text(if (goals[0] > 0) "из ${fmt(goals[0])} ккал" else "ккал", color = muted)
                }
                if (goals[0] > 0) {
                    val ratio = (sums[0]/goals[0]).toFloat()
                    Box(Modifier.size(88.dp), contentAlignment = Alignment.Center) {
                        Canvas(Modifier.size(76.dp)) {
                            val stroke = Stroke(8.dp.toPx(), cap = StrokeCap.Round)
                            drawCircle(track, style = stroke)
                            if (ratio > 0) drawArc(accent,-90f,360f*ratio.coerceAtMost(1f),false,style = stroke)
                        }
                        Text("${(ratio*100).toInt()}%", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    }
                } else Icon(painterResource(R.drawable.ic_plate), null, Modifier.size(64.dp), tint = muted)
            }
            HorizontalDivider()
            Row {
                for (i in 1..3) Column(Modifier.weight(1f)) {
                    Text(nutrients[i], color = muted, fontSize = 14.sp)
                    Text("${fmt(sums[i])} г", fontWeight = FontWeight.Bold, fontSize = 19.sp)
                    if (goals[i] > 0) Text("из ${fmt(goals[i])} г", color = muted, fontSize = 12.sp)
                }
            }
            if (items.any { m -> m.amounts.any { it.isBlank() } })
                Text("Учтены только заполненные значения", color = muted, fontSize = 13.sp)
        }
        Link("Помощник", "Чат об овощах и фруктах") { go("chat") }
        ProduceTotals(items)
        OutlinedButton({ go("history") }, wide) {
            Icon(painterResource(R.drawable.ic_clock), null, Modifier.size(19.dp))
            Spacer(Modifier.width(9.dp))
            Text("Посмотреть историю", fontSize = 16.sp)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Heading("Овощи и фрукты") }
            TextButton(add) { Text("+ Добавить") }
        }
        if (items.isEmpty()) Panel {
            Text("Сегодня пока нет записей", fontWeight = FontWeight.SemiBold)
            Text("Сфотографируйте овощ или фрукт либо выберите его из списка.", color = muted)
        } else items.forEach { MealRow(it, edit) }
    }
}

@Composable
fun MealRow(meal: Meal, edit: (Meal) -> Unit) {
    val ctx = LocalContext.current
    val prefs = ctx.getSharedPreferences("profile",0)
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).clickable { edit(meal) }
        .padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        if (prefs.getBoolean("thumbs",true)) {
            val mod = Modifier.size(56.dp).clip(RoundedCornerShape(16.dp))
            if (meal.image != null) AsyncImage(File(ctx.filesDir,meal.image), null, mod, contentScale = ContentScale.Crop)
            else Icon(painterResource(R.drawable.ic_plate), null, mod.background(pale).padding(13.dp))
            Spacer(Modifier.width(12.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(meal.name + if (meal.grams.isBlank()) "" else " · ${meal.grams} г", fontWeight = FontWeight.SemiBold, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text("${meal.time.format(timeFormat)} · ${meal.kind}", color = muted, fontSize = 13.sp)
        }
        Text(if (meal.amounts[0].isEmpty()) "—" else "${meal.amounts[0]} ккал", fontSize = 14.sp)
        Icon(painterResource(R.drawable.ic_arrow), null, Modifier.size(18.dp), tint = muted)
    }
}

@Composable
fun History(meals: List<Meal>, back: () -> Unit, edit: (Meal) -> Unit) {
    var query by rememberSaveable { mutableStateOf("") }
    var filter by rememberSaveable { mutableStateOf("Все") }
    val days = meals.filter {
        (if (filter=="Все") it.kind in kinds else it.kind==filter) && normalized(it.name).contains(normalized(query))
    }.groupBy { it.day }
    Column(Modifier.fillMaxSize().padding(horizontal = 20.dp)) {
        TextButton(back) { Text("‹  Назад") }
        Heading("История")
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            val filters = listOf("Все") + kinds + if (meals.any { it.kind==archive }) listOf(archive) else emptyList()
            filters.forEach { label ->
                FilterChip(filter==label, {filter=label}, label={Text(label)})
            }
        }
        if (filter==archive) Text("Прежние записи не входят в новые итоги.",color=muted)
        OutlinedTextField(query, {query=it}, Modifier.fillMaxWidth().padding(vertical = 12.dp),
            singleLine = true, shape = RoundedCornerShape(18.dp), placeholder = { Text("Поиск по названию") })
        LazyColumn(verticalArrangement = Arrangement.spacedBy(14.dp), contentPadding = PaddingValues(bottom = 28.dp)) {
            if (days.isEmpty()) item { Text(if (meals.isEmpty()) "Здесь появятся овощи и фрукты." else "Ничего не найдено", color = muted) }
            days.forEach { (day, entries) ->
                item { Heading(day.format(dateFormat)) }
                entries.groupBy { it.time.hour }.forEach { (hour, block) ->
                    item { Panel {
                        Text("%02d:00 – %02d:59".format(hour,hour), fontWeight = FontWeight.Bold)
                        block.forEach { MealRow(it,edit) }
                    } }
                }
            }
        }
    }
}

@Composable
fun Stats(meals: List<Meal>, today: LocalDate, back: () -> Unit) {
    var offset by rememberSaveable { mutableIntStateOf(0) }
    val days = (6 downTo 0).map { today.minusDays(it + offset * 7L) }
    val entries = days.map { day -> meals.produceOnly().filter { it.day == day } }
    val totals = entries.map { it.totals() }
    val peak = totals.maxOf { it[0] }.coerceAtLeast(1.0)
    Page("Статистика", back) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton({offset++}) { Icon(painterResource(R.drawable.ic_back),"Неделей раньше") }
            val short = DateTimeFormatter.ofPattern("d MMM",ru)
            Text("${days.first().format(short)} — ${days.last().format(short)}", Modifier.weight(1f),
                textAlign = androidx.compose.ui.text.style.TextAlign.Center, fontWeight = FontWeight.SemiBold)
            IconButton({offset--}, enabled = offset>0) { Icon(painterResource(R.drawable.ic_arrow),"Неделей позже") }
        }
        Panel {
            Heading("Калории за 7 дней")
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.Bottom) {
                days.forEachIndexed { i, day ->
                    val known = entries[i].any { it.amounts[0].isNotEmpty() }
                    Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(if (known) fmt(totals[i][0]) else "–", fontSize = 10.sp)
                        Box(Modifier.padding(vertical = 8.dp).width(18.dp)
                            .height((4+110*totals[i][0]/peak).dp).background(if (known) ink else muted.copy(alpha=.22f),CircleShape))
                        Text(day.format(DateTimeFormatter.ofPattern("EE",ru)), fontSize = 12.sp)
                    }
                }
            }
            Text("Прочерк означает, что калории не указаны.", color = muted, fontSize = 13.sp)
        }
        ProduceTotals(entries.flatten())
        Heading("Итого за период")
        Panel {
            nutrients.forEachIndexed { i, label ->
                Row {
                    Text(label, Modifier.weight(1f))
                    Text(if (entries.flatten().none { it.amounts[i].isNotEmpty() }) "—" else
                        "${fmt(totals.sumOf { it[i] })} ${units[i]}", fontWeight = FontWeight.Bold)
                }
            }
            HorizontalDivider()
            Text("Записей в дневнике за период: ${entries.sumOf { it.size }}", color = muted)
        }
    }
}

@Composable
fun ProduceTotals(items: List<Meal>) {
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        kinds.forEach { kind ->
            val group=items.filter { it.kind==kind }
            Column(Modifier.weight(1f).background(pale,RoundedCornerShape(18.dp)).padding(14.dp)) {
                Text(kind,color=muted)
                Text(if(group.none { it.grams.isNotEmpty() }) "— г" else "${fmt(group.sumOf { number(it.grams) })} г",
                    fontSize=22.sp,fontWeight=FontWeight.Bold)
                Text("Записей: ${group.size}",color=muted,fontSize=13.sp)
                if(group.any { it.grams.isEmpty() }) Text("Есть записи без массы",color=muted,fontSize=12.sp)
            }
        }
    }
}
