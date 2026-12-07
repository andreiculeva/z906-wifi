package com.z906.remote

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiNetworkSpecifier
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PatternMatcher
import android.provider.Settings
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/**
 * First-run / re-setup wizard:
 * join the bridge's "Z906-Setup-XXXX" network -> pick home Wi-Fi from the
 * networks the bridge can see -> password -> bridge joins -> find it on the
 * home network -> done.
 */
class SetupActivity : Activity() {

    companion object {
        const val EXTRA_START = "start"
        const val START_JOIN = "join"  // skip the intro (bridge already in setup mode)
        const val START_FIND = "find"  // look for an already configured bridge
    }

    private lateinit var ui: Ui
    private lateinit var store: DeviceStore
    private lateinit var cm: ConnectivityManager
    private val main = Handler(Looper.getMainLooper())
    private lateinit var io: ExecutorService
    private lateinit var discovery: Discovery

    private var setupNetwork: Network? = null
    private var netCallback: ConnectivityManager.NetworkCallback? = null
    private var step = ""
    private var deviceId = ""
    private var networks: List<WifiNetwork> = emptyList()
    private var targetSsid = ""
    private var newKey = ""
    private var resultIp = ""
    private var checkWifiSettingsOnResume = false
    private var generation = 0  // invalidates background loops of earlier screens

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ui = Ui(this)
        store = DeviceStore(this)
        cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        io = Executors.newCachedThreadPool()
        discovery = Discovery(this)
        window.statusBarColor = Ui.BG
        window.navigationBarColor = Ui.BG
        when (intent.getStringExtra(EXTRA_START)) {
            START_JOIN -> joinSetupNetwork()
            START_FIND -> showFind()
            else -> showIntro()
        }
    }

    override fun onResume() {
        super.onResume()
        if (checkWifiSettingsOnResume) {
            checkWifiSettingsOnResume = false
            findSetupNetworkManually()
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        generation++
        releaseSetupNetwork()
        discovery.stop()
        io.shutdownNow()
    }

    // ------------------------------------------------------------------ screens

    private fun screen(name: String, build: (LinearLayout) -> Unit) {
        step = name
        generation++
        val col = ui.column(padTop = 32)
        build(col)
        setContentView(ui.scroll(col))
    }

    private fun LinearLayout.put(v: View, top: Int = 0) {
        addView(v, ui.matchWidth(top = top))
    }

    private fun waiting(title: String, detail: String, cancel: Boolean = true) = screen("wait:$title") { c ->
        c.gravity = Gravity.CENTER_HORIZONTAL
        c.put(ui.title(title))
        c.put(ui.text(detail, 15f, Ui.MUTED))
        c.addView(ui.spinner(), LinearLayout.LayoutParams(ui.dp(56), ui.dp(56)).apply {
            topMargin = ui.dp(32)
            gravity = Gravity.CENTER_HORIZONTAL
        })
        if (cancel) c.put(ui.button("Cancel") { showIntro() }, top = 40)
    }

    private fun showIntro() {
        releaseSetupNetwork()
        screen("intro") { c ->
            c.put(ui.title("Set up your Z906"))
            c.put(ui.text("Connect the Z906 bridge to your home Wi-Fi in a few steps.", 16f, Ui.MUTED))
            c.put(ui.card(
                ui.text("1.  Plug in the bridge's USB power.", 16f),
                ui.text("2.  Wait for its light to blink purple.", 16f).apply { setPadding(0, ui.dp(10), 0, 0) },
                ui.text("Light not purple? If the bridge is already on another Wi-Fi network, hold its button for 5 seconds.", 14f, Ui.MUTED)
                    .apply { setPadding(0, ui.dp(12), 0, 0) },
            ), top = 20)
            c.put(ui.primary("Start") { joinSetupNetwork() }, top = 8)
            c.put(ui.button("It's already on my Wi-Fi") { showFind() }, top = 10)
            if (store.configured) c.put(ui.button("Back to controls") { openControls() }, top = 10)
        }
    }

    // ------------------------------------------------------------------ 1. join setup network

    private fun joinSetupNetwork() {
        releaseSetupNetwork()
        waiting(
            "Connecting to the bridge",
            "Android will ask to connect to \"${Z906Api.SETUP_SSID_PREFIX}-…\". Tap Connect.\n\n" +
                "Keep the phone close to the bridge.",
        )
        val specifier = WifiNetworkSpecifier.Builder()
            .setSsidPattern(PatternMatcher(Z906Api.SETUP_SSID_PREFIX, PatternMatcher.PATTERN_PREFIX))
            .setWpa2Passphrase(Z906Api.SETUP_PASSWORD)
            .build()
        val request = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .setNetworkSpecifier(specifier)
            .build()
        val cb = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                main.post {
                    val first = setupNetwork == null
                    setupNetwork = network
                    if (first && step.startsWith("wait:Connecting to the bridge")) loadDeviceInfo()
                }
            }
            override fun onUnavailable() {
                main.post { if (step.startsWith("wait:Connecting to the bridge")) showJoinFailed() }
            }
            override fun onLost(network: Network) {
                main.post { if (network == setupNetwork) setupNetwork = null }
            }
        }
        netCallback = cb
        try {
            cm.requestNetwork(request, cb, 120_000)
        } catch (e: Exception) {
            netCallback = null
            showJoinFailed()
        }
    }

    private fun releaseSetupNetwork() {
        val cb = netCallback ?: return
        netCallback = null
        setupNetwork = null
        try { cm.unregisterNetworkCallback(cb) } catch (_: Exception) {}
    }

    private fun showJoinFailed() {
        releaseSetupNetwork()
        screen("joinFailed") { c ->
            c.put(ui.title("Couldn't reach the bridge"))
            c.put(ui.card(
                ui.text("• Is the bridge's light blinking purple?\n" +
                    "• If not, hold its button for 5 seconds.\n" +
                    "• Move closer to the bridge.", 15f),
            ), top = 12)
            c.put(ui.primary("Try again") { joinSetupNetwork() }, top = 8)
            c.put(ui.button("Connect in Wi-Fi settings instead") {
                AlertDialog.Builder(this)
                    .setTitle("Connect manually")
                    .setMessage("In Wi-Fi settings, join the network starting with \"${Z906Api.SETUP_SSID_PREFIX}\".\n\n" +
                        "Password: ${Z906Api.SETUP_PASSWORD}\n\n" +
                        "If Android says the network has no internet, choose to stay connected. Then come back to this app.")
                    .setPositiveButton("Open Wi-Fi settings") { _, _ ->
                        checkWifiSettingsOnResume = true
                        startActivity(Intent(Settings.ACTION_WIFI_SETTINGS))
                    }
                    .setNegativeButton("Cancel", null)
                    .show()
            }, top = 10)
            c.put(ui.button("Back") { showIntro() }, top = 10)
        }
    }

    /** After the user joined the setup network in system settings. */
    @Suppress("DEPRECATION")
    private fun findSetupNetworkManually() {
        waiting("Looking for the bridge", "Checking the Wi-Fi network you joined…")
        val gen = generation
        io.execute {
            var found: Network? = null
            for (attempt in 0 until 5) {
                for (n in cm.allNetworks) {
                    val caps = cm.getNetworkCapabilities(n) ?: continue
                    if (!caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) continue
                    try {
                        Z906Api(Z906Api.SETUP_HOST, "", n).info()
                        found = n
                        break
                    } catch (_: Exception) {}
                }
                if (found != null) break
                Thread.sleep(1500)
            }
            main.post {
                if (gen != generation) return@post
                if (found != null) {
                    setupNetwork = found
                    loadDeviceInfo()
                } else {
                    showJoinFailed()
                }
            }
        }
    }

    // ------------------------------------------------------------------ 2. choose network

    private fun setupApi() = Z906Api(Z906Api.SETUP_HOST, "", setupNetwork)

    private fun loadDeviceInfo() {
        waiting("Connected to the bridge", "Reading its details…")
        val gen = generation
        io.execute {
            var info: Z906Info? = null
            for (attempt in 0 until 6) {
                try { info = setupApi().info(); break } catch (_: Exception) { Thread.sleep(1000) }
            }
            main.post {
                if (gen != generation) return@post
                val i = info
                if (i == null) showJoinFailed() else {
                    deviceId = i.id
                    showNetworks(refresh = true)
                }
            }
        }
    }

    private fun showNetworks(refresh: Boolean) {
        lateinit var list: LinearLayout
        screen("networks") { c ->
            c.put(ui.title("Choose your Wi-Fi"))
            c.put(ui.text("Bridge $deviceId found. It works with 2.4 GHz networks only, so 5 GHz-only networks won't appear.", 15f, Ui.MUTED))
            list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            c.put(ui.card(list), top = 16)
            c.put(ui.button("Search again") { showNetworks(refresh = true) }, top = 4)
            c.put(ui.button("Other network (hidden or not listed)…") { showPassword(null, true, null) }, top = 10)
            c.put(ui.button("Cancel") { showIntro() }, top = 10)
        }
        if (!refresh && networks.isNotEmpty()) {
            fillNetworkList(list)
            return
        }
        list.addView(ui.row().apply {
            addView(ui.spinner(), LinearLayout.LayoutParams(ui.dp(28), ui.dp(28)))
            addView(ui.text("  Searching for networks…", 15f, Ui.MUTED))
        })
        val gen = generation
        io.execute {
            var result: List<WifiNetwork>? = null
            var error: String? = null
            for (attempt in 0 until 20) {
                try {
                    result = setupApi().scan(refresh = refresh && attempt == 0)
                    if (result != null) break
                } catch (e: Exception) {
                    error = e.message
                }
                Thread.sleep(1200)
            }
            main.post {
                if (gen != generation) return@post
                val r = result
                if (r == null) {
                    list.removeAllViews()
                    list.addView(ui.text("Couldn't get the network list${error?.let { " ($it)" } ?: ""}.", 15f, Ui.ERROR))
                } else {
                    networks = r
                    fillNetworkList(list)
                }
            }
        }
    }

    private fun fillNetworkList(list: LinearLayout) {
        list.removeAllViews()
        if (networks.isEmpty()) {
            list.addView(ui.text("No 2.4 GHz networks found. Tap \"Search again\" or add it manually.", 15f, Ui.MUTED))
            return
        }
        networks.forEachIndexed { i, n ->
            val row = ui.row().apply {
                setPadding(ui.dp(4), ui.dp(14), ui.dp(4), ui.dp(14))
                isClickable = true
                isFocusable = true
                setOnClickListener { showPassword(n.ssid, n.secure, null) }
                addView(ui.text(n.ssid, 16f), ui.weight())
                addView(ui.text((if (n.secure) "🔒  " else "") + ui.signalBars(n.rssi), 14f, Ui.MUTED))
            }
            if (i > 0) list.addView(View(this).apply { setBackgroundColor(Ui.BUTTON) },
                LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, ui.dp(1)))
            list.addView(row)
        }
    }

    // ------------------------------------------------------------------ 3. password

    private fun showPassword(ssid: String?, secure: Boolean, error: String?) {
        screen("password") { c ->
            c.put(ui.title(if (ssid == null) "Add a network" else ssid))
            var nameField: EditText? = null
            if (ssid == null) {
                nameField = ui.field("Network name (exactly as on the router)")
                c.put(nameField, top = 12)
            }
            val pass = ui.field("Wi-Fi password", password = true)
            if (secure) c.put(pass, top = 12)
            if (secure) c.put(CheckBox(this).apply {
                text = "Show password"
                setTextColor(Ui.MUTED)
                buttonTintList = android.content.res.ColorStateList.valueOf(Ui.ACCENT)
                setOnCheckedChangeListener { _, on ->
                    pass.inputType = InputType.TYPE_CLASS_TEXT or
                        if (on) InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD else InputType.TYPE_TEXT_VARIATION_PASSWORD
                    pass.setSelection(pass.text.length)
                }
            }, top = 4)
            if (!secure) c.put(ui.text("This network is open (no password).", 15f, Ui.MUTED), top = 8)
            if (error != null) c.put(ui.text(error, 15f, Ui.ERROR), top = 8)
            val errText = ui.text("", 14f, Ui.ERROR)
            c.put(errText, top = 4)
            c.put(ui.primary("Connect") {
                val name = ssid ?: nameField?.text?.toString()?.trim().orEmpty()
                val pw = if (secure) pass.text.toString() else ""
                when {
                    name.isEmpty() -> errText.text = "Enter the network name."
                    secure && pw.isEmpty() -> errText.text = "Enter the Wi-Fi password."
                    pw.isNotEmpty() && (pw.length < 8 || pw.length > 63) ->
                        errText.text = "Wi-Fi passwords are 8 to 63 characters."
                    else -> startProvisioning(name, pw, secure)
                }
            }, top = 12)
            c.put(ui.button("Back") { showNetworks(refresh = false) }, top = 10)
            if (secure) pass.requestFocus()
        }
    }

    // ------------------------------------------------------------------ 4. bridge joins

    private fun startProvisioning(ssid: String, pass: String, secure: Boolean) {
        targetSsid = ssid
        resultIp = ""
        newKey = DeviceStore.newKey()
        waiting("Connecting to $ssid", "The bridge is joining your Wi-Fi. This can take up to 30 seconds.", cancel = false)
        val gen = generation
        io.execute {
            // Send the network details.
            var sent = false
            var sendError: String? = null
            for (attempt in 0 until 3) {
                try {
                    setupApi().provision(ssid, pass, newKey)
                    sent = true
                    break
                } catch (e: ApiException) {
                    sendError = e.message
                    if (e.code == 400) break
                } catch (e: Exception) {
                    sendError = e.message
                    Thread.sleep(1000)
                }
            }
            if (!sent) {
                main.post {
                    if (gen != generation) return@post
                    showPassword(ssid, secure, sendError ?: "Lost contact with the bridge.")
                }
                return@execute
            }
            // The bridge stores this key once it joins the network: remember it now.
            store.pendingKey = newKey
            // Follow progress. The bridge's setup network may briefly drop when
            // it changes radio channel to join the router; that's expected.
            val start = System.currentTimeMillis()
            var lastContact = start
            while (System.currentTimeMillis() - start < 45_000) {
                if (gen != generation) return@execute
                Thread.sleep(1000)
                try {
                    val st = setupApi().provisionStatus()
                    lastContact = System.currentTimeMillis()
                    when (st.state) {
                        "success" -> {
                            resultIp = st.ip
                            // Joined: from now on this key is the bridge's key. Save it (and the
                            // address it reported) before trying to find it on the home network.
                            store.key = newKey
                            if (st.id.isNotEmpty()) store.id = st.id
                            if (st.ip.isNotEmpty()) store.host = st.ip
                            main.post { if (gen == generation) findOnHomeNetwork() }
                            return@execute
                        }
                        "failed" -> {
                            main.post { if (gen == generation) showPassword(ssid, secure, st.reason) }
                            return@execute
                        }
                    }
                } catch (_: Exception) {
                    if (System.currentTimeMillis() - lastContact > 12_000) break
                }
            }
            // Lost contact: most likely it joined and moved channel. Look for it.
            main.post { if (gen == generation) findOnHomeNetwork() }
        }
    }

    // ------------------------------------------------------------------ 5. find on home network

    private fun findOnHomeNetwork() {
        releaseSetupNetwork()  // the phone goes back to its usual Wi-Fi
        waiting("Almost done", "Finding the bridge on $targetSsid…\n\nMake sure this phone is connected to $targetSsid.", cancel = false)
        val gen = generation
        var finished = false
        fun success(host: String) {
            if (finished || gen != generation) return
            finished = true
            discovery.stop()
            store.host = host
            store.key = newKey
            store.id = deviceId
            showDone()
        }
        fun giveUp() {
            if (finished || gen != generation) return
            finished = true
            discovery.stop()
            showNotFound()
        }
        // Direct check of the address the bridge reported.
        io.execute {
            Thread.sleep(3000)  // let the phone switch networks
            val deadline = System.currentTimeMillis() + 40_000
            while (System.currentTimeMillis() < deadline && !finished && gen == generation) {
                if (resultIp.isNotEmpty()) {
                    try {
                        val i = Z906Api(resultIp, newKey).info()
                        if (deviceId.isEmpty() || i.id.equals(deviceId, ignoreCase = true)) {
                            main.post { success(resultIp) }
                            return@execute
                        }
                    } catch (_: Exception) {}
                }
                Thread.sleep(2000)
            }
            main.post { giveUp() }
        }
        // ...and mDNS in parallel (also covers "lost contact" cases).
        main.postDelayed({
            if (!finished && gen == generation) {
                discovery.find(deviceId.ifEmpty { null }, 40_000) { f ->
                    if (f != null) {
                        if (deviceId.isEmpty()) deviceId = f.id
                        success(f.host)
                    }
                }
            }
        }, 3000)
    }

    private fun showNotFound() {
        screen("notFound") { c ->
            c.put(ui.title("Can't see the bridge"))
            c.put(ui.text(
                "The bridge was set up for $targetSsid, but this phone can't find it.\n\n" +
                    "• Check that the phone is on $targetSsid, not mobile data or a guest network.\n" +
                    "• If the bridge's light still blinks purple, the Wi-Fi details were not accepted: start over.",
                15f, Ui.MUTED), top = 8)
            c.put(ui.primary("Search again") { findOnHomeNetwork() }, top = 20)
            c.put(ui.button("Enter its IP address") { askAddress(newKey) }, top = 10)
            c.put(ui.button("Start over") { showIntro() }, top = 10)
        }
    }

    private fun showDone() {
        screen("done") { c ->
            c.put(ui.title("All set!"))
            c.put(ui.text("Your Z906 is connected to ${targetSsid.ifEmpty { "your Wi-Fi" }}.", 16f), top = 4)
            c.put(ui.card(
                ui.text("Tip: add the Z906 tile to Quick Settings (pull down twice → edit) for one-tap power.", 14f, Ui.MUTED),
            ), top = 20)
            c.put(ui.primary("Open controls") { openControls() }, top = 8)
        }
    }

    // ------------------------------------------------------------------ already configured bridge

    private fun showFind() {
        waiting("Looking for your Z906", "Searching your Wi-Fi network…")
        val gen = generation
        discovery.find(null, 12_000) { f ->
            if (gen != generation) return@find
            if (f == null) {
                screen("findFailed") { c ->
                    c.put(ui.title("No bridge found"))
                    c.put(ui.text("Make sure the phone and the bridge are on the same Wi-Fi network. " +
                        "If the bridge's light blinks purple, it needs to be set up first.", 15f, Ui.MUTED), top = 8)
                    c.put(ui.primary("Search again") { showFind() }, top = 20)
                    c.put(ui.button("Enter its IP address") { askAddress(store.key) }, top = 10)
                    c.put(ui.button("Set up a new bridge") { showIntro() }, top = 10)
                }
            } else {
                deviceId = f.id
                connectExisting(f.host, store.key)
            }
        }
    }

    private fun askAddress(key: String) {
        val field = ui.field("e.g. 192.168.1.50")
        AlertDialog.Builder(this)
            .setTitle("Bridge address")
            .setMessage("You can find the IP address in your router's device list.")
            .setView(LinearLayout(this).apply {
                setPadding(ui.dp(20), ui.dp(8), ui.dp(20), 0)
                addView(field, ui.matchWidth())
            })
            .setPositiveButton("Connect") { _, _ ->
                val h = field.text.toString().trim()
                if (h.isNotEmpty()) connectExisting(h, key)
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    /** Check a bridge at [host]; ask for the API key if it needs one we don't have. */
    private fun connectExisting(host: String, key: String) {
        waiting("Connecting", "Checking the bridge at $host…")
        val gen = generation
        io.execute {
            var usedKey = key
            val result: Pair<Z906Info?, String?> = try {
                val info = Z906Api(host, key).info()
                if (info.hasKey) {
                    try {
                        Z906Api(host, key).state()  // throws 401 if the key is wrong
                    } catch (e: ApiException) {
                        // A setup that didn't finish may have left the right key here.
                        val pending = store.pendingKey
                        if (e.code != 401 || pending.isEmpty() || pending == key) throw e
                        Z906Api(host, pending).state()
                        usedKey = pending
                    }
                }
                Pair(info, null)
            } catch (e: ApiException) {
                Pair(null, if (e.code == 401) "key" else e.message)
            } catch (e: Exception) {
                Pair(null, e.message ?: "No answer")
            }
            main.post {
                if (gen != generation) return@post
                val (info, err) = result
                when {
                    info != null -> {
                        store.host = host
                        store.key = usedKey
                        store.id = info.id
                        targetSsid = info.ssid
                        showDone()
                    }
                    err == "key" -> askKey(host)
                    else -> {
                        AlertDialog.Builder(this)
                            .setTitle("Couldn't connect")
                            .setMessage("No bridge answered at $host ($err).")
                            .setPositiveButton("OK", null)
                            .show()
                        showIntro()
                    }
                }
            }
        }
    }

    private fun askKey(host: String) {
        val field = ui.field("API key", password = true)
        AlertDialog.Builder(this)
            .setTitle("API key needed")
            .setMessage("This bridge is protected with an API key. Enter it (Settings → API key on the phone that set it up). " +
                "Or set the bridge up again with this phone: hold its button for 5 seconds, then choose Start.")
            .setView(LinearLayout(this).apply {
                setPadding(ui.dp(20), ui.dp(8), ui.dp(20), 0)
                addView(field, ui.matchWidth())
            })
            .setPositiveButton("Connect") { _, _ -> connectExisting(host, field.text.toString().trim()) }
            .setNegativeButton("Set up again") { _, _ -> showIntro() }
            .show()
    }

    private fun openControls() {
        startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP))
        finish()
    }
}
