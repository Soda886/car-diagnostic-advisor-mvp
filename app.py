import streamlit as st
import google.generativeai as genai
import datetime
import os
from dotenv import load_dotenv

# ==========================================
# [1] 설정 및 초기화
# ==========================================
load_dotenv()
MY_API_KEY = os.getenv("GEMINI_API_KEY")

st.set_page_config(page_title="CDA - 자동차 진단 AI", page_icon="🚗", layout="wide")

if not MY_API_KEY:
    st.error("🚨 오류: .env 파일에서 GEMINI_API_KEY를 찾을 수 없습니다.")
    st.stop()

try:
    genai.configure(api_key=MY_API_KEY)
    model = genai.GenerativeModel('gemini-2.0-flash')
except Exception as e:
    st.error(f"🚨 API 연결 실패: {e}")
    st.stop()

# --- [중요] 세션 스테이트(기억 저장소) 초기화 ---
# 이 부분이 있어야 대화가 끊기지 않고 이어집니다.
if "chat_session" not in st.session_state:
    st.session_state.chat_session = None  # AI와의 대화방
if "messages" not in st.session_state:
    st.session_state.messages = []        # 화면에 보여줄 대화 기록

# ==========================================
# [2] 핵심 로직 (Advisor Class)
# ==========================================
class CarDiagnosticAdvisor:
    def __init__(self):
        self.trusted_sites = [
            "https://www.repairpal.com",
            "https://www.bimmerfest.com (BMW)", 
            "https://mbworld.org (Mercedes)",       
            "https://www.audiworld.com (Audi)"
        ]
        self.brands = {
            "Mercedes-Benz": ["E-Class", "S-Class", "C-Class", "GLE", "GLC", "A-Class"],
            "BMW": ["3 Series", "5 Series", "7 Series", "X5", "X3", "X1"],
            "Audi": ["A4", "A6", "A8", "Q5", "Q7", "e-tron"]
        }

    def create_initial_prompt(self, brand, car_model, year, user_symptom):
        sites_str = ", ".join(self.trusted_sites)
        return f"""
        당신은 20년 경력의 베테랑 자동차 정비사 'CDA'입니다.
        
        [차량] {brand} {car_model} ({year}년식)
        [증상] "{user_symptom}"
        
        위 정보를 바탕으로 다음 형식에 맞춰 1차 진단 리포트를 작성하세요.
        1. **증상 분석**: 의성어/의태어를 기술적 용어로 변환
        2. **예상 원인 Top 3**: 확률 높은 순
        3. **점검 가이드**: 각 원인별 핵심 점검 사항
        4. **수리 난이도**: 상/중/하
        
        (참고 사이트: {sites_str})
        답변은 Markdown으로 깔끔하게 정리하세요.
        """

advisor = CarDiagnosticAdvisor()

# ==========================================
# [3] 웹 UI 구성
# ==========================================

st.title("🚗 Car Diagnostic Advisor (CDA)")
st.markdown("##### 🤖 AI Powered Interactive Diagnostic System")
st.divider()

col_input, col_result = st.columns([1, 1.3])

# --- [좌측] 입력 패널 ---
with col_input:
    st.subheader("📋 차량 정보 입력")
    with st.container(border=True):
        selected_brand = st.selectbox("제조사", list(advisor.brands.keys()))
        model_list = advisor.brands[selected_brand]
        selected_model = st.selectbox("모델", model_list)
        current_year = datetime.datetime.now().year
        selected_year = st.selectbox("연식", range(current_year, 1990, -1))

    st.subheader("🔧 고장 증상")
    with st.container(border=True):
        user_symptom = st.text_area("증상을 상세히 적어주세요.", height=150)
        
        # 버튼을 누르면 새로운 진단 세션이 시작됩니다.
        if st.button("🔍 AI 진단 시작 (New Session)", type="primary", use_container_width=True):
            if not user_symptom.strip():
                st.warning("증상을 입력해주세요.")
            else:
                # 1. 새로운 채팅 세션 시작 (기억 초기화)
                st.session_state.chat_session = model.start_chat(history=[])
                
                # 2. 첫 번째 질문(프롬프트) 생성
                first_prompt = advisor.create_initial_prompt(
                    selected_brand, selected_model, selected_year, user_symptom
                )
                
                # 3. 화면 기록 초기화 및 사용자 메시지 추가
                st.session_state.messages = [] 
                st.session_state.messages.append({"role": "user", "content": f"차량: {selected_brand} {selected_model}, 증상: {user_symptom}"})
                
                # 4. AI에게 질문 전송
                with st.spinner("CDA가 정밀 분석 중입니다..."):
                    response = st.session_state.chat_session.send_message(first_prompt)
                    st.session_state.messages.append({"role": "assistant", "content": response.text})

# --- [우측] 결과 및 대화 패널 ---
with col_result:
    st.subheader("📊 진단 리포트 및 상세 상담")
    
    # 저장된 대화 기록(messages)을 화면에 차례대로 표시
    # (채팅앱처럼 위에는 과거 대화, 아래는 최신 대화)
    chat_container = st.container(height=600, border=True)
    
    for message in st.session_state.messages:
        # 사용자의 첫 입력(시스템 프롬프트용)은 화면에 굳이 안 보여줘도 되므로 건너뜀 (선택사항)
        if message["role"] == "user" and "차량:" in message["content"]:
            continue 
            
        with chat_container:
            if message["role"] == "user":
                st.chat_message("user").write(message["content"])
            else:
                st.chat_message("assistant", avatar="🤖").markdown(message["content"])

    # --- [상세 질문 입력창] ---
    # 진단 결과가 나온 상태에서만 질문창을 활성화
    if st.session_state.chat_session:
        st.markdown("### 💬 추가 질문 (Deep Dive)")
        
        # 사용자가 여기서 질문을 입력하면 AI가 답변함
        if prompt := st.chat_input("예: 1번 원인의 상세 교체 방법을 알려줘"):
            
            # 1. 사용자 질문 화면에 표시
            st.session_state.messages.append({"role": "user", "content": prompt})
            with chat_container:
                st.chat_message("user").write(prompt)

            # 2. AI에게 질문 전송 (이전 맥락을 기억함)
            with chat_container:
                with st.spinner("상세 내용을 확인 중입니다..."):
                    response = st.session_state.chat_session.send_message(prompt)
                    st.chat_message("assistant", avatar="🤖").markdown(response.text)
            
            # 3. AI 답변 기록 저장
            st.session_state.messages.append({"role": "assistant", "content": response.text})
    
    else:
        st.info("좌측에서 '진단 시작'을 누르면 상세 상담이 가능합니다.")