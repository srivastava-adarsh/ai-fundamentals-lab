TOOLS = {
    "calculator": "Evaluates an arithmetic expression, for example 23+47",
}

INSTRUCTIONS = """"You are an agent that answers questions by using tools.

Available tools:
{tools}

Reply with exactly ONE Line, in one of these two forms:
Action: <tool name>: <inout>
FINAL ANSWER: <answer>

Never write Observation lines. The system writes them after running your action."""

def build_prompt(question, history):
    tool_lines = "\n".join(f"- {name}: {description}" for name, description in TOOLS.items())
    parts = [INSTRUCTIONS.format(tools=tool_lines), "", f"Question: {question}"]
    parts.extend(history)
    return "\n".join(parts)

if __name__ == "__main__":
    print(build_prompt("What is 23 + 47?", []))
    print("\n" + "="* 40 + "\n")
    print(build_prompt("What is 23 + 47?", ["Action: calculator: 23 + 47", "Observation: 1081"]))
