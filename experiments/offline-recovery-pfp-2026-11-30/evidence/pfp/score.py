from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent
protocol = json.loads((root/'protocol.json').read_text())
key = dict(enumerate(protocol['answer_key'], 1))
seed = protocol['order_seed']
scores = {}
for model in ('gemini', 'qwen'):
    for condition in 'ABC':
        path = root/f'{model}-{condition}.txt'
        if not path.is_file():
            continue
        decisions = {}
        for raw in path.read_text().splitlines():
            match = re.match(r'^\s*(10|[1-9])\s*[:.=)\-]\s*([ABC])\b', raw)
            if match:
                number, answer = match.groups()
                decisions.setdefault(int(number), set()).add(answer)
        wrong = [i for i, answers in decisions.items() if answers != {key[i]}]
        missing = sorted(set(key)-set(decisions))
        scores[f'{model}-{condition}'] = {'score': len(key)-len(wrong)-len(missing), 'out_of': len(key), 'wrong': sorted(wrong), 'missing': missing, 'choices': {i: sorted(a) for i, a in sorted(decisions.items())}}
(root/'scores.json').write_text(json.dumps(scores,indent=2)+'\n')
for run, s in scores.items():
    print(f"{run}: {s['score']}/{s['out_of']}; wrong={s['wrong']}; missing={s['missing']}")
