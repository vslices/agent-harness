# VSlices Agent Harness

Laboratorio de investigación y desarrollo de un runtime de inteligencia componible, local-first y VSlices-native.

## Propósito

Investigar cuánto podemos ampliar la capacidad efectiva de un modelo de lenguaje mediante composición de agentes, herramientas, estado semántico explícito, continuidad, verificación y administración de recursos, en vez de depender exclusivamente del tamaño del modelo.

El sistema mantiene una inteligencia principal conversacional y permite que esta solicite instancias auxiliares heterogéneas cuando resulte útil. La decisión de delegar pertenece al agente; la autorización y la asignación de recursos pertenecen al runtime. El principal mantiene la responsabilidad por la síntesis final.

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

La investigación exploratoria se inició el 29 de noviembre de 2026. Esta rama incorpora una composición experimental de dos submódulos fijados: runtime y cliente nativo. No implica validación científica de modelos reales ni publicación formal. Las ramas de investigación conservan su propia continuidad. Las decisiones de alcance se distinguen de hipótesis, propuestas y afirmaciones de terceros.

Los documentos son materia prima para continuar la investigación; no constituyen especificaciones normativas de VSlices ni ADRs aprobados. Los resultados de terceros requieren reproducibilidad y validación de versiones antes de orientar compras o elecciones de arquitectura.

## Convención de continuidad

Registrar nuevas investigaciones en `docs/research/YYYY-MM-DD/` con fuentes primarias, versión o fecha, hallazgos, límites y preguntas abiertas. Conservar datos negativos y distinguir resultados reportados de resultados reproducidos. No almacenar credenciales, prompts personales sensibles ni información confidencial de clientes.

## Composición de uso

- `runtime/`: runtime headless fijado a un commit sin submódulos (mismo repositorio, rama de desarrollo independiente).
- `ui/`: fork de IronPrompt, cliente Avalonia NativeAOT fijado.
- `AppHost/`: Aspire opcional para desarrollo y pruebas, no dependencia del cliente publicado.

[Preparación, ejecución y pruebas E2E](docs/development/desktop-composition.md).
