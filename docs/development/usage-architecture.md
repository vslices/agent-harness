# Arquitectura de uso — Agent Harness

Estado: decisión arquitectónica aprobada por el propietario (H020, 2026-11-29).
Alcance: nuestro sistema experimental de inteligencia componible. No constituye una especificación general de VSlices ni una autorización para implementar ya las interfaces.

## 1. Decisión

Agent Harness y su runtime constituyen un núcleo ejecutable headless, independiente de la presentación. Nuestro sistema tendrá dos superficies de uso independientes, **Agent Harness Chat** y **Agent Harness Laboratory**, sobre el mismo núcleo y sus capacidades. La CLI, los scripts PowerShell y el acceso programático siguen siendo consumidores válidos y suficientes para ejecutar el MVP y sus experimentos sin interfaz gráfica.

```mermaid
flowchart TD
    Chat["Agent Harness Chat (futuro)"] --> Boundary["Fronteras de aplicación / integración"]
    Lab["Agent Harness Laboratory (futuro)"] --> Boundary
    CLI["CLI / PowerShell / consumidores programáticos"] --> Boundary
    Boundary --> Harness["Agent Harness: interacción y composición"]
    Boundary --> Experimental["Servicios de experimentación y análisis"]
    Experimental --> Harness
    Harness --> Runtime["Runtime: autorización, ejecución y recursos"]
    Harness --> TSdantic["TSdantic AI / Pydantic AI: contratos y agentes"]
    Runtime --> Provider["Adaptadores de inferencia local"]
    TSdantic --> Provider
    Harness --> Evidence["Trazas y evidencia local"]
    Experimental --> Evidence
```

El diagrama expresa responsabilidades lógicas, no módulos nuevos obligatorios, topología de despliegue ni una API de red ya existente. Chat y Laboratory son consumidores del mismo núcleo, no dos runtimes ni dos implementaciones de la inteligencia componible.

## 2. Superficies de uso

| Superficie | Finalidad | Responsabilidades de presentación |
| --- | --- | --- |
| Agent Harness Chat | Interacción cotidiana con la inteligencia principal componible | Conversación, configuración de sesión, presentación de respuestas, estado de ejecución y contribuciones según permisos y modo de captura |
| Agent Harness Laboratory | Investigación, ejecución y evaluación de experimentos | Configuración de condiciones, seguimiento de campañas, inspección de trazas y delegaciones, replay, comparaciones, contrafactuales, resultados y procedencia |
| CLI / PowerShell / consumidores programáticos | Ejecución automatizada, reproducible y headless | Invocar capacidades del núcleo, seleccionar opciones explícitas y consumir artefactos y resultados |

Las interfaces pueden compartir componentes de presentación, pero deben poder evolucionar de manera independiente. Laboratory puede inspeccionar evidencia existente offline sin ejecutar inferencia. Chat no necesita cargar ni depender de la interfaz del laboratorio para conversar.

## 3. Responsabilidades que permanecen fuera de las interfaces

- Agent Harness: interacción con el principal, coordinación de agentes y exposición de capacidades; la decisión de delegar sigue perteneciendo al principal y la integración semántica de contribuciones sigue siendo su responsabilidad.
- Runtime: autorización, ejecución, límites, presupuestos, concurrencia, cancelación y políticas de recursos. Una solicitud desde cualquier interfaz atraviesa las mismas fronteras de control.
- TSdantic AI / Pydantic AI: consumo y validación de contratos externos, agentes, herramientas e integración con proveedores; TypeScript sigue siendo la primera fuente de contratos.
- Servicios de experimentación y análisis: planificación experimental, corpus, ejecución reproducible, evaluación, observabilidad, replay, contrafactuales y procedencia. Los resultados no se calculan exclusivamente en la UI ni se alteran para favorecer su presentación.
- Adaptadores y persistencia: acceso a inferencia local y almacenamiento de evidencia conforme a las políticas vigentes. La captura detallada sigue siendo opt-in y no se publica por defecto.

## 4. Fronteras de integración

Los consumidores deben acceder a capacidades mediante fronteras de aplicación explícitas, reutilizando el núcleo. No se duplican la orquestación, los validadores, las políticas de seguridad ni las reglas experimentales en Chat o Laboratory. Los contratos de intercambio pueden evolucionar según necesidad y conservar compatibilidad con los artefactos existentes.

Una futura API HTTP u otro adaptador de transporte podrá exponer estas capacidades a los clientes cuando exista una necesidad real. No se prescribe HTTP, IPC, frontend web/desktop, framework, proceso único, microservicios ni tecnología de presentación; tampoco se afirma que exista una API HTTP propia actualmente. El endpoint Ollama ya utilizado es un proveedor de inferencia, no la API pública de Agent Harness.

## 5. Criterios de conservación

- El núcleo debe seguir siendo ejecutable, verificable y utilizable sin ninguna UI, incluyendo CI, campañas y análisis offline.
- Una interfaz no puede eludir las mismas autorizaciones, límites o contratos aplicados a CLI y consumidores programáticos.
- Cambiar de interfaz no debe exigir duplicar la lógica del agente, del runtime o de los experimentos. Si cambia la configuración o comportamiento experimental, debe registrarse como una condición distinta.
- Las trazas, resultados y metadatos conservan su identidad y procedencia; la representación visual no es la fuente de verdad.
- Se preserva local-first, sin obligar a servicios externos ni introducir publicación automática de evidencia privada.

## 6. Estado y orden de realización

El MVP actual es headless (Python, CLI, PowerShell, JSON/JSONL y servicios de experimentación). Chat y Laboratory son la arquitectura de uso decidida para su evolución, no interfaces implementadas. La definición de sus tecnologías, contratos de transporte y realizaciones de UI se deja para una fase posterior. No se bloquean las investigaciones, no se modifica la campaña standalone activa ni se incorpora una nueva dependencia de presentación. La decisión complementa el alcance de autonomous-execution.md y no añade UI como condición de término de R00–R19.
