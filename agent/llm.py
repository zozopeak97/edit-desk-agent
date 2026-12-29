"""A small client for /chat/completions. Errors are retried once, then reported plainly."""
import json
import time
import urllib.error
import urllib.request


class ModelError(Exception):
    pass


class ChatModel:
    def __init__(self, config):
        self.config = config

    def chat(self, messages, tools, require=False):
        c = self.config
        body = {"model": c.model, "messages": messages, "temperature": c.temperature,
                "top_p": c.top_p, "max_tokens": c.max_tokens}
        if tools:
            body["tools"] = tools
            if require:
                body["tool_choice"] = "required"
        headers = {"Content-Type": "application/json"}
        if c.api_key:
            headers["Authorization"] = f"Bearer {c.api_key}"
        request = urllib.request.Request(c.base_url.rstrip("/") + "/chat/completions",
                                         json.dumps(body).encode(), headers)
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(request, timeout=c.timeout) as response:
                    return json.load(response)["choices"][0]["message"]
            except urllib.error.HTTPError as e:
                if e.code < 500 or attempt == 2:
                    raise ModelError(f"the model server answered HTTP {e.code}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt == 2:
                    raise ModelError(f"cannot reach the model at {c.base_url} ({getattr(e, 'reason', e)})") from None
            except (ValueError, KeyError, IndexError):
                raise ModelError("the model server sent an unreadable reply") from None
            time.sleep(1)
