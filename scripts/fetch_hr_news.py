import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))

# 기업 HR·노무 실무 핵심 키워드 중심 RSS 쿼리 (단독 'HR' 제외)
RSS_URLS = [
    (
        "https://news.google.com/rss/search"
        "?q=%28%EA%B7%BC%EB%A1%9C%EA%B8%B0%EC%A4%80%EB%B2%95+OR+%EA%B3%A0%EC%9A%A9%EB%85%B8%EB%8F%99%EB%B6%80+OR+%ED%86%B5%EC%83%81%EC%9E%84%EA%B8%88+OR+%ED%8F%AC%EA%B4%84%EC%9E%84%EA%B8%88+OR+%EC%9E%84%EA%B8%88%EC%B2%B4%EB%B6%88+OR+%EC%A7%81%EC%9E%A5%EB%82%B4%EA%B4%B4%EB%A1%AD%ED%9E%98+OR+%EC%B7%A8%EC%97%85%EA%B7%9C%EC%B9%99+OR+%EC%A0%95%EB%85%84%EC%97%B0%EC%9E%A5+OR+%ED%9D%AC%EB%A7%9D%ED%87%B4%EC%A7%81+OR+%EC%9E%84%EB%8B%A8%ED%98%91%29+when:2d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
    (
        "https://news.google.com/rss/search"
        "?q=%28%EC%97%B0%EB%B4%89+%EB%8F%99%EA%B2%B0+OR+%EC%9D%B8%EB%A0%A5+%EB%B9%BC%EA%B0%80%EA%B8%B0+OR+%EC%9D%B8%EB%A0%A5+%EC%9E%AC%ED%8E%B8+OR+%EB%B3%B5%EC%A7%80%ED%8F%AC%EC%9D%B8%ED%8A%B8+OR+%EC%97%B0%EB%A7%90%EC%A0%95%EC%82%B0+OR+%EC%84%B8%EC%95%A1%EA%B3%B5%EC%A0%9C+OR+%ED%87%B4%EC%A7%81%EC%97%B0%EA%B8%88+OR+%EC%9C%A1%EC%95%84%ED%9C%B4%EC%A7%81+OR+%EC%A1%B0%EC%A7%81%EA%B0%9C%ED%8E%B8+OR+%EC%82%AC%EB%AA%85+%EB%B3%80%EA%B2%BD%29+when:2d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
    (
        "https://news.google.com/rss/search"
        "?q=%28%EC%9D%B8%EC%82%AC%EB%85%B8%EB%AC%B4+OR+%EC%B1%84%EC%9A%A9%EB%8F%99%ED%96%A5+OR+%EC%A4%91%EB%8C%80%EC%9E%AC%ED%95%B4%EC%B2%98%EB%B2%8C%EB%B2%95+OR+%EC%A4%91%EB%8C%80%EC%9E%AC%ED%95%B4+OR+%EC%82%B0%EC%9E%AC+OR+%EC%82%B0%EC%97%85%EC%95%88%EC%A0%84+OR+HRD+OR+HRM+OR+%22HR%ED%85%8C%ED%81%AC%22+OR+%22AI+%EC%B1%84%EC%9A%A9%22%29+when:2d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
    (
        "https://news.google.com/rss/search"
        "?q=site%3Aworklaw.co.kr+when:3d"
        "&hl=ko&gl=KR&ceid=KR:ko"
    ),
]

# 비관련 오탐 기사 차단 (의약뉴스 HR+ 등)
EXCLUDE_MEDICAL_SPORTS = [
    "hr+", "hr-", "her2", "호르몬", "유방암", "항암", "임상", "의약", "제약",
    "신약", "환자", "치료제", "바이오", "수술", "의학", "심장", "혈압",
    "심박", "heart rate", "hrv", "홈런", "home run", "인사동", "전시회",
    "화장품", "뷰티", "식약처", "fda", "에이치알+",
]

# 기업 인사·노무 담당자에게 실익이 낮은 지방의회 촉구·워크숍·단순 행사성 기사 차단
EXCLUDE_LOW_VALUE = [
    "시의회", "구의회", "군의회", "도의회", "결의안", "건의안", "촉구", "5분발언",
    "시정질문", "도정질문", "논평", "규탄", "기자회견",
    "워크숍", "워크샵", "간담회", "협약식", "업무협약", "mou", "발대식",
    "출범식", "기념식", "시상식", "표창", "수상", "위촉", "성료", "현판식",
    "봉사활동", "기부", "나눔", "캠페인", "포토", "화보", "주요일정", "부고", "동정",
    "오늘의 주요일정", "인사발령", "[부고]", "[동정]", "[포토]", "[화보]",
]

EXCLUDE_SOURCES = [
    "의약뉴스", "메디팜", "메디컬투데이", "팜뉴스", "히트뉴스", "약업신문",
    "청년의사", "의학신문", "메디게이트", "헬스조선", "코메디닷컴", "바이오스펙테이터",
    "약사공론", "데일리팜", "메디파나", "후생신보", "스포츠서울", "스포츠조선",
]

# 기업 실무 영향도가 높은 핵심 키워드 가중치
HIGH_IMPACT_WEIGHTS = {
    "대법원": 5, "판결": 4, "선고": 4, "행정해석": 5, "지도지침": 5, "시행": 4,
    "개정안": 3, "근로기준법": 4, "남녀고용평등법": 4, "산안법": 4, "중대재해처벌법": 4, "중대재해": 4, "산재": 3,
    "통상임금": 5, "포괄임금": 5, "임금체불": 4, "최저임금": 4, "퇴직금": 4,
    "퇴직연금": 4, "성과급": 3, "임금피크": 4, "취업규칙": 5, "근로감독": 4,
    "부당해고": 4, "직장내괴롭힘": 4, "괴롭힘": 3, "징계": 3, "정년연장": 4,
    "희망퇴직": 3, "구조조정": 3, "연차": 3, "휴게시간": 4, "육아휴직": 4,
    "근로시간": 4, "주52시간": 4, "임단협": 3, "ai": 2, "채용": 2, "노란봉투법": 4, "연봉 동결": 5, "희망퇴직": 5, "인력 재편": 4, "인력 빼가기": 4, "복지포인트": 5, "연말정산": 4, "세액공제": 4, "조직개편": 4, "무죄": 4, "사명 변경": 2,
}

REQUIRED_HR_KEYWORDS = [
    "인사", "노무", "근로", "노동", "고용", "채용", "취업", "임금", "연봉",
    "급여", "수당", "퇴직", "연차", "휴가", "육아휴직", "해고", "징계",
    "노조", "노사", "교섭", "임단협", "파업", "산재", "중대재해", "산업안전",
    "위험성평가", "최저임금", "통상임금", "포괄임금", "성과급", "임금피크",
    "정년", "괴롭힘", "성희롱", "성차별", "구조조정", "희망퇴직", "조직문화",
    "인재", "성과평가", "hrd", "hrm", "hrbp", "hr테크", "chro", "근태",
    "고용노동부", "노동위", "근로기준법", "남녀고용평등법", "산안법", "노란봉투법",
    "취업규칙", "대법원", "판결", "복지포인트", "연말정산", "세액공제", "연봉 동결", "인력 재편", "인력 빼가기", "조직개편", "사명",
]

PREFERRED_SOURCES = [
    "월간노동법률", "노동법률", "worklaw", "고용노동부", "대한민국 정책브리핑",
    "매일노동뉴스", "연합뉴스", "뉴시스", "뉴스1", "한국경제", "매일경제",
    "조선비즈", "머니투데이", "서울경제", "파이낸셜뉴스", "동아일보",
    "조선일보", "중앙일보", "전자신문", "한겨레", "경향신문",
]

RULES = [
    ("조직·인재", ["희망퇴직", "구조조정", "인력재편", "인력 재편", "조직개편", "사명 변경", "임원인사", "승진", "조직문화", "성과관리", "리더십", "온보딩"]),
    ("노무사건", ["임금체불", "부당해고", "직장내괴롭힘", "직장 내 괴롭힘", "괴롭힘", "산재", "중대재해", "산업안전", "노동위원회", "성희롱", "성추행", "체불", "기소", "구속", "검찰"]),
    ("판례·분쟁", ["대법원", "법원", "판결", "선고", "무죄", "노란봉투법", "원하청", "노동위", "노조", "파업", "성차별", "징계", "민주노총", "임단협", "교섭"]),
    ("법령·제도", ["근로기준법", "고용노동부", "시행령", "개정", "감독관", "육아휴직", "연차", "산안법", "위험성평가", "기간제", "근로자추정제", "행정해석", "정년연장", "정년", "연말정산", "세액공제"]),
    ("보상·근로시간", ["통상임금", "포괄임금", "최저임금", "성과급", "연장근로", "주52시간", "퇴직금", "퇴직연금", "임금피크", "보상휴가", "휴게시간", "복지포인트", "연봉 동결", "임금"]),
    ("HR테크·AI", ["AI", "인공지능", "HR테크", "HRD", "HRM", "자동화", "데이터", "플랫폼"]),
    ("채용·시장", ["채용", "구직", "일자리", "신입", "경력직", "고용률", "취업자", "구인", "인력 빼가기", "인재유출"]),
]

# 핵심 이슈 중복 판정 및 1일 1건 상한 적용용 토픽 키워드
ISSUE_TOPICS = [
    "희망퇴직", "정년연장", "임금체불", "통상임금", "포괄임금", "직장내괴롭힘",
    "괴롭힘", "중대재해", "산재", "복지포인트", "연말정산", "세액공제",
    "연봉동결", "퇴직연금", "노란봉투법", "임단협", "육아휴직", "최저임금",
    "부당해고", "사명변경", "임원인사",
]


def strip_html(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def normalize_title_text(title: str) -> str:
    txt = re.sub(r"\[[^\]]+\]|\([^\)]+\)", " ", title.lower())
    # 자주 띄어쓰기가 갈리는 핵심 복합어 통일
    phrase_map = [
        ("직장 내 괴롭힘", "직장내괴롭힘"),
        ("연봉 동결", "연봉동결"),
        ("인력 재편", "인력재편"),
        ("사명 변경", "사명변경"),
        ("사명 바꾼다", "사명변경"),
        ("특별 퇴직금", "특별퇴직금"),
        ("중대재해처벌법", "중대재해"),
        ("정년 연장", "정년연장"),
        ("임금 체불", "임금체불"),
        ("임원 인사", "임원인사"),
        ("퇴직 연금", "퇴직연금"),
        ("복지 포인트", "복지포인트"),
    ]
    for src, dst in phrase_map:
        txt = txt.replace(src, dst)
    return txt


def tokenize_title(title: str) -> set:
    cleaned = normalize_title_text(title)
    cleaned = re.sub(r"[^가-힣a-z0-9\s]", " ", cleaned)
    stopwords = {
        "관련", "위한", "대해", "통해", "오늘", "내년", "올해", "기사", "단독",
        "속보", "뉴스", "실시", "신청", "접수", "대상", "직원", "발표", "추진",
        "확대", "속도", "최대", "지급", "종합", "결산", "가능", "예정", "전년",
        "기준", "이상", "이하", "미만", "개시", "돌입", "본격", "본격화",
    }
    return {w for w in cleaned.split() if len(w) >= 2 and w not in stopwords}


def extract_issue_topics(title: str) -> set:
    norm = normalize_title_text(title).replace(" ", "")
    return {kw for kw in ISSUE_TOPICS if kw in norm}


def is_similar_title(t1: str, t2: str) -> bool:
    a = tokenize_title(t1)
    b = tokenize_title(t2)
    if not a or not b:
        return False
    common = a & b
    union = a | b
    jaccard = len(common) / len(union) if union else 0.0
    if jaccard >= 0.34:
        return True
    # 핵심 토픽(희망퇴직, 정년연장 등)이 겹치고 추가 단어(기업명·은행권·수치 등)도 1개 이상 겹치면 동일 이슈로 판정
    topics1 = extract_issue_topics(t1)
    topics2 = extract_issue_topics(t2)
    shared_topics = topics1 & topics2
    if shared_topics and len(common) >= 2:
        return True
    return False

def is_relevant_corporate_hr(title: str, source: str, link: str) -> bool:
    t_low = title.lower()
    s_low = source.lower()
    l_low = link.lower()

    if any(bad in s_low for bad in EXCLUDE_SOURCES):
        return False
    if any(bad in t_low for bad in EXCLUDE_MEDICAL_SPORTS):
        return False
    if any(noise in t_low for noise in EXCLUDE_LOW_VALUE):
        return False

    if any(td in s_low or td in l_low for td in ("worklaw.co.kr", "월간노동법률", "노동법률", "moel.go.kr")):
        return True

    return any(kw in t_low for kw in REQUIRED_HR_KEYWORDS)


def score_article(title: str, source: str) -> int:
    t_low = title.lower()
    s_low = source.lower()
    score = 0
    for kw, w in HIGH_IMPACT_WEIGHTS.items():
        if kw in t_low:
            score += w
    if any(ps in s_low for ps in PREFERRED_SOURCES):
        score += 5
    if any(major in s_low for major in ("연합뉴스", "뉴시스", "뉴스1", "한국경제", "매일경제", "조선일보", "중앙일보", "동아일보", "서울경제", "머니투데이", "월간노동법률", "노동법률", "고용노동부")):
        score += 2
    return score


def classify(text: str):
    lowered = text.lower()
    for cat, kws in RULES:
        matched = [k for k in kws if k.lower() in lowered]
        if matched:
            return cat, matched[:4]
    return "법령·제도", ["인사노무", "고용노동"]


def build_rule_bullets(title: str, description: str, source: str, pub_date: str, category: str, tags: list):
    desc_clean = strip_html(description)
    desc_clean = re.sub(r"\s*[-·|]\s*" + re.escape(source) + r"\s*$", "", desc_clean).strip()
    bullets = []
    if desc_clean and desc_clean != title:
        sents = re.split(r"(?<=[다요음함됨임\.])\s+", desc_clean)
        for s in sents:
            s = s.strip().rstrip(".")
            if len(s) >= 14 and s != title and s not in bullets:
                bullets.append(s)
            if len(bullets) >= 3:
                break
    if not bullets:
        bullets.append(f"{title} ({source}, {pub_date} 보도)")
    return bullets[:3]


def summarize_with_gemini(candidates: list, api_key: str):
    """GEMINI_API_KEY가 GitHub Secret에 등록된 경우: 중복 제거 + 실무 중심 선별 + 3~4불릿 요약 생성"""
    if not api_key or not candidates:
        return None
    compact = [
        {"idx": i, "title": c["title"], "source": c["source"], "date": c["date"], "desc": strip_html(c["raw_desc"])[:700]}
        for i, c in enumerate(candidates[:35])
    ]
    prompt = (
        "당신은 기업 HR·노무 팀장입니다. 아래 후보 기사 목록에서 일반 기업의 인사·노무 담당자가 반드시 챙겨야 할 "
        "중요 기사 최대 10건만 엄선하고, 요약만 읽어도 기사 전체를 파악할 수 있도록 정리하세요.\n"
        "규칙:\n"
        "1) 지방의회 촉구, 워크숍, 시상식, MOU, 단순 행사, 의약(HR+) 등 실무에 도움되지 않는 기사는 반드시 제외.\n"
        "2) 같은 사건/주제를 다룬 중복 기사는 가장 공신력 있는 1건만 선택.\n"
        "3) bullets는 반드시 기사당 3개로 작성하며, 각 불릿은 핵심 수치·대상·기준·일정·결론을 담은 완결된 1문장으로 작성.\n"
        "4) 문체는 간결한 개조식 명사형 종결(~완화됨, ~확대됨, ~예정임, ~선고됨, ~부정함)로 통일하고, "
        "'분류 및 출처:', '실무 점검:' 같은 뻔한 템플릿 문구는 절대 쓰지 말 것.\n"
        "5) 원문에 없는 수치나 사실은 지어내지 말 것.\n"
        "6) 아래 JSON 배열 형식으로만 반환 (코드블록 없이 순수 JSON).\n"
        '   [{"idx": 0, "category": "법령·제도|노무사건|보상·근로시간|판례·분쟁|HR테크·AI|조직·인재|채용·시장", '
        '"tags": ["태그1","태그2","태그3"], '
        '"bullets": ["핵심 팩트·수치 1 (~됨)", "세부 기준·대상 2 (~함)", "시행 일정·파급·판결 결과 3 (~예정임)"]}]\n\n'
        f"후보 기사:\n{json.dumps(compact, ensure_ascii=False)}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except Exception as e:
        print(f"Gemini summarization fallback triggered: {e}")
        return None


def get_24h_window(now_kst: datetime):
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
    print(f"Collecting from {window_start.isoformat()} to {window_end.isoformat()} (scrapedDate={scraped_date_str})")

    existing_articles = load_existing_articles("articles.json")
    seen_urls = {(a.get("url") or "").strip() for a in existing_articles if a.get("url")}
    recent_cutoff = (window_end - timedelta(days=7)).strftime("%Y-%m-%d")
    seen_titles = [
        a.get("title", "")
        for a in existing_articles
        if (a.get("scrapedDate") or a.get("date", "")) >= recent_cutoff
    ]

    all_items = []
    for rss_url in RSS_URLS:
        try:
            req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
            xml_data = urllib.request.urlopen(req, timeout=20).read()
            root = ET.fromstring(xml_data)
            all_items.extend(root.findall("./channel/item"))
        except Exception as e:
            print(f"RSS fetch warning ({rss_url}): {e}")

    raw_candidates = []
    for item in all_items:
        raw_title = (item.findtext("title") or "").strip()
        source = (item.findtext("source") or "뉴스").strip()
        title = re.sub(r"\s*-\s*" + re.escape(source) + r"$", "", raw_title).strip()
        link = (item.findtext("link") or "").strip()
        raw_desc = item.findtext("description") or ""
        pub_raw = item.findtext("pubDate") or ""

        if not title:
            continue
        if not is_relevant_corporate_hr(title, source, link):
            continue

        try:
            dt_kst = parsedate_to_datetime(pub_raw).astimezone(KST)
        except Exception:
            continue

        if not (window_start <= dt_kst < window_end):
            continue
        if link and link in seen_urls:
            continue

        raw_candidates.append({
            "title": title,
            "source": source,
            "date": dt_kst.strftime("%Y-%m-%d"),
            "link": link,
            "raw_desc": raw_desc,
            "dt": dt_kst,
            "score": score_article(title, source),
        })

    # 중요도 점수·메이저 언론사 우선 정렬 후
    # 1) 최근 7일 내 동일·유사 이슈 제외
    # 2) 당일 동일 사건 중복 제거
    # 3) 같은 핵심 토픽(예: 희망퇴직, 정년연장) 당일 최대 1건 제한
    raw_candidates.sort(key=lambda c: (c["score"], c["dt"]), reverse=True)
    deduped = []
    used_daily_topics = set()
    for c in raw_candidates:
        if any(is_similar_title(c["title"], t) for t in seen_titles):
            continue
        if any(is_similar_title(c["title"], d["title"]) for d in deduped):
            continue
        c_topics = extract_issue_topics(c["title"])
        if c_topics and (c_topics & used_daily_topics):
            continue
        deduped.append(c)
        used_daily_topics.update(c_topics)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    ai_picks = summarize_with_gemini(deduped, api_key) if api_key else None

    new_articles = []
    if ai_picks and isinstance(ai_picks, list):
        for pick in ai_picks[:10]:
            idx = pick.get("idx")
            if not isinstance(idx, int) or idx < 0 or idx >= len(deduped):
                continue
            c = deduped[idx]
            bullets = [str(b).strip() for b in pick.get("bullets", []) if str(b).strip()][:4]
            if not bullets:
                bullets = build_rule_bullets(c["title"], c["raw_desc"], c["source"], c["date"], pick.get("category", "법령·제도"), pick.get("tags", []))
            new_articles.append({
                "id": f"art-{scraped_date_str.replace('-', '')}-{len(new_articles)+1}",
                "title": c["title"],
                "source": c["source"],
                "date": c["date"],
                "scrapedDate": scraped_date_str,
                "category": pick.get("category") or classify(c["title"])[0],
                "tags": (pick.get("tags") or classify(c["title"])[1])[:4],
                "summary": " ".join(bullets),
                "bullets": bullets,
                "url": c["link"],
                "reviewed": False,
                "bookmarked": False,
                "memo": "",
            })
    else:
        for c in deduped[:10]:
            cat, tags = classify(c["title"])
            bullets = build_rule_bullets(c["title"], c["raw_desc"], c["source"], c["date"], cat, tags)
            new_articles.append({
                "id": f"art-{scraped_date_str.replace('-', '')}-{len(new_articles)+1}",
                "title": c["title"],
                "source": c["source"],
                "date": c["date"],
                "scrapedDate": scraped_date_str,
                "category": cat,
                "tags": tags,
                "summary": " ".join(bullets),
                "bullets": bullets,
                "url": c["link"],
                "reviewed": False,
                "bookmarked": False,
                "memo": "",
            })

    if new_articles:
        merged = new_articles + existing_articles
        merged.sort(key=lambda a: (a.get("scrapedDate") or a.get("date", ""), a.get("date", "")), reverse=True)
        with open("articles.json", "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        print(f"Added {len(new_articles)} curated articles (scrapedDate={scraped_date_str}). Total: {len(merged)}")
    else:
        print("No qualifying corporate HR articles matched the 24h window; keeping existing articles.json")


if __name__ == "__main__":
    main()
