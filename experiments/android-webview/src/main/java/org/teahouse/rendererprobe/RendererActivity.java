package org.teahouse.rendererprobe;

import android.app.Activity;
import android.content.pm.ApplicationInfo;
import android.net.Uri;
import android.os.Bundle;
import android.view.ViewGroup;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

import java.io.ByteArrayInputStream;
import java.util.Arrays;

public final class RendererActivity extends Activity {
    private WebView page;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        String requested = getIntent().getStringExtra("renderer");
        String renderer = Arrays.asList("dom", "phaser", "pixi").contains(requested) ? requested : "dom";
        String mode = "room".equals(getIntent().getStringExtra("mode")) ? "room" : "board";
        // Separate HTTPS origins give each adapter its own persistent IndexedDB.
        String domain = renderer + ".renderer.invalid";
        WebViewAssetLoader assets = new WebViewAssetLoader.Builder()
                .setDomain(domain)
                .addPathHandler("/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        boolean debug = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
        WebView.setWebContentsDebuggingEnabled(debug);
        page = new WebView(this);
        page.getSettings().setJavaScriptEnabled(true);
        page.getSettings().setDomStorageEnabled(true);
        page.getSettings().setAllowFileAccess(false);
        page.getSettings().setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                WebResourceResponse local = assets.shouldInterceptRequest(request.getUrl());
                return local != null ? local : new WebResourceResponse("text/plain", "UTF-8", 404,
                        "Not Found", null, new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                return !"https".equals(url.getScheme()) || !domain.equals(url.getAuthority());
            }
        });
        setContentView(page);
        page.loadUrl("https://" + domain + "/renderer.html?renderer=" + renderer + "&mode=" + mode);
    }

    @Override
    protected void onDestroy() {
        ((ViewGroup) page.getParent()).removeView(page);
        page.destroy();
        super.onDestroy();
    }
}
