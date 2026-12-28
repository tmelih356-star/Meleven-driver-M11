"""PDF & Ders Özetleyici + Soru Çözüm Stratejisi Rehberi for Meleven driver (M11):
- Extracts clean text from uploaded PDFs (via pypdf with pure-Python zlib stream fallback) or plain text
- Generates a structured Turkish study brief 100% locally & offline:
  1. Kısa & Net Özet (TF-IDF + definition/heading boosted extractive ranking)
  2. Anahtar Kavramlar & Terimler
  3. Tespit Edilen Konu Başlıkları
  4. "Sorularda Nasıl İlerlemelisin?" — tailored step-by-step problem-solving & study roadmap
  5. Kendini Test Et — auto-generated study review cards with hints
- Optional Gemini AI enhancement if the user configures their own free Gemini API key in Settings
- Persists saved PDF summaries in %AppData%/M11.driver/study_summaries.json so PC & Phone share them!
"""
from __future__ import annotations

import base64
from collections import Counter
import datetime
import io
import json
import math
import os
from pathlib import Path
import re
import threading
import urllib.error
import urllib.request
import uuid
import zlib
from typing import Any

_TR_STOPWORDS = {
    "ve", "veya", "ile", "için", "bu", "bir", "da", "de", "ki", "mi", "mı", "mu", "mü",
    "ne", "nasıl", "neden", "ama", "fakat", "ancak", "gibi", "kadar", "daha", "en", "çok",
    "az", "her", "hiç", "olan", "olarak", "olur", "olduğu", "ise", "ya", "hem", "böyle",
    "şu", "o", "bunlar", "şunlar", "onlar", "ben", "sen", "biz", "siz", "var", "yok",
    "birçok", "bazı", "tüm", "bütün", "diğer", "aynı", "sonra", "önce", "üzerinde",
    "içinde", "arasında", "tarafından", "üzere", "göre", "karşı", "doğru", "ilgili",
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have",
    "has", "had", "not", "but", "can", "will", "into", "about", "which", "when", "where",
    "they", "their", "there", "these", "those", "also", "more", "than", "only", "such",
    "used", "using", "use", "page", "sayfa", "bölüm", "şekil", "tablo", "örnek",
}

_DEF_CUES = (
    "nedir", "denir", "olarak tanımlanır", "anlamına gelir", "ifade eder",
    "sağlar", "amacı", "görevi", "kullanılır", "temel", "önemli", "dikkat",
    "farkı", "avantaj", "dezavantaj", "kural", "formül", "adım", "yöntem",
    "means", "defined as", "refers to", "used to", "important", "purpose",
)


def _storage_dir() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _summaries_path() -> Path:
    return _storage_dir() / "study_summaries.json"


def _ai_cfg_path() -> Path:
    return _storage_dir() / "study_ai_config.json"


def _merged_pdf_dir() -> Path:
    d = _storage_dir() / "merged_pdfs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def merge_pdf_bytes_to_file(pdf_blobs: list[bytes], out_path: Path) -> bool:
    """Merge multiple binary PDF files into one downloadable PDF using pypdf."""
    if len(pdf_blobs) < 2:
        return False
    try:
        from pypdf import PdfReader, PdfWriter  # type: ignore

        writer = PdfWriter()
        for blob in pdf_blobs:
            reader = PdfReader(io.BytesIO(blob))
            for page in reader.pages:
                writer.add_page(page)
        with open(out_path, "wb") as f:
            writer.write(f)
        return out_path.is_file()
    except Exception:
        return False


def _extract_pdf_fallback_pure_python(pdf_bytes: bytes) -> tuple[str, int]:
    """Lightweight pure-Python PDF text extractor fallback when pypdf is not installed."""
    pages = max(1, len(re.findall(rb"/Type\s*/Page\b", pdf_bytes)))
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        raw = m.group(1)
        data = raw
        try:
            data = zlib.decompress(raw)
        except Exception:
            pass
        # Extract literal strings inside BT ... ET text blocks
        for txt_m in re.finditer(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", data):
            s = txt_m.group(1).replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
            try:
                chunks.append(s.decode("utf-8"))
            except Exception:
                chunks.append(s.decode("latin-1", errors="ignore"))
        for arr_m in re.finditer(rb"\[(.*?)\]\s*TJ", data, re.DOTALL):
            parts = []
            for p_m in re.finditer(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr_m.group(1)):
                s = p_m.group(1).replace(rb"\(", b"(").replace(rb"\)", b")")
                try:
                    parts.append(s.decode("utf-8"))
                except Exception:
                    parts.append(s.decode("latin-1", errors="ignore"))
            if parts:
                chunks.append("".join(parts))
    return ("\n".join(chunks), pages)


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, int]:
    """Extract text and page count from PDF bytes using pypdf (with pure-Python fallback)."""
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(io.BytesIO(pdf_bytes))
        page_count = len(reader.pages)
        pages_text: list[str] = []
        for idx, page in enumerate(reader.pages):
            if idx >= 120:
                break
            t = (page.extract_text() or "").strip()
            if t:
                pages_text.append(t)
        return ("\n\n".join(pages_text), page_count)
    except Exception:
        return _extract_pdf_fallback_pure_python(pdf_bytes)


