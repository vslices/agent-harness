# Bootstrap de ejecución autónoma — TSdantic AI y Agent Harness

Fecha: 29 de noviembre de 2026.
Estado: planificación acordada; la implementación y sus verificaciones están pendientes.
Modalidad: ejecución autónoma mediante turnos largos de LLM, reanudables con «continúa».

## 1. Finalidad

Construir una primera realización funcional de inteligencia componible, local-first y dirigida por contratos. Una inteligencia principal mantiene la conversación y decide cuándo delegar trabajo a agentes heterogéneos; el runtime administra autorización, presupuesto y recursos. El principal conserva la responsabilidad de evaluar e integrar los resultados.

Configuración experimental: principal 7–9B, auxiliar 4B y operativo 0,8–1B. Los modelos son intercambiables. La evolución hacia 30–35B MoE + 12B + 4B queda fuera del alcance inicial.

El objetivo es maximizar capacidad efectiva mediante composición, no maximizar parámetros. La primera realización debe permitir investigar empíricamente esa hipótesis.

## 2. Repositorios y decisiones de partida

- https://github.com/vslices/tsdantic-ai: fork público de Pydantic AI. Mantener el runtime Python existente y extenderlo para consumir contratos originados en TypeScript. Conservar comportamiento upstream y atribución MIT; revisar licencias de dependencias.
- https://github.com/vslices/agent-harness: servicio experimental, delegación heterogénea, configuración de modelos, trazas y evaluación. Contiene la investigación previa en docs/research/2026-11-29/.

TypeScript es la primera fuente de verdad de contratos. El núcleo debe consumir una representación independiente del lenguaje, para permitir posteriormente VSlices Lang. No convertir obligatoriamente los contratos en código fuente Python ni reescribir Pydantic AI en TypeScript. Typia es candidato, no dependencia definitivamente seleccionada. Elegir el mecanismo de lowering según evidencia de R00.

No exigir VSlices/C# en el MVP. No construir una IR universal: conservar solo la frontera necesaria para la futura evolución.

### Arquitectura de uso (decisión posterior aprobada H020)

El núcleo Agent Harness/runtime permanece headless, independiente de la presentación. Nuestro sistema contempla dos interfaces futuras e independientes sobre el mismo núcleo: Agent Harness Chat, para interacción conversacional, y Agent Harness Laboratory, para investigación y análisis experimental. CLI, PowerShell y consumidores programáticos mantienen acceso al núcleo sin depender de esas interfaces. La autorización, los presupuestos, la validación, la orquestación y la evidencia permanecen fuera de la presentación. Una eventual API propia es un adaptador de integración, no un requisito del MVP. Véase [arquitectura de uso](usage-architecture.md). No se amplían las condiciones de término ni se interrumpen las investigaciones para construir UI.

## 3. Realizaciones de corto plazo

Los plazos son unidades de trabajo de LLM, no sprints humanos. Una realización puede ocupar varios turnos o varias realizaciones pueden completarse en uno. No detenerse artificialmente entre ellas.

### R00 — Reconocimiento y bootstrap
Repositorio: tsdantic-ai.

- Inspeccionar código real de upstream, contratos, herramientas, esquemas, resultados y puntos de extensión.
- Identificar infraestructura de pruebas, CI, restricciones de dependencias y licencia.
- Seleccionar la intervención mínima y registrar decisiones, riesgos y estado inicial.

**Término:** plan fundamentado en archivos y APIs reales, con camino de implementación y verificación.

### R01 — Contratos independientes del lenguaje
Repositorio: tsdantic-ai.

Crear o reutilizar una representación de contratos que admita fuentes externas y mantenga compatibilidad con contratos Python existentes. Separar esquema, validación y metadatos cuando sea necesario; no confundir esquema de proveedor con validador completo.

**Término:** Pydantic AI consume y valida al menos un contrato externo; pruebas automatizadas cubren entradas válidas e inválidas y comportamiento upstream relevante.

### R02 — TypeScript como fuente
Repositorio: tsdantic-ai.

Implementar lowering desde definiciones TypeScript usando Typia u otra alternativa justificada. Alcance inicial: primitivos, objetos, propiedades opcionales, arrays, uniones, literales, anidación, referencias y restricciones representables. Documentar semánticas no soportadas; no degradarlas silenciosamente. Verificar compatibilidad de esquemas con proveedores.

