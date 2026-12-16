import json
import os

from dotenv import load_dotenv
from openai import OpenAI
from agent import tools,rag

load_dotenv()
client = OpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=os.getenv("LLM_BASE_URL"),
                timeout=60, max_retries=1)
MODEL = os.getenv("LLM_MODEL")


def tool_schema(name, description, properties, required):
    """Build one tool schema in the format the API expects."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


CODE = {"type": "string", "description": "NTU module code, e.g. SC1007"}
CODE_LIST = {"type": "array", "items": {"type": "string"},
             "description": "List of NTU module codes, e.g. ['SC1007', 'MH1812']"}

TOOLS = [
    tool_schema(
        "search_modules",
        "Find modules whose code or title contains a keyword. Use when the student "
        "mentions a topic or a partial name instead of an exact module code.",
        {"keyword": {"type": "string", "description": "e.g. 'DISCRETE', 'SC2', 'MACHINE LEARNING'"}},
        ["keyword"],
    ),
    tool_schema(
        "get_module",
        "Get full details of one module: title, AUs, description, prerequisites and "
        "mutually exclusive modules.",
        {"code": CODE},
        ["code"],
    ),
    tool_schema(
        "list_indexes",
        "List a module's indexes with class type, day, start and end time "
        "(minutes after midnight, e.g. 510 = 08:30) and venue. Returns at most 20 indexes: "
        "for modules with many indexes, use day and not_before to narrow the results.",
        {"code": CODE,
         "day": {"type": "string", "description": "Optional: MON, TUE, WED, THU or FRI"},
         "not_before": {"type": "number",
                        "description": "Optional: earliest start, minutes after midnight (600 = 10:00)"}},
        ["code"],
    ),
    tool_schema(
        "check_prereqs",
        "Check whether a student can take a module, given the modules they have completed. "
        "ok=true means eligible, ok=false lists what is missing, ok=null means it could "
        "not be confirmed and the student should check manually.",
        {"code": CODE, "completed": CODE_LIST},
        ["code", "completed"],
    ),
    tool_schema(
        "count_aus",
        "Add up the academic units (AUs) of a list of modules.",
        {"codes": CODE_LIST},
        ["codes"],
    ),
    tool_schema(
        "check_clash",
        "Check whether a set of chosen indexes have timetable clashes. Always use this "
        "before proposing a timetable.",
        {"indexes": {
            "type": "array",
            "description": "The chosen index for each module",
            "items": {
                "type": "object",
                "properties": {"code": {"type": "string"}, "index": {"type": "string"}},
                "required": ["code", "index"],
            },
        }},
        ["indexes"],
    ),
    tool_schema(
        "submit_timetable",
        "Submit your final proposed timetable for verification. ALWAYS call this before "
        "presenting a timetable to the student. If accepted is false, fix every item in "
        "'problems' and submit again. Only present the timetable once it is accepted.",
        {
            "indexes": {
                "type": "array",
                "description": "The chosen index for each module in the timetable",
                "items": {
                    "type": "object",
                    "properties": {"code": {"type": "string"}, "index": {"type": "string"}},
                    "required": ["code", "index"],
                },
            },
            "explanation": {"type": "string",
                            "description": "Short explanation for the student of why these indexes were chosen"},
            "completed": CODE_LIST,
            "au_min": {"type": "number", "description": "Minimum total AUs the student wants, if they said"},
            "au_max": {"type": "number", "description": "Maximum total AUs the student wants, if they said"},
        },
        ["indexes", "explanation", "completed"],
    ),
    tool_schema(
        "semantic_search",
        "Find modules by topic or meaning when the student describes what they want "
        "instead of giving a module code, e.g. 'easy psychology BDE' or 'intro to finance'. "
        "Rewrite the request into likely topic words first. If the student wants an easy, "
        "introductory or Year 1 module, set max_level to 1 or 2. "
        "Returns module codes with a snippet of each description."
        "Only state facts about class types (labs, tutorials) after checking them with list_indexes.",
        {"query": {"type": "string", "description": "Topic words, e.g. 'intro psychology'"},
         "k": {"type": "integer", "description": "Optional: number of results, default 5"},
         "max_level": {"type": "integer",
                       "description": "Optional: highest module level, from the first digit of the "
                                      "code number (e.g. 2 means levels 0-2, which excludes Year 3-4 modules)"}},
        ["query"]
    ),
]

FUNCS = {
    "semantic_search": rag.semantic_search,
    "get_module": tools.get_module,
    "list_indexes": tools.list_indexes,
    "check_prereqs": tools.check_prereqs,
    "count_aus": tools.count_aus,
    "check_clash": tools.check_clash,
    "submit_timetable": tools.submit_timetable,
}

SYSTEM = (
    "You help NTU students plan their modules for AY2026 Semester 2. "
    "Always use tools for facts (module details, prerequisites, AUs, class times, clashes); never guess. "
    "Class times from tools are minutes after midnight: convert them to HH:MM when you reply. "
    "When proposing a timetable, you MUST call submit_timetable and only present it once accepted. "
    "If a tool returns ok=null or an error, tell the student plainly instead of guessing."
    "Only state facts about class types (lectures, tutorials, labs) after checking them with list_indexes. "
)


def call_tool(name, args):
    """Run one tool safely: an unknown tool or a crash becomes an error the model can read."""
    if name not in FUNCS:
        return {"error": f"unknown tool {name}"}
    try:
        return FUNCS[name](**args)
    except Exception as e:                    # bad arguments, missing data, etc.
        return {"error": f"{type(e).__name__}: {e}"}


def run(user_msg, messages):
    messages.append({"role": "user", "content": user_msg})
    for step in range(8):                     # safety cap
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))   # store as a plain dict
        if not msg.tool_calls:                # no tool needed: final answer
            return msg.content
        for call in msg.tool_calls:
            args = json.loads(call.function.arguments or "{}")
            result = call_tool(call.function.name, args)
            print(f"  [tool] {call.function.name}({args}) -> {len(json.dumps(result))} chars")
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result)})
    return "Stopped after 8 steps."


if __name__ == "__main__":
    history = [{"role": "system", "content": SYSTEM}]
    print("NTU course agent. Type 'quit' to exit.")
    while True:
        user = input("You: ").strip()
        if user.lower() in {"quit", "exit"}:
            break
        if user:
            try:
                print("Agent:", run(user, history))
            except Exception as e:
                print(f"Agent error: {type(e).__name__}: {e}")