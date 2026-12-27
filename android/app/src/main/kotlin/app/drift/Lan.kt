package app.drift

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.nio.ByteBuffer
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.zip.GZIPInputStream
import java.util.zip.GZIPOutputStream
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Talks to the laptop over Wi-Fi. laptop/drift/pair.py is the other side and describes the message format. */
object Lan {
    private const val PORT = 8378
    private const val LIMIT = 8 shl 20
    private fun prefs(c: Context) = c.getSharedPreferences("lan", 0)
    fun paired(c: Context) = prefs(c).contains("code")

    /** Takes "DRIFT:code:addresses" from the QR code, or a typed code. */
    fun pair(c: Context, text: String): Boolean {
        val parts = text.trim().split(":")
        val code = (if (parts[0] == "DRIFT") parts.getOrNull(1).orEmpty() else text).uppercase().filter { !it.isWhitespace() }
        if (!Regex("[A-Z2-7]{26}").matches(code)) return false
        prefs(c).edit().putString("code", code).putString("hosts", if (parts[0] == "DRIFT") parts.getOrNull(2).orEmpty() else "").apply()
        return true
    }

    private fun mac(key: ByteArray, vararg parts: ByteArray): ByteArray = Mac.getInstance("HmacSHA256").run {
        init(SecretKeySpec(key, "HmacSHA256")); parts.forEach { update(it) }; doFinal()
    }

    private fun stream(key: ByteArray, way: ByteArray, nonce: ByteArray, data: ByteArray): ByteArray {
        val out = data.copyOf()
        val m = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")) }
        for (block in 0..(data.size - 1) / 32) {
            if (data.isEmpty()) break
            m.update(way); m.update(nonce)
            val pad = m.doFinal(ByteBuffer.allocate(8).putLong(block.toLong()).array())
            for (i in block * 32 until minOf(data.size, block * 32 + 32)) out[i] = (out[i].toInt() xor pad[i - block * 32].toInt()).toByte()
        }
        return out
    }

    private fun seal(code: String, way: String, data: ByteArray): ByteArray {
        val k = code.toByteArray(); val w = way.toByteArray()
        val nonce = ByteArray(16).also { SecureRandom().nextBytes(it) }
        val body = stream(mac(k, "enc".toByteArray()), w, nonce, data)
        return nonce + body + mac(mac(k, "mac".toByteArray()), w, nonce, body)
    }

    private fun unseal(code: String, way: String, msg: ByteArray, about: ByteArray): ByteArray {
        require(msg.size >= 48)
        val k = code.toByteArray(); val w = way.toByteArray()
        val nonce = msg.copyOfRange(0, 16); val body = msg.copyOfRange(16, msg.size - 32)
        require(MessageDigest.isEqual(msg.copyOfRange(msg.size - 32, msg.size), mac(mac(k, "mac".toByteArray()), w, about, nonce, body))) { "wrong code" }
        return stream(mac(k, "enc".toByteArray()), w, nonce, body)
    }

    fun ident(code: String) = mac(code.toByteArray(), "id".toByteArray()).take(8).joinToString("") { "%02x".format(it) }

    /** Asks the network who has this code. Addresses change, so this is done each time the last one fails. */
    private fun find(code: String): List<String> = runCatching {
        DatagramSocket().use { s ->
            s.broadcast = true; s.soTimeout = 1500
            val ask = "DRIFT? ${ident(code)}".toByteArray()
            val all = NetworkInterface.getNetworkInterfaces().asSequence().filter { it.isUp && !it.isLoopback }.flatMap { it.interfaceAddresses }.mapNotNull { it.broadcast }.toList()
            for (to in all + InetAddress.getByName("255.255.255.255")) runCatching { s.send(DatagramPacket(ask, ask.size, to, PORT)) }
            val p = DatagramPacket(ByteArray(64), 64)
            s.receive(p)
            if (String(p.data, 0, p.length) == "DRIFT! ${ident(code)}") listOf(p.address.hostAddress!!) else emptyList()
        }
    }.getOrDefault(emptyList())

    private fun swap(host: String, code: String, mine: ByteArray): ByteArray = Socket().use { s ->
        s.connect(InetSocketAddress(host, PORT), 1500); s.soTimeout = 10_000
        val msg = seal(code, "phone", mine)
        DataOutputStream(s.getOutputStream()).run { write(ByteBuffer.allocate(4).putInt(msg.size).array() + msg); flush() }
        val input = DataInputStream(s.getInputStream())
        val n = input.readInt()
        require(n in 48..LIMIT)
        unseal(code, "laptop", ByteArray(n).also { input.readFully(it) }, msg.copyOfRange(0, 16))
    }

    /** Sends phone.json and saves the laptop's file. Returns true if it worked. Not on mobile data. */
    fun sync(c: Context): Boolean {
        val code = prefs(c).getString("code", null) ?: return false
        val net = c.getSystemService(ConnectivityManager::class.java)
        val caps = net.getNetworkCapabilities(net.activeNetwork)
        val hotspot = caps == null || caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)      // the laptop may be using this phone's hotspot
        val mine = Usage.read(c, "phone.json") ?: return false
        val zipped = ByteArrayOutputStream().also { o -> GZIPOutputStream(o).use { it.write(mine.toByteArray()) } }.toByteArray()
        val known = if (hotspot) emptyList() else listOf(prefs(c).getString("last", "")!!) + prefs(c).getString("hosts", "")!!.split(",")
        for (host in known.filter(String::isNotEmpty).distinct().asSequence() + sequence { yieldAll(find(code)) }) {
            val text = runCatching { GZIPInputStream(ByteArrayInputStream(swap(host, code, zipped))).bufferedReader().readText() }.getOrNull() ?: continue
            if (runCatching { JSONObject(text).getInt("v") }.getOrNull() != 1) continue
            Usage.write(c, "laptop.json", text)
            prefs(c).edit().putString("last", host).apply()
            return true
        }
        return false
    }
}
