package com.z906.remote

import android.content.Context

/** The bridge this phone controls (address and identity). */
class DeviceStore(context: Context) {
    private val p = context.getSharedPreferences("z906", Context.MODE_PRIVATE)

    var host: String
        get() = p.getString("host", "") ?: ""
        set(v) = p.edit().putString("host", v.trim()).apply()

    var id: String
        get() = p.getString("id", "") ?: ""
        set(v) = p.edit().putString("id", v).apply()

    var name: String
        get() = p.getString("name", "Z906") ?: "Z906"
        set(v) = p.edit().putString("name", v).apply()

    val configured: Boolean get() = host.isNotEmpty()

    fun api(): Z906Api = Z906Api(host)

    fun clear() = p.edit().clear().apply()

}
