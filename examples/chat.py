"""Examples using the OpenAI Python SDK against the Kimi-Linear deployment.

    pip install openai
    python examples/chat.py

The endpoint is open; set VLLM_API_KEY only if the deployment requires a key.
"""

import json
import os
import time

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("KIMI_BASE_URL", "https://kimi-linear.numerata.lupine.page/v1"),
    api_key=os.environ.get("VLLM_API_KEY", "none"),  # the SDK needs a value; the open endpoint ignores it
)
MODEL = "kimi-linear"


def basic_chat():
    print("== Basic chat")
    r = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Write a haiku about GPUs in the cloud."}],
        max_tokens=100,
    )
    print(r.choices[0].message.content, "\n", r.usage)


def multi_turn():
    print("\n== Multi-turn conversation")
    messages = [{"role": "user", "content": "My name is Ada and I like Rust."}]
    r = client.chat.completions.create(model=MODEL, messages=messages, max_tokens=80)
    messages += [
        {"role": "assistant", "content": r.choices[0].message.content},
        {"role": "user", "content": "What's my name and which language do I like?"},
    ]
    r = client.chat.completions.create(model=MODEL, messages=messages, max_tokens=80)
    print(r.choices[0].message.content)


def streaming():
    print("\n== Streaming (time to first token + tokens/sec)")
    start = time.time()
    first = None
    n = 0
    stream = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Explain how a hash map works, in about 150 words."}],
        max_tokens=300,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            first = first or time.time()
            n += 1
            print(delta, end="", flush=True)
    end = time.time()
    if first:
        print(f"\n[TTFT {first - start:.2f}s, ~{n / max(end - first, 1e-6):.1f} chunks/s]")


def tool_calling():
    print("\n== Tool calling (full round trip)")
    tools = [{
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Current weather for a city",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    }]
    messages = [{"role": "user", "content": "Should I bring an umbrella in Paris today?"}]
    r = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, max_tokens=200)
    msg = r.choices[0].message
    if not msg.tool_calls:
        print("No tool call:", msg.content)
        return
    messages.append(msg)
    for call in msg.tool_calls:
        args = json.loads(call.function.arguments)
        print("model called", call.function.name, args)
        fake = {"city": args.get("city"), "forecast": "light rain", "temp_c": 11}
        messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(fake)})
    r = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, max_tokens=200)
    print(r.choices[0].message.content)


def json_output():
    print("\n== Structured JSON output (guided decoding)")
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "year": {"type": "integer"},
            "languages": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["name", "year", "languages"],
    }
    r = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "Describe the Linux kernel as JSON."}],
        response_format={"type": "json_schema", "json_schema": {"name": "project", "schema": schema}},
        max_tokens=200,
    )
    print(json.loads(r.choices[0].message.content))


def long_context():
    print("\n== Long context (needle in a haystack, ~40k tokens)")
    filler = "The sky was grey and the meeting ran long. " * 4000
    secret = "The vault code is 7-4-1-9."
    doc = filler[: len(filler) // 2] + secret + " " + filler[len(filler) // 2 :]
    start = time.time()
    r = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": doc + "\n\nWhat is the vault code?"}],
        max_tokens=30,
    )
    print(r.choices[0].message.content, f"[{r.usage.prompt_tokens} prompt tokens, {time.time() - start:.1f}s]")


if __name__ == "__main__":
    basic_chat()
    multi_turn()
    streaming()
    tool_calling()
    json_output()
    long_context()
