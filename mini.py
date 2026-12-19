"""Mini harness de ferramentas: uma tarefa, duas estratégias, testes objetivos."""
import argparse
import json
import os
import re
import time
import unicodedata
import urllib.request
from pathlib import Path

TASK = "Transforme títulos em slugs ASCII: minúsculos, sem acentos, apenas a-z, 0-9 e hífen; sem hífens nas pontas ou duplicados."
TOOLS = {
    "lower": str.lower,
    "ascii": lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode(),
    "spaces_to_dash": lambda s: s.replace(" ", "-"),
    "non_alnum_to_dash": lambda s: re.sub(r"[^a-z0-9]+", "-", s),
    "trim_dash": lambda s: s.strip("-"),
}
PUBLIC = [
    ("Olá Mundo", "ola-mundo"),
    ("  Python & IA!  ", "python-ia"),
    ("API---v2", "api-v2"),
    ("", ""),
]
HOLDOUT = [
    ("Café com Açúcar", "cafe-com-acucar"),
    ("  Nº 42 / TESTE ", "no-42-teste"),
    ("!!!", ""),
    ("a__b  c", "a-b-c"),
]
MAX_STEPS = 6


def validate(raw):
    if not isinstance(raw, str) or len(raw) > 4096:
        raise ValueError("Resposta inválida ou acima do limite.")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Resposta não é JSON válido.") from exc
    if not isinstance(obj, dict) or set(obj) != {"steps"}:
        raise ValueError("Use somente o objeto JSON com a chave steps.")
    steps = obj["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError("Quantidade de passos fora do limite.")
    if any(not isinstance(s, str) or s not in TOOLS for s in steps):
        raise ValueError("Ferramenta não autorizada.")
    return steps


def execute(steps, value):
    if not isinstance(value, str) or len(value) > 1000:
        raise ValueError("Entrada inválida ou extensa.")
    for step in steps:
        value = TOOLS[step](value)
    return value


def evaluate(steps, cases):
    rows = []
    for source, expected in cases:
        actual = execute(steps, source)
        rows.append({"input": source, "expected": expected, "actual": actual,
                     "passed": actual == expected})
    return {"passed": sum(row["passed"] for row in rows),
            "total": len(rows), "cases": rows}


class FixtureAgent:
    """Simulação explícita: demonstra o ciclo, não mede inteligência de LLM."""
    def propose(self, feedback):
        steps = ["lower", "spaces_to_dash"] if not feedback else [
            "ascii", "lower", "non_alnum_to_dash", "trim_dash"]
        return json.dumps({"steps": steps})


class ModelAgent:
    """Cliente opcional de endpoint com contrato Chat Completions compatível."""
    def __init__(self):
        self.endpoint = os.environ.get("MINI_ENDPOINT")
        self.model = os.environ.get("MINI_MODEL")
        self.key = os.environ.get("MINI_API_KEY")
        if not self.endpoint or not self.model:
            raise ValueError("Configure MINI_ENDPOINT e MINI_MODEL.")

    def propose(self, feedback):
        prompt = (
            TASK + "\nFerramentas disponíveis: " + ", ".join(TOOLS)
            + ". ascii remove diacríticos e caracteres não ASCII; "
            "non_alnum_to_dash troca grupos fora de a-z/0-9 por um hífen; "
            "trim_dash remove hífens das pontas. "
            'Responda APENAS JSON no formato {"steps":["nome"]}, até seis operações.'
            + "\nExemplos públicos: " + json.dumps(PUBLIC, ensure_ascii=False)
            + "\nFeedback da tentativa anterior: " + json.dumps(feedback, ensure_ascii=False)
        )
        payload = json.dumps({"model": self.model, "messages": [
            {"role": "system", "content": "Você é um agente planejador. Siga o formato solicitado."},
            {"role": "user", "content": prompt}],
        }).encode()
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        request = urllib.request.Request(self.endpoint, data=payload, headers=headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.loads(response.read(1024 * 1024))
        return data["choices"][0]["message"]["content"]


def attempt(agent, feedback):
    start = time.perf_counter()
    raw = agent.propose(feedback)
    try:
        steps = validate(raw)
    except ValueError as exc:
        return {"status": "blocked", "reason": str(exc),
                "duration_ms": round((time.perf_counter() - start) * 1000, 3)}
    public = evaluate(steps, PUBLIC)
    return {"status": "passed" if public["passed"] == public["total"] else "failed",
            "steps": steps, "public": public,
            "duration_ms": round((time.perf_counter() - start) * 1000, 3)}


def feedback_for(result):
    if result["status"] == "blocked":
        return {"reason": result["reason"]}
    return {"previous_steps": result["steps"],
            "failures": [c for c in result["public"]["cases"] if not c["passed"]]}


def summarize(attempts):
    last = attempts[-1]
    holdout = evaluate(last["steps"], HOLDOUT) if "steps" in last else {
        "passed": 0, "total": len(HOLDOUT), "cases": [], "not_executed": True}
    return {"attempt_count": len(attempts), "attempts": attempts,
            "public_passed": last.get("public", {}).get("passed", 0),
            "public_total": len(PUBLIC), "holdout": holdout,
            "accepted": last["status"] == "passed"}


def compare(agent, max_attempts=3):
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 10:
        raise ValueError("max_attempts deve estar entre 1 e 10.")
    # A primeira proposta é compartilhada para evitar sorteio diferente do modelo.
    first = attempt(agent, None)
    history = [first]
    while history[-1]["status"] != "passed" and len(history) < max_attempts:
        history.append(attempt(agent, feedback_for(history[-1])))
    # Holdout só é executado após congelar as duas estratégias.
    return {"task": TASK, "backend": type(agent).__name__,
            "baseline": summarize([first]), "harness": summarize(history),
            "max_attempts": max_attempts, "model_calls": len(history),
            "comparison": "Mesma primeira proposta; baseline sem retry; holdout sem feedback."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["fixture", "llm"], default="fixture")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--out", type=Path, default=Path("results.json"))
    args = parser.parse_args()
    try:
        agent = FixtureAgent() if args.backend == "fixture" else ModelAgent()
        report = compare(agent, args.max_attempts)
    except Exception as exc:
        # Não imprimir resposta bruta do serviço, prompt ou credenciais.
        parser.exit(2, f"Falha na execução: {type(exc).__name__}. Verifique configuração e conexão.\n")
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Backend: {report['backend']}")
    for name in ("baseline", "harness"):
        row = report[name]
        print(f"\n{name.upper()}")
        for i, event in enumerate(row["attempts"], 1):
            print(f"  tentativa {i}: {event['status']} | ferramentas: {event.get('steps', [])}")
        print(f"  testes públicos: {row['public_passed']}/{row['public_total']}")
        print(f"  testes reservados: {row['holdout']['passed']}/{row['holdout']['total']}")
    print(f"\nRelatório: {args.out}")


if __name__ == "__main__":
    main()
