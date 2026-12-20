from pydantic import BaseModel,ValidationError
from openai import responses
from dotenv import load_dotenv
class Constraints(BaseModel):
    completed: list[str] = []
    want: list[str] = []
    au_min: int = 0
    au_max: int = 30
    no_start_before: str | None = None   # "10:00"
    no_end_after: str | None = None      # "12:30"
    free_days: list[str] = []            # ["FRI"]


PARSE_PROMPT = """Extract the student's constraints from their message.
Reply with ONLY a JSON object. No markdown, no ```json fences, no explanation.

Keys (always include all of them):
- "completed": list of module codes the student has already done, e.g. ["SC1003", "MH1810"]. Default [].
- "want": list of module codes they want to take, e.g. ["SC1007"]. Default [].
- "au_min": minimum total AUs as a whole number, e.g. 18. Default 0.
- "au_max": maximum total AUs as a whole number, e.g. 21. Default 30.
- "no_start_before": earliest class start, 24-hour "HH:MM", e.g. "10:00". Default null.
- "no_end_after": latest class end, 24-hour "HH:MM", e.g. "12:30". Default null.
- "free_days": days with no classes, as "MON", "TUE", "WED", "THU", "FRI". Default [].

Rules:
- Only use what the student actually said. If something isn't mentioned, use the default.
- Write module codes in capitals.

Example
Message: "I've done SC1003. Plan SC1007 and MH1812, nothing before 10am, keep Fridays free."
Reply: {"completed": ["SC1003"], "want": ["SC1007", "MH1812"], "au_min": 0, "au_max": 30, "no_start_before": "10:00", "no_end_after": null, "free_days": ["FRI"]}
"""



def parse_constraints(client, model, request, retries=2):
    """Ask the LLM for JSON, validate it, and retry with the error if it's invalid."""
    messages = [{"role": "system", "content": PARSE_PROMPT},
                {"role": "user", "content": request}]
    for _ in range(retries + 1):
        resp = client.chat.completions.create(model=model, messages=messages, timeout=60)
        text = resp.choices[0].message.content or ""            # 1. the text, not the object
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return Constraints.model_validate_json(text)        # 2. return on success
        except ValidationError as e:
            messages.append({"role": "assistant", "content": text})       # 3. its bad reply
            messages.append({"role": "user", "content":
                             f"That JSON was invalid:\n{e}\nReply with ONLY the corrected JSON."})  # 4. str(e)
    return Constraints()                                         

if __name__ == "__main__":
    from agent.agent import client, MODEL      
    c = parse_constraints(client, MODEL,
        "I've done SC1003 and MH1810. Plan SC1007 and MH1812, nothing before 10am, keep Fridays free.")
    print(c)