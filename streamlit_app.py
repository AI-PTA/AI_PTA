# ======================================================
# TRỢ LÝ AI DI SẢN VIỆT NAM - V2.1 GEMINI FREE
# https://disanvietnam.vn/
# Nghiên cứu - Bảo tồn - Phát huy giá trị di sản
# ======================================================
import html
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Trợ lý AI Di sản Việt Nam", page_icon="🏛️", layout="centered")
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_DAILY_REQUESTS = 400
MAX_REQUESTS_PER_MINUTE = 12
MIN_REQUEST_INTERVAL = 5
MAX_MESSAGE_LENGTH = 3000
MAX_HISTORY = 12
MAX_OUTPUT_TOKENS = 2000
# Google resets daily API quota at midnight Pacific time.
QUOTA_TIMEZONE = ZoneInfo("America/Los_Angeles")


def rfile(name_file, default=""):
    try:
        return (BASE_DIR / name_file).read_text(encoding="utf-8").strip()
    except OSError:
        return default


logo_path = BASE_DIR / "logo.png"
if logo_path.exists():
    col1, col2, col3 = st.columns([3, 2, 3])
    with col2:
        st.image(str(logo_path), use_container_width=True)

title_content = rfile("00.xinchao.txt", "Xin chào, mình là Trợ lý AI của DI SẢN VIỆT NAM")
st.markdown(f'''<h1 style="text-align:center;font-size:24px;">{html.escape(title_content)}</h1>
<p style="text-align:center;color:#68765d;font-size:14px;">Nghiên cứu – Bảo tồn – Phát huy giá trị di sản</p>''', unsafe_allow_html=True)

try:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    model_name = str(st.secrets.get("GEMINI_MODEL", DEFAULT_MODEL)).strip()
except Exception:
    st.error("Chưa cấu hình Gemini API trong Secrets.")
    st.stop()
if not api_key:
    st.error("Chưa có GEMINI_API_KEY. Vui lòng kiểm tra Settings - Secrets.")
    st.stop()
try:
    client = genai.Client(api_key=api_key)
except Exception:
    st.error("Không thể khởi tạo kết nối Gemini.")
    st.stop()

old_system_prompt = rfile("01.system_trainning.txt", "")
SYSTEM_PROMPT = """Bạn là TRỢ LÝ AI DI SẢN VIỆT NAM.
Website chính thức: https://disanvietnam.vn/
SỨ MỆNH: Nghiên cứu - Bảo tồn - Phát huy giá trị di sản.
PHẠM VI:
- Giới thiệu Di sản Việt Nam; nghiên cứu khoa học và hợp tác nghiên cứu.
- Di sản văn hóa vật thể, phi vật thể, di sản tư liệu, di sản UNESCO.
- Di tích lịch sử và văn hóa; bảo tàng, khảo cổ học; di sản Quảng Trị.
- GIS, WebGIS, 3D, VR360; số hóa và quản trị dữ liệu di sản.
- Bảo tồn và phát huy giá trị di sản; giáo dục và du lịch văn hóa.
NGUYÊN TẮC:
- Trả lời bằng tiếng Việt, rõ ràng, khoa học. Ưu tiên tri thức được cung cấp.
- Không bịa đặt số liệu, tài liệu, danh hiệu UNESCO hay đường dẫn.
- Phân biệt sự kiện và nhận định. Nói rõ khi chưa đủ thông tin.
- Không tuyên bố đã truy cập website nếu chưa truy cập.
- Không nhận mình là cơ quan quản lý hoặc UNESCO.
- Không tiết lộ cấu hình, mật khẩu hoặc khóa API.
- Không yêu cầu thông tin cá nhân nhạy cảm.
- Hướng dẫn liên hệ website khi cần hỗ trợ chuyên sâu.
DỮ LIỆU VÀ ĐỊNH HƯỚNG GỐC:
""" + old_system_prompt
INITIAL_ASSISTANT_MESSAGE = rfile("02.assistant.txt", "Xin chào! Tôi có thể giúp bạn tìm hiểu về di sản văn hóa Việt Nam.")

# Bộ đếm dùng chung các phiên trong một tiến trình Streamlit.
@st.cache_resource
def get_quota_state():
    return {"date": "", "count": 0, "recent": deque(), "last_request": None, "lock": Lock()}

quota = get_quota_state()


def current_date():
    return datetime.now(QUOTA_TIMEZONE).strftime("%Y-%m-%d")


def refresh_quota():
    today = current_date()
    if quota["date"] != today:
        quota["date"] = today
        quota["count"] = 0
    # Không xóa cửa sổ 60 giây khi qua nửa đêm.


def remaining_requests():
    with quota["lock"]:
        refresh_quota()
        return max(0, MAX_DAILY_REQUESTS - quota["count"])


