package app.drift

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.PowerManager
import android.os.SystemClock
import kotlin.math.max
import kotlin.math.pow

/** Every five minutes, and only while the phone is awake anyway: save new usage and warn if needed. No service keeps running. */
class Tick : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        schedule(c)
        val done = goAsync()
        Thread {
            try {
                // With the screen off nothing new happens, except the end of the last session.
                val on = c.getSystemService(PowerManager::class.java).isInteractive
                val prefs = c.getSharedPreferences("drift", 0)
                if (on || prefs.getBoolean("wasOn", true)) {
                    val now = System.currentTimeMillis()
                    val export = !on || now - prefs.getLong("exported", 0) >= 14 * 60_000
                    Usage.collect(c, export)
                    prefs.edit().putBoolean("wasOn", on).apply { if (export) putLong("exported", now) }.apply()
                    if (on) Warn.check(c)
                    if (export) Lan.sync(c)
                }
            } finally { done.finish() }
        }.start()
    }

    companion object {
        fun schedule(c: Context) {
            val p = PendingIntent.getBroadcast(c, 0, Intent(c, Tick::class.java), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            c.getSystemService(AlarmManager::class.java).setWindow(AlarmManager.ELAPSED_REALTIME, SystemClock.elapsedRealtime() + 4 * 60_000, 2 * 60_000, p)
        }
    }
}

object Warn {
    private const val BREAK = 120_000L

    fun time(ms: Long): String { val m = (ms + 30_000) / 60_000; return if (m >= 60) "${m / 60}h ${"%02d".format(m % 60)}m" else "${m}m" }

    /** Same rules as the laptop: first after a set run of distracting use, then sooner each time it is ignored. */
    fun check(c: Context) {
        if (!Usage.allowed(c)) return
        val now = System.currentTimeMillis(); val day = Usage.day()
        val rules = Rules(c); val cats = HashMap<String, String>()
        val all = Usage.read(c, minOf(day, now - 6 * 3_600_000L), now).first.filter { s ->
            cats.getOrPut(s.pkg) { rules.category(s.pkg, name(c, s.pkg)) } == "drift" }
        var run = 0L; var edge = now; val by = HashMap<String, Long>()
        for (s in all.asReversed()) {
            if (edge - s.end > BREAK) break
            run += s.end - s.start; by.merge(s.pkg, s.end - s.start, Long::plus); edge = s.start
        }
        val total = all.sumOf { max(0, it.end - max(it.start, day)) }
        val p = c.getSharedPreferences("warn", 0); val edit = p.edit()
        val first = rules.goals.optInt("warn_streak", 10) * 60_000L
        val limit = rules.goals.optInt("drift_minutes", 60) * 60_000L
        var count = p.getInt("count", 0); var due = p.getLong("due", first)
        // A shorter run than last time means there was a real break in between.
        if (run < p.getLong("run", 0)) { count = 0; due = first }
        if (count == 0) due = first
        if (run >= due) {
            val text = listOf("Time to get back?", "Still here. Close it and pick one small task.", "You have ignored this before. Close it now.")[minOf(count, 2)]
            show(c, 1, "${time(run)} on ${name(c, by.maxByOrNull { it.value }!!.key)}", "$text Distracting time on the phone today: ${time(total)}.")
            count++
            due = run + max(120_000L, (first * 0.6.pow(count)).toLong())
        }
        var budget = if (p.getLong("day", 0) == day) max(limit, p.getLong("budget", limit)) else limit
        if (run > 0 && total >= budget) {
            show(c, 2, "Daily limit reached", "${time(total)} of distracting apps on the phone today. Your limit is ${time(limit)}.")
            budget = total + 15 * 60_000L
        }
        edit.putInt("count", count).putLong("due", due).putLong("run", run).putLong("day", day).putLong("budget", budget).apply()
    }

    private fun name(c: Context, pkg: String) = runCatching { c.packageManager.run { getApplicationLabel(getApplicationInfo(pkg, 0)).toString() } }.getOrDefault(pkg)

    private fun show(c: Context, id: Int, title: String, text: String) {
        val m = c.getSystemService(NotificationManager::class.java)
        m.createNotificationChannel(NotificationChannel("warn", "Distraction warnings", NotificationManager.IMPORTANCE_HIGH))
        val open = PendingIntent.getActivity(c, 1, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        m.notify(id, Notification.Builder(c, "warn").setSmallIcon(R.drawable.ic_note).setColor(0xFFE76624.toInt()).setContentTitle(title).setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text)).setContentIntent(open).setAutoCancel(true).build())
    }
}
