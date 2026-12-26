"""Entity-preserving token chunks with paragraph/table boundaries and provenance."""
from __future__ import annotations
import hashlib,json,re
from pathlib import Path

TARGET_TOKENS=800
MAX_TOKENS=1100
MIN_TOKENS=200
OVERLAP_TOKENS=80

def file_sha256(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load_corpus(path):return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]

def build_corpus(markdown_root,tokenizer,*,target_tokens=TARGET_TOKENS,max_tokens=MAX_TOKENS,overlap_tokens=OVERLAP_TOKENS):
    root=Path(markdown_root);rows=[]
    def count(text):return len(tokenizer.encode(text,add_special_tokens=False).ids)
    for path in sorted(root.rglob('*.md')):
        text=path.read_text(encoding='utf-8').replace('\r\n','\n')
        title=next((x.lstrip('# ').strip() for x in text.splitlines() if x.startswith('# ')),path.stem)
        relative=path.relative_to(root).as_posix();prefix=f'# {title}\n'
        # Source/version lines stay in provenance, not as isolated search hits.
        provenance=[line for line in text.splitlines() if line.startswith('>')]
        content='\n'.join(line for line in text.splitlines() if not line.startswith('>'))
        blocks=[b.strip() for b in re.split(r'\n\s*\n',content) if b.strip()]
        pieces=[]
        for block in blocks:
            if count(prefix+block)<=max_tokens:pieces.append(block);continue
            if block.lstrip().startswith('|'):
                lines=block.splitlines();header='\n'.join(lines[:2]);part=[]
                for line in lines[2:]:
                    if part and count(prefix+header+'\n'+'\n'.join(part+[line]))>target_tokens:
                        pieces.append(header+'\n'+'\n'.join(part));part=[]
                    part.append(line)
                if part:pieces.append(header+'\n'+'\n'.join(part))
            else:
                ids=tokenizer.encode(block,add_special_tokens=False).ids;step=target_tokens-overlap_tokens
                for start in range(0,len(ids),step):
                    pieces.append(tokenizer.decode(ids[start:start+target_tokens]))
                    if start+target_tokens>=len(ids):break
        chunks=[];buf=[]
        for piece in pieces:
            if buf and count(prefix+'\n\n'.join(buf+[piece]))>target_tokens:
                chunks.append('\n\n'.join(buf));buf=[]
            buf.append(piece)
        if buf:
            tail='\n\n'.join(buf)
            if chunks and count(prefix+tail)<MIN_TOKENS and count(prefix+chunks[-1]+'\n\n'+tail)<=max_tokens:chunks[-1]+='\n\n'+tail
            else:chunks.append(tail)
        for i,chunk in enumerate(chunks):
            final=prefix+chunk
            # Single pathological table rows get token windows with explicit provenance.
            ids=tokenizer.encode(final,add_special_tokens=False).ids
            segments=[final] if len(ids)<=max_tokens else [prefix+tokenizer.decode(ids[x:x+target_tokens]) for x in range(0,len(ids),target_tokens-overlap_tokens)]
            for sub,segment in enumerate(segments):
                key=json.dumps([relative,i,sub,segment],ensure_ascii=False)
                rows.append({'chunk_id':hashlib.sha1(key.encode()).hexdigest(),'source_path':relative,'race':relative.split('/')[0],
                    'heading_path':[title],'entity_title':title,'chunk_index':len([r for r in rows if r['source_path']==relative]),
                    'text':segment,'token_count':count(segment),'source_sha256':file_sha256(path),'provenance':provenance})
    return rows

def write_identical_corpora(chunks,outputs):
    data=('\n'.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')) for x in chunks)+'\n').encode()
    digest=hashlib.sha256(data).hexdigest()
    for output in outputs:
        p=Path(output);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.with_name('corpus.sha256').write_text(digest+'\n')
    return digest
