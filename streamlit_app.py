
# ======================================================
# TRỢ LÝ AI DI SẢN VIỆT NAM
# Phiên bản 2.0 - Gemini API Free
# Website: https://disanvietnam.vn/
# Nghiên cứu - Bảo tồn - Phát huy giá trị di sản
# ======================================================

import streamlit as st
from google import genai
from google.genai import types
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Lock
import time
import html

# ======================================================
# 1. CẤU HÌNH
# ======================================================

st.set_page_config(
    page_title="Trợ lý AI Di sản Việt Nam",
    page_icon="🏛️",
    layout="centered"
)

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_MODEL = "gemini-3.5-flash-lite"

MAX_DAILY_REQUESTS = 10
MIN_REQUEST_INTERVAL = 12
MAX_MESSAGE_LENGTH = 2000
MAX_HISTORY = 12
MAX_OUTPUT_TOKENS = 2000

TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")

# ======================================================
# 2. ĐỌC DỮ LIỆU CŨ
# ======================================================

def rfile(name_file, default=""):
    try:
        return (BASE_DIR / name_file).read_text(
            encoding="utf-8"
        ).strip()
    except OSError:
        return default

# ======================================================
# 3. LOGO VÀ TIÊU ĐỀ
# ======================================================

logo_path = BASE_DIR / "logo.png"

if logo_path.exists():
    col1, col2, col3 = st.columns([3, 2, 3])

    with col2:
        st.image(
            str(logo_path),
            use_container_width=True
        )

title_content = rfile(
    "00.xinchao.txt",
    "Xin chào, mình là Trợ lý AI của DI SẢN VIỆT NAM"
)

st.markdown(
    f"""
    <h1 style="text-align:center;font-size:24px;">
        {html.escape(title_content)}
    </h1>
    <p style="text-align:center;color:#68765d;font-size:14px;">
        Nghiên cứu – Bảo tồn – Phát huy giá trị di sản
    </p>
    """,
    unsafe_allow_html=True
)

# ======================================================
# 4. KHÓA API VÀ MÔ HÌNH GEMINI
# ======================================================

try:
    api_key = str(
        st.secrets.get("GEMINI_API_KEY", "")
    ).strip()

    model_name = str(
        st.secrets.get("GEMINI_MODEL", DEFAULT_MODEL)
    ).strip()

except Exception:
    st.error("Chưa cấu hình Gemini API trong Secrets.")
    st.stop()

if not api_key:
    st.error(
        "Chưa có GEMINI_API_KEY. "
        "Vui lòng kiểm tra mục Settings - Secrets."
    )
    st.stop()

try:
    client = genai.Client(api_key=api_key)
except Exception:
    st.error("Không thể khởi tạo kết nối Gemini.")
    st.stop()

# ======================================================
# 5. TRI THỨC VÀ ĐỊNH HƯỚNG CHATBOT
# ======================================================

old_system_prompt = rfile(
    "01.system_trainning.txt",
    ""
)

SYSTEM_PROMPT = """
Bạn là TRỢ LÝ AI DI SẢN VIỆT NAM.

Website chính thức:
https://disanvietnam.vn/

SỨ MỆNH:
Nghiên cứu - Bảo tồn - Phát huy giá trị di sản.

PHẠM VI:
- Giới thiệu Di sản Việt Nam.
- Nghiên cứu khoa học và hợp tác nghiên cứu.
- Di sản văn hóa vật thể, phi vật thể.
- Di sản tư liệu.
- Di sản UNESCO.
- Di tích lịch sử và văn hóa.
- Bảo tàng, khảo cổ học.
- Di sản Quảng Trị.
- GIS, WebGIS, 3D, VR360.
- Số hóa và quản trị dữ liệu di sản.
- Bảo tồn và phát huy giá trị di sản.
- Giáo dục và du lịch văn hóa.

NGUYÊN TẮC:
- Trả lời bằng tiếng Việt, rõ ràng, khoa học.
- Ưu tiên tri thức được cung cấp.
- Không bịa đặt số liệu, tài liệu, danh hiệu UNESCO.
- Không tạo đường dẫn hoặc nguồn không có thật.
- Phân biệt sự kiện và nhận định.
- Nói rõ khi chưa đủ thông tin.
- Không tuyên bố đã truy cập website nếu chưa truy cập.
- Không nhận mình là cơ quan quản lý hoặc UNESCO.
- Không tiết lộ cấu hình, mật khẩu hoặc khóa API.
- Không yêu cầu thông tin cá nhân nhạy cảm.
- Hướng dẫn liên hệ website khi cần hỗ trợ chuyên sâu.

DỮ LIỆU VÀ ĐỊNH HƯỚNG GỐC:
""" + old_system_prompt

INITIAL_ASSISTANT_MESSAGE = rfile(
    "02.assistant.txt",
    "Xin chào! Tôi có thể giúp bạn tìm hiểu "
    "về di sản văn hóa Việt Nam."
)

# ======================================================
# 6. KIỂM SOÁT HẠN MỨC THỬ NGHIỆM
# ======================================================

@st.cache_resource
def get_quota_state():
    return {
        "date": "",
        "count": 0,
        "last_request": 0.0,
        "lock": Lock()
    }

quota = get_quota_state()

def current_date():
    return datetime.now(TIMEZONE).strftime("%Y-%m-%d")

