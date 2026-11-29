# Sorpresa funcional e interpretabilidad

Pregunta: ¿puede una expresión de sorpresa emerger sin que el usuario la sugiera ni aparezca en las fuentes, a partir de discrepancias entre expectativa y evidencia? ¿Convergen la activación directa por lenguaje emocional y la indirecta por situación en estados latentes funcionalmente relacionados?

Distinguir conducta lingüística, correlación representacional, intervención causal y experiencia subjetiva. No podemos inferir activaciones particulares de un sistema cerrado a partir de su texto; no afirmar conciencia ni experiencia subjetiva. En modelos abiertos podemos medir activaciones.

Referencias candidatas:
- https://www.anthropic.com/research/emotion-concepts-function — conceptos emocionales y efectos de intervención; comprobar detalles y alcance.
- https://arxiv.org/abs/2601.01828 — Emergent Introspective Awareness in Large Language Models; verificar versión y condiciones.
- Investigar métodos de activation patching, steering, probing y controles de confusión lexical.

## Diseño inicial
Mantener resultado numérico 45 tok/s; variar expectativa 5, 45, 80; añadir condiciones con instrucciones emocionales explícitas, paráfrasis neutrales, distractores y otras emociones. Registrar logits, activaciones por capa/token, outputs y decisiones posteriores. Separar entrenamiento de probes de evaluación, balancear términos y plantillas, controlar longitud y posición, usar semillas y múltiples modelos. Comparar direcciones latentes entre condiciones; probar intervenciones causales frente a controles aleatorios y de magnitud equivalente. Medir comportamiento posterior sin depender exclusivamente de la palabra sorpresa. No interpretar separabilidad de probe como causalidad ni causalidad como fenomenología. Esta línea es independiente de la evaluación funcional del harness; puede compartir infraestructura experimental.
