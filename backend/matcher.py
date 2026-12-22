"""
matcher.py -- hybrid padya retrieval.

1. Spelling-tolerant comparison of the transcript with EVERY dataset row
   (letters only, so spaces, "|", verse numbers and line breaks do not matter).
2. The sentence transformer breaks ties between equally good rows.
"""
import re

import numpy as np
from dataset_loader import load_dataset, build_or_load_index, get_model, EMBEDDINGS_CACHE

_df = None
_index = None
_embeddings = None   # unit length, row i belongs to _df.iloc[i]
_letters_cache = None

# Sounds that speech-to-text often confuses are treated as the same letter.
_FOLD = str.maketrans("ಖಘಛಝಠಢಥಧಫಭಣಳಶಷಆಈಊಏಓೀೂೇೋ", "ಕಗಚಜಟಡತದಪಬನಲಸಸಅಇಉಎಒಿುೆೊ")


def normalize(text):
    return re.sub(r"[^\u0C82-\u0CDE]", "", str(text)).translate(_FOLD)


def _ensure_loaded():
    global _df, _index, _embeddings, _letters_cache
    if _df is None or _index is None:
        df = load_dataset()
        _index = build_or_load_index(df)
        _df = df
    if _embeddings is None:
        e = np.load(EMBEDDINGS_CACHE)
        if len(e) != len(_df):
            raise ValueError("Embeddings do not match the dataset. Delete padya_embeddings.npy and padya.index.")
        _embeddings = e / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    if _letters_cache is None:
        _letters_cache = [normalize(t) for t in _df["padya_cleaned"]]


def _text_scores(query, texts):
    """For each text: 1 - (fewest letter edits needed to find the query
    somewhere inside it) / len(query). Myers' bit-parallel algorithm."""
    m = len(query)
    peq = {}
    for i, ch in enumerate(query):
        peq[ch] = peq.get(ch, 0) | (1 << i)
    full, top = (1 << m) - 1, 1 << (m - 1)
    scores = np.zeros(len(texts))
    for n, text in enumerate(texts):
        pv, mv, dist, best = full, 0, m, m
        for ch in text:
            eq = peq.get(ch, 0)
            xv = eq | mv
            xh = (((eq & pv) + pv) ^ pv) | eq
            ph = mv | (full & ~(xh | pv))
            mh = pv & xh
            if ph & top:
                dist += 1
            elif mh & top:
                dist -= 1
            ph = (ph << 1) & full
            mh = (mh << 1) & full
            pv = mh | (full & ~(xv | ph))
            mv = ph & xv
            if dist < best:
                best = dist
        scores[n] = 1.0 - best / m
    return scores


def find_top_k_matches(transcribed_text, top_k=5):
    _ensure_loaded()
    query = normalize(transcribed_text)
    if not query or len(_df) == 0:
        return []
    q = get_model().encode([transcribed_text], convert_to_numpy=True).astype("float32")[0]
    cosine = _embeddings @ (q / max(np.linalg.norm(q), 1e-9))
    text = _text_scores(query, _letters_cache)
    length_gap = np.array([abs(len(t) - len(query)) for t in _letters_cache])
    # best text score first, then meaning similarity, then closest length
    order = np.lexsort((length_gap, -np.round(cosine, 4), -np.round(text, 2)))

    results = []
    for rank, idx in enumerate(order[:top_k]):
        row = _df.iloc[int(idx)]
        summary = row["summary"] if isinstance(row["summary"], str) else ""
        results.append({
            "rank": rank + 1,
            "matched_padya": row["padya_cleaned"].replace("\r", "").strip(),
            "summary": summary,
            "distance": float(1.0 - cosine[idx]),
            "cosine_similarity": float(cosine[idx]),
            "text_score": float(text[idx]),
            "query_letters": len(query),
        })
        print(f"[MATCH] #{rank + 1} row {int(idx) + 2}: text={text[idx]:.2f} meaning={cosine[idx]:.2f}")
    return results


def find_best_match(transcribed_text, top_k=1):
    matches = find_top_k_matches(transcribed_text, top_k=max(top_k, 1))
    return matches[0] if matches else None