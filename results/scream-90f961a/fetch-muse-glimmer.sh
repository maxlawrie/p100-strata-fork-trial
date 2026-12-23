#!/bin/bash
# fetch-muse-glimmer.sh : Meta's Muse Glimmer 1.5 30B INT4 (Q4_K, 15.7 GB) and its DFlash 2 drafter (1.9 GB) into
# /srv/models/muse-glimmer-1.5, at a pinned revision, checked against the repository's hashes. For the 22 Dec 2026 trial.
U=https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/resolve/916bf4e6737f6e99751310a7d4c569f21da516aa
D=/srv/models/muse-glimmer-1.5; cd $D || exit 1
declare -A SHA=([Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf]=ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91 [dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf]=f60ab6dee1087d830cea161e8b9aa0190fe4e1dd857a78caa892aa2664f461d2 )
for f in "${!SHA[@]}"; do
  [ -f $f ] && continue
  for try in 1 2 3 4 5; do curl -sS -L -C - --retry 5 -o $f.part $U/$f && break; sleep 20; done
  if [ "$(sha256sum $f.part | cut -d' ' -f1)" = "${SHA[$f]}" ]; then mv $f.part $f; echo "$(date +%T) OK $f"; else echo "$(date +%T) BAD-HASH $f"; fi
done
echo FETCH-DONE
