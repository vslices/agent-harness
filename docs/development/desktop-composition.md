# Desktop composition — Agent Harness

## Architecture and pins

Composition root is based on the original documentation-only main, not the research/runtime branch. Two real gitlinks:

| Path | Source | Commit |
| --- | --- | --- |
| runtime | https://github.com/vslices/agent-harness | 916585b1d53ecf33c6936a0496b113c185e2015c |
| ui | https://github.com/vslices/IronPrompt | d3c400abb92fb146386693d5d87deb30d495a2a6 |

The runtime currently lives in this repository. Its pinned commit has no .gitmodules, so the self-repository submodule is finite and not a recursive loop. Do not pin runtime to this composition branch. A separate runtime repository can be extracted later if desired. TSdantic AI remains an independently verified exact checkout prepared by the runtime launcher, not a third top-level submodule. No moving branch pins or changes to existing experiments.

Native application = IronPrompt/Avalonia compiled with NativeAOT. No WebView, no ASP.NET service. The persistent Python runtime starts as a child of the client, over its existing private stdio JSONL protocol. It owns inference policy and contracts. Aspire 17.0.0 AppHost is an optional development/testing orchestrator: it runs the real runtime Doctor and starts the published native executable only after successful preflight. The live bridge is owned by the client, not a separate Aspire resource; a second transport or server solely for orchestration would violate our resource-efficiency goal. Dashboard disabled. Ordinary use needs neither Aspire nor its dashboard. Ollama is an externally started local cloud-disabled provider; no downloads or real inference in CI.

## Windows x64

Separate checkout (never switch a running experiment's checkout):

```powershell
git clone --recurse-submodules --branch feat/composed-desktop https://github.com/vslices/agent-harness.git agent-harness-desktop
cd agent-harness-desktop
pwsh -File scripts/Prepare.ps1 -WithAspire
```

Requires Windows x64, .NET 10 SDK with native C++ build tools for publishing, Git, PowerShell 7, uv, local Ollama. Supply exact installed tags after the existing runtime Doctor checks. The published UI runs without the .NET runtime; Python environment and provider remain separate.

```powershell
pwsh -File scripts/Start.ps1 -Principal '<installed principal>' -Research '<installed research>' -Extract '<installed extract>'
# Optional development orchestration:
pwsh -File scripts/Start.ps1 -WithAspire -Principal '<installed principal>' -Research '<installed research>' -Extract '<installed extract>'
```

## E2E

```powershell
pwsh -File scripts/Prepare.ps1 -ForE2E
./artifacts/provider-smoke/ProviderSmoke.exe
uv run --no-project --python 3.12 python tests/run_composition_e2e.py
```

The driver starts only an ephemeral scripted Ollama-compatible loopback provider. Actual Aspire AppHost waits for Doctor, executes the published NativeAOT C# provider over the actual pinned PowerShell/uv/Python runtime, then runs the actual Avalonia window/controls and view-model headlessly (managed test harness only). Assertions: delegation and token summary, two-turn native continuation, bound input and visible execution summary, persisted transcript, reopen and explicit visible-projection continuity. Exact provider call sequence is checked. A second AppHost run with cloud enabled must fail preflight and launch no model calls. Resource exit codes are authoritative; failures or timeouts are not success. No actual model inference or physical window/OS accessibility/GPU rendering test is asserted. No performance measurements. The runtime and UI native-build checks are separate from the headless presentation test. CI only publishes a short-lived artifact after success; no formal distribution or merge.

Upstream IronPrompt Apache-2.0 attribution retained. H020/H021 remain applicable. NativeAOT mandatory for production C# client. AppHost/test tools may use managed .NET and are not shipped as required client dependencies.

Preparation fetches only the exact SDK commit when the dependency is absent, avoiding the large full repository history. Existing checkouts are verified, never reset or switched automatically.
