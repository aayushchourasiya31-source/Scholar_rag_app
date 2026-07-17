"""
Document management — upload/index/list/delete — called directly as
Python functions from the Streamlit app (no HTTP layer in between).
"""
import os
import database
import pdf_processor
import vector_store
from config import UPLOAD_DIR, MAX_FILE_SIZE_MB


class DocumentError(Exception):
    pass


def save_and_index_document(user_id: str, filename: str, file_bytes: bytes, is_saved: bool = True) -> dict:
    if not filename.lower().endswith(".pdf"):
        raise DocumentError("Only PDF files are supported right now.")

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise DocumentError(f"File exceeds the {MAX_FILE_SIZE_MB}MB limit.")

    user_dir = os.path.join(UPLOAD_DIR, user_id)
    os.makedirs(user_dir, exist_ok=True)

    temp_path = os.path.join(user_dir, f"_tmp_{filename}")
    with open(temp_path, "wb") as f:
        f.write(file_bytes)

    processed = pdf_processor.process_pdf(temp_path)
    if not processed["chunks"]:
        os.remove(temp_path)
        raise DocumentError("No extractable text found in this PDF (it may be scanned/image-only).")

    doc = database.create_document(user_id, filename, processed["num_pages"], processed["num_chunks"], is_saved=is_saved)

    final_path = os.path.join(user_dir, f"{doc['id']}.pdf")
    os.rename(temp_path, final_path)

    vector_store.add_chunks(doc["id"], processed["chunks"])
    return doc


def list_user_documents(user_id: str) -> list[dict]:
    return database.list_documents(user_id)


def get_owned_document(doc_id: str, user_id: str) -> dict:
    doc = database.get_document(doc_id, user_id)
    if not doc:
        raise DocumentError("Document not found.")
    return doc


def delete_user_document(doc_id: str, user_id: str):
    get_owned_document(doc_id, user_id)  # raises if not owned
    vector_store.delete_collection(doc_id)
    database.delete_document(doc_id, user_id)
    file_path = os.path.join(UPLOAD_DIR, user_id, f"{doc_id}.pdf")
    if os.path.exists(file_path):
        os.remove(file_path)


def cleanup_unsaved_documents(user_id: str):
    """Deletes any documents the user chose not to keep in their library
    (their vector data, chat history, and file on disk are all removed)."""
    for doc in database.list_unsaved_documents(user_id):
        try:
            delete_user_document(doc["id"], user_id)
        except DocumentError:
            pass


def get_full_text_and_pages(doc_id: str, user_id: str) -> dict:
    doc = get_owned_document(doc_id, user_id)
    file_path = os.path.join(UPLOAD_DIR, user_id, f"{doc_id}.pdf")
    if not os.path.exists(file_path):
        raise DocumentError("Original file missing on disk.")
    pages = pdf_processor.extract_pages(file_path)
    full_text = pdf_processor.get_full_text(pages)
    return {"doc": doc, "pages": pages, "full_text": full_text}