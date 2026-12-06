# Data register (checked 6 Dec 2026)

| Dataset | What | Size seen | Licence |
|---|---|---|---|
| danielshaps/nchlt_speech_zul | isiZulu read speech with transcripts | train 41,871 / test 2,802 utterances | CC-BY-3.0 |
| nwu-ctext/isizulu_ner_corpus | isiZulu NER sentences (government text) | 10,956 rows | CC-BY-2.5-ZA (card) |
| nwu-ctext/isixhosa_ner_corpus | isiXhosa NER sentences | 6,284 rows | CC-BY-2.5-ZA (card) |
| isaacchung/isizulu-news | isiZulu news headlines (benchmark card) | 752 rows | see card (unclear; not used for training) |
| dsfsi/za-isizulu-siswati-news (4 CSVs) | isiZulu and siSwati news titles | 752 / 563 / 80 / 68 rows | CC-BY-SA-4.0 |
| dsfsi-anv/za-african-next-voices (Swivuriso) | gated multilingual speech | 831 GB | CC-BY-4.0, no TTS / voice cloning / synthesis; not used in any run here |
| google/fleurs (xh_za test) | isiXhosa read speech, eval only | 1,041 test utterances | CC-BY-4.0 |

## Checks
- NCHLT isiZulu speakers: 202 unique in train, 8 in test, overlap 0 (speaker-independent official split). Column list: audio, age, gender, speaker_id, duration, pdp_score, utterance_id, disfluency, text, typos, split.
- NCHLT isiZulu prompts repeat heavily: 20,000 streamed training rows contain only 1,362 unique transcripts. Any split on rows leaks prompts; split on unique text at least.
