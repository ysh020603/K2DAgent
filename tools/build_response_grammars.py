"""Compile the same response schemas into compact JSON grammar to bound inter-field whitespace."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from SC2_Agent.passive.runner import response_schema
from SC2_Agent.naive.data_tools import race_unit_names,race_upgrade_names
from API_Tools.json_protocol import plain_macro_schema
plain={'generic':plain_macro_schema()}
for race in ['terran','protoss','zerg']:
 plain[race]=plain_macro_schema(race_unit_names(race)+race_upgrade_names(race))
schemas={'plain_macro_order_'+race:schema for race,schema in plain.items()}
for race in ['terran','protoss','zerg']:
 for phase in ['plan_development','recall_knowledge_development','recall_knowledge_ordering','final_order']:
  schema=response_schema(phase,race_unit_names(race)+race_upgrade_names(race))['json_schema']['schema']
  key=hashlib.sha256(json.dumps(schema,sort_keys=True).encode()).hexdigest();schemas[key]=schema
code='import json,sys,xgrammar;data=json.load(sys.stdin);print(json.dumps({k:str(xgrammar.Grammar.from_json_schema(v,any_whitespace=True)) for k,v in data.items()}))'
p=subprocess.run([os.environ.get('SC2_GRAMMAR_PYTHON', sys.executable),'-c',code],input=json.dumps(schemas),text=True,capture_output=True,check=True)
catalog={k:g.replace(r'[ \n\t]*',r'[ \n\t]{0,16}') for k,g in json.loads(p.stdout).items()};catalog['plain_macro_schemas']=plain
target=ROOT/'API_Tools/passive_grammars.json';target.write_text(json.dumps(catalog))
print('Compiled',len(schemas),'unique schemas; bytes',target.stat().st_size)
