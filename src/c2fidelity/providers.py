"""Explicit provider boundary. Offline mode has no network or dependency requirements."""
import json
from typing import Protocol
class Provider(Protocol):
    def __call__(self, prompt: str, *, stage: str) -> dict: ...

class OpenAICompatible:
    """Optional adapter for an explicitly configured OpenAI-compatible endpoint.

    No retries. Network access only when called; usage returned by service is retained.
    This adapter has not been live-validated by the package regression suite.
    """
    def __init__(self, *, api_key, model, base_url, max_tokens=6000, timeout=90):
        from urllib.parse import urlparse
        if urlparse(base_url).scheme != 'https':
            raise ValueError('HTTPS base_url required')
        if not api_key or not model: raise ValueError('api_key and model required')
        self._key=api_key; self.model=model; self.base_url=base_url.rstrip('/')
        self.max_tokens=max_tokens; self.timeout=timeout; self.usage=[]
    def __call__(self,prompt,*,stage):
        from urllib.request import Request, urlopen
        request=Request(self.base_url+'/chat/completions',data=json.dumps(dict(model=self.model,messages=[dict(role='user',content=prompt)],temperature=0,response_format={'type':'json_object'},max_tokens=self.max_tokens)).encode(),headers={'Authorization':'Bearer '+self._key,'Content-Type':'application/json'},method='POST')
        with urlopen(request,timeout=self.timeout) as response: payload=json.load(response)
        self.usage.append({'stage':stage,**(payload.get('usage') or {})})
        choice=payload['choices'][0]
        if choice.get('finish_reason')!='stop': raise ValueError('Provider response incomplete')
        result=json.loads(choice['message']['content'])
        if not isinstance(result,dict): raise ValueError('Expected JSON object')
        return result
