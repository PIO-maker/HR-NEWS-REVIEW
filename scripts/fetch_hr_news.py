import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))

# 단독 'HR' 키워드를 제외하여 의약뉴스(HR+), 심박수(HR), 홈런(HR) 등 오탐 기사 유입을 원천 차단
RSS_URLS = [
    (
        "https://news.google.com/rss/search"
        "?q=%28%EC%9D%B8%EC%82%AC%EB%85%B8%EB%AC%B4+OR+%EA%B7%BC%EB%A1%9C%EA%B8%B0%EC%A4%80%EB%B2%95+OR+%EA%B3%A0%EC%9A%A9%EB%85%B8%EB%8F%99%EB%B6%80+OR+%EC%9E%84%EA%B8%88%EC%B2%B4%EB%B6%88+OR+%EC%A7%81%EC%9E%A5%EB%82%B4%EA%B4%B4%EB%A1%AD%ED%9E%98+OR+%EB%85%B8%EB%8F%99%EB%B2%95+OR+%EC%B1%84%EC%9A%A9+OR+HRD+OR+HRM+OR+HRBP+OR+%22HR%ED%85%8C%ED%81%AC%22%29+when:2d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
    (
        "https://news.google.com/rss/search"
        "?q=site%3Aworklaw.co.kr+when:2d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
]

# 비관련 오탐 기사 차단용 키워드 / 언론사
EXCLUDE_KEYWORDS = [
    "hr+", "hr-", "her2", "호르몬", "유방암", "항암", "임상", "의약", "제약",
    "신약", "환자", "치료제", "바이오", "수술", "의학", "학회", "심장", "혈압",
    "심박", "heart rate", "hrv", "홈런", "home run", "인사동", "전시회",
    "화장품", "뷰티", "식약처", "fda", "에이치알+",
]

EXCLUDE_SOURCES = [
    "의약뉴스", "메디팜", "메디컬투데이", "팜뉴스", "히트뉴스", "약업신문",
    "청년의사", "의학신문", "메디게이트", "헬스조선", "코메디닷컴", "바이오스펙테이터",
    "약사공론", "데일리팜", "메디파나", "후생신보", "스포츠서울", "스포츠조선",
]

# 실제 인사·노무 관련성 검증용 필수 키워드 (제목에 1개 이상 포함되거나 전문 채널이어야 수집)
REQUIRED_HR_KEYWORDS = [
    "인사", "노무", "근로", "노동", "고용", "채용", "취업", "임금", "연봉",
    "급여", "수당", "퇴직", "연차", "휴가", "육아휴직", "해고", "징계",
    "노조", "노사", "교섭", "임단협", "파업", "산재", "중대재해", "산업안전",
    "위험성평가", "최저임금", "통상임금", "포괄임금", "성과급", "임금피크",
    "정년", "괴롭힘", "성희롱", "성차별", "구조조정", "희망퇴직", "조직문화",
    "인재", "성과평가", "hrd", "hrm", "hrbp", "hr테크", "chro", "근태",
    "고용노동부", "노동위", "근로기준법", "남녀고용평등법", "산안법", "노란봉투법",
]

TRUSTED_DOMAINS_OR_SOURCES = [
    "worklaw.co.kr", "월간노동법률", "노동법률", "매일노동뉴스", "고용노동부",
]

RULES = [
    ("노무사건", ["임금체불", "부당해고", "직장내괴롭힘", "괴롭힘", "산재", "중대재해", "노동위원회", "성희롱", "성추행", "체불", "기소", "구속", "검찰"]),
    ("법령·제도", ["근로기준법", "고용노동부", "시행령", "개정", "감독관", "육아휴직", "연차", "산안법", "위험성평가", "기간제", "근로자추정제"]),
    ("보상·근로시간", ["임금", "최저임금", "통상임금", "포괄임금", "성과급", "연장근로", "주52시간", "퇴직금", "퇴직연금", "임금피크", "보상휴가"]),
    ("판례·분쟁", ["법원", "판결", "대법원", "노동위", "노조", "파업", "성차별", "징계", "민주노총", "임단협", "교섭"]),
    ("HR테크·AI", ["AI", "인공지능", "HR테크", "HRD", "HRM", "자동화", "데이터", "플랫폼"]),
    ("조직·인재", ["조직문화", "구조조정", "희망퇴직", "성과관리", "리더십", "온보딩", "정년", "임원인사", "승진"]),
    ("채용·시장", ["채용", "구직", "일자리", "신입", "경력직", "고용률", "취업자", "구인"]),
]


def is_relevant_hr_article(title: str, source: str, link: str) -> bool:
    t_low = title.lower()
    s_low = source.lower()
    l_low = link.lower()

    # 1) 오탐 언론사/키워드 즉시 제외
    if any(bad in s_low for bad in EXCLUDE_SOURCES):
        return False
    if any(bad in t_low for bad in EXCLUDE_KEYWORDS):
        return False

    # 2) 신뢰 전문 채널은 통과
    if any(td in s_low or td in l_low for td in TRUSTED_DOMAINS_OR_SOURCES):
        return True

    # 3) 일반 매체는 제목에 실제 인사·노무 핵심 키워드가 있어야 통과
    return any(kw in t_low for kw in REQUIRED_HR_KEYWORDS)


def classify(text: str):
    lowered = text.lower()
    for cat, kws in RULES:
        matched = [k for k in kws if k.lower() in lowered]
        if matched:
            return cat, matched[:4]
    return "법령·제도", ["인사노무", "고용노동"]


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
    scraped_date_str = window_end.strftime("%Y-%m-%d")
    print(f"Collecting articles from {window_start.isoformat()} to {window_end.isoformat()} (scrapedDate={scraped_date_str})")

    existing_articles = load_existing_articles("articles.json")
    seen_keys = {
        (a.get("url") or f"{a.get('date')}|{a.get('title')}").strip()
        for a in existing_articles
    }

    all_items = []
    for rss_url in RSS_URLS:
        try:
            req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
            xml_data = urllib.request.urlopen(req, timeout=20).read()
            root = ET.fromstring(xml_data)
            all_items.extend(root.findall("./channel/item"))
        except Exception as e:
            print(f"RSS fetch warning ({rss_url}): {e}")

    candidates = []
    for item in all_items:
        raw_title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "뉴스").strip()
        title = re.sub(r"\s*-\s*" + re.escape(source) + r"$", "", raw_title).strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = item.findtext("pubDate") or ""

        if not title:
            continue

        # 의약(HR+) 등 비관련 기사 필터링
        if not is_relevant_hr_article(title, source, link):
            print(f"Skipped non-HR article: [{source}] {title}")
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
        pub_date_str = dt_kst.strftime("%Y-%m-%d")
        time_str = dt_kst.strftime("%H:%M")

        candidates.append((dt_kst, {
            "id": f"art-{scraped_date_str.replace('-', '')}-{len(candidates)+1}",
            "title": title,
            "source": f"{source} ({time_str})",
            "date": pub_date_str,
            "scrapedDate": scraped_date_str,
            "category": cat,
            "tags": tags,
            "summary": f"[{window_start.strftime('%m/%d 07:00')}~{window_end.strftime('%m/%d 07:00')} 스크랩] {source}에서 {pub_date_str} {time_str}에 보도된 '{title}' 관련 HR·노무 기사입니다.",
            "url": link,
            "reviewed": False,
            "bookmarked": False,
            "memo": "",
        }))

    candidates.sort(key=lambda x: x[0], reverse=True)
    new_articles = [item for _, item in candidates[:10]]

    if new_articles:
        merged = new_articles + existing_articles
        merged.sort(key=lambda a: (a.get("scrapedDate") or a.get("date", ""), a.get("date", "")), reverse=True)
        with open("articles.json", "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        print(f"Added {len(new_articles)} new articles (scrapedDate={scraped_date_str}). Total: {len(merged)}")
    else:
        print("No new articles matched the 24h window; keeping existing articles.json")


if __name__ == "__main__":
    main()
