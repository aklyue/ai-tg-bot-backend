import os
import time
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    VectorParams,
    Filter,
    FieldCondition,
    MatchAny,
)
from typing import List, Optional
import asyncio

from dotenv import load_dotenv
from bot.config import (
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_EMBEDDING_MODEL,
    OPENAI_LLM_MODEL,
    OPENAI_LLM_TEMPERATURE,
    QDRANT_URL,
    QDRANT_API_KEY,
    QDRANT_HOST,
    QDRANT_PORT,
    QDRANT_COLLECTION_NAME,
    QDRANT_VECTOR_SIZE,
    QDRANT_RETRIES,
    QDRANT_RETRY_DELAY,
    MIN_RELEVANCE_SCORE,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    SEARCH_K,
    SEARCH_FETCH_K,
    FALLBACK_SEARCH_K,
    FALLBACK_SEARCH_FETCH_K,
)

load_dotenv()

if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY не указан в .env")

client = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
    check_compatibility=False,
)

embeddings = OpenAIEmbeddings(
    model=OPENAI_EMBEDDING_MODEL,
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_BASE_URL,
)
llm = ChatOpenAI(
    model=OPENAI_LLM_MODEL,
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_BASE_URL,
    temperature=OPENAI_LLM_TEMPERATURE,
    streaming=True,
)

COLLECTION_NAME = QDRANT_COLLECTION_NAME
VECTOR_SIZE = QDRANT_VECTOR_SIZE


def collection_exists_safe(retries: int = QDRANT_RETRIES) -> bool:
    """Проверить коллекцию с коротким retry, если Qdrant еще не готов."""
    last_error = None
    for attempt in range(retries):
        try:
            return client.collection_exists(COLLECTION_NAME)
        except Exception as e:
            last_error = e
            if attempt < retries - 1:
                time.sleep(QDRANT_RETRY_DELAY)

    print(f"Qdrant недоступен: {last_error}")
    return False


def ensure_collection_exists():
    """Создать коллекцию если не существует"""
    if not collection_exists_safe():
        try:
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )
        except Exception as e:
            print(f"Не удалось создать коллекцию Qdrant: {e}")


def clear_collection():
    """Очистить коллекцию"""
    if collection_exists_safe():
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception as e:
            print(f"Не удалось удалить коллекцию Qdrant: {e}")


def list_sources():
    """Вывести абсолютно все уникальные источники, которые реально лежат в Qdrant."""
    if not collection_exists_safe():
        print("Коллекция knowledge_base не найдена или Qdrant недоступен")
        return []

    all_sources = set()
    next_page_offset = None

    while True:
        points, next_page_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            offset=next_page_offset,
            with_payload=True,
            with_vectors=False,
        )

        for point in points:
            payload = point.payload or {}
            source = payload.get("metadata", {}).get("source") or payload.get("source")
            if source:
                all_sources.add(source)

        if next_page_offset is None:
            break

    sorted_sources = sorted(all_sources)

    for source in sorted_sources:
        print(source)

    return sorted_sources


def add_documents_to_db(text: str, metadata: dict):
    """Добавить документ в базу знаний (синхронная функция)"""
    ensure_collection_exists()

    # Разбиваем текст на чанки
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    docs = text_splitter.create_documents([text], metadatas=[metadata])

    # Добавляем в Qdrant
    vs = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )
    vs.add_documents(docs)


def _search_relevant_docs(vs: QdrantVectorStore, query: str, k: int):
    """Вернуть только достаточно релевантные документы для ответа."""
    results = vs.similarity_search_with_score(query, k=k)
    return [doc for doc, score in results if score >= MIN_RELEVANCE_SCORE]


def _search_docs_fallback(vs: QdrantVectorStore, query: str, k: int):
    """Fallback для явно названных ЖК, если score-фильтр оказался слишком строгим."""
    return vs.similarity_search(query, k=k)


def _build_prompt_and_search(query: str, history: Optional[List] = None):
    """
    Выполняет поиск по Qdrant и возвращает:
        context: str | None
        projects: list[str]
        unique_docs: list[Document]
    """

    if not client.collection_exists(collection_name=COLLECTION_NAME):
        print(f"DEBUG: Коллекция '{COLLECTION_NAME}' не существует")
        return None, [], []

    search_query = query.strip()

    if history:
        prev_questions = [
            msg[1]
            for msg in history[-4:]
            if isinstance(msg, (list, tuple)) and len(msg) >= 2 and msg[0] == "user"
        ]

        if prev_questions:
            search_query = " ".join(prev_questions[-2:] + [query])
            search_query = " ".join(dict.fromkeys(search_query.split()))

    print(f"\nDEBUG: search_query = {search_query}")

    vs = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )

    query_lower = query.lower()

    projects = []

    if any(x in query_lower for x in ["алиса", "alisa"]):
        projects.append("Алиса")

    if any(x in query_lower for x in ["бестселлер", "bestseller"]):
        projects.append("Бестселлер")

    print(f"DEBUG: projects = {projects}")

    qdrant_filter = None

    if projects:
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="metadata.project",
                    match=MatchAny(any=projects),
                )
            ]
        )

    try:
        if qdrant_filter:
            docs = vs.max_marginal_relevance_search(
                search_query,
                k=SEARCH_K,
                fetch_k=SEARCH_FETCH_K,
                filter=qdrant_filter,
            )
        else:
            docs = vs.max_marginal_relevance_search(
                search_query,
                k=SEARCH_K,
                fetch_k=SEARCH_FETCH_K,
            )

        # fallback
        if not docs:
            print("DEBUG: fallback без фильтра")

            docs = vs.max_marginal_relevance_search(
                search_query,
                k=FALLBACK_SEARCH_K,
                fetch_k=FALLBACK_SEARCH_FETCH_K,
            )

            print(f"DEBUG: найдено без фильтра = {len(docs)}")

    except Exception as e:
        import traceback

        traceback.print_exc()

    if docs:
        for i, doc in enumerate(docs):
            print("\n" + "=" * 80)
            print(f"Документ {i + 1}")

            print("metadata:")
            print(doc.metadata)

            print("content:")
            print(doc.page_content[:300])

    seen = set()
    unique_docs = []

    for doc in docs:
        text = doc.page_content.strip()

        if text and text not in seen:
            seen.add(text)
            unique_docs.append(doc)

    print(f"\nDEBUG: после дедупликации = {len(unique_docs)}")

    if not unique_docs:
        return None, projects, []

    context_parts = []

    for doc in unique_docs:
        source = doc.metadata.get("source", "unknown")
        project = doc.metadata.get("project", "unknown")

        context_parts.append(f"""Источник: {source}
Проект: {project}

{doc.page_content}
""")

    context = "\n\n------------------------\n\n".join(context_parts)

    print("\n" + "=" * 80)
    print("КОНТЕКСТ ДЛЯ LLM")
    print("=" * 80)
    print(context[:5000])
    print("=" * 80)

    return context, projects, unique_docs


