package app.drift

import android.Manifest
import android.app.AppOpsManager
import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.database.sqlite.SQLiteDatabase
import android.graphics.Bitmap
import android.graphics.Canvas
import android.util.Base64
import android.database.sqlite.SQLiteOpenHelper
import android.os.Process
import android.provider.CallLog
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.Calendar

/** What was used and when. Android forgets the details after about a week, so they are kept here. */
class Store(c: Context) : SQLiteOpenHelper(c.applicationContext, "drift.db", null, 1) {
    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE sessions(start INTEGER PRIMARY KEY, end INTEGER NOT NULL, pkg TEXT NOT NULL)")
        db.execSQL("CREATE TABLE unlocks(t INTEGER PRIMARY KEY)")
    }
    override fun onUpgrade(db: SQLiteDatabase, old: Int, new: Int) = Unit
}

data class Session(val pkg: String, val start: Long, var end: Long)

object Usage {
    private const val KEEP_DAYS = 30
    private val lock = Any()

    fun allowed(c: Context) = c.getSystemService(AppOpsManager::class.java)
        .unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.packageName) == AppOpsManager.MODE_ALLOWED

    fun callsAllowed(c: Context) = c.checkSelfPermission(Manifest.permission.READ_CALL_LOG) == PackageManager.PERMISSION_GRANTED

    fun day(offset: Int = 0): Long = Calendar.getInstance().run {
        set(Calendar.HOUR_OF_DAY, 0); set(Calendar.MINUTE, 0); set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
        add(Calendar.DAY_OF_YEAR, offset); timeInMillis
    }

    /** Turns Android's events into sessions. Moving between screens of one app doesn't end a session; leaving it or turning the screen off does. */
    fun read(c: Context, from: Long, to: Long): Pair<List<Session>, List<Long>> {
        val out = ArrayList<Session>()
        val unlocks = ArrayList<Long>()
        val events = c.getSystemService(UsageStatsManager::class.java).queryEvents(from, to) ?: return out to unlocks
        val e = UsageEvents.Event()
        var cur: Session? = null
        var pausedAt = 0L
        fun close(at: Long) {
            cur?.let { it.end = if (pausedAt > 0) minOf(pausedAt, at) else at; if (it.end - it.start >= 1000) out += it }
            cur = null; pausedAt = 0
        }
        while (events.getNextEvent(e)) {
            when (e.eventType) {
                UsageEvents.Event.ACTIVITY_RESUMED -> {
                    if (cur?.pkg == e.packageName && (pausedAt == 0L || e.timeStamp - pausedAt < 3000)) pausedAt = 0
                    else { close(e.timeStamp); cur = Session(e.packageName, e.timeStamp, e.timeStamp) }
                }
                UsageEvents.Event.ACTIVITY_PAUSED -> if (cur?.pkg == e.packageName) pausedAt = e.timeStamp
                UsageEvents.Event.SCREEN_NON_INTERACTIVE, UsageEvents.Event.DEVICE_SHUTDOWN -> close(e.timeStamp)
                UsageEvents.Event.KEYGUARD_HIDDEN -> unlocks += e.timeStamp
            }
        }
        close(to)
        val skip = launchers(c)
        return out.filter { it.pkg !in skip } to unlocks
    }

    private fun launchers(c: Context) = c.packageManager
        .queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), PackageManager.MATCH_ALL)
        .mapTo(hashSetOf("com.android.systemui", "android", "com.samsung.android.app.aodservice")) { it.activityInfo.packageName }

    /** Reads what is new and writes phone.json for Syncthing. */
    fun collect(c: Context, export: Boolean = true) = synchronized(lock) {
        if (!allowed(c)) return@synchronized
        val now = System.currentTimeMillis()
        val prefs = c.getSharedPreferences("drift", 0)
        // Start again a little before the last time, at a moment when no app was open, so no session is cut in two.
        val last = prefs.getLong("until", 0)
        Store(c).use { store ->
            val db = store.writableDatabase
            val from = if (last == 0L) now - 10 * 86_400_000L else db.rawQuery(
                "SELECT max(start) FROM sessions WHERE start<=?", arrayOf((last - 60_000).toString())).use { if (it.moveToFirst() && !it.isNull(0)) minOf(it.getLong(0), last - 60_000) else last - 60_000 }
            val (sessions, unlocks) = read(c, from, now)
            db.beginTransaction()
            try {
                db.delete("sessions", "start>=? OR start<?", arrayOf(from.toString(), day(-KEEP_DAYS).toString()))
                db.delete("unlocks", "t<?", arrayOf(day(-KEEP_DAYS).toString()))
                for (s in sessions) db.insertWithOnConflict("sessions", null, ContentValues().apply { put("start", s.start); put("end", s.end); put("pkg", s.pkg) }, SQLiteDatabase.CONFLICT_REPLACE)
                for (t in unlocks) db.insertWithOnConflict("unlocks", null, ContentValues().apply { put("t", t) }, SQLiteDatabase.CONFLICT_IGNORE)
                db.setTransactionSuccessful()
            } finally { db.endTransaction() }
            prefs.edit().putLong("until", now).apply()
            if (export) write(c, "phone.json", build(c, db, now).toString())
        }
    }

    /** The folder shared by Syncthing. An app can always use its own media folder, so no storage permission is needed. */
    @Suppress("DEPRECATION")
    fun folder(c: Context): File? = c.externalMediaDirs.firstOrNull()?.let { File(it, "sync").apply { mkdirs() } }

    fun write(c: Context, name: String, text: String) {
        val dir = folder(c) ?: return
        val tmp = File(c.cacheDir, name).apply { writeText(text) }
        val part = File(dir, ".$name.tmp")
        tmp.copyTo(part, overwrite = true)
        part.renameTo(File(dir, name))
        tmp.delete()
    }

    fun read(c: Context, name: String): String? = runCatching { File(folder(c), name).readText() }.getOrNull()

    fun laptop(c: Context): String? = runCatching { read(c, "laptop.json")?.takeIf { JSONObject(it).getInt("v") == 1 } }.getOrNull()

    private fun build(c: Context, db: SQLiteDatabase, now: Long): JSONObject {
        val index = HashMap<String, Int>()
        val names = JSONArray(); val spans = JSONArray(); val unlocks = JSONArray()
        val rules = Rules(c)
        val icons = JSONObject()
        db.rawQuery("SELECT pkg FROM sessions GROUP BY pkg ORDER BY sum(end-start) DESC LIMIT 45", null).use {
            while (it.moveToNext()) icon(c, it.getString(0))?.let { pic -> icons.put(label(c, it.getString(0)), pic) }
        }
        db.rawQuery("SELECT start,end,pkg FROM sessions ORDER BY start", null).use {
            while (it.moveToNext()) {
                val label = label(c, it.getString(2))
                val n = index.getOrPut(label) { names.put(JSONArray(listOf(label, rules.category(it.getString(2), label), "app", ""))); index.size }
                spans.put(JSONArray(listOf(it.getLong(0) / 1000, maxOf(1, (it.getLong(1) - it.getLong(0)) / 1000), n)))
            }
        }
        db.rawQuery("SELECT t FROM unlocks ORDER BY t", null).use { while (it.moveToNext()) unlocks.put(it.getLong(0) / 1000) }
        return JSONObject().put("v", 1).put("device", "phone").put("name", "Phone").put("updated", now / 1000).put("goals", rules.goals)
            .put("icons", icons).put("names", names).put("spans", spans).put("unlocks", unlocks).put("calls", calls(c))
    }

    private fun label(c: Context, pkg: String): String = runCatching {
        c.packageManager.run { getApplicationLabel(getApplicationInfo(pkg, 0)).toString() }
    }.getOrDefault(pkg)

    /** A small picture of the app, made once and kept. */
    private fun icon(c: Context, pkg: String): String? = runCatching {
        val f = File(File(c.cacheDir, "icons").apply { mkdirs() }, "$pkg.txt")
        if (!f.exists()) {
            val size = 72
            val b = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
            c.packageManager.getApplicationIcon(pkg).run { setBounds(0, 0, size, size); draw(Canvas(b)) }
            val out = ByteArrayOutputStream()
            @Suppress("DEPRECATION") b.compress(Bitmap.CompressFormat.WEBP, 82, out)
            f.writeText("data:image/webp;base64," + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP))
        }
        f.readText()
    }.getOrNull()

    /** Names come from the contacts saved in the call log. Numbers never leave the phone. */
    private fun calls(c: Context): JSONArray {
        val out = JSONArray()
        if (!callsAllowed(c)) return out
        c.contentResolver.query(CallLog.Calls.CONTENT_URI, arrayOf(CallLog.Calls.DATE, CallLog.Calls.DURATION, CallLog.Calls.TYPE, CallLog.Calls.CACHED_NAME),
            "${CallLog.Calls.DATE}>=?", arrayOf(day(-KEEP_DAYS).toString()), "${CallLog.Calls.DATE} ASC")?.use {
            while (it.moveToNext()) {
                val type = when (it.getInt(2)) {
                    CallLog.Calls.INCOMING_TYPE, CallLog.Calls.ANSWERED_EXTERNALLY_TYPE -> "incoming"
                    CallLog.Calls.OUTGOING_TYPE -> "outgoing"
                    CallLog.Calls.REJECTED_TYPE -> "declined"
                    CallLog.Calls.BLOCKED_TYPE -> "blocked"
                    else -> "missed"
                }
                out.put(JSONArray(listOf(it.getLong(0) / 1000, it.getLong(1), type, it.getString(3)?.takeIf(String::isNotBlank) ?: "Unknown number")))
            }
        }
        return out
    }
}

