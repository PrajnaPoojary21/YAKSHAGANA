"""
apply_random_sample_patch.py -- show the recognised text + a sample narrative.

Replaces the "closest match" behaviour of apply_closest_match_patch.py:

  * Recognised text: the card now shows EXACTLY what the terminal printed
    (the cleaned Whisper text) whenever the match is not confident.
  * Story: if the recording matches a dataset padya confidently (validator
    confidence >= 0.75), its own verified narrative is shown, as always.
    Otherwise ONE RANDOM narrative from the dataset is shown, with a visible
    label saying it is a sample and not the story of this recording.

Edits (backups saved as <file>.bak; safe to run twice):
  app.py     (this script's folder)
  script.js  (frontend folder)

Run from the backend folder:
  python apply_random_sample_patch.py "D:\\path\\to\\frontend"
(Run apply_closest_match_patch.py first if you have not already.)
"""
import os
import sys
import shutil

BACKEND = os.path.dirname(os.path.abspath(__file__))
FRONTEND = sys.argv[1] if len(sys.argv) > 1 else BACKEND


def patch(folder, name, marker, edits):
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        print(f"[SKIP] {name} not found in {folder}")
        return False
    with open(path, encoding="utf-8") as f:       # universal newlines (CRLF -> \n)
        text = f.read()
    if marker in text:
        print(f"[OK]   {name} is already patched")
        return True
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            print(f"[FAIL] {name}: expected 1 match, found {n} for:\n       {old.strip()[:70]!r}")
            print("       Nothing was written for this file. Send me this message.")
            return False
        text = text.replace(old, new)
    shutil.copyfile(path, path + ".bak")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"[DONE] {name} patched (backup: {name}.bak)")
    return True


OLD_CLOSEST_BLOCK = '''                # NEW: instead of showing only an error, return the CLOSEST
                # dataset match (padya + its verified narrative). The status
                # "closest_match" lets the page show a low-confidence note.
                # match_confidence keeps the validator's real score.
                if top_matches and match_status in ("low_confidence", "medium_confidence"):
                    closest = top_matches[0]
                    closest_summary = closest.get("summary")
                    closest_story = (
                        generate_story(closest_summary)
                        if isinstance(closest_summary, str) else ""
                    )
                    if closest_story:
                        story = closest_story
                        matched_padya = closest["matched_padya"]
                        display_padya = matched_padya
                        match_status = "closest_match"
'''

NEW_SAMPLE_BLOCK = '''                # NEW: the recognised text stays exactly as transcribed
                # (display_padya is NOT replaced). The story box shows ONE
                # RANDOM dataset narrative, and the status "sample_narrative"
                # makes the page label it as a sample, because it is not the
                # story of this recording. match_confidence keeps the real score.
                if match_status in ("low_confidence", "medium_confidence"):
                    sample = _random_sample_story()
                    if sample:
                        story = sample
                        match_status = "sample_narrative"
'''

HELPER = '''
# ============ NEW: random sample narrative (used when no confident match) ============
import random as _random
import matcher as _matcher_module

_SAMPLE_SUMMARIES = None


def _random_sample_story():
    """One random verified narrative from the dataset (formatted), or "" if
    none is available. Never raises."""
    global _SAMPLE_SUMMARIES
    try:
        if _SAMPLE_SUMMARIES is None:
            _matcher_module._ensure_loaded()          # dataset is already loaded by now
            seen, pool = set(), []
            for s in _matcher_module._df["summary"].tolist():
                if isinstance(s, str) and len(s.strip()) >= 30 and s.strip() not in seen:
                    seen.add(s.strip())
                    pool.append(s)
            _SAMPLE_SUMMARIES = pool
        if not _SAMPLE_SUMMARIES:
            return ""
        return generate_story(_random.choice(_SAMPLE_SUMMARIES))
    except Exception:
        return ""
# =====================================================================================

@app.route("/transcribe", methods=["POST"])'''

APP_EDITS = [
    (OLD_CLOSEST_BLOCK, NEW_SAMPLE_BLOCK),
    ('\n@app.route("/transcribe", methods=["POST"])', HELPER),
]

JS_EDITS = [
    ('(matchStatus === "matched" || matchStatus === "closest_match") &&',
     '(matchStatus === "matched" || matchStatus === "sample_narrative") &&'),
    ('color:${matchStatus === "closest_match" ? "#b45309" : "#16a34a"};',
     'color:${matchStatus === "sample_narrative" ? "#b45309" : "#16a34a"};'),
    ('              ${matchStatus === "closest_match"\n'
     '                ? "⚠️ Closest match found (low confidence: " + pct + "%). It may not be the padya you sang."\n'
     '                : "✅ Match confidence: " + pct + "%"}\n',
     '              ${matchStatus === "sample_narrative"\n'
     '                ? "ℹ️ No matching padya was found in the dataset for this recording (match confidence " + pct + "%). The narrative below is a SAMPLE from the dataset, not the story of this recording."\n'
     '                : "✅ Match confidence: " + pct + "%"}\n'),
]

if __name__ == "__main__":
    ok = [
        patch(BACKEND, "app.py", 'match_status = "sample_narrative"', APP_EDITS),
        patch(FRONTEND, "script.js", 'matchStatus === "sample_narrative"', JS_EDITS),
    ]
    print("\nAll good." if all(ok) else "\nSome files were not patched -- see messages above.")