**Término:** un tipo TypeScript funciona como contrato de entrada o salida de un agente Python sin duplicar manualmente su definición; existen pruebas de generación y validación.

### R03 — Agentes dirigidos por contratos
Repositorio: tsdantic-ai.

Permitir composición de agentes mediante entradas y salidas externas. Ejemplo conceptual: ResearchRequest { question: string } y ResearchResult { findings: string[]; unresolved: string[] }. Conservar significado y validar en las fronteras. Reutilizar capacidades nativas de Pydantic AI antes de añadir nuevas abstracciones.

**Término:** dos agentes intercambian datos regidos por contratos TypeScript y rechazan resultados incompatibles mediante pruebas reproducibles.

### R04 — Delegación heterogénea
Repositorio: agent-harness.

El principal consulta capacidades, selecciona subordinados, solicita ejecuciones, recupera resultados y sintetiza. El runtime controla permisos, presupuesto, profundidad, concurrencia y cancelación. Diferenciar agente, instancia de ejecución y pesos del modelo; proteger disponibilidad del principal. La decisión de delegar corresponde al modelo, no exclusivamente a un flujo fijo.

**Término:** un principal puede elegir dinámicamente entre subordinados de capacidades diferentes; pruebas con modelos simulados demuestran selección, validación, límites, cancelación y rechazo de operaciones no autorizadas.

### R05 — Servicio experimental
Repositorio: agent-harness.

Integrar inferencia local (Ollama o endpoint compatible según evidencia), interfaz conversacional mínima, modelos configurables, trazas y ejecución reproducible. Deshabilitar fallback cloud no autorizado. Perfil inicial 7–9B + 4B + 0,8–1B; no asumir que los modelos caben simultáneamente en VRAM.

**Término:** servicio ejecutable que conversa, delega e integra contribuciones. CI verifica comportamiento con modelos simulados sin GPU ni servicios pagados. La prueba real de inferencia debe quedar distinguida de la simulación y documentada si depende de hardware no disponible.

### R06 — Laboratorio de evaluación
Repositorio: agent-harness.

Grupos:
- A: principal solo.
- B: principal con herramientas.
- C: principal con herramientas y autorrevisión.
- D: delegación homogénea.
- E: principal + 4B.
- F: principal + 4B + 0,8B.

Mantener tareas, versiones, cuantización y presupuestos comparables cuando sea posible. Medir calidad, tiempo hasta solución, tokens por modelo, memoria, errores, delegaciones, validaciones y costo total. Usar corpus públicos/sintéticos, tests deterministas y revisión humana donde corresponda. Conservar resultados negativos. No equiparar pruebas simuladas con evidencia de capacidad cognitiva real.

**Término:** mecanismo reproducible para comparar configuraciones, con instrucciones, datos, rúbrica, métricas y registro de resultados.

## 4. Ciclo operativo autónomo

1. Recuperar continuidad desde GitHub y verificar estado real de ramas, PRs, commits y CI.
2. Seleccionar la siguiente acción del objetivo activo.
3. Inspeccionar fuentes y dependencias antes de introducir cambios.
4. Implementar la unidad mínima coherente y sus pruebas.
5. Ejecutar verificaciones disponibles, inspeccionar CI y corregir fallos.
6. Registrar evidencia, decisiones, limitaciones y cambios mediante commits y PRs.
7. Si la condición de término está satisfecha, avanzar inmediatamente a la siguiente realización.
8. Si existe un bloqueo, intentar resolverlo o avanzar en trabajo independiente sin inventar resultados.
9. Si finaliza el turno, conservar un checkpoint accionable para que «continúa» reanude sin reconstruir la conversación.

No declarar terminado un objetivo solamente porque se escribió código. Distinguir verificación local, CI ejecutado, CI pendiente y pruebas no realizadas. No afirmar que una ejecución ocurrió sin evidencia.

La ejecución solo sucede durante turnos activos; no hay garantía de duración ni trabajo en segundo plano entre mensajes. Al recibir «continúa», recuperar el checkpoint y proceder sin pedir confirmaciones redundantes.

## 5. Continuidad persistente

Mantener en cada repositorio, según necesidad:

