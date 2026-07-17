====================================================================
SCHOLAR - Document Assistant (standalone edition)
README - current state
====================================================================

WHAT THIS IS
--------------------------------------------------------------------
A single Streamlit app (no separate backend server) that lets you:
- Create an account and log in
- Upload PDF documents
- Chat with a document using RAG (Retrieval-Augmented Generation),
  with page citations
- Or chat in general LLM mode, not tied to any document
- Generate structured summaries of a document (4 different styles)
- Export any chat or summary as .txt, .docx, or .pdf
- Keep a running library of your documents and full chat history
- Add your own API key(s) instead of the app's default one

Everything runs in one Python process. Storage is local: SQLite for
accounts/documents/chats, ChromaDB for the document search index.


====================================================================
PROJECT FILES
====================================================================
app.py               Main Streamlit app - all screens and page logic
config.py            Settings (API key, file paths, chunk size, limits)
database.py          SQLite - users, documents, chats, messages, API keys
auth.py              Password hashing (no plaintext passwords stored)
documents.py         Upload/index/list/delete documents
pdf_processor.py     Extracts text from PDFs and splits it into chunks
vector_store.py      ChromaDB wrapper - stores and searches document chunks
cohere_service.py    All AI calls: embeddings, RAG chat, plain chat,
                     summarization, follow-up question suggestions
export_service.py    Builds downloadable .txt / .docx / .pdf files
styles.py            All custom CSS (light/dark theme, layout, colors)
requirements.txt     Python packages needed
.env.example         Template for your .env file (copy and fill in)
data/                Created automatically: app.db (SQLite), chroma_db/,
                     uploads/, exports/


====================================================================
CURRENT FEATURES (all working as of this version)
====================================================================

ACCOUNTS
- Email + password signup and login
- Passwords hashed with PBKDF2-HMAC-SHA256 (never stored in plain text)

SIDEBAR (left side)
- "SCHOLAR" title and current date/time at the very top
- Appearance: Light / Dark toggle (readable text in both modes)
- API Keys - collapsible section:
    * Add any named key (not locked to "Cohere" branding)
    * Mark one key as "active"; remove keys you no longer want
    * Note: only Cohere-compatible keys currently produce answers,
      since Cohere is the only connected AI provider right now
- Library - collapsed by default like a closed folder; expand to see
  your uploaded documents, open one, or delete it
    * Each document can be marked "Save to my library" or left
      temporary - temporary documents are deleted automatically when
      you log out
- Chat History - collapsed by default; expand to see every past
  conversation, reopen one (including its citations), or delete it
  * "New chat" button starts a fresh conversation
- Log out (also cleans up any temporary/unsaved documents)

MAIN AREA (right side)
- Centered welcome screen when no document is open yet
- Upload controls (PDF and Image) live ONLY here, not in the sidebar
    * Upload PDF: works fully - extracts and indexes text
    * Upload Image: accepts the file, but text extraction from images
      (OCR) is NOT implemented yet - shown as a clear "not wired up
      yet" message rather than failing silently
- Message box is pinned to the bottom of the page, upload controls
  sit just above it (chat-app style layout)

CHAT TAB
- "Answer using the uploaded document?" Yes / No toggle:
    * YES = RAG mode - answer is extracted strictly from your
      document's content, with page citations shown under the answer
    * NO  = general LLM mode - ordinary conversation, not restricted
      to the document, no citations
- Auto-suggested follow-up questions after every answer
- Full chat history is saved permanently (per conversation)
- Export the current conversation as .txt / .docx / .pdf

SUMMARIZE TAB
- Full summary (bullet points)
- Page-by-page summary
- Section / chapter-wise summary (approximated as fixed page blocks)
- Learning outcomes & implementation ideas
- Export any summary as .txt / .docx / .pdf

BRANDING
- App name throughout the UI is "SCHOLAR" (renamed from the original
  "Reading Room" working title)
- No emoji anywhere in the interface - plain text labels only, for a
  clean, monochrome look


====================================================================
KNOWN LIMITATIONS / NOT YET BUILT
====================================================================
- Image upload does not extract text yet (no OCR) - PDFs only for now
- Camera and microphone capture are not included in this version
- Chapter-wise summaries are approximated using fixed page ranges,
  not real chapter/heading detection
- Multiple API keys can be stored, but only Cohere-format keys work
  for actually generating answers (no other AI providers connected)
- No multi-document search (one document open/chatted with at a time)
- Single-user-per-machine app - not designed for many simultaneous
  users on a shared server


====================================================================
SETUP (Windows / VS Code)
====================================================================
1. Get a free Cohere API key: https://dashboard.cohere.com/api-keys
2. Open this folder in VS Code, open a terminal, then run:
     python -m venv venv
     venv\Scripts\activate
     pip install -r requirements.txt
3. Copy .env.example to .env, then edit .env and paste your key:
     COHERE_API_KEY=your-actual-key-here
4. Run the app:
     streamlit run app.py
5. It opens at http://localhost:8501 in your browser.

Every time after the first setup, you only need:
     venv\Scripts\activate
     streamlit run app.py


====================================================================
TROUBLESHOOTING
====================================================================
- "Incorrect API key provided" -> check .env has your real key with
  no extra spaces or quotes, then fully restart (Ctrl+C, then
  streamlit run app.py again) - .env is only read at startup.

- "no such column" database errors -> usually means an older data/app.db
  file is missing a newer column. database.py automatically adds
  missing columns on startup, so just restart the app; if it still
  fails, close the app and delete data/app.db (this resets accounts
  and documents, so only do this if you don't need to keep them).

- "module 'cohere_service' has no attribute ..." -> the version of
  cohere_service.py on disk is out of date. Replace the whole file
  with the latest one and restart (Ctrl+C, then streamlit run app.py).

- A code change doesn't seem to appear in the browser -> press Ctrl+S
  on the edited file, then click into the browser tab and press R,
  or fully restart the terminal process.
