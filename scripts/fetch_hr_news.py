import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
RSS_URL = (
    "https://news.google.com/rss/search"
    "?q=%28HR+OR+%EC%9D%B8%EC%82%AC%EB%85%B8%EB%AC%B4+OR+%EA%B7%BC%EB%A1%9C%EA%B8%B0%EC%A4%80%EB%B2%95+OR+%EA%B3%A0%EC%9A%A9%EB%85%B8%EB%8F%99%EB%B6%80%29+when:2d"
    "&hl=ko&gl=KR&ceid=KR:ko"
)

RULES = [
    ("법령·제도", ["근로기준법", "고용노동부", "시행령", "개정", "감독관", "육아휴직", "연차", "산안법", "위험성평가", "기간제"]),
    ("보상·근로시간", ["임금", "최저임금", "통상임금", "포괄임금", "성과급", "연장근로", "주52시간", "퇴직금", "임금피크"]),
    ("판례·분쟁", ["법원", "판결", "대법원", "노동위", "부당해고", "노조", "파업", "성차별", "징계", "민주노총"]),
    ("HR테크·AI", ["AI", "인공지능", "HR테크", "자동화", "데이터", "플랫폼"]),
    ("조직·인재", ["조직문화", "구조조정", "희망퇴직", "성과관리", "리더십", "온보딩"]),
    ("채용·시장", ["채용", "구직", "일자리", "신입", "경력직", "고용률"]),
]


def classify(text: str):
    lowered = text.lower()
    for cat, kws in RULES:
        matched = [k for k in kws if k.lower() in lowered]
        if matched:
            return cat, matched[:4]
    return "법령·제도", ["HR", "노무"]


def get_24h_window(now_kst: datetime):
    # 기준 시각: 매일 오전 7시 (KST) -> 전일 07:00 KST ~ 당일 07:00 KST (24시간)
    window_end = now_kst.replace(hour=7, minute=0, second=0, microsecond=0)
    if now_kst < window_end:
        window_end -= timedelta(days=1)
    window_start = window_end - timedelta(hours=24)
    return window_start, window_end


def load_existing_articles(path: str):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def main():
    now_kst = datetime.now(KST)
    window_start, window_end = get_24h_window(now_kst)
    print(f"Collecting articles from {window_start.isoformat()} to {window_end.isoformat()}")

    existing_articles = load_existing_articles("articles.json")
    seen_keys = {
        (a.get("url") or f"{a.get('date')}|{a.get('title')}").strip()
        for a in existing_articles
    }

    req = urllib.request.Request(RSS_URL, headers={"User-Agent": "Mozilla/5.0"})
    xml_data = urllib.request.urlopen(req, timeout=20).read()
    root = ET.fromstring(xml_data)

    candidates = []
    for item in root.findall("./channel/item"):
        raw_title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "뉴스").strip()
        title = re.sub(r"\s*-\s*" + re.escape(source) + r"$", "", raw_title).strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = item.findtext("pubDate") or ""

        if not title:
            continue

        try:
            dt_kst = parsedate_to_datetime(pub_raw).astimezone(KST)
        except Exception:
            continue

        if not (window_start <= dt_kst < window_end):
            continue

        key = link or f"{dt_kst.strftime('%Y-%m-%d')}|{title}"
        if key in seen_keys:
            continue
        seen_keys.add(key)

        cat, tags = classify(title)
        date_str = dt_kst.strftime("%Y-%m-%d")
        time_str = dt_kst.strftime("%H:%M")

        candidates.append((dt_kst, {
            "id": f"art-{dt_kst.strftime('%Y%m%d%H%M')}-{len(candidates)+1}",
            "title": title,
            "source": f"{source} ({time_str})",
            "date": date_str,
            "category": cat,
            "tags": tags,
            "summary": f"[{window_start.strftime('%m/%d 07:00')}~{window_end.strftime('%m/%d 07:00')} 취합] {source}에서 {date_str} {time_str}에 보도된 '{title}' 관련 HR·노무 기사입니다.",
            "url": link,
            "reviewed": False,
            "bookmarked": False,
            "memo": "",
        }))

    candidates.sort(key=lambda x: x[0], reverse=True)
    new_articles = [item for _, item in candidates[:10]]

    if new_articles:
        merged = new_articles + existing_articles
        merged.sort(key=lambda a: a.get("date", ""), reverse=True)
        with open("articles.json", "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        print(f"Added {len(new_articles)} new articles. Total: {len(merged)}")
    else:
        print("No new articles matched the 24h window; keeping existing articles.json")


if __name__ == "__main__":
    main()