/** Categories and limits. What was changed on the laptop wins, and arrives through laptop.json. */
class Rules(private val c: Context) {
    private val base = JSONObject(c.assets.open("rules.json").bufferedReader().use { it.readText() })
    private val laptop = Usage.laptop(c)?.let(::JSONObject)
    private val mine = laptop?.optJSONObject("categories")
    private val packages = base.getJSONObject("packages").let { p -> p.keys().asSequence().map { it to p.getString(it) }.sortedByDescending { it.first.length }.toList() }
    val goals: JSONObject = laptop?.optJSONObject("goals") ?: base.getJSONObject("goals")

    fun category(pkg: String, label: String): String {
        mine?.optString(label)?.takeIf(String::isNotEmpty)?.let { return it }
        packages.firstOrNull { pkg.startsWith(it.first) }?.let { return it.second }
        val info = runCatching { c.packageManager.getApplicationInfo(pkg, 0) }.getOrNull() ?: return "other"
        return when (info.category) {
            ApplicationInfo.CATEGORY_GAME, ApplicationInfo.CATEGORY_VIDEO, ApplicationInfo.CATEGORY_SOCIAL -> "drift"
            ApplicationInfo.CATEGORY_PRODUCTIVITY -> "focus"
            else -> "other"
        }
    }
}
