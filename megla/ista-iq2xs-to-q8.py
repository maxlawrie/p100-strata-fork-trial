#!/usr/bin/env python3
"""ista-iq2xs-to-q8.py IN.gguf OUT.gguf : copy a GGUF, writing its IQ2_XS routed experts again as Q8_0.

Scream-P100's split engine has no kernel for IQ2_XS experts (check_supported in engine/src/model.cpp) and refuses
ISTA-DASLab's Qwen4-35B-A3B GSQ-RCO files, which keep the experts of a few layers in it. Q8_0 experts it reads on
every path. Every other tensor and every metadata entry is copied as it is. Not exact: a Q8_0 block has one scale
for 32 values, IQ2_XS one for 16, so a value moves by up to half a Q8_0 step (1/254 of its block's largest value).
The script prints the largest and the RMS move of each tensor, then reads OUT back and compares everything else.

Needs llama.cpp's gguf-py on PYTHONPATH (the engine image has it in /opt/scream/third_party/llama.cpp/gguf-py).
"""
import sys

import numpy as np

import gguf
from gguf import GGMLQuantizationType as T
from gguf import quants

src, dst = sys.argv[1], sys.argv[2]
r = gguf.GGUFReader(src)
arch = r.fields[gguf.Keys.General.ARCHITECTURE].contents()
w = gguf.GGUFWriter(dst, arch=arch, endianess=r.endianess)
for f in r.fields.values():
    if f.name == gguf.Keys.General.ARCHITECTURE or f.name.startswith("GGUF."):
        continue
    vt = f.types[0]
    w.add_key_value(f.name, f.contents(), vt, sub_type=f.types[-1] if vt == gguf.GGUFValueType.ARRAY else None)


def is_target(t):
    return t.tensor_type == T.IQ2_XS and "_exps.weight" in t.name


new = {}
for t in r.tensors:
    if is_target(t):
        x = quants.dequantize(np.asarray(t.data), T.IQ2_XS)
        q = quants.quantize(x, T.Q8_0)
        d = np.abs(quants.dequantize(q, T.Q8_0) - x)
        rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
        print(f"{t.name}: {t.n_bytes / 1e6:.0f} MB IQ2_XS -> {q.nbytes / 1e6:.0f} MB Q8_0; largest move {d.max():.3e}, "
              f"RMS move {float(np.sqrt(np.mean(np.square(d, dtype=np.float64)))):.3e}, the tensor's RMS {rms:.3e}", flush=True)
        new[t.name] = q
        w.add_tensor_info(t.name, q.shape, q.dtype, q.nbytes, T.Q8_0)
    else:
        w.add_tensor_info(t.name, t.data.shape, t.data.dtype, t.data.nbytes, t.tensor_type)
w.write_header_to_file()
w.write_kv_data_to_file()
w.write_ti_data_to_file()
for t in r.tensors:
    w.write_tensor_data(new[t.name] if t.name in new else t.data, tensor_endianess=r.endianess)
w.close()
print(f"{len(new)} tensors written as Q8_0", flush=True)

# read it back: the same metadata, the same tensors in the same order, the same bytes outside the converted ones
o = gguf.GGUFReader(dst)
skip = lambda n: n.startswith("GGUF.")
ka, kb = [n for n in r.fields if not skip(n)], [n for n in o.fields if not skip(n)]
assert sorted(ka) == sorted(kb), "metadata keys differ"
for n in ka:
    assert r.fields[n].contents() == o.fields[n].contents(), f"metadata {n} differs"
assert [t.name for t in r.tensors] == [t.name for t in o.tensors], "tensor order differs"
for a, b in zip(r.tensors, o.tensors):
    assert list(a.shape) == list(b.shape), f"{a.name}: shape"
    if a.name in new:
        assert b.tensor_type == T.Q8_0 and np.array_equal(b.data, new[a.name]), f"{a.name}: Q8_0 bytes"
    else:
        assert a.tensor_type == b.tensor_type and np.array_equal(a.data, b.data), f"{a.name}: bytes differ"
left = [t.name for t in o.tensors if is_target(t)]
assert not left, left
print(f"read back: {len(kb)} metadata entries and {len(o.tensors) - len(new)} other tensors identical", flush=True)
