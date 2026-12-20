import json
import os

from dotenv import load_dotenv
from openai import OpenAI
from agent import tools,rag
from agent.constraints import parse_constraints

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
        "not_before": {"type": "string", "description": "Only indexes where EVERY class starts at or after this time, 24-hour HH:MM, e.g. '10:00'."},
        "end_by":     {"type": "string", "description": "Only indexes where EVERY class ends by this time, 24-hour HH:MM, e.g. '12:30'."},
        },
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
            
            "no_start_before": {
                "type": "string",
                 "description": "Earliest allowed class start, 24-hour HH:MM, e.g. '10:00'. "
                   "Set this whenever the student gives a start-time rule."},

            "no_end_after": {
                    "type": "string",
                     "description": "Latest allowed class end, 24-hour HH:MM, e.g. '12:30'. "
                   "Set this whenever the student gives an end-time rule."},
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
    "search_modules": tools.search_modules,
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
    "Check AU requirements with count_aus before searching. If the AU target can't be reached with the requested modules, say so immediately. If only some requested modules can be taken, plan those and explain the rest."
    "If only some requested modules can be taken, call submit_timetable for those right away, then explain the rest. Don't ask first"
    "Only show the student a timetable after submit_timetable returned accepted: true for exactly those indexes. If it was rejected, fix the problems and submit again. Never present a timetable that wasn't accepted."
    "If the student names no modules, do at most 2 searches, suggest 6–8 modules they're eligible for (with AUs), and ask which ones they want. Don't build a timetable from your own guesses."
)


def call_tool(name, args):
    """Run one tool safely: an unknown tool or a crash becomes an error the model can read."""
    if name not in FUNCS:
        return {"error": f"unknown tool {name}"}
    try:
        return FUNCS[name](**args)
    except Exception as e:                    # bad arguments, missing data, etc.
        return {"error": f"{type(e).__name__}: {e}"}


def run(user_msg, messages, return_trace=False):
    constraints = parse_constraints(client, MODEL, user_msg)

    messages.append({"role": "user", "content": user_msg})
    messages.append({"role": "user", "content":                      
        f"Parsed constraints (from the student's own words): {constraints.model_dump_json()}"})

    # Step 2, plan: one call with no tools
    plan = client.chat.completions.create(model=MODEL, timeout=60, messages=messages + [
        {"role": "user", "content": "Before using any tools, write a short numbered plan: "
                                    "which tools you will call, in what order, and why."}])
    messages.append({"role": "assistant", "content": plan.choices[0].message.content})
    messages.append({"role": "user", "content": "Now carry out the plan."})

    trace = []                                        # every tool call in this run
    for step in range(8):
        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        if not msg.tool_calls:
            # Don't let it finish on a rejected timetable
            submits = [t for t in trace if t["name"] == "submit_timetable"]
            if submits and not submits[-1]["result"].get("accepted"):
                problems = submits[-1]["result"].get("problems", [])
                messages.append({"role": "user", "content":
                    f"Your last submit_timetable was REJECTED: {problems}. "
                    "Fix these problems and call submit_timetable again with the modules that can be taken. "
                    "Only if no valid timetable exists, tell the student that. "
                    "Never present a timetable that wasn't accepted."})
                continue     
            if not (msg.content or "").strip():
                print("    empty reply, finish_reason:", resp.choices[0].finish_reason)
                messages.append({"role": "user", "content":
                    "You didn't write anything. Give the student your final answer now."})
                continue
            return (msg.content, trace) if return_trace else msg.content
        
        for call in msg.tool_calls:
            args = json.loads(call.function.arguments or "{}")

            if call.function.name == "submit_timetable":
                args["completed"] = constraints.completed          # the student's list, not the model's
                args["au_min"], args["au_max"] = constraints.au_min, constraints.au_max
                if constraints.no_start_before:
                    args["no_start_before"] = constraints.no_start_before
                if constraints.no_end_after:
                    args["no_end_after"] = constraints.no_end_after
                args["free_days"] = constraints.free_days

            result = call_tool(call.function.name, args)
            trace.append({"name": call.function.name, "args": args, "result": result})  
            print(f"  [tool] {call.function.name}({args}) -> {len(json.dumps(result))} chars")
            if call.function.name == "submit_timetable" and not result.get("accepted"):
                print("    rejected:", result.get("problems"))            
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result)})
        # Out of steps: force a final answer from what it already found
    messages.append({"role": "user", "content":
        "Step limit reached. Using only what you have found so far, give your final "
        "answer now. If the request can't be done, say so and explain why."})
    final = client.chat.completions.create(model=MODEL, messages=messages, timeout=60)
    text = final.choices[0].message.content or "Sorry, I couldn't finish this request. Please try rephrasing it."    
    return (text, trace) if return_trace else text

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