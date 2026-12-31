#!/bin/bash
# fetch-nano.sh : Mistral 5 Nano preview (NemoChonk 95B-A7B, MXFP4, 53.4 GB) into /srv/models/mistral5-nano on the rig, at a
# pinned revision, checked against the repository's hash. For the 24 Dec 2026 trial.
U=https://huggingface.co/ggml-org/NemoChonk-Nano-95B-A7B-Preview-GGUF/resolve/f3fb9c7ea5b4f026692ac12c81666e7692a6ed2b
D=/srv/models/mistral5-nano; mkdir -p $D && cd $D || exit 1
f=NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf; H=ddd9c24d20d8d7b0d7c0a0f20a57f547eb09296ad45817645e0c3a2baa1d6347
[ -f $f ] && { echo "already here"; echo FETCH-DONE; exit 0; }
for try in 1 2 3 4 5; do curl -sS -f -L -C - --retry 5 -o $f.part $U/$f && break; sleep 20; done
if [ "$(sha256sum $f.part | cut -d' ' -f1)" = $H ]; then mv $f.part $f; echo "$(date +%T) OK $f"; else echo "$(date +%T) BAD-HASH $f"; fi
echo FETCH-DONE
