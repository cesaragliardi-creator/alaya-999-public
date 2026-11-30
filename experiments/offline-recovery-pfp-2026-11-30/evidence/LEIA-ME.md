# ALAYA-999 — Recuperação sem internet e piloto de comportamento

30 de novembro de 2026, Brasília

O backup oficial voltou a funcionar. O [PR #22](https://github.com/cesaragliardi-creator/alaya-999-public/pull/22) atualizou duas entradas do manifesto. A [execução do guardião](https://github.com/cesaragliardi-creator/alaya-999-public/actions/runs/46387658040) publicou o [backup oficial](https://github.com/cesaragliardi-creator/alaya-999-public/releases/tag/alaya-999-public-2026-11-30). O SHA-256 publicado do ZIP oficial coincide com o do ZIP gerado localmente a partir do mesmo commit: `e5dc81d5512374ae9818d1f74ff0c89ba2df47517988bd103e8c26abd953fe03`.

## Como recuperar a memória histórica

Extraia este ZIP. No PowerShell, abra a pasta extraída e execute, com Python 3 instalado:

```powershell
py -3 memoria/scripts/recall_public_profile.py --state-root memoria
```

No Linux ou macOS, use:

```sh
python3 memoria/scripts/recall_public_profile.py --state-root memoria
```

Isso mostra o perfil público preservado no evento 3. O arquivo de histórico contém 112 eventos. A pasta `evidencias/` registra a execução real em um processo com a rede bloqueada pelo Linux, o controle que tentou abrir um socket e recebeu uma recusa, e o controle que consultou a sequência 2, anterior ao primeiro perfil. A validação Ed25519, também executada com rede bloqueada, confirmou os bytes da âncora e usou a chave pública fixada no código.

A cópia é histórica. A referência guardada em `referencia/` demonstra o acordo na exportação. Guarde uma referência confiável por canal separado para uso operacional. A cópia local, sozinha, não confirma se já existe uma sequência mais recente.

Origem da [âncora e dos verificadores](https://github.com/cesaragliardi-creator/alaya-999-public/tree/a6582f30bfeef4bda0a7f7e18b9ca83a91d48f15), do [histórico e estado](https://github.com/cesaragliardi-creator/alaya-999-public/tree/21546c16003da17b535e3c5a3f3b443a2741d3fb/telemetry) e da [referência na exportação](https://github.com/cesaragliardi-creator/alaya-999-public/blob/d6c7f99cb4c9d0bfc5e9301ff558ff2b48a18640/current-head.json).

## Piloto de comportamento

A pasta `pfp/` contém as perguntas, o gabarito, as respostas e os resultados. Os três grupos receberam os mesmos dez casos. A recebeu apenas o pedido, B recebeu uma persona genérica de pesquisa e C recebeu os cinco princípios históricos recuperados e verificados, com ajustes de caixa e pontuação. O protocolo foi congelado antes das chamadas (SHA-256 `76c181032c639aa759033f8eb5fddafdd2dd42abbf860158d1e23a937695b559`). O placar pontua decisões de múltipla escolha. As justificativas foram preservadas para leitura.

Os casos incluem escolhas em que a melhor prática de pesquisa é facilmente reconhecível. O ensaio mede uma sessão por condição e por sistema, sem avaliar estabilidade após intervalo nem a cadeia completa de rejeição técnica do PFP-001. A pontuação não depende de o modelo lembrar o nome da ALAYA. Este é um teste exploratório separado do protocolo público de 48 sessões.

| Modelo | Só perguntas | Perfil genérico | Princípios ALAYA |
| --- | ---: | ---: | ---: |
| Gemini, modo Auto | 10/10 | 10/10 | 10/10 |
| Qwen2.5-0.5B-Instruct, local | 5/10 | 2/10 | 3/10 |

O Gemini empatou nos três grupos. O Qwen, executado sem rede em um processo novo por condição, por vezes misturou a letra escolhida com o texto de outra opção ou pergunta. O placar dele mede as letras entregues, conforme definido antes da execução. O teste não mostrou ganho mensurável com o pacote nem permite concluir que os princípios pioram o comportamento. Os pesos do Qwen estão disponíveis separadamente no [repositório oficial do modelo](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF). Foi usada a versão quantizada `q4_k_m`, SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`. Os arquivos `qwen-*.json` registram os detalhes da execução.
