"""
All calls to the Cohere API live here. Uses Cohere's native RAG support
(the `documents=` parameter on chat) which returns grounded answers with
citations out of the box.

Two chat modes are exposed:
  - rag_chat(): answers strictly from the retrieved document chunks
  - plain_chat(): ordinary conversation, not grounded in any document

Supports a per-user API key override: call set_api_key(key) once per
Streamlit rerun (app.py does this in the sidebar) before any of the
functions below are used. Passing None falls back to the app's default
key from config.COHERE_API_KEY.
"""
import cohere
from config import COHERE_API_KEY, COHERE_EMBED_MODEL, COHERE_CHAT_MODEL, MAX_RESPONSE_WORDS

_co = None
_active_api_key = None


def set_api_key(key: str | None):
    """Switches which API key subsequent calls use. Safe to call every rerun."""
    global _co, _active_api_key
    key = (key or "").strip() or None
    if key != _active_api_key:
        _co = None  # force the client to be rebuilt with the new key
    _active_api_key = key


def get_client() -> cohere.Client:
    global _co
    if _co is None:
        key = _active_api_key or COHERE_API_KEY
        if not key:
            raise RuntimeError(
                "No API key is set. Add one to your .env file, or add a key in the sidebar. "
                "Get a free trial key at https://dashboard.cohere.com/api-keys"
            )
        _co = cohere.Client(key)
    return _co


# ---------- Embeddings ----------

