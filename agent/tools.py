"""Stage 4. Local functions only: no shell, no network. Every argument is checked before use."""
import ast
import operator
import re

from . import retrieval

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.USub: operator.neg, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}


class ToolError(Exception):
    pass


def calculate(expression):
    if not isinstance(expression, str) or len(expression) > 200:
        raise ToolError("expression must be short text")

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            result = OPS[type(node.op)](value(node.left), value(node.right))
        elif isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            result = OPS[type(node.op)](value(node.operand))
        else:
            raise ToolError("only numbers and + - * / // % are allowed")
        if abs(result) > 1e15:
            raise ToolError("number too large")
        return result

    try:
        result = value(ast.parse(expression, mode="eval").body)
    except (SyntaxError, ZeroDivisionError, ValueError, OverflowError) as e:
        raise ToolError(f"cannot calculate: {e}") from None
    return int(result) if result == int(result) else round(result, 6)


def rate(fps):
    try:
        number = float(fps)
    except (TypeError, ValueError):
        raise ToolError("fps must be a number") from None
    if not 1 <= number <= 1000:
        raise ToolError("fps must be between 1 and 1000")
    return round(number)


def to_frames(timecode, base):
    """HH:MM:SS:FF, or MM:SS / HH:MM:SS with no frame field. Non-drop."""
    parts = str(timecode).strip().split(":")
    if not 2 <= len(parts) <= 4 or not all(re.fullmatch(r"[0-9]{1,4}", p) for p in parts):
        raise ToolError(f"not a timecode: {str(timecode)[:30]}")
    numbers = [int(p) for p in parts]
    frames = numbers.pop() if len(numbers) == 4 else 0
    while len(numbers) < 3:
        numbers.insert(0, 0)
    hours, minutes, seconds = numbers
    if minutes > 59 or seconds > 59 or frames >= base:
        raise ToolError(f"timecode out of range for {base} fps: {timecode}")
    return (hours * 3600 + minutes * 60 + seconds) * base + frames


def to_timecode(frames, base):
    seconds, f = divmod(frames, base)
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}:{f:02}"


def timecode_to_frames(timecode, fps):
    base = rate(fps)
    return f"{timecode} at {base} fps (NDF) = {to_frames(timecode, base)} frames"


def frames_to_timecode(frames, fps):
    base = rate(fps)
    try:
        count = int(frames)
    except (TypeError, ValueError):
        raise ToolError("frames must be a whole number") from None
    if not 0 <= count <= 10_000_000_000:
        raise ToolError("frames out of range")
    return f"{count} frames at {base} fps = {to_timecode(count, base)} (NDF)"


def total_duration(clips, fps):
    base = rate(fps)
    if isinstance(clips, str):
        clips = [c for c in re.split(r"[,\s]+", clips) if c]
    if not isinstance(clips, list) or not 1 <= len(clips) <= 200:
        raise ToolError("clips must be a list of 1 to 200 timecodes")
    total = sum(to_frames(c, base) for c in clips)
    return f"Total of {len(clips)} clips at {base} fps = {to_timecode(total, base)} (NDF), {total} frames"


def _text(value, limit=500):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ToolError(f"text must be 1 to {limit} characters")
    return value.strip()


def _schema(name, description, **params):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "required": list(params),
        "properties": {k: {"type": t, **({"items": {"type": "string"}} if t == "array" else {})}
                       for k, t in params.items()}}}}


SCHEMAS = [
    _schema("timecode_to_frames", "Convert a timecode like 00:01:30:12 to a frame count", timecode="string", fps="number"),
    _schema("frames_to_timecode", "Convert a frame count to a timecode", frames="integer", fps="number"),
    _schema("total_duration", "Add up the lengths of several clips, each written like 00:45 or 00:01:10:05", clips="array", fps="number"),
    _schema("calculate", "Do arithmetic on the numbers in the request", expression="string"),
    _schema("save_note", "Save a note to remember later", text="string"),
    _schema("search_notes", "Look up notes the user saved earlier", query="string"),
    _schema("add_task", "Add an item to the to-do list", title="string"),
    _schema("list_tasks", "Show the open to-do items"),
    _schema("search_docs", "Search the user's project documents for facts such as delivery specs", query="string"),
]
WRITES = {"save_note", "add_task"}
EXACT = {"timecode_to_frames", "frames_to_timecode", "total_duration", "calculate"}


class Toolbox:
    def __init__(self, memory, docs):
        self.memory, self.docs = memory, docs

    def run(self, name, args):
        """Returns (ok, text). A bad call becomes a message the model can act on, never a crash."""
        try:
            if name not in {s["function"]["name"] for s in SCHEMAS}:
                raise ToolError(f"there is no tool called {str(name)[:40]}")
            if not isinstance(args, dict):
                raise ToolError("arguments must be an object")
            if name in EXACT:
                result = {"timecode_to_frames": timecode_to_frames, "frames_to_timecode": frames_to_timecode,
                          "total_duration": total_duration, "calculate": calculate}[name](**args)
                return True, f"{args['expression']} = {result}" if name == "calculate" else result
            return True, getattr(self, "_" + name)(**args)
        except ToolError as e:
            return False, str(e)
        except TypeError:
            return False, f"wrong arguments for {name}"

    def _save_note(self, text):
        self.memory.save_note(_text(text))
        return f"Saved note: {text.strip()}"

    def _search_notes(self, query):
        notes = self.memory.search_notes(_text(query))
        return "\n".join(f"- {n}" for n in notes) or "No notes saved yet."

    def _add_task(self, title):
        self.memory.add_task(_text(title, 200))
        return f"Added task: {title.strip()}"

    def _list_tasks(self):
        return "\n".join(f"- {t}" for t in self.memory.open_tasks()) or "No open tasks."

    def _search_docs(self, query):
        hits = retrieval.search(self.docs, _text(query))
        return "\n".join(f"[{h['file']}] {h['text']}" for h in hits) or "Nothing found in the documents."
