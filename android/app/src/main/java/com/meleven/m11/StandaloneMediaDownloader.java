package com.meleven.m11;

import android.app.DownloadManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.provider.MediaStore;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 100% Standalone On-Device Android Media Downloader -> Direct Android MediaStore Gallery!
 * Works completely WITHOUT PC connection on Wi-Fi or 4G/5G:
 * - YouTube & Shorts (Native InnerTube ANDROID_VR API -> direct MP4 / M4A / HD thumbnail)
 * - TikTok (Watermark-free HD MP4 / Audio / Photo via TikWM API)
 * - X / Twitter (Direct MP4 / Photo via FxTwitter API)
 * - Instagram Reels / Posts (GraphQL + Embed + Mirror resolver)
 * - Reddit (JSON resolver)
 * - Direct video/image/audio URLs & any webpage og:video / og:image!
 */
public class StandaloneMediaDownloader {

    public interface Callback {
        void onProgress(String msg);
        void onDone(boolean ok, String title, String fileName, String sizeText, String msg, boolean fallbackToPc);
    }

    private static final String UA_MOBILE = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";
    private static final String UA_DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
    private static final String UA_YT_VR = "com.google.android.apps.youtube.vr.oculus/1.60.19 (Linux; U; Android 12L; eureka-user Build/SQ3A.220605.009.A1) gzip";

    private static class ResolvedMedia {
        String url;
        String title;
        String ext;
        String mime;
        String userAgent;
        String referer;

        ResolvedMedia(String url, String title, String ext, String mime, String ua) {
            this.url = url;
            this.title = title;
            this.ext = ext;
            this.mime = mime;
            this.userAgent = ua != null ? ua : UA_MOBILE;
        }
    }

    public static void downloadToGallery(Context ctx, Handler mainHandler, String rawUrl, String rawMode, Callback cb) {
        final String mode = (rawMode != null && !rawMode.trim().isEmpty()) ? rawMode.trim().toLowerCase(Locale.US) : "mp4_best";
        final String inputUrl = rawUrl != null ? rawUrl.trim() : "";
        if (!inputUrl.startsWith("http://") && !inputUrl.startsWith("https://")) {
            mainHandler.post(() -> cb.onDone(false, "", "", "", "Geçerli bir http/https linki yapıştır!", false));
            return;
        }

        new Thread(() -> {
            try {
                emitProgress(mainHandler, cb, "⚡ Link çözülüyor...");
                String url = inputUrl;
                String low = url.toLowerCase(Locale.US);

                ResolvedMedia media = null;

                // 0. Check if URL itself is already a direct media stream (even without extension!)
                media = tryDirectMediaCheck(url, mode);

                // 1. YouTube & Shorts
                if (media == null && (low.contains("youtube.com") || low.contains("youtu.be"))) {
                    emitProgress(mainHandler, cb, "📺 YouTube akışı alınıyor...");
                    media = resolveYouTube(url, mode);
                }

                // 2. TikTok
                if (media == null && low.contains("tiktok.com")) {
                    emitProgress(mainHandler, cb, "🎵 TikTok videosu çözülüyor...");
                    media = resolveTikTok(url, mode);
                }

                // 3. X / Twitter
                if (media == null && (low.contains("x.com/") || low.contains("twitter.com/") || low.contains("fxtwitter.com/") || low.contains("vxtwitter.com/"))) {
                    emitProgress(mainHandler, cb, "𝕏 gönderisi çözülüyor...");
                    media = resolveXTwitter(url, mode);
                }

                // 4. Instagram
                if (media == null && (low.contains("instagram.com") || low.contains("instagr.am"))) {
                    emitProgress(mainHandler, cb, "📸 Instagram medyası çözülüyor...");
                    media = resolveInstagram(url, mode);
                }

                // 5. Reddit
                if (media == null && (low.contains("reddit.com") || low.contains("redd.it"))) {
                    emitProgress(mainHandler, cb, "🟠 Reddit medyası çözülüyor...");
                    media = resolveReddit(url, mode);
                }

                // 6. Universal webpage media scraper (og:video / og:image / <video>)
                if (media == null) {
                    emitProgress(mainHandler, cb, "🔎 Sayfadaki medya taranıyor...");
                    media = resolveGenericPage(url, mode);
                }

                if (media == null || media.url == null || media.url.isEmpty()) {
                    mainHandler.post(() -> cb.onDone(
                            false, "", "", "",
                            "Bu linkteki medya çözülemedi (gizli hesap veya korumalı içerik olabilir).",
                            true
                    ));
                    return;
                }

                String cleanTitle = sanitizeFileBase(media.title);
                if (cleanTitle.isEmpty()) cleanTitle = "meleven_" + (System.currentTimeMillis() % 1000000L);
                String fileName = cleanTitle + "." + media.ext;

                emitProgress(mainHandler, cb, "⬇️ Galeriye indiriliyor: " + fileName);
                long bytes = streamIntoGallery(ctx, media, fileName, mainHandler, cb);
                String sizeTxt = formatBytes(bytes);
                String okMsg = "✅ Galeriye kaydedildi: " + fileName + (bytes > 0 ? " (" + sizeTxt + ")" : "");
                final String finalTitle = (media.title != null && !media.title.trim().isEmpty()) ? media.title.trim() : fileName;
                mainHandler.post(() -> cb.onDone(true, finalTitle, fileName, sizeTxt, okMsg, false));
            } catch (Exception e) {
                String err = e.getMessage() != null ? e.getMessage() : "Bilinmeyen hata";
                mainHandler.post(() -> cb.onDone(false, "", "", "", "İndirilemedi: " + err, true));
            }
        }).start();
    }