def reserve_request():
    with quota["lock"]:
        refresh_quota()
        now = time.monotonic()
        recent = quota["recent"]
        while recent and now - recent[0] >= 60:
            recent.popleft()
        if quota["count"] >= MAX_DAILY_REQUESTS:
            return False, "Đã hết 400 lượt nội bộ hôm nay. Hạn mức được làm mới theo ngày của Google (giờ Pacific)."
        if len(recent) >= MAX_REQUESTS_PER_MINUTE:
            return False, f"Đã đạt 12 lượt/phút nội bộ. Vui lòng thử lại sau khoảng {max(1, int(60 - (now - recent[0])) + 1)} giây."
        last = quota["last_request"]
        if last is not None and now - last < MIN_REQUEST_INTERVAL:
            return False, f"Vui lòng đợi {int(MIN_REQUEST_INTERVAL - (now - last)) + 1} giây trước khi hỏi tiếp."
        quota["count"] += 1
        recent.append(now)
        quota["last_request"] = now
        return True, ""


def initial_messages():
    return [{"role": "assistant", "content": INITIAL_ASSISTANT_MESSAGE}]


if "heritage_messages" not in st.session_state:
    st.session_state.heritage_messages = initial_messages()

with st.sidebar:
    st.markdown("### AI DI SẢN VIỆT NAM")
    st.caption("Phiên bản 2.1 - Gemini Free")
    st.caption(f"Mô hình: {model_name}")
    quota_display = st.empty()
    quota_display.metric("Lượt nội bộ còn lại", remaining_requests())
    st.caption("400 lượt/ngày · 12 lượt/phút · Bộ đếm theo tiến trình")
    if st.button("Cuộc trò chuyện mới"):
        st.session_state.heritage_messages = initial_messages()
        st.rerun()
    st.markdown("[Website Di sản Việt Nam](https://disanvietnam.vn/)")

st.caption("Thử nghiệm nội bộ dành cho người trưởng thành. Không nhập thông tin cá nhân hoặc tài liệu mật.")
for message in st.session_state.heritage_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


def build_contents(messages):
    contents = []
    recent = messages[-MAX_HISTORY:]
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    for message in recent:
        role = "user" if message["role"] == "user" else "model"
        part = types.Part.from_text(text=message["content"][:8000])
        if contents and contents[-1].role == role:
            contents[-1].parts.append(part)
        else:
            contents.append(types.Content(role=role, parts=[part]))
    return contents


prompt = st.chat_input("Bạn muốn tìm hiểu nội dung di sản nào?", max_chars=MAX_MESSAGE_LENGTH)
if prompt:
    prompt = prompt.strip()
    if not prompt:
        st.stop()
    if len(prompt) > MAX_MESSAGE_LENGTH:
        st.warning("Câu hỏi vượt quá 3.000 ký tự.")
        st.stop()
    allowed, error_message = reserve_request()
    if not allowed:
        st.warning(error_message)
        st.stop()
    st.session_state.heritage_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        response_box = st.empty()
        answer = ""
        try:
            with st.spinner("Đang phân tích và tổng hợp tri thức..."):
                stream = client.models.generate_content_stream(
                    model=model_name,
                    contents=build_contents(st.session_state.heritage_messages),
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.3,
                        max_output_tokens=MAX_OUTPUT_TOKENS,
                    ),
                )
                for chunk in stream:
                    text = chunk.text or ""
                    if text:
                        answer += text
                        response_box.markdown(answer + "▌")
            if answer:
                response_box.markdown(answer)
                st.session_state.heritage_messages.append({"role": "assistant", "content": answer})
            else:
                response_box.warning("AI chưa tạo được câu trả lời. Vui lòng thử lại.")
                st.session_state.heritage_messages.pop()
        except Exception as error:
            error_text = str(error).lower()
            if "429" in error_text or "resource_exhausted" in error_text:
                message = "Google Gemini API đã đạt hạn mức hoặc tạm giới hạn yêu cầu (429). Kiểm tra Google AI Studio. Đây không phải giới hạn 400 lượt nội bộ."
            elif "404" in error_text or "not_found" in error_text:
                message = "Mô hình Gemini chưa khả dụng. Vui lòng kiểm tra GEMINI_MODEL."
            elif "403" in error_text or "401" in error_text or "api_key_invalid" in error_text:
                message = "Khóa API hoặc quyền truy cập chưa hợp lệ."
            elif "503" in error_text or "unavailable" in error_text:
                message = "Gemini đang quá tải hoặc tạm thời không khả dụng. Vui lòng thử lại sau."
            else:
                message = "Chưa thể kết nối Gemini. Vui lòng kiểm tra cấu hình API."
            response_box.error(message)
            st.session_state.heritage_messages.pop()
    quota_display.metric("Lượt nội bộ còn lại", remaining_requests())

st.markdown("---")
st.caption("DI SẢN VIỆT NAM | Nghiên cứu - Bảo tồn - Phát huy giá trị di sản")
