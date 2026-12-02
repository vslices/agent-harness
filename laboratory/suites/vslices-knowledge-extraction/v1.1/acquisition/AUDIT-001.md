# V1.1.1 — Auditoría de suficiencia 001

Fecha: 2026-12-02. Fuente fijada: ba742a1e1710ef2854aaffa32dbf505932027d9a. Estado: auditoría preliminar profunda, no corpus gold.

## Integridad y método

15 PDF suplementarios, 1.437 páginas; 1.270 con >=100 caracteres no blancos, 47 con 10–99, 120 con <10. 325.885 palabras aproximadas por separación de espacios. Los 15 hashes Git de los adjuntos coinciden con el commit de adquisición. El ZIP también coincide (blob ae3cf7ea33d6320bda5aad4e4fc7274b1779c1b8, SHA-256 4a9c226ced6f16cdd87d97b871f36f517a5ee046116f4227af4afb4ae5a0c9e3). Se recalcularon los 27 hashes de descargas exitosas: 27/27 correctos; 15 intentos fallidos.

PyMuPDF 1.26.7; ventanas seleccionadas de PDF/HTML; bloques de 10–250 palabras; señal semántica y coincidencia temática; eliminación exacta de texto NFC, espacios normalizados y casefold por dominio. No OCR. Cuatro PDF sin capa textual completa excluidos del cribado. 805 candidatos de navegación; no fragmentos adjudicados ni recuento de unidades semánticas independientes. Reproducción local del índice y muestra de 64 verificada. El paquete de auditoría con script, localizadores, hashes y revisión se entregó en la conversación; no contiene textos de origen.

| Dominio | Bloques | Familias provisionales | Muestra: aprovechable/contexto/rechazo |
|---|---:|---:|---|
| Community Campaign | 111 | 4 | 3/2/3 |
| Payment Request | 127 | 4 | 5/3/0 |
| Recycling Inventory | 221 | 2 | 5/2/1 |
| Resource Booking | 83 | 6 | 4/4/0 |
| Insurance Claims | 51 | 2 | 6/2/0 |
| Access Management | 105 | 3 | 4/3/1 |
| Manufacturing | 57 | 1 | 4/4/0 |
| Clinical Referral | 50 | 3 | 5/3/0 |
| Total | 805 | — | 36/23/5 |

Muestra determinista de ocho por dominio, intercalando familias y orden por hash salado. Revisión única, no independiente, no representativa estadísticamente. No extrapolar los resultados. Familia documental no equivale a independencia semántica.

## Hallazgos verificables

- FONDESO Quintero, p.5 sección 6 numeral 5 y p.6 sección 8: el 5% de aporte propio usa bases de cálculo diferentes. Ambas páginas se cotejaron visualmente. Conservar incertidumbre si ambas evidencias están en el contexto; no elegir una interpretación sin respaldo.
- Decreto 1055, pp.6–8, arts.20–23 y 29: plazos hábiles salvo disposición contraria. Revisar insurance-claims-006 a -009 por unidad temporal perdida; -011 omite la excepción de 90 días corridos en seguros individuales del primer grupo con prima anual superior a 100 UF, entre otras condiciones del art.23. Estas pérdidas proceden de la preparación de referencias, no de inferencia de modelos.
- SGDTE DIPRES v2.0 abril 2026 sirve a Payment Request y Access Management. SVI ISP, matriz p.5 y administración pp.6–21. SEGEGOB, diagrama de pagos p.61 física. TGR p.54 remite a otro procedimiento. UCM anexos pp.13–16 exigen reconstrucción de tablas.
- Community: predominan fondos concursables; comprobar inscripción y operación de campañas. Payment: no identificar devengo con reserva de fondos sin evidencia. Recycling: distinguir observación de obligación. Resource: varias instituciones, preservar políticas particulares. Insurance: CMF comparte norma con D1055. Access: no inferir herencia o prioridad deny/allow. Manufacturing: ACHIPIA es una sola familia y cubre inocuidad/producción alimentaria mejor que órdenes, BOM, reservas y consumo. Clinical: separar coordinación general de derivación efectiva y priorización.
- 480 registros vigentes, 384 synthetic y 96 natural-derived, 0 natural. 480 IDs y fuentes únicas textualmente. Cada caso tiene exactamente una contribución y evidencia igual al source completo. 102 constraints, 43 behaviors, 42 preconditions, 37 exceptions, 36 outcomes, 35 relationships, 33 ordering, 32 transitions, 32 drivers, 31 properties, 31 uncertainties, 25 actors, 1 concept. El validador existente prohíbe origin natural y exige una contribución; no valida fidelidad semántica ni diversidad. No se modificó.
- 96 derived en 12 source IDs; no todos los originales exactos se adquirieron, en particular compras, residuos, auth/sp, alimentos. No sustituir fuente exacta por corroboración relacionada.
- Repositorio público. PROS-NC-004 v07 MINSAL: portada declara uso interno y reproducción condicionada a autorización; excluido del cribado. CEMPRE p.2 autoriza reproducción parcial con cita, no redistribución íntegra. UC: todos los derechos reservados. No se despejaron demás derechos. Conservar fuentes restringidas fuera de repositorio público; retirar de HEAD no elimina historial. No se retiró ni publicó contenido adicional.

## Decisiones propuestas para la realización

Conservar 48 synthetic + 48 natural + 24 natural-derived por dominio, 960 adicionales a V1. No contar bloques como registros ni congelar la versión aún. Priorizar una segunda familia documental de Manufacturing centrada en planificación y ejecución de órdenes/BOM. Para Insurance y Clinical, agotar documentos actuales y escaneos pertinentes antes de más adquisición; para Community comprobar cobertura de participación. No pedir descargas indiscriminadas.

Preservar identificador, versión, hash de original, proyección textual, localizador, transformación y derechos. Anotar todas las contribuciones sustentadas; soportar arrays vacíos y múltiples claims. Mantener modalidad, unidades, temporalidad, alcance, actores, excepciones y contradicciones no resueltas. Propuesta: 24 natural-derived emparejados con 24 naturales por dominio, y otros 24 naturales sin pareja. Alinear derived existentes con sus originales, no sustituir silenciosamente. Agrupar versiones, transformaciones, normas y programas relacionados antes de particionar; evaluar separadamente longitud, densidad semántica, origen, dificultad, exactitud contextual, precisión/recall, validez JSON, terminación y costo. Adjudicación independiente antes de declarar gold. V1 permanece intacto, expuesto para regresión y fuera de entrenamiento.

Esta auditoría no afirma 48 casos aceptados en ningún dominio, ni certificación legal, ni la lectura exhaustiva de las 1.437 páginas. La selección completa y la adjudicación siguen pendientes.
