# Mini — Agent Harness acadêmico

Implementação independente e didática, inspirada no projeto [YUS](https://github.com/yusei21/yus), para demonstrar a diferença entre a geração de uma única proposta e a execução de um agente sob um ciclo de controle, ferramentas permitidas e avaliação.

## Executar em dois minutos

Requisitos: Python 3.10+; não há dependências externas para o modo offline.

```sh
git clone https://github.com/yusei21/mini.git
cd mini
# Enquanto o PR estiver aberto:
git checkout academic-harness
python3 -m unittest -v
python3 mini.py
```

No Windows, substitua `python3` por `py` se necessário.

O programa gera `results.json` com as propostas validadas, resultados por caso, latência de cada tentativa, número de chamadas ao agente e veredito. Não publica os resultados automaticamente.

## Arquitetura

```mermaid
flowchart TD
    T[Tarefa] --> A[Agente: propõe sequência de ferramentas]
    A --> G{Guardrail: formato e allowlist}
    G -->|Inválido| F[Feedback de bloqueio]
    G -->|Válido| R[Executor de ferramentas]
    R --> E{Testes públicos}
    E -->|Falhou| F
    F --> L{Ainda há tentativas?}
    L -->|Sim| A
    L -->|Não| S[Relatório final]
    E -->|Passou| S
    S --> H[Avaliação reservada]
```

- **Agente:** propõe uma sequência de operações em JSON.
- **Guardrail:** verifica formato, quantidade e ferramentas permitidas. Não utiliza eval, shell ou código arbitrário.
- **Executor:** aplica operações previamente implementadas em Python.
- **Avaliador:** compara resultados com respostas esperadas objetivas.
- **Harness:** transmite somente erros públicos, controla o número de tentativas e produz evidência.
- **Baseline:** usa exatamente a primeira proposta compartilhada, sem correções. Tem a mesma validação e as mesmas ferramentas para isolar o efeito do feedback e das tentativas adicionais.

A tarefa é transformar títulos em slugs, por exemplo `Olá Mundo → ola-mundo`. O agente escolhe entre ferramentas de normalização, redução de maiúsculas, transformação de separadores e limpeza de hífens.

## Demonstração offline

O agente fixture responde com uma proposta inicial deliberadamente incompleta e outra correta quando recebe feedback. O código de validação, execução e avaliação é real. A fixture é simulada; não é um LLM e não demonstra melhoria de inteligência artificial.

Resultado obtido na execução local:

| Estratégia | Tentativas | Testes públicos | Casos reservados |
|---|---:|---:|---:|
| Baseline | 1 | 1/4 | 0/4 |
| Harness | 2 | 4/4 | 4/4 |

Para mostrar o guardrail na apresentação:

```sh
python3 -m unittest -v test_mini.HarnessTests.test_blocks_and_retries
```

O teste injeta a proposta `{"steps":["shell"]}`, verifica que ela é bloqueada sem execução e comprova que uma segunda proposta válida pode ser aprovada.

## Usar um modelo real (opcional)

O cliente usa um endpoint com contrato compatível com Chat Completions: recebe `model` e `messages` em JSON e lê `choices[0].message.content`. Configure o endpoint completo e o nome de um modelo de um serviço que você controla ou confia; pode ser local. O modo online envia tarefa, exemplos públicos e feedback ao serviço escolhido. Não contém valores de credenciais ou dados pessoais. Se o serviço exigir uma chave, configure MINI_API_KEY sem incluí-la no Git. Nunca cole segredos no prompt.

Exemplo com um serviço local já iniciado e compatível (substitua o nome do modelo pelo disponível):
```sh
export MINI_ENDPOINT=http://localhost:11434/v1/chat/completions
export MINI_MODEL=nome-do-modelo
python3 mini.py --backend llm --max-attempts 3 --out results-llm.json
```

O serviço deve estar disponível. O modo LLM não requer alterações no harness, mas depende da compatibilidade e disponibilidade do serviço, e não foi validado com um modelo real nesta entrega. Um modelo pode acertar de primeira, não melhorar ou falhar; apresente o resultado real, não a tabela da fixture como desempenho do modelo.

## Roteiro para apresentação (5 minutos)

1. Explique que o LLM escolhe ações; o harness organiza, limita e valida.
2. Mostre o diagrama e o registro de ferramentas no começo de `mini.py`.
3. Execute `python3 mini.py` e mostre os resultados da fixture, identificando a simulação.
4. Execute os testes, incluindo a tentativa de ferramenta não autorizada.
5. Se tiver um modelo configurado, execute o modo LLM e abra o relatório.
6. Explique a comparação: ambos compartilham a primeira proposta; só o harness recebe novas oportunidades, sob o limite configurado.

## Limitações e interpretação experimental

- O laboratório usa ferramentas restritas de transformação de texto, não um ambiente de execução de código arbitrário nem um sandbox de sistema operacional.
- O resultado de quatro casos reservados é ilustrativo. Eles não aparecem no prompt ou no feedback do agente, mas estão no código aberto; não são um benchmark secreto.
- O baseline também recebe guardrails e avaliação; o experimento mede o efeito do ciclo de feedback com chamadas adicionais, não a diferença entre todos os controles possíveis.
- As métricas de duração incluem proposta e avaliação pública; não equivalem ao tempo total de ponta a ponta.
- Não há garantia de que tentativas extras melhorem um modelo real. Para uma conclusão científica mais forte, amplie o conjunto de tarefas e repita o experimento, contabilizando chamadas, custo e variabilidade.
- Sete testes automatizados foram executados com êxito em Python 3.12. O modo real depende de configuração externa.

## Estrutura

- `mini.py`: ferramentas, validação, agente, executor, avaliador e orquestrador.
- `test_mini.py`: testes de regressão e de limites.
- `results.json`: relatório local criado pela execução.
