package dev.food.photo

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.math.max

private data class PetKind(
    val id: String, val title: String, val description: String,
    val health: Int, val hunger: Float, val speed: Float, val xpMultiplier: Float
)

private val petKinds = listOf(
    PetKind("cat", "Кот", "Любит поспать и поесть", 50, 50f, 1f, 1f),
    PetKind("dog", "Собака", "Весёлая и активная", 60, 40f, 1.3f, 1f),
    PetKind("dragon", "Дракон", "Сильный, растёт медленно", 70, 30f, .8f, 1.5f)
)

private data class PetFruit(val id: String, val title: String, val hunger: Int, val names: List<String>)
private val petFruits = listOf(
    PetFruit("apple", "Яблоко", 15, listOf("яблоко", "яблоки", "яблоко гала", "яблоко голден")),
    PetFruit("banana", "Банан", 20, listOf("банан", "бананы")),
    PetFruit("pear", "Груша", 18, listOf("груша", "груши")),
    PetFruit("orange", "Апельсин", 12, listOf("апельсин", "апельсины"))
)

data class PetSnapshot(
    val petId: String?, val name: String, val health: Int, val hunger: Float,
    val level: Int, val xp: Float, val inventory: Map<String, Int>,
    val events: List<String>, val lastTick: Long
) {
    val state: String get() {
        if (petId == null) return "idle"
        if (hunger <= 0f) return "crying"
        if (hunger < 30f) return "sad"
        return if (hunger > 70f && health > 70) "happy" else "idle"
    }
    val needed: Int get() = (100 * max(1, level) * kindFor(petId).xpMultiplier).toInt()
}

private fun kindFor(id: String?) = petKinds.firstOrNull { it.id == id } ?: petKinds.first()
private fun bound(value: Float) = value.coerceIn(0f, 100f)

/** Stores pet progress locally; the rules and fruit values match the desktop pet. */
class PetStore(context: Context) {
    private val prefs = context.getSharedPreferences("desktop_pet", Context.MODE_PRIVATE)
    private var data = load()

    private fun empty() = PetSnapshot(null, "", 0, 0f, 1, 0f,
        petFruits.associate { it.id to 0 }, emptyList(), System.currentTimeMillis())

    private fun load(): PetSnapshot {
        val raw = prefs.getString("pet_json", null) ?: return empty()
        return try {
            val o = JSONObject(raw)
            val id = o.optString("pet_type_id").takeIf { value -> petKinds.any { it.id == value } }
            val inv = o.optJSONObject("inventory")
            val stock = petFruits.associate { f -> f.id to (inv?.optInt(f.id, 0) ?: 0).coerceAtLeast(0) }
            val arr = o.optJSONArray("events")
            val log = if (arr == null) emptyList() else (0 until arr.length()).map { arr.optString(it) }.takeLast(10)
            PetSnapshot(id, o.optString("name").take(40), o.optInt("health", 0).coerceIn(0, 100),
                o.optDouble("hunger", 0.0).toFloat().coerceIn(0f, 100f), o.optInt("level", 1).coerceAtLeast(1),
                o.optDouble("xp", 0.0).toFloat().coerceAtLeast(0f), stock, log,
                o.optLong("last_tick", System.currentTimeMillis()))
        } catch (_: Exception) { empty() }
    }

    private fun save(next: PetSnapshot) {
        data = next.copy(events = next.events.takeLast(10), inventory = next.inventory.mapValues { it.value.coerceAtLeast(0) })
        val o = JSONObject().put("pet_type_id", data.petId ?: "").put("name", data.name)
            .put("health", data.health).put("hunger", data.hunger.toDouble()).put("level", data.level)
            .put("xp", data.xp.toDouble()).put("last_tick", data.lastTick)
            .put("inventory", JSONObject().apply { data.inventory.forEach { (key, value) -> put(key, value) } })
            .put("events", JSONArray(data.events))
        prefs.edit().putString("pet_json", o.toString()).apply()
    }

    fun snapshot() = data.copy(inventory = data.inventory.toMap(), events = data.events.toList())
    private fun withEvent(base: PetSnapshot, text: String) = base.copy(events = (base.events + text).takeLast(10))

    fun choose(id: String, name: String) {
        val kind = petKinds.first { it.id == id }
        val chosenName = name.trim().take(40).ifEmpty { kind.title }
        val next = data.copy(petId=id, name=chosenName, health=kind.health, hunger=kind.hunger,
            level=1, xp=0f, lastTick=System.currentTimeMillis())
        save(withEvent(next, "Выбран питомец: " + chosenName))
    }

    fun rename(name: String) {
        val normalizedName = name.trim().take(40)
        if (data.petId == null || normalizedName.isEmpty()) return
        save(withEvent(data.copy(name=normalizedName), "Имя питомца изменено."))
    }

