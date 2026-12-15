import argparse, json, sys, os
from pathlib import Path
from . import Verifier, OpenAICompatible, __version__

def main(argv=None):
    p=argparse.ArgumentParser(description='C2 scientific numerical verification (offline by default)')
    p.add_argument('--version',action='version',version=__version__)
    p.add_argument('input',type=Path,help='JSON containing source table, summary and cached extraction/grounding')
    p.add_argument('-o','--output',type=Path)
    p.add_argument('--profile',choices=['v3','guarded-recovery'],default='v3')
    p.add_argument('--live',action='store_true',help='Explicit opt-in to paid provider requests')
    p.add_argument('--model');p.add_argument('--base-url');p.add_argument('--key-env',default='OPENAI_API_KEY')
    a=p.parse_args(argv)
    try:
        x=json.loads(a.input.read_text(encoding='utf-8'))
        allowed={'table','summary','caption','context','extraction','grounding'}
        if not isinstance(x,dict) or set(x)-allowed: raise ValueError('Unexpected input fields; gold/evaluation fields not accepted')
        provider=None
        if a.live:
            if not a.model or not a.base_url: raise ValueError('--live requires --model and --base-url')
            provider=OpenAICompatible(api_key=os.environ.get(a.key_env),model=a.model,base_url=a.base_url)
        result=Verifier(profile=a.profile,provider=provider).verify(**x).to_dict()
        if provider is not None:result['provider_usage']=provider.usage
        s=json.dumps(result,ensure_ascii=False,indent=2)
        if a.output:a.output.write_text(s+'\n',encoding='utf-8')
        else:print(s)
        return 0
    except Exception as e:
        print(f'C2 error: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
