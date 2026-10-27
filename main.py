import os
import urllib.parse
import requests
import feedparser
from datetime import datetime, timedelta, timezone
from google import genai

# 1. 신규 Google GenAI 클라이언트 초기화 (GEMINI_API_KEY 환경변수 자동 인식)
api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")

client = genai.Client(api_key=api_key)

# 2. 크롤링 키워드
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
            print(f"[{kw}] 수집 건너뜀: {e}")
            
    return collected_articles

import time

def generate_report(news_data):
    with open("system_prompt.txt", "r", encoding="utf-8") as f:
        system_instruction = f.read()

    news_list_text = f"수집 기준 일시: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n[수집된 뉴스 데이터 목록]\n"
    for idx, item in enumerate(news_data, 1):
        news_list_text += f"{idx}. [{item['keyword']}] {item['title']} (언론사: {item['source']})\n"

    user_query = f"""리포트 주기: 데일리

아래 수집된 뉴스 데이터를 바탕으로 노이즈 필터링(3곳 이상 언론사 교차 검증)과 스코어링 공식을 적용하여 데일리 시장 분석 및 포트폴리오 리포트를 생성해 주세요.

{news_list_text}
"""
    # 503 서버 과부하 대비 재시도(Retry) 로직
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=user_query,
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_instruction
                )
            )
            return response.text
        except Exception as e:
            if "503" in str(e) and attempt < max_retries - 1:
                print(f"서버 혼잡(503 발생). 10초 대기 후 재시도합니다... ({attempt + 1}/{max_retries})")
                time.sleep(10)
            else:
                raise e
{news_list_text}
"""
    # 신규 SDK 호출 표준
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=user_query,
        config=genai.types.GenerateContentConfig(
            system_instruction=system_instruction
        )
    )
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
