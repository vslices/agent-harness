# VSlices Agent Harness

Laboratorio de investigación y desarrollo de un runtime de inteligencia componible, local-first y VSlices-native.

## Propósito

Investigar cuánto podemos ampliar la capacidad efectiva de un modelo de lenguaje mediante composición de agentes, herramientas, estado semántico explícito, continuidad, verificación y administración de recursos, en vez de depender exclusivamente del tamaño del modelo.

El sistema mantiene una inteligencia principal conversacional y permite que esta solicite instancias auxiliares heterogéneas cuando resulte útil. La decisión de delegar pertenece al agente; la autorización y la asignación de recursos pertenecen al runtime. El principal mantiene la responsabilidad por la síntesis final.

## Arquitectura de uso

El núcleo de Agent Harness y su runtime es headless. La arquitectura aprobada para nuestro uso contempla dos interfaces independientes sobre ese mismo núcleo: **Agent Harness Chat**, para interacción conversacional, y **Agent Harness Laboratory**, para investigación y análisis experimental. CLI, PowerShell y ejecución programática siguen siendo consumidores de primera clase. Las interfaces gráficas y una eventual API propia son futuras realizaciones, no dependencias del MVP ni requisitos para comenzar la investigación.

[Arquitectura de uso aprobada (H020)](docs/development/usage-architecture.md)

## Punto de partida

- Experimento reducido: principal 7–9B, auxiliar 4B y operativo 0.8–1B.
- Objetivo posterior: principal 30–35B MoE, auxiliares 12B y 4B; capacidad de escalar bajo demanda.
- Infraestructura inicial: inferencia local o arrendada de bajo costo; objetivo de adquisición de 64 GB RAM, con expansión progresiva.
- Preferencia por componentes abiertos y reproducibles, sin dependencia obligatoria de servicios comerciales.
- Desarrollo nativo en VSlices/.NET; otros harnesses como referencias, sujetos experimentales o adaptadores, no como fundamento conceptual obligatorio.

## Documentación de investigación

- [Continuidad, hipótesis y arquitectura propuesta](docs/research/2026-11-29/architecture.md)
- [Harnesses abiertos, papers y protocolos](docs/research/2026-11-29/harness-landscape.md)
- [Protocolo experimental y evaluación](docs/research/2026-11-29/experiment-protocol.md)
- [Infraestructura, seguridad y adquisición](docs/research/2026-11-29/infrastructure.md)
- [Interpretabilidad y sorpresa funcional](docs/research/2026-11-29/interpretability.md)

## Estado

Investigación exploratoria iniciada el 29 de noviembre de 2026. El MVP en Python, sobre un checkout fijado de TSdantic AI, incluye scheduler, contratos, integración de agentes, CLI local y laboratorio A–F. Las pruebas independientes y de integración nativa determinista han pasado CI; la inferencia con modelos reales sigue pendiente. Las decisiones de alcance se distinguen de hipótesis, propuestas y afirmaciones de terceros.

Los documentos de investigación son materia prima exploratoria; no constituyen especificaciones normativas de VSlices ni ADRs aprobados. Las decisiones aprobadas de Agent Harness se registran separadamente en [decisions.md](docs/development/decisions.md). Los resultados de terceros requieren reproducibilidad y validación de versiones antes de orientar compras o elecciones de arquitectura.

## MVP experimental

- [Ejecución local, configuración y seguridad](docs/development/local-run.md)
- [Laboratorio A–F, corpus, reanudación e informes](experiments/README.md)
- [Protocolo de ablaciones controladas](docs/research/2026-11-29/controlled-ablations.md)
- [Checkpoint operativo](docs/development/execution-state.md)
- [Roadmap y condiciones de término](docs/development/roadmap.md)

## Convención de continuidad

Registrar nuevas investigaciones en `docs/research/YYYY-MM-DD/` con fuentes primarias, versión o fecha, hallazgos, límites y preguntas abiertas. Conservar datos negativos y distinguir resultados reportados de resultados reproducidos. No almacenar credenciales, prompts personales sensibles ni información confidencial de clientes.

- [Observabilidad conductual, captura local, replay e informes](docs/development/behavioral-observation.md)


## Eficiencia de recursos

Agent Harness adopta [Resource Efficiency Without Experiential Compromise](https://github.com/the-alive-lab/vslices/blob/616f0e810768e8febebe8a27caef216257bd0ef6/principles/resource-efficiency.md) como principio de VSlices. H021 especializa su aplicación en Chat y Laboratory: interfaces nativas, modernas y eficientes en hardware limitado, con perfiles de recursos y presupuestos evaluados empíricamente. Véase [arquitectura de uso](docs/development/usage-architecture.md).