def _clean_text(raw: str) -> str:
    txt = (raw or "").replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin hyphenated line breaks ("güven-\nlik" -> "güvenlik")
    txt = re.sub(r"([A-Za-zÇĞİÖŞÜçğıöşü])-\n([A-Za-zÇĞİÖŞÜçğıöşü])", r"\1\2", txt)
    # Remove isolated page numbers ("- 4 -" or standalone numbers on a line)
    txt = re.sub(r"(?m)^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$", "", txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def _detect_sections(text: str) -> list[str]:
    sections: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        s = line.strip(" \t•▪■-–—")
        if not (4 <= len(s) <= 85):
            continue
        # Numbered headings ("1. Giriş", "2.1. Protokoller") or short title-like lines without trailing period
        is_numbered = bool(re.match(r"^\d+(\.\d+)*\.?\s+[A-ZÇĞİÖŞÜ]", s))
        is_all_caps = s.isupper() and len(s.split()) <= 8 and any(ch.isalpha() for ch in s)
        is_short_title = (
            not s.endswith((".", ",", ";", "?", "!"))
            and 2 <= len(s.split()) <= 7
            and s[0].isupper()
            and ":" not in s[-2:]
            and len(s) <= 55
        )
        if is_numbered or is_all_caps or (is_short_title and len(sections) < 10):
            key = s.lower()
            if key not in seen:
                seen.add(key)
                sections.append(s)
        if len(sections) >= 12:
            break
    return sections


def _split_sentences(text: str) -> list[str]:
    # Convert single newlines inside paragraphs into spaces while keeping paragraph breaks
    normalized = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    raw_sents = re.split(r"(?<=[.!?])\s+|\n{2,}", normalized)
    out: list[str] = []
    for s in raw_sents:
        s = re.sub(r"\s+", " ", s).strip(" •▪■-–—\t")
        if 32 <= len(s) <= 360 and len(s.split()) >= 5:
            out.append(s)
    return out


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]{3,}", text.lower())
    return [w for w in words if w not in _TR_STOPWORDS and not w.isdigit()]


def _extract_key_terms(text: str, limit: int = 12) -> list[str]:
    tokens = _tokenize(text)
    freq = Counter(tokens)
    # Also boost technical acronyms / PascalCase / CamelCase tokens (HTTP, SQL, OSI, TCP, DNS, API...)
    acronyms = Counter(re.findall(r"\b[A-ZÇĞİÖŞÜ]{2,8}\b", text))
    scored: dict[str, float] = {}
    for w, c in freq.most_common(60):
        scored[w] = float(c)
    for ac, c in acronyms.most_common(20):
        low = ac.lower()
        if low not in _TR_STOPWORDS and len(ac) >= 2:
            scored[ac] = scored.get(low, 0.0) + c * 2.2
            scored.pop(low, None)
    ranked = sorted(scored.items(), key=lambda x: x[1], reverse=True)
    out: list[str] = []
    seen_low: set[str] = set()
    for term, _ in ranked:
        if term.lower() in seen_low:
            continue
        seen_low.add(term.lower())
        out.append(term if term.isupper() else term.capitalize())
        if len(out) >= limit:
            break
    return out


def _natural_sort_key(text: str) -> list[Any]:
    """Natural numeric sort key so 'Bölüm 2' comes before 'Bölüm 10'."""
    parts = re.split(r"(\d+)", (text or "").lower())
    return [int(p) if p.isdigit() else p for p in parts]


