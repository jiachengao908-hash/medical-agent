import xxhash
import datetime
import os
import re
# from service.core.rag.app.naive  import  chunk
from service.core.rag.app.manual  import  chunk
from service.core.rag.utils.es_conn import ESConnection
from service.core.rag.nlp.model import generate_embedding


def dummy(prog=None, msg=""):
    pass

def _documents_have_text(documents):
    for item in documents or []:
        if (item.get("content_with_weight") or item.get("content_ltks") or "").strip():
            return True
    return False


def _parse_manual_plain(file_path):
    try:
        # Use plain-text layout mode first for normal text-based PDF/DOCX files.
        return chunk(file_path, callback=dummy, layout_recognize="Plain Text")
    except Exception as exc:
        print(f"manual plain parse failed: {exc}")
        return []


def _parse_ocr(file_path):
    if os.path.splitext(file_path)[1].lower() != ".pdf":
        return []
    try:
        print("plain text parse empty/failed, trying OCR parse...")
        return chunk(file_path, callback=dummy, layout_recognize="DeepDOC")
    except Exception as exc:
        print(f"OCR parse failed: {exc}")
        return []


def parse(file_path):
    documents, _ = parse_with_strategy(file_path)
    return documents


def parse_with_strategy(file_path):
    documents = _parse_manual_plain(file_path)
    if _documents_have_text(documents):
        return documents, "manual_plain"

    documents = _build_simple_items(file_path)
    if _documents_have_text(documents):
        return documents, "simple_text"

    documents = _parse_ocr(file_path)
    if _documents_have_text(documents):
        return documents, "ocr"

    return _build_placeholder_item(file_path), "placeholder"


def _split_text(text, chunk_size=900, overlap=120):
    parts = []
    start = 0
    text = re.sub(r"\s+", " ", text).strip()
    while start < len(text):
        end = min(start + chunk_size, len(text))
        piece = text[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return parts


def _build_simple_items(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    text = ""

    if ext == ".pdf":
        try:
            import pdfplumber

            with pdfplumber.open(file_path) as pdf:
                pages = [(p.extract_text() or "") for p in pdf.pages]
                text = "\n".join([p for p in pages if p.strip()])
        except Exception:
            text = ""
        if not text:
            try:
                from pypdf import PdfReader

                reader = PdfReader(file_path)
                pages = [(p.extract_text() or "") for p in reader.pages]
                text = "\n".join([p for p in pages if p.strip()])
            except Exception:
                text = ""

    elif ext == ".docx":
        try:
            from docx import Document

            doc = Document(file_path)
            text = "\n".join([p.text for p in doc.paragraphs if p.text and p.text.strip()])
        except Exception:
            text = ""

    chunks = _split_text(text)
    file_name = os.path.basename(file_path)
    items = []
    for c in chunks:
        items.append(
            {
                "content_ltks": c,
                "content_with_weight": c,
                "content_sm_ltks": c,
                "docnm_kwd": file_name,
                "title_tks": file_name,
            }
        )
    return items


def _build_placeholder_item(file_path):
    file_name = os.path.basename(file_path)
    text = (
        f"文件《{file_name}》已上传，但未提取到可用正文。"
        "系统已尝试普通文本解析和 OCR 解析，仍未获得有效文本。"
        "建议上传可复制文本的 PDF/DOCX，或检查扫描件清晰度后重新上传。"
    )
    return [
        {
            "content_ltks": text,
            "content_with_weight": text,
            "content_sm_ltks": text,
            "docnm_kwd": file_name,
            "title_tks": file_name,
        }
    ]



def inspect_file_content(file_path, preview_chars=500):
    """
    调试用：只解析，不入 ES、不做向量化。
    返回解析路径、分块数量、文本预览。
    """
    documents, parser_used = parse_with_strategy(file_path)

    texts = []
    for item in documents:
        text = (item.get("content_with_weight") or "").strip()
        if text:
            texts.append(text)
    merged = "\n".join(texts).strip()
    return {
        "parser_used": parser_used,
        "chunk_count": len(documents),
        "has_text": bool(merged),
        "preview": merged[:preview_chars],
    }


def process_item(item, file_name, session_id):
    """
    处理单条数据
    """
    # 生成 chunk_id
    chunck_id = xxhash.xxh64((item["content_with_weight"] + session_id).encode("utf-8")).hexdigest()

    # 构建数据字典
    d = {
        "id": chunck_id,
        "content_ltks": item["content_ltks"],
        "content_with_weight": item["content_with_weight"],
        "content_sm_ltks": item["content_sm_ltks"],
        "important_kwd": [],
        "important_tks": [],
        "question_kwd": [],
        "question_tks": [],
        "create_time": str(datetime.datetime.now()).replace("T", " ")[:19],
        "create_timestamp_flt": datetime.datetime.now().timestamp()
    }

    d["kb_id"] = session_id
    d["docnm_kwd"] = item["docnm_kwd"]
    d["title_tks"] = item["title_tks"]
    d["doc_id"] = xxhash.xxh64(file_name.encode("utf-8")).hexdigest()
    d["docnm"] = file_name

    v = generate_embedding(item["content_with_weight"])
    if not v:
        raise RuntimeError("向量生成失败，请检查模型 API Key、网络连通性和嵌入模型配置。")

    # 将嵌入向量存储到字典中
    d["q_%d_vec" % len(v)] = v
    return d

def execute_insert_process(file_path, file_name, index_name):
    """
    执行文档处理和插入 Elasticsearch 的函数
    :param file_path: 文件路径
    :param file_name: 文件名
    :param index_name: ES 索引名 ("common" 为公共知识库, user_id 为用户私有)
    """
    documents, parser_used = parse_with_strategy(file_path)
    print(f"document parser used: {parser_used}")
    result = []
    for item in documents:
        try:
            processed_item = process_item(item, file_name, index_name)
            result.append(processed_item)
        except Exception as exc:
            print(f"process_item skipped due to error: {exc}")
            continue
    if not result:
        # Last resort: force a placeholder chunk so upload can succeed and user can see remediation tips.
        fallback_item = _build_placeholder_item(file_path)[0]
        result.append(process_item(fallback_item, file_name, index_name))
    
    # 创建 ESConnection 的实例
    es_connection = ESConnection()
    # 通过实例调用 insert 方法
    es_connection.insert(documents=result, indexName=index_name)



import json
import os

if __name__ == "__main__":
    file_path = "/mnt/d/wsl/project/gsk-poc/storage/file/【兴证电子】世运电路2023中报点评.pdf"
    session_id = "40e2743ccffa4207"
    output_file = "/mnt/d/wsl/project/gsk-poc/storage/output/result.json"

    # 如果本地文件不存在，则解析文件并保存结果
    if not os.path.exists(output_file):
        documents = parse(file_path)
        
        # 处理每个文档
        result = []
        for item in documents:
            processed_item = process_item(item, file_path, session_id)
            result.append(processed_item)

        # 将结果保存到本地文件
        os.makedirs(os.path.dirname(output_file), exist_ok=True)  # 确保目录存在
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=4)
        print(f"结果已保存到本地文件: {output_file}")
    else:
        # 如果本地文件存在，则从文件中读取结果
        with open(output_file, "r", encoding="utf-8") as f:
            result = json.load(f)
        print(f"从本地文件加载结果: {output_file}")

    # # 打印结果以便检查
    # print("加载的数据内容：")
    # print(json.dumps(result, ensure_ascii=False, indent=4))

    # 创建 ESConnection 的实例
    es_connection = ESConnection()
    # 通过实例调用 insert 方法
    es_connection.insert(documents=result, indexName="世运电路2023中报点评")
