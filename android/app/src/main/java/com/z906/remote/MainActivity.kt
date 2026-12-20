package com.z906.remote

import android.app.Activity
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.GridLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.Executors

class MainActivity : Activity() {

    private lateinit var ui: Ui
    private lateinit var store: DeviceStore
    private lateinit var discovery: Discovery
    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private var state: Z906State? = null
    private var polling = false
    private var lastTouchMs = 0L
    private var inFlight = false
    private var failures = 0
    private var lastRediscoveryMs = 0L

    // Views
    private lateinit var titleText: TextView
    private lateinit var statusText: TextView
    private lateinit var offlineCard: LinearLayout
    private lateinit var offlineText: TextView
    private lateinit var controls: LinearLayout
    private lateinit var powerButton: Button
    private lateinit var volumeLabel: TextView
    private lateinit var volumeBar: SeekBar
    private lateinit var muteButton: Button
    private val inputButtons = mutableListOf<Button>()
    private val effectButtons = mutableListOf<Button>()
    private val levelBars = mutableMapOf<String, SeekBar>()
    private val levelLabels = mutableMapOf<String, TextView>()
    private lateinit var infoText: TextView

    private val inputNames = listOf("5.1 3.5mm", "RCA", "Optical 1", "Optical 2", "Coax", "AUX")
    private val effects = listOf("3d" to "3D", "21" to "2.1", "41" to "4.1", "none" to "Off")

