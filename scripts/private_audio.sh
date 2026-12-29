#!/usr/bin/env bash
# private_audio.sh pack|unpack <audio_cache> <file.enc>
# Recordings of a real person's cloned voice (audio_cache/private) and its voice ID are only ever stored encrypted.
# The key is derived from the ElevenLabs key, which is a repository secret. If that key is replaced, the recordings must be made again.
set -euo pipefail
export PASS; PASS=$(printf 'naa-prayanam:%s' "${ELEVENLABS_API_KEY:?}" | sha256sum | cut -d' ' -f1)
case $1 in
  pack) [ -d "$2/private" ] || exit 0
    tar -C "$2" --exclude='*.wav' -czf - private | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:PASS -out "$3" ;;
  unpack) [ -f "$3" ] || exit 0
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:PASS -in "$3" | tar -C "$2" -xzf - ;;
esac