    private static void emitProgress(Handler h, Callback cb, String msg) {
        h.post(() -> cb.onProgress(msg));
    }

    private static ResolvedMedia tryDirectMediaCheck(String url, String mode) {
        String cleanPath = url.toLowerCase(Locale.US).split("\\?")[0];
        if (cleanPath.matches(".*\\.(mp4|webm|mov|m4v|jpg|jpeg|png|webp|gif|m4a|mp3|ogg)$")) {
            String ext = cleanPath.substring(cleanPath.lastIndexOf('.') + 1);
            String mime = mimeFromExt(ext);
            String base = cleanPath.substring(cleanPath.lastIndexOf('/') + 1);
            if (base.contains(".")) base = base.substring(0, base.lastIndexOf('.'));
            return new ResolvedMedia(url, base, ext, mime, UA_MOBILE);
        }
        // Only do a quick HEAD check for non-major-social domains to catch direct CDN images/videos without extension
        String low = url.toLowerCase(Locale.US);
        if (low.contains("youtube.com") || low.contains("youtu.be") || low.contains("tiktok.com")
                || low.contains("instagram.com") || low.contains("x.com/") || low.contains("twitter.com/")) {
            return null;
        }
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setRequestMethod("HEAD");
            conn.setInstanceFollowRedirects(true);
            conn.setConnectTimeout(6000);
            conn.setReadTimeout(6000);
            conn.setRequestProperty("User-Agent", UA_MOBILE);
            int code = conn.getResponseCode();
            if (code >= 200 && code < 300) {
                String ct = conn.getContentType();
                if (ct != null) {
                    String c = ct.toLowerCase(Locale.US).split(";")[0].trim();
                    if (c.startsWith("video/") || c.startsWith("image/") || c.startsWith("audio/")) {
                        String ext = extFromMime(c);
                        return new ResolvedMedia(conn.getURL().toString(), "meleven_medya", ext, c, UA_MOBILE);
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (conn != null) conn.disconnect();
        }
        return null;
    }

    // ==================== 1. YOUTUBE (NATIVE INNERTUBE ANDROID_VR) ====================
    private static String extractYouTubeId(String url) {
        Pattern[] pats = new Pattern[]{
                Pattern.compile("[?&]v=([A-Za-z0-9_-]{11})"),
                Pattern.compile("youtu\\.be/([A-Za-z0-9_-]{11})"),
                Pattern.compile("/shorts/([A-Za-z0-9_-]{11})"),
                Pattern.compile("/embed/([A-Za-z0-9_-]{11})"),
                Pattern.compile("/live/([A-Za-z0-9_-]{11})")
        };
        for (Pattern p : pats) {
            Matcher m = p.matcher(url);
            if (m.find()) return m.group(1);
        }
        return null;
    }

    private static ResolvedMedia resolveYouTube(String url, String mode) throws Exception {
        String vid = extractYouTubeId(url);
        if (vid == null) return null;

        if ("image".equals(mode)) {
            String maxUrl = "https://i.ytimg.com/vi/" + vid + "/maxresdefault.jpg";
            if (!isUrlOk(maxUrl)) maxUrl = "https://i.ytimg.com/vi/" + vid + "/hqdefault.jpg";
            return new ResolvedMedia(maxUrl, "youtube_" + vid, "jpg", "image/jpeg", UA_MOBILE);
        }

        JSONObject client = new JSONObject();
        client.put("clientName", "ANDROID_VR");
        client.put("clientVersion", "1.60.19");
        client.put("hl", "tr");
        client.put("gl", "TR");
        JSONObject context = new JSONObject();
        context.put("client", client);
        JSONObject payload = new JSONObject();
        payload.put("videoId", vid);
        payload.put("context", context);

        String respStr = httpPostJson("https://www.youtube.com/youtubei/v1/player?prettyPrint=false", payload.toString(), UA_YT_VR);
        JSONObject root = new JSONObject(respStr);
        JSONObject details = root.optJSONObject("videoDetails");
        String title = details != null ? details.optString("title", "youtube_" + vid) : ("youtube_" + vid);
        JSONObject sd = root.optJSONObject("streamingData");
        if (sd == null) return null;

        if ("audio".equals(mode)) {
            JSONArray af = sd.optJSONArray("adaptiveFormats");
            String bestAudio = null;
            int bestBr = -1;
            if (af != null) {
                for (int i = 0; i < af.length(); i++) {
                    JSONObject f = af.optJSONObject(i);
                    if (f == null) continue;
                    String fUrl = f.optString("url", "");
                    String mt = f.optString("mimeType", "").toLowerCase(Locale.US);
                    if (!fUrl.isEmpty() && mt.contains("audio/mp4")) {
                        int br = f.optInt("bitrate", 0);
                        if (br > bestBr) {
                            bestBr = br;
                            bestAudio = fUrl;
                        }
                    }
                }
            }
            if (bestAudio != null) {
                return new ResolvedMedia(bestAudio, title, "m4a", "audio/mp4", UA_YT_VR);
            }
        }

        // Video (muxed MP4 with video + audio so it plays cleanly in Android Gallery!)
        JSONArray fmts = sd.optJSONArray("formats");
        String bestUrl = null;
        int bestHeight = -1;
        if (fmts != null) {
            for (int i = 0; i < fmts.length(); i++) {
                JSONObject f = fmts.optJSONObject(i);
                if (f == null) continue;
                String fUrl = f.optString("url", "");
                String mt = f.optString("mimeType", "").toLowerCase(Locale.US);
                if (fUrl.isEmpty() || !mt.contains("video/mp4")) continue;
                int h = f.optInt("height", 360);
                if ("mp4_720".equals(mode) && h > 720) continue;
                if (h > bestHeight) {
                    bestHeight = h;
                    bestUrl = fUrl;
                }
            }
            // Fallback to first available muxed URL
            if (bestUrl == null) {
                for (int i = 0; i < fmts.length(); i++) {
                    JSONObject f = fmts.optJSONObject(i);
                    if (f != null && !f.optString("url", "").isEmpty()) {
                        bestUrl = f.optString("url", "");
                        break;
                    }
                }
            }
        }
        if (bestUrl != null) {
            return new ResolvedMedia(bestUrl, title, "mp4", "video/mp4", UA_YT_VR);
        }
        return null;
    }

    // ==================== 2. TIKTOK (TIKWM API — WATERMARK-FREE HD) ====================
    private static ResolvedMedia resolveTikTok(String url, String mode) throws Exception {
        String api = "https://www.tikwm.com/api/?hd=1&url=" + URLEncoder.encode(url, "UTF-8");
        String resp = httpGetText(api, UA_MOBILE, null);
        JSONObject root = new JSONObject(resp);
        JSONObject data = root.optJSONObject("data");
        if (data == null) return null;
        String title = data.optString("title", "tiktok_video");
        if (title.trim().isEmpty()) title = "tiktok_" + data.optString("id", "video");

        if ("audio".equals(mode)) {
            String mus = fixTikWmUrl(data.optString("music", ""));
            if (!mus.isEmpty()) return new ResolvedMedia(mus, title, "mp3", "audio/mpeg", UA_MOBILE);
        }
        if ("image".equals(mode)) {
            JSONArray imgs = data.optJSONArray("images");
            if (imgs != null && imgs.length() > 0) {
                String im = fixTikWmUrl(imgs.optString(0, ""));
                if (!im.isEmpty()) return new ResolvedMedia(im, title, "jpg", "image/jpeg", UA_MOBILE);
            }
            String cov = fixTikWmUrl(data.optString("cover", ""));
            if (!cov.isEmpty()) return new ResolvedMedia(cov, title, "jpg", "image/jpeg", UA_MOBILE);
        }
        String hd = fixTikWmUrl(data.optString("hdplay", ""));
        String sd = fixTikWmUrl(data.optString("play", ""));
        String chosen = ("mp4_720".equals(mode) && !sd.isEmpty()) ? sd : (!hd.isEmpty() ? hd : sd);
        if (!chosen.isEmpty()) {
            return new ResolvedMedia(chosen, title, "mp4", "video/mp4", UA_MOBILE);
        }
        // Photo slideshow TikTok fallback
        JSONArray imgs = data.optJSONArray("images");
        if (imgs != null && imgs.length() > 0) {
            String im = fixTikWmUrl(imgs.optString(0, ""));
            if (!im.isEmpty()) return new ResolvedMedia(im, title, "jpg", "image/jpeg", UA_MOBILE);
        }
        return null;
    }

    private static String fixTikWmUrl(String s) {
        if (s == null || s.trim().isEmpty()) return "";
        s = s.trim();
        if (s.startsWith("/")) return "https://www.tikwm.com" + s;
        return s;
    }

    // ==================== 3. X / TWITTER (FXTWITTER PUBLIC API) ====================
    private static ResolvedMedia resolveXTwitter(String url, String mode) throws Exception {
        Matcher m = Pattern.compile("(?:x\\.com|twitter\\.com|fxtwitter\\.com|vxtwitter\\.com)/([^/]+)/status/(\\d+)").matcher(url);
        if (!m.find()) return null;
        String user = m.group(1);
        String statusId = m.group(2);
        String api = "https://api.fxtwitter.com/" + user + "/status/" + statusId;
        String resp = httpGetText(api, "MelevenM11/9.2", null);
        JSONObject tweet = new JSONObject(resp).optJSONObject("tweet");
        if (tweet == null) return null;
        String title = tweet.optString("text", "x_" + statusId);
        if (title.length() > 48) title = title.substring(0, 48);
        JSONObject media = tweet.optJSONObject("media");
        if (media == null) return null;

        JSONArray videos = media.optJSONArray("videos");
        JSONArray photos = media.optJSONArray("photos");

        if ("image".equals(mode)) {
            if (photos != null && photos.length() > 0) {
                String pUrl = photos.optJSONObject(0).optString("url", "");
                if (!pUrl.isEmpty()) return new ResolvedMedia(pUrl, title, "jpg", "image/jpeg", UA_MOBILE);
            }
            if (videos != null && videos.length() > 0) {
                String th = videos.optJSONObject(0).optString("thumbnail_url", "");
                if (!th.isEmpty()) return new ResolvedMedia(th, title, "jpg", "image/jpeg", UA_MOBILE);
            }
        }
        if (videos != null && videos.length() > 0) {
            JSONObject v0 = videos.optJSONObject(0);
            String vUrl = v0.optString("url", "");
            if (!vUrl.isEmpty()) return new ResolvedMedia(vUrl, title, "mp4", "video/mp4", UA_MOBILE);
        }
        if (photos != null && photos.length() > 0) {
            String pUrl = photos.optJSONObject(0).optString("url", "");
            if (!pUrl.isEmpty()) return new ResolvedMedia(pUrl, title, "jpg", "image/jpeg", UA_MOBILE);
        }
        return null;
    }

    // ==================== 4. INSTAGRAM (SSR DATA-SJS RELAY + GRAPHQL + EMBED + MIRROR) ====================
    private static ResolvedMedia resolveInstagram(String url, String mode) {
        String canon = url;
        if (url.contains("/share/")) {
            String redir = followRedirectUrl(url);
            if (redir != null && !redir.isEmpty()) canon = redir;
        }
        Matcher m = Pattern.compile("instagram\\.com/(?:[^/?#]+/)?(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)").matcher(canon);
        String sc = m.find() ? m.group(1) : null;

        if (sc != null) {
            // Strategy 0 (PRIMARY — Live Verified 2026!): Desktop navigation fetch of /p/<sc>/ embeds full
            // RelayPrefetchedStreamCache <script data-sjs> containing direct video_versions & image_versions2 CDN URLs!
            for (String pagePath : new String[]{"https://www.instagram.com/p/" + sc + "/", "https://www.instagram.com/reel/" + sc + "/"}) {
                HttpURLConnection nav = null;
                try {
                    nav = (HttpURLConnection) new URL(pagePath).openConnection();
                    nav.setInstanceFollowRedirects(true);
                    nav.setConnectTimeout(10000);
                    nav.setReadTimeout(15000);
                    nav.setRequestProperty("User-Agent", UA_DESKTOP);
                    nav.setRequestProperty("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8");
                    nav.setRequestProperty("Accept-Language", "en-US,en;q=0.9");
                    nav.setRequestProperty("Sec-Fetch-Mode", "navigate");
                    nav.setRequestProperty("Sec-Fetch-Dest", "document");
                    if (nav.getResponseCode() == 200) {
                        String rawHtml = readAll(nav.getInputStream());
                        String unesc = unescapeJsonUrl(rawHtml);
                        String vidHit = firstMatch(unesc, "\"video_versions\"\\s*:\\s*\\[\\s*\\{[^}]*\"url\"\\s*:\\s*\"(https://[^\"]+)\"");
                        if (vidHit == null) vidHit = firstMatch(unesc, "\"video_url\"\\s*:\\s*\"(https://[^\"]+)\"");
                        String imgHit = firstMatch(unesc, "\"image_versions2\"\\s*:\\s*\\{\\s*\"candidates\"\\s*:\\s*\\[\\s*\\{[^}]*\"url\"\\s*:\\s*\"(https://[^\"]+)\"");
                        if (imgHit == null) imgHit = firstMatch(unesc, "\"display_url\"\\s*:\\s*\"(https://[^\"]+)\"");

                        if ("image".equals(mode) && imgHit != null) {
                            ResolvedMedia rm = new ResolvedMedia(imgHit, "instagram_" + sc, "jpg", "image/jpeg", UA_DESKTOP);
                            rm.referer = "https://www.instagram.com/";
                            return rm;
                        }
                        if (vidHit != null) {
                            ResolvedMedia rm = new ResolvedMedia(vidHit, "instagram_" + sc, "mp4", "video/mp4", UA_DESKTOP);
                            rm.referer = "https://www.instagram.com/";
                            return rm;
                        }
                        if (imgHit != null) {
                            ResolvedMedia rm = new ResolvedMedia(imgHit, "instagram_" + sc, "jpg", "image/jpeg", UA_DESKTOP);
                            rm.referer = "https://www.instagram.com/";
                            return rm;
                        }
                    }
                } catch (Exception ignored) {
                } finally {
                    if (nav != null) nav.disconnect();
                }
            }

            // Strategy A: Public Instagram GraphQL (no login required for public reels/posts)
            try {
                String vars = "{\"shortcode\":\"" + sc + "\"}";
                String form = "variables=" + URLEncoder.encode(vars, "UTF-8")
                        + "&doc_id=10015901848480474&lsd=AVqbxe3J_YA";
                HttpURLConnection c = (HttpURLConnection) new URL("https://www.instagram.com/api/graphql").openConnection();
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setConnectTimeout(10000);
                c.setReadTimeout(12000);
                c.setRequestProperty("User-Agent", UA_MOBILE);
                c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                c.setRequestProperty("X-IG-App-ID", "936619743392459");
                c.setRequestProperty("X-FB-LSD", "AVqbxe3J_YA");
                c.setRequestProperty("Sec-Fetch-Site", "same-origin");
                try (OutputStream os = c.getOutputStream()) {
                    os.write(form.getBytes(StandardCharsets.UTF_8));
                }
                if (c.getResponseCode() == 200) {
                    String txt = readAll(c.getInputStream());
                    JSONObject data = new JSONObject(txt).optJSONObject("data");
                    JSONObject media = data != null ? data.optJSONObject("xdt_shortcode_media") : null;
                    if (media != null) {
                        String vUrl = media.optString("video_url", "");
                        String dUrl = media.optString("display_url", "");
                        if ("image".equals(mode) && !dUrl.isEmpty()) {
                            return new ResolvedMedia(dUrl, "instagram_" + sc, "jpg", "image/jpeg", UA_MOBILE);
                        }
                        if (!vUrl.isEmpty()) {
                            return new ResolvedMedia(vUrl, "instagram_" + sc, "mp4", "video/mp4", UA_MOBILE);
                        }
                        if (!dUrl.isEmpty()) {
                            return new ResolvedMedia(dUrl, "instagram_" + sc, "jpg", "image/jpeg", UA_MOBILE);
                        }
                    }
                }
                c.disconnect();
            } catch (Exception ignored) {
            }

            // Strategy B: Embed Captioned page
            try {
                String html = httpGetText("https://www.instagram.com/p/" + sc + "/embed/captioned/", UA_MOBILE, null);
                String unesc = unescapeJsonUrl(html);
                if (!"image".equals(mode)) {
                    String v = firstMatch(unesc, "\"video_url\":\"(https://[^\"]+)\"");
                    if (v != null) return new ResolvedMedia(v, "instagram_" + sc, "mp4", "video/mp4", UA_MOBILE);
                }
                String im = firstMatch(unesc, "\"display_url\":\"(https://[^\"]+)\"");
                if (im == null) im = firstMatch(html, "class=\"EmbeddedMediaImage\"[^>]+src=\"(https://[^\"]+)\"");
                if (im != null) {
                    return new ResolvedMedia(im.replace("&amp;", "&"), "instagram_" + sc, "jpg", "image/jpeg", UA_MOBILE);
                }
            } catch (Exception ignored) {
            }

            // Strategy C: Public Meta Mirror (eeinstagram / vxinstagram)
            for (String mirror : new String[]{"https://www.eeinstagram.com/p/" + sc + "/", "https://www.vxinstagram.com/p/" + sc + "/"}) {
                try {
                    String html = httpGetText(mirror, "TelegramBot (like TwitterBot)", null);
                    ResolvedMedia rm = extractMetaFromHtml(html, "instagram_" + sc, mode);
                    if (rm != null) return rm;
                } catch (Exception ignored) {
                }
            }
        }
        return null;
    }

    // ==================== 5. REDDIT ====================
    private static ResolvedMedia resolveReddit(String url, String mode) {
        try {
            String canon = url.contains("redd.it") ? followRedirectUrl(url) : url;
            if (canon == null) canon = url;
            String base = canon.split("\\?")[0];
            if (!base.endsWith(".json")) base = base.replaceAll("/$", "") + ".json";
            String txt = httpGetText(base, "MelevenM11/9.2", null);
            JSONArray arr = new JSONArray(txt);
            JSONObject post = arr.getJSONObject(0).getJSONObject("data").getJSONArray("children").getJSONObject(0).getJSONObject("data");
            String title = post.optString("title", "reddit_medya");
            if (!"image".equals(mode)) {
                JSONObject sm = post.optJSONObject("secure_media");
                JSONObject rv = sm != null ? sm.optJSONObject("reddit_video") : null;
                if (rv != null) {
                    String fb = rv.optString("fallback_url", "").replace("&amp;", "&");
                    if (!fb.isEmpty()) return new ResolvedMedia(fb, title, "mp4", "video/mp4", UA_MOBILE);
                }
            }
            String ov = post.optString("url_overridden_by_dest", "");
            if (ov.matches("(?i).*\\.(jpg|jpeg|png|webp|gif)(\\?.*)?$")) {
                return new ResolvedMedia(ov, title, "jpg", "image/jpeg", UA_MOBILE);
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    // ==================== 6. GENERIC PAGE (OG:VIDEO / OG:IMAGE / <VIDEO>) ====================
    private static ResolvedMedia resolveGenericPage(String url, String mode) {
        try {
            String html = httpGetText(url, UA_MOBILE, null);
            String title = firstMatch(html, "<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"']([^\"']+)[\"']");
            if (title == null) title = "meleven_medya";
            return extractMetaFromHtml(html, title, mode);
        } catch (Exception ignored) {
            return null;
        }
    }

    private static ResolvedMedia extractMetaFromHtml(String html, String title, String mode) {
        if (html == null || html.isEmpty()) return null;
        if (!"image".equals(mode)) {
            String[] vidPats = new String[]{
                    "<meta[^>]+property=[\"']og:video:secure_url[\"'][^>]+content=[\"'](https?://[^\"']+)[\"']",
                    "<meta[^>]+content=[\"'](https?://[^\"']+)[\"'][^>]+property=[\"']og:video:secure_url[\"']",
                    "<meta[^>]+property=[\"']og:video[\"'][^>]+content=[\"'](https?://[^\"']+)[\"']",
                    "<meta[^>]+content=[\"'](https?://[^\"']+)[\"'][^>]+property=[\"']og:video[\"']",
                    "<meta[^>]+name=[\"']twitter:player:stream[\"'][^>]+content=[\"'](https?://[^\"']+)[\"']",
                    "<video[^>]+src=[\"'](https?://[^\"']+)[\"']",
                    "<source[^>]+src=[\"'](https?://[^\"']+\\.mp4[^\"']*)[\"']"
            };
            for (String p : vidPats) {
                String hit = firstMatch(html, p);
                if (hit != null) {
                    hit = hit.replace("&amp;", "&");
                    return new ResolvedMedia(hit, title, "mp4", "video/mp4", UA_MOBILE);
                }
            }
        }
        String[] imgPats = new String[]{
                "<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"'](https?://[^\"']+)[\"']",
                "<meta[^>]+content=[\"'](https?://[^\"']+)[\"'][^>]+property=[\"']og:image[\"']",
                "<meta[^>]+name=[\"']twitter:image[\"'][^>]+content=[\"'](https?://[^\"']+)[\"']"
        };
        for (String p : imgPats) {
            String hit = firstMatch(html, p);
            if (hit != null) {
                hit = hit.replace("&amp;", "&");
                return new ResolvedMedia(hit, title, "jpg", "image/jpeg", UA_MOBILE);
            }
        }
        return null;
    }

    // ==================== STREAM STRAIGHT INTO ANDROID GALLERY (MEDIASTORE) ====================
    private static long streamIntoGallery(Context ctx, ResolvedMedia media, String fileName, Handler mainHandler, Callback cb) throws Exception {
        HttpURLConnection conn = null;
        try {
            String target = media.url;
            for (int hop = 0; hop < 4; hop++) {
                conn = (HttpURLConnection) new URL(target).openConnection();
                conn.setInstanceFollowRedirects(true);
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(90000);
                conn.setRequestProperty("User-Agent", media.userAgent != null ? media.userAgent : UA_MOBILE);
                if (media.referer != null) conn.setRequestProperty("Referer", media.referer);
                int code = conn.getResponseCode();
                if (code >= 300 && code < 400) {
                    String loc = conn.getHeaderField("Location");
                    conn.disconnect();
                    if (loc == null || loc.isEmpty()) break;
                    target = loc;
                    continue;
                }
                if (code >= 400) throw new RuntimeException("Sunucu HTTP " + code + " döndü");
                break;
            }
            if (conn == null) throw new RuntimeException("Bağlantı kurulamadı");

            long total = conn.getContentLengthLong();
            String finalMime = media.mime;
            String respCt = conn.getContentType();
            if (respCt != null) {
                String cleanCt = respCt.toLowerCase(Locale.US).split(";")[0].trim();
                if (cleanCt.startsWith("video/") || cleanCt.startsWith("image/") || cleanCt.startsWith("audio/")) {
                    finalMime = cleanCt;
                }
            }

            if (Build.VERSION.SDK_INT >= 29) {
                ContentResolver resolver = ctx.getContentResolver();
                ContentValues values = new ContentValues();
                values.put(MediaStore.MediaColumns.DISPLAY_NAME, fileName);
                values.put(MediaStore.MediaColumns.MIME_TYPE, finalMime);
                values.put(MediaStore.MediaColumns.IS_PENDING, 1);

                Uri collection;
                if (finalMime.startsWith("image/")) {
                    values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/Meleven");
                    collection = MediaStore.Images.Media.EXTERNAL_CONTENT_URI;
                } else if (finalMime.startsWith("audio/")) {
                    values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_MUSIC + "/Meleven");
                    collection = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI;
                } else {
                    values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/Meleven");
                    collection = MediaStore.Video.Media.EXTERNAL_CONTENT_URI;
                }

                Uri itemUri = resolver.insert(collection, values);
                if (itemUri == null) throw new RuntimeException("Galeri kaydı açılamadı");
                long written = 0;
                long lastUi = 0;
                try (InputStream in = conn.getInputStream(); OutputStream out = resolver.openOutputStream(itemUri)) {
                    if (out == null) throw new RuntimeException("Galeri akışı açılamadı");
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        written += n;
                        long now = System.currentTimeMillis();
                        if (now - lastUi > 450) {
                            lastUi = now;
                            String pMsg = total > 0
                                    ? String.format(Locale.US, "⬇️ Galeriye indiriliyor: %%%d (%s / %s)", (int) ((written * 100) / total), formatBytes(written), formatBytes(total))
                                    : ("⬇️ Galeriye indiriliyor: " + formatBytes(written));
                            emitProgress(mainHandler, cb, pMsg);
                        }
                    }
                    out.flush();
                } catch (Exception ex) {
                    try { resolver.delete(itemUri, null, null); } catch (Exception ignored) {}
                    throw ex;
                }
                ContentValues doneVals = new ContentValues();
                doneVals.put(MediaStore.MediaColumns.IS_PENDING, 0);
                resolver.update(itemUri, doneVals, null, null);
                return written;
            } else {
                DownloadManager.Request req = new DownloadManager.Request(Uri.parse(target));
                req.setMimeType(finalMime);
                req.setTitle(fileName);
                req.addRequestHeader("User-Agent", media.userAgent != null ? media.userAgent : UA_MOBILE);
                req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                String dir = finalMime.startsWith("image/") ? Environment.DIRECTORY_PICTURES : Environment.DIRECTORY_MOVIES;
                req.setDestinationInExternalPublicDir(dir, fileName);
                DownloadManager dm = (DownloadManager) ctx.getSystemService(Context.DOWNLOAD_SERVICE);
                if (dm != null) dm.enqueue(req);
                return total > 0 ? total : 0;
            }
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    // ==================== HTTP & STRING HELPERS ====================
    private static boolean isUrlOk(String url) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setRequestMethod("HEAD");
            c.setConnectTimeout(5000);
            c.setReadTimeout(5000);
            c.setRequestProperty("User-Agent", UA_MOBILE);
            return c.getResponseCode() == 200;
        } catch (Exception ignored) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private static String followRedirectUrl(String url) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setInstanceFollowRedirects(true);
            c.setConnectTimeout(8000);
            c.setReadTimeout(8000);
            c.setRequestProperty("User-Agent", UA_MOBILE);
            c.getResponseCode();
            return c.getURL().toString();
        } catch (Exception ignored) {
            return url;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private static String httpGetText(String url, String ua, String accept) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setInstanceFollowRedirects(true);
            c.setConnectTimeout(10000);
            c.setReadTimeout(15000);
            c.setRequestProperty("User-Agent", ua != null ? ua : UA_MOBILE);
            if (accept != null) c.setRequestProperty("Accept", accept);
            int code = c.getResponseCode();
            if (code >= 400) throw new RuntimeException("HTTP " + code);
            return readAll(c.getInputStream());
        } finally {
            c.disconnect();
        }
    }

