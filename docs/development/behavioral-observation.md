# Behavioral observation and replay

Operational is default. Behavioral captures normalized model messages, decisions, tool payloads and feedback, omitting thinking content and opaque metadata. Full adds provider-exposed thinking and native normalized message fields, not raw HTTP requests/headers or hidden computation. Use only synthetic/public tasks and a private local directory; detailed traces may contain sensitive information. Never commit real user/customer traces. No new prompts request explanations. Capture adds overhead; compare identical capture modes. Files are exclusive, incrementally flushed and bounded; a hard kill can leave incomplete evidence. Runtime acceptance is distinct from model selection and native worker completion.

## Windows PowerShell

```powershell
pwsh -File scripts/harness.ps1 -Action Chat -Principal 'qwen3.5:2b-q8_0' -Research 'qwen3.5:0.8b-q8_0' -Extract 'qwen3:0.6b-q8_0' -Capture full -Prompt 'Extract requirements from: A campaign must have a unique name.' -Trace results/chat.jsonl
```

Use exact installed tags from Doctor. Chat prints the detailed trace path; the optional operational trace links by filename, SHA-256 and trace ID. In experiments use -Capture behavioral or full, with sidecars in <results-filename>.behavior/. Capture mode is bound into the immutable plan; resume with the same mode. Detailed captures may be orphaned if interruption happens before the result is written. Preserve them separately; don't silently join or delete.

```powershell
pwsh -File scripts/harness.ps1 -Action Replay -BehaviorTrace '<printed-trace-path>'
pwsh -File scripts/harness.ps1 -Action Replay -BehaviorTrace '<printed-trace-path>' -ShowContent
pwsh -File scripts/harness.ps1 -Action Replay -BehaviorTrace '<printed-trace-path>' -Sequence 5
pwsh -File scripts/harness.ps1 -Action BehaviorReport -Manifest '<printed-manifest>' -Results results/smoke.jsonl -Corpus experiments/corpus.json -ReportJson results/behavior-report.json
```

Replay supports -TraceHash and -ReportJson. Inspecting a sequence reveals the normalized event, not an instruction to execute it. Summaries are descriptive, with no raw content by default. BehaviorReport validates each referenced trace and counts trace coverage separately from experiment coverage; it does not aggregate incomplete or corrupt evidence. Reported thinking is provider-exposed text, not reliable access to latent reasoning. Tool acceptance does not prove that the principal used the contribution or that it was correct. See controlled-ablations.md for experimental discipline.
