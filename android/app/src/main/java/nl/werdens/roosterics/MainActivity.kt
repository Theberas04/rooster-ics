package nl.werdens.roosterics

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.CalendarContract
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.webkit.WebViewAssetLoader
import java.io.File

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView

    // File-chooser callback — bewaard totdat het resultaat terugkomt
    private var fileChooserCallback: ValueCallback<Array<Uri>>? = null

    // ActivityResult launcher voor de PDF-kiezer
    private val filePickerLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val cb = fileChooserCallback ?: return@registerForActivityResult
        fileChooserCallback = null
        if (result.resultCode == Activity.RESULT_OK) {
            val uri = result.data?.data
            cb.onReceiveValue(if (uri != null) arrayOf(uri) else arrayOf())
        } else {
            cb.onReceiveValue(arrayOf())
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this)
        setContentView(webView)

        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView,
                request: WebResourceRequest
            ): WebResourceResponse? = assetLoader.shouldInterceptRequest(request.url)
        }

        // ── ChromeClient: verplicht voor <input type="file"> in WebView ──
        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView,
                filePathCallback: ValueCallback<Array<Uri>>,
                fileChooserParams: FileChooserParams
            ): Boolean {
                // Annuleer eventuele vorige callback
                fileChooserCallback?.onReceiveValue(arrayOf())
                fileChooserCallback = filePathCallback

                val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                    type = "application/pdf"
                    addCategory(Intent.CATEGORY_OPENABLE)
                }
                filePickerLauncher.launch(intent)
                return true
            }
        }

        webView.settings.apply {
            javaScriptEnabled  = true
            domStorageEnabled  = true
            allowFileAccess    = false
            allowContentAccess = true  // nodig om content:// URI's te lezen
        }

        webView.addJavascriptInterface(AndroidBridge(), "Android")
        webView.loadUrl("https://appassets.androidplatform.net/index.html")
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    // ── JavaScript-brug ──────────────────────────────────────────────────

    inner class AndroidBridge {

        /**
         * Schrijft de ICS-tekst naar cache en opent de agenda-kiezer
         * (werkt met Klender, Google Calendar, Outlook, enz.)
         */
        @JavascriptInterface
        fun openIcsFile(icsContent: String) {
            try {
                val dir  = File(cacheDir, "ics").also { it.mkdirs() }
                val file = File(dir, "rooster.ics")
                file.writeText(icsContent, Charsets.UTF_8)

                val uri = FileProvider.getUriForFile(
                    this@MainActivity,
                    "${packageName}.provider",
                    file
                )
                val intent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "text/calendar")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                startActivity(Intent.createChooser(intent, "Openen met agenda-app"))
            } catch (e: Exception) {
                e.printStackTrace()
            }
        }

        @JavascriptInterface
        fun isPlayStore(): Boolean = BuildConfig.IS_PLAY_STORE

        @JavascriptInterface
        fun isAndroidApp(): Boolean = true
    }
}
