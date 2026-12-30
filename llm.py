import json
import re
from functools import lru_cache
import requests
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

MODEL = "qwen2.5:3b"
CODES = {"Telugu": "tel_Telu", "Hindi": "hin_Deva"}

def ask(prompt, as_json=False):
    body = {"model": MODEL, "prompt": prompt, "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 4096}}
    if as_json:
        body["format"] = "json"
    r = requests.post("http://localhost:11434/api/generate", json=body, timeout=600)
    r.raise_for_status()
    return r.json()["response"].strip()

def answer(question, hits):
    context = "\n\n".join(f"[Page {p}] {t}" for t, p in hits)
    reply = ask("Answer the question using ONLY the material below, in simple English "
                "for a Class 11 student. If the answer is not there, reply exactly NOT_FOUND.\n\n"
                f"Material:\n{context}\n\nQuestion: {question}")
    if "NOT_FOUND" in reply:
        return "This is not found in the material.", []
    return reply, sorted({p for _, p in hits})

def simplify(text):
    return ask("Explain this in short, simple English sentences for a Class 11 student. "
               "Do not add new facts.\n\n" + text[:3000])

def quiz(text):
    raw = ask("Write 3 multiple-choice questions from the text. Return JSON like "
              '{"questions":[{"q":"...","options":["a","b","c","d"],"answer":0}]} '
              "where answer is the index of the correct option.\n\n" + text[:3000], as_json=True)
    return json.loads(raw)["questions"]

@lru_cache
def translator():
    name = "facebook/nllb-200-distilled-600M"
    return (AutoTokenizer.from_pretrained(name, src_lang="eng_Latn"),
            AutoModelForSeq2SeqLM.from_pretrained(name))

def translate(text, language):
    if language == "English":
        return text
    tok, model = translator()
    out = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if not sentence.strip():
            continue
        ids = model.generate(**tok(sentence, return_tensors="pt", truncation=True),
                             forced_bos_token_id=tok.convert_tokens_to_ids(CODES[language]),
                             max_length=400)
        out.append(tok.batch_decode(ids, skip_special_tokens=True)[0])
        result = " ".join(out)
    for wrong, right in {"తేలికపాటి చర్యలు": "కాంతి చర్యలు",
                         "లైట్ చర్యలు": "కాంతి చర్యలు",
                         "లైట్ ప్రతిచర్యలు": "కాంతి చర్యలు"}.items():
        result = result.replace(wrong, right)
    return result


def to_english(text, language):
    if language == "English":
        return text
    tok, model = translator()
    tok.src_lang = CODES[language]
    ids = model.generate(**tok(text, return_tensors="pt", truncation=True),
                         forced_bos_token_id=tok.convert_tokens_to_ids("eng_Latn"),
                         max_length=400)
    tok.src_lang = "eng_Latn"
    return tok.batch_decode(ids, skip_special_tokens=True)[0]
