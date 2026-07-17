"""
Design concept: "Reading Room" — serif headers, sans UI, monospace
citation tags styled like small library reference cards.
"""

LIGHT_VARS = """
    --bg: #F6F5F1;
    --surface: #FFFFFF;
    --surface-alt: #EFECE3;
    --border: #E2DFD6;
    --ink: #23272B;
    --ink-soft: #565B5F;
    --accent: #35605A;
    --accent-hover: #2A4C47;
    --gold: #C9A227;
    --bubble-user: #E9E5D8;
    --bubble-assistant: #FFFFFF;
"""

DARK_VARS = """
    --bg: #14181C;
    --surface: #1E242A;
    --surface-alt: #242B32;
    --border: #313A42;
    --ink: #E7E5DE;
    --ink-soft: #A6ADB4;
    --accent: #4F8F86;
    --accent-hover: #63A79D;
    --gold: #E0B94A;
    --bubble-user: #242B32;
    --bubble-assistant: #1E242A;
"""


def get_css(theme: str = "light") -> str:
    vars_block = DARK_VARS if theme == "dark" else LIGHT_VARS
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Lora:wght@500;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap');

:root {{
{vars_block}
}}

html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{
    background-color: var(--bg) !important;
    color: var(--ink) !important;
    font-family: 'Inter', sans-serif;
}}

[data-testid="stSidebar"] {{
    background-color: var(--surface-alt) !important;
    border-right: 1px solid var(--border);
}}

h1, h2, h3, .app-title {{
    font-family: 'Lora', serif !important;
    color: var(--ink) !important;
    letter-spacing: 0.2px;
}}

.app-title {{ font-size: 1.9rem; font-weight: 700; margin-bottom: 0; }}
.app-subtitle {{ font-family: 'Inter', sans-serif; color: var(--ink-soft); font-size: 0.95rem; margin-top: 2px; margin-bottom: 1.2rem; }}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] span,
[data-testid="stWidgetLabel"] p,
[data-testid="stCaptionContainer"] p,
[data-testid="stRadio"] label p,
[data-testid="stRadio"] label span,
label, .stMarkdown, .stCaption {{
    color: var(--ink) !important;
}}

.stButton > button, .stDownloadButton > button, [data-testid="stPopover"] button {{
    background-color: var(--accent) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'Inter', sans-serif;
    font-weight: 500;
    padding: 0.5rem 1.1rem;
    transition: background-color 0.15s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stPopover"] button:hover {{ background-color: var(--accent-hover) !important; }}

[data-testid="stSidebarUserContent"] {{
    padding-top: 0.5rem !important;
}}

.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {{
    background-color: var(--surface) !important;
    color: var(--ink) !important;
    caret-color: var(--accent) !important;
    border-radius: 6px !important;
    border: 1px solid var(--border) !important;
}}

.stTextInput input::placeholder {{
    color: var(--ink-soft) !important;
    opacity: 1 !important;
}}

[data-testid="stTabs"] button[role="tab"] p {{
    color: var(--ink) !important;
    font-weight: 600 !important;
    font-size: 1rem !important;
    opacity: 1 !important;
}}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {{
    color: var(--accent) !important;
}}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
    background-color: var(--accent) !important;
}}
[data-testid="stTabs"] [data-baseweb="tab-border"] {{
    background-color: var(--border) !important;
}}

.chat-row {{ display: flex; margin-bottom: 14px; }}
.chat-row.user {{ justify-content: flex-end; }}
.chat-row.assistant {{ justify-content: flex-start; }}

.chat-bubble {{
    max-width: 74%;
    padding: 12px 16px;
    border-radius: 10px;
    border: 1px solid var(--border);
    line-height: 1.5;
    font-size: 0.96rem;
}}
.chat-bubble.user {{ background-color: var(--bubble-user); border-top-right-radius: 2px; }}
.chat-bubble.assistant {{ background-color: var(--bubble-assistant); border-top-left-radius: 2px; }}

.ref-card {{
    display: inline-block;
    background-color: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--gold);
    border-radius: 3px;
    padding: 6px 10px;
    margin: 4px 6px 0 0;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.78rem;
    color: var(--ink-soft);
    max-width: 100%;
}}
.ref-card b {{ color: var(--ink); }}

.doc-card {{
    background-color: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 14px;
    margin-bottom: 8px;
}}

.chat-history-item {{
    background-color: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 6px;
    font-size: 0.85rem;
}}
.chat-history-item.active {{ border-color: var(--accent); }}

.sidebar-clock {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.8rem;
    color: var(--ink-soft);
    margin-bottom: 10px;
}}

hr {{ border-color: var(--border) !important; }}

/* The floating bar at the bottom of the page (chat_input) keeps its own
   dark background by default - force it to match the current theme. */
[data-testid="stBottomBlockContainer"],
[data-testid="stBottom"],
.stChatFloatingInputContainer,
[data-testid="stChatInput"] {{
    background-color: var(--bg) !important;
}}
[data-testid="stChatInput"] textarea {{
    background-color: var(--surface) !important;
    color: var(--ink) !important;
    border: 1px solid var(--border) !important;
}}
[data-testid="stChatInput"] textarea::placeholder {{
    color: var(--ink-soft) !important;
    opacity: 1 !important;
}}
#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
</style>
"""