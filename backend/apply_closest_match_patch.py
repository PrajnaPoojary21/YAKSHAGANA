"""
apply_closest_match_patch.py -- ALWAYS show the closest dataset match.

Before: when the validator's confidence is below 0.75, the app shows
        "Padya Could Not Be Identified Reliably" and no dataset text.
After:  the app shows the closest padya and its narrative from the dataset,
        with an orange note "Closest match found (low confidence: NN%)".
        The validator itself is NOT changed; its score is still computed and shown.
        Empty transcriptions and an empty dataset still show the old message.

Edits (backups saved as <file>.bak; safe to run twice):
  app.py     (this script's folder)   the rejected-match branch of /transcribe
  script.js  (frontend folder)        shows the narrative + a warning for closest matches

Run from the backend folder:
  python apply_closest_match_patch.py "D:\\path\\to\\frontend"
(leave out the argument if script.js is in the same folder as app.py)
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


APP_EDITS = [
    ('\n                story = validation["message"]\n',
     '''
                story = validation["message"]

                # NEW: instead of showing only an error, return the CLOSEST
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
'''),
]

JS_EDITS = [
    ('      matchStatus === "matched" &&\n      story\n',
     '      (matchStatus === "matched" || matchStatus === "closest_match") &&\n      story\n'),
    ('              color:#16a34a;\n',
     '              color:${matchStatus === "closest_match" ? "#b45309" : "#16a34a"};\n'),
    ('              ✅ Match confidence: ${pct}%\n',
     '              ${matchStatus === "closest_match"\n'
     '                ? "⚠️ Closest match found (low confidence: " + pct + "%). It may not be the padya you sang."\n'
     '                : "✅ Match confidence: " + pct + "%"}\n'),
]

if __name__ == "__main__":
    ok = [
        patch(BACKEND, "app.py", 'match_status = "closest_match"', APP_EDITS),
        patch(FRONTEND, "script.js", 'matchStatus === "closest_match"', JS_EDITS),
    ]
    print("\nAll good." if all(ok) else "\nSome files were not patched -- see messages above.")