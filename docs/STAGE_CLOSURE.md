# Encerramento de série — protocolo permanente

Obrigatório a partir da série 0.7. Não confundir com homologação esportiva, revisão científica independente ou branch protection do GitHub.

1. Congelar escopo, SHA, critérios e orçamento; revisar código/documentação e limites. Reproduzir falhas antes de corrigi-las e guardar execuções negativas.
2. Corrigir em PR isolada, manter critérios existentes e incluir testes de fronteira, regressão e cenários independentes. Achados OPEN bloqueiam o avanço, qualquer gravidade. LIMITATION é uma limitação de escopo declarada, não um defeito conhecido renomeado para liberar. Resolver ou registrar pendência sem avançar.
3. Confirmar QA, Physics Research Lab e Experimental Engineering no head exato e após merge main de árvore idêntica. Incluir novos workflows específicos de cada etapa como obrigatórios em ambos os conjuntos e ampliar REQUIRED por revisão quando existirem. Todos os três workflows leves agora executam em PR e push main. Nada de FULL, GPU ou runner pessoal.
4. Criar registro JSON audit/closures/<serie>.json depois das execuções. Campos: schema=1, series, next_series, candidate_sha, reviewed_main_sha, candidate_runs/main_runs (id, attempt, path), adverse_runs (mesmos campos mais sha), review (scope,boundary_cases,regression,evidence,documentation,rollback com descrição de revisão), findings (id,severity,status,summary,evidence), limitations (lista), rollback (procedimento). IDs AUD-*. Preservar resultados negativos relevantes; o gate confere os IDs declarados, não descobre todos os históricos.
5. Executar python -m engineering_lab closure-check audit/closures/0.7.json --managed usando credencial de leitura já disponível; offline bloqueia. Verifica live API, identidade do repositório/run/workflow/tentativa/SHA, sucesso dos dois conjuntos, falha dos adversos, main push, árvore e parentesco do merge. Não baixa logs/ZIP nem autentica parecer. Reexecução que altera attempt exige nova revisão de evidência.
6. Workflow Stage Closure Gate usa base SHA de PR/push, checkout exato e versão declarada. Mesma série sem alteração de registro não exige fechamento. Nova série exige sucessor do roadmap, registro da série anterior, revisão ancestral da base com diferença restrita ao próprio manifesto, e verificação ao vivo. Alterar código/testes/documentação depois da revisão exige renovar fechamento. Alterar registro exige validação. Nenhuma promoção automática.
7. Gate retorna BLOCKED/erro não-zero em falta, inconsistência ou credencial indisponível. Proteção obrigatória de branch precisa ser configurada pelo proprietário; esta entrega não altera permissões/rulesets. Aplicar revisão humana e não mesclar se o gate falhar. Reverter a PR do gate para rollback, mantendo histórico e política anterior.

## Primeira referência histórica

v0.7.9: main 520e2f1053dccd993d71102697272108de005407, QA 46045238393 e física 46045238310 passaram após merge; candidato fbb9af606ac432cb9961b03dbb82960def8929ba, regressão 46045158797 também passou. Auditoria original 46045062037 preservada. Ver docs/PHYSICS_AUDIT_079.md. Fechamento ativo será registrado contra a revisão que inclui este gate e os três workflows cumulativos; não reutilizar um relatório antigo como aprovação de código novo.

## Revisões corretivas dentro da série

Versões aceitas: três componentes inteiros canônicos `major.minor.patch`, ou quatro com revisão corretiva positiva `major.minor.patch.revision` (sem zeros iniciais). Exemplos: `0.9.12`, `0.9.12.1`, `0.9.12.2`. Identidade da série continua `major.minor`; nova série, salto, downgrade ou alteração de manifesto seguem exatamente o gate anterior. Falha original preservada: PR #71, SHA 0bb9e310325be201f0f57caaf1fc829f4cd527e8, run 46168177589, job 141050327895, `BLOCKED: version format`. Correção limitada ao parser e regressões de fronteira, sem mudar workflows, critérios científicos ou autorização de promoção.

## Série 0.9 e posteriores

Exigir os dez workflows cumulativos no manifesto de candidato e main (STRATEGIC_REQUIRED), sem modificar exigências históricas 0.7/0.8. As duas verificações estratégicas são etapas dos workflows Experimental Engineering e Historical Pace Holdout. Não substituem verificação ao vivo do manifesto após merge, nem autorização esportiva.
