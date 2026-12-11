package com.z906.remote

import android.net.Network
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Snapshot of the speakers, as returned by GET /api/state. */
data class Z906State(
    val power: Boolean,
    val console: Boolean,
    val remote: Boolean,
    val standbyPending: Boolean,
    val ampOk: Boolean,
    val valid: Boolean,
    val volume: Int,
    val sub: Int,
    val center: Int,
    val rear: Int,
    val input: Int,
    val mute: Boolean,
    val effect: Int,
    val decode: String,
    val temps: List<Int>,
    val autoOff: Int,
    val relay: Boolean,
    val relayInput: Int,
    val standbyLed: Boolean,
    val rssi: Int,
    val id: String,
    val name: String,
    val version: String,
) {
    companion object {
        fun fromJson(j: JSONObject): Z906State {
            val t = j.optJSONArray("temps")
            val temps = if (t == null) emptyList() else (0 until t.length()).map { t.optInt(it, -1) }
            return Z906State(
                power = j.optBoolean("power"),
                console = j.optBoolean("console"),
                remote = j.optBoolean("remote"),
                standbyPending = j.optBoolean("standbyPending"),
                ampOk = j.optBoolean("amp"),
                valid = j.optBoolean("valid"),
                volume = j.optInt("volume"),
                sub = j.optInt("sub"),
                center = j.optInt("center"),
                rear = j.optInt("rear"),
                input = j.optInt("input", 1),
                mute = j.optBoolean("mute"),
                effect = j.optInt("effect"),
                decode = j.optString("decode", "unknown"),
                temps = temps,
                autoOff = j.optInt("autoOff"),
                relay = j.optBoolean("relay"),
                relayInput = j.optInt("relayInput"),
                standbyLed = j.optBoolean("standbyLed", true),
                rssi = j.optInt("rssi"),
                id = j.optString("id", ""),
                name = j.optString("name", "z906"),
                version = j.optString("version", "?"),
            )
        }
    }
}

/** GET /api/info: identity and Wi-Fi details. */
data class Z906Info(
    val id: String,
    val name: String,
    val version: String,
    val ssid: String,
    val connected: Boolean,
    val ip: String,
    val rssi: Int,
    val setupNetwork: Boolean,
) {
    companion object {
        fun fromJson(j: JSONObject) = Z906Info(
            id = j.optString("id"),
            name = j.optString("name", "z906"),
            version = j.optString("version", "?"),
            ssid = j.optString("ssid"),
            connected = j.optBoolean("connected"),
            ip = j.optString("ip"),
            rssi = j.optInt("rssi"),
            setupNetwork = j.optBoolean("setupNetwork"),
        )
    }
}

data class WifiNetwork(val ssid: String, val rssi: Int, val secure: Boolean)

/** GET /api/provision/status */
data class ProvisionStatus(val state: String, val reason: String, val ip: String, val id: String)

class ApiException(message: String, val code: Int = 0) : IOException(message)

/**
 * Blocking HTTP client for the bridge. Call from a background thread.
 * [network] routes the requests over a specific network (the setup Wi-Fi).
 */
class Z906Api(
    private val host: String,
    private val network: Network? = null,
) {
    // ---- Speakers
    fun state() = Z906State.fromJson(get("/api/state"))
    fun power(on: Boolean) = Z906State.fromJson(get("/api/power", "on" to if (on) "1" else "0"))
    fun togglePower() = Z906State.fromJson(get("/api/power", "on" to "toggle"))
    fun volume(value: Int) = Z906State.fromJson(get("/api/volume", "value" to value.toString()))
    fun volumeStep(delta: Int) = Z906State.fromJson(get("/api/volume", "delta" to delta.toString()))
    fun level(channel: String, value: Int) =
        Z906State.fromJson(get("/api/level", "ch" to channel, "value" to value.toString()))
    fun mute(on: Boolean) = Z906State.fromJson(get("/api/mute", "on" to if (on) "1" else "0"))
    fun input(value: Int) = Z906State.fromJson(get("/api/input", "value" to value.toString()))
    fun effect(value: String) = Z906State.fromJson(get("/api/effect", "value" to value))
    fun readTemperature() = Z906State.fromJson(get("/api/temp"))
    fun setAutoOff(minutes: Int) = Z906State.fromJson(post("/api/config", "autoOff" to minutes.toString()))
    fun setStandbyLed(on: Boolean) = Z906State.fromJson(post("/api/config", "standbyLed" to if (on) "1" else "0"))
    fun setRelayInput(input: Int) = Z906State.fromJson(post("/api/config", "relayInput" to input.toString()))
    fun setName(name: String) = Z906State.fromJson(post("/api/config", "name" to name))

    // ---- Device / Wi-Fi
    fun info() = Z906Info.fromJson(get("/api/info"))

    /** Returns null while the bridge is still scanning. */
    fun scan(refresh: Boolean = false): List<WifiNetwork>? {
        val j = if (refresh) get("/api/wifi/scan", "refresh" to "1") else get("/api/wifi/scan")
        if (j.optBoolean("scanning")) return null
        val arr = j.optJSONArray("networks") ?: return emptyList()
        return (0 until arr.length()).map {
            val n = arr.getJSONObject(it)
            WifiNetwork(n.optString("ssid"), n.optInt("rssi"), n.optBoolean("secure"))
        }
    }

    fun provision(ssid: String, pass: String, name: String? = null) {
        val params = mutableListOf("ssid" to ssid, "pass" to pass)
        if (name != null) params += "name" to name
        post("/api/provision", *params.toTypedArray())
    }

    fun provisionStatus(): ProvisionStatus {
        val j = get("/api/provision/status")
        return ProvisionStatus(j.optString("state"), j.optString("reason"), j.optString("ip"), j.optString("id"))
    }

    fun openSetupNetwork() { post("/api/wifi/setup") }
    fun factoryReset() { post("/api/factory-reset") }

    // ---- HTTP
    private fun get(path: String, vararg params: Pair<String, String>) = request(path, params, post = false)
    private fun post(path: String, vararg params: Pair<String, String>) = request(path, params, post = true)

    private fun request(path: String, params: Array<out Pair<String, String>>, post: Boolean): JSONObject {
        val query = params.joinToString("&") { (k, v) ->
            URLEncoder.encode(k, "UTF-8") + "=" + URLEncoder.encode(v, "UTF-8")
        }
        val base = if (host.startsWith("http")) host.trimEnd('/') else "http://${host.trimEnd('/')}"
        val url = URL(base + path + if (query.isEmpty() || post) "" else "?$query")
        val conn = (network?.openConnection(url) ?: url.openConnection()) as HttpURLConnection
        try {
            conn.connectTimeout = 3500
            conn.readTimeout = 5000
            conn.useCaches = false
            conn.requestMethod = if (post) "POST" else "GET"
            if (post) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
                conn.outputStream.use { it.write(query.toByteArray()) }
            }
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)
                ?.bufferedReader()?.use { it.readText() } ?: ""
            if (code in 200..299) return JSONObject(body)
            val msg = try { JSONObject(body).optString("error") } catch (e: Exception) { "" }
            throw ApiException(msg.ifEmpty { "The bridge answered HTTP $code" }, code)
        } finally {
            conn.disconnect()
        }
    }

    companion object {
        const val SETUP_HOST = "192.168.4.1"
        const val SETUP_SSID_PREFIX = "Z906-Setup"
        const val SETUP_PASSWORD = "z906setup"
    }
}
