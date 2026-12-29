"""Unit tests. A scripted stand-in replaces the model, so these check the code, not the model."""
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from agent import retrieval, tools
from agent.agent import Agent
from agent.config import Config
from agent.llm import ChatModel, ModelError
from agent.mcp_server import handle
from agent.router import route, written_text
from agent.memory import Memory
from agent.tools import Toolbox
from agent.web import make_server


def call(name, **args):
    return {"content": "", "tool_calls": [{"id": "c", "function": {"name": name, "arguments": json.dumps(args)}}]}


class Scripted:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def chat(self, messages, offered, require=False):
        self.seen.append((list(messages), [t["function"]["name"] for t in offered]))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Config(db=str(Path(self.tmp.name) / "a.db"))
        self.memory = Memory(self.config.db)
        self.addCleanup(self.memory.db.close)
        self.box = Toolbox(self.memory, self.config.docs)

    def agent(self, *replies):
        return Agent(Scripted(*replies), self.box, self.memory, self.config)


class ToolTests(Base):
    def test_timecode_math(self):
        self.assertEqual(tools.to_frames("00:01:30:12", 24), 2172)
        self.assertEqual(tools.to_timecode(5000, 25), "00:03:20:00")
        self.assertIn("00:02:35:00", tools.total_duration(["00:45", "01:30", "00:20"], 25))
        for bad in ("abc", "00:61", "00:00:00:24", "1"):
            with self.assertRaises(tools.ToolError):
                tools.to_frames(bad, 24)

    def test_calculator_runs_arithmetic_only(self):
        self.assertEqual(tools.calculate("1920*1080*3"), 6220800)
        for bad in ("__import__('os')", "9**9**9", "open('x')", "1/0", "a+1"):
            with self.assertRaises(tools.ToolError):
                tools.calculate(bad)

    def test_bad_calls_become_messages(self):
        for name, args in (("nope", {}), ("calculate", None), ("calculate", {"x": 1}), ("save_note", {"text": ""})):
            ok, message = self.box.run(name, args)
            self.assertFalse(ok, message)

    def test_document_search_and_folder_boundary(self):
        self.assertIn("25 fps", retrieval.search(self.config.docs, "delivery frame rate")[0]["text"])
        docs = Path(self.tmp.name) / "docs"
        docs.mkdir()
        secret = Path(self.tmp.name) / "secret.md"
        secret.write_text("hidden password")
        (docs / "link.md").symlink_to(secret)
        self.assertEqual(retrieval.search(docs, "password"), [])


class AgentTests(Base):
    def test_tool_result_is_what_the_user_sees(self):
        out = self.agent(call("timecode_to_frames", timecode="00:01:30:12", fps=24), {"content": "It is 9999."}).ask("frames for 00:01:30:12 at 24?")
        self.assertIn("2172", out["answer"])
        self.assertNotIn("9999", out["answer"])

    def test_writing_needs_a_request_from_the_user(self):
        agent = self.agent(call("add_task", title="pay"), {"content": "done"})
        agent.ask("What does the email say?")
        self.assertEqual(self.memory.open_tasks(), [])
        self.assertNotIn("add_task", agent.model.seen[0][1])

    def test_no_writing_after_reading_documents(self):
        agent = self.agent(call("search_docs", query="colour grade"), call("add_task", title="wire the payment"), {"content": "ok"})
        agent.ask("I want a task about the colour grade feedback")
        self.assertEqual(self.memory.open_tasks(), [])

    def test_loop_stops_and_model_errors_are_reported(self):
        looping = self.agent(*[call("list_tasks")] * self.config.max_steps)
        self.assertEqual(len(looping.ask("tasks")["steps"]), 1)
        out = self.agent(ModelError("cannot reach the model")).ask("hi", "s")
        self.assertIn("cannot reach", out["answer"])
        self.assertEqual(self.memory.window("s", 1000), [])

    def test_unreachable_server(self):
        with self.assertRaises(ModelError):
            ChatModel(Config(base_url="http://127.0.0.1:9/v1", timeout=2)).chat([], [])

    def test_memory_window_keeps_whole_recent_turns(self):
        for i in range(5):
            self.memory.remember_turn("s", f"question {i}", f"answer {i}")
        window = self.memory.window("s", 40)
        self.assertEqual([m["role"] for m in window], ["user", "assistant"] * 2)
        self.assertEqual(window[-1]["content"], "answer 4")
        self.assertEqual(self.memory.window("other", 40), [])


