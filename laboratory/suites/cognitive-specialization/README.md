# Cognitive Specialization Laboratory

Tracks [issue #4](https://github.com/vslices/agent-harness/issues/4).
M0 calibration observed in conversation; raw evidence archival and environment recreation pending.
M1 CS01 is a diagnostic benchmark, not a weight intervention.

## Run in an existing Colab session

Upload or clone this directory into Colab. From the notebook, run:

```python
import sys
sys.path.insert(0, "/content/agent-harness/laboratory/suites/cognitive-specialization")
from cs01 import run
run(model, tokenizer, output_dir="/content/cs01-discovery", split="discovery")
```

The existing model must be Qwen3-0.6B revision c1899de289a04d12100db370d81485cdf75e47ca,
FP32, eval mode, with no active intervention hooks. The runner records observed
configuration and checks model/tokenizer revision where exposed. It refuses existing output directories.
No pip upgrade or model reload required. Run discovery first; development and held-out
are separate explicit invocations. Held-out is committed and thus not a secret test:
do not inspect or run it during intervention selection.

## Design

128 cases: 8 domain families, 4 template pairs per domain, 2 classes and 2 label orders.
Split by domain and template group (4/2/2 domains); each case uses exactly one class.
Pairs share vocabulary where practical. Each natural label is evaluated via conditional
sequence log probability (including end-of-turn), and a separate unconstrained greedy
generation with strict exact-label parsing. Scores are not normalized probabilities
over all possible outputs. No grammar constraint; invalid answers are retained.
Order variants are paired, not independent observations.

Discovery captures the last prompt position hidden state for every layer (including
embedding and final normalized state; indices are not necessarily module outputs).
These are diagnostic features, not automatically steering vectors.
No fitting, layer selection or intervention is performed here.

## M0

CPU BF16 and CPU/GPU FP32 scalar sensitivity calibration was reported for one prompt.
Use FP32 for initial mechanistic experiments, with TF32 disabled. A device change
is not proof of general equivalence. Original weights remain untouched.
Historical GPU environment: Tesla T4, 15360 MiB, driver 580.82.07, CUDA 13.0;
torch 2.14.1+cu130, transformers 5.24.1, hub 1.33.0, accelerate 1.16.0,
safetensors 0.8.0. Hardware snapshot recorded historical ECC errors (306 aggregate
uncorrectable DRAM, 8 retired double-bit pages) but zero volatile DRAM errors.
No raw hardware identifiers are required in the repository.

## Scientific limits

Synthetic benchmark; not a claim of general cognitive discrimination.
Do not tune on held-out. Report both per-class accuracy and label-order consistency.
Validate identities, checkpoint provenance, hooks and capture semantics before causal experiments.
No live CS01 inference validated at publication.
