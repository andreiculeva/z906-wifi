package com.z906.remote

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.Executors

class SettingsActivity : Activity() {

    private lateinit var ui: Ui
    private lateinit var store: DeviceStore
    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private lateinit var deviceText: TextView
    private var info: Z906Info? = null
    private var state: Z906State? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ui = Ui(this)
        store = DeviceStore(this)
        window.statusBarColor = Ui.BG
        window.navigationBarColor = Ui.BG
        build()
        load()
    }

    override fun onDestroy() {
        super.onDestroy()
        io.shutdownNow()
    }

    private fun LinearLayout.put(v: View, top: Int = 0) {
        addView(v, ui.matchWidth(top = top))
    }

    private fun section(title: String) = ui.text(title.uppercase(), 13f, Ui.ACCENT, bold = true).apply {
        setPadding(ui.dp(4), ui.dp(16), 0, ui.dp(6))
    }

    private fun build() {
        val c = ui.column()
        val header = ui.row()
        header.addView(ui.text("Settings", 22f, bold = true), ui.weight())
        header.addView(ui.button("Done") { finish() })
        c.put(header)

        // Device
        c.put(section("Bridge"))
        deviceText = ui.text("Loading…", 14f, Ui.MUTED)
        val dev = ui.card(deviceText)
        dev.addView(ui.button("Rename") { rename() }, ui.matchWidth(top = 10))
        c.put(dev)

        // Behaviour
        c.put(section("Power"))
        val autoOff = ui.card(
            ui.text("Auto-off", 16f, bold = true),
            ui.text("After the speakers are switched on over Wi-Fi, switch them off after this many minutes of silence. 0 = never.", 14f, Ui.MUTED),
        )
        val minutes = ui.field("Minutes", number = true)
        val saveRow = ui.row().apply { setPadding(0, ui.dp(10), 0, 0) }
        saveRow.addView(minutes, ui.weight())
        saveRow.addView(View(this), LinearLayout.LayoutParams(ui.dp(8), 1))
        saveRow.addView(ui.button("Save") {
            val m = minutes.text.toString().toIntOrNull()
            if (m == null || m < 0 || m > 1440) toast("Enter 0 to 1440 minutes") else call("Saved") { it.setAutoOff(m) }
        })
        autoOff.addView(saveRow)
        c.put(autoOff)
        minutesField = minutes

        // ESP32 light
        c.put(section("Light"))
        val ledSwitch = android.widget.Switch(this).apply {
            text = "Light on while in standby"
            textSize = 16f
            setTextColor(Ui.FG)
            setOnClickListener { val on = isChecked; call(if (on) "Standby light on" else "Standby light off") { it.setStandbyLed(on) } }
        }
        c.put(ui.card(
            ledSwitch,
            ui.text("Off: the bridge's light is dark while the speakers are off. It still shows green when on, and warnings (red, orange).", 14f, Ui.MUTED),
        ))
        standbySwitch = ledSwitch

        // Bluetooth receiver relay
        c.put(section("Bluetooth receiver"))
        val relayCard = ui.card(
            ui.text("Relay (ESP32 G26)", 16f, bold = true),
            ui.text("Switches the Bluetooth receiver on while the speakers are on and this input is selected.", 14f, Ui.MUTED),
        )
        val relayBtn = ui.button(relayLabel(state?.relayInput ?: 0)) { chooseRelayInput() }
        relayCard.addView(relayBtn, ui.matchWidth(top = 10))
        c.put(relayCard)
        relayButton = relayBtn

        // Network
        c.put(section("Wi-Fi"))
        c.put(ui.card(
            ui.text("Move to another Wi-Fi network", 16f, bold = true),
            ui.text("Use this after changing your router or Wi-Fi password. The bridge keeps working on its current network until the new one is set.", 14f, Ui.MUTED),
            ui.button("Change Wi-Fi network") { changeNetwork() }.also {
                it.layoutParams = ui.matchWidth(top = 10)
            },
        ))
        c.put(ui.button("Find the bridge on this network again") {
            startActivity(Intent(this, SetupActivity::class.java).putExtra(SetupActivity.EXTRA_START, SetupActivity.START_FIND))
            finish()
        }, top = 4)

        // Danger zone
        c.put(section("Reset"))
        c.put(ui.danger("Remove bridge from this phone") {
            confirm("Remove bridge?", "The bridge keeps working. You can add it again with \"It's already on my Wi-Fi\".") {
                store.clear()
                restartApp()
            }
        })
        c.put(ui.danger("Factory reset the bridge") {
            confirm("Factory reset?", "The bridge forgets its Wi-Fi, name and settings, and you'll need to set it up again.") {
                io.execute {
                    try { store.api().factoryReset() } catch (_: Exception) {}
                    main.post {
                        store.clear()
                        restartApp()
                    }
                }
            }
        }, top = 10)

        c.put(ui.text("Z906 Remote ${appVersion()}", 13f, Ui.MUTED).apply {
            setPadding(ui.dp(4), ui.dp(24), 0, 0)
        })
        setContentView(ui.scroll(c))
    }

    private var minutesField: android.widget.EditText? = null
    private var relayButton: android.widget.Button? = null
    private var standbySwitch: android.widget.Switch? = null

    private fun relayLabel(input: Int) = RELAY_CHOICES.getOrElse(input) { RELAY_CHOICES[0] }

    private fun chooseRelayInput() {
        val current = state?.relayInput ?: 0
        AlertDialog.Builder(this)
            .setTitle("Switch the receiver on with")
            .setSingleChoiceItems(RELAY_CHOICES, current) { d, which ->
                d.dismiss()
                relayButton?.text = relayLabel(which)
                call("Saved") { it.setRelayInput(which) }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun load() {
        io.execute {
            val i = try { store.api().info() } catch (_: Exception) { null }
            val s = try { store.api().state() } catch (_: Exception) { null }
            main.post {
                info = i
                state = s
                if (i == null) {
                    deviceText.text = "Can't reach the bridge at ${store.host}."
                } else {
                    deviceText.text = buildString {
                        append("Name: ").append(i.name).append('\n')
                        append("Address: ").append(store.host)
                        if (i.ip.isNotEmpty() && i.ip != store.host) append(" (").append(i.ip).append(')')
                        append('\n')
                        append("Wi-Fi: ").append(i.ssid).append("  ").append(ui.signalBars(i.rssi))
                        append(" (").append(i.rssi).append(" dBm)\n")
                        append("Firmware: ").append(i.version).append("  ·  ID: ").append(i.id)
                    }
                }
                if (s != null && minutesField?.text.isNullOrEmpty()) minutesField?.setText(s.autoOff.toString())
                if (s != null) standbySwitch?.isChecked = s.standbyLed
                if (s != null) relayButton?.text = relayLabel(s.relayInput) + if (s.relayInput > 0) (if (s.relay) "  ·  on" else "  ·  off") else ""
            }
        }
    }

    private fun call(okMessage: String, block: (Z906Api) -> Any) {
        io.execute {
            val err = try { block(store.api()); null } catch (e: Exception) { e.message ?: "Failed" }
            main.post {
                toast(err ?: okMessage)
                load()
            }
        }
    }

    private fun rename() {
        val field = ui.field("Name, e.g. living-room")
        field.setText(info?.name ?: "")
        AlertDialog.Builder(this)
            .setTitle("Rename bridge")
            .setMessage("Letters, digits and dashes. The web page will be at http://<name>.local")
            .setView(LinearLayout(this).apply {
                setPadding(ui.dp(20), ui.dp(8), ui.dp(20), 0)
                addView(field, ui.matchWidth())
            })
            .setPositiveButton("Save") { _, _ ->
                val n = field.text.toString().trim()
                if (n.isNotEmpty()) call("Renamed") { it.setName(n) }
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun changeNetwork() {
        confirm("Change Wi-Fi network?",
            "The bridge will open its setup network (its light blinks purple) for 10 minutes, " +
                "while staying on the current Wi-Fi. Then you'll pick the new network.") {
            io.execute {
                val err = try { store.api().openSetupNetwork(); null } catch (e: Exception) { e.message }
                main.post {
                    if (err != null) {
                        AlertDialog.Builder(this)
                            .setTitle("Bridge not reachable")
                            .setMessage("Hold the bridge's button for 5 seconds until the light turns purple, then continue.")
                            .setPositiveButton("Continue") { _, _ -> startJoin() }
                            .setNegativeButton("Cancel", null)
                            .show()
                    } else {
                        startJoin()
                    }
                }
            }
        }
    }

    private fun startJoin() {
        startActivity(Intent(this, SetupActivity::class.java).putExtra(SetupActivity.EXTRA_START, SetupActivity.START_JOIN))
        finish()
    }

    private fun confirm(title: String, message: String, onYes: () -> Unit) {
        AlertDialog.Builder(this)
            .setTitle(title)
            .setMessage(message)
            .setPositiveButton("Continue") { _, _ -> onYes() }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun restartApp() {
        startActivity(Intent(this, SetupActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        finish()
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_SHORT).show()

    private fun appVersion(): String = try {
        packageManager.getPackageInfo(packageName, 0).versionName ?: ""
    } catch (_: Exception) { "" }

    companion object {
        private val RELAY_CHOICES = arrayOf(
            "Off (never)", "Input 1: 5.1 3.5 mm", "Input 2: RCA", "Input 3: Optical 1",
            "Input 4: Optical 2", "Input 5: Coax", "Input 6: AUX",
        )
    }
}