def _extract_order_number(filename: str, text_head: str = "") -> tuple[int, int, list[Any]]:
    """Detect chapter/week/section number from filename first, then opening lines of text."""
    fn = (filename or "").strip()
    # Explicit chapter/week/unit/lesson cue in filename (e.g. "Bölüm 3", "Hafta_2", "Ders 10", "Ch 4")
    m_cue = re.search(r"(?:b[öo]l[üu]m|[üu]nite|hafta|ders|konu|k[ıi]s[ıi]m|chapter|unit|week|part|lec(?:ture)?)\s*[-_.:#]?\s*(\d{1,3})", fn, re.IGNORECASE)
    if m_cue:
        return (0, int(m_cue.group(1)), _natural_sort_key(fn))
    # Leading number in filename ("01 - Giris.pdf", "2. Ag.pdf")
    m_lead = re.match(r"^\s*(\d{1,3})[\s._\-)]", fn)
    if m_lead:
        return (1, int(m_lead.group(1)), _natural_sort_key(fn))
    # Any number in filename
    m_any = re.search(r"(\d{1,3})", fn)
    if m_any:
        return (2, int(m_any.group(1)), _natural_sort_key(fn))
    # Fallback: chapter number in opening text of PDF
    head = (text_head or "")[:600]
    m_txt = re.search(r"(?:b[öo]l[üu]m|[üu]nite|hafta|ders|chapter|unit|week)\s*[-_.:#]?\s*(\d{1,3})", head, re.IGNORECASE)
    if m_txt:
        return (3, int(m_txt.group(1)), _natural_sort_key(fn))
    m_num_line = re.search(r"(?m)^\s*(\d{1,2})\.\s+[A-ZÇĞİÖŞÜ]", head)
    if m_num_line:
        return (4, int(m_num_line.group(1)), _natural_sort_key(fn))
    return (9, 9999, _natural_sort_key(fn))


def _is_heading_line(line: str) -> bool:
    s = line.strip(" \t•▪■-–—")
    if not (4 <= len(s) <= 95):
        return False
    if re.match(r"^(?:b[öo]l[üu]m|[üu]nite|hafta|ders|konu|chapter|unit|week|part)\s*\d+", s, re.IGNORECASE):
        return True
    if re.match(r"^\d+(?:\.\d+)*\.?\s+[A-ZÇĞİÖŞÜ]", s):
        return True
    if s.isupper() and 1 <= len(s.split()) <= 9 and any(ch.isalpha() for ch in s):
        return True
    return False


def _split_into_ordered_sections(text: str) -> list[tuple[str, str]]:
    """Split a single document into ordered (heading, body) sections preserving exact sequence."""
    lines = text.splitlines()
    blocks: list[tuple[str, list[str]]] = []
    cur_heading = ""
    cur_lines: list[str] = []

    for line in lines:
        s = line.strip()
        if not s:
            if cur_lines:
                cur_lines.append("")
            continue
        if _is_heading_line(s):
            if cur_lines and sum(len(x) for x in cur_lines) >= 40:
                blocks.append((cur_heading or "Giriş & Genel Bakış", cur_lines))
                cur_lines = []
            elif cur_heading and not cur_lines:
                # Merge consecutive subtitle into heading
                cur_heading = f"{cur_heading} — {s.strip(' •▪■-–—')}"
                continue
            cur_heading = s.strip(" \t•▪■-–—")
        else:
            cur_lines.append(s)

    if cur_lines and sum(len(x) for x in cur_lines) >= 25:
        blocks.append((cur_heading or "Genel Özet", cur_lines))

    return [(h, "\n".join(ls).strip()) for h, ls in blocks if "\n".join(ls).strip()]


