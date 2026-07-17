"""
SCHOLAR — standalone edition.
Everything (auth, PDF processing, RAG chat, summarization, export) runs
inside this one Streamlit process. No separate backend/API layer.

Run with:  streamlit run app.py
"""
import datetime
import streamlit as st

import database
import auth
import documents
import vector_store
import cohere_service
import export_service
from styles import get_css

st.set_page_config(page_title="SCHOLAR - Document Assistant", page_icon=None, layout="wide")
database.init_db()

# ---------------- Session state defaults ----------------
defaults = {
    "user": None,
    "theme": "light",
    "active_doc_id": None,
    "messages": [],
    "summary_result": None,
    "current_chat_id": None,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

st.markdown(get_css(st.session_state.theme), unsafe_allow_html=True)


# =================================================================
# AUTH SCREENS
# =================================================================
def render_auth():
    st.markdown('<div class="app-title">SCHOLAR</div>', unsafe_allow_html=True)
    st.markdown('<div class="app-subtitle">Your documents, summarized and searchable.</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        tab_login, tab_signup = st.tabs(["Log in", "Create account"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="you@example.com", key="login_email")
                password = st.text_input("Password", placeholder="Enter your password", type="password", key="login_password")
                submitted = st.form_submit_button("Log in", use_container_width=True)
            if submitted:
                user = database.get_user_by_email(email)
                if not user or not auth.verify_password(password, user["password_hash"]):
                    st.error("Incorrect email or password.")
                else:
                    st.session_state.user = {"id": user["id"], "name": user["name"], "email": user["email"]}
                    st.rerun()

        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input("Name", placeholder="e.g. Priya Sharma", key="signup_name")
                email = st.text_input("Email", placeholder="you@example.com", key="signup_email")
                password = st.text_input("Password (min 6 characters)", placeholder="At least 6 characters", type="password", key="signup_password")
                submitted = st.form_submit_button("Create account", use_container_width=True)
            if submitted:
                if not name or not email or len(password) < 6:
                    st.error("Please fill in all fields - password needs at least 6 characters.")
                elif database.get_user_by_email(email):
                    st.error("An account with this email already exists.")
                else:
                    password_hash = auth.hash_password(password)
                    user = database.create_user(name, email, password_hash)
                    st.session_state.user = user
                    st.success("Welcome! Setting things up...")
                    st.rerun()


# =================================================================
# SHARED UPLOAD HANDLER
# =================================================================
def _process_upload(uploaded_file, save_to_library: bool = True):
    with st.spinner("Reading and indexing your document..."):
        try:
            doc = documents.save_and_index_document(
                st.session_state.user["id"], uploaded_file.name, uploaded_file.getvalue(),
                is_saved=save_to_library,
            )
            st.session_state.active_doc_id = doc["id"]
            st.session_state.messages = []
            st.session_state.current_chat_id = None
            st.session_state.summary_result = None
            note = "" if save_to_library else " (temporary - removed when you log out)"
            st.success(f"Added '{doc['filename']}' ({doc['num_pages']} pages){note}.")
            st.rerun()
        except documents.DocumentError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Something went wrong: {e}")


def _start_new_chat():
    st.session_state.messages = []
    st.session_state.current_chat_id = None


# =================================================================
# SIDEBAR
# =================================================================
def render_sidebar():
    with st.sidebar:
        st.markdown('<div class="app-title" style="font-size:2.1rem; margin-top:-0.8rem;">SCHOLAR</div>', unsafe_allow_html=True)

        now = datetime.datetime.now().strftime("%A, %d %b %Y  -  %I:%M %p")
        st.markdown(f'<div class="sidebar-clock">{now}</div>', unsafe_allow_html=True)

        st.markdown(f"### Welcome, {st.session_state.user['name'].split(' ')[0]}")

        theme_choice = st.radio("Appearance", ["Light", "Dark"],
                                 index=0 if st.session_state.theme == "light" else 1,
                                 horizontal=True, key="theme_radio")
        new_theme = theme_choice.lower()
        if new_theme != st.session_state.theme:
            st.session_state.theme = new_theme
            st.rerun()

        # ---- API keys (generic - any provider's key can be stored) ----
        st.divider()
        with st.expander("API Keys", expanded=False):
            with st.form("add_key_form", clear_on_submit=True):
                key_name = st.text_input("Key name", placeholder="e.g. My key")
                key_value = st.text_input("Key value", type="password", placeholder="Paste the key here")
                add_submitted = st.form_submit_button("Add key")
            if add_submitted and key_name and key_value:
                database.add_api_key(st.session_state.user["id"], key_name, key_value)
                st.rerun()

            saved_keys = database.list_api_keys(st.session_state.user["id"])
            if not saved_keys:
                st.caption("No keys added. The app's default key is used.")
            for k in saved_keys:
                label = k["name"] + (" (active)" if k["is_active"] else "")
                kc1, kc2, kc3 = st.columns([2, 1, 1])
                kc1.write(label)
                if not k["is_active"] and kc2.button("Use", key=f"use_key_{k['id']}", use_container_width=True):
                    database.set_active_api_key(st.session_state.user["id"], k["id"])
                    st.rerun()
                if kc3.button("Remove", key=f"del_key_{k['id']}", use_container_width=True):
                    database.delete_api_key(k["id"], st.session_state.user["id"])
                    st.rerun()
            st.caption("Note: only keys compatible with Cohere's API will currently work for answers.")

        active_key_row = database.get_active_api_key(st.session_state.user["id"])
        cohere_service.set_api_key(active_key_row["key_value"] if active_key_row else None)

        # ---- Library (collapsed folder - contents hidden until opened) ----
        st.divider()
        docs = documents.list_user_documents(st.session_state.user["id"])
        with st.expander(f"Library ({len(docs)})", expanded=False):
            if not docs:
                st.caption("No documents yet. Upload one from the main area.")
            for doc in docs:
                is_active = doc["id"] == st.session_state.active_doc_id
                temp_tag = ' <span style="color:var(--ink-soft);font-size:0.72rem;">(temporary)</span>' if not doc.get("is_saved", 1) else ""
                st.markdown(
                    f'<div class="doc-card"><b>{doc["filename"]}</b>{temp_tag}<br>'
                    f'<span style="color:var(--ink-soft);font-size:0.8rem;">{doc["num_pages"]} pages</span></div>',
                    unsafe_allow_html=True,
                )
                c1, c2 = st.columns(2)
                if c1.button("Open" if not is_active else "Active", key=f"open_{doc['id']}", disabled=is_active, use_container_width=True):
                    st.session_state.active_doc_id = doc["id"]
                    _start_new_chat()
                    st.session_state.summary_result = None
                    st.rerun()
                if c2.button("Delete", key=f"del_{doc['id']}", use_container_width=True):
                    documents.delete_user_document(doc["id"], st.session_state.user["id"])
                    if st.session_state.active_doc_id == doc["id"]:
                        st.session_state.active_doc_id = None
                        _start_new_chat()
                    st.rerun()

        # ---- Chat history (collapsed folder - contents hidden until opened) ----
        st.divider()
        past_chats = database.list_chats(st.session_state.user["id"])
        with st.expander(f"Chat History ({len(past_chats)})", expanded=False):
            if st.session_state.active_doc_id and st.button("New chat", use_container_width=True, key="new_chat_btn"):
                _start_new_chat()
                st.rerun()
            if not past_chats:
                st.caption("Your past conversations will appear here.")
            for chat in past_chats:
                is_active_chat = chat["id"] == st.session_state.current_chat_id
                active_class = "active" if is_active_chat else ""
                st.markdown(
                    f'<div class="chat-history-item {active_class}">{chat["title"]}</div>',
                    unsafe_allow_html=True,
                )
                cc1, cc2 = st.columns(2)
                if cc1.button("Open" if not is_active_chat else "Active", key=f"open_chat_{chat['id']}",
                              disabled=is_active_chat, use_container_width=True):
                    st.session_state.active_doc_id = chat["document_id"]
                    st.session_state.current_chat_id = chat["id"]
                    st.session_state.messages = database.list_chat_messages(chat["id"])
                    st.rerun()
                if cc2.button("Delete", key=f"del_chat_{chat['id']}", use_container_width=True):
                    database.delete_chat(chat["id"], st.session_state.user["id"])
                    if st.session_state.current_chat_id == chat["id"]:
                        _start_new_chat()
                    st.rerun()

        st.divider()
        if st.button("Log out", use_container_width=True):
            documents.cleanup_unsaved_documents(st.session_state.user["id"])
            for key in defaults:
                st.session_state[key] = defaults[key]
            st.rerun()


# =================================================================
# UPLOAD / ATTACH CONTROLS (right side, sits just above the input bar)
# =================================================================
def render_attach_controls():
    cols = st.columns(2)

    with cols[0]:
        with st.popover("Upload PDF", use_container_width=True):
            pdf_file = st.file_uploader("PDF", type=["pdf"], label_visibility="collapsed", key="main_pdf_uploader")
            save_choice = st.checkbox("Save to my library", value=True, key="main_pdf_save")
            if pdf_file and st.button("Add", key="main_pdf_add", use_container_width=True):
                _process_upload(pdf_file, save_choice)

    with cols[1]:
        with st.popover("Upload Image", use_container_width=True):
            img_file = st.file_uploader("Image", type=["png", "jpg", "jpeg"], label_visibility="collapsed", key="main_img_uploader")
            if img_file:
                st.info("Image received. Text extraction from images isn't wired up yet - PDF upload is fully supported.")


# =================================================================
# CHAT TAB
# =================================================================
def render_chat(doc_id: str):
    use_library = st.radio(
        "Answer using the uploaded document?", ["Yes", "No"],
        horizontal=True, key="use_library_toggle",
        help="Yes = answers are grounded strictly in your document, with citations. No = general knowledge, not tied to the document.",
    ) == "Yes"

    if use_library:
        st.caption("Answers are grounded in your uploaded document, with page references. Responses are capped at roughly 5,000 words.")
    else:
        st.caption("General mode - answers are not restricted to your document.")

    for i, msg in enumerate(st.session_state.messages):
        role = msg["role"]
        st.markdown(f'<div class="chat-row {role}"><div class="chat-bubble {role}">{msg["content"]}</div></div>',
                     unsafe_allow_html=True)
        if role == "assistant" and msg.get("citations"):
            tags = "".join(
                f'<span class="ref-card"><b>p.{c.get("page","?")}</b> - {c["snippet"][:80]}...</span>'
                for c in msg["citations"]
            )
            st.markdown(tags, unsafe_allow_html=True)
        if role == "assistant" and msg.get("follow_ups"):
            cols = st.columns(len(msg["follow_ups"]))
            for j, q in enumerate(msg["follow_ups"]):
                if cols[j].button(q, key=f"followup_{i}_{j}", use_container_width=True):
                    _send_message(doc_id, q, use_library)
                    st.rerun()

    if st.session_state.messages:
        st.divider()
        _render_export("chat", _chat_transcript())

    render_attach_controls()
    user_input = st.chat_input("Ask something...")
    if user_input:
        _send_message(doc_id, user_input, use_library)
        st.rerun()


def _send_message(doc_id: str, message: str, use_library: bool = True):
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]

    if not st.session_state.current_chat_id:
        title = message.strip()[:60] or "New chat"
        chat = database.create_chat(st.session_state.user["id"], doc_id, title)
        st.session_state.current_chat_id = chat["id"]

    st.session_state.messages.append({"role": "user", "content": message})
    database.add_chat_message(st.session_state.current_chat_id, "user", message)

    with st.spinner("Thinking..."):
        try:
            if use_library:
                retrieved = vector_store.query(doc_id, message)
                if not retrieved:
                    raise RuntimeError("Could not retrieve context for this document. Try re-uploading it.")
                result = cohere_service.rag_chat(message, retrieved, history)
                context_preview = " ".join(c["text"] for c in retrieved[:2])
            else:
                result = cohere_service.plain_chat(message, history)
                context_preview = message

            follow_ups = cohere_service.generate_followups(result["answer"], context_preview)
            citations = result.get("citations", [])
            st.session_state.messages.append({
                "role": "assistant",
                "content": result["answer"],
                "citations": citations,
                "follow_ups": follow_ups,
            })
            database.add_chat_message(st.session_state.current_chat_id, "assistant", result["answer"], citations, follow_ups)
        except Exception as e:
            error_text = f"Error: {e}"
            st.session_state.messages.append({"role": "assistant", "content": error_text, "citations": [], "follow_ups": []})
            database.add_chat_message(st.session_state.current_chat_id, "assistant", error_text)


def _chat_transcript() -> str:
    lines = []
    for m in st.session_state.messages:
        speaker = "You" if m["role"] == "user" else "Assistant"
        lines.append(f"{speaker}: {m['content']}")
    return "\n\n".join(lines)


# =================================================================
# SUMMARIZE TAB
# =================================================================
SUMMARY_MODES = {
    "Full summary (bullet points)": "full",
    "Page-by-page summary": "page_wise",
    "Section / chapter-wise summary": "chapter_wise",
    "Learning outcomes & implementation ideas": "learning_outcomes",
}


def render_summarize(doc_id: str):
    st.caption("Generate a structured summary of the whole document.")
    label = st.selectbox("Summary type", list(SUMMARY_MODES.keys()))
    mode = SUMMARY_MODES[label]

    if st.button("Generate summary", type="primary"):
        with st.spinner("Reading through the document..."):
            try:
                data = documents.get_full_text_and_pages(doc_id, st.session_state.user["id"])
                if mode == "full":
                    summary = cohere_service.summarize_full(data["full_text"])
                elif mode == "page_wise":
                    summary = cohere_service.summarize_page_wise(data["pages"])
                elif mode == "chapter_wise":
                    summary = cohere_service.summarize_chapter_wise(data["pages"])
                else:
                    summary = cohere_service.summarize_learning_outcomes(data["full_text"])
                st.session_state.summary_result = summary
            except Exception as e:
                st.error(f"Something went wrong: {e}")

    if st.session_state.summary_result:
        st.markdown("---")
        st.markdown(st.session_state.summary_result)
        st.markdown("---")
        _render_export("summary", st.session_state.summary_result)


def _render_export(kind: str, content: str):
    st.markdown("##### Export")
    c1, c2 = st.columns([1, 3])
    fmt = c1.selectbox("Format", ["txt", "docx", "pdf"], key=f"fmt_{kind}", label_visibility="collapsed")
    if c2.button(f"Prepare {fmt.upper()} download", key=f"export_btn_{kind}"):
        try:
            title = "Chat Transcript" if kind == "chat" else "Document Summary"
            path = export_service.export_content(title, content, fmt)
            with open(path, "rb") as f:
                file_bytes = f.read()
            media_types = {
                "txt": "text/plain",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "pdf": "application/pdf",
            }
            st.download_button(
                label=f"Download {fmt.upper()}",
                data=file_bytes,
                file_name=f"{title.replace(' ', '_')}.{fmt}",
                mime=media_types[fmt],
                key=f"download_{kind}_{fmt}",
            )
        except Exception as e:
            st.error(str(e))


# =================================================================
# MAIN
# =================================================================
def render_main():
    render_sidebar()

    if not st.session_state.active_doc_id:
        st.markdown('<div style="text-align:center; margin-top:7vh;">', unsafe_allow_html=True)
        st.markdown(
            f'<div class="app-title" style="font-size:2.5rem;">Welcome, {st.session_state.user["name"].split(" ")[0]}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="app-subtitle" style="font-size:1.05rem;">SCHOLAR - chat with your documents and generate grounded summaries.</div>',
            unsafe_allow_html=True,
        )
        st.markdown('</div>', unsafe_allow_html=True)

        render_attach_controls()
        landing_input = st.chat_input("Ask a question, or upload a document above to begin...")
        if landing_input:
            st.info("Upload a document first so there's something to answer from.")
        return

    tab_chat, tab_summary = st.tabs(["Chat", "Summarize"])
    with tab_chat:
        render_chat(st.session_state.active_doc_id)
    with tab_summary:
        render_summarize(st.session_state.active_doc_id)


if st.session_state.user:
    render_main()
else:
    render_auth()