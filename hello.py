import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # reads your .env file
client = OpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=os.getenv("LLM_BASE_URL"))

resp = client.chat.completions.create(
    model=os.getenv("LLM_MODEL"),
    messages=[{"role": "user", "content": "I want to learn about the history of Singapore."}],
)
print(resp.choices[0].message.content)