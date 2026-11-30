# Continuidad y arquitectura exploratoria

Fecha: 2026-11-29. Estado: hipótesis de diseño, no especificación aprobada.

## Relación con la arquitectura de uso aprobada

Este documento conserva su carácter exploratorio original. La decisión posterior H020 establece explícitamente el núcleo headless y dos interfaces independientes (Chat y Laboratory) como arquitectura de uso de nuestro sistema. Véase [arquitectura de uso](../../development/usage-architecture.md) para las responsabilidades y límites aprobados.

## Motivación
Separar curiosidad y trabajo de cuotas externas; optimizar capacidad efectiva del sistema, no parámetros ni tokens/s aisladamente. La infraestructura debe evolucionar según evidencia. El experimento inicial es 7–9B + 4B + 0.8–1B; el objetivo posterior es 30–35B MoE + 12B + 4B. El principal permanece disponible para conversar y decide si delegar; no es un router que reemplaza la identidad conversacional.

## Capas
- Harness: intención, planificación, selección de capacidades, síntesis, evaluación.
- Scheduler: permisos, presupuestos de tiempo/tokens/memoria, prioridad foreground/delegated/background, concurrencia, cancelación, límite de profundidad, protección de residencia del principal.
- Runtime: carga/descarga, contextos, batching, métricas y adaptadores llama.cpp/Ollama.
- Estado semántico: evidencia, restricciones, claims, inferencias, procedencia, versiones y proyecciones relevantes; no confundir validación estructural con verdad.

Separar modelo (pesos), instancia de ejecución (backend) y agente (estado, contexto, permisos). Varios agentes pueden compartir pesos, pero no necesariamente KV cache ni capacidad de cómputo. Separar el derecho a proponer una transformación del derecho a aplicarla.

## Contratos exploratorios
```csharp
public record SemanticContribution(
    AgentId Origin,
    SemanticStateId BaseState,
    Evidence[] Evidence,
    Claim[] Claims,
    Constraint[] Constraints,
    SemanticDelta[] ProposedChanges);
```
Pseudocódigo, no API existente. Validar referencias, precondiciones, permisos, invariantes y conflictos de versión; conservar linaje y evitar pérdida silenciosa de restricciones. Una proyección no sustituye la fuente original. Conservar texto/evidencia cuando una representación estructurada no pueda preservar matices.

Operaciones iniciales: GetAvailableCapabilities, SpawnAgent, GetAgentState, AwaitAgentResult, TerminateAgent. El agente decide finalidad; el runtime autoriza. No delegar operaciones deterministas a LLM cuando software convencional basta. Evitar que un subordinado amplíe sus permisos. El principal debe poder contrastar evidencia y rechazar resultados.

## VSlices-native
.NET/C# y capacidades del dominio independientes de frameworks. Explorar integración con continuidad, IR .vsir, lowering, conservación semántica, ports/adapters. Microsoft Agent Framework, Hermes y OpenCode pueden ser realizaciones/adaptadores; no se adopta su modelo conceptual como obligación. OpenCode puede ser agente especializado invocable por VSlices, o consumidor de herramientas VSlices vía MCP. Los nombres Cognitive Space y Execution Space son provisionales.

## Preguntas
¿Puede un 9B dirigir modelos menores? ¿Qué operaciones puede externalizar sin perder significado? ¿Cuándo un especializado menor supera al principal? ¿Qué aporta un contrato semántico respecto a texto libre? ¿Cuánto tiempo/cómputo añade la coordinación? ¿Cómo limitar delegaciones recursivas, aislar estados y preservar capacidad conversacional? ¿Cuándo conviene escalar a otro modelo? Autoridad de coordinación no implica superioridad universal.
