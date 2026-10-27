import os
import urllib.parse
import requests
import feedparser
from datetime import datetime, timedelta, timezone
import google.generativeai as genai

# 1. API 키 확인
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY가 없습니다.")

genai.configure(api_key=GEMINI_API_KEY)

# 2. 크롤링 키워드 (띄어쓰기 없이 단일 키워드로 안전하게 설정)
KEYWORDS = [
    "반도체", "2차전지", "바이오", "AI", 
    "현대차", "방산", "헬스케어", "소비트렌드"
]

def fetch_news():
    collected_articles = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    for kw in KEYWORDS:
        query = urllib.parse.quote(kw)
        url = f"https://news.google.com/rss/search?q={query}+when:1d&hl=ko&gl=KR&ceid=KR:ko"
        
        try:
            # requests로 안전하게 먼저 받아온 뒤 파싱
            resp = requests.get(url, headers=headers, timeout=10)
            feed = feedparser.parse(resp.content)
            
            for entry in feed.entries[:8]:
                source = entry.source.title if hasattr(entry, 'source') else "언론사"
                collected_articles.append({
                    "keyword": kw,
                    "title": entry.title,
                    "source": source
                })
        except Exception as e:
            print(f"[{kw}] 수집 중 오류 건너뜀: {e}")
            
    return collected_articles

def generate_report(news_data):
    with open("system_prompt.txt", "r", encoding="utf-8") as f:
        system_instruction = f.read()

    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash-latest",
        system_instruction=system_instruction
    )
    
    news_list_text = f"수집 기준 일시: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n[수집된 뉴스 데이터 목록]\n"
    for idx, item in enumerate(news_data, 1):
        news_list_text += f"{idx}. [{item['keyword']}] {item['title']} (언론사: {item['source']})\n"

    user_query = f"""리포트 주기: 데일리

아래 수집된 뉴스 데이터를 바탕으로 노이즈 필터링(3곳 이상 언론사 교차 검증)과 스코어링 공식을 적용하여 데일리 시장 분석 및 포트폴리오 리포트를 생성해 주세요.

{news_list_text}
"""
    response = model.generate_content(user_query)
    return response.text

if __name__ == "__main__":
    print("1. 뉴스 데이터 수집 시작...")
    news = fetch_news()
    print(f"총 {len(news)}건의 뉴스 수집 완료.")
    
    print("2. Gemini 분석 및 리포트 작성 요청 중...")
    report = generate_report(news)
    
    kst = timezone(timedelta(hours=9))
    today_str = datetime.now(kst).strftime("%Y%m%d")
    
    os.makedirs("reports", exist_ok=True)
    report_path = f"reports/daily_{today_str}.md"
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
        
    print(f"3. 리포트 생성 및 저장 완료: {report_path}")
