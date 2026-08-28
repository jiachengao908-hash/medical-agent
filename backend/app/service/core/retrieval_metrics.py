import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _safe_float(value: Any) -> Optional[float]:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def get_metrics_file_path() -> Path:
    env_path = os.getenv("RETRIEVAL_METRICS_FILE")
    if env_path:
        return Path(env_path).expanduser()
    app_root = Path(__file__).resolve().parents[2]
    return app_root / "storage" / "retrieval_metrics" / "retrieval_metrics.jsonl"


def _resolve_result_list(result: Any) -> List[Any]:
    if isinstance(result, list):
        return result
    return []


def build_retrieval_metrics(
    action_name: str,
    prompt: str,
    result: Any,
    top_k: int = 5,
) -> Dict[str, Any]:
    result_list = _resolve_result_list(result)
    result_count = len(result_list)

    is_error = isinstance(result, str) and any(k in result for k in ("错误", "失败", "不可用"))
    hit = (result_count > 0) and (not is_error)
    recall_at_k = round(min(result_count, top_k) / top_k, 4) if top_k > 0 else 0.0

    similarities: List[float] = []
    vector_similarities: List[float] = []
    term_similarities: List[float] = []
    unique_doc_ids = set()

    for item in result_list:
        if not isinstance(item, dict):
            continue
        sim = _safe_float(item.get("similarity"))
        vec_sim = _safe_float(item.get("vector_similarity"))
        term_sim = _safe_float(item.get("term_similarity"))
        if sim is not None:
            similarities.append(sim)
        if vec_sim is not None:
            vector_similarities.append(vec_sim)
        if term_sim is not None:
            term_similarities.append(term_sim)

        doc_identifier = item.get("document_id") or item.get("doc_id") or item.get("url")
        if doc_identifier:
            unique_doc_ids.add(str(doc_identifier))

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "action_name": action_name,
        "query": prompt,
        "query_length": len(prompt),
        "top_k": top_k,
        "result_count": result_count,
        "hit": hit,
        "status": "error" if is_error else ("success" if hit else "empty"),
        "recall_at_k": recall_at_k,
        "avg_similarity": round(sum(similarities) / len(similarities), 6) if similarities else None,
        "max_similarity": round(max(similarities), 6) if similarities else None,
        "avg_vector_similarity": round(sum(vector_similarities) / len(vector_similarities), 6)
        if vector_similarities
        else None,
        "avg_term_similarity": round(sum(term_similarities) / len(term_similarities), 6)
        if term_similarities
        else None,
        "unique_doc_count": len(unique_doc_ids),
    }


def record_retrieval_metrics(metrics: Dict[str, Any]) -> str:
    metrics_path = get_metrics_file_path()
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    with metrics_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(metrics, ensure_ascii=False) + "\n")
    return str(metrics_path)


def print_retrieval_metrics(metrics: Dict[str, Any], metrics_file: Optional[str] = None) -> None:
    top_k = metrics.get("top_k", 5)
    message = (
        f"[RetrievalMetrics] tool={metrics.get('action_name')} status={metrics.get('status')} "
        f"hit={metrics.get('hit')} count={metrics.get('result_count')} "
        f"recall@{top_k}={metrics.get('recall_at_k')}"
    )
    if metrics.get("avg_similarity") is not None:
        message += f" avg_sim={metrics.get('avg_similarity')}"
    if metrics.get("max_similarity") is not None:
        message += f" max_sim={metrics.get('max_similarity')}"
    if metrics_file:
        message += f" file={metrics_file}"
    print(message)


def load_recent_retrieval_metrics(limit: int = 20) -> List[Dict[str, Any]]:
    metrics_path = get_metrics_file_path()
    if not metrics_path.exists():
        return []

    records: List[Dict[str, Any]] = []
    with metrics_path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records[-limit:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="查看最近的检索召回指标记录")
    parser.add_argument("--limit", type=int, default=20, help="显示最近 N 条记录")
    args = parser.parse_args()

    records = load_recent_retrieval_metrics(limit=args.limit)
    if not records:
        print("暂无检索指标记录。")
    else:
        print(json.dumps(records, ensure_ascii=False, indent=2))