def _rank_top_sentences(text: str, tf: Counter[str], max_tf: int, limit: int = 3) -> list[str]:
    sentences = _split_sentences(text)
    if not sentences:
        snippet = re.sub(r"\s+", " ", text).strip()
        return [snippet[:260]] if len(snippet) >= 20 else []
    scored: list[tuple[int, float, str]] = []
    total_s = len(sentences)
    for i, s in enumerate(sentences):
        stoks = _tokenize(s)
        if not stoks:
            continue
        base = sum((tf[w] / max_tf) for w in set(stoks)) / math.sqrt(len(stoks) + 2)
        low = s.lower()
        cue_bonus = sum(0.35 for cue in _DEF_CUES if cue in low)
        pos_bonus = 0.25 if i < max(2, int(total_s * 0.2)) else 0.0
        colon_bonus = 0.22 if ":" in s[:55] else 0.0
        len_pen = 0.85 if len(s) > 260 else 1.0
        scored.append((i, (base + cue_bonus + pos_bonus + colon_bonus) * len_pen, s))
    scored.sort(key=lambda x: x[1], reverse=True)
    picked: list[tuple[int, str]] = []
    picked_sets: list[set[str]] = []
    for idx, _sc, sent in scored:
        cs = set(_tokenize(sent))
        if any(len(cs & prev) / max(1, len(cs | prev)) > 0.55 for prev in picked_sets):
            continue
        picked.append((idx, sent))
        picked_sets.append(cs)
        if len(picked) >= limit:
            break
    picked.sort(key=lambda x: x[0])
    return [s for _, s in picked]


