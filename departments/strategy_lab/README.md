# Strategy Research Lab

**Estado:** 0.9.10 homologada (PR #68 e main a424e85: 10/10 cada); 0.9.11 candidata.

## Mandato

Monte Carlo, VSE, undercut/overcut, previsão imperfeita, pit windows, double stack e stints.

## Restrições

Comparar heurística simples antes de ML; informação disponível no tick; sem vazamento do futuro.

## Entrega e aceitação

Comparação de estratégias com seeds e incerteza. Toda entrega exige hipótese, critérios prévios, revisão exata, evidência e limitações. Consulte [protocolo](../../docs/RESEARCH_PROTOCOL.md). Não assumir integração automática.

## Primeira capacidade

`strategy_weather_decision`: 32 episódios sintéticos de oito voltas, um pit obrigatório antes de uma volta, dois pneus artificiais, clima binário observado, 32 previsões por decisão. Heurística troca por incompatibilidade ou metade do horizonte; Monte Carlo replaneja com previsão estocástica e informação atual. Os caminhos de previsão são comuns às alternativas e a geração dos episódios de teste usa seed separada. Oráculo retrospectivo somente para avaliação. Critérios pré-declarados: zero ações inválidas, divergências de replay ou regret negativo. Diferença de regret é exploratória, não critério de aprovação. Não é VSE, não simula tráfego, double stack ou pneus reais. Nenhuma integração esportiva autorizada.

## Auditoria da primeira candidata

A avaliação original observou regret médio de 5725 ms para a heurística e 8850 ms para Monte Carlo (32 casos). A política amostrada otimiza um plano fixo e replaneja depois; não é uma solução ótima de controle adaptativo. Não selecionar seeds/limiares depois de observar os casos; preservar esse resultado e desenvolver referência adaptativa causal em experimento posterior. A auditoria corrige entradas fracionárias/booleanas de pit, valida estado inicial antes da troca, verifica custo total contra o plano realmente aplicado e testa todas as 16 sequências binárias de quatro voltas para três regimes e ambas as políticas.

## Referência adaptativa 0.9.1

Modelo de decisão causal: estado (voltas restantes, pneu, idade, clima atual, pit já feito), ações aguardar ou trocar para seco/molhado. Bellman minimiza custo esperado em milissegundos, com numerador inteiro e denominador 1000^(voltas restantes−1). Probabilidade de transição conhecida, risco neutro. Um pit obrigatório; nenhum acesso ao clima futuro real. Empate determinístico: seco, molhado, aguardar. Comparação exata ponderada das 256 sequências binárias de oito voltas em cada regime 0/250/500/1000 por mil; pesos de clima inicial iguais. O replay verifica valor esperado, causalidade, custo e legalidade contra as políticas originais. Amostra separada de 64 casos com seed 20261127 e forecast seed 42; resultado amostral exploratório. Não alterar critérios após observação; não confundir ótimo deste modelo sintético com ótimo real. REF-106/IDEA-041/045/048 são referências conceituais do portfólio, nenhum código externo copiado.

## Weather Prediction Intelligence 0.9.2

O clima atual é observado, mas a taxa de mudança é desconhecida. Dois regimes sintéticos de 100 e 600 por mil têm prior igual; posterior exato por contagem de mudanças e permanências. A decisão de pit usa apenas prefixo observado. Comparar heurística, Bellman com taxa fixa 350 por mil, Bellman Bayesiano e limite inferior com regime conhecido. Enumerar 256 sequências de oito voltas, medir custo esperado e Brier das previsões de mudança (menor é melhor). A amostra independente usa seed 20261128, 32 casos por taxa 100/600/900, incluindo regime fora do prior; ranking amostral exploratório. Dominância e Brier exatos somente sob distribuição assumida. Sem radar real, intensidade de chuva, previsão meteorológica operacional ou integração esportiva.

## Multi-Stint Strategy Intelligence 0.9.3

Estado: voltas restantes, pneu, idade, clima observado, contagem de mudanças/permanências e número de pits realizados. Ações aguardar, trocar para seco ou molhado; entre um e três pits antes de voltas distintas. Empates favorecem aguardar, depois seco e molhado. Reutiliza custos artificiais de 0.9.0 e posterior 0.9.2 sem alterar os experimentos anteriores. Comparar valor esperado de um pit com referência anterior (empates podem mudar a trajetória) e de até três pits em 256 sequências ponderadas. Oráculo retrospectivo independente enumera planos completos somente para avaliação. Amostra seed 20261129, 24 casos por regime 100/600/900. Oito critérios zero, ranking amostral exploratório. Não há inventário, limite regulamentar real, compostos slick distintos, tráfego, desgaste calibrado ou integração.

### Resultado e cobertura adicional

A candidata inicial (e6c34284747b54032cdd6ab24189387017b98575, run 46079717651) retornou PASS em todos os oito critérios; custo esperado idêntico 768841,0201 ms e uma parada em todas as 72 amostras. O fixture original não demonstra benefício de múltiplas paradas. Preservado sem alterações. Testes adicionais de cobertura verificam replays com duas/três paradas obrigatórias em todas as sequências de quatro voltas e a decisão opcional de parada adicional em estado condicional sintético de pneu gasto e clima persistente. Esses estados não são novas amostras de desempenho, não representam a trajetória original e não alteram o gate experimental.

## Tyre Degradation Intelligence 0.9.4

Novo modelo isolado: custo por volta em ms = 90000 + offset + slope*idade + curva*max(0,idade-cliff)^2 + penalidade de incompatibilidade climática de 8000. Perfis artificiais (offset, slope, cliff, curva): soft (0,220,5,750), medium (350,150,8,450), hard (850,90,12,250), wet (500,130,8,350). Idade em voltas completadas, não desgaste físico medido. Pneu inicial medium idade 4, pit 24000 ms. Comparar um vs até três pits sob custos idênticos; posterior 0.9.2, 256 sequências de oito voltas ponderadas e 72 episódios separados de doze voltas (24 por taxa 100/600/900, seed 20261130). Critérios congelados: zero erros de curva, causalidade, peso, Bellman, dominância esperada, legalidade/contabilidade, replay e regret negativo. Oráculo de segmentos retrospectivo independente, testado por enumeração curta. Nenhum ajuste após observar resultados; ranking amostral exploratório. Não é modelo térmico de physics_tyre, não representa compostos históricos reais nem substitui o motor oficial.

## Undercut & Overcut Intelligence 0.9.5

Janela seca de quatro voltas, um pit antes de uma volta, três slicks artificiais da 0.9.4. Rival exógeno para na volta de índice 1 ou 2 (zero-based), soft, ritmo ±500 ms/volta, quatro hipóteses equiprováveis fixas. Classificação de undercut/overcut relativa ao pit realizado do rival, não garantia de ultrapassagem. Rank de saída e chegada por ordem temporal na mesma fronteira de distância; não é posição instantânea. Tráfego exógeno: carro que cruzou até 2000 ms antes da saída implica perda fixa de 1500 ms na volta de saída; empate desfavorável. Comparação solo (menor tempo sem tráfego) vs duelo (minimiza contagem de derrotas, soma de gaps, tempo próprio, desempate por índice). Escolha antes de sortear rival realizado. Grid 24 estados × 12 planos × 4 hipóteses, 96 casos amostrais seed 20261201. Seis critérios de contrato, não superioridade amostral. Sem física de ultrapassagem, reação adversária, pit queue ou integração esportiva. REF-106 e ideias do portfólio, nenhum código externo copiado.

### Auditoria corretiva da candidata

Carros de fundo distintos podem cruzar no mesmo milissegundo; offsets continuam ordenados, mas repetições são permitidas. Empates de chegada são não-vitórias e a ordem estimada é conservadora. O atraso permanece único e limitado. Uma referência independente por somas de segmentos verifica tempos próprio e rival, saída, gap, tráfego, ranks e ótimo de todos os planos no grid original e na amostra. Cinco testes adicionais cobrem empates, entradas inválidas, extremos de domínio e detecção de erros injetados. Seed, amostra, parâmetros e seis limiares congelados permanecem. Sem alegação de calibração ou promoção esportiva.

## Pit Window Intelligence 0.9.6

Janela de quatro voltas a partir de snapshot observado, 0 ou 1 pit próprio conforme obrigação, quatro compostos sintéticos. Restrições de índice inicial/final e trava manual de volta; a trava não é cancelada por chuva. Posterior de 0.9.2 (taxas 100/600 por mil), oito caminhos futuros × quatro hipóteses rivais de 0.9.5, pesos inteiros exatos. Minimiza gap esperado; primeira/última volta delimitam conjunto discreto de alternativas até 1000 ms do ótimo (não implicam continuidade). Ideal pode ser nenhuma parada; probabilidade de ficar até 1000 ms do melhor plano retrospectivo é condicional ao modelo, não confiança calibrada. Baseline fixa pit no meio da janela, com composto baseado no clima observado. 32 estados × até 17 planos × 32 hipóteses, 96 casos pareados seed 20261202, sete critérios zero e nove testes. Oráculo independente por segmentos; amostra exploratória inclui taxa 900 fora do prior. Recalcular com novo snapshot; não é replay adaptativo integral, não há fila, inventário, reação rival ou integração esportiva.

## Traffic Prediction Intelligence 0.9.7

Extensão isolada da janela 0.9.6. Carros de fundo possuem composto, idade e ritmo exógenos; rival mantém prior 0.9.5. A cada fronteira de volta, carros à frente mais lentos produzem pressão proporcional à vantagem de ritmo e proximidade prevista (janela 2000 ms). Perda compartilhada: maior pressão em ms + 250 ms por carro adicional afetado, limitada à maior vantagem e 3000 ms/volta. Sem soma de perdas individuais; atraso propagado nas próximas voltas, inclusive para planos sem parada. Ar limpo significa ausência de pressão temporal modelada, não medição aerodinâmica. Comparar seleção de 0.9.6 com seleção do novo proxy em mesmo ambiente variável. 32 estados × até 17 planos × 32 hipóteses; 64 casos pareados, seed 20261203, oito critérios zero e oito testes. Referência racional da pressão, contabilidade independente de segmentos limpos e invariância de ordem. Ranking exploratório, sem interação recíproca, posição física, calibração ou promoção esportiva. Código original.

## Adaptive Rival Strategy 0.9.8

Duelo de quatro voltas: plano próprio aberto de 0.9.7 e rival com uma parada obrigatória. Decisões congeladas antes de ambos os serviços; parada própria só pode influenciar o rival na volta seguinte. Perfil cover antecipa parada após observar pit próximo (gap pré-serviço até 5000 ms); extend pode adiar a parada nominal uma vez se o adversário ainda não parou e o ritmo relativo permitir (margem 500 ms). Gatilhos prioritários de chuva, desgaste adicional de 4000 ms e prazo final; compostos escolhidos pelo clima atual. Pressão temporal recíproca do par usando 0.9.7, fundo exógeno. Comparar plano anterior com plano que considera respostas, no mesmo ambiente reativo. 32 estados × 16 planos × 64 hipóteses (32 de clima/rival × 2 perfis equiprováveis), 48 casos pareados seed 20261204. Oito critérios congelados e oito testes; verificar decisões de prefixos iguais, contabilidade dos dois carros, ordem manual, ausência de reações repetidas e regret não negativo. Não é jogo simultâneo ótimo, não há resposta adaptativa própria dentro do horizonte, nem calibração, ultrapassagem física ou integração. Ranking amostral exploratório.

## Double Stack Intelligence 0.9.9

Dois pilotos, um box, até uma parada por piloto, horizonte de quatro voltas. Reutiliza planos legais de 0.9.6 e custos de 0.9.4; oito caminhos de clima com pesos inteiros de 0.9.6 marginalizados sobre rival. Chegada ao box em relógio comum; serviço de 1000–6000 ms (padrão 3000) já incluído na perda fixa de 24000 ms, adiciona-se somente espera. Ordem cronológica, prioridade determinística apenas em empate, sem ultrapassar chegada anterior. A prioridade também pode ponderar o custo do piloto em 1 ou 2. Minimiza soma ponderada de tempos próprios; baseline escolhe cada plano independentemente sem fila, ambos avaliados no mesmo box. Duas paradas na mesma volta não implicam fila; paradas em voltas diferentes podem conflitar no relógio absoluto. Travas manuais não são alteradas, inclusive se ambas provocam espera. Grid 16 × 256 × 8, 48 casos pareados seed 20261205; oito critérios zero e oito testes. Oráculo de segmentos e de intervalo entre duas chegadas. Sem tráfego na pista ou adversário reativo nesta experiência isolada, sem fila física de pit lane, estoque, calibração ou integração esportiva. Ranking amostral exploratório.

## Safety Car Strategy Intelligence 0.9.10

Neutralização sintética de quatro voltas, somente Safety Car; VSC não pertence ao escopo 2012. Oito caminhos de clima de 0.9.6 × oito caminhos de SC, transição por mil: entrada 100 e permanência 600, independentes do clima. Custo relativo de pit 12000 ms durante SC contra 24000 ms em verde; serviço já incluído, fila adicional pela 0.9.9. Volta neutralizada 130000 ms mais um quarto da diferença do custo sintético para 90000 ms, idade aumenta uma volta. Compara modo fixo e oportunidade: antecipar a parada nominal apenas em SC observado, antes da volta nominal e dentro da janela legal; não cria parada extra nem altera trava manual. Otimiza a soma ponderada do tempo dos pilotos. Baseline é plano fixo da 0.9.9. Oito estados × 512 pares/modos × 64 cenários, 24 amostras pareadas seed 20261206 com taxas de SC fora do prior. Oito critérios zero e oito testes, referência de segmentos e fila, verificação de causalidade por prefixos. Oráculo retrospectivo apenas para regret. Sem compressão física do pelotão, regras de race control, fechamento de pit, temperatura, física da relargada, tráfego ou VSC; parâmetros inventados, ranking exploratório, sem integração esportiva.

## Strategy Risk & Uncertainty 0.9.11

Mesma classe de políticas fixas/oportunidade, dois pilotos e 64 caminhos ponderados de 0.9.10. Regret por cenário = custo ponderado da equipe menos mínimo retrospectivo entre políticas legais; esse mínimo é referência de avaliação, não controlador que conhece o futuro. Distribuição discreta exata, média, cauda inferior/superior de 20% de massa (inclui frações de átomos na fronteira), pior regret e probabilidade condicional de regret zero. Conservador minimiza média de regret e cauda superior com pesos iguais; equilibrado minimiza média (equivale a minimizar custo esperado); agressivo minimiza média e cauda inferior com pesos iguais. Desempate por ordem de enumeração. Todos escolhem antes da realização da amostra; trava manual preservada. Quatro estados × 512 políticas × 64 previsões, 24 casos pareados seed 20261207 fora do prior de SC, oito critérios zero e oito testes. Referência independente por integral de quantil racional e segmentos de 0.9.10. Divergência de perfis é observação, não obrigação; não há promessa de ganho agressivo nem calibração de probabilidades, pontos de campeonato, integração esportiva ou tráfego físico. Código original.