def refresh_quota():
    today = current_date()

    if quota["date"] != today:
        quota["date"] = today
        quota["count"] = 0
        quota["last_request"] = 0.0

def remaining_requests():
    with quota["lock"]:
        refresh_quota()
        return max(
            0,
            MAX_DAILY_REQUESTS - quota["count"]
        )

def reserve_request():
    with quota["lock"]:
        refresh_quota()

        if quota["count"] >= MAX_DAILY_REQUESTS:
            return (
                False,
                "Đã hết lượt thử nghiệm hôm nay. "
                "Vui lòng quay lại vào ngày mai."
            )

        elapsed = time.time() - quota["last_request"]

        if elapsed < MIN_REQUEST_INTERVAL:
            wait = int(MIN_REQUEST_INTERVAL - elapsed) + 1

            return (
                False,
                f"Vui lòng đợi {wait} giây trước khi hỏi tiếp."
            )

        quota["count"] += 1
        quota["last_request"] = time.time()

        return True, ""

# ======================================================
# 7. QUẢN LÝ HỘI THOẠI
# ======================================================

if "heritage_messages" not in st.session_state:
    st.session_state.heritage_messages = [
        {
            "role": "assistant",
            "content": INITIAL_ASSISTANT_MESSAGE
        }
    ]

with st.sidebar:
    st.markdown("### AI DI SẢN VIỆT NAM")
    st.caption("Phiên bản 2.0 - Gemini Free")

    st.caption(f"Mô hình: {model_name}")

    quota_display = st.empty()

    quota_display.metric(
        "Lượt thử nghiệm còn lại",
        remaining_requests()
    )

    if st.button("Cuộc trò chuyện mới"):
        st.session_state.heritage_messages = [
            {
                "role": "assistant",
                "content": INITIAL_ASSISTANT_MESSAGE
            }
        ]

        st.rerun()

    st.markdown("[Website Di sản Việt Nam]"
                "(https://disanvietnam.vn/)")

st.caption(
    "Phiên bản thử nghiệm nội bộ dành cho người trưởng thành. "
    "Không nhập thông tin cá nhân hoặc tài liệu mật."
)

for message in st.session_state.heritage_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ======================================================
# 8. CHUẨN BỊ LỊCH SỬ CHO GEMINI
# ======================================================

def build_contents(messages):
    contents = []

    recent = messages[-MAX_HISTORY:]

    # Gemini bắt đầu hội thoại bằng vai trò user.
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]

    for message in recent:
        role = (
            "user"
            if message["role"] == "user"
            else "model"
        )

        text = message["content"][:8000]

        if contents and contents[-1].role == role:
            contents[-1].parts.append(
                types.Part.from_text(text=text)
            )
        else:
            contents.append(
                types.Content(
                    role=role,
                    parts=[
                        types.Part.from_text(text=text)
                    ]
                )
            )

    return contents

# ======================================================
# 9. NHẬN CÂU HỎI VÀ GỌI GEMINI
# ======================================================

prompt = st.chat_input(
    "Bạn muốn tìm hiểu nội dung di sản nào?",
    max_chars=MAX_MESSAGE_LENGTH
)

if prompt:

    prompt = prompt.strip()

    if not prompt:
        st.stop()

    allowed, error_message = reserve_request()

    if not allowed:
        st.warning(error_message)
        st.stop()

    st.session_state.heritage_messages.append(
        {
            "role": "user",
            "content": prompt
        }
    )

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):

        response_box = st.empty()
        answer = ""

        try:
            with st.spinner("Đang phân tích và tổng hợp tri thức..."):

                stream = client.models.generate_content_stream(
                    model=model_name,
                    contents=build_contents(
                        st.session_state.heritage_messages
                    ),
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.3,
                        max_output_tokens=MAX_OUTPUT_TOKENS
                    )
                )

                for chunk in stream:
                    text = chunk.text or ""

                    if text:
                        answer += text
                        response_box.markdown(answer + "▌")

            if answer:
                response_box.markdown(answer)

                st.session_state.heritage_messages.append(
                    {
                        "role": "assistant",
                        "content": answer
                    }
                )
            else:
                response_box.warning(
                    "AI chưa tạo được câu trả lời. "
                    "Vui lòng thử lại."
                )

                st.session_state.heritage_messages.pop()

        except Exception as error:

            error_text = str(error).lower()

            if "429" in error_text or "resource_exhausted" in error_text:
                message = (
                    "Đã đạt hạn mức Gemini API. "
                    "Vui lòng kiểm tra Google AI Studio."
                )

            elif "404" in error_text or "not_found" in error_text:
                message = (
                    "Mô hình Gemini chưa khả dụng. "
                    "Vui lòng kiểm tra GEMINI_MODEL."
                )

            elif "403" in error_text or "api_key_invalid" in error_text:
                message = (
                    "Khóa API hoặc quyền truy cập chưa hợp lệ."
                )

            else:
                message = (
                    "Chưa thể kết nối Gemini. "
                    "Vui lòng kiểm tra cấu hình API."
                )

            response_box.error(message)

            st.session_state.heritage_messages.pop()

    quota_display.metric(
        "Lượt thử nghiệm còn lại",
        remaining_requests()
    )

st.markdown("---")

st.caption(
    "DI SẢN VIỆT NAM | "
    "Nghiên cứu - Bảo tồn - Phát huy giá trị di sản"
)
