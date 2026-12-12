import json, os, time
from openai import OpenAI
from jsonschema import Draft202012Validator

MODEL = "gpt-6-luna"
PROMPT_VERSION = "v1"
SPLIT = "dev"
dataset_path = f"data/{SPLIT}.jsonl"
results_path = f"results/{MODEL}_{PROMPT_VERSION}_{SPLIT}.jsonl"
IN_PRICE_PER_M, OUT_PRICE_PER_M = 0.10, 0.50

prompt_template = open("prompts/v1.txt",encoding="utf-8").read()
schema = json.load(open("schemas/extraction.json", encoding="utf-8"))
validator = Draft202012Validator(schema)

openAI_client = OpenAI()

def call_openAI(prompt):
    start= time.perf_counter()
    response = openAI_client.responses.parse(
        model= MODEL,
        store=False,
        # instructions= prompt,
        input=prompt,
        text= {"format" :{"type":"json_schema", "name":"extraction","schema":schema, "strict":True}}
    )
    latency_ms= round((time.perf_counter() - start) * 1000)
    return response.output_text, response.usage.input_tokens, response.usage.output_tokens, latency_ms

done_ids = set()
if os.path.exists(results_path):
    for line in open(results_path, encoding="utf-8"):
        row = json.loads(line)
        if row["error"] is None:
            done_ids.add(row["case_id"])

for line in open(dataset_path, "r", encoding="utf-8"):
    case = json.loads(line)

    if case["id"] in done_ids:
        continue

    prompt=prompt_template.replace("{{SUMMARY}}", case['summary_text'])
    result={
        "case_id": case["id"], "category":case["category"], "model": MODEL, "split": SPLIT, "prompt_version":PROMPT_VERSION, "raw_output": None, "parsed_output": None, "schema_valid": False, "error": None, "latency_ms": None, "input_tokens": None, "output_tokens": None, "cost_usd": None
    }

    try:
        raw, tokens_in, tokens_out, ms = call_openAI(prompt=prompt)

        result.update(raw_output=raw, input_token=tokens_in, output_tokens=tokens_out, latency_ms=ms,
                      cost_usd=tokens_in*IN_PRICE_PER_M/1e6 + tokens_out * OUT_PRICE_PER_M/1e6)

        try:
            result["parsed_output"]=json.loads(raw)
            result["schema_valid"]=validator.is_valid(result["parsed_output"])

        except json.JSONDecodeError:
            pass

    except Exception as e:
        result["error"]=str(e)

    with open(results_path,"a",encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")

    print(case["id"], "ERROR" if result["error"] else "OK")


