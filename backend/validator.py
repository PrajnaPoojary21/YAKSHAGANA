"""
validator.py -- decides whether the best dataset row is reliable enough
to show its narration. Uses the spelling-tolerant text_score from matcher.py.
"""
import difflib

from matcher import normalize

MATCH_THRESHOLD = 0.68   # share of the sung letters that must agree with the row
MIN_LETTERS = 12         # shorter transcripts are too little to identify a padya


def _reject(status, confidence, message):
    return {"success": False, "status": status, "confidence": confidence,
            "padya": None, "summary": None, "message": message}


def validate_match(transcription, top_matches):
    query = normalize(transcription or "")
    if not query:
        return _reject("empty_transcription", 0.0, "ಆಡಿಯೊದಿಂದ ಪಠ್ಯ ಗುರುತಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ.")
    if not top_matches:
        return _reject("no_candidates", 0.0, "ಸಂಗ್ರಹದಲ್ಲಿ ಹೊಂದುವ ಪದ್ಯ ಸಿಗಲಿಲ್ಲ.")

    top = top_matches[0]
    score = top.get("text_score")
    if score is None:
        score = difflib.SequenceMatcher(None, query, normalize(top["matched_padya"])).ratio()
    confidence = round(score * min(1.0, len(query) / MIN_LETTERS), 4)

    if confidence < MATCH_THRESHOLD:
        return _reject("low_confidence", confidence,
                       "ಈ ಧ್ವನಿಮುದ್ರಣವನ್ನು ನಮ್ಮ ಸಂಗ್ರಹದ ಯಾವುದೇ ಪದ್ಯದೊಂದಿಗೆ ಖಚಿತವಾಗಿ ಹೊಂದಿಸಲು "
                       "ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟವಾದ ಅಥವಾ ಸ್ವಲ್ಪ ಉದ್ದವಾದ ಧ್ವನಿಮುದ್ರಣ ಪ್ರಯತ್ನಿಸಿ.")

    summary = top.get("summary") or ""
    if len(summary.strip()) < 30:
        return _reject("no_narrative", confidence, "ಈ ಪದ್ಯಕ್ಕೆ ಸಂಗ್ರಹದಲ್ಲಿ ಕಥಾಸಾರ ಲಭ್ಯವಿಲ್ಲ.")

    return {"success": True, "status": "matched", "confidence": confidence,
            "padya": top["matched_padya"], "summary": summary, "message": None}