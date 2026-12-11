package com.z906.remote

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetAddress
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import org.json.JSONObject

/**
 * Finds bridges on the local network. First with mDNS / DNS-SD (service
 * _z906._tcp); if that finds nothing within [SCAN_AFTER_MS], it also asks every
 * address of the phone's /24 subnet for /api/info. The scan covers routers
 * that don't pass mDNS between their 2.4 GHz and 5 GHz networks.
 * If [wantId] is set, only that bridge is accepted. Results arrive on the main thread.
 */
class Discovery(context: Context) {
    data class Found(val host: String, val id: String)

    companion object {
        const val SCAN_AFTER_MS = 3000L
        // The ESP32 answers on 80; the mini PC controller on 80, 8081 or 8080.
        val PORTS = intArrayOf(80, 8081, 8080)
    }

    private val nsd = context.getSystemService(Context.NSD_SERVICE) as NsdManager
    private val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    private var scanStop: StopFlag? = null
    private val main = Handler(Looper.getMainLooper())
    private val resolveQueue = ArrayDeque<NsdServiceInfo>()
    private var resolving = false
    private var done = true
    private var listener: NsdManager.DiscoveryListener? = null
    private var callback: ((Found?) -> Unit)? = null
    private var wantId: String? = null

    val running: Boolean get() = !done

    fun find(wantId: String?, timeoutMs: Long = 15000, onResult: (Found?) -> Unit) {
        stop()
        this.wantId = wantId?.uppercase()
        callback = onResult
        done = false
        resolveQueue.clear()
        resolving = false
        val l = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(serviceType: String) {}
            override fun onDiscoveryStopped(serviceType: String) {}
            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {
                main.post { finish(null) }
            }
            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {}
            override fun onServiceLost(info: NsdServiceInfo) {}
            override fun onServiceFound(info: NsdServiceInfo) {
                main.post {
                    if (done) return@post
                    // The instance name is "Z906 <id>": skip others early.
                    val want = this@Discovery.wantId
                    if (want != null && !info.serviceName.uppercase().contains(want)) return@post
                    resolveQueue.addLast(info)
                    resolveNext()
                }
            }
        }
        listener = l
        try {
            nsd.discoverServices("_z906._tcp", NsdManager.PROTOCOL_DNS_SD, l)
        } catch (e: Exception) {
            finish(null)
            return
        }
        main.postDelayed({ if (!done) startScan() }, SCAN_AFTER_MS)
        main.postDelayed({ if (!done) finish(null) }, timeoutMs)
    }

    // ---- Fallback: probe every address of the phone's subnet ----------------

    private fun startScan() {
        val prefix = subnetPrefix() ?: return
        val stop = StopFlag()
        scanStop = stop
        val want = wantId
        Thread {
            val pool = Executors.newFixedThreadPool(48)
            for (i in 1..254) {
                pool.execute {
                    if (stop.get()) return@execute
                    val ip = "$prefix$i"
                    for (port in PORTS) {
                        if (stop.get()) return@execute
                        val host = if (port == 80) ip else "$ip:$port"
                        val id = probe(host) ?: continue
                        if (id.isNotEmpty() && (want == null || want == id)) {
                            if (stop.compareAndSet(false, true)) main.post { finish(Found(host, id)) }
                            return@execute
                        }
                    }
                }
            }
            pool.shutdown()
            pool.awaitTermination(45, TimeUnit.SECONDS)
        }.start()
    }

    /** "192.168.1." for the phone's current Wi-Fi network, or null. */
    private fun subnetPrefix(): String? {
        @Suppress("DEPRECATION")
        val networks = cm.allNetworks
        for (n in networks) {
            val caps = cm.getNetworkCapabilities(n) ?: continue
            if (!caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) continue
            if (!caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)) continue
            val lp = cm.getLinkProperties(n) ?: continue
            val v4 = lp.linkAddresses.map { it.address }.firstOrNull { it is Inet4Address } ?: continue
            val b = v4.address
            return "${b[0].toInt() and 255}.${b[1].toInt() and 255}.${b[2].toInt() and 255}."
        }
        return null
    }

    /** Returns the bridge id if a Z906 bridge answers at [host] ("ip" or "ip:port"). */
    private fun probe(host: String): String? = try {
        val conn = URL("http://$host/api/info").openConnection() as HttpURLConnection
        try {
            conn.connectTimeout = 700
            conn.readTimeout = 1500
            if (conn.responseCode != 200) null else {
                val j = JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
                if (j.has("setupSsid") && j.has("id")) j.optString("id").uppercase() else null
            }
        } finally {
            conn.disconnect()
        }
    } catch (_: Exception) {
        null
    }

    fun stop() {
        scanStop?.set(true)
        val l = listener ?: return
        listener = null
        try { nsd.stopServiceDiscovery(l) } catch (_: Exception) {}
    }

    private fun resolveNext() {
        if (resolving || done) return
        val info = resolveQueue.removeFirstOrNull() ?: return
        resolving = true
        @Suppress("DEPRECATION")
        nsd.resolveService(info, object : NsdManager.ResolveListener {
            override fun onResolveFailed(i: NsdServiceInfo, errorCode: Int) {
                main.post { resolving = false; resolveNext() }
            }
            override fun onServiceResolved(i: NsdServiceInfo) {
                main.post {
                    resolving = false
                    if (done) return@post
                    val id = i.attributes["id"]?.let { String(it) }?.uppercase()
                        ?: i.serviceName.substringAfterLast(' ').uppercase()
                    val addr = pickAddress(i)
                    val want = wantId
                    if (addr != null && (want == null || want == id)) {
                        val host = if (i.port == 80 || i.port == 0) addr else "$addr:${i.port}"
                        finish(Found(host, id))
                    } else {
                        resolveNext()
                    }
                }
            }
        })
    }

    private fun pickAddress(i: NsdServiceInfo): String? {
        val addrs: List<InetAddress> = if (Build.VERSION.SDK_INT >= 34) {
            i.hostAddresses
        } else {
            @Suppress("DEPRECATION")
            listOfNotNull(i.host)
        }
        val v4 = addrs.firstOrNull { it is Inet4Address } ?: return null
        return v4.hostAddress
    }

    private fun finish(result: Found?) {
        if (done) return
        done = true
        stop()
        val cb = callback
        callback = null
        cb?.invoke(result)
    }
}

/** Thread-safe stop flag shared by the scan workers. */
private class StopFlag {
    private var value = false
    @Synchronized fun get() = value
    @Synchronized fun set(v: Boolean) { value = v }
    @Synchronized fun compareAndSet(expect: Boolean, update: Boolean): Boolean {
        if (value != expect) return false
        value = update
        return true
    }
}
