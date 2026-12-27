package app.drift

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.view.ViewGroup
import android.view.WindowInsets
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.Toast
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import org.json.JSONArray
import org.json.JSONObject

/** Shows the same dashboard as the laptop, from files inside the app. */
class MainActivity : Activity() {
    private lateinit var web: WebView

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val dark = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
        val bg = if (dark) 0xFF0A0A0D.toInt() else 0xFFF4F4F7.toInt()
        web = WebView(this).apply {
            setBackgroundColor(bg)
            settings.javaScriptEnabled = true
            settings.allowContentAccess = false
            overScrollMode = WebView.OVER_SCROLL_NEVER
            isVerticalScrollBarEnabled = false
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = true      // never leaves the dashboard
            }
            addJavascriptInterface(Bridge(), "DriftPhone")
        }
        val root = FrameLayout(this).apply {
            setBackgroundColor(bg)
            addView(web, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            setOnApplyWindowInsetsListener { v, i ->
                if (Build.VERSION.SDK_INT >= 30) i.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()).let { v.setPadding(it.left, it.top, it.right, it.bottom) }
                else @Suppress("DEPRECATION") v.setPadding(0, i.systemWindowInsetTop, 0, i.systemWindowInsetBottom)
                i
            }
        }
        setContentView(root)
        if (Build.VERSION.SDK_INT >= 30 && !dark) window.insetsController?.setSystemBarsAppearance(24, 24)      // dark icons on the light theme
        web.loadUrl("file:///android_asset/index.html")
    }

    override fun onResume() {
        super.onResume()
        Tick.schedule(this)
        Thread {
            Usage.collect(this)
            show()
            if (Lan.sync(this)) show()
        }.start()
    }

    private fun show() = runOnUiThread { web.evaluateJavascript("window.refresh&&refresh()", null) }

    private fun pairAndSync(text: String): Boolean {
        val ok = Lan.pair(this, text)
        if (!ok) { say("That is not a Drift code"); return false }
        Thread { val done = Lan.sync(this); say(if (done) "Laptop connected" else "Code saved, but the laptop did not answer. Is it on the same Wi-Fi?"); show() }.start()
        return true
    }

    private fun say(text: String) = runOnUiThread { Toast.makeText(this, text, Toast.LENGTH_LONG).show() }

    override fun onDestroy() { web.destroy(); super.onDestroy() }

    private fun needs() = JSONArray().apply {
        fun add(id: String, title: String, text: String, button: String) { put(JSONObject().put("id", id).put("title", title).put("text", text).put("button", button)) }
        if (!Usage.allowed(this@MainActivity)) add("usage", "Allow usage access", "Find Drift in the list and switch it on. Without it, nothing can be counted.", "Open settings")
        else if (!Usage.callsAllowed(this@MainActivity)) add("calls", "Count your calls", "Drift reads the length of calls. Phone numbers stay on this phone.", "Allow")
        else if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != 0) add("notify", "Get warnings", "Drift tells you when a distracting app has been open for too long.", "Allow")
        else if (!getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)) add("battery", "Let Drift work in the background", "It wakes for a moment every five minutes, only while you use the phone.", "Allow")
    }

    inner class Bridge {
        @JavascriptInterface fun data(): String {
            val phone = Usage.read(this@MainActivity, "phone.json")
            return """{"host":"phone","laptop":${Usage.laptop(this@MainActivity)},"phone":$phone,"paired":${Lan.paired(this@MainActivity)},"needs":${needs()}}"""
        }

        @JavascriptInterface fun share(text: String) = runOnUiThread {
            startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), "Send to an AI app"))
        }

        @JavascriptInterface fun pair(code: String): Boolean = pairAndSync(code)

        @JavascriptInterface fun scan() = runOnUiThread {
            val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
            GmsBarcodeScanning.getClient(this@MainActivity, options).startScan()
                .addOnSuccessListener { it.rawValue?.let(::pairAndSync) }
                .addOnFailureListener { say("The scanner could not open. Type the code instead.") }
        }

        @JavascriptInterface fun fix(id: String) = runOnUiThread {
            val own = Uri.parse("package:$packageName")
            when (id) {
                "usage" -> runCatching { startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, own)) }.onFailure { startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)) }
                "calls" -> requestPermissions(arrayOf(Manifest.permission.READ_CALL_LOG), 1)
                "notify" -> requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2)
                "battery" -> @SuppressLint("BatteryLife") startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, own))
            }
        }
    }
}