    fun tick(): PetSnapshot {
        val petId = data.petId ?: return snapshot()
        val now = System.currentTimeMillis()
        val minutes = max(0L, now-data.lastTick) / 60_000L
        if (minutes > 0) {
            val wasCrying = data.state == "crying"
            var next = data.copy(hunger=bound(data.hunger - minutes * kindFor(petId).speed), lastTick=data.lastTick + minutes*60_000L)
            if (next.state == "crying" && !wasCrying) next = withEvent(next, "Питомец голоден: лежит и плачет. Покормите его.")
            save(next)
        }
        return snapshot()
    }

    /** Collect fruit detected by the server, once when the diary entry is added. */
    fun collectRecognized(names: List<String>): String? {
        val counts = petFruits.associate { f -> f.id to names.count { normalized(it) in f.names.map(::normalized) } }
        if (counts.values.sum() == 0) return null
        val stock = data.inventory.toMutableMap()
        counts.forEach { (id, count) -> stock[id] = (stock[id] ?: 0) + count }
        val summary = petFruits.filter { (counts[it.id] ?: 0) > 0 }
            .joinToString(", ") { it.title + " × " + counts[it.id] }
        save(withEvent(data.copy(inventory=stock), "Собрано: " + summary))
        return summary
    }

    /** Until the model is connected, a newly saved matching fruit diary entry is the demo source. */
    fun collectDiaryFruit(meal: Meal): String? {
        if (meal.kind != "Фрукты") return null
        val fruit = petFruits.firstOrNull { normalized(meal.name) in it.names.map(::normalized) } ?: return null
        val stock = data.inventory.toMutableMap()
        stock[fruit.id] = (stock[fruit.id] ?: 0) + 1
        save(withEvent(data.copy(inventory=stock), "Добавлено из дневника: " + fruit.title + " × 1"))
        return fruit.title
    }

    fun feed(id: String): Boolean {
        tick()
        if (data.petId == null || (data.inventory[id] ?: 0) <= 0) return false
        val fruit = petFruits.firstOrNull { it.id == id } ?: return false
        val kind = kindFor(data.petId)
        val inventory = data.inventory.toMutableMap()
        inventory[id] = (inventory[id] ?: 1) - 1
        var next = data.copy(inventory=inventory, hunger=bound(data.hunger+fruit.hunger),
            health=(data.health+5).coerceAtMost(100), xp=data.xp+10*kind.xpMultiplier)
        next = withEvent(next, "Питомец съел: " + fruit.title)
        while (next.xp >= next.needed) {
            next = withEvent(next.copy(xp=next.xp-next.needed, level=next.level+1), "Новый уровень: " + (next.level+1))
        }
        save(next.copy(lastTick=System.currentTimeMillis()))
        return true
    }
}

