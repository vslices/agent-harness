export interface ResearchRequest {
  /** @minLength 1 */
  question: string;
  context?: string;
}

interface Finding {
  /** @minLength 1 */
  claim: string;
  /** @minLength 1 */
  evidence: string;
  /** @minimum 0 @maximum 1 */
  confidence: number;
}

export interface ResearchResult {
  findings: Finding[];
  unresolved: string[];
  status: 'complete' | 'partial';
}

export interface ExtractionRequest {
  /** @minLength 1 */
  source: string;
}

interface Constraint {
  /** @minLength 1 */
  evidence: string;
  /** @minLength 1 */
  rule: string;
  kind: 'required' | 'prohibited' | 'bounded' | 'other';
}

export interface ExtractionResult {
  constraints: Constraint[];
  unresolved: string[];
}
