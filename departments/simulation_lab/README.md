# Simulation Laboratory

**Estado:** 0.10.2 homologada (PR #78 11/11, main a9711d1 10/10); 0.10.3 candidata; interação longitudinal sintética.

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

## 0.10.1 — Scenario Builder

Questão: gerar cenários parametrizados equivalentes sem mudar o contrato anterior? Baseline: cenário manual e plano da 0.10.0. Hipótese: permutar entradas preserva cenário e receipt; ordenar por car_id ou por SHA-256 de [sha256-grid-order-v1, seed, car_id], desempate car_id, produz grid determinístico independente do RNG Python; posições (lead - slot*spacing) mod comprimento, span menor que comprimento, posições distintas. IDs de piloto únicos são rótulos do manifesto, não atributos de execução. Equipes e controles explícitos por carro, comandos explícitos somente manuais, regras e limites anteriores preservados pela normalização original. Sem restrição de dois pilotos/equipe (pesquisa, não regulamento), sem garantia de distância física entre carrocerias, não simula largada nem clima dinâmico. Fixture pré-declarado 24 carros/12 equipes fictícias, 2 controles manuais, 120 ticks de 50 ms, 3 comandos, molhado; testes de 1 carro/seco e extremos. 13 testes: domínio, ordem, referência SHA independente, seed, wrap, rótulos, adulteração, replay de geração e compatibilidade da base. Critérios: zero rejeições de fixture válido, zero divergências de geração equivalente, zero entradas inválidas aceitas nos casos testados, zero alteração de contrato, zero ticks executados. QA Python 3.10/3.13; REF-105/106 e IDEA-033/041 como contexto da base, código original, sem novas fontes. Receita e receipt write-once com hashes de receita/cenário/plano e slots; check regenera, valida SHA e reutiliza base.check. Não são assinatura/autenticidade independente; adulteração coordenada de todos os registros não é detectável sem hash externo confiável. Publicações múltiplas não são transação atômica, falha preserva tentativa parcial; novo ID e pasta para nova tentativa. PASS de construção não é PASS de execução. Rollback: reverter PR isolada e manter registros prévios. Sem FULL, jogo, Hyper ou promoção.

```sh
python -m engineering_lab simulation-build --recipe research/simulation-builder.json --registry /tmp/apex-sim-builder-new --id EXP-BUILDER-001
python -m engineering_lab simulation-build-check --registry /tmp/apex-sim-builder-new --id EXP-BUILDER-001
```

## 0.10.2 — Deterministic Simulation

Questão pré-declarada: executar todos os ticks de cenários congelados com replay exato e sem alterar a base? Baseline independente: referência racional por carro, acumulador de distância absoluto e comandos indexados por carro. Modelo candidato inteiro: velocidade mm/s, aceleração artificial 6000*throttle/1000 - 10000*brake/1000 mm/s²; delta velocidade truncado em direção a zero por tick, saturação 0..120000, distância semi-implícita velocidade nova × dt com resto de milésimos de mm conservado. Posição circular e contagem de cruzamentos da linha; NÃO classificação ou voltas esportivas. Manual: comando somente no tick indicado, ausência = ambos pedais zero; não persiste. Automático: 500 por mil seco ou 350 molhado, sem freio. Clima fixo, seed vincula cenário mas não gera dinâmica aleatória. Carros independentes, sem interação, colisão, largada física, desgaste, estratégia, pit, aerodinâmica, regra esportiva ou calibração real. Quatro critérios originais congelados no novo plano antes de execução: ticks_executed=ticks declarados, invalid_commands=0 (reconciliação por carro, domínio validado previamente), replay_mismatches=0 (comparação de todos os frames), state_invariant_violations=0 (domínio, identidade, monotonicidade, conservação de distância/resto e cruzamentos). Fonte plano original intacto e NOT_RUN; novo ID e pasta, SHA exato, origem inclui hash do plano e receita opcional reconstruída, evidência do builder validada antes de executar. Registry v1 preserva PASS/FAIL, artefato com hash de cada frame, hash do trace e referência, primeira divergência, estado final, tempo simulado e ambiente; limite 1 MiB, 10000 hashes cabem. Verificação regenera todos os ticks e compara bytes via registry, não autentica fonte externa nem adulteração coordenada de todos os registros. Sem sobrescrita, publicações múltiplas não atômicas. Testes de fronteira 1 e 24 carros, frações, saturação, wrap, comando futuro, falha injetada, tick omitido, 10000 ticks e adulteração. 14 testes, QA Python 3.10/3.13, fixtures existentes seco 4 carros e molhado 24, 120 ticks cada; não ajustar critérios após resultado. REF-105/106 IDEA-033/041 contexto, código original, sem fonte nova. Sem FULL, jogo, Hyper ou promoção. Rollback: reverter PR isolada, preservar registros anteriores.

```sh
python -m engineering_lab simulation-execute --source /tmp/apex-sim-builder-new --source-id EXP-BUILDER-001 --registry /tmp/apex-run-new --id EXP-RUN-001
python -m engineering_lab simulation-execution-check --registry /tmp/apex-run-new --id EXP-RUN-001
```

## 0.10.3 — Multi-Agent Simulation

Questão pré-declarada: decisões longitudinais simultâneas com observações congeladas preservam determinismo, comandos manuais e orçamento de avanço? Baseline: v0.10.2 independente, REF-105/IDEA-033/034/040, Racecraft core e clearance de 0.8, sem código externo novo. Perfil separado, 1–24 carros, até 1000 ticks (limite adicional deste perfil, base permanece 10000), mesmos cenários seco 4 e molhado 24, 120 ticks. Em cada tick snapshot imutável de todos os carros; líder mais próximo entre gaps longitudinais 0..150000 mm, empate por ID, coincidência gap zero, pista circular. Para automático apenas: orçamento max(0,gap-5301 mm), usando distância inicial do líder e sem antecipar seu avanço; escolher maior velocidade inteira que respeita orçamento e velocidade proposta, preservando resto de distância. Redução instantânea de velocidade NÃO é frenagem física. Manual permanece sem veto, comandos por tick originais. Atualização simultânea, sem mudança lateral, sem prioridade esportiva; carros podem entrar em contato por comandos manuais ou estado inicial, não corrigir retrospectivamente. Diagnóstico swept de centros lineares por par, margem inclusiva 5300 mm, distingue contatos iniciais ao tick e novos; não é dinâmica de colisão. Referência independente: scan exaustivo modular, aritmética racional, busca binária de velocidade, três imagens periódicas suficientes para avanço <=120000 mm e pista >=1000000 mm. Oito critérios congelados antes de executar: quatro anteriores mais observation_mismatches, manual_override_violations, automatic_budget_violations, contact_diagnostic_mismatches iguais a zero. Contatos observados são diagnósticos, NÃO critério zero ou garantia de segurança. 13 testes de fronteira, permutação, causalidade, manual, wrap, coincidência, limite, registro separado e falha preservada. Reutiliza runner para envelopes, novo perfil explícito; plano e artefato vinculam modelo, cenário, fonte e SHA. Hash de frames inclui decisões e contatos; primeira divergência preserva hashes. Sem calibração, ultrapassagem lateral, comportamento esportivo, FULL, jogo, Hyper ou promoção. Rollback: reverter PR isolada, preservar registros existentes.

```sh
python -m engineering_lab simulation-agents --source /tmp/apex-sim-builder-new --source-id EXP-BUILDER-001 --registry /tmp/apex-agents-new --id EXP-AGENTS-001
python -m engineering_lab simulation-agents-check --registry /tmp/apex-agents-new --id EXP-AGENTS-001
```
