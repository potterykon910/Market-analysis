import os
import feedparser
from datetime import datetime, timedelta, timezone
import google.generativeai as genai

# 1. GitHub Secret에서 API 키 불러오기
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")

genai.configure(api_key=GEMINI_API_KEY)

# 2. 크롤링 대상 키워드 (기본 섹터 + 문화/헬스케어 트렌드)
KEYWORDS = [
    "반도체", "2차전지 배터리", "바이오 제약", "AI 인공지능", 
    "현대차 모빌리티", "방산 원전", "헬스케어 트렌드", "소비 문화 트렌드"
]

def fetch_news():
    """구글 뉴스 RSS를 통해 최근 24시간 내 뉴스를 크롤링합니다."""
    collected_articles = []
    
    for kw in KEYWORDS:
        # 구글 뉴스 RSS 한국어 검색
        url = f"https://news.google.com/rss/search?q={kw}+when:1d&hl=ko&gl=KR&ceid=KR:ko"
        feed = feedparser.parse(url)
        
        # 키워드당 상위 10개 기사 추출
        for entry in feed.entries[:10]:
            source = entry.source.title if hasattr(entry, 'source') else "기타"
            collected_articles.append({
                "keyword": kw,
                "title": entry.title,
                "source": source
            })
            
    return collected_articles

def generate_report(news_data):
    """시스템 프롬프트와 뉴스 데이터를 결합하여 Gemini에 리포트 생성을 요청합니다."""
    with open("system_prompt.txt", "r", encoding="utf-8") as f:
        system_instruction = f.read()

    # Gemini 1.5 Flash 모델 사용
    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        system_instruction=system_instruction
    )
    
    # 수집된 기사 목록을 텍스트로 정리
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
    
    # 한국 시간 기준 오늘 날짜 파일명 생성
    kst = timezone(timedelta(hours=9))
    today_str = datetime.now(kst).strftime("%Y%m%d")
    
    # reports 폴더 생성 및 저장
    os.makedirs("reports", exist_ok=True)
    report_path = f"reports/daily_{today_str}.md"
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
        
    print(f"3. 리포트 생성 및 저장 완료: {report_path}")
