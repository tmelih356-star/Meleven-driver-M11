package com.meleven.m11;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

/**
 * Pure-Java Multi-Account TLS IMAP4rev1 Email Client (Zero External JARs!).
 * Supports simultaneous Gmail, Outlook/Hotmail, Yahoo, iCloud, Yandex & Custom IMAP accounts
 * directly on the phone with offline caching & live new-mail notification detection.
 */
public class StandaloneImapClient {

    private static final String PREFS = "meleven_imap_accounts_v1";
    private static final String KEY_ACCOUNTS = "accounts_json";
    private static final String KEY_SEEN_UIDS = "seen_uids_json";
    private static final String CACHE_FILE = "email_cache_v1.json";
    private static final Object LOCK = new Object();

    private static final Pattern MIME_WORD = Pattern.compile("=\\?([^?]+)\\?([BbQq])\\?([^?]+)\\?=");
    private static final Pattern EXISTS_PAT = Pattern.compile("\\*\\s+(\\d+)\\s+EXISTS", Pattern.CASE_INSENSITIVE);
    private static final Pattern UID_PAT = Pattern.compile("UID\\s+(\\d+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern LIT_PAT = Pattern.compile("\\{(\\d+)\\}\\s*$");

    public static String[] guessImapServer(String email) {
        String low = email == null ? "" : email.trim().toLowerCase(Locale.ROOT);
        int at = low.lastIndexOf('@');
        String dom = at >= 0 ? low.substring(at + 1) : "";
        if (dom.equals("gmail.com") || dom.equals("googlemail.com")) {
            return new String[]{"imap.gmail.com", "993"};
        }
        if (dom.equals("outlook.com") || dom.equals("hotmail.com") || dom.equals("live.com") || dom.equals("msn.com") || dom.endsWith(".outlook.com")) {
            return new String[]{"outlook.office365.com", "993"};
        }
        if (dom.equals("yahoo.com") || dom.equals("ymail.com") || dom.endsWith(".yahoo.com")) {
            return new String[]{"imap.mail.yahoo.com", "993"};
        }
        if (dom.equals("icloud.com") || dom.equals("me.com") || dom.equals("mac.com")) {
            return new String[]{"imap.mail.me.com", "993"};
        }
        if (dom.equals("yandex.com") || dom.equals("yandex.ru") || dom.equals("yandex.com.tr")) {
            return new String[]{"imap.yandex.com", "993"};
        }
        return new String[]{dom.isEmpty() ? "" : ("imap." + dom), "993"};
    }

    private static String imapQuote(String s) {
        String v = s == null ? "" : s;
        return "\"" + v.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
    }

    private static JSONArray loadAccountsInternal(Context ctx) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            String raw = sp.getString(KEY_ACCOUNTS, "[]");
            return new JSONArray(raw != null ? raw : "[]");
        } catch (Exception ignored) {
            return new JSONArray();
        }
    }

    private static void saveAccountsInternal(Context ctx, JSONArray arr) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_ACCOUNTS, arr.toString())
                .apply();
    }

    public static String getPublicAccountsJson(Context ctx) {
        synchronized (LOCK) {
            JSONArray raw = loadAccountsInternal(ctx);
            JSONArray pub = new JSONArray();
            for (int i = 0; i < raw.length(); i++) {
                JSONObject a = raw.optJSONObject(i);
                if (a == null) continue;
                try {
                    JSONObject o = new JSONObject();
                    o.put("id", a.optString("id"));
                    o.put("email", a.optString("email"));
                    o.put("label", a.optString("label"));
                    o.put("host", a.optString("host"));
                    o.put("port", a.optInt("port", 993));
                    o.put("color", a.optString("color", "#ff6a00"));
                    pub.put(o);
                } catch (Exception ignored) {}
            }
            return pub.toString();
        }
    }

    public static String addAndTestAccount(Context ctx, String email, String password, String label, String customHost, int customPort, String color) {
        JSONObject res = new JSONObject();
        try {
            String em = email != null ? email.trim() : "";
            String pw = password != null ? password.trim().replace(" ", "") : "";
            if (!em.contains("@") || pw.isEmpty()) {
                res.put("ok", false);
                res.put("error", "E-posta adresi ve uygulama şifresi gerekli.");
                return res.toString();
            }
            String[] guessed = guessImapServer(em);
            String host = (customHost != null && !customHost.trim().isEmpty()) ? customHost.trim() : guessed[0];
            int port = customPort > 0 ? customPort : Integer.parseInt(guessed[1]);
            if (host.isEmpty()) {
                res.put("ok", false);
                res.put("error", "IMAP sunucu adresi belirlenemedi, elle gir.");
                return res.toString();
            }

            // Live TLS IMAP authentication test!
            String testErr = testImapLogin(host, port, em, pw);
            if (testErr != null) {
                res.put("ok", false);
                res.put("error", testErr);
                return res.toString();
            }

            String id = "em_" + System.currentTimeMillis() + "_" + Math.abs(em.hashCode() % 10000);
            String cleanLabel = (label != null && !label.trim().isEmpty()) ? label.trim() : em.split("@")[0];
            String accColor = (color != null && color.startsWith("#")) ? color : "#ff6a00";

            synchronized (LOCK) {
                JSONArray arr = loadAccountsInternal(ctx);
                // Replace if same email already exists
                JSONArray next = new JSONArray();
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject o = arr.optJSONObject(i);
                    if (o != null && !em.equalsIgnoreCase(o.optString("email"))) {
                        next.put(o);
                    }
                }
                JSONObject item = new JSONObject();
                item.put("id", id);
                item.put("email", em);
                item.put("password", pw);
                item.put("label", cleanLabel);
                item.put("host", host);
                item.put("port", port);
                item.put("color", accColor);
                next.put(item);
                saveAccountsInternal(ctx, next);
            }

            res.put("ok", true);
            res.put("id", id);
            res.put("message", em + " başarıyla bağlandı!");
            return res.toString();
        } catch (Exception e) {
            try {
                res.put("ok", false);
                res.put("error", "Bağlantı hatası: " + (e.getMessage() != null ? e.getMessage() : "Bilinmeyen hata"));
            } catch (Exception ignored) {}
            return res.toString();
        }
    }

    public static void removeAccount(Context ctx, String accountId) {
        if (accountId == null || accountId.isEmpty()) return;
        synchronized (LOCK) {
            JSONArray arr = loadAccountsInternal(ctx);
            JSONArray next = new JSONArray();
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.optJSONObject(i);
                if (o != null && !accountId.equals(o.optString("id"))) {
                    next.put(o);
                }
            }
            saveAccountsInternal(ctx, next);
            // Also prune its cached emails
            JSONArray cached = loadCachedEmailsArray(ctx);
            JSONArray cleanMail = new JSONArray();
            for (int i = 0; i < cached.length(); i++) {
                JSONObject m = cached.optJSONObject(i);
                if (m != null && !accountId.equals(m.optString("accountId"))) {
                    cleanMail.put(m);
                }
            }
            saveCachedEmailsArray(ctx, cleanMail);
        }
    }

    private static String testImapLogin(String host, int port, String email, String pass) {
        SSLSocket sock = null;
        try {
            sock = (SSLSocket) SSLSocketFactory.getDefault().createSocket(host, port);
            sock.setSoTimeout(10000);
            BufferedReader in = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.ISO_8859_1));
            BufferedWriter out = new BufferedWriter(new OutputStreamWriter(sock.getOutputStream(), StandardCharsets.ISO_8859_1));
            String greet = in.readLine();
            if (greet == null) return "IMAP sunucusu yanıt vermedi.";

            out.write("A1 LOGIN " + imapQuote(email) + " " + imapQuote(pass) + "\r\n");
            out.flush();
            String line;
            while ((line = in.readLine()) != null) {
                if (line.startsWith("A1 ")) {
                    if (line.toUpperCase(Locale.ROOT).startsWith("A1 OK")) {
                        out.write("A2 LOGOUT\r\n");
                        out.flush();
                        return null;
                    }
                    if (host.contains("gmail")) {
                        return "Gmail girişi reddedildi. Google Hesabı → Güvenlik → 2 Adımlı Doğrulama → 'Uygulama Şifreleri'nden 16 haneli şifre alıp onu girmelisin.";
                    }
                    return "Giriş reddedildi (E-posta veya Uygulama Şifresi hatalı).";
                }
            }
            return "IMAP oturumu beklenmedik şekilde kapandı.";
        } catch (Exception e) {
            return "Sunucuya bağlanılamadı (" + host + ":" + port + "): " + (e.getMessage() != null ? e.getMessage() : "Hata");
        } finally {
            try { if (sock != null) sock.close(); } catch (Exception ignored) {}
        }
    }

    private static JSONArray loadCachedEmailsArray(Context ctx) {
        File f = new File(ctx.getFilesDir(), CACHE_FILE);
        if (!f.isFile()) return new JSONArray();
        try (FileInputStream fis = new FileInputStream(f)) {
            byte[] buf = new byte[(int) Math.min(f.length(), 3_000_000)];
            int n = fis.read(buf);
            if (n > 0) return new JSONArray(new String(buf, 0, n, StandardCharsets.UTF_8));
        } catch (Exception ignored) {}
        return new JSONArray();
    }

    private static void saveCachedEmailsArray(Context ctx, JSONArray arr) {
        try (FileOutputStream fos = new FileOutputStream(new File(ctx.getFilesDir(), CACHE_FILE))) {
            fos.write(arr.toString().getBytes(StandardCharsets.UTF_8));
            fos.flush();
        } catch (Exception ignored) {}
    }

    public static String getCachedEmailsJson(Context ctx) {
        synchronized (LOCK) {
            return loadCachedEmailsArray(ctx).toString();
        }
    }

    public static String syncAllAccounts(Context ctx, boolean notifyNew) {
        JSONArray accounts;
        synchronized (LOCK) {
            accounts = loadAccountsInternal(ctx);
        }
        List<JSONObject> merged = new ArrayList<>();
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        Set<String> seenSet = new HashSet<>();
        boolean hadSeenBefore = false;
        try {
            JSONArray sArr = new JSONArray(sp.getString(KEY_SEEN_UIDS, "[]"));
            hadSeenBefore = sArr.length() > 0;
            for (int i = 0; i < sArr.length(); i++) seenSet.add(sArr.optString(i));
        } catch (Exception ignored) {}

        Set<String> nextSeen = new HashSet<>(seenSet);
        List<String> errors = new ArrayList<>();
        int newNotifsPosted = 0;

        for (int i = 0; i < accounts.length(); i++) {
            JSONObject acc = accounts.optJSONObject(i);
            if (acc == null) continue;
            try {
                List<JSONObject> msgs = fetchLatestForAccount(acc, 18);
                for (JSONObject m : msgs) {
                    merged.add(m);
                    String key = acc.optString("id") + ":" + m.optString("uid");
                    if (hadSeenBefore && notifyNew && !seenSet.contains(key) && m.optBoolean("unread", false) && newNotifsPosted < 3) {
                        newNotifsPosted++;
                        String notifTitle = "📧 " + m.optString("fromName", acc.optString("label"));
                        String notifBody = m.optString("subject", "Yeni e-posta") + " (" + acc.optString("email") + ")";
                        PlanAlarmReceiver.postOsNotification(ctx, notifTitle, notifBody, 7000 + Math.abs(key.hashCode() % 900));
                        // Also mirror into 7-day notification vault!
                        MelevenNotificationListener.saveCaptured(ctx, "meleven.email", acc.optString("label", "E-Posta"), notifTitle, notifBody, System.currentTimeMillis());
                    }
                    nextSeen.add(key);
                }
            } catch (Exception e) {
                errors.add(acc.optString("email") + ": " + (e.getMessage() != null ? e.getMessage() : "Hata"));
            }
        }

        // Sort newest first by timestamp / sequence
        Collections.sort(merged, (a, b) -> Long.compare(b.optLong("sortTs", 0L), a.optLong("sortTs", 0L)));

        JSONArray outArr = new JSONArray();
        for (JSONObject m : merged) outArr.put(m);

        synchronized (LOCK) {
            if (outArr.length() > 0 || accounts.length() == 0) {
                saveCachedEmailsArray(ctx, outArr);
            }
            JSONArray sOut = new JSONArray();
            int cap = 0;
            for (String k : nextSeen) {
                sOut.put(k);
                if (++cap > 500) break;
            }
            sp.edit().putString(KEY_SEEN_UIDS, sOut.toString()).apply();
        }

        JSONObject result = new JSONObject();
        try {
            result.put("ok", true);
            result.put("emails", outArr);
            result.put("accountCount", accounts.length());
            result.put("errors", new JSONArray(errors));
        } catch (Exception ignored) {}
        return result.toString();
    }

    private static List<JSONObject> fetchLatestForAccount(JSONObject acc, int maxCount) throws Exception {
        String host = acc.optString("host");
        int port = acc.optInt("port", 993);
        String email = acc.optString("email");
        String pass = acc.optString("password");
        String accId = acc.optString("id");
        String accLabel = acc.optString("label");
        String accColor = acc.optString("color", "#ff6a00");

        List<JSONObject> items = new ArrayList<>();
        SSLSocket sock = (SSLSocket) SSLSocketFactory.getDefault().createSocket(host, port);
        sock.setSoTimeout(12000);
        try {
            BufferedReader in = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.ISO_8859_1));
            BufferedWriter out = new BufferedWriter(new OutputStreamWriter(sock.getOutputStream(), StandardCharsets.ISO_8859_1));
            in.readLine(); // greeting

            out.write("A1 LOGIN " + imapQuote(email) + " " + imapQuote(pass) + "\r\n");
            out.flush();
            if (!waitTagOk(in, "A1")) throw new RuntimeException("Giriş reddedildi");

            out.write("A2 EXAMINE INBOX\r\n");
            out.flush();
            int exists = 0;
            String line;
            while ((line = in.readLine()) != null) {
                Matcher em = EXISTS_PAT.matcher(line);
                if (em.find()) exists = Integer.parseInt(em.group(1));
                if (line.startsWith("A2 ")) break;
            }
            if (exists <= 0) {
                out.write("A9 LOGOUT\r\n");
                out.flush();
                return items;
            }

            int start = Math.max(1, exists - maxCount + 1);
            out.write("A3 FETCH " + start + ":" + exists + " (UID FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])\r\n");
            out.flush();

            JSONObject cur = null;
            StringBuilder hdrBuf = new StringBuilder();
            int seqIdx = 0;

            while ((line = in.readLine()) != null) {
                if (line.startsWith("A3 ")) {
                    if (cur != null) finalizeHeaderItem(cur, hdrBuf.toString(), items);
                    break;
                }
                if (line.startsWith("* ") && line.toUpperCase(Locale.ROOT).contains(" FETCH ")) {
                    if (cur != null) finalizeHeaderItem(cur, hdrBuf.toString(), items);
                    hdrBuf.setLength(0);
                    cur = new JSONObject();
                    cur.put("accountId", accId);
                    cur.put("accountEmail", email);
                    cur.put("accountLabel", accLabel);
                    cur.put("accountColor", accColor);
                    Matcher um = UID_PAT.matcher(line);
                    cur.put("uid", um.find() ? um.group(1) : String.valueOf(start + seqIdx));
                    cur.put("unread", !line.toUpperCase(Locale.ROOT).contains("\\SEEN"));
                    cur.put("sortTs", System.currentTimeMillis() - (maxCount - seqIdx) * 1000L);
                    seqIdx++;

                    Matcher lm = LIT_PAT.matcher(line);
                    if (lm.find()) {
                        int litLen = Integer.parseInt(lm.group(1));
                        hdrBuf.append(readLiteralChars(in, litLen));
                    }
                }
            }
            out.write("A9 LOGOUT\r\n");
            out.flush();
        } finally {
            try { sock.close(); } catch (Exception ignored) {}
        }
        Collections.reverse(items);
        return items;
    }

    private static void finalizeHeaderItem(JSONObject cur, String rawHeaders, List<JSONObject> out) {
        try {
            Map<String, String> h = parseHeaders(rawHeaders);
            String rawFrom = decodeMimeWords(h.getOrDefault("from", "Bilinmeyen Gönderen"));
            String subject = decodeMimeWords(h.getOrDefault("subject", "(Konusuz)"));
            String dateStr = h.getOrDefault("date", "").trim();
            if (dateStr.length() > 26) dateStr = dateStr.substring(0, 26);

            String fromName = rawFrom;
            int lt = rawFrom.indexOf('<');
            if (lt > 0) fromName = rawFrom.substring(0, lt).replace("\"", "").trim();
            if (fromName.isEmpty()) fromName = rawFrom.replace("<", "").replace(">", "").trim();

            cur.put("from", rawFrom);
            cur.put("fromName", fromName);
            cur.put("subject", subject.isEmpty() ? "(Konusuz)" : subject);
            cur.put("dateText", dateStr);
            out.add(cur);
        } catch (Exception ignored) {}
    }

    public static String fetchEmailBody(Context ctx, String accountId, String uid) {
        JSONObject res = new JSONObject();
        try {
            JSONObject acc = null;
            synchronized (LOCK) {
                JSONArray arr = loadAccountsInternal(ctx);
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject o = arr.optJSONObject(i);
                    if (o != null && accountId.equals(o.optString("id"))) {
                        acc = o;
                        break;
                    }
                }
            }
            if (acc == null) {
                res.put("ok", false);
                res.put("error", "Hesap bulunamadı.");
                return res.toString();
            }

            SSLSocket sock = (SSLSocket) SSLSocketFactory.getDefault().createSocket(acc.optString("host"), acc.optInt("port", 993));
            sock.setSoTimeout(12000);
            String bodyText = "";
            try {
                BufferedReader in = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.ISO_8859_1));
                BufferedWriter out = new BufferedWriter(new OutputStreamWriter(sock.getOutputStream(), StandardCharsets.ISO_8859_1));
                in.readLine();
                out.write("A1 LOGIN " + imapQuote(acc.optString("email")) + " " + imapQuote(acc.optString("password")) + "\r\n");
                out.flush();
                if (!waitTagOk(in, "A1")) throw new RuntimeException("Giriş hatası");

                out.write("A2 EXAMINE INBOX\r\n");
                out.flush();
                waitTagOk(in, "A2");

                out.write("A3 UID FETCH " + uid.replaceAll("[^0-9]", "") + " (BODY.PEEK[TEXT]<0.16000>)\r\n");
                out.flush();
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = in.readLine()) != null) {
                    if (line.startsWith("A3 ")) break;
                    Matcher lm = LIT_PAT.matcher(line);
                    if (lm.find()) {
                        sb.append(readLiteralChars(in, Integer.parseInt(lm.group(1))));
                    }
                }
                out.write("A9 LOGOUT\r\n");
                out.flush();
                bodyText = extractReadableBody(sb.toString());
            } finally {
                try { sock.close(); } catch (Exception ignored) {}
            }

            res.put("ok", true);
            res.put("body", bodyText.isEmpty() ? "(İçerik metni çözümlenemedi)" : bodyText);
            return res.toString();
        } catch (Exception e) {
            try {
                res.put("ok", false);
                res.put("error", "E-posta içeriği açılamadı: " + (e.getMessage() != null ? e.getMessage() : "Hata"));
            } catch (Exception ignored) {}
            return res.toString();
        }
    }

    private static boolean waitTagOk(BufferedReader in, String tag) throws Exception {
        String line;
        while ((line = in.readLine()) != null) {
            if (line.startsWith(tag + " ")) {
                return line.toUpperCase(Locale.ROOT).startsWith(tag + " OK");
            }
        }
        return false;
    }

    private static String readLiteralChars(BufferedReader in, int len) throws Exception {
        char[] cbuf = new char[Math.min(len, 32768)];
        int readTotal = 0;
        StringBuilder sb = new StringBuilder(Math.min(len, 32768));
        while (readTotal < len) {
            int want = Math.min(cbuf.length, len - readTotal);
            int n = in.read(cbuf, 0, want);
            if (n <= 0) break;
            sb.append(cbuf, 0, n);
            readTotal += n;
        }
        return sb.toString();
    }

    private static Map<String, String> parseHeaders(String raw) {
        Map<String, String> map = new HashMap<>();
        String[] lines = raw.replace("\r\n", "\n").split("\n");
        String curKey = "";
        for (String ln : lines) {
            if ((ln.startsWith(" ") || ln.startsWith("\t")) && !curKey.isEmpty()) {
                map.put(curKey, map.get(curKey) + " " + ln.trim());
            } else {
                int colon = ln.indexOf(':');
                if (colon > 0) {
                    curKey = ln.substring(0, colon).trim().toLowerCase(Locale.ROOT);
                    map.put(curKey, ln.substring(colon + 1).trim());
                }
            }
        }
        return map;
    }

    private static String decodeMimeWords(String input) {
        if (input == null || !input.contains("=?")) return input != null ? input : "";
        Matcher m = MIME_WORD.matcher(input);
        StringBuffer sb = new StringBuffer();
        while (m.find()) {
            String csName = m.group(1);
            String enc = m.group(2).toUpperCase(Locale.ROOT);
            String data = m.group(3);
            String decoded = data;
            try {
                Charset cs = Charset.isSupported(csName) ? Charset.forName(csName) : StandardCharsets.UTF_8;
                if ("B".equals(enc)) {
                    decoded = new String(Base64.decode(data, Base64.DEFAULT), cs);
                } else {
                    decoded = decodeQuotedPrintable(data.replace('_', ' '), cs);
                }
            } catch (Exception ignored) {}
            m.appendReplacement(sb, Matcher.quoteReplacement(decoded));
        }
        m.appendTail(sb);
        return sb.toString();
    }

    private static String decodeQuotedPrintable(String s, Charset cs) {
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] raw = s.getBytes(StandardCharsets.ISO_8859_1);
        for (int i = 0; i < raw.length; i++) {
            if (raw[i] == '=' && i + 2 < raw.length) {
                if (raw[i + 1] == '\r' && raw[i + 2] == '\n') {
                    i += 2;
                    continue;
                }
                int hi = Character.digit((char) raw[i + 1], 16);
                int lo = Character.digit((char) raw[i + 2], 16);
                if (hi >= 0 && lo >= 0) {
                    bos.write((hi << 4) | lo);
                    i += 2;
                    continue;
                }
            }
            bos.write(raw[i]);
        }
        return new String(bos.toByteArray(), cs);
    }

    private static String extractReadableBody(String raw) {
        if (raw == null || raw.isEmpty()) return "";
        String s = raw.replace("\r\n", "\n");
        // Try pulling plain text section if multipart
        int pt = s.toLowerCase(Locale.ROOT).indexOf("content-type: text/plain");
        if (pt >= 0) {
            int sep = s.indexOf("\n\n", pt);
            if (sep > pt) {
                String hdr = s.substring(pt, sep).toLowerCase(Locale.ROOT);
                String part = s.substring(sep + 2);
                int nextBound = part.indexOf("\n--");
                if (nextBound > 0) part = part.substring(0, nextBound);
                if (hdr.contains("base64")) {
                    try {
                        part = new String(Base64.decode(part.replaceAll("\\s+", ""), Base64.DEFAULT), StandardCharsets.UTF_8);
                    } catch (Exception ignored) {}
                } else if (hdr.contains("quoted-printable")) {
                    part = decodeQuotedPrintable(part, StandardCharsets.UTF_8);
                }
                return part.trim().length() > 3500 ? part.trim().substring(0, 3500) + "..." : part.trim();
            }
        }
        // Fallback: strip HTML tags & quoted-printable
        String cleaned = decodeQuotedPrintable(s, StandardCharsets.UTF_8);
        cleaned = cleaned.replaceAll("(?is)<style[^>]*>.*?</style>", " ")
                .replaceAll("(?is)<script[^>]*>.*?</script>", " ")
                .replaceAll("(?s)<[^>]+>", " ")
                .replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
                .replaceAll("[ \\t]{2,}", " ")
                .replaceAll("\\n{3,}", "\n\n")
                .trim();
        return cleaned.length() > 3500 ? cleaned.substring(0, 3500) + "..." : cleaned;
    }
}
