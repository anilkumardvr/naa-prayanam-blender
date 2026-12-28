#!/usr/bin/env bash
# Encrypt or decrypt a folder. Artifacts of a public repository can be downloaded by anyone, so private frames
# leave the runner only as ciphertext. The key comes from NP_ARTIFACT_KEY and is never printed or passed as an argument.
set -euo pipefail
: "${NP_ARTIFACT_KEY:?NP_ARTIFACT_KEY is not set}"
[ "${#NP_ARTIFACT_KEY}" -ge 32 ] || { echo "NP_ARTIFACT_KEY must have at least 32 characters" >&2; exit 1; }
mac() { python3 -c 'import hashlib,hmac,os,sys
k=hashlib.sha256(b"mac"+os.environ["NP_ARTIFACT_KEY"].encode()).digest();h=hmac.new(k,digestmod="sha256")
f=open(sys.argv[1],"rb")
while b:=f.read(1<<20): h.update(b)
print(h.hexdigest())' "$1"; }
case "${1:-}" in
  seal)   tar -C "$2" -cf - . | openssl enc -aes-256-ctr -pbkdf2 -iter 200000 -salt -pass env:NP_ARTIFACT_KEY -out "$3"; mac "$3" > "$3.mac" ;;
  unseal) [ "$(mac "$2")" = "$(cat "$2.mac")" ] || { echo "sealed file was altered or the key is wrong" >&2; exit 1; }
          mkdir -p "$3"; openssl enc -d -aes-256-ctr -pbkdf2 -iter 200000 -pass env:NP_ARTIFACT_KEY -in "$2" | tar -C "$3" -xf - ;;
  *) echo "usage: seal.sh seal <folder> <file> | unseal <file> <folder>" >&2; exit 2 ;;
esac