- docs/development/roadmap.md: realizaciones y dependencias.
- docs/development/execution-state.md: checkpoint operativo.
- docs/development/decisions.md: decisiones y fundamentos.
- docs/development/blockers.md: bloqueos, intentos y alternativas.
- docs/development/realizations/: evidencia de cada realización.

Evitar duplicar información innecesariamente. Este bootstrap es la referencia inicial del camino crítico.

El checkpoint debe contener objetivo activo, rama, último commit relevante, PR, trabajo realizado, pruebas ejecutadas y resultado, estado de CI, bloqueos, decisiones pendientes y próxima acción concreta. Actualizarlo al completar unidades significativas y antes de terminar el turno cuando sea posible.

## 6. Política de autonomía

El agente de desarrollo decide detalles de implementación, selección técnica de dependencias, correcciones, refactorizaciones necesarias, pruebas, investigación, commits, PRs, seguimiento de CI y documentación. Puede revisar hipótesis incorrectas y registrar el fundamento.

El usuario conserva las decisiones sobre cambios fundamentales de finalidad y contratación de hardware o servicios pagados. No contratar servicios, publicar secretos, exponer datos privados ni alterar configuraciones sensibles sin autorización. Ambos repositorios son públicos: usar únicamente ejemplos públicos o sintéticos y trazas sanitizadas. No incluir datos de clientes ni conversaciones personales.

Trabajar en ramas y PRs; preservar upstream y documentación existente. No interpretar autorización para desarrollar como autorización para realizar cambios destructivos o gastos. Aprovechar CI estándar público para pruebas legítimas del software, sujeto a límites y políticas de GitHub; no usarlo como sustituto de infraestructura permanente de inferencia.

## 7. Fuera del alcance inicial

- Reescribir Pydantic AI.
- Implementar VSlices Lang o exigir VSlices/C#.
- Diseñar una IR semántica universal.
- Replicar funcionalidades upstream existentes.
- Implementar motores de inferencia propios.
- Soportar todos los proveedores.
- Interfaz gráfica sofisticada.
- Optimización prematura de hardware.
- Memoria autobiográfica e interpretabilidad profunda.

## 8. Definición global de éxito

- [ ] Contratos TypeScript consumidos por Pydantic AI.
- [ ] Validación efectiva en runtime.
- [ ] Composición entre agentes heterogéneos.
- [ ] Delegación decidida por el principal.
- [ ] Administración de presupuestos y recursos.
- [ ] Servicio compatible con inferencia local.
- [ ] Pruebas automatizadas mediante CI.
- [ ] Experimentos reproducibles.
- [ ] Documentación y continuidad suficientes.

Estado inicial: ninguna condición ha sido verificada todavía. R00 puede ajustar la implementación y el camino crítico con evidencia sin abandonar la finalidad.

## 9. Instrucción de arranque y reanudación

Al comenzar la ejecución, iniciar R00 en tsdantic-ai. Al terminar una realización, continuar con la siguiente sin solicitar autorización adicional para decisiones comprendidas en la política de autonomía. Si el usuario dice «continúa», consultar el estado persistido y retomar la siguiente acción pendiente. Si no existe checkpoint, reconstruirlo a partir del estado real de ambos repositorios y este bootstrap.

La prioridad es entregar el MVP funcional y verificable con el menor trabajo redundante posible, aprovechando las capacidades existentes de Pydantic AI. La ventana de trabajo deseada es el 29–30 de noviembre de 2026; no constituye una garantía de ejecución ni de finalización.


### Eficiencia de recursos (H021)

Aplicar el [principio transversal de VSlices](https://github.com/the-alive-lab/vslices/blob/616f0e810768e8febebe8a27caef216257bd0ef6/principles/resource-efficiency.md) al núcleo y a ambas interfaces futuras. Priorizar hardware limitado, minimizar recursos en todos los perfiles y preservar calidad de interacción y capacidades esenciales. Las interfaces no se basarán en navegador embebido ni WebView. Los perfiles de presentación no alteran la evidencia ni las condiciones experimentales. Véase [arquitectura de uso](usage-architecture.md#7-eficiencia-de-recursos-sin-comprometer-la-experiencia-h021). No se selecciona tecnología ni se amplía el MVP.
