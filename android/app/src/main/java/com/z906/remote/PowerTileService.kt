package com.z906.remote

import android.os.Handler
import android.os.Looper
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import java.util.concurrent.Executors

/** Quick Settings tile: one tap switches the speakers on or off. */
class PowerTileService : TileService() {

    private val io = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())

    override fun onStartListening() {
        super.onStartListening()
        io.execute {
            val store = DeviceStore(this)
            val s = if (!store.configured) null else try { store.api().state() } catch (e: Exception) { null }
            main.post { show(s) }
        }
    }

    override fun onClick() {
        super.onClick()
        if (!DeviceStore(this).configured) return
        qsTile?.let {
            it.state = Tile.STATE_ACTIVE
            it.subtitle = "…"
            it.updateTile()
        }
        io.execute {
            val s = try { DeviceStore(this).api().togglePower() } catch (e: Exception) { null }
            main.post { show(s) }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        io.shutdownNow()
    }

    private fun show(s: Z906State?) {
        val tile = qsTile ?: return
        tile.label = "Z906"
        when {
            s == null -> {
                tile.state = Tile.STATE_UNAVAILABLE
                tile.subtitle = if (DeviceStore(this).configured) "Offline" else "Set up in app"
            }
            s.power -> {
                tile.state = Tile.STATE_ACTIVE
                tile.subtitle = "On · vol ${s.volume}"
            }
            else -> {
                tile.state = Tile.STATE_INACTIVE
                tile.subtitle = "Off"
            }
        }
        tile.updateTile()
    }
}
