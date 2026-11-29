# Landscape de harnesses y protocolos

Fecha: 2026-11-29. Inventario de referencias surgidas en la conversación. Las funcionalidades y cifras anotadas son reportes previos pendientes de comprobación contra commits/versiones exactos; no son resultados reproducidos ni garantía de que cada enlace siga disponible.

| Proyecto | Referencia primaria | Interés / límites |
|---|---|---|
| Delegent | https://github.com/castorini/delegent ; https://arxiv.org/abs/2611.33098 | Delegación de trabajo auxiliar; investigar dependencia de Claude Code/API y vLLM, adaptación local |
| Hermes Agent | https://github.com/NousResearch/hermes-agent ; https://hermes-agent.nousresearch.com/ | Aplicación lista para probar memoria, delegación, permisos, contextos independientes |
| Advanced Delegation | https://github.com/NousResearch/hermes-official-plugins/tree/main/advanced-delegation | Rutas por modelo/perfil, verificar disponibilidad y licencias |
| Pydantic AI | https://github.com/pydantic/pydantic-ai ; https://pydantic.dev/docs/ai/guides/multi-agent-applications/ | Contratos tipados, agentes como tools, límites de uso; laboratorio controlado |
| Microsoft Agent Framework | https://github.com/microsoft/agent-framework ; https://learn.microsoft.com/agent-framework/concepts/harness | .NET, IChatClient, composición de capacidades, persistencia, contexto, delegación; comprobar APIs y estado experimental |
| Deep Agents | https://github.com/langchain-ai/deepagents | Subagentes, filesystem, compactación, memoria |
| smolagents | https://github.com/huggingface/smolagents | Framework pequeño, managed agents, ejecución de código aislada |
| OpenCode | https://github.com/anomalyco/opencode ; https://opencode.ai/docs/agents/ | Agentes por modelo/permisos, SDK, MCP, plugins y custom tools; adaptador de desarrollo |
| Goose | https://github.com/block/goose | MCP, extensibilidad, inferencia local |
| Minions | https://github.com/HazyResearch/minions ; https://hazyresearch.stanford.edu/blog/2025-02-24-minions | Protocolos local/cloud, descomposición, procesamiento de contexto en el pequeño |
| OpenJarvis | https://github.com/open-jarvis/OpenJarvis ; https://openjarvis.stanford.edu/ | Inteligencia, engine, agentes, tools/memory y learning; plataforma de investigación local |
| AREX | https://arxiv.org/abs/2607.21461 | Investigación con modelos especializados y estado de evidencia/restricciones |
| llama.cpp | https://github.com/ggml-org/llama.cpp | Router, residencia, inferencia híbrida, sesiones; comprobar opciones de versión |
| Ollama | https://github.com/ollama/ollama | Carga y concurrencia local; comprobar políticas de residencia |

## Evidencia reportada en conversación (pendiente de reproducir)
Delegent: DeepSWE, costo del principal USD 2.11 → 0.70, duración mediana 25 → 38 min; reducción ~66.8% costo por tarea, incremento 52% duración. Cociente ilustrativo costo/duración 0.0844 → 0.0184 USD/min (~78.2% menor), no tasa medida ni costo total. Auxiliares 27B y 2B reportados con 5/30 y 0/30 resoluciones individuales, respectivamente; reducción de costo principal 67% y 66%. Verificar protocolo, tamaño de muestra, métricas, calidad y denominadores directamente en paper. La latencia adicional puede ser aceptable; localmente importa el cómputo total y competencia por recursos.
Minions: conversación anotó 87% y 97.9% rendimiento relativo a baseline remoto, 30.4x y 5.7x reducción de costo remoto; verificar agregación y condiciones. Modelos <3B reportados como limitados en aquel protocolo: no generalizar a todas las tareas ni generaciones.
AREX: estudiar ciclos investigación/verificación, estado compacto, variantes 4B y MoE citadas; comprobar publicación y pesos.

## Orden de experimentación
1. Hermes para comprobar delegación heterogénea rápidamente, con herramientas mínimas.
2. Pydantic AI para controlar contratos y experimentos.
3. Microsoft AF para evaluar integración VSlices-native.
4. Delegent, Minions, OpenJarvis y AREX como referencias científicas/protocolos.
5. OpenCode como ejecutor especializado; Deep Agents y smolagents como alternativas.
No decidir licencia, dependencia, adopción ni compatibilidad sin revisar LICENSE, versiones y ejecutar pruebas. Registrar evidencia negativa.