    private val pollRunnable = object : Runnable {
        override fun run() {
            if (!polling) return
            refresh()
            main.postDelayed(this, 1500)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ui = Ui(this)
        store = DeviceStore(this)
        discovery = Discovery(this)
        window.statusBarColor = Ui.BG
        window.navigationBarColor = Ui.BG
        if (!store.configured) {
            startActivity(Intent(this, SetupActivity::class.java))
            finish()
            return
        }
        setContentView(buildUi())
    }

    override fun onResume() {
        super.onResume()
        if (!store.configured) {
            startActivity(Intent(this, SetupActivity::class.java))
            finish()
            return
        }
        titleText.text = state?.name?.let { prettyName(it) } ?: "Z906"
        failures = 0
        polling = true
        main.post(pollRunnable)
    }

    override fun onPause() {
        super.onPause()
        polling = false
        main.removeCallbacks(pollRunnable)
        discovery.stop()
    }

    override fun onDestroy() {
        super.onDestroy()
        io.shutdownNow()
    }

    private fun prettyName(n: String) = if (n == "z906") "Logitech Z906" else n

    // ---------------------------------------------------------------- network

    private fun refresh() {
        if (inFlight) return
        send(quiet = true) { it.state() }
    }

    /** Runs an API call off the main thread and renders the returned state. */
    private fun send(quiet: Boolean = false, call: (Z906Api) -> Z906State) {
        val api = store.api()
        inFlight = true
        io.execute {
            try {
                val s = call(api)
                main.post {
                    inFlight = false
                    failures = 0
                    state = s
                    render(s)
                }
            } catch (e: Exception) {
                main.post {
                    inFlight = false
                    failures++
                    onError(e, quiet)
                }
            }
        }
    }

    private fun touched() {
        lastTouchMs = System.currentTimeMillis()
    }

    private fun onError(e: Exception, quiet: Boolean) {
        if (!quiet) Toast.makeText(this, "Couldn't reach the Z906", Toast.LENGTH_SHORT).show()
        if (failures < 2) return
        showOffline("Can't reach the Z906 at ${store.host}.\nLooking for it on your network…")
        // The bridge may have a new IP address: look for it by its id.
        val now = System.currentTimeMillis()
        if (!discovery.running && now - lastRediscoveryMs > 20_000) {
            lastRediscoveryMs = now
            discovery.find(store.id.ifEmpty { null }, 10_000) { f ->
                if (f != null && f.host != store.host) {
                    store.host = f.host
                    failures = 0
                    Toast.makeText(this, "Found the Z906 at ${f.host}", Toast.LENGTH_SHORT).show()
                    refresh()
                } else if (f == null) {
                    showOffline("Can't reach the Z906.\n\n• Is this phone on the same Wi-Fi as the bridge?\n" +
                        "• Is the bridge powered? Its light blinks purple if it lost its Wi-Fi network.")
                }
            }
        }
    }

    private fun showOffline(message: String) {
        offlineText.text = message
        offlineCard.visibility = View.VISIBLE
        controls.alpha = 0.4f
        statusText.text = "Offline"
        statusText.setTextColor(Ui.ERROR)
    }

    // ---------------------------------------------------------------- render

    private fun render(s: Z906State) {
        offlineCard.visibility = View.GONE
        controls.alpha = 1f
        if (s.id.isNotEmpty() && store.id.isEmpty()) store.id = s.id
        titleText.text = prettyName(s.name)
        statusText.setTextColor(Ui.MUTED)
        statusText.text = buildString {
            append(if (s.ampOk) "Connected" else "Bridge online · amplifier not answering")
            append(" · console ").append(if (s.console) "on" else "standby")
            if (s.standbyPending) append(" · console going to standby")
        }

        powerButton.text = if (s.power) "On  ·  tap to switch off" else "Off  ·  tap to switch on"
        powerButton.background = ui.rounded(if (s.power) Ui.GREEN else Ui.BUTTON, 16)

        setControlsEnabled(s.power)

        val userBusy = System.currentTimeMillis() - lastTouchMs < 3000
        volumeLabel.text = "Volume  ${s.volume}"
        if (!userBusy) volumeBar.progress = s.volume
        muteButton.text = if (s.mute) "Unmute" else "Mute"
        select(muteButton, s.mute)

        inputButtons.forEachIndexed { i, b -> select(b, s.input == i + 1) }
        effectButtons.forEachIndexed { i, b -> select(b, s.effect == i) }

        val levels = mapOf("sub" to s.sub, "center" to s.center, "rear" to s.rear)
        val names = mapOf("sub" to "Subwoofer", "center" to "Center", "rear" to "Rear")
        for ((ch, v) in levels) {
            levelLabels[ch]?.text = "${names[ch]}  $v"
            if (!userBusy) levelBars[ch]?.progress = v
        }

        val temps = s.temps.filter { it >= 0 }
        infoText.text = buildString {
            append("Signal: ").append(s.decode)
            if (temps.isNotEmpty()) append("\nAmplifier temperature: ").append(temps.joinToString(" / ")).append(" °C")
            append("\nAuto-off after Wi-Fi power on: ")
            append(if (s.autoOff == 0) "never" else "${s.autoOff} min of silence")
        }
    }

    /** Everything except the power button only works while the speakers are on. */
    private fun setControlsEnabled(on: Boolean) {
        val views = listOf<View>(volumeBar, muteButton) + inputButtons + effectButtons + levelBars.values
        for (v in views) {
            v.isEnabled = on
            v.alpha = if (on) 1f else 0.35f
        }
        listOf<View>(volumeLabel).plus(levelLabels.values).forEach { it.alpha = if (on) 1f else 0.35f }
    }

    private fun select(b: Button, on: Boolean) {
        b.background = ui.rounded(if (on) Ui.ACCENT else Ui.BUTTON, 10)
        b.setTextColor(if (on) Color.BLACK else Ui.FG)
    }

    // ---------------------------------------------------------------- UI

    private fun seekBar(onRelease: (Int) -> Unit) = SeekBar(this).apply {
        max = 43
        progressTintList = ColorStateList.valueOf(Ui.ACCENT)
        thumbTintList = ColorStateList.valueOf(Ui.ACCENT)
        setPadding(ui.dp(12), ui.dp(12), ui.dp(12), ui.dp(12))
        setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                if (fromUser) touched()
            }
            override fun onStartTrackingTouch(bar: SeekBar) = touched()
            override fun onStopTrackingTouch(bar: SeekBar) {
                touched()
                onRelease(bar.progress)
            }
        })
    }

    private fun btn(label: String, onClick: () -> Unit) = ui.button(label) { touched(); onClick() }

    private fun grid(columns: Int, items: List<Button>) = GridLayout(this).apply {
        columnCount = columns
        items.forEach { b ->
            addView(b, GridLayout.LayoutParams().apply {
                width = 0
                columnSpec = GridLayout.spec(GridLayout.UNDEFINED, 1f)
                setMargins(ui.dp(3), ui.dp(3), ui.dp(3), ui.dp(3))
            })
        }
    }

    private fun LinearLayout.put(v: View, top: Int = 0) {
        addView(v, ui.matchWidth(top = top))
    }

    private fun buildUi(): View {
        val root = ui.column()

        // Header
        val header = ui.row()
        titleText = ui.text("Z906", 22f, bold = true)
        header.addView(titleText, ui.weight())
        header.addView(ui.button("Settings") {
            startActivity(Intent(this, SettingsActivity::class.java))
        })
        root.put(header)
        statusText = ui.text("Connecting…", 13f, Ui.MUTED).apply { setPadding(0, ui.dp(4), 0, ui.dp(12)) }
        root.put(statusText)

        // Offline banner
        offlineText = ui.text("", 15f)
        offlineCard = ui.card(
            offlineText,
            ui.row().apply {
                setPadding(0, ui.dp(10), 0, 0)
                addView(ui.button("Retry") { failures = 0; lastRediscoveryMs = 0; refresh() }, ui.weight())
                addView(View(this@MainActivity), LinearLayout.LayoutParams(ui.dp(8), 1))
                addView(ui.button("Wi-Fi setup") {
                    startActivity(Intent(this@MainActivity, SetupActivity::class.java))
                }, ui.weight())
            },
        ).apply {
            background = ui.rounded(Color.parseColor("#3A2326"), 16)
            visibility = View.GONE
        }
        root.put(offlineCard)

        controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.put(controls)

        // Power
        powerButton = btn("Power") { send { it.togglePower() } }.apply {
            textSize = 18f
            minHeight = ui.dp(64)
            background = ui.rounded(Ui.BUTTON, 16)
        }
        controls.put(ui.card(powerButton))

        // Volume
        volumeLabel = ui.text("Volume", 16f, bold = true)
        volumeBar = seekBar { v -> send { it.volume(v) } }
        muteButton = btn("Mute") { send { a -> a.mute(!(state?.mute ?: false)) } }
        val volRow = ui.row().apply {
            setPadding(0, ui.dp(8), 0, 0)
            addView(btn("−") { send { it.volumeStep(-1) } })
            addView(volumeBar, ui.weight())
            addView(btn("+") { send { it.volumeStep(1) } })
        }
        val volCard = ui.card(volumeLabel, volRow)
        volCard.addView(muteButton, ui.matchWidth(top = 8))
        controls.put(volCard)

        // Input
        inputNames.forEachIndexed { i, name -> inputButtons += btn(name) { send { it.input(i + 1) } } }
        controls.put(ui.card(ui.text("Input", 16f, bold = true), grid(3, inputButtons)))

        // Effect
        effects.forEach { (value, label) -> effectButtons += btn(label) { send { it.effect(value) } } }
        controls.put(ui.card(ui.text("Effect", 16f, bold = true), grid(4, effectButtons)))

        // Levels
        val levels = ui.card(ui.text("Speaker levels", 16f, bold = true))
        for (ch in listOf("sub", "center", "rear")) {
            val label = ui.text(ch, 14f, Ui.MUTED).apply { setPadding(0, ui.dp(10), 0, 0) }
            val bar = seekBar { v -> send { it.level(ch, v) } }
            levelLabels[ch] = label
            levelBars[ch] = bar
            levels.addView(label)
            levels.addView(bar)
        }
        controls.put(levels)

        // Info
        infoText = ui.text("", 13f, Ui.MUTED)
        val infoCard = ui.card(infoText)
        infoCard.addView(btn("Read temperature") { send { it.readTemperature() } }.apply {
            gravity = Gravity.CENTER
        }, ui.matchWidth(top = 8))
        controls.put(infoCard)

        return ui.scroll(root)
    }
}