def embed_documents(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    co = get_client()
    resp = co.embed(texts=texts, model=COHERE_EMBED_MODEL, input_type="search_document")
    return resp.embeddings


def embed_query(text: str) -> list[float]:
    co = get_client()
    resp = co.embed(texts=[text], model=COHERE_EMBED_MODEL, input_type="search_query")
    return resp.embeddings[0]


# ---------- RAG Chat (grounded in the uploaded document) ----------

def rag_chat(message: str, retrieved_chunks: list[dict], chat_history: list[dict] = None) -> dict:
    co = get_client()
    documents = [{"title": f"Page {c.get('page', '?')}", "snippet": c["text"]} for c in retrieved_chunks]

    formatted_history = []
    for turn in (chat_history or []):
        role = "USER" if turn.get("role") == "user" else "CHATBOT"
        formatted_history.append({"role": role, "message": turn.get("content", "")})

    response = co.chat(
        message=message, model=COHERE_CHAT_MODEL, documents=documents,
        chat_history=formatted_history, temperature=0.3,
        max_tokens=min(MAX_RESPONSE_WORDS * 2, 4000),
        preamble="Answer using only the information in the provided document excerpts. "
                 "If the document does not contain the answer, say so plainly instead of guessing.",
    )

    answer = response.text
    citations = []
    raw_citations = getattr(response, "citations", None) or []
    doc_lookup = {str(i): d for i, d in enumerate(documents)}

    for cite in raw_citations:
        cited_text = getattr(cite, "text", "")
        doc_ids = getattr(cite, "document_ids", []) or []
        for doc_id in doc_ids:
            idx = doc_id.split("_")[-1] if "_" in doc_id else doc_id
            src = doc_lookup.get(idx)
            if src:
                citations.append({
                    "text": cited_text,
                    "page": src["title"].replace("Page ", ""),
                    "snippet": src["snippet"][:200],
                })

    return {"answer": answer, "citations": citations}


# ---------- Plain chat (general knowledge, not grounded in the document) ----------

def plain_chat(message: str, chat_history: list[dict] = None) -> dict:
    co = get_client()
    formatted_history = []
    for turn in (chat_history or []):
        role = "USER" if turn.get("role") == "user" else "CHATBOT"
        formatted_history.append({"role": role, "message": turn.get("content", "")})

    response = co.chat(
        message=message, model=COHERE_CHAT_MODEL,
        chat_history=formatted_history, temperature=0.5,
        max_tokens=min(MAX_RESPONSE_WORDS * 2, 4000),
    )
    return {"answer": response.text, "citations": []}


def generate_followups(last_answer: str, topic_context: str) -> list[str]:
    co = get_client()
    prompt = (
        "Based on this answer, suggest exactly 3 short, specific follow-up questions "
        "the reader might naturally ask next. Return ONLY the 3 questions, one per line, "
        "no numbering.\n\n"
        f"Answer given:\n{last_answer[:1500]}\n\n"
        f"Context (brief):\n{topic_context[:1000]}"
    )
    response = co.chat(message=prompt, model=COHERE_CHAT_MODEL, temperature=0.5, max_tokens=200)
    lines = [l.strip("-• ").strip() for l in response.text.split("\n") if l.strip()]
    return lines[:3]


# ---------- Summarization ----------

def _chat_simple(prompt: str, max_tokens: int = 1200) -> str:
    co = get_client()
    response = co.chat(message=prompt, model=COHERE_CHAT_MODEL, temperature=0.3, max_tokens=max_tokens)
    return response.text


def _summarize_section(text: str, style_instruction: str) -> str:
    prompt = f"{style_instruction}\n\nText:\n{text[:9000]}"
    return _chat_simple(prompt)


def summarize_full(full_text: str) -> str:
    style = "Summarize the following text in clear, well-organized bullet points. Cover the main ideas, key facts, and conclusions."
    section_size = 9000
    if len(full_text) <= section_size:
        return _summarize_section(full_text, style)
    sections = [full_text[i:i + section_size] for i in range(0, len(full_text), section_size)]
    partial_summaries = [_summarize_section(s, style) for s in sections]
    combined = "\n\n".join(partial_summaries)
    final_prompt = (
        "The following are bullet-point summaries of consecutive sections of a longer document. "
        "Merge them into a single, coherent, de-duplicated bullet-point summary of the whole document.\n\n"
        f"{combined[:9000]}"
    )
    return _chat_simple(final_prompt, max_tokens=1500)


def summarize_page_wise(pages: list[dict], max_pages: int = 60) -> str:
    results = []
    for page_data in pages[:max_pages]:
        if not page_data["text"].strip():
            continue
        style = f"Summarize page {page_data['page']} of a document in 2-3 concise bullet points."
        summary = _summarize_section(page_data["text"], style)
        results.append(f"Page {page_data['page']}\n{summary}")
    if len(pages) > max_pages:
        results.append(f"\n(Only the first {max_pages} pages were summarized individually to limit API usage.)")
    return "\n\n".join(results)


def summarize_chapter_wise(pages: list[dict], pages_per_section: int = 15) -> str:
    results = []
    for i in range(0, len(pages), pages_per_section):
        group = pages[i:i + pages_per_section]
        text = "\n\n".join(p["text"] for p in group if p["text"])
        if not text.strip():
            continue
        start_page, end_page = group[0]["page"], group[-1]["page"]
        style = f"Summarize this section (pages {start_page}-{end_page}) in organized bullet points covering its key content."
        summary = _summarize_section(text, style)
        results.append(f"Section: Pages {start_page}-{end_page}\n{summary}")
    return "\n\n".join(results)


def summarize_learning_outcomes(full_text: str) -> str:
    style = (
        "Read the following text and extract: (1) the key learning outcomes / takeaways, "
        "(2) main concepts or theories introduced, and (3) practical ideas for how a reader "
        "could apply or implement this content. Format clearly with headers and bullet points."
    )
    if len(full_text) <= 9000:
        return _summarize_section(full_text, style)
    sections = [full_text[i:i + 9000] for i in range(0, len(full_text), 9000)]
    partials = [_summarize_section(s, style) for s in sections]
    combined = "\n\n".join(partials)
    final_prompt = (
        "Merge these partial notes (learning outcomes, key concepts, implementation ideas) "
        "from sections of the same document into one clean, de-duplicated set of headers and bullets.\n\n"
        f"{combined[:9000]}"
    )
    return _chat_simple(final_prompt, max_tokens=1500)