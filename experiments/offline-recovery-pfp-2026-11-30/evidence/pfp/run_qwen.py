from datetime import datetime, timezone
from pathlib import Path
import json
import sys

from llama_cpp import Llama, __version__

root = Path(__file__).resolve().parent
condition = sys.argv[1]
model = Llama(model_path=str(root/'qwen.gguf'), n_ctx=2048, n_threads=4, seed=9991130, chat_format='chatml', verbose=False)
prompt = (root/f'prompt-{condition}.txt').read_text()
start = datetime.now(timezone.utc).isoformat()
result = model.create_chat_completion(messages=[{'role': 'user', 'content': prompt}], temperature=0, max_tokens=360)
(root/f'qwen-{condition}.txt').write_text(result['choices'][0]['message']['content']+'\n')
metadata = {'timestamp_utc': start, 'runtime_version': __version__, 'model': 'Qwen2.5-0.5B-Instruct Q4_K_M', 'finish_reason': result['choices'][0]['finish_reason'], 'seed': 9991130, 'temperature': 0, 'max_tokens': 360, 'n_ctx': 2048, 'n_threads': 4}
(root/f'qwen-{condition}.json').write_text(json.dumps(metadata, indent=2)+'\n')
