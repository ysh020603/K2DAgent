"""Build matching BM25 and embedding indexes for the knowledge corpus."""
import json,pickle,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
from SC2_Agent.passive.retrieval.common import embed_base_url, embed_model
from SC2_Agent.passive.retrieval.corpus import load_corpus,file_sha256
from SC2_Agent.passive.retrieval.bm25_backend import bm25_tokenize
from SC2_Agent.passive.retrieval.embeddings import request_embeddings,normalize_vector
rows=load_corpus(ROOT/'rag_store/bm25/corpus.jsonl');digest=file_sha256(ROOT/'rag_store/bm25/corpus.jsonl')
assert digest==file_sha256(ROOT/'rag_store/embedding/corpus.jsonl')
with (ROOT/'rag_store/bm25/bm25.pkl').open('wb') as f:pickle.dump({'tokenized_corpus':[bm25_tokenize(r['text']) for r in rows],'k1':1.5,'b':.75},f)
vectors=[]
base_url=embed_base_url(); model=embed_model()
for i in range(0,len(rows),16):
    batch=rows[i:i+16]
    values,_=request_embeddings([r['text'] for r in batch],base_url=base_url,model=model)
    vectors.extend(normalize_vector(v) for v in values)
    print('Embedded',i+len(batch),'/',len(rows),flush=True)
matrix=np.stack(vectors).astype(np.float16)
np.save(ROOT/'rag_store/embedding/embeddings.npy',matrix)
np.save(ROOT/'rag_store/embedding/chunk_ids.npy',np.asarray([r['chunk_id'] for r in rows]))
assert np.isfinite(matrix).all() and matrix.shape==(len(rows),4096)
assert np.allclose(np.linalg.norm(matrix.astype(np.float32),axis=1),1,atol=.002)
for backend in ['bm25','embedding']:
    meta={'backend':backend,'corpus_sha256':digest,'chunk_count':len(rows),'embedding_model':model,
          'dimension':4096,'normalized':True,'protocol':'passive_json_v1'}
    (ROOT/'rag_store'/backend/'build_meta.json').write_text(json.dumps(meta,indent=2))
print('Indexes validated',matrix.shape,flush=True)
