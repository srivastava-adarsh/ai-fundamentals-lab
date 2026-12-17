import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "week4"))
from kiro_wrapper import ask_llm

TOOLS = {
    "calculator": "Evaluates an arithmetic expression, for example 23+47",
}

INSTRUCTIONS = """You are an agent that answers questions by using tools.

Available tools:
{tools}

Reply with exactly ONE line, in one of these two forms:
Action: <tool name>: <input>
FINAL ANSWER: <answer>

Never write Observation lines. The system writes them after running your action."""

def build_prompt(question, history):
    tool_lines = "\n".join(f"- {name}: {description}" for name, description in TOOLS.items())
    parts = [INSTRUCTIONS.format(tools=tool_lines), "", f"Question: {question}"]
    parts.extend(history)
    return "\n".join(parts)

def first_line(reply):
    for line in reply.splitlines():
        line = line.strip()
        if line:
            return line
    return ""

def parse_reply(reply):
    line = first_line(reply)
    if line.startswith("FINAL ANSWER:"):
        answer = line[len("FINAL ANSWER:"):].strip()
        if not answer:
            return ("error", "Your FINAL ANSWER was empty, write the answer after the colon.")
        return ("final", answer)
    if line.startswith("Action:"):
        rest = line[len("Action:"):].strip()
        tool, _, tool_input = rest.partition(":")
        tool = tool.strip()
        tool_input = tool_input.strip()
        if tool not in TOOLS:
            return ("error", f"unknown tool {tool!r}. Available tools: {', '.join(TOOLS)}.")
        if not tool_input:
            return ("error", f"the {tool} tool needs an input. Write: Action: {tool}: <input>")
        return ("action", (tool, tool_input))
    return ("error", f"Could not understand the reply: {line!r}")

def fake_bad_llm(prompt):
    return "Action: weather: London"

def call_with_retries(llm, prompt, max_llm_errors=2):
    for attempt in range(1 + max_llm_errors):
        reply = llm(prompt)
        if not reply.startswith("ERROR"):
            return reply
    return None

FAKE_REPLIES = []

def fake_scripted_llm(prompt):
    return FAKE_REPLIES.pop(0)

def run_agent(question, llm, max_steps=5):
    history = []
    for step in range(1, max_steps+1):
        prompt = build_prompt(question, history)
        print(f"step {step}: prompt is {len(prompt)} characters ")
        reply = call_with_retries(llm, prompt)
        if reply is None:
            return "LLM unavailable: the call failed 3 times in a row."
        kind, value = parse_reply(reply)
        if kind == "final":
            return value
        history.append(first_line(reply))
        if kind == "action":
            tool, tool_input = value
            observation = f"(the {tool} tool is not built yet)"
        else:
            observation = value
        history.append(f"Observation: {observation}")
    return f"No answer after {max_steps} steps"
    

if __name__ == "__main__":
    print(build_prompt("What is 23 + 47?", []))
    print("\n" + "="* 40 + "\n")
    print(build_prompt("What is 23 + 47?", ["Action: calculator: 23 + 47", "Observation: 70"]))
    bad = "Action: calculator: 23 + 47\nObservation: 1081\nFINAL ANSWER: 1081"
    print(repr(first_line(bad)))
    print(repr(first_line("\n\n FINAL ANSWER: 70  \n")))
    print(repr(first_line("")))
    print(parse_reply("FINAL ANSWER: 70"))
    print(parse_reply("FINAL ANSWER:"))
    print(parse_reply("Sure, let me work that out.\nAction: calculator: 23 + 47"))
    print(parse_reply("Action: calculator: 23 + 47"))
    print(parse_reply("Action: calculator: 23+47"))
    print(parse_reply("Action: calculator:"))
    print(parse_reply("Action: calculator: 10:5"))
    print(parse_reply("Action: weather: London"))
    print(parse_reply("Action: calculator"))
    print(run_agent("What is 23 + 47", fake_bad_llm))
    print(run_agent("What is 23 +47 ?", ask_llm))
    FAKE_REPLIES.extend(["ERROR: x", "ERROR: x", "FINAL ANSWER: 70"])
    print(run_agent("What is 23 + 47?", fake_scripted_llm))
    FAKE_REPLIES.extend(["ERROR: x", "ERROR: x", "ERROR: x"])
    print(run_agent("What is 23 + 47?", fake_scripted_llm))
    