async def get_answer_stream(query: str, history: Optional[List] = None):
    """Генератор для стриминга ответа от LLM с реальным streaming"""
    context, projects, docs = await asyncio.to_thread(
        _build_prompt_and_search, query, history
    )

    if context is None:
        yield "Извините, я не нашел информации по вашему вопросу. Пожалуйста, свяжитесь с менеджером."
        return

    messages = [
        (
            "system",
            "Ты — ассистент агента по недвижимости. Отвечай на русском языке, подробно и по делу. Используй ТОЛЬКО информацию из контекста. Если данных нет — скажи, что не знаешь. Никогда не выдумывай.",
        ),
    ]

    if history:
        for role, text in history[-6:]:
            messages.append(("human" if role == "user" else "ai", text))

    projects_str = ", ".join(projects) if projects else "..."
    user_message = (
        f"Вопрос: {query}\n\n"
        f"ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ:\n{context}\n\n"
        f"Правила:\n"
        f"- Если в информации выше есть данные по вопросу — ответь на основе этих данных.\n"
        f"- Если вопрос про несколько ЖК ({projects_str}) — дай информацию по КАЖДОМУ.\n"
        f"- Если информации нет — скажи, что не знаешь.\n"
        f"- Не выдумывай ничего.\n"
        f"- СТРОГОЕ ФОРМАТИРОВАНИЕ ДЛЯ TELEGRAM HTML:\n"
        f"  1. Пиши ответ БЕЗ использования Markdown (ЗАПРЕЩЕНЫ символы **, #, _, `).\n"
        f"  2. Для выделения используй исключительно HTML-теги: <b>жирный</b>, <i>курсив</i>, <code>код</code>.\n"
        f"  3. Всегда закрывай открытые теги (недопустимо оставить <b> без </b>).\n"
        f"  4. Для списков используй обычный перенос строки и дефисы. Теги <ul>, <li> и <br> ЗАПРЕЩЕНЫ.\n"
        f"  5. Если не уверен в валидности HTML-тегов, отдавай чистый текст без какого-либо форматирования.\n\n"
        f"Ответ:"
    )

    messages.append(("human", user_message))

    prompt = ChatPromptTemplate.from_messages(messages)
    chain = prompt | llm

    async for chunk in chain.astream({}):
        if hasattr(chunk, "content"):
            yield chunk.content
        else:
            yield str(chunk)


async def get_answer(query: str, history: Optional[List] = None) -> str:
    """Асинхронный ответ (обертка над синхронным)"""
    context, projects, docs = await asyncio.to_thread(
        _build_prompt_and_search, query, history
    )

    if context is None:
        return "Извините, я не нашел информации по вашему вопросу. Пожалуйста, свяжитесь с менеджером."

    messages = [
        (
            "system",
            "Ты — ассистент агента по недвижимости. Отвечай на русском языке, подробно и по делу. Используй ТОЛЬКО информацию из контекста. Если данных нет — скажи, что не знаешь. Никогда не выдумывай.",
        ),
    ]

    if history:
        for role, text in history[-6:]:
            messages.append(("human" if role == "user" else "ai", text))

    projects_str = ", ".join(projects) if projects else "..."
    user_message = (
        f"Вопрос: {query}\n\n"
        f"ИНФОРМАЦИЯ ИЗ БАЗЫ ЗНАНИЙ:\n{context}\n\n"
        f"Правила:\n"
        f"- Если в информации выше есть данные по вопросу — ответь на основе этих данных\n"
        f"- Если вопрос про несколько ЖК ({projects_str}) — дай информацию по КАЖДОМУ\n"
        f"- Если информации нет — скажи, что не знаешь\n"
        f"- Не выдумывай ничего\n\n"
        f"Ответ:"
    )

    messages.append(("human", user_message))

    prompt = ChatPromptTemplate.from_messages(messages)
    chain = prompt | llm

    answer = await chain.ainvoke({})

    content = answer.content if hasattr(answer, "content") else str(answer)

    if not content or len(content.strip()) < 10:
        return "Извините, я не нашел информации. Пожалуйста, свяжитесь с менеджером."

    return content