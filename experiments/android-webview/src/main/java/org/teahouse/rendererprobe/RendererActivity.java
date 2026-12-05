package org.teahouse.rendererprobe;

import android.app.Activity;
import android.content.pm.ApplicationInfo;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import androidx.webkit.WebViewAssetLoader;

import java.io.ByteArrayInputStream;
import java.util.Arrays;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

public final class RendererActivity extends Activity {
    private WebView page;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        String requested = getIntent().getStringExtra("renderer");
        boolean campaign = requested == null;
        String renderer = Arrays.asList("dom", "phaser", "pixi").contains(requested) ? requested : "dom";
        String mode = "room".equals(getIntent().getStringExtra("mode")) ? "room" : "board";
        // The launcher keeps the campaign save separate from renderer probe saves. Benchmark trials
        // receive an isolated HTTPS origin and start without touching IndexedDB.
        String trial = getIntent().getStringExtra("trial");
        boolean debug = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
        if (trial != null && (!debug || !trial.matches("[0-9a-f]{32}")
                || !renderer.equals(requested))) {
            throw new IllegalArgumentException("Invalid debug benchmark renderer/trial");
        }
        String domain = campaign ? "campaign.renderer.invalid"
                : renderer + (trial == null ? "" : "-" + trial) + ".renderer.invalid";
        WebViewAssetLoader assets = new WebViewAssetLoader.Builder()
                .setDomain(domain)
                .addPathHandler("/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        WebView.setWebContentsDebuggingEnabled(debug);
        page = new WebView(this);
        page.getSettings().setJavaScriptEnabled(true);
        page.getSettings().setDomStorageEnabled(true);
        page.getSettings().setAllowFileAccess(false);
        page.getSettings().setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (trial != null && "https".equals(url.getScheme()) && domain.equals(url.getAuthority())
                        && "/benchmark-ready.html".equals(url.getPath())) {
                    byte[] blank = "<!doctype html><html><head><title>Renderer benchmark ready</title></head><body></body></html>"
                            .getBytes(StandardCharsets.UTF_8);
                    return new WebResourceResponse("text/html", "UTF-8", 200, "OK",
                            Collections.singletonMap("Cache-Control", "no-store"), new ByteArrayInputStream(blank));
                }
                WebResourceResponse local = assets.shouldInterceptRequest(url);
                return local != null ? local : new WebResourceResponse("text/plain", "UTF-8", 404,
                        "Not Found", null, new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                return !"https".equals(url.getScheme()) || !domain.equals(url.getAuthority());
            }
        });
        // Android 15 enforces edge-to-edge for target SDK 35. Keep native bars
        // outside the WebView so its real viewport matches the visible game.
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        // On API 26-29 the default decor already excludes system bars.
        root.addView(page, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        root.requestApplyInsets();
        page.loadUrl("https://" + domain + (campaign ? "/index.html" : trial == null
                ? "/renderer.html?renderer=" + renderer + "&mode=" + mode
                : "/benchmark-ready.html"));
    }

    @Override
    protected void onDestroy() {
        if (page != null) {
            if (page.getParent() instanceof ViewGroup) {
                ((ViewGroup) page.getParent()).removeView(page);
            }
            page.destroy();
        }
        super.onDestroy();
    }
}
