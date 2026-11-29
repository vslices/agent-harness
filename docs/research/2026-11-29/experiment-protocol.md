# Protocolo experimental propuesto

## Objetivo
Separar capacidad intrínseca del modelo, beneficios de herramientas, tiempo adicional de inferencia, aislamiento contextual y delegación heterogénea. No presuponer que más agentes mejoran resultados.

## Configuración
Principal 7–9B, auxiliar 4B, operativo 0.8–1B. Candidatos de una familia: Qwen3.5-9B, Qwen3.5-4B y Qwen3.5-0.8B (verificar pesos y plantillas). Q4 como referencia inicial; tamaños reportados ~6.6, 3.3 y 1.2–1.3 GB, sin buffers ni KV. No son requisitos garantizados. Contexto inicial 4K–16K; comenzar con una delegación concurrente. Ollama o llama.cpp, sin fallback externo. Probar CPU secuencial antes de gastar si es viable.

| Grupo | Configuración |
|---|---|
| A | Principal sin herramientas |
| B | Principal + herramientas |
| C | B + autorrevisión/iteraciones |
| D | B + subordinados del mismo modelo |
| E | B + 4B |
| F | B + 4B + 0.8B |

Comparar también texto libre vs contribuciones estructuradas y selección autónoma vs política fija. Mantener versiones, cuantización, prompts, datos, herramientas y semillas equivalentes cuando sea posible. Comparar a presupuesto de tiempo y cómputo equivalente, además de calidad sin presupuesto fijo. Ejecutar múltiples repeticiones; registrar fallos y no seleccionar solo ejemplos exitosos.

## Tareas
Extracción de restricciones con referencias exactas, contradicciones documentales, conceptos matemáticos con comprobación, implementación de dominio pequeño con tests, recuperación de memoria, crítica de hipótesis filosófica. Usar corpus públicos/sintéticos y conjuntos de evaluación separados de desarrollo. Evaluar con rúbrica previa, tests deterministas y revisión humana donde corresponda. Incluir evidencia adversarial, resultados incorrectos del subordinado y tareas donde delegar es innecesario.

## Métricas
Calidad de resolución, restricciones conservadas, precisión de evidencia, errores de delegación, recuperación de errores, latencia al primer token, tiempo hasta solución, tokens por modelo, prefill/decode, pico RAM/VRAM, I/O, energía, costo total, intervenciones humanas. Registrar tiempo y cómputo de todos los agentes, no solo principal. Medir foreground con y sin auxiliares, y concurrencia 1/2/4. Objetivo posterior 20 tok/s sostenidos para modelo principal 30–35B MoE, con contexto 32K y sin degradación deliberada; no es requisito demostrado para mini.

## Criterios de seguridad
Límites de recursividad y presupuesto, permisos mínimos, cancelación, aislamiento de filesystem/contexto, protección de secretos, sin salida a cloud no autorizada, pruebas de prompt injection y de escalamiento de permisos. El scheduler puede rechazar delegaciones. Verificar que un resultado subordinado no pueda ejecutar instrucciones arbitrarias.

## Registro
Por ejecución: ID, fecha, commits, hash/checkpoint, cuantización, backend, hardware, sistema, settings, tarea/rúbrica, trazas sanitizadas, recursos, resultados, limitaciones. Comparar Hermes, Pydantic AI y Microsoft AF sobre misma base; luego implementar núcleo VSlices-native según resultados.
