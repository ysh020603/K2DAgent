"""Run using an installed tokenizer runtime; never loads model weights."""
import json,os,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tokenizers import Tokenizer
from SC2_Agent.passive.retrieval.corpus import build_corpus,write_identical_corpora
p=Path(os.environ['SC2_TOKENIZER_PATH'])
tokenizer=Tokenizer.from_file(str(p))
rows=build_corpus(ROOT/'data_sc2_260901/markdown',tokenizer)
digest=write_identical_corpora(rows,[ROOT/'rag_store/bm25/corpus.jsonl',ROOT/'rag_store/embedding/corpus.jsonl'])
counts=sorted(r['token_count'] for r in rows)
meta={'protocol':'passive_json_v1','corpus_sha256':digest,'chunk_count':len(rows),'document_count':len(set(r['source_path'] for r in rows)),
      'target_tokens':800,'max_tokens':1100,'overlap_tokens':80,'min_tokens_soft':200,'tokenizer_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
      'tokens_min':counts[0],'tokens_p50':counts[len(counts)//2],'tokens_p95':counts[int(len(counts)*.95)],'tokens_max':counts[-1]}
assert max(counts)<=1100
assert len(set(r['chunk_id'] for r in rows))==len(rows)
(ROOT/'rag_store/corpus_manifest.json').write_text(json.dumps(meta,indent=2))
print(json.dumps(meta))