@Composable
fun PetsPage(back: () -> Unit, store: PetStore) {
    var snapshot by remember { mutableStateOf(store.tick()) }
    var candidate by rememberSaveable { mutableStateOf(snapshot.petId ?: "cat") }
    var draftName by rememberSaveable { mutableStateOf(snapshot.name.ifBlank { "Кот" }) }
    var selecting by remember { mutableStateOf(snapshot.petId == null) }
    var changeDialog by remember { mutableStateOf(false) }
    var renameDialog by remember { mutableStateOf(false) }
    var renameText by remember { mutableStateOf(snapshot.name) }
    var transient by remember { mutableStateOf<String?>(null) }
    var foodId by rememberSaveable { mutableStateOf("apple") }
    var foodMenu by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(10_000)
            snapshot = store.tick()
            if (snapshot.state == "crying") transient = null
        }
    }
    LaunchedEffect(transient) {
        if (transient == "eating") { delay(2500); transient = null }
    }
    val kind = kindFor(if (selecting) candidate else snapshot.petId)
    val shownState = transient ?: snapshot.state
    val ctx = LocalContext.current
    val sprite = remember(kind.id, shownState) {
        ctx.resources.getIdentifier("pet_" + kind.id + "_" + shownState, "drawable", ctx.packageName)
    }
    val labels = mapOf("idle" to "Спокоен", "eating" to "Ест", "happy" to "Радуется",
        "sad" to "Грустит: пора поесть", "crying" to "Лежит и плачет от голода", "sleeping" to "Спит")

    Page("Питомец", back) {
        Text("Игровой уход за питомцем · фрукты пополняются из дневника", color=muted, fontSize=14.sp)
        if (selecting) {
            Panel {
                Heading(if (snapshot.petId == null) "Выберите питомца" else "Новый питомец")
                petKinds.forEach { item ->
                    Row(Modifier.fillMaxWidth().clickable { candidate=item.id; draftName=item.title },
                        verticalAlignment=Alignment.CenterVertically) {
                        RadioButton(candidate==item.id, { candidate=item.id; draftName=item.title })
                        Column {
                            Text(item.title, fontWeight=FontWeight.SemiBold)
                            Text(item.description, color=muted, fontSize=13.sp)
                        }
                    }
                }
                OutlinedTextField(draftName, { draftName=it.take(40) }, Modifier.fillMaxWidth(),
                    singleLine=true, label={ Text("Имя питомца") }, shape=RoundedCornerShape(16.dp))
                Button({ store.choose(candidate,draftName); snapshot=store.snapshot(); selecting=false; transient=null }, wide) {
                    Text("Выбрать питомца")
                }
            }
        }
        Panel {
            if (sprite != 0) {
                androidx.compose.foundation.Image(painterResource(sprite), kind.title,
                    Modifier.fillMaxWidth().height(238.dp), alignment=Alignment.Center)
            }
            Text(if (snapshot.petId == null) kind.title + " · Здоровье " + kind.health + " · Сытость " + kind.hunger.toInt()
                else snapshot.name + " · Уровень " + snapshot.level + " · " + (labels[shownState] ?: "Спокоен"),
                Modifier.fillMaxWidth(), textAlign=androidx.compose.ui.text.style.TextAlign.Center,
                fontWeight=FontWeight.SemiBold)
        }
        Panel {
            PetProgress("Здоровье", if (snapshot.petId==null) 0 else snapshot.health, 100)
            PetProgress("Сытость", if (snapshot.petId==null) 0 else snapshot.hunger.toInt(), 100)
            PetProgress("Опыт", if (snapshot.petId==null) 0 else snapshot.xp.toInt(), if (snapshot.petId==null) 100 else snapshot.needed)
        }
        if (snapshot.petId != null) {
            Panel {
                Heading("Покормить")
                Row(verticalAlignment=Alignment.CenterVertically, horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                    Box(Modifier.weight(1f)) {
                        OutlinedButton({ foodMenu=true }, Modifier.fillMaxWidth()) {
                            val food = petFruits.first { it.id == foodId }
                            Text(food.title + " × " + (snapshot.inventory[foodId] ?: 0))
                        }
                        DropdownMenu(foodMenu, { foodMenu=false }) {
                            petFruits.forEach { food -> DropdownMenuItem(
                                text={Text(food.title + " × " + (snapshot.inventory[food.id] ?: 0))},
                                onClick={foodId=food.id; foodMenu=false}) }
                        }
                    }
                    Button({ if (store.feed(foodId)) { snapshot=store.snapshot(); transient="eating" } },
                        enabled=(snapshot.inventory[foodId] ?: 0) > 0) { Text("Покормить") }
                }
                Text("Как в настольной версии: фрукт даёт сытость, здоровье и опыт.", color=muted, fontSize=13.sp)
            }
            Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                OutlinedButton({ renameText=snapshot.name; renameDialog=true }, Modifier.weight(1f)) { Text("Переименовать") }
                OutlinedButton({ candidate=kind.id; draftName=kind.title; changeDialog=true }, Modifier.weight(1f)) { Text("Сменить питомца") }
            }
            OutlinedButton({
                if (snapshot.state != "crying") transient = if (transient=="sleeping") null else "sleeping"
            }, wide, enabled=snapshot.state!="crying") { Text(if (shownState=="sleeping") "Проснуться" else "Спать") }
        }
        Panel {
            Heading("Последние события")
            if (snapshot.events.isEmpty()) Text("Событий пока нет", color=muted)
            snapshot.events.takeLast(10).reversed().forEach { Text("•  " + it, fontSize=14.sp) }
        }
    }
    if (changeDialog) AlertDialog(onDismissRequest={changeDialog=false},
        title={Text("Сменить питомца?")},
        text={Text("Уровень, опыт, здоровье и сытость начнутся заново. Инвентарь фруктов сохранится.")},
        confirmButton={TextButton({changeDialog=false; selecting=true; transient=null}) { Text("Продолжить") }},
        dismissButton={TextButton({changeDialog=false}) { Text("Отмена") }})
    if (renameDialog) AlertDialog(onDismissRequest={renameDialog=false}, title={Text("Переименовать питомца")},
        text={OutlinedTextField(renameText,{renameText=it.take(40)},singleLine=true,label={Text("Имя")})},
        confirmButton={TextButton({store.rename(renameText); snapshot=store.snapshot(); renameDialog=false}) { Text("Сохранить") }},
        dismissButton={TextButton({renameDialog=false}) { Text("Отмена") }})
}

@Composable
private fun PetProgress(label: String, value: Int, maximum: Int) {
    val safeMax=maximum.coerceAtLeast(1)
    Column(verticalArrangement=Arrangement.spacedBy(4.dp)) {
        Text(label + " · " + value.coerceIn(0,safeMax) + " / " + safeMax, fontSize=14.sp)
        LinearProgressIndicator(progress={value.coerceIn(0,safeMax).toFloat()/safeMax},
            modifier=Modifier.fillMaxWidth(), color=ink, trackColor=muted.copy(alpha=.18f))
    }
}
