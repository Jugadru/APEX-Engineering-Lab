# Simulation Laboratory

**Estado:** 0.10.0 candidata; contrato de cenário e plano congelado, execução NOT_RUN.

## Mandato

24 carros, circuitos, clima, tráfego, estratégias manuais/automáticas, saves e replays.

## Restrições

Reusar APEX Test Lab; corrida completa e carreira longa somente com autorização aplicável.

## Entrega e aceitação

Manifestos de cenário e evidência esportiva. Toda entrega exige hipótese, critérios prévios, revisão exata, evidência e limitações. Consulte [protocolo](../../docs/RESEARCH_PROTOCOL.md). Não assumir integração automática.

## 0.10.0 — protocolo e limites

Pergunta: um cenário offline pequeno pode ser validado, normalizado e vinculado ao registro existente sem executar corrida ou introduzir outro motor? Hipótese de contrato: ordem de entrada não altera SHA, entradas inválidas são rejeitadas, cenário/plano/SHA divergentes bloqueiam. Baseline: registro v1 já existente e fixtures isolados da série 0.9, sem runner comum. REF-105/REF-106/IDEA-033/IDEA-041 contexto conceitual, código original, sem nova fonte externa. Python 3.10/3.13 padrão; 12 testes e smoke da CLI nos dois ambientes QA. Cenário sintético: 4 carros, 120 ticks de 50 ms declarados, 3 comandos, nenhum tick executado. Limites: 1–24 carros, 1–10000 ticks, 1–1000 ms por tick, até 600000 ms de duração declarada, pista circular 1000000–10000000 mm, velocidade inicial 0–120000 mm/s, seed uint32, até 4096 comandos (também limitado a ticks × carros), posições no domínio, clima inicial dry/wet. Identidades únicas, comandos no tick 0..ticks-1, apenas carros manuais, pedais inteiros 0..1000 sem simultaneidade; ordenação canônica por car_id e (tick,car_id). Sem interpretação de física ou persistência do comando ainda. Plano kind simulation reutiliza registro v1 e congela seed, ticks, hash dos comandos, hash do cenário, SHA exato e quatro critérios futuros: ticks_executed=ticks declarados; invalid_commands, replay_mismatches, state_invariant_violations=0. Esses critérios NÃO foram medidos. PASS de contrato e simulation_status=NOT_RUN, promoção não autorizada; não escrever resultado de simulação nesta versão. Apenas checkout limpo e registry novo fora dele, publicação individual write-once; duas publicações não são transação atômica (em erro, preservar tentativa parcial e usar novo ID/pasta). Verificação no mesmo SHA; comparação entre versões e execução ficam para próximas etapas. Não substitui FAST/Test Lab, não roda jogo, FULL, GPU ou Hyper. Rollback: reverter PR, preservar fechamento anterior; renovação se árvore revisada mudar.

```sh
python -m engineering_lab simulation-freeze --scenario research/simulation-foundation.json --registry /tmp/apex-sim-foundation-new --id EXP-SIM-001
python -m engineering_lab simulation-check --registry /tmp/apex-sim-foundation-new --id EXP-SIM-001
```
