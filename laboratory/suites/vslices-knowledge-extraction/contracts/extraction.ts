export interface Contribution {
  kind: 'concept' | 'property' | 'relationship' | 'constraint' | 'behavior' | 'precondition' | 'outcome' | 'transition' | 'exception' | 'actor' | 'driver' | 'ordering' | 'uncertainty';
  /** @minLength 1 */
  claim: string;
  /** @minLength 1 */
  evidence: string;
}
export interface KnowledgeExtraction {
  contributions: Contribution[];
}
