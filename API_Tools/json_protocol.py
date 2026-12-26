"""One bounded plain-JSON output protocol; no knowledge or strategy is added."""
import json,hashlib,re
from functools import lru_cache
from pathlib import Path

def plain_macro_schema(names=None):
    # Constrain JSON shape, not the model's semantic choice of entity.
    # An enum can mask Larva into LurkerMP; the runtime validates names explicitly.
    return {'type':'object','properties':{'reason':{'type':'string','maxLength':700},
        'ordered_names':{'type':'array','items':{'type':'string','pattern':'^[A-Za-z][A-Za-z0-9_]{0,63}$'},'minItems':1,'maxItems':32}},
        'required':['reason','ordered_names'],'additionalProperties':False}

@lru_cache(maxsize=1)
def grammar_catalog():
    return json.loads(Path(__file__).with_name('passive_grammars.json').read_text())

def ensure_plain_json(request, pool_config=None):
    if (request.get('extra_body') or {}).get('structured_outputs'):
        return
    fmt=request.get('response_format')
    if fmt and fmt.get('type')!='json_schema':return
    if fmt:
        schema=fmt['json_schema']['schema']
        key=hashlib.sha256(json.dumps(schema,sort_keys=True).encode()).hexdigest()
    else:
        system='\n'.join(m.get('content','') for m in request.get('messages',[]) if m.get('role')=='system')
        found=re.search(r'macro decision agent for a (Terran|Protoss|Zerg) StarCraft II bot',system)
        race=found.group(1).lower() if found else 'generic'
        schema=grammar_catalog()['plain_macro_schemas'][race]
        key='plain_macro_order_'+race
        fmt={'type':'json_schema','json_schema':{'name':'macro_order','strict':True,'schema':schema}}
    if (pool_config or {}).get('structured_output_mode')=='json_schema':
        request['response_format']=fmt
    else:
        request.pop('response_format',None)
        request.setdefault('extra_body',{})['structured_outputs']={'grammar':grammar_catalog()[key]}
