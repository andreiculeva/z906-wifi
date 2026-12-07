package com.z906.remote

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.net.Inet4Address
import java.net.InetAddress

/**
 * Finds bridges on the local network with mDNS / DNS-SD (service _z906._tcp).
 * If [wantId] is set, only that bridge is accepted. Results arrive on the main thread.
 */
class Discovery(context: Context) {
    data class Found(val host: String, val id: String)

    private val nsd = context.getSystemService(Context.NSD_SERVICE) as NsdManager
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
        main.postDelayed({ if (!done) finish(null) }, timeoutMs)
    }

    fun stop() {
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
