"""Stage 7: terminal chat, one-shot question, or the web app."""
import argparse

from .build import build


def main():
    parser = argparse.ArgumentParser(prog="python -m agent")
    parser.add_argument("question", nargs="*")
    parser.add_argument("--web", action="store_true", help="start the local web app and API")
    parser.add_argument("--port", type=int, default=8600)
    parser.add_argument("--trace", action="store_true", help="show each tool call")
    args = parser.parse_args()
    if args.web:
        from .web import serve
        return serve(build(), args.port)
    agent = build()

    def show(text):
        out = agent.ask(text, "cli")
        if args.trace:
            for s in out["steps"]:
                print(f"  [{s['tool']} {s['args']}] {'ok' if s['ok'] else 'failed'}")
        print(out["answer"])
        return out

    if args.question:
        raise SystemExit(1 if show(" ".join(args.question))["error"] else 0)
    print("Type a question. Empty line to quit.")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            break
        show(line)


if __name__ == "__main__":
    main()
