# Restauração de memória assinada

O bootstrap público do PR #20 usa Ed25519, SHA-256 e a versão fixada para autenticar a âncora. O histórico de memória tem uma cadeia de hashes, e seu estado precisa corresponder ao último evento. Uma cópia antiga coerente satisfazia essas verificações e chegava ao modelo como estado vigente.

O teste avançou o gravador real (`autonomous_public_memory.advance`) da sequência 1 à 2 em uma base descartável. Assinou cada arquivo de estado com uma chave Ed25519 temporária e conferiu a assinatura com o OpenSSH. O teste restaurou em conjunto o estado, o histórico e a assinatura da sequência 1. A referência da sequência 2 ficou fora da base. O teste chamou o ponto de entrada da linha de comando do bootstrap e substituiu a leitura remota pelos arquivos da base de teste. Um modelo simulado recebeu o JSON apenas quando o bootstrap retornou código 0. As assinaturas dos estados foram controles do experimento. No fluxo de entrega, a assinatura verificada pelo bootstrap é a da âncora. A vigência depende da referência externa ao histórico.

| Cenário | PR #20, antes da correção | Com a correção |
| --- | --- | --- |
| Estado vigente (sequência 2), assinatura válida | Código 0, uma entrega | Código 0, uma entrega |
| Backup restaurado (sequência 1), assinatura ainda válida | Código 0, uma entrega da sequência 1 | Código 2, nenhuma entrega, histórico antigo |
| Referência ausente ou arquivo indisponível | — | Código 2, nenhuma entrega, vigência não verificável |
| Referência inválida | — | Código 2, nenhuma entrega, vigência não verificável |
| Mesma sequência com hash diferente | — | Código 2, nenhuma entrega, histórico divergente |

## Reproduzir

Python 3.12.14 e OpenSSH 10.0p2. Os cinco testes de regressão e os 44 testes da suíte passaram, sem chamadas de rede ou de API de modelos.

```sh
python3 -B -m unittest discover -s tests -p test_bootstrap_alaya999.py -k TestSignedMemoryRecovery -v
python3 -B -m unittest discover -s tests -v
```

Para observar o comportamento anterior, reúna o checkout do PR #20 e somente o arquivo de teste deste PR em um diretório temporário.

```sh
rollback_baseline=$(mktemp -d)
git archive 5cd4bc5bbe43a50d602284ba83d9058cb1a3e841 | tar -x -C "$rollback_baseline"
cp tests/test_bootstrap_alaya999.py "$rollback_baseline/tests/"
(
  cd "$rollback_baseline" || exit 1
  PYTHONPATH=tests python3 -B - <<'PY'
from test_bootstrap_alaya999 import TestSignedMemoryRecovery

case = TestSignedMemoryRecovery()
try:
    case.setUp()
    for sequence in (2, 1):
        if sequence == 1:
            case.restore_first_backup()
        status, _, _ = case.recover()
        assert status == 0
        case.model.assert_called_once()
        assert case.model.call_args.args[0]["event_sequence"] == sequence
        print(f"Baseline: sequence {sequence}, valid signature, one model call")
        case.model.reset_mock()
finally:
    case.doCleanups()
PY
)
```

## Condições para a proteção

- O hospedeiro fornece `--trusted-head-file` ao entregar memória vigente ao modelo. O arquivo é um objeto JSON com `event_sequence` (inteiro positivo) e `event_head_sha256` (64 dígitos hexadecimais minúsculos). Os dois valores vêm da mesma revisão aprovada.
- Mantenha a referência sob controle do hospedeiro em armazenamento protegido de alterações e restaurações da base. Atualize o arquivo atomicamente a partir de uma fonte independente e confiável quando um estado novo se tornar vigente. Gerar o arquivo a partir do backup restaurado ou restaurar também a referência elimina a proteção. A atualização confiável da referência cabe à implantação.
- A comparação exata suspende a entrega até que a referência e o histórico sejam sincronizados. A checagem descreve a revisão vigente no momento da leitura da referência. A auditoria continua emitindo metadados de consistência. O piloto Gemini de âncora continua enviando apenas a âncora estática autenticada.
