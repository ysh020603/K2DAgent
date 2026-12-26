"""Count complete chat requests against the deployed template and context limit."""
from __future__ import annotations
import json, urllib.request

SAFETY_MARGIN = 2048
MAX_INPUT = 16000

def count_request(request: dict, *, base_url: str, api_key: str, context_limit=32768, opener=None):
    payload = {'model': request['model'], 'messages': request['messages'],
               'add_generation_prompt': True,
               'chat_template_kwargs': (request.get('extra_body') or {}).get('chat_template_kwargs', {'enable_thinking': False})}
    url = str(base_url).rstrip('/')
    if url.endswith('/v1'): url = url[:-3]
    try:
        req = urllib.request.Request(url+'/tokenize', data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json','Authorization':'Bearer '+str(api_key)})
        send = opener.open if opener is not None else urllib.request.urlopen
        with send(req, timeout=15) as response:
            data = json.load(response)
        count = int(data['count'])
        deployed = int(data.get('max_model_len') or context_limit)
        return count, min(int(context_limit), deployed), 'server_tokenizer'
    except Exception:
        # A deliberately conservative byte bound, including per-message framing.
        count = len(json.dumps(payload, ensure_ascii=False).encode('utf-8')) + 128*len(payload['messages']) + 512
        return count, int(context_limit), 'conservative_utf8_bound'

def guard_request(request: dict, *, base_url: str, api_key: str, context_limit=32768, opener=None):
    count, limit, method = count_request(request, base_url=base_url, api_key=api_key, context_limit=context_limit, opener=opener)
    output = int(request.get('max_tokens') or 3072)
    maximum = min(MAX_INPUT, limit-output-SAFETY_MARGIN)
    if count > maximum:
        raise ValueError(f'input_budget_exceeded:input={count},allowed={maximum},output={output},limit={limit}')
    return {'input_tokens':count,'output_reserved':output,'context_limit':limit,
            'safety_margin':SAFETY_MARGIN,'input_limit':maximum,'count_method':method}
