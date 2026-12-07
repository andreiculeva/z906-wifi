package com.z906.remote

import android.content.Context
import java.security.SecureRandom

/** The bridge this phone controls (address, API key, identity). */
class DeviceStore(context: Context) {
    private val p = context.getSharedPreferences("z906", Context.MODE_PRIVATE)

    var host: String
        get() = p.getString("host", "") ?: ""
        set(v) = p.edit().putString("host", v.trim()).apply()

    var key: String
        get() = p.getString("key", "") ?: ""
        set(v) = p.edit().putString("key", v.trim()).apply()

    var id: String
        get() = p.getString("id", "") ?: ""
        set(v) = p.edit().putString("id", v).apply()

    var name: String
        get() = p.getString("name", "Z906") ?: "Z906"
        set(v) = p.edit().putString("name", v).apply()

    /**
     * Key most recently sent to a bridge during setup. Kept separately so a
     * setup whose last step (finding the bridge) fails doesn't lose it.
     */
    var pendingKey: String
        get() = p.getString("pendingKey", "") ?: ""
        set(v) = p.edit().putString("pendingKey", v).apply()

    val configured: Boolean get() = host.isNotEmpty()

    fun api(): Z906Api = Z906Api(host, key)

    fun clear() = p.edit().clear().apply()

    companion object {
        /** Random API key created during setup, so the bridge is protected by default. */
        fun newKey(): String {
            val chars = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            val r = SecureRandom()
            return (1..20).map { chars[r.nextInt(chars.length)] }.joinToString("")
        }
    }
}
