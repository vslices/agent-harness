# Quantization fidelity — greedy pilot

Compare the three Qwen families at five precision levels with temperature zero, top_k=1, seed 42,
same prompt, context and sampling options. 16 small cases, caps 1/2/4/8/16/32/64,
3 exact repetitions per variant, 5040 calls. Repetitions test reproducibility,
not independent samples. No structured decoding (even for JSON tasks), to avoid
masking distribution differences. Model variant blocks minimize weight swapping;
cache/order effects remain. Full = BF16 or FP16, not FP32.

From repository root, with local Ollama cloud disabled and one resident model. Create dedicated local Q8_0/Q6_K/Q5_K_M/Q4_K_M tags from the existing full-precision bases, rather than assuming public tags exist. The helper refuses existing destination tags. Ollama version/architecture support for BF16 requantization is not verified; if it fails, use matching GGUF conversion and llama.cpp quantize, then import explicitly. Do not quantize from already quantized weights.

~~~powershell
pwsh -File laboratory/suites/quantization-fidelity/prepare.ps1
~~~

The default runner requires all selected derived tags and checks reported precision; provenance is not attested by tag names. Existing Q8 tags remain selectable with --source legacy --levels Full Q8.

~~~powershell
python laboratory/suites/quantization-fidelity/run.py --plan
python laboratory/suites/quantization-fidelity/run.py --sizes 2b --levels Full Q8 --cases Q01 Q05 --caps 1 8 --repetitions 2 --output results/quantization-fidelity/smoke
python laboratory/suites/quantization-fidelity/run.py --output results/quantization-fidelity/full-v1
~~~

Outputs: manifest, append-only raw JSONL, pair and self-control summary. Stops on
first provider failure, retains partial coverage; no automatic resume. Character
divergence is NOT token divergence. Ollama eval_count gives counts, not IDs.
Legacy context may be retokenized; raw context is retained if returned, but not
used as verified token IDs. Use the GGUF backend below for actual token analysis.

## Actual token/logit study
Use the exact same source checkpoint and tokenizer per pair, same llama.cpp build,
same CPU settings. Generate each quantization from the unquantized GGUF where possible. Existing
Ollama tags are candidate pairs, not proof of same-checkpoint provenance.
The separate gguf.py runner uses llama-cpp-python and actual token IDs/logits.
It compares greedy trajectories and teacher-forced predictions under an identical
token prefix, using full-precision greedy tokens as reference. It processes one
model at a time and stores per-position full distributions temporarily on disk.
Use gguf.py --full base.gguf --quantized variant.gguf --level Q4 --output results/gguf-q4 (repeat for other levels). Existing --q8 alias remains. See gguf.py --help. Do not compare results across backend builds as if controlled.

No live model inference has been run for this suite. This is an exploratory
benchmark; semantic correctness must be evaluated separately. No scheduler
precision-selection policy is authorized by these measurements alone.
