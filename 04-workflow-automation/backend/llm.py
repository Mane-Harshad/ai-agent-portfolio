import json
import os
import re
import time
import threading
import requests


class ProviderError(Exception):
    pass


class Gemini:
    def __init__(self):
        self.key = os.getenv('GEMINI_API_KEY', '').strip()
        self.model = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite').removeprefix('models/')
        self.min_interval = max(0.0, float(os.getenv('GEMINI_MIN_INTERVAL_SECONDS', '0')))
        self._last_request = None
        self._lock = threading.Lock()
        if not self.key:
            raise ProviderError('GEMINI_API_KEY is not configured.')
        if not re.fullmatch(r'[a-zA-Z0-9._-]+', self.model):
            raise ProviderError('Invalid model name.')

    def generate(self, system, payload):
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
        body = {
            'systemInstruction': {'parts': [{'text': system}]},
            'contents': [{'role': 'user', 'parts': [{'text': json.dumps(payload, ensure_ascii=False)}]}],
            'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1},
        }
        for attempt in range(2):
            try:
                with self._lock:
                    if self._last_request is not None:
                        time.sleep(max(0, self.min_interval - (time.monotonic() - self._last_request)))
                    self._last_request = time.monotonic()
                    r = requests.post(url, headers={'x-goog-api-key': self.key}, json=body, timeout=(10, 60))
            except requests.Timeout:
                reason = 'Gemini request timed out. Check connectivity or try another available model.'
            except requests.ConnectionError:
                reason = 'Gemini connection failed. Check internet, DNS or proxy settings.'
            except requests.RequestException:
                raise ProviderError('Gemini network request failed.') from None
            else:
                if r.ok:
                    try:
                        candidate = r.json()['candidates'][0]
                        if candidate.get('finishReason') not in (None, 'STOP'):
                            raise ProviderError('Gemini generation did not finish normally.')
                        raw = ''.join(p.get('text', '') for p in candidate['content']['parts'] if not p.get('thought'))
                        result = json.loads(raw)
                        if not isinstance(result, dict):
                            raise ValueError('Expected JSON object')
                        return result
                    except (ValueError, KeyError, IndexError, TypeError):
                        raise ProviderError('Gemini returned an invalid or incomplete JSON response.') from None
                status = r.status_code
                if status in (401, 403):
                    raise ProviderError(f'Gemini HTTP {status}: check API key and project permissions.')
                if status == 404:
                    raise ProviderError('Gemini HTTP 404: configured model or endpoint is unavailable to this project.')
                if status == 429:
                    # Do not retry blindly on exhausted daily/spend quotas.
                    try:
                        details = r.json().get('error', {}).get('details', [])
                        violations = [str(v.get('quotaId', '')) + ' ' + str(v.get('quotaMetric', '')) for d in details if isinstance(d, dict) for v in d.get('violations', []) if isinstance(v, dict)]
                        quota = ' '.join(violations).lower()
                        daily = any(x in quota for x in ('perday', 'per_day', 'daily', 'spend'))
                        delays = [float(d['retryDelay'].rstrip('s')) for d in details if isinstance(d, dict) and isinstance(d.get('retryDelay'), str)]
                        retry_after = r.headers.get('Retry-After', '')
                        if retry_after.isdigit(): delays.append(float(retry_after))
                    except (ValueError, TypeError, AttributeError):
                        daily, delays = False, []
                    if attempt == 0 and not daily and delays and 0 <= max(delays) <= 60:
                        time.sleep(max(2, max(delays)) + 1)
                        continue
                    hint = ' Daily or spend quota may be exhausted.' if daily else ' Check AI Studio usage and limits.'
                    raise ProviderError('Gemini HTTP 429: quota or rate limit exceeded.' + hint)
                if status not in (408, 500, 502, 503, 504):
                    raise ProviderError(f'Gemini HTTP {status}: request rejected. Check model and configuration.')
                reason = f'Gemini HTTP {status}: temporary upstream failure or timeout.'
            if attempt == 0:
                time.sleep(2)
        raise ProviderError(reason + ' One retry also failed.')

    def function_turn(self, contents, declarations):
        """Native generateContent function calling; preserve returned Parts verbatim."""
        url=f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
        body={'contents':contents,'tools':[{'functionDeclarations':declarations}], 'toolConfig':{'functionCallingConfig':{'mode':'ANY'}},'generationConfig':{'temperature':0.1}}
        for attempt in range(2):
            try:
                with self._lock:
                    if self._last_request is not None:time.sleep(max(0,self.min_interval-(time.monotonic()-self._last_request)))
                    self._last_request=time.monotonic()
                    r=requests.post(url,headers={'x-goog-api-key':self.key},json=body,timeout=(10,60))
            except requests.RequestException:
                if attempt==0:time.sleep(2);continue
                raise ProviderError('Tool-calling network request failed.') from None
            if r.ok:
                try:
                    c=r.json()['candidates'][0]
                    if c.get('finishReason') not in (None,'STOP'):raise ValueError
                    content=c['content'];assert isinstance(content['parts'],list)
                    return content
                except (KeyError,IndexError,ValueError,TypeError,AssertionError):raise ProviderError('Invalid tool-calling response.') from None
            if r.status_code in (408,500,502,503,504) and attempt==0:time.sleep(2);continue
            if r.status_code==429 and attempt==0:
                try:
                    ds=r.json().get('error',{}).get('details',[]); hints=' '.join(str(d.get('violations','')) for d in ds).lower(); delays=[float(d['retryDelay'].rstrip('s')) for d in ds if 'retryDelay' in d]
                    if not any(k in hints for k in ('perday','per_day','daily','spend')) and delays and 0<=max(delays)<=60:time.sleep(max(delays)+1);continue
                except (ValueError,TypeError):pass
            raise ProviderError(f'Gemini tool-calling HTTP {r.status_code}. Check model availability, credentials and quota.')
