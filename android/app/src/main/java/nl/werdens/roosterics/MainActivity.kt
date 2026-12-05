package nl.werdens.roosterics

import android.annotation.SuppressLint
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.CalendarContract
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.webkit.WebViewAssetLoader
import java.io.File

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView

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
            ): WebResourceResponse? {
                // Alleen assets-verzoeken onderscheppen; externe URLs (server) direct doorlaten
                val host = request.url.host ?: ""
                return if (host == "appassets.androidplatform.net") {
                    assetLoader.shouldInterceptRequest(request.url)
                } else {
                    null  // externe URL → normaal netwerk
                }
            }

            override fun onReceivedError(
                view: WebView,
                request: android.webkit.WebResourceRequest,
                error: android.webkit.WebResourceError
            ) {
                // Bij fout op de server-URL: terug naar instelscherm
                val host = request.url.host ?: ""
                if (host != "appassets.androidplatform.net" && request.isForMainFrame) {
                    view.loadUrl("https://appassets.androidplatform.net/index.html")
                }
            }
        }

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
        }

        webView.addJavascriptInterface(AndroidBridge(), "Android")
        webView.loadUrl("https://appassets.androidplatform.net/index.html")
    }

    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    inner class AndroidBridge {

        /**
         * Schrijft de ICS-tekst naar een tijdelijk bestand en opent het
         * via ACTION_VIEW (text/calendar). Android toont dan een keuze-
         * scherm met alle geïnstalleerde agenda-apps, inclusief Klender.
         */
        @JavascriptInterface
        fun openIcsFile(icsContent: String) {
            try {
                val dir = File(cacheDir, "ics").also { it.mkdirs() }
                val file = File(dir, "rooster.ics")
                file.writeText(icsContent, Charsets.UTF_8)

                val uri: Uri = FileProvider.getUriForFile(
                    this@MainActivity,
                    "${packageName}.provider",
                    file
                )

                val intent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "text/calendar")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }

                val chooser = Intent.createChooser(intent, "Openen met agenda-app")
                startActivity(chooser)
            } catch (e: Exception) {
                e.printStackTrace()
            }
        }

        /** Voeg één agenda-item toe via ACTION_INSERT (ondersteund door de meeste apps). */
        @JavascriptInterface
        fun openCalendarIntent(
            title: String,
            startMs: Long,
            endMs: Long,
            description: String,
            location: String
        ) {
            val intent = Intent(Intent.ACTION_INSERT).apply {
                data = CalendarContract.Events.CONTENT_URI
                putExtra(CalendarContract.Events.TITLE, title)
                putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, startMs)
                putExtra(CalendarContract.EXTRA_EVENT_END_TIME, endMs)
                putExtra(CalendarContract.Events.DESCRIPTION, description)
                putExtra(CalendarContract.Events.EVENT_LOCATION, location)
            }
            startActivity(intent)
        }

        @JavascriptInterface
        fun isPlayStore(): Boolean = BuildConfig.IS_PLAY_STORE

        @JavascriptInterface
        fun isAndroidApp(): Boolean = true
    }
}
