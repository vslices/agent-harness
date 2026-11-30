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


## 7. Eficiencia de recursos sin comprometer la experiencia (H021)

Especialización del [principio transversal de VSlices](https://github.com/the-alive-lab/vslices/blob/616f0e810768e8febebe8a27caef216257bd0ef6/principles/resource-efficiency.md). Chat y Laboratory deben minimizar recursos en todos sus perfiles, con especial atención a Chat por su uso continuo. Ambas interfaces deben ser modernas, atractivas, accesibles y funcionales también en hardware limitado. No utilizar navegador embebido ni WebView como base de estas interfaces; seleccionar tecnologías nativas mediante evidencia, sin elegir aún un framework.

Low-End y High-End (y opcionalmente Balanced) son perfiles de recursos de la misma experiencia, no productos de calidad desigual. Adaptar renderizado bajo demanda, virtualización, cachés acotadas, frecuencia de actualización, animaciones y complejidad visual sin perder capacidades esenciales, evidencia ni seguridad. Permitir selección explícita y, si se implementa adaptación automática, hacerla transparente y reversible. No modificar condiciones experimentales ni captura de evidencia por cambios de perfil visual.

Objetivos exploratorios, no requisitos de aceptación medidos: Chat 30 MB en reposo / 60 MB habitual; Laboratory 50 / 100 MB; CPU en reposo cercana a cero; arranque 1 / 2 s; pérdida de tokens/s 1 / 2 %. Definir unidades, hardware, cargas y tolerancias antes de medir. Medir memoria total atribuible a procesos y dependencias, CPU, VRAM, latencia, arranque, historial y 100.000 eventos, e impacto en inferencia frente a baseline. Comparar prototipos equivalentes en hardware limitado; Slint, egui, Iced, FLTK y Avalonia son candidatos, no decisiones. No ejecutar benchmarks concurrentemente con campañas activas. No se añade una puerta de UI al MVP headless.