def _local_summarize_and_guide(
    title: str,
    raw_text: str,
    page_count: int,
    ordered_docs: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    clean = _clean_text(raw_text)
    words = clean.split()
    word_count = len(words)
    sections = _detect_sections(clean)
    sentences = _split_sentences(clean)
    key_terms = _extract_key_terms(clean, limit=12)

    if not sentences:
        snippet = clean[:400] if clean else "PDF içinde okunabilir metin bulunamadı (taranmış görsel PDF olabilir)."
        return {
            "summaryPoints": [snippet],
            "sectionSummaries": [],
            "keyTerms": key_terms,
            "sections": sections,
            "studyRoadmap": [
                {
                    "step": "1. Metin Kontrolü",
                    "detail": "Bu PDF büyük ölçüde görsel/tarama içeriyor olabilir. Metin kopyalanabiliyorsa metni direkt yapıştırarak çok daha detaylı özet alabilirsin.",
                }
            ],
            "reviewCards": [],
            "wordCount": word_count,
            "pageCount": page_count,
            "engine": "local",
        }

    all_toks = _tokenize(clean)
    tf = Counter(all_toks)
    max_tf = max(tf.values()) if tf else 1

    # Build strictly ordered section-by-section summaries!
    section_summaries: list[dict[str, Any]] = []
    if ordered_docs and len(ordered_docs) > 1:
        # Multi-PDF mode: preserve exact sorted PDF order (supports up to 20 PDFs cleanly)
        per_doc_limit = 3 if len(ordered_docs) <= 5 else (2 if len(ordered_docs) <= 10 else 1)
        for doc_idx, (doc_name, doc_text) in enumerate(ordered_docs, start=1):
            sub_secs = _split_into_ordered_sections(doc_text)
            if len(sub_secs) >= 2 and len(ordered_docs) <= 4:
                bullets: list[str] = []
                for sh, sb in sub_secs[:4]:
                    top_b = _rank_top_sentences(sb, tf, max_tf, limit=1)
                    if top_b:
                        bullets.append(f"[{sh}] {top_b[0]}")
                if not bullets:
                    bullets = _rank_top_sentences(doc_text, tf, max_tf, limit=per_doc_limit)
            else:
                bullets = _rank_top_sentences(doc_text, tf, max_tf, limit=per_doc_limit)
            if bullets:
                clean_label = re.sub(r"\.(pdf|txt|md)$", "", doc_name, flags=re.IGNORECASE).strip()
                section_summaries.append({
                    "order": doc_idx,
                    "heading": f"{doc_idx}. {clean_label}",
                    "bullets": bullets,
                })
    else:
        # Single-PDF mode: split by real numbered/titled chapters in exact document order!
        single_text = ordered_docs[0][1] if (ordered_docs and len(ordered_docs) == 1) else clean
        sub_secs = _split_into_ordered_sections(single_text)
        if len(sub_secs) >= 2:
            per_sec_limit = 2 if len(sub_secs) <= 6 else 1
            for s_idx, (sh, sb) in enumerate(sub_secs[:12], start=1):
                bullets = _rank_top_sentences(sb, tf, max_tf, limit=per_sec_limit)
                if bullets:
                    section_summaries.append({
                        "order": s_idx,
                        "heading": sh,
                        "bullets": bullets,
                    })

    # Flat ordered summary points (also in exact document/section order!)
    target_n = 5 if word_count < 350 else (7 if word_count < 1500 else 10)
    if section_summaries:
        summary_points = [b for sec in section_summaries for b in sec["bullets"]][:24]
        sections = [sec["heading"] for sec in section_summaries][:20]
    else:
        summary_points = _rank_top_sentences(clean, tf, max_tf, limit=target_n)

    def_sents = [s for s in sentences if any(c in s.lower() for c in _DEF_CUES) or ":" in s[:50]]
    top_terms_str = ", ".join(key_terms[:6]) if key_terms else "ana kavramlar"
    sec_preview = " → ".join(sections[:5]) if sections else "Giriş → Temel Kavramlar → Uygulama"

    study_roadmap = [
        {
            "step": "1. Bölüm Sırasını Takip Et (Temelden İleriye)",
            "detail": f"Bölüm sıran: {sec_preview}. Konular birbirinin üzerine kurulduğu için sırayı atlamadan önce temel terimleri oturt: {top_terms_str}.",
        },
        {
            "step": "2. Soru Kökündeki Anahtar Kelimeyi İlgili Bölümle Eşle",
            "detail": "Soruyu okurken hangi bölüme/kavrama ait olduğunu bul ve yukarıdaki bölüm sırasındaki ilgili özet maddesini hatırla.",
        },
        {
            "step": "3. Tanım, Fark & İstisna Noktalarına Odaklan",
            "detail": (
                f"Dokümanlarda özellikle tanım/kural içeren {len(def_sents)} kritik cümle tespit edildi. "
                "'Hangisi yanlıştır / temel farkı nedir / hangi sırayla yapılır' kalıpları genelde bu cümlelerden gelir."
            ),
        },
        {
            "step": "4. Uygulamalı / Senaryo Sorularında Adım Adım İlerle",
            "detail": "1) Verilen çıktıyı veya durumu oku → 2) Hangi bölümün konusu olduğunu belirle → 3) Emin olmadığın şıkları kavram tanımına göre ele → 4) Kalan seçenekleri nottaki kuralla doğrula.",
        },
        {
            "step": "5. Aşağıdaki Kendi Tekrar Kartlarınla Test Et",
            "detail": "Özetin altındaki kartlara bakmadan her kavramı kendi cümlelerinle 10 saniyede açıklamaya çalış; takıldığın kartı açıp nottan pekiştir.",
        },
    ]

    review_cards: list[dict[str, str]] = []
    for term in key_terms[:6]:
        t_low = term.lower()
        best_match = ""
        for s in def_sents + summary_points + sentences:
            if t_low in s.lower():
                best_match = s
                break
        if best_match:
            review_cards.append({
                "question": f"\"{term}\" bu dokümanda neyi ifade eder ve nerede kullanılır?",
                "hint": best_match,
            })

    return {
        "summaryPoints": summary_points,
        "sectionSummaries": section_summaries,
        "keyTerms": key_terms,
        "sections": sections[:20],
        "studyRoadmap": study_roadmap,
        "reviewCards": review_cards,
        "wordCount": word_count,
        "pageCount": page_count,
        "engine": "local",
    }


def _detect_ai_provider(api_key: str) -> str:
    k = (api_key or "").strip()
    if not k:
        return "none"
    if k.startswith("gsk_"):
        return "groq"
    if k.startswith("sk-"):
        return "openai"
    return "gemini"


def _call_ai_raw(prompt: str, api_key: str, timeout: float = 28.0) -> tuple[str | None, str]:
    """Calls Gemini, Groq, or OpenAI based on API key prefix. Returns (text, provider_name)."""
    key = (api_key or "").strip()
    if not key:
        return None, "local"
    prov = _detect_ai_provider(key)

    if prov == "gemini":
        for model in ("gemini-2.0-flash", "gemini-1.5-flash"):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                txt = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                if txt:
                    return txt, "gemini"
            except Exception:
                continue
        return None, "local"

    if prov == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        body = json.dumps({
            "model": "llama-3.3-70b-versatile",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.35,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            txt = data["choices"][0]["message"]["content"].strip()
            if txt:
                return txt, "groq"
        except Exception:
            return None, "local"

    if prov == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        body = json.dumps({
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.35,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            txt = data["choices"][0]["message"]["content"].strip()
            if txt:
                return txt, "openai"
        except Exception:
            return None, "local"

    return None, "local"


def _local_custom_response(user_instruction: str, local_res: dict[str, Any], clean_text: str) -> str:
    """Offline fallback when user gives a custom instruction without an AI API key."""
    inst = (user_instruction or "").strip()
    if not inst:
        return ""
    low = inst.lower()
    pts = local_res.get("summaryPoints") or []
    terms = local_res.get("keyTerms") or []
    cards = local_res.get("reviewCards") or []
    lines = [f"📌 Talimatın: \"{inst}\" (Çevrimdışı Motor — tam yapay zekâ yanıtı için sağ üstten ücretsiz Gemini/Groq API anahtarı ekleyebilirsin)\n"]
    if any(k in low for k in ("soru", "test", "sınav", "sinav", "quiz")):
        lines.append("📝 Dokümandan Çıkarılan Çalışma Soruları:")
        for idx, c in enumerate(cards[:8], start=1):
            lines.append(f"{idx}. {c.get('question', '')}\n   → İpucu: {c.get('hint', '')}")
    elif any(k in low for k in ("tanım", "tanim", "kavram", "terim", "formül", "formul")):
        lines.append("🔑 Anahtar Kavramlar & Tanımlar:")
        lines.append("• Kavramlar: " + ", ".join(terms[:12]))
        for c in cards[:6]:
            lines.append(f"• {c.get('hint', '')}")
    else:
        lines.append("⚡ Öne Çıkan Maddeler:")
        for idx, p in enumerate(pts[:8], start=1):
            lines.append(f"{idx}. {p}")
    return "\n".join(lines).strip()


def _try_ai_enhance(title: str, clean_text: str, api_key: str, user_instruction: str = "") -> dict[str, Any] | None:
    """AI summarization supporting Gemini, Groq, and OpenAI with custom user instructions."""
    key = (api_key or "").strip()
    if not key:
        return None
    excerpt = clean_text[:30000]
    inst = (user_instruction or "").strip()
    inst_block = (
        f"\n\nKULLANICININ ÖZEL TALİMATI (BUNU BİREBİR UYGULA VE 'aiCustomResponse' ALANINA DETAYLI YAZ):\n{inst}\n"
        if inst else
        "\n\n'aiCustomResponse' alanına kullanıcının en hızlı şekilde konuyu kavraması için net bir özet giriş paragrafı yaz.\n"
    )
    prompt = (
        "Sen güçlü bir Türkçe yapay zekâ ders/PDF asistanısın. Kullanıcının yüklediği PDF/doküman metnini BÖLÜM SIRASINI BOZMADAN "
        "analiz et ve SADECE geçerli bir JSON döndür (markdown kod bloğu olmadan):\n"
        '{"aiCustomResponse": "Kullanıcının özel talimatına göre hazırlanmış eksiksiz Türkçe yanıt (maddeli/okunaklı)", '
        '"sectionSummaries": [{"order": 1, "heading": "1. Bölüm Başlığı", "bullets": ["kısa madde 1", "kısa madde 2"]}], '
        '"summaryPoints": ["madde 1", ... (bölüm sırasına göre 5-8 kısa ve net özet maddesi)], '
        '"keyTerms": ["kavram1", ... (en fazla 10 anahtar terim)], '
        '"sections": ["başlık1", ... (bölüm sırasına göre ana konu başlıkları)], '
        '"studyRoadmap": [{"step": "1. Adım başlığı", "detail": "Sorularda nasıl ilerlemeli, nelere dikkat etmeli"}], '
        '"reviewCards": [{"question": "Kendini test sorusu", "hint": "Kısa açıklayıcı ipucu"}]}'
        f"{inst_block}\nDoküman Adı: {title}\n\nMetin:\n{excerpt}"
    )
    text_out, prov = _call_ai_raw(prompt, key, timeout=30.0)
    if not text_out:
        return None
    try:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text_out, flags=re.DOTALL).strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed.get("summaryPoints"), list) and parsed["summaryPoints"]:
            parsed["engine"] = prov
            return parsed
    except Exception:
        # If AI returned plain text instead of strict JSON, still preserve it as aiCustomResponse!
        return {"aiCustomResponse": text_out, "engine": prov}
    return None


class StudyAssistantManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _summaries_path()
        self._ai_path = _ai_cfg_path()
        self._history: list[dict[str, Any]] = self._load_history()
        self._gemini_key: str = self._load_ai_key()

    def _load_history(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, list):
                    return d
        except Exception:
            pass
        return []

    def _save_history(self) -> None:
        with self._lock:
            payload = json.dumps(self._history[:25], ensure_ascii=False, indent=2)
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _load_ai_key(self) -> str:
        try:
            if self._ai_path.is_file():
                d = json.loads(self._ai_path.read_text(encoding="utf-8"))
                return str(d.get("geminiApiKey", "")).strip()
        except Exception:
            pass
        return ""

    def set_ai_key(self, api_key: str) -> dict[str, Any]:
        clean = (api_key or "").strip()
        with self._lock:
            self._gemini_key = clean
        try:
            self._ai_path.write_text(json.dumps({"geminiApiKey": clean}, indent=2), encoding="utf-8")
        except Exception:
            pass
        return {"ok": True, "hasAiKey": bool(clean), "aiProvider": _detect_ai_provider(clean)}

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "hasAiKey": bool(self._gemini_key),
                "aiProvider": _detect_ai_provider(self._gemini_key),
                "items": [{k: v for k, v in x.items() if k != "sourceText"} for x in self._history],
            }

    def summarize_payload(
        self,
        filename: str = "",
        pdf_base64: str = "",
        raw_text: str = "",
        files: list[dict[str, Any]] | None = None,
        sort_mode: str = "manual",
        ai_prompt: str = "",
    ) -> dict[str, Any]:
        items_in: list[dict[str, Any]] = []
        if isinstance(files, list) and files:
            items_in = files[:20]
        elif pdf_base64 or raw_text:
            items_in = [{"filename": filename or "Ders Notu", "pdfBase64": pdf_base64, "rawText": raw_text}]

        if not items_in:
            return {"ok": False, "error": "Özetlemek için en az 1 PDF veya metin ekle."}

        # Extract each uploaded document first, then sort naturally by Chapter/Week/Section order!
        parsed_docs: list[dict[str, Any]] = []
        total_pages = 0

        for idx, item in enumerate(items_in, start=1):
            fname = str(item.get("filename") or f"Belge {idx}").strip()
            b64_raw = str(item.get("pdfBase64") or "").strip()
            txt_raw = str(item.get("rawText") or "").strip()

            extracted = txt_raw
            p_cnt = 1
            pdf_bytes: bytes | None = None
            if b64_raw:
                try:
                    b64 = b64_raw.split(",", 1)[-1]
                    pdf_bytes = base64.b64decode(b64)
                    if len(pdf_bytes) > 25 * 1024 * 1024:
                        return {"ok": False, "error": f"{fname} 25 MB'dan büyük."}
                    extracted, p_cnt = extract_text_from_pdf(pdf_bytes)
                except Exception as exc:
                    return {"ok": False, "error": f"{fname} okunamadı: {exc}"}

            total_pages += max(1, p_cnt)
            cleaned_one = _clean_text(extracted)
            parsed_docs.append({
                "origIdx": idx,
                "filename": fname,
                "text": cleaned_one,
                "pdfBytes": pdf_bytes,
                "sortKey": _extract_order_number(fname, cleaned_one),
            })

        # Respect explicit sortMode ("auto" = sort by chapter/week number, "manual" = keep user's exact list order!)
        if len(parsed_docs) > 1 and (sort_mode or "manual").lower() == "auto":
            parsed_docs.sort(key=lambda d: (d["sortKey"], d["origIdx"]))

        combined_chunks: list[str] = []
        source_names: list[str] = []
        pdf_blobs: list[bytes] = []
        ordered_docs: list[tuple[str, str]] = []

        for ord_idx, d in enumerate(parsed_docs, start=1):
            source_names.append(d["filename"])
            if d["pdfBytes"] is not None:
                pdf_blobs.append(d["pdfBytes"])
            if d["text"]:
                ordered_docs.append((d["filename"], d["text"]))
                if len(parsed_docs) > 1:
                    combined_chunks.append(f"Bölüm {ord_idx} — {d['filename']}\n{d['text']}")
                else:
                    combined_chunks.append(d["text"])

        if raw_text and isinstance(files, list) and files:
            extra_clean = _clean_text(raw_text)
            if extra_clean:
                combined_chunks.append(extra_clean)
                ordered_docs.append(("Ek Not", extra_clean))

        clean = _clean_text("\n\n".join(combined_chunks))
        if len(clean) < 25:
            return {
                "ok": False,
                "error": "PDF'lerden yeterli metin okunamadı (taranmış resim PDF olabilir). Metni kopyalayıp kutuya yapıştırabilirsin.",
            }

        if len(source_names) == 1:
            title = source_names[0]
        else:
            short_first = source_names[0].rsplit(".", 1)[0][:26]
            title = f"{len(source_names)} PDF Birleşimi ({short_first} + {len(source_names) - 1} dosya)"

        with self._lock:
            gkey = self._gemini_key

        clean_prompt = (ai_prompt or "").strip()[:1200]
        local_res = _local_summarize_and_guide(title, clean, total_pages, ordered_docs=ordered_docs)
        ai_res = _try_ai_enhance(title, clean, gkey, user_instruction=clean_prompt) if gkey else None
        merged = {**local_res, **(ai_res or {})}
        if clean_prompt and not merged.get("aiCustomResponse"):
            merged["aiCustomResponse"] = _local_custom_response(clean_prompt, local_res, clean)
        merged["wordCount"] = len(clean.split())
        merged["pageCount"] = total_pages
        merged["aiPrompt"] = clean_prompt

        entry_id = uuid.uuid4().hex[:10]
        has_merged_pdf = False
        if len(pdf_blobs) >= 2:
            out_pdf = _merged_pdf_dir() / f"merged_{entry_id}.pdf"
            has_merged_pdf = merge_pdf_bytes_to_file(pdf_blobs, out_pdf)

        entry = {
            "id": entry_id,
            "title": title,
            "fileCount": len(source_names),
            "sourceFiles": source_names,
            "hasMergedPdf": has_merged_pdf,
            "createdAt": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
            "sourceText": clean[:40000],
            "aiChat": [],
            **merged,
        }
        with self._lock:
            self._history.insert(0, entry)
            self._history = self._history[:25]
        self._save_history()
        public_entry = {k: v for k, v in entry.items() if k != "sourceText"}
        return {"ok": True, "entry": public_entry, **self.get_snapshot()}

    def ask_entry(self, entry_id: str, question: str) -> dict[str, Any]:
        """Follow-up AI instruction / question on an already uploaded PDF without re-uploading."""
        q = (question or "").strip()[:1200]
        if not q:
            return {"ok": False, "error": "AI'ya ne yapmasını istediğini yaz!"}
        with self._lock:
            entry = next((x for x in self._history if x.get("id") == entry_id), None)
            gkey = self._gemini_key
        if not entry:
            return {"ok": False, "error": "PDF kaydı bulunamadı."}

        src_text = str(entry.get("sourceText") or "")
        if not src_text:
            src_text = "\n".join(entry.get("summaryPoints") or [])
        title = str(entry.get("title") or "PDF")

        if gkey:
            full_prompt = (
                "Sen Türkçe bir PDF yapay zekâ asistanısın. Aşağıdaki PDF içeriğine dayanarak kullanıcının isteğini "
                "eksiksiz, net ve okunaklı şekilde yerine getir.\n\n"
                f"Doküman: {title}\n"
                f"Kullanıcı İsteği: {q}\n\n"
                f"PDF Metni:\n{src_text[:30000]}"
            )
            ans, prov = _call_ai_raw(full_prompt, gkey, timeout=28.0)
            if not ans:
                ans = "AI servisine ulaşılamadı (API anahtarını veya internet bağlantını kontrol et)."
        else:
            prov = "local"
            ans = _local_custom_response(q, entry, src_text)

        msg_item = {
            "prompt": q,
            "answer": ans,
            "engine": prov,
            "at": datetime.datetime.now().strftime("%H:%M"),
        }
        with self._lock:
            chat = list(entry.get("aiChat") or [])
            chat.append(msg_item)
            entry["aiChat"] = chat[-15:]
        self._save_history()
        public_entry = {k: v for k, v in entry.items() if k != "sourceText"}
        return {"ok": True, "reply": msg_item, "entry": public_entry, **self.get_snapshot()}

    def get_merged_pdf_path(self, entry_id: str) -> Path | None:
        safe = re.sub(r"[^a-zA-Z0-9_-]", "", entry_id or "")
        if not safe:
            return None
        p = _merged_pdf_dir() / f"merged_{safe}.pdf"
        return p if p.is_file() else None

    def delete_entry(self, entry_id: str) -> dict[str, Any]:
        p = self.get_merged_pdf_path(entry_id)
        if p:
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass
        with self._lock:
            self._history = [x for x in self._history if x.get("id") != entry_id]
        self._save_history()
        return {"ok": True, **self.get_snapshot()}


STUDY_HELPER = StudyAssistantManager()
