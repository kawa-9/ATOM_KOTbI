package dev.food.photo

import android.net.Uri
import android.os.Bundle
import androidx.activity.*
import androidx.activity.compose.*
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.*
import androidx.core.content.FileProvider
import androidx.core.view.WindowCompat
import kotlinx.coroutines.*
import java.io.File
import java.time.*

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val prefs = remember { getSharedPreferences("profile", 0) }
            var theme by remember { mutableStateOf(prefs.getString("theme", "Системная")!!) }
            val dark = when (theme) {
                "Светлая" -> false
                "Тёмная" -> true
                else -> isSystemInDarkTheme()
            }
            SideEffect {
                WindowCompat.getInsetsController(window, window.decorView).apply {
                    isAppearanceLightStatusBars = !dark
                    isAppearanceLightNavigationBars = !dark
                }
            }
            val fg = if (dark) Color.White else Color(0xFF141415)
            val bg = if (dark) Color(0xFF101011) else Color.White
            val soft = if (dark) Color(0xFF222225) else Color(0xFFF3F3F5)
            val secondary = if (dark) Color(0xFFBDBDC4) else Color(0xFF626269)
            val colors = (if (dark) darkColorScheme() else lightColorScheme()).copy(
                primary = fg, onPrimary = bg, background = bg, onBackground = fg,
                surface = bg, onSurface = fg, surfaceVariant = soft, onSurfaceVariant = secondary,
                surfaceContainer = soft, surfaceContainerHigh = soft, surfaceTint = bg,
                secondary = fg, onSecondary = bg, secondaryContainer = soft, onSecondaryContainer = fg,
                primaryContainer = soft, onPrimaryContainer = fg, outline = secondary,
                outlineVariant = secondary.copy(alpha = .22f))
            MaterialTheme(colorScheme = colors) {
                Surface(Modifier.fillMaxSize()) {
                    AccountGate {
                        App(theme) { theme = it; prefs.edit().putString("theme", it).apply() }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun App(theme: String, setTheme: (String) -> Unit) {
    val ctx = LocalContext.current
    val diary = remember { Diary(ctx) }
    val account = CurrentAccount.current
    val recognizer = remember(ctx, account.sessionToken) {
        account.sessionToken?.let { ServerFoodRecognizer(ctx, it) }
    }
    val pets = remember { PetStore(ctx) }
    var meals by remember { mutableStateOf(diary.read()) }
    var page by rememberSaveable { mutableStateOf("home") }
    var origin by rememberSaveable { mutableStateOf("home") }
    var selected by rememberSaveable { mutableStateOf<String?>(null) }
    var photo by rememberSaveable { mutableStateOf<String?>(null) }
    var pending by rememberSaveable { mutableStateOf<String?>(null) }
    var sheet by rememberSaveable { mutableStateOf(false) }
    var today by remember { mutableStateOf(LocalDate.now()) }
    LaunchedEffect(Unit) { while (true) { delay(15000); today = LocalDate.now() } }
    val snack = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    fun notifyUser(text: String) { scope.launch { snack.currentSnackbarData?.dismiss(); snack.showSnackbar(text) } }
    val go: (String) -> Unit = { page = it }
    val back: () -> Unit = {
        page = when (page) {
            "edit", "editBody", "goals" -> "editor"
            "editor", "settings", "body", "server", "pet" -> "profile"
            "meal" -> origin
            else -> "home"
        }
    }
    fun openMeal(meal: Meal?, uri: String? = null) {
        selected = meal?.id
        photo = uri
        origin = page
        page = "meal"
    }
    val gallery = rememberLauncherForActivityResult(PickVisualMedia()) { uri ->
        if (uri != null) openMeal(null, uri.toString())
    }
    val camera = rememberLauncherForActivityResult(TakePicture()) { ok ->
        if (ok) pending?.let { openMeal(null, it) }
        pending = null
    }
    BackHandler(page != "home", onBack = back)
    Box(Modifier.fillMaxSize().safeDrawingPadding().imePadding()) {
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) {
                when (page) {
                    "chat" -> AssistantChat(back)
                    "home" -> Home(meals, today, go, { openMeal(it) }, { sheet = true })
                    "stats" -> Stats(meals, today, back)
                    "profile" -> Profile(meals.produceOnly(), go, back)
                    "pet" -> PetsPage(back, pets)
                    "editor" -> Page("Редактирование", back) {
                        Link("Личные данные", "Имя и фото") { go("edit") }
                        Link("Состав тела", "Пол, рост, вес и обхваты") { go("editBody") }
                        Link("Дневные цели", "Калории и БЖУ") { go("goals") }
                    }
                    "server" -> ServerPage(back)
                    "editBody" -> BodyPage(back, true)
                    "edit" -> EditProfile(back)
                    "body" -> BodyPage(back)
                    "settings" -> Settings(theme, setTheme, back)
                    "goals" -> Goals(back)
                    "history" -> History(meals, back) { openMeal(it) }
                    "meal" -> MealEditor(meals.find { it.id == selected }, photo, back,
                        onSave = { entry, recognized ->
                            val existed = meals.any { it.id == entry.id }
                            val fromModel = if (!existed) pets.collectRecognized(recognized.map { it.name }) else null
                            val fromDiary = if (fromModel == null && !existed) pets.collectDiaryFruit(entry) else null
                            diary.put(entry)
                            meals = diary.read()
                            back()
                            notifyUser(if (fromModel != null) "Питомец получил фрукты: " + fromModel
                                else if (fromDiary != null) "Запись сохранена · питомец получил " + fromDiary
                                else "Запись сохранена")
                        },
                        onDelete = {
                            diary.remove(it.id)
                            it.image?.let { file -> File(ctx.filesDir, file).delete() }
                            meals = diary.read()
                            back()
                            notifyUser("Запись удалена")
                        },
                        recognizer = recognizer)
                }
            }
            if (page in listOf("home", "stats")) {
                HorizontalDivider()
                Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                    NavItem("Дневник", R.drawable.ic_home, page == "home") { go("home") }
                    FilledIconButton({ sheet = true }, Modifier.size(66.dp), shape = CircleShape) {
                        Icon(painterResource(R.drawable.ic_camera), "Добавить овощ или фрукт", Modifier.size(32.dp))
                    }
                    NavItem("Статистика", R.drawable.ic_chart, page == "stats") { go("stats") }
                }
            }
        }
        SnackbarHost(snack, Modifier.align(Alignment.BottomCenter))
    }
    if (sheet) ModalBottomSheet(onDismissRequest = { sheet = false }, containerColor = paper,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Heading("Добавить овощ или фрукт")
            Button({
                sheet = false
                try {
                    val dir = File(ctx.cacheDir, "shots").apply { mkdirs() }
                    val uri = FileProvider.getUriForFile(ctx, ctx.packageName + ".photos",
                        File.createTempFile("food", ".jpg", dir))
                    pending = uri.toString()
                    camera.launch(uri)
                } catch (e: Exception) { pending = null; notifyUser("Камера недоступна") }
            }, wide) { Text("Сделать фото") }
            OutlinedButton({
                sheet = false
                try { gallery.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly)) }
                catch (e: Exception) { notifyUser("Галерея недоступна") }
            }, wide) { Text("Выбрать из галереи") }
            TextButton({ sheet = false; openMeal(null) }, wide) { Text("Выбрать из списка") }
            Spacer(Modifier.height(12.dp))
        }
    }
}