    private static String httpPostJson(String url, String jsonBody, String ua) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            c.setConnectTimeout(10000);
            c.setReadTimeout(15000);
            c.setRequestProperty("User-Agent", ua != null ? ua : UA_MOBILE);
            c.setRequestProperty("Content-Type", "application/json");
            c.setRequestProperty("Accept", "application/json");
            try (OutputStream os = c.getOutputStream()) {
                os.write(jsonBody.getBytes(StandardCharsets.UTF_8));
            }
            int code = c.getResponseCode();
            if (code >= 400) throw new RuntimeException("HTTP " + code);
            return readAll(c.getInputStream());
        } finally {
            c.disconnect();
        }
    }

    private static String readAll(InputStream in) throws Exception {
        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            char[] buf = new char[8192];
            int n;
            while ((n = br.read(buf)) > 0 && sb.length() < 2_000_000) {
                sb.append(buf, 0, n);
            }
        }
        return sb.toString();
    }

    private static String firstMatch(String text, String regex) {
        Matcher m = Pattern.compile(regex, Pattern.CASE_INSENSITIVE).matcher(text);
        return m.find() ? m.group(1) : null;
    }

    private static String unescapeJsonUrl(String s) {
        return s.replace("\\/", "/").replace("\\u0026", "&").replace("\\\\u0026", "&");
    }

    private static String sanitizeFileBase(String s) {
        if (s == null) return "";
        String clean = s.replaceAll("[\\\\/:*?\"<>|\\r\\n\\t]+", " ").trim().replaceAll("\\s+", "_");
        if (clean.length() > 46) clean = clean.substring(0, 46);
        return clean;
    }

    private static String mimeFromExt(String ext) {
        switch (ext.toLowerCase(Locale.US)) {
            case "png": return "image/png";
            case "webp": return "image/webp";
            case "gif": return "image/gif";
            case "jpg":
            case "jpeg": return "image/jpeg";
            case "m4a": return "audio/mp4";
            case "mp3": return "audio/mpeg";
            case "ogg": return "audio/ogg";
            case "webm": return "video/webm";
            default: return "video/mp4";
        }
    }

    private static String extFromMime(String mime) {
        if (mime.contains("png")) return "png";
        if (mime.contains("webp")) return "webp";
        if (mime.contains("gif")) return "gif";
        if (mime.startsWith("image/")) return "jpg";
        if (mime.contains("mpeg")) return "mp3";
        if (mime.startsWith("audio/")) return "m4a";
        return "mp4";
    }

    private static String formatBytes(long b) {
        if (b <= 0) return "";
        if (b < 1024 * 1024) return String.format(Locale.US, "%.0f KB", b / 1024.0);
        return String.format(Locale.US, "%.1f MB", b / (1024.0 * 1024.0));
    }
}
