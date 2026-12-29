"""Stage 6, routes. Clear requests are matched by rule, so a small model gets one tool instead of nine.
Anything unclear returns None and the model chooses from the full list."""
import re

TIMECODE = re.compile(r"\b\d{1,2}(?::\d{2}){1,3}\b")
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _has(pattern, text):
    return re.search(pattern, text, re.I) is not None


def route(message):
    text = message.translate(ARABIC_DIGITS)
    task = r"\btasks?\b|to-?do|مهمة|مهمه|مهام"
    if _has(r"^\W*(please\s+)?(remember|save|note down|write down)\b|^\W*(احفظ|سجّ?ل|دوّ?ن|تذكّ?ر)", text):
        return "save_note"
    if _has(r"\bput\b.+\b(on|in)(to)?\b.+(to-?do|task)", text) or _has(r"\bremind me\b|^\W*ذكّ?رني", text) or (_has(task, text) and _has(r"\b(add|create|new)\b|ضيف|أضف|اضف|زيد", text)):
        return "add_task"
    if _has(task, text) and _has(r"^\W*(please\s+)?list\b|\b(show|open|what|which)\b|شو|اعرض|ورجيني|ما هي", text):
        return "list_tasks"
    if _has(r"\b(documents?|docs|specs?|email)\b|مستند|المستندات|ملفات المشروع|الإيميل|الايميل", text):
        return "search_docs"
    if _has(r"\bmy notes\b|ملاحظاتي|بالملاحظات", text):
        return "search_notes"
    codes = TIMECODE.findall(text)
    if len(codes) >= 2:
        return "total_duration" if _has(r"\b(add|total|sum|combined|together)\b|اجمع|مجموع|كلهم", text) else None
    if codes and _has(r"\bframes?\b|فريم|إطار", text):
        return "timecode_to_frames"
    if _has(r"\bframes?\s+(number\s+)?\d+|\d+\s+frames?\b|فريم\s+\d+|\d+\s+فريم", text) and _has(r"time ?code|تايم ?كود", text):
        return "frames_to_timecode"
    if _has(r"\d\s*([*×+/]|times\b|x\b|multiplied by|divided by|ضرب)\s*\d", text) and not codes:
        return "calculate"
    return None


PREFIXES = {
    "save_note": [r"^\W*(?:please\s+)?(?:remember|save|note down|write down)(?:\s+(?:this|a|the))?(?:\s+note)?(?:\s+that)?\s*[:：-]?\s*(.+)",
                  r"^\W*(?:احفظ|سجّ?ل|دوّ?ن|تذكّ?ر)(?:\s+لي)?(?:\s+(?:هال|ال)?ملاحظة)?(?:\s+(?:إنه|انه|أنه))?\s*[:：]?\s*(.+)"],
    "add_task": [r"\bput\s+['\"]?(.+?)['\"]?\s+(?:on|in|into|onto)\s+(?:my\s+|the\s+)?(?:to-?do|task)", r"(?:\btask|to-?do|مهمة|مهمه)[^:：]{0,20}[:：]\s*(.+)",
                 r"\bremind me(?:\s+to)?\s+(.+)", r"^\W*ذكّ?رني(?:\s+(?:إني|اني|أني))?\s+(.+)"],
}


def written_text(message, tool):
    """The exact words to save, when the request makes them plain. None hands the job to the model."""
    for pattern in PREFIXES.get(tool, []):
        found = re.search(pattern, message.strip(), re.I | re.S)
        if found:
            return found.group(1).strip() or None
    return None