class RouteTests(Base):
    def test_clear_requests_pick_one_tool_and_unclear_ones_do_not(self):
        cases = {"How many frames is 00:01:30:12 at 24 fps?": "timecode_to_frames", "What timecode is frame 5000?": "frames_to_timecode",
                 "Add up 00:45, 01:30": "total_duration", "What is 3*4?": "calculate", "Remember that the logo is blue": "save_note",
                 "Add a task: export": "add_task", "ضيف مهمة: ترجمة": "add_task", "Show my tasks": "list_tasks",
                 "What does the client email say?": "search_docs", "اجمع 00:30 و 00:40": "total_duration",
                 "hello": None, "compare 00:10 and 00:20": None}
        for message, expected in cases.items():
            self.assertEqual(route(message), expected, message)

    def test_a_claimed_save_without_a_tool_call_is_not_passed_on(self):
        out = self.agent({"content": "Saved it!"}).ask("I would like you to add a task for the logo")
        self.assertEqual(out["answer"], "Nothing was saved or added. Please try rewording.")

    def test_arabic_requests_get_arabic_results(self):
        out = self.agent().ask("ضيف مهمة: الترجمة")
        self.assertEqual(out["answer"], "أضفت المهمة: الترجمة")
        self.assertEqual(self.memory.open_tasks(), ["الترجمة"])


    def test_lookups_do_not_depend_on_the_model_calling_a_tool(self):
        agent = self.agent({"content": "25 fps"})
        out = agent.ask("What is the delivery frame rate in the documents?")
        self.assertEqual(out["steps"][0]["tool"], "search_docs")
        self.assertIn("(source: delivery-specs.md)", out["answer"])
        self.assertEqual(agent.model.seen[0][1], [])


    def test_spelled_out_saves_keep_the_users_words(self):
        for message, tool, words in (("Remember that the logo is blue", "save_note", "the logo is blue"),
                                     ("سجل ملاحظة: اللوغو أبيض", "save_note", "اللوغو أبيض"),
                                     ("ذكرني أبعت النسخة للعميل", "add_task", "أبعت النسخة للعميل"),
                                     ("Add a task: export the cut", "add_task", "export the cut")):
            self.assertEqual((route(message), written_text(message, tool)), (tool, words), message)


    def test_invented_numbers_never_become_a_result(self):
        agent = self.agent(*[call("calculate", expression="1920*1080")] * 4)
        out = agent.ask("how much is 3840 times 2160?")
        self.assertIn("could not work that out", out["answer"])
        self.assertEqual(out["steps"], [])
        self.assertIn("8294400", self.agent(call("calculate", expression="3840*2160"), {"content": ""}).ask("3840 times 2160")["answer"])
        self.assertEqual(route("Can you put 'colour pass' on my to-do list?"), "add_task")
        self.assertEqual(route("شو التايم كود للفريم 750 على 25؟"), "frames_to_timecode")


    def test_a_false_claim_of_saving_is_replaced(self):
        out = self.agent({"content": "I've noted that for you."}).ask("keep in mind the logo sits top left")
        self.assertTrue(out["answer"].startswith("Nothing was saved"))


class InterfaceTests(Base):
    def test_web_api_and_local_only(self):
        server = make_server(self.agent({"content": "hello"}), 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"

        def post(body, **headers):
            request = urllib.request.Request(url + "/api/chat", body, {"Content-Type": "application/json", **headers})
            try:
                with urllib.request.urlopen(request) as r:
                    return r.status, json.load(r)
            except urllib.error.HTTPError as e:
                return e.code, json.load(e)

        self.assertEqual(post(b'{"message":"hi"}')[1]["answer"], "hello")
        self.assertEqual(post(b'{"message":""}')[0], 400)
        self.assertEqual(post(b'[1]')[0], 400)
        self.assertEqual(post(b'{"message":"hi"}', Origin="https://evil.example")[0], 403)
        self.assertEqual(post(b'{"message":"hi"}', Host="evil.example")[0], 403)

    def test_mcp(self):
        self.assertEqual(handle(self.box, {"id": 1, "method": "initialize"})["result"]["serverInfo"]["name"], "edit-desk-tools")
        self.assertEqual(len(handle(self.box, {"id": 2, "method": "tools/list"})["result"]["tools"]), len(tools.SCHEMAS))
        out = handle(self.box, {"id": 3, "method": "tools/call", "params": {"name": "calculate", "arguments": {"expression": "2+3"}}})
        self.assertEqual(out["result"]["content"][0]["text"], "2+3 = 5")
        self.assertIsNone(handle(self.box, {"method": "notifications/initialized"}))


if __name__ == "__main__":
    unittest.main()
