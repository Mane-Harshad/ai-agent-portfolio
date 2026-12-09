"""Memory-conscious semantic retrieval for the public deployment only."""
from .ingestion import ROOT, flatten
import numpy as np

MODEL_DIR = ROOT / 'deployment' / 'model'


def pool(hidden, mask):
    weights = np.asarray(mask, dtype=np.float32)[..., None]
    vectors = (hidden * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1e-9)
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


class PublicRetriever:
    # Agent's original semantic threshold and evidence pipeline remain in use.
    kind = 'semantic'

    def __init__(self, docs, model_dir=MODEL_DIR):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.sections = flatten(docs)
        self.tokenizer = Tokenizer.from_file(str(model_dir / 'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token='[PAD]')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        self.model = ort.InferenceSession(str(model_dir / 'model.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
        self.inputs = {i.name for i in self.model.get_inputs()}
        self.vectors = np.concatenate([self.encode([s['heading']+'\n'+s['text']]) for s in self.sections])

    def encode(self, texts):
        encoded = self.tokenizer.encode_batch(texts)
        arrays = {k: np.asarray(v, dtype=np.int64) for k,v in {
            'input_ids':[e.ids for e in encoded], 'attention_mask':[e.attention_mask for e in encoded],
            'token_type_ids':[e.type_ids for e in encoded]}.items()}
        hidden = self.model.run(['last_hidden_state'], {k:v for k,v in arrays.items() if k in self.inputs})[0]
        return pool(hidden, arrays['attention_mask'])

    def search(self, question, k=5):
        scores = self.vectors @ self.encode([question])[0]
        ids = np.argsort(-scores, kind='stable')[:k]
        return [{**self.sections[int(i)], 'score':round(float(scores[i]),4)} for i in ids]